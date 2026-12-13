"""The workbench save, reopen and history path.

This module owns the orchestration of the workbench: the six editor
fields of the user, the canonical shot, the canonical immutable
revision, the editor snapshot, the head of the document and the durable
idempotency of a save.  The rows belong to the repositories, the
connection and the schema belong to the storage module, the canonical
shot and the canonical revision belong to the shots module and the
canonical content hash and the edit token belong to the revisions module.

The rules that this module keeps:

* ONE save is ONE short write transaction: the submitted title, the
  attached media, the canonical specification, the canonical revision,
  the immutable editor snapshot, the head and the idempotency record
  are committed together or they are not committed at all; no writer
  transaction is nested and no request, no inference and no file access
  happens inside a transaction;
* the six editor fields are stored VERBATIM: the image prompt, the
  video prompt and the original text of the tags are not fields of the
  canonical PromptSpec and they are never rebuilt from it;
* the payload of a snapshot is strictly versioned and it has its own
  hash, which is NOT the canonical content hash of a PromptSpec; the
  edit token of the workbench is derived from that hash and the payload
  never contains the token;
* the identity of a save binds its method, its target document and its
  ORIGINAL request, so a key of one operation can never answer for
  another one, and the mandatory precondition of an update is checked
  before a replay is answered;
* an idempotent replay rebuilds the ORIGINAL response of the operation
  from its snapshot, even when the head has moved since, and it never
  creates a revision and never moves the head;
* a snapshot is never updated and never deleted;
* a document that was changed by another entry of the canonical API is
  reported as an explicit stale state and it is never silently
  overwritten and the independent editor fields are never dropped;
* the source of a save is verified by the SERVER: the client names a
  model run and never provides a raw response, a job status or the
  identity of a model; a model suggestion is recorded with the author
  `model_adopted` and with the specification of the server, and a later
  manual edit is recorded as a human descendant of it, so a machine
  suggestion is never labelled human;
* an EXACT unchanged save records nothing: the head, its author and its
  snapshot stay what they are and no human revision is invented;
* the optional historical selection of the compatible v2 overlay names
  an immutable snapshot of the server: the selected snapshot, its media
  and its verified source are the authority of the save, a selection of
  a manual history is a source-less restore, and a request without the
  selection is exactly a request of the first version.
"""
from __future__ import annotations

import base64
import binascii
import json
import sqlite3
import uuid
from datetime import datetime, timezone

from .errors import AppError
from .models import Job, ModelRun, PromptSpec, Revision, Shot, ShotCreate
from .revisions import canonical_json, canonical_sha256, workbench_etag
from .workbench_models import (Document, DocumentPage, EditorFields, EngineExecution, ImportedSource, V0ImportRequest, SaveRequest,
                               SourceCapture, WORKBENCH_SCHEMA_VERSION)

WORKBENCH_SCOPE = "workbench.save"
DEFAULT_LIMIT = 30
MAX_LIMIT = 100
CURSOR_VERSION = "lvw.workbench.cursor/1"
SOURCE_SNAPSHOT_VERSION = "lvw.workbench.source/1"


def _now() -> str:
    """The current instant of the service, in the canonical form."""
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def derive_editor(spec: PromptSpec) -> EditorFields:
    """The editor fields of a parsed specification.

    This is the mirror of the `adopt` function of the frontend: the
    image prompt, the video prompt and the original text of the tags are
    derived ONCE from a specification and they are never mistaken for a
    visual fact.
    """
    technical = spec.technical
    video = "\n".join([part for part in (spec.text_en, technical.camera_motion,
                                         technical.subject_action) if part])
    return EditorFields(naturalZh=spec.text_zh, naturalEn=spec.text_en,
                        imagePrompt=spec.text_en, videoPrompt=video,
                        negative=spec.negative, tags=", ".join(spec.tags))


def effective_spec(spec: PromptSpec, editor: EditorFields) -> PromptSpec:
    """The canonical specification of one save.

    The common text of the specification follows the editor fields of
    the user, so that the stored specification and the stored editor
    never disagree.  The technical block, the locked fields, the
    evidence domain and the template of the request are preserved as
    they are, and the image prompt, the video prompt and the original
    text of the tags are NOT fields of the specification: they stay
    verbatim in the editor.

    The TAGS are the one exception to the rule of the common text: a
    machine tag may itself carry a comma, so the array of the tags is
    kept when the displayed tag text is untouched.  A genuine edit of the
    tag text keeps the existing separation semantics and the original
    text stays verbatim in the editor.
    """
    tags = spec.tags
    if editor.tags != ", ".join(spec.tags):
        tags = [tag.strip() for tag in editor.tags.split(",") if tag.strip()]
    return spec.model_copy(update={
        "text_zh": editor.naturalZh,
        "text_en": editor.naturalEn,
        "negative": editor.negative,
        "tags": list(tags),
    })


def operation_identity(method: str, target: str | None, payload: SaveRequest) -> str:
    """The identity of one save operation.

    The identity binds the METHOD, the TARGET document and the ORIGINAL
    request, before the normalisation of the common text.  The same key
    of another method or of another document is therefore another
    operation and it is a conflict, never the answer of this one.

    The optional historical selection participates in the identity ONLY
    when it is present: a request without it is exactly a request of the
    first version and its fingerprint, its replay and its conflict stay
    byte for byte the same.
    """
    body = payload.model_dump(mode="json")
    if body.get("restore_from_revision_id") is None:
        body.pop("restore_from_revision_id", None)
    return canonical_sha256({
        "method": method,
        "target": target,
        "request": body,
    })


class WorkbenchService:
    """The documents of the workbench: their save, their reopen and their history."""

    def __init__(self, database, repository, shots, *, run_resolver=None,
                 run_media_resolver=None):
        self.database = database
        self.repository = repository
        self.shots = shots
        # The live model runs are owned by the analysis service; the
        # workbench only asks for the run and the job of an identifier
        # and it verifies them itself.  A MISSING run is absent and not
        # an empty pair, so that a stored capture can still be used.
        self.run_resolver = run_resolver
        self.run_media_resolver = run_media_resolver
        shots.source_resolver = self.resolve_revision_source_run_id

    # -- the save ---------------------------------------------------------
    def import_v0(self, payload: V0ImportRequest, *, idempotency_key: str) -> Document:
        from .v0_import import parse_v0
        spec, editor, raw_sha = parse_v0(payload.v0_json)
        identity = canonical_sha256({"kind": "v0-import/1", "request": payload.model_dump()})
        scope = "workbench.import.v0"
        self.database.ensure_workbench_ready()
        with self.database.write() as connection:
            self.database.ensure_workbench(connection)
            existing = self.repository.find_idempotency(connection, scope, idempotency_key)
            if existing is not None:
                if existing["payload_sha256"] != identity:
                    raise AppError("IDEMPOTENCY_CONFLICT", "幂等键已用于其他导入", status_code=409)
                return self._document_of(connection, existing["response_ref"])
            shot = self.shots.create_shot_in(connection, ShotCreate(
                title=payload.title, media_ref_id=None, spec=spec))
            revision = self.shots.append_revision_in(connection, shot.id, spec=spec,
                author="imported", parent_id=None, idempotency_key=self._revision_key())
            now = _now()
            capture = SourceCapture(origin_revision_id=None, model_run=None, job=None,
                snapshot_sha256=raw_sha, imported_source=ImportedSource(
                    import_revision_id=revision.id, v0_json=payload.v0_json,
                    sha256=raw_sha, imported_at=now))
            current_shot = self.shots.shot_value(self.repository.get_shot(connection, shot.id))
            snapshot = {"schema_version": WORKBENCH_SCHEMA_VERSION,
                "shot": current_shot.model_dump(mode="json"),
                "revision": revision.model_dump(mode="json"),
                "editor": editor.model_dump(mode="json"), "source": capture.model_dump(mode="json"),
                "saved_at": now}
            sha = canonical_sha256(snapshot)
            self.repository.insert_workbench_snapshot(connection, revision.id, shot.id,
                canonical_json(snapshot), sha, now)
            self.repository.set_workbench_head(connection, shot.id, revision.id,
                workbench_etag(sha), now, now)
            self.repository.record_idempotency(connection, scope, idempotency_key, identity, revision.id)
            return self._document_of(connection, revision.id)

    def save_document(self, payload: SaveRequest, *, shot_id: str | None,
                      if_match: str | None, idempotency_key: str) -> Document:
        """Save one document in ONE write transaction."""
        method = "create" if shot_id is None else "update"
        try:
            identity = operation_identity(method, shot_id, payload)
        except (TypeError, ValueError) as error:
            raise AppError("INVALID_REQUEST", "保存请求包含非有限或不可序列化数据",
                           status_code=422) from error
        # The mandatory precondition of an update is checked BEFORE a
        # replay is answered: a replay without its own precondition is
        # not a replay.
        if shot_id is not None and not if_match:
            raise AppError("PRECONDITION_REQUIRED", "缺少 If-Match", status_code=428)
        # Exact retries are answered from the immutable idempotency row
        # before consulting an ephemeral preview or mutable media copy.
        # The write below repeats this lookup to close a concurrent race.
        self.database.admit_workbench()
        with self.database.read() as connection:
            if self.database.workbench_feature_present(connection):
                self.database.admit_workbench_in(connection)
                existing = self.repository.find_idempotency(connection, WORKBENCH_SCOPE,
                                                            idempotency_key)
                if existing is not None:
                    if existing["payload_sha256"] != identity:
                        raise AppError("IDEMPOTENCY_CONFLICT", "幂等键已用于其他保存",
                                       status_code=409)
                    return self._document_of(connection, existing["response_ref"])
        # A live source is verified only for a genuinely new operation.
        live = None
        if payload.source.kind != "manual" and self.run_resolver is not None:
            live = self.run_resolver(payload.source.model_run_id)
            if live:
                self._verify_live_run(live[0], live[1])
        with self.database.write() as connection:
            self.database.ensure_workbench(connection)
            existing = self.repository.find_idempotency(connection, WORKBENCH_SCOPE,
                                                        idempotency_key)
            if existing is not None:
                # The identity of the record must be the identity of
                # THIS operation: its method, its target and its
                # original request.  A row of an earlier candidate that
                # carries no such context cannot prove that it belongs
                # to this operation and it FAILS CLOSED; the document
                # and the snapshot of that row stay readable and the
                # row itself is never rewritten.
                if existing["payload_sha256"] != identity:
                    raise AppError("IDEMPOTENCY_CONFLICT", "幂等键已用于其他保存",
                                   status_code=409)
                # The replay rebuilds the ORIGINAL response of the
                # operation, even when the head has moved since.
                return self._document_of(connection, existing["response_ref"])
            # The explicit historical selection is resolved BEFORE the
            # source: it names an immutable snapshot of the server and it
            # is the authority of the source of this save.
            selection = self._resolve_selection(connection, payload, shot_id)
            resolved = self._resolve_source(connection, payload, shot_id, live, selection)
            # The referenced media is validated BEFORE any write of
            # this save.
            self._verify_media_exists(connection, payload)
            # The effective specification of this save: the common
            # text follows the editor fields and the rest of the
            # request is preserved.
            spec = effective_spec(payload.spec, payload.editor)
            parent_id = None
            current = None
            if shot_id is None:
                shot = self.shots.create_shot_in(connection, ShotCreate(
                    title=payload.title, media_ref_id=payload.media_ref_id, spec=spec))
            else:
                head = self.repository.get_workbench_head(connection, shot_id)
                if head is None:
                    raise AppError("WORKBENCH_NOT_FOUND", "找不到工作台文档", status_code=404)
                if head["etag"] != if_match:
                    raise AppError("ETAG_MISMATCH", "编辑令牌已过期", status_code=412)
                current = self.repository.get_shot(connection, shot_id)
                if current is None:
                    raise AppError("WORKBENCH_NOT_FOUND", "找不到工作台文档", status_code=404)
                stored = self.repository.get_workbench_snapshot(connection, head["revision_id"])
                if stored is None:
                    raise AppError("WORKBENCH_NOT_FOUND", "找不到工作台文档", status_code=404)
                if json.loads(stored["payload_json"])["shot"]["etag"] != current["etag"]:
                    raise AppError("WORKBENCH_STATE_STALE",
                                   "该文档已被其他入口修改；请另存为新文档或查看原历史",
                                   status_code=409)
                # The validated document of the save: the shot of the
                # current head, after the lookups and the state checks.
                shot = self.shots.shot_value(current)
                parent_id = current["head_revision_id"]
            # The referenced media is validated BEFORE any write, and
            # the media of a document that carries a verified model
            # origin may only change with an explicit adoption.
            self._verify_media(connection, payload, current, resolved, selection)
            try:
                revision, capture = self._write_revisions(
                    connection, payload, spec, shot, current, parent_id, resolved,
                    idempotency_key, selection)
                if revision is None:
                    # the save changes nothing: the document keeps its
                    # head, its token and its history
                    head = self.repository.get_workbench_head(connection, shot.id)
                    self.repository.record_idempotency(connection, WORKBENCH_SCOPE,
                                                       idempotency_key, identity,
                                                       head["revision_id"])
                    return self._document_of(connection, head["revision_id"])
                now = _now()
                shot_value = self.shots.shot_value(self.repository.get_shot(connection, shot.id))
                revision_value = self.shots.revision_value(
                    connection, self.repository.get_revision(connection, revision.id))
                if revision_value.author == "model_adopted" and revision_value.source_run_id is None:
                    revision_value = revision_value.model_copy(
                        update={"source_run_id": capture.model_run.id
                                if capture.model_run is not None else None})
                document_payload = {
                    "schema_version": WORKBENCH_SCHEMA_VERSION,
                    "shot": shot_value.model_dump(mode="json"),
                    "revision": revision_value.model_dump(mode="json"),
                    "editor": payload.editor.model_dump(mode="json"),
                    "source": capture.model_dump(mode="json"),
                    "saved_at": now,
                }
                payload_sha256 = canonical_sha256(document_payload)
                etag = workbench_etag(payload_sha256)
                self.repository.insert_workbench_snapshot(connection, revision.id, shot.id,
                                                          canonical_json(document_payload),
                                                          payload_sha256, now)
                self.repository.set_workbench_head(connection, shot.id, revision.id, etag,
                                                   now, now)
                self.repository.record_idempotency(connection, WORKBENCH_SCOPE, idempotency_key,
                                                   identity, revision.id)
                head = self.repository.get_workbench_head(connection, shot.id)
                return Document(schema_version=WORKBENCH_SCHEMA_VERSION, shot=shot_value,
                                revision=revision_value, editor=payload.editor, source=capture,
                                etag=etag, created_at=head["created_at"], updated_at=now)
            except sqlite3.IntegrityError as error:
                # A UNIQUE collision of the shared storage is a
                # real conflict and it is NEVER concealed as a
                # replay.
                raise AppError("IDEMPOTENCY_CONFLICT", "保存标识与其他操作冲突",
                               status_code=409,
                               details={"reason": "unique_collision"}) from error

    def _verify_media_exists(self, connection, payload: SaveRequest) -> None:
        """The referenced media must exist before any write of the save."""
        if payload.media_ref_id is None:
            return
        if self.repository.get_media(connection, payload.media_ref_id) is None:
            raise AppError("MEDIA_INVALID", "引用的媒体不存在", status_code=422)

    def _verify_media(self, connection, payload: SaveRequest, current, resolved,
                      selection=None) -> None:
        """The attached media must agree with the source.

        The media of a document that carries a verified model origin may
        only change with an explicit adoption: a manual edit keeps its
        verified origin, and a replaced media never inherits the facts
        of another media.

        An explicit historical selection is the third way: its media was
        verified against the selected snapshot and it may differ from the
        media of the current head.
        """
        if resolved is not None:
            # an explicit adoption: the media must be the media of the
            # verified run and it may replace the previous one
            if payload.media_ref_id is None:
                raise AppError("SOURCE_BINDING_INVALID", "模型来源必须绑定媒体", status_code=422)
            return
        if selection is not None:
            # the media of the selection was verified against the
            # selected snapshot itself
            return
        if current is not None and current["media_ref_id"] != payload.media_ref_id:
            capture = self._inherited_capture(connection, current["id"])
            if capture.model_run is not None:
                raise AppError("SOURCE_BINDING_INVALID",
                               "更换媒体需要显式采纳新的模型来源", status_code=422)

    def _write_revisions(self, connection, payload: SaveRequest, spec: PromptSpec, shot,
                         current, parent_id: str | None, resolved, idempotency_key: str,
                         selection=None):
        """The canonical revisions of one save and the capture of its source.

        A model derived save records the REAL adopted base of the model
        suggestion first, with the specification of the SERVER, and it
        appends a human descendant of it when the user changed
        something.  Both of them are accessible in the history: the base
        has its own immutable snapshot.  A pure manual save records a
        human revision whose parent is the current head, so the chain of
        an earlier adoption is preserved.

        An EXACT unchanged save records nothing at all: the head, its
        author and its snapshot stay what they are and a machine
        suggestion is never relabelled as a human revision.

        The first value is the revision of the save and it is None when
        the save changes nothing.
        """
        base_spec = resolved["base_spec"] if resolved is not None else None
        unchanged = current is None or (
            current["title"] == payload.title
            and current["media_ref_id"] == payload.media_ref_id)
        if selection is not None and current is not None:
            # An explicit historical selection of the SAME document: the
            # new revision carries the author of the SELECTED revision
            # when the content did not change, and it is a human
            # revision when the user really changed it.  The capture of
            # the selection is the truthful source of the save and it
            # may clear a later inherited model capture.
            if self._is_unchanged(connection, payload, spec, current, selection["source"]):
                head = self.repository.get_workbench_head(connection, shot.id)
                return None, selection["source"]
            author = (selection["author"]
                      if self._matches_selection(payload, spec, selection) else "human")
            revision = self.shots.append_revision_in(
                connection, shot.id, spec=spec, author=author, parent_id=parent_id,
                idempotency_key=self._revision_key(), title=payload.title,
                media_ref_id=payload.media_ref_id, metadata=True)
            return revision, selection["source"]
        if base_spec is not None and (current is None
                                      or resolved["origin_revision_id"] is None):
            # a new adoption: the base is recorded first and it is the
            # specification of the SERVER, never the one of the client
            adopted = self.shots.append_revision_in(
                connection, shot.id, spec=base_spec, author="model_adopted",
                parent_id=parent_id, idempotency_key=self._revision_key(),
                title=payload.title, media_ref_id=payload.media_ref_id, metadata=True,
                strict=False)
            capture = SourceCapture(origin_revision_id=adopted.id,
                                    model_run=resolved["run"], job=resolved["job"],
                                    snapshot_sha256=resolved["snapshot_sha256"],
                                    engine_execution=resolved.get("engine_execution"))
            if self._is_base_unchanged(payload, spec, base_spec, resolved.get("engine_execution")):
                # the machine suggestion IS the document: the head stays
                # on the adopted base
                revision = adopted
            else:
                # the base stays accessible in the history with its own
                # author, its own parent and its own source
                self._store_base_snapshot(connection, shot.id, adopted, capture,
                                          payload.editor, base_spec)
                revision = self.shots.append_revision_in(
                    connection, shot.id, spec=spec, author="human",
                    parent_id=adopted.id, idempotency_key=self._revision_key(),
                    title=payload.title, media_ref_id=payload.media_ref_id, metadata=True)
            return revision, capture
        if base_spec is not None:
            # the adoption already exists in the history of the document
            capture = SourceCapture(origin_revision_id=resolved["origin_revision_id"],
                                    model_run=resolved["run"], job=resolved["job"],
                                    snapshot_sha256=resolved["snapshot_sha256"],
                                    engine_execution=resolved.get("engine_execution"))
            if (self._is_base_unchanged(payload, spec, base_spec, resolved.get("engine_execution")) and unchanged
                    and parent_id == resolved["origin_revision_id"]):
                # nothing changed and the head IS the adopted base: the
                # document keeps its head and a machine suggestion is
                # never relabelled as a human revision
                return None, capture
            if self._is_unchanged(connection, payload, spec, current, capture):
                # nothing changed at all: the document keeps its head,
                # its author and its snapshot
                return None, capture
            revision = self.shots.append_revision_in(
                connection, shot.id, spec=spec, author="human", parent_id=parent_id,
                idempotency_key=self._revision_key(), title=payload.title,
                media_ref_id=payload.media_ref_id, metadata=True)
            return revision, capture
        # a manual save: the source of the document is inherited
        inherited = (selection["source"] if selection is not None
                     else self._inherited_capture(connection, shot.id))
        if self._is_unchanged(connection, payload, spec, current, inherited):
            # nothing changed at all: the document keeps its head, its
            # author and its snapshot and no human revision is invented
            return None, inherited
        revision = self.shots.append_revision_in(
            connection, shot.id, spec=spec, author="human", parent_id=parent_id,
            idempotency_key=self._revision_key(), title=payload.title,
            media_ref_id=payload.media_ref_id, metadata=True)
        return revision, inherited

    def _is_unchanged(self, connection, payload: SaveRequest, spec: PromptSpec,
                      current, capture: SourceCapture | None = None) -> bool:
        """Is this save EXACTLY the content and the source of the head?

        The comparison covers the whole content of a save: the title,
        the media, the six editor fields and the whole canonical
        specification, AND its effective provenance.  A save that changes
        nothing must not invent a human revision and it must not change
        the author of the head.  A save that switches the provenance,
        even when its text and its media are the same, is a change and it
        is persisted.
        """
        if current is None:
            return False
        head = self.repository.get_workbench_head(connection, current["id"])
        if head is None:
            return False
        snapshot = self.repository.get_workbench_snapshot(connection, head["revision_id"])
        if snapshot is None:
            return False
        stored = json.loads(snapshot["payload_json"])
        if stored["shot"]["title"] != payload.title:
            return False
        if stored["shot"]["media_ref_id"] != payload.media_ref_id:
            return False
        if stored["editor"] != payload.editor.model_dump(mode="json"):
            return False
        if canonical_json(stored["shot"]["spec"]) != canonical_json(
                spec.model_dump(mode="json")):
            return False
        if capture is not None:
            return self._same_source(stored.get("source") or {}, capture)
        return True

    @staticmethod
    def _same_source(stored: dict, capture: SourceCapture) -> bool:
        """The same verified provenance: the same origin, run and job."""
        stored_run = (stored.get("model_run") or {}).get("id")
        stored_job = (stored.get("job") or {}).get("id")
        return (stored.get("origin_revision_id") == capture.origin_revision_id
                and stored_run == (capture.model_run.id if capture.model_run else None)
                and stored_job == (capture.job.id if capture.job else None)
                and stored.get("imported_source") == (
                    capture.imported_source.model_dump(mode="json") if capture.imported_source else None))

    @staticmethod
    def _matches_selection(payload: SaveRequest, spec: PromptSpec, selection) -> bool:
        """Is this save EXACTLY the content of the selected revision?

        The title, the media, the six editor fields and the whole
        canonical specification must be the ones of the selected
        snapshot.  Only then the author of the selection is truthful for
        the new revision.
        """
        if selection["shot"]["title"] != payload.title:
            return False
        if selection["shot"]["media_ref_id"] != payload.media_ref_id:
            return False
        if selection["editor"] != payload.editor.model_dump(mode="json"):
            return False
        return canonical_json(selection["shot"]["spec"]) == canonical_json(
            spec.model_dump(mode="json"))

    @staticmethod
    def _revision_key() -> str:
        """The operation key of an internal revision.

        The canonical and the internal revision rows share one UNIQUE
        column, so the internal keys live in their own namespace and a
        caller key can never impersonate an internal adoption or an
        internal human append.
        """
        return "workbench:%s" % uuid.uuid4().hex

    def _store_base_snapshot(self, connection, shot_id: str, adopted, capture: SourceCapture,
                              editor: EditorFields, base_spec: PromptSpec) -> None:
        """The accessible snapshot of an adopted base.

        The base of an adoption is a version of the document and it must
        be readable in the history with its real author, its real parent
        and its real source.  Its editor is the editor of the machine
        suggestion, before the edits of the user.
        """
        shot_value = self.shots.shot_value(self.repository.get_shot(connection, shot_id))
        revision_value = self.shots.revision_value(
            connection, self.repository.get_revision(connection, adopted.id))
        if revision_value.author == "model_adopted" and revision_value.source_run_id is None:
            revision_value = revision_value.model_copy(
                update={"source_run_id": capture.model_run.id
                        if capture.model_run is not None else None})
        payload = {
            "schema_version": WORKBENCH_SCHEMA_VERSION,
            "shot": shot_value.model_dump(mode="json"),
            "revision": revision_value.model_dump(mode="json"),
            "editor": (capture.engine_execution.editor if capture.engine_execution else derive_editor(base_spec)).model_dump(mode="json"),
            "source": capture.model_dump(mode="json"),
            "saved_at": _now(),
        }
        self.repository.insert_workbench_snapshot(
            connection, adopted.id, shot_id, canonical_json(payload),
            canonical_sha256(payload), payload["saved_at"])

    @staticmethod
    def _is_base_unchanged(payload: SaveRequest, spec: PromptSpec,
                            base_spec: PromptSpec, engine_execution=None) -> bool:
        """Did the user change anything of the adopted suggestion?

        The comparison is made against the EFFECTIVE specification of
        the save, so that the common text of the editor and the common
        text of the specification are judged as one fact.
        """
        if payload.editor != (engine_execution.editor if engine_execution else derive_editor(base_spec)):
            return False
        return canonical_json(spec.model_dump(mode="json")) == canonical_json(
            base_spec.model_dump(mode="json"))

    # -- the source -------------------------------------------------------
    def _resolve_selection(self, connection, payload: SaveRequest, shot_id: str | None):
        """The explicit historical selection of a save.

        The selection names an immutable snapshot that the server already
        holds: the client never provides a raw response, a job state, a
        model identity or a capture of its own.  The selected snapshot
        must belong to the target document, its media must be the media
        of the request and its verified source must be the source of the
        request, including the source-less manual history.
        """
        revision_id = payload.restore_from_revision_id
        if not revision_id:
            return None
        snapshot = self.repository.get_workbench_snapshot(connection, revision_id)
        if snapshot is None:
            raise AppError("WORKBENCH_NOT_FOUND", "找不到工作台文档版本", status_code=404)
        if shot_id is not None and snapshot["shot_id"] != shot_id:
            raise AppError("SOURCE_BINDING_INVALID", "历史版本不属于该文档", status_code=422)
        stored = json.loads(snapshot["payload_json"])
        selected_shot = stored["shot"]
        selected_source = SourceCapture(**stored["source"])
        if payload.media_ref_id != selected_shot["media_ref_id"]:
            raise AppError("SOURCE_BINDING_INVALID", "历史版本的媒体不匹配", status_code=422)
        source = payload.source
        if selected_source.model_run is not None:
            if (source.kind != "model_adopted"
                    or source.model_run_id != selected_source.model_run.id
                    or source.origin_revision_id != selected_source.origin_revision_id):
                raise AppError("SOURCE_BINDING_INVALID", "历史版本的来源不匹配", status_code=422)
        elif (source.kind != "manual" or source.model_run_id is not None
                or source.origin_revision_id is not None):
            raise AppError("SOURCE_BINDING_INVALID", "历史版本的来源不匹配", status_code=422)
        return {"revision_id": revision_id, "shot_id": snapshot["shot_id"],
                "shot": selected_shot, "editor": stored["editor"],
                "spec": selected_shot["spec"], "source": selected_source,
                "author": stored["revision"]["author"]}

    def _resolve_source(self, connection, payload: SaveRequest, shot_id: str | None, live,
                        selection=None):
        """Verify the source of a save and return its real capture.

        The client supplies identifiers only.  The server resolves the
        run and its job, checks that the run succeeded, that its
        resources were released, that the attempt of the run is the
        attempt of the job, that the result of the job is the run, that
        the media is the media of the run and that the run carries a
        parsed specification.  A previously stored and already verified
        capture may be used instead, so a document stays editable after
        a restart, without the original run in memory.

        An explicit historical selection is the authority of its own
        capture: the source of the selected snapshot is verified and it
        is never replaced by the capture of the current head.
        """
        source = payload.source
        if selection is not None:
            capture = selection["source"]
            if capture.model_run is None:
                # a source-less manual history: the save is a manual one
                # and the capture of the selection is its truthful source
                return None
            stored = self._stored_capture(connection, capture.origin_revision_id,
                                          capture.model_run.id)
            if stored is None:
                raise AppError("SOURCE_BINDING_INVALID", "历史版本的来源无法核验",
                               status_code=422)
            self._verify_stored_media(connection, stored, payload.media_ref_id)
            return {"run": stored["run"], "job": stored["job"],
                    "origin_revision_id": stored["origin_revision_id"],
                    "base_spec": stored["run"].parsed_spec,
                    "snapshot_sha256": stored["snapshot_sha256"],
                    "engine_execution": stored.get("engine_execution")}
        if source.kind == "manual":
            return None
        stored = self._stored_capture(connection, source.origin_revision_id, source.model_run_id)
        if live:
            run, job = live[:2]
            execution = live[2] if len(live) == 3 else None
            self._verify_live_run(run, job)
            self._verify_live_media(connection, run, payload.media_ref_id, execution=execution)
            self._verify_execution_media(execution, payload.media_ref_id)
            origin = None
            if source.origin_revision_id:
                # a supplied origin is always verified: it must exist,
                # be an adoption, match the run and belong to the
                # lineage of the target document
                self._verify_origin(connection, source.origin_revision_id, run.id, shot_id)
                origin = source.origin_revision_id
            elif stored is not None and stored["run"].id == run.id:
                # the adoption of this run is already in the history
                origin = stored["origin_revision_id"]
            snapshot = {"version": SOURCE_SNAPSHOT_VERSION,
                        "model_run": run.model_dump(mode="json"),
                        "job": job.model_dump(mode="json")}
            if execution is not None:
                snapshot.update(version="lvw.workbench.source/2",
                                engine_execution=execution.model_dump(mode="json"))
            return {"run": run, "job": job, "origin_revision_id": origin,
                    "base_spec": run.parsed_spec, "engine_execution": execution,
                    "snapshot_sha256": canonical_sha256(snapshot)}
        if stored is not None:
            # the offline reuse of an already verified capture
            self._verify_origin(connection, source.origin_revision_id, stored["run"].id, shot_id)
            self._verify_stored_media(connection, stored, payload.media_ref_id)
            return {"run": stored["run"], "job": stored["job"],
                    "origin_revision_id": stored["origin_revision_id"],
                    "base_spec": stored["run"].parsed_spec,
                    "snapshot_sha256": stored["snapshot_sha256"],
                    "engine_execution": stored.get("engine_execution")}
        raise AppError("SOURCE_BINDING_INVALID", "模型来源无法核验", status_code=422,
                       details={"model_run_id": source.model_run_id})

    def _verify_live_run(self, run: ModelRun | None, job: Job | None) -> None:
        """Refuse a run that is not a succeeded and released source."""
        if run is None or job is None:
            raise AppError("SOURCE_BINDING_INVALID", "模型来源无法核验", status_code=422)
        if run.job_id != job.id:
            raise AppError("SOURCE_BINDING_INVALID", "模型运行与任务不匹配", status_code=422)
        if run.status != "succeeded":
            raise AppError("SOURCE_BINDING_INVALID", "只有成功的模型运行可以被采纳",
                           status_code=422, details={"status": run.status})
        if job.status != "succeeded":
            raise AppError("SOURCE_BINDING_INVALID", "只有成功的任务可以被采纳",
                           status_code=422, details={"status": job.status})
        if job.resource_state != "released":
            raise AppError("SOURCE_BINDING_INVALID", "模型资源尚未确认释放", status_code=422,
                           details={"resource_state": job.resource_state})
        if job.result_ref != run.id:
            raise AppError("SOURCE_BINDING_INVALID", "任务结果与模型运行不一致", status_code=422,
                           details={"result_ref": job.result_ref, "run_id": run.id})
        if job.attempt_id is None or run.attempt_id is None \
                or job.attempt_id != run.attempt_id:
            raise AppError("SOURCE_BINDING_INVALID", "模型运行与任务的尝试不一致", status_code=422,
                           details={"job_attempt_id": job.attempt_id,
                                    "run_attempt_id": run.attempt_id})
        if run.parsed_spec is None:
            raise AppError("SOURCE_BINDING_INVALID", "模型运行没有可采纳的解析结果",
                           status_code=422)

    def _verify_live_media(self, connection, run: ModelRun, media_ref_id: str | None,
                           *, execution=None) -> None:
        """The media of an adoption must be the media of the run."""
        if media_ref_id is None:
            raise AppError("SOURCE_BINDING_INVALID", "模型来源必须绑定媒体", status_code=422)
        media = self.repository.get_media(connection, media_ref_id)
        if media is None:
            raise AppError("MEDIA_INVALID", "引用的媒体不存在", status_code=422)
        if self.run_media_resolver is not None and execution is None:
            expected_ref = self.run_media_resolver(run.id)
            if expected_ref is None or expected_ref != media_ref_id:
                raise AppError("SOURCE_BINDING_INVALID", "模型来源与原始媒体引用不匹配",
                               status_code=422)
        if media["sha256"] != run.input_sha256:
            raise AppError("SOURCE_BINDING_INVALID", "模型来源与所选媒体不匹配", status_code=422)

    def _verify_stored_media(self, connection, stored, media_ref_id: str | None) -> None:
        """The media of a stored adoption must be the media of its run."""
        if (not stored.get("media_ref_id") or media_ref_id is None
                or stored["media_ref_id"] != media_ref_id):
            raise AppError("SOURCE_BINDING_INVALID", "存档的模型来源与原始媒体引用不匹配",
                           status_code=422)
        self._verify_execution_media(stored.get("engine_execution"), media_ref_id)
        if media_ref_id is None:
            raise AppError("SOURCE_BINDING_INVALID", "模型来源必须绑定媒体", status_code=422)
        media = self.repository.get_media(connection, media_ref_id)
        if media is None:
            raise AppError("MEDIA_INVALID", "引用的媒体不存在", status_code=422)
        if media["sha256"] != stored["run"].input_sha256:
            raise AppError("SOURCE_BINDING_INVALID", "模型来源与所选媒体不匹配", status_code=422)

    @staticmethod
    def _verify_execution_media(execution, media_ref_id):
        if execution is not None and execution.media_ref_id != media_ref_id:
            raise AppError("SOURCE_BINDING_INVALID", "工作流来源不能绑定另一次上传的媒体引用",
                           status_code=422)

    def _verify_origin(self, connection, origin_revision_id: str | None, run_id: str,
                       shot_id: str | None) -> None:
        """A supplied origin must exist, be an adoption and match the run.

        On an existing document the origin must belong to its own
        lineage: a cross document origin is refused without any write.
        """
        if not origin_revision_id:
            raise AppError("SOURCE_BINDING_INVALID", "模型来源缺少采纳修订", status_code=422)
        row = self.repository.get_revision(connection, origin_revision_id)
        if row is None:
            raise AppError("SOURCE_BINDING_INVALID", "模型来源的采纳修订不存在", status_code=422)
        if row["author"] != "model_adopted":
            raise AppError("SOURCE_BINDING_INVALID", "模型来源的修订不是模型采纳", status_code=422)
        if shot_id is not None and row["shot_id"] != shot_id:
            raise AppError("SOURCE_BINDING_INVALID", "模型来源不属于该文档", status_code=422)
        capture = self._capture_of_revision(connection, row["shot_id"], origin_revision_id)
        if capture is None:
            raise AppError("SOURCE_BINDING_INVALID", "模型来源的采纳没有已核验的存档", status_code=422)
        run = capture.get("model_run") or {}
        if run.get("id") != run_id:
            raise AppError("SOURCE_BINDING_INVALID", "模型来源与模型运行不匹配", status_code=422)

    def _capture_of_revision(self, connection, shot_id: str, origin_revision_id: str):
        """The verified capture that owns an adopted revision.

        None is the answer ONLY when the optional feature is positively
        ABSENT.  A malformed feature and a real query failure PROPAGATE
        their stable error and the provenance is never silently lost.
        """
        if not self.database.workbench_feature_present(connection):
            return None
        self.database.admit_workbench_in(connection)
        snapshots = self.repository.all_workbench_snapshots(connection, shot_id)
        for snapshot in snapshots:
            try:
                payload = json.loads(snapshot["payload_json"])
            except ValueError:
                continue
            source = payload.get("source") or {}
            if source.get("origin_revision_id") == origin_revision_id:
                return source
        return None

    def _stored_capture(self, connection, origin_revision_id: str | None,
                        model_run_id: str | None):
        """The already verified capture of a stored adoption."""
        if not origin_revision_id:
            return None
        row = self.repository.get_revision(connection, origin_revision_id)
        if row is None:
            return None
        source = self._capture_of_revision(connection, row["shot_id"], origin_revision_id)
        if source is None:
            return None
        snapshot = self.repository.get_workbench_snapshot(connection, origin_revision_id)
        if snapshot is None:
            return None
        try:
            snapshot_media_ref_id = json.loads(snapshot["payload_json"])["shot"].get("media_ref_id")
        except (KeyError, TypeError, ValueError):
            return None
        run = source.get("model_run")
        if not run or run.get("id") != model_run_id:
            return None
        job = source.get("job")
        return {"origin_revision_id": origin_revision_id,
                "run": ModelRun(**run),
                "job": Job(**job) if job else None,
                "snapshot_sha256": source.get("snapshot_sha256"),
                "media_ref_id": snapshot_media_ref_id,
                "engine_execution": EngineExecution(**source["engine_execution"]) if source.get("engine_execution") else None}

    def _inherited_capture(self, connection, shot_id: str) -> SourceCapture:
        """The source of a document that a manual save keeps."""
        head = self.repository.get_workbench_head(connection, shot_id)
        if head is None:
            return SourceCapture(origin_revision_id=None, model_run=None, job=None,
                                 snapshot_sha256=None)
        snapshot = self.repository.get_workbench_snapshot(connection, head["revision_id"])
        if snapshot is None:
            return SourceCapture(origin_revision_id=None, model_run=None, job=None,
                                 snapshot_sha256=None)
        source = (json.loads(snapshot["payload_json"]).get("source") or {})
        return SourceCapture(origin_revision_id=source.get("origin_revision_id"),
                             model_run=source.get("model_run"),
                             job=source.get("job"),
                             snapshot_sha256=source.get("snapshot_sha256"),
                             engine_execution=source.get("engine_execution"),
                             imported_source=source.get("imported_source"))

    def resolve_revision_source_run_id(self, connection, revision_id: str,
                                       shot_id: str) -> str | None:
        """The REAL stored source run of an adopted revision.

        The canonical table carries no source column and none is added
        to it: the source of an adoption is the capture of the immutable
        snapshot of THAT revision, and the capture names the revision
        that adopted the model suggestion.  A manual revision has no
        source.

        The snapshot of the revision is the authority: a RESTORED adopted
        revision carries the verified capture of its selection in its own
        snapshot, and it is resolved HERE and not through a search for a
        capture whose origin equals the new revision.  A database without
        the optional feature is answered with None and it is never
        written.
        """
        row = self.repository.get_revision(connection, revision_id)
        if row is None or row["author"] != "model_adopted":
            return None
        snapshot = self._workbench_snapshot(connection, revision_id, shot_id)
        if snapshot is not None:
            run = (snapshot.get("source") or {}).get("model_run") or {}
            if run.get("id"):
                return run.get("id")
        source = self._capture_of_revision(connection, shot_id, revision_id)
        if source is None:
            return None
        run = source.get("model_run") or {}
        return run.get("id")

    def _workbench_snapshot(self, connection, revision_id: str, shot_id: str | None):
        """The immutable workbench snapshot of one revision, or None.

        None is the answer ONLY when the optional feature is positively
        ABSENT.  A malformed feature and a real query failure PROPAGATE
        their stable error, and a present but invalid snapshot never
        masquerades as an absent history.  The read NEVER writes and it
        never installs the feature.
        """
        if not self.database.workbench_feature_present(connection):
            return None
        # The feature is present: the non writing admission refuses a
        # wrong kind or a partial shape before the read goes on.
        self.database.admit_workbench_in(connection)
        snapshot = self.repository.get_workbench_snapshot(connection, revision_id)
        if snapshot is None:
            return None
        if shot_id is not None and snapshot["shot_id"] != shot_id:
            return None
        try:
            return json.loads(snapshot["payload_json"])
        except ValueError as error:
            raise AppError("DATABASE_SCHEMA_INVALID", "工作台快照无效", status_code=503,
                           details={"reason": "malformed_snapshot"}) from error

    # -- the reads ---------------------------------------------------------
    def list_documents(self, *, limit: int | None, cursor: str | None) -> DocumentPage:
        """One page of the documents of the workbench."""
        limit = self._checked_limit(limit)
        after = None if cursor is None else self._decode_cursor(cursor)
        self.database.ensure_workbench_ready()
        with self.database.read() as connection:
            heads = self.repository.list_workbench_heads(connection, limit + 1, after)
        page = heads[:limit]
        next_cursor = None
        if len(heads) > limit and page:
            next_cursor = self._encode_cursor(page[-1]["created_at"], page[-1]["shot_id"])
        items = []
        with self.database.read() as connection:
            for head in page:
                items.append(self._document_of_head(connection, head))
        return DocumentPage(items=items, next_cursor=next_cursor)

    def get_document(self, shot_id: str) -> Document:
        """The current document of one shot."""
        self.database.ensure_workbench_ready()
        with self.database.read() as connection:
            head = self.repository.get_workbench_head(connection, shot_id)
            if head is None:
                raise AppError("WORKBENCH_NOT_FOUND", "找不到工作台文档", status_code=404)
            snapshot = self.repository.get_workbench_snapshot(connection, head["revision_id"])
            if snapshot is None:
                raise AppError("WORKBENCH_NOT_FOUND", "找不到工作台文档", status_code=404)
            payload = json.loads(snapshot["payload_json"])
            current = self.repository.get_shot(connection, shot_id)
            if current is None:
                raise AppError("WORKBENCH_NOT_FOUND", "找不到工作台文档", status_code=404)
            if payload["shot"]["etag"] != current["etag"]:
                raise AppError("WORKBENCH_STATE_STALE",
                               "该文档已被其他入口修改；请另存为新文档或查看原历史",
                               status_code=409)
            return self._document_of(connection, head["revision_id"])

    def list_document_revisions(self, shot_id: str, *, limit: int | None,
                                cursor: str | None) -> DocumentPage:
        """One page of the history of one document."""
        limit = self._checked_limit(limit)
        after = None if cursor is None else self._decode_shot_cursor(cursor, shot_id)
        self.database.ensure_workbench_ready()
        with self.database.read() as connection:
            if self.repository.get_workbench_head(connection, shot_id) is None:
                raise AppError("WORKBENCH_NOT_FOUND", "找不到工作台文档", status_code=404)
            snapshots = self.repository.list_workbench_snapshots(connection, shot_id,
                                                                limit + 1, after)
        page = snapshots[:limit]
        next_cursor = None
        if len(snapshots) > limit and page:
            next_cursor = self._encode_shot_cursor(shot_id, page[-1]["created_at"],
                                                    page[-1]["revision_id"])
        items = []
        with self.database.read() as connection:
            for snapshot in page:
                items.append(self._document_of(connection, snapshot["revision_id"]))
        return DocumentPage(items=items, next_cursor=next_cursor)

    def get_document_revision(self, shot_id: str, revision_id: str) -> Document:
        """One historical version of one document."""
        self.database.ensure_workbench_ready()
        with self.database.read() as connection:
            snapshot = self.repository.get_workbench_snapshot(connection, revision_id)
            if snapshot is None or snapshot["shot_id"] != shot_id:
                raise AppError("WORKBENCH_NOT_FOUND", "找不到工作台文档版本", status_code=404)
            return self._document_of(connection, revision_id)

    # -- the values --------------------------------------------------------
    def _document_of_head(self, connection, head) -> Document:
        snapshot = self.repository.get_workbench_snapshot(connection, head["revision_id"])
        if snapshot is None:
            raise AppError("WORKBENCH_NOT_FOUND", "找不到工作台文档", status_code=404)
        return self._document_of(connection, head["revision_id"])

    def _document_of(self, connection, revision_id: str) -> Document:
        """The document of one stored snapshot, exactly as it was saved."""
        snapshot = self.repository.get_workbench_snapshot(connection, revision_id)
        if snapshot is None:
            raise AppError("WORKBENCH_NOT_FOUND", "找不到工作台文档", status_code=404)
        payload = json.loads(snapshot["payload_json"])
        head = self.repository.get_workbench_head(connection, payload["shot"]["id"])
        created_at = head["created_at"] if head is not None else payload["saved_at"]
        return Document(schema_version=WORKBENCH_SCHEMA_VERSION,
                        shot=Shot(**payload["shot"]),
                        revision=Revision(**payload["revision"]),
                        editor=EditorFields(**payload["editor"]),
                        source=SourceCapture(**payload["source"]),
                        etag=workbench_etag(snapshot["payload_sha256"]),
                        created_at=created_at, updated_at=payload["saved_at"])

    # -- the helpers -------------------------------------------------------
    @staticmethod
    def _checked_limit(limit: int | None) -> int:
        if limit is None:
            return DEFAULT_LIMIT
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > MAX_LIMIT:
            raise AppError("VALIDATION_FAILED", "limit 必须是 1 到 100 的整数", status_code=422,
                           details={"limit": limit})
        return limit

    @staticmethod
    def _encode_cursor(created_at: str, shot_id: str) -> str:
        raw = canonical_json({"v": CURSOR_VERSION, "created_at": created_at,
                               "id": shot_id}).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    @staticmethod
    def _decode_cursor(cursor: str) -> tuple[str, str]:
        value = WorkbenchService._decode_json(cursor)
        if value.get("v") != CURSOR_VERSION:
            raise AppError("VALIDATION_FAILED", "分页游标无效", status_code=422,
                           details={"reason": "unknown_version"})
        return value["created_at"], value["id"]

    @staticmethod
    def _encode_shot_cursor(shot_id: str, created_at: str, revision_id: str) -> str:
        raw = canonical_json({"v": CURSOR_VERSION, "shot_id": shot_id,
                               "created_at": created_at, "id": revision_id}).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    @staticmethod
    def _decode_shot_cursor(cursor: str, shot_id: str) -> tuple[str, str]:
        value = WorkbenchService._decode_json(cursor)
        if value.get("v") != CURSOR_VERSION or value.get("shot_id") != shot_id:
            raise AppError("VALIDATION_FAILED", "分页游标无效", status_code=422,
                           details={"reason": "unknown_version_or_document"})
        return value["created_at"], value["id"]

    @staticmethod
    def _decode_json(cursor: str) -> dict:
        padded = cursor + "=" * (-len(cursor) % 4)
        try:
            raw = base64.urlsafe_b64decode(padded.encode("ascii"))
            value = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeError, binascii.Error) as error:
            raise AppError("VALIDATION_FAILED", "分页游标无效", status_code=422,
                           details={"reason": "malformed"}) from error
        if (not isinstance(value, dict) or not isinstance(value.get("created_at"), str)
                or not isinstance(value.get("id"), str)):
            raise AppError("VALIDATION_FAILED", "分页游标无效", status_code=422,
                           details={"reason": "malformed"})
        return value
