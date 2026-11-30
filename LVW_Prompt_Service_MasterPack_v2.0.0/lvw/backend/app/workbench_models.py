"""The versioned DTOs of the workbench save overlay.

These types are the shape of the candidate contract
`contracts/candidates/r1-workbench-save/overlay.json`.  The canonical
DTOs of the public contract are NOT changed: the canonical Shot, the
canonical Revision, the canonical PromptSpec, the canonical Job and the
canonical ModelRun are the ones of `models.py` and they are reused
here as they are.

The six editor fields are six INDEPENDENT strings of the user.  The
image prompt, the video prompt and the original text of the tags are
not fields of the canonical PromptSpec, so they cannot be rebuilt from
it and they are stored verbatim.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any
from typing import Literal

from pydantic import Field, model_validator, model_serializer

from .models import Job, ModelRun, PromptSpec, Revision, Shot, StrictModel

WORKBENCH_SCHEMA_VERSION = "lvw.workbench/1"


class EditorFields(StrictModel):
    """The six independent editor fields of the user."""

    naturalZh: str
    naturalEn: str
    imagePrompt: str
    videoPrompt: str
    negative: str
    tags: str


class SaveSource(StrictModel):
    """The source of a save: an identifier, never a raw or a status.

    The client names the model run it adopted.  It never provides the
    raw response, the status of a job or the identity of a model, and
    the server resolves and verifies all of them itself.
    """

    kind: Literal["manual", "model_adopted"]
    model_run_id: str | None = Field(min_length=1, max_length=128)
    origin_revision_id: str | None = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def _check_kind(self) -> "SaveSource":
        if self.kind == "manual":
            if self.model_run_id is not None or self.origin_revision_id is not None:
                raise ValueError("人工稿没有模型来源")
        elif self.model_run_id is None:
            raise ValueError("模型采纳必须给出模型运行标识")
        return self


class EngineExecution(StrictModel):
    """Server-only execution metadata, not browser supplied save fields."""

    schema_version: Literal["lvw.comfy-source/1"] = "lvw.comfy-source/1"
    preview_id: str
    prompt_id: str
    media_ref_id: str
    media_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    input_copy_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    workflow_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    submitted_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    profile_id: str
    generation_config: dict[str, Any]
    shots: list[dict[str, Any]]
    workflow_reports: dict[str, Any] | None
    editor: EditorFields
    time_basis: Literal["analysis_copy_approximate"] = "analysis_copy_approximate"
    resource_scope: Literal["request_execution_and_artifacts_not_model_residency"] = "request_execution_and_artifacts_not_model_residency"
    observation_status: Literal["model_claims_unverified"] = "model_claims_unverified"


class ImportedSource(StrictModel):
    schema_version: Literal["lvw.workbench.import/1"] = "lvw.workbench.import/1"
    import_revision_id: str = Field(min_length=1, max_length=128)
    v0_json: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_schema_version: Literal["lvw.v0.result/1"] = "lvw.v0.result/1"
    imported_at: datetime
    trust: Literal["legacy_declarations_not_reverified"] = "legacy_declarations_not_reverified"


class V0ImportRequest(StrictModel):
    title: str
    v0_json: str


class SourceCapture(StrictModel):
    """The verified source of a document.

    It is the immutable historical provenance of an adoption and not a
    second job engine: the capture never claims that the job of the run
    is still alive and it never restores an old job.
    """

    origin_revision_id: str | None = Field(min_length=1, max_length=128)
    model_run: ModelRun | None
    job: Job | None
    snapshot_sha256: str | None = Field(pattern=r"^[0-9a-f]{64}$")
    engine_execution: EngineExecution | None = None
    imported_source: ImportedSource | None = None

    @model_validator(mode="after")
    def _exclusive_import(self):
        if self.imported_source is not None and (
                self.model_run is not None or self.job is not None
                or self.engine_execution is not None or self.origin_revision_id is not None):
            raise ValueError("旧JSON导入不能冒充本次模型执行")
        return self

    @model_serializer(mode="wrap")
    def _compatible_serialization(self, handler):
        value = handler(self)
        if self.engine_execution is None:
            value.pop("engine_execution", None)
        if self.imported_source is None:
            value.pop("imported_source", None)
        return value


class SaveRequest(StrictModel):
    """The body of a workbench save.

    `restore_from_revision_id` is the ADDITIVE optional historical
    selection of the compatible v2 overlay: it names an immutable
    snapshot that the server already holds and it never carries a raw
    response, a job state, a model identity or a capture of the client.
    When it is omitted or null the request is exactly a request of the
    first version and its operation identity is unchanged.
    """

    title: str
    media_ref_id: str | None = Field(min_length=1, max_length=128)
    spec: PromptSpec
    editor: EditorFields
    source: SaveSource
    restore_from_revision_id: str | None = Field(default=None, min_length=1, max_length=128)


class Document(StrictModel):
    """One workbench document: a canonical shot with its editor state."""

    schema_version: Literal["lvw.workbench/1"] = WORKBENCH_SCHEMA_VERSION
    shot: Shot
    revision: Revision
    editor: EditorFields
    source: SourceCapture
    etag: str
    created_at: datetime
    updated_at: datetime


class DocumentPage(StrictModel):
    """One page of the documents of the workbench."""

    items: list[Document]
    next_cursor: str | None
