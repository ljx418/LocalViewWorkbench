"""Narrow S3 composition around the accepted installed runtime owners.

This module is deliberately not a command-line entry point.  Construction is
side-effect free: callers must supply already sealed inputs and the existing
runtime factory remains the sole owner of installation, service startup,
cleanup, and archive operations.
"""
from __future__ import annotations

import copy
import errno
import hashlib
import json
import math
import os
import re
import stat
import time
from pathlib import Path

from tools.v0_s2_checkpoint_oracles import EvidenceError
from tools.v0_s3_stage_runtime import InstalledPackageRuntimeFactory
from LVW_V0_RuntimePatch.custom_nodes.lvw_v0_bridge import program_budget


S3_CASES = tuple(f"V0-A{i:02d}" for i in range(1, 13))
AGGREGATE_RECEIPT_KIND = "lvw.s3-aggregate-receipt/1"

# This is the fixed cumulative S3 denominator. The nine accepted S2 phase
# facts remain useful history, but cannot substitute for these S3 receipts.
S3_RECEIPT_REQUIREMENTS = {
    "V0-A01": ("stage_binding", "image_input", "cleanup"),
    "V0-A02": ("stage_binding", "video_input", "cleanup"),
    "V0-A03": ("stage_binding", "output_contract", "cleanup"),
    "V0-A04": ("stage_binding", "manual_export", "cleanup"),
    "V0-A05": ("stage_binding", "no_overwrite", "cleanup"),
    "V0-A06": ("stage_binding", "a06_isolation", "install", "rollback", "cleanup"),
    "V0-A07": ("stage_binding", "file_safety", "cleanup"),
    "V0-A08": ("stage_binding", "no_approval_gate", "cleanup"),
    "V0-A09": ("stage_binding", "resource_budget", "cleanup"),
    "V0-A10": ("stage_binding", "cancel_release", "cleanup"),
    "V0-A11": ("stage_binding", "quality_16_rows", "independent_score", "cleanup"),
    "V0-A12": ("stage_binding", "quality_16_rows", "independent_score", "webp_format", "cleanup"),
}
S3_RECEIPT_NAMES = frozenset(name for required in S3_RECEIPT_REQUIREMENTS.values()
                              for name in required)


class S3InstalledRuntimeFactory(InstalledPackageRuntimeFactory):
    """The inherited installation/runtime owner with first-write S3 binding.

    ``budget_binding`` is a sealed path/hash reference produced before factory
    construction.  It is never synthesized here, and this adapter does not
    debit or mutate the authority ledger.
    """

    def __init__(self, *, budget_binding, **kwargs):
        if (not isinstance(budget_binding, dict)
                or set(budget_binding) != {"path", "sha256"}
                or not isinstance(budget_binding.get("path"), str)
                or not Path(budget_binding["path"]).is_absolute()
                or not isinstance(budget_binding.get("sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", budget_binding["sha256"])):
            raise EvidenceError("S3 budget binding reference is not sealed")
        self._budget_binding = dict(budget_binding)
        super().__init__(s3_budget_binding_provider=self._provide_budget_binding, **kwargs)

    def run_stage_quality(self, *, evidence, worker_plan, receipts):
        """Expose the parent-held S3 worker through the S3-only adapter."""
        result = run_parent_supervised_quality(
            evidence=evidence, worker_plan=worker_plan, receipts=receipts)
        if (not isinstance(result, dict)
                or result.get("stage_pass_claim") is not False
                or result.get("product_gate0") is not False):
            raise EvidenceError("S3_STAGE_QUALITY_RESULT_PROMOTION_REFUSED")
        return result

    def _provide_budget_binding(self, *, run_id, candidate_sha,
                                authorization_sha256, model_digest,
                                stage_label, owned_run_root,
                                binding_proof, source_identity, tool_sha256):
        """Revalidate the sealed child at the actual profile write boundary."""
        if stage_label not in {"default", "warm"}:
            raise EvidenceError("S3 runtime stage label is not allowlisted")
        if (not isinstance(binding_proof, dict)
                or binding_proof.get("candidate_sha") != candidate_sha
                or binding_proof.get("complete_rehash") is not True
                or not re.fullmatch(r"[0-9a-f]{64}",
                                    binding_proof.get("manifest_sha256", ""))
                or not re.fullmatch(r"[0-9a-f]{40}", candidate_sha)
                or not re.fullmatch(r"[0-9a-f]{64}", authorization_sha256)
                or not re.fullmatch(r"[0-9a-f]{64}", model_digest)
                or not isinstance(source_identity, dict)
                or source_identity.get("candidate_sha") != candidate_sha
                or not isinstance(tool_sha256, dict)
                or any(not re.fullmatch(r"[0-9a-f]{64}", value)
                       for value in tool_sha256.values())):
            raise EvidenceError("S3 profile identity is incomplete")
        source_files = source_identity.get("file_sha256")
        if not isinstance(source_files, dict):
            source_files = source_identity.get("execution_artifact_sha256")
        if (not isinstance(source_files, dict)
                or not re.fullmatch(r"[0-9a-f]{64}",
                                    source_files.get("tools/s3_asset_inventory.py", ""))):
            # This file is imported by the frozen Stage acceptance path.  A
            # candidate without its exact digest is not eligible for a run.
            raise EvidenceError("S3 asset inventory source hash is not bound")
        inventory_path = Path(__file__).resolve().parents[1] / "tools" / "s3_asset_inventory.py"
        try:
            inventory_info = inventory_path.stat(follow_symlinks=False)
            if inventory_path.is_symlink() or inventory_info.st_size > 2 * 1024 * 1024:
                raise EvidenceError("S3 asset inventory source is not a bounded regular file")
            actual_inventory_sha256 = hashlib.sha256(inventory_path.read_bytes()).hexdigest()
        except OSError as error:
            raise EvidenceError("S3 asset inventory source is unavailable") from error
        if source_files["tools/s3_asset_inventory.py"] != actual_inventory_sha256:
            raise EvidenceError("S3 asset inventory source hash differs from candidate")
        try:
            binding, _seal = program_budget.load_binding(self._budget_binding)
            program_budget.validate_config(binding)
        except Exception as error:
            raise EvidenceError("S3 child binding is expired or invalid") from error
        if (binding.get("run_id") != run_id
                or binding.get("candidate_sha") != candidate_sha
                or binding.get("model_digest") != model_digest
                or binding.get("child_sha256") != authorization_sha256
                or binding.get("stage_id") != "V0-S3"
                or not isinstance(owned_run_root, str)
                or not Path(owned_run_root).is_absolute()):
            raise EvidenceError("S3 profile child does not match active runtime")
        # Preserve the exact sealed reference.  NativeRuntime.s3_profile is the
        # accepted profile writer and validates it again before the first write.
        return copy.deepcopy(self._budget_binding)



# The parent's original-evidence reader is deliberately fail-closed on
# platforms without the no-follow/dirfd/nonblocking primitives. This does not
# claim that Linux verification proves native Windows reparse safety.
MAX_SEALED_ORIGINAL_BYTES = 8 * 1024 * 1024

class S3IntegrationError(EvidenceError):
    """Stable refusal raised by the parent evidence owner."""
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason

def canonical_json(value):
    import json
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)

def sha256_bytes(raw):
    return hashlib.sha256(raw).hexdigest()

def _no_follow_open_supported():
    """Whether this platform has the safe opening primitives.

    The originals of a bound root are only ever opened through the
    directory descriptor of their own parent with ``O_NOFOLLOW``.  A
    platform that does not have these primitives is not silently treated
    as if it had them: the caller fails closed and the run stays
    ``NOT_PROVEN``.
    """
    if not hasattr(os, 'O_NOFOLLOW') or not hasattr(os, 'O_DIRECTORY'):
        return False
    return os.open in getattr(os, 'supports_dir_fd', ())

def _non_block_open_supported():
    """Whether this platform has the non blocking opening primitive.

    The final component of a reference is opened with ``O_NONBLOCK`` so
    that a special file - a fifo, a device, a socket - can never block
    the parent on the open itself.  A platform without that flag is not
    silently treated as if it had it: the caller fails closed.
    """
    return hasattr(os, 'O_NONBLOCK') and isinstance(os.O_NONBLOCK, int)

def _safe_open_supported():
    """Whether this platform has every primitive the safe read needs.

    The check is a real capability check and not a promise: the flags
    themselves are handed to the kernel by the opening of the bound root,
    and a kernel that refuses them turns into a refusal of the run.
    """
    return _no_follow_open_supported() and _non_block_open_supported()

def _directory_open_flags():
    """The flags of one safe opening of a directory component."""
    return os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK

def _final_open_flags():
    """The flags of one safe opening of the final component.

    The final component is not opened with ``O_DIRECTORY``: it may be a
    regular file, and the type of whatever it is has to be decided by the
    ``fstat`` of the opened handle.  ``O_NONBLOCK`` keeps a special file
    from blocking this opening.
    """
    return os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK

def _digest_handle(descriptor, limit=MAX_SEALED_ORIGINAL_BYTES):
    """The digest and the length of the bytes of one verified handle.

    The bytes are read from the handle that was opened and verified, so
    the digest and the identity belong to the same object.  There is no
    second, unchecked open of the same path.

    The caller verifies the handle again after this read and re-walks the
    path of the reference from the bound root: a digest alone does not
    prove that the file on the path is still the object that was read.
    """
    digest = hashlib.sha256()
    length = 0
    while True:
        block = os.read(descriptor, 1024 * 1024)
        if not block:
            break
        length += len(block)
        if length > limit:
            raise S3IntegrationError('ORIGINAL_EXCEEDS_BOUND')
        digest.update(block)
    return digest.hexdigest(), length

class ParentOriginalEvidence:
    """The parent's own sealed view of the originals of one run.

    The parent seals the run, candidate and child identity, the sixteen row
    plan, the projection digest and the root identity *before* the worker is
    allowed to send anything.  After the terminal event the parent reads the
    canonical receipt, the source plan and the raw artifacts of the selected
    root itself and records their real lengths and hashes.

    The worker can never replace this list by changing an in-memory return
    value: every entry is read from the parent's own root.

    The originals are opened through the bound root without following a
    link: every component of a reference is opened from the descriptor of
    its own parent with ``O_NOFOLLOW``, so an ancestor that points out of
    the root is refused and not only a link on the artifact itself.  The
    final component is opened with ``O_NONBLOCK`` as well, so a special
    file can never block the parent on the open itself, and the type of
    the object is decided by the ``fstat`` of the opened handle.  The
    digest is computed from the handle that was verified, the handle is
    verified again after the read and the reference is walked again from
    the bound root, so an original that changes during the read is refused
    and the stale seal is never published.  A platform that does not have
    these primitives fails closed and stays ``NOT_PROVEN``.
    """

    def __init__(self, *, run_id, candidate_sha, child_sha256, root, projection_sha256):
        self.run_id = run_id
        self.candidate_sha = candidate_sha
        self.child_sha256 = child_sha256
        self.root = Path(root)
        self.projection_sha256 = projection_sha256
        self.rows = None
        self.plan_sha256 = None
        self.root_identity = None
        self.originals = {}
        self.terminal = None

    def seal_plan(self, rows):
        """Seal the complete sixteen row plan."""
        if not isinstance(rows, list) or len(rows) != 16:
            raise S3IntegrationError('S3_PLAN_INCOMPLETE')
        seen_ordinal = set()
        seen_asset = set()
        sealed = []
        for row in rows:
            if not isinstance(row, dict):
                raise S3IntegrationError('S3_PLAN_ROW_INVALID')
            for key in ('ordinal', 'asset_id', 'media_kind', 'source_sha256', 'source_bytes'):
                if key not in row:
                    raise S3IntegrationError('S3_PLAN_ROW_INVALID')
            ordinal = row['ordinal']
            asset_id = row['asset_id']
            if type(ordinal) is not int or not 1 <= ordinal <= 16 or ordinal in seen_ordinal:
                raise S3IntegrationError('S3_PLAN_ORDINAL_INVALID')
            if not isinstance(asset_id, str) or not asset_id or asset_id in seen_asset:
                raise S3IntegrationError('S3_PLAN_ASSET_INVALID')
            if row['media_kind'] not in ('image', 'video'):
                raise S3IntegrationError('S3_PLAN_MEDIA_KIND_INVALID')
            if not re.fullmatch('[0-9a-f]{64}', str(row['source_sha256'])):
                raise S3IntegrationError('S3_PLAN_SOURCE_SHA_INVALID')
            if type(row['source_bytes']) is not int or row['source_bytes'] <= 0:
                raise S3IntegrationError('S3_PLAN_SOURCE_BYTES_INVALID')
            seen_ordinal.add(ordinal)
            seen_asset.add(asset_id)
            sealed.append({'ordinal': ordinal, 'asset_id': asset_id,
                           'media_kind': row['media_kind'],
                           'source_sha256': row['source_sha256'],
                           'source_bytes': row['source_bytes'],
                           'input_reference': row.get('input_reference')})
        if len(seen_ordinal) != 16:
            raise S3IntegrationError('S3_PLAN_INCOMPLETE')
        self.rows = sealed
        self.plan_sha256 = sha256_bytes(canonical_json(sealed).encode('utf-8'))
        return self.plan_sha256

    def seal_root(self, root_identity):
        """Seal the object identity of the selected root."""
        if (not isinstance(root_identity, (list, tuple)) or len(root_identity) != 2
                or any(type(value) is not int for value in root_identity)):
            raise S3IntegrationError('S3_ROOT_IDENTITY_INVALID')
        self.root_identity = [int(root_identity[0]), int(root_identity[1])]
        return self.root_identity

    def _bound_root_fd(self):
        """Open the bound root and verify its object identity.

        The root is opened without following a link and the identity of the
        opened object is compared with the sealed one.  A root that was
        replaced, that became a link or that vanished is refused here,
        before any original is touched.

        The opening uses the flags of the safe read, so the platform check
        is a real one: the kernel has to accept the flags of the safe
        opening.  A kernel that refuses them fails the run closed.
        """
        if self.root_identity is None:
            raise S3IntegrationError('S3_SELECTED_ROOT_NOT_SEALED')
        if not _safe_open_supported():
            # The platform can not open an artifact of the root without
            # following a link and without blocking on a special file.
            # The run stays NOT_PROVEN instead of claiming that the
            # originals are inside the root.
            raise S3IntegrationError('S3_ORIGINAL_SAFE_OPEN_UNSUPPORTED')
        try:
            descriptor = os.open(self.root, _directory_open_flags())
        except OSError as error:
            if error.errno in (errno.ELOOP, errno.ENOTDIR):
                raise S3IntegrationError('S3_SELECTED_ROOT_REPLACED') from error
            if error.errno in (errno.EINVAL, errno.ENOSYS, errno.EOPNOTSUPP):
                # The kernel refused the safe flags: the platform does not
                # have the primitive and the run fails closed.
                raise S3IntegrationError('S3_ORIGINAL_SAFE_OPEN_UNSUPPORTED') from error
            raise S3IntegrationError('S3_SELECTED_ROOT_UNAVAILABLE') from error
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISDIR(info.st_mode):
                raise S3IntegrationError('S3_SELECTED_ROOT_REPLACED')
            if [info.st_dev, info.st_ino] != list(self.root_identity):
                raise S3IntegrationError('S3_SELECTED_ROOT_REPLACED')
        except BaseException:
            os.close(descriptor)
            raise
        return descriptor

    @staticmethod
    def _reference_parts(relative):
        """The components of one root relative reference."""
        if not isinstance(relative, str) or not relative:
            raise S3IntegrationError('S3_ORIGINAL_REFERENCE_INVALID')
        pure = Path(relative)
        if pure.is_absolute() or '..' in pure.parts:
            raise S3IntegrationError('S3_ORIGINAL_REFERENCE_INVALID')
        parts = [part for part in pure.parts if part != '.']
        if not parts:
            raise S3IntegrationError('S3_ORIGINAL_REFERENCE_INVALID')
        return parts

    @staticmethod
    def _open_error(error, category):
        """The stable refusal of one refused opening."""
        if error.errno == errno.ELOOP:
            return S3IntegrationError('S3_ORIGINAL_REDIRECT_FORBIDDEN:' + category)
        if error.errno == errno.ENOTDIR:
            return S3IntegrationError('S3_ORIGINAL_ANCESTOR_NOT_A_DIRECTORY:' + category)
        return S3IntegrationError('S3_ORIGINAL_UNREADABLE:' + category)

    @staticmethod
    def _is_link(directory, name):
        """Whether one component of a reference is a link.

        The classification never decides whether an artifact is safe: the
        safe opening with ``O_NOFOLLOW`` already refused the artifact.  It
        only names the reason of that refusal.
        """
        try:
            info = os.stat(name, dir_fd=directory, follow_symlinks=False)
        except (OSError, ValueError, NotImplementedError):
            return False
        return stat.S_ISLNK(info.st_mode)

    def _open_inside_root(self, relative, category='original'):
        """Open one artifact of the bound root without following a link.

        Every component of the reference is opened one by one from the
        descriptor of its own parent directory with ``O_NOFOLLOW``.  An
        ancestor that is a link is therefore refused: the artifact is never
        reached through a link, and the bytes that are digested are the
        bytes of the handle that was verified.  There is no pre-check of
        the path and no second, unchecked open of the same path.

        The final component is opened with ``O_NONBLOCK`` as well, so a
        special file can never block this opening.  The type of the object
        is decided by the ``fstat`` of the opened handle and never by a
        pre-check of the path.

        The return value is the descriptor of the artifact and the chain
        of the object identities of the root and of every ancestor
        directory of the artifact, in the order they were opened.  The
        chain is the evidence of the path that was walked; the re-check of
        the path after the read walks it again and compares the chains.
        """
        parts = self._reference_parts(relative)
        directory = self._bound_root_fd()
        chain = []
        try:
            root_info = os.fstat(directory)
            chain.append((int(root_info.st_dev), int(root_info.st_ino)))
            for part in parts[:-1]:
                try:
                    child = os.open(part, _directory_open_flags(), dir_fd=directory)
                except OSError as error:
                    if self._is_link(directory, part):
                        raise S3IntegrationError(
                            'S3_ORIGINAL_REDIRECT_FORBIDDEN:' + category) from error
                    raise self._open_error(error, category) from error
                try:
                    info = os.fstat(child)
                    if not stat.S_ISDIR(info.st_mode):
                        raise S3IntegrationError(
                            'S3_ORIGINAL_ANCESTOR_NOT_A_DIRECTORY:' + category)
                except BaseException:
                    os.close(child)
                    raise
                os.close(directory)
                directory = child
                chain.append((int(info.st_dev), int(info.st_ino)))
            try:
                descriptor = os.open(parts[-1], _final_open_flags(), dir_fd=directory)
            except OSError as error:
                if self._is_link(directory, parts[-1]):
                    raise S3IntegrationError(
                        'S3_ORIGINAL_REDIRECT_FORBIDDEN:' + category) from error
                raise self._open_error(error, category) from error
        finally:
            os.close(directory)
        return descriptor, chain

    @staticmethod
    def _not_a_regular_reason(phase, category):
        """The refusal of an artifact that is not a regular file.

        A seal refuses the artifact itself; a re-check refuses it as a
        replaced original, because the sealed original was a regular file
        and this one is not.
        """
        if phase == 'seal':
            return 'ORIGINAL_NOT_A_REGULAR_FILE'
        return 'S3_ORIGINAL_REPLACED:' + category

    def _refuse_a_changed_window(self, before, after, length, category, phase):
        """Refuse an artifact that changed while it was read.

        The handle is verified before the read and verified again after it.
        The identity, the type, the size, the change time and the modify
        time of the object have to be the same before and after, and the
        number of bytes that were consumed has to be the size of the
        object.  A rewrite of the same length, a rewrite of the same
        bytes, a growth, a truncation and a replaced object are all
        refused here.
        """
        if not stat.S_ISREG(after.st_mode):
            raise S3IntegrationError(self._not_a_regular_reason(phase, category))
        if (int(after.st_dev), int(after.st_ino)) != (int(before.st_dev), int(before.st_ino)):
            raise S3IntegrationError('S3_ORIGINAL_REPLACED:' + category)
        if int(after.st_size) != int(before.st_size):
            raise S3IntegrationError('S3_ORIGINAL_CHANGED:' + category)
        if (int(after.st_ctime_ns) != int(before.st_ctime_ns)
                or int(after.st_mtime_ns) != int(before.st_mtime_ns)):
            raise S3IntegrationError('S3_ORIGINAL_CHANGED:' + category)
        if int(length) != int(before.st_size):
            raise S3IntegrationError('S3_ORIGINAL_CHANGED:' + category)

    def _refuse_a_changed_path(self, relative, chain, before, category):
        """Refuse an artifact whose path does not lead to it any more.

        The reference is walked a second time from the bound root after the
        digest.  The root, every ancestor and the artifact itself have to
        be the very objects of the first walk, compared by the identity of
        the *handles* that were opened: the verified handle of the
        artifact and the handle of the second walk.  The comparison never
        falls back to a ``lstat`` of the path and a plain open of it.
        """
        descriptor, second = self._open_inside_root(relative, category)
        try:
            try:
                info = os.fstat(descriptor)
            except OSError as error:
                raise S3IntegrationError('S3_ORIGINAL_UNREADABLE:' + category) from error
        finally:
            os.close(descriptor)
        if second != chain:
            # The root or one of the ancestors is not the object that was
            # walked: the path of the artifact is a different path now.
            raise S3IntegrationError('S3_ORIGINAL_REPLACED:' + category)
        if not stat.S_ISREG(info.st_mode):
            raise S3IntegrationError('S3_ORIGINAL_REPLACED:' + category)
        if (int(info.st_dev), int(info.st_ino)) != (int(before.st_dev), int(before.st_ino)):
            raise S3IntegrationError('S3_ORIGINAL_REPLACED:' + category)

    def _read_original_safely(self, relative, category, *, phase, expected=None):
        """Read one original through one verified handle, with one check.

        This is the one procedure that seals an original and that re-checks
        a sealed one.  The handle is verified before the read, the digest is
        taken from that very handle, the handle is verified again after the
        read and the reference is walked again from the bound root.  A
        change of the artifact during the read window, a change of the path
        of the artifact during the read window and a change of the root or
        of an ancestor during the read window are all refused, so a stale
        seal is never published as a verified original.

        ``expected`` is the sealed entry of a re-check.  The identity of the
        object is compared with the sealed one first: an object that is not
        the sealed one is a replaced original, whatever happened to it
        since the seal.

        The boundary of the check is the window between the verified
        opening and the end of the digest of that handle, plus the re-walk
        that follows it.  It is not a claim about a later change and it is
        not an atomic snapshot of a batch.
        """
        try:
            descriptor, chain = self._open_inside_root(relative, category)
        except ValueError as error:
            raise S3IntegrationError('S3_ORIGINAL_REFERENCE_INVALID') from error
        try:
            try:
                before = os.fstat(descriptor)
            except OSError as error:
                raise S3IntegrationError('S3_ORIGINAL_UNREADABLE:' + category) from error
            if not stat.S_ISREG(before.st_mode):
                raise S3IntegrationError(self._not_a_regular_reason(phase, category))
            if before.st_size > MAX_SEALED_ORIGINAL_BYTES:
                raise S3IntegrationError('ORIGINAL_EXCEEDS_BOUND:' + category)
            try:
                digest, length = _digest_handle(descriptor, MAX_SEALED_ORIGINAL_BYTES)
                after = os.fstat(descriptor)
            except OSError as error:
                raise S3IntegrationError('S3_ORIGINAL_UNREADABLE:' + category) from error
        finally:
            os.close(descriptor)
        observed = {'sha256': digest, 'bytes': int(length),
                    'identity': [int(before.st_dev), int(before.st_ino)],
                    'change_time_ns': int(before.st_ctime_ns),
                    'modify_time_ns': int(before.st_mtime_ns),
                    'size': int(before.st_size)}
        if expected is not None:
            self._compare_identity_with_the_seal(expected, observed, category)
        self._refuse_a_changed_window(before, after, length, category, phase)
        self._refuse_a_changed_path(relative, chain, before, category)
        if expected is not None:
            self._compare_content_with_the_seal(expected, observed, category)
        return observed

    def _seal_one(self, reference, category):
        """Read one original through its verified handle and seal it."""
        observed = self._read_original_safely(reference, category, phase='seal')
        return {'reference': reference, 'sha256': observed['sha256'],
                'bytes': observed['bytes'], 'identity': observed['identity'],
                'change_time_ns': observed['change_time_ns'],
                'modify_time_ns': observed['modify_time_ns'],
                'size': observed['size']}

    def seal_originals(self, *, canonical, source_plan, raw=()):
        """Read the real originals of the selected root and seal their bytes.

        ``canonical`` and ``source_plan`` are root relative references of the
        canonical receipt and of the sealed source plan.  ``raw`` is the
        sequence of the root relative raw artifact references.  A missing,
        foreign, redirected or changed original is refused; it is never
        recorded as an empty result.

        Every artifact is opened through the bound root without following a
        link, so an ancestor that points out of the root is refused as well
        and not only a link on the artifact itself.

        The seal is published as a whole or not at all: a refusal in the
        middle of the sequence leaves ``self.originals`` untouched, so a
        partial seal is never published.
        """
        if self.root_identity is None or self.rows is None:
            raise S3IntegrationError('S3_ORIGINALS_NOT_SEALABLE')
        if self.originals:
            raise S3IntegrationError('S3_ORIGINALS_ALREADY_SEALED')
        entries = {}
        for name, references in (('canonical', [canonical]), ('source_plan', [source_plan]),
                                 ('raw', list(raw))):
            sealed = []
            for reference in references:
                sealed.append(self._seal_one(reference, name))
            entries[name] = sealed
        self.originals = entries
        return entries

    @staticmethod
    def _compare_identity_with_the_seal(entry, observed, category):
        """Refuse an original whose object is not the sealed one.

        The identity of the object is the device and the inode number of
        the handle that was opened.  A file that was replaced by another
        file with the very same bytes is a different object and is refused
        here.
        """
        if list(observed['identity']) != list(entry.get('identity', [])):
            raise S3IntegrationError('S3_ORIGINAL_REPLACED:' + category)

    @staticmethod
    def _compare_content_with_the_seal(entry, observed, category):
        """Refuse an original whose state is not the sealed one.

        The change time, the modify time, the size, the length and the
        digest have to be the sealed ones.  The change time of the object
        is part of its identity: a file that was replaced by another file
        with the very same bytes can reuse the number of the object on
        some file systems, and the change time still tells the two apart.
        A different change time or a different modify time is therefore a
        replaced original; a different size, length or digest is a changed
        original.
        """
        if (int(observed['change_time_ns']) != int(entry.get('change_time_ns', -1))
                or int(observed['modify_time_ns']) != int(entry.get('modify_time_ns', -1))):
            raise S3IntegrationError('S3_ORIGINAL_REPLACED:' + category)
        if int(observed['size']) != int(entry.get('size', entry.get('bytes', -1))) \
                or int(observed['bytes']) != int(entry['bytes']) \
                or observed['sha256'] != entry['sha256']:
            raise S3IntegrationError('S3_ORIGINAL_CHANGED:' + category)

    def verify_originals(self):
        """Re-read every sealed original through its verified handle.

        The re-check is independent of the seal: it opens the artifact
        again, compares the object identity, the length and the digest with
        the sealed values and refuses every difference.  The identity of the
        root is not the identity of the originals: a replaced, rewritten,
        vanished or redirected original is refused even when the root is
        still the sealed one.

        The re-check uses the same safe reading procedure as the seal, so
        an original that changes *while* it is read is refused as well and
        the stale seal is never published as a verified manifest.
        """
        if not self.originals:
            raise S3IntegrationError('S3_ORIGINALS_NOT_SEALED')
        self.verify_selected_root()
        checked = []
        for category, entries in self.originals.items():
            for entry in entries:
                observed = self._read_original_safely(entry['reference'], category,
                                                      phase='verify', expected=entry)
                checked.append({'category': category, 'reference': entry['reference'],
                                'sha256': observed['sha256'], 'bytes': observed['bytes'],
                                'identity': observed['identity']})
        return {'root': str(self.root), 'identity': list(self.root_identity),
                'checked': checked, 'verified': True}

    def verify_selected_root(self, root=None):
        """Re-check that the selected root is still the sealed root.

        The root is opened without following a link and the identity of the
        opened object is compared with the sealed one.  A root that was
        archived and migrated is *not* accepted silently: the caller has to
        keep the migration blocked until it is proven.
        """
        target = self.root if root is None else Path(root)
        if str(target) != str(self.root):
            raise S3IntegrationError('S3_SELECTED_ROOT_MISMATCH')
        if self.root_identity is None:
            raise S3IntegrationError('S3_SELECTED_ROOT_NOT_SEALED')
        descriptor = self._bound_root_fd()
        os.close(descriptor)
        return {'root': str(target), 'identity': list(self.root_identity)}

    def manifest(self):
        """The parent's own manifest of the sealed originals.

        The manifest is the consumption boundary of the originals: it calls
        the re-check of the root and of every original before it hands the
        document out.  A manifest that would be built from a root whose
        originals changed, vanished or were redirected is refused instead of
        being written from the stale seal.
        """
        if self.rows is None or self.root_identity is None:
            raise S3IntegrationError('S3_ORIGINALS_NOT_SEALED')
        reverification = self.verify_originals()
        return {
            'kind': 'lvw.s3-parent-originals/1',
            'run_id': self.run_id,
            'candidate_sha': self.candidate_sha,
            'child_sha256': self.child_sha256,
            'projection_sha256': self.projection_sha256,
            'plan_sha256': self.plan_sha256,
            'row_count': len(self.rows),
            'root': str(self.root),
            'root_identity': list(self.root_identity),
            'originals': self.originals,
            'reverification': reverification,
            'original_open_primitive': 'no_follow_dirfd_nonblock',
            'original_read_boundary': ('verified_open_to_digest_end_then_path_rewalk'),
            'stage_pass_claim': False,
            'product_gate0': False,
            'real_execution_performed': False,
        }


def seal_parent_quality_outputs(*, evidence, supervisor):
    """Consume only the parent-verified terminal and seal this run's originals.

    The caller must pass the ParentSupervisor instance that held the original
    process handle and re-read terminal bytes from the bound run root. This
    function independently loads the
    published QualityPhase receipt, validates its source-plan seal, binds all
    available raw artifacts, and returns a manifest only after a second
    parent-owner verification. It never infers cleanup or product PASS.
    """
    from tools.v0_s3_quality_phase import load_published_execution_receipt, load_source_plan
    from tools.v0_s3_supervisor import ParentSupervisor, SupervisionProtocol

    if not isinstance(evidence, ParentOriginalEvidence):
        raise EvidenceError("S3_PARENT_ORIGINAL_OWNER_REQUIRED")
    if (not isinstance(supervisor, ParentSupervisor)
            or getattr(supervisor, "_terminal_verified", False) is not True
            or not isinstance(getattr(supervisor, "protocol", None), SupervisionProtocol)
            or supervisor.protocol.terminal is not True
            or supervisor.protocol.row_finished != set(range(1, 17))
            or supervisor.process is None
            or supervisor.process.poll() is None
            or supervisor.process.returncode != 0):
        raise EvidenceError("S3_PARENT_SUPERVISOR_TERMINAL_UNPROVEN")
    terminal_receipt = getattr(supervisor, "terminal_receipt", None)
    if (not isinstance(terminal_receipt, dict)
            or set(terminal_receipt) != {"reference", "bytes", "sha256", "read_by_parent"}
            or terminal_receipt.get("reference") != "temp/s3-quality/qd-receipt.json"
            or type(terminal_receipt.get("bytes")) is not int
            or not 1 <= terminal_receipt["bytes"] <= MAX_SEALED_ORIGINAL_BYTES
            or not re.fullmatch(r"[0-9a-f]{64}", str(terminal_receipt.get("sha256", "")))
            or terminal_receipt.get("read_by_parent") is not True):
        raise EvidenceError("S3_PARENT_TERMINAL_RECEIPT_INVALID")
    if evidence.rows is None or len(evidence.rows) != 16:
        raise EvidenceError("S3_PARENT_PLAN_NOT_SEALED")

    phase_root = evidence.root / "temp" / "s3-quality"
    published = load_published_execution_receipt(phase_root)
    for key, expected in (("run_id", evidence.run_id),
                          ("candidate_sha", evidence.candidate_sha),
                          ("authorization_sha256", evidence.child_sha256),
                          ("projection_sha256", evidence.projection_sha256)):
        if published.get(key) != expected:
            raise EvidenceError("S3_PARENT_CANONICAL_BINDING_MISMATCH:" + key)
    source_plan = published.get("source_plan")
    if (not isinstance(source_plan, dict)
            or source_plan.get("path") != "qd-source-plan.json"):
        raise EvidenceError("S3_PARENT_SOURCE_PLAN_REFERENCE_INVALID")
    sealed_rows = load_source_plan(phase_root, published)
    if len(sealed_rows) != 16:
        raise EvidenceError("S3_PARENT_SOURCE_PLAN_ROW_COUNT_INVALID")
    expected_rows = []
    for row in sealed_rows:
        expected_rows.append({key: row.get(key) for key in
                              ("ordinal", "asset_id", "media_kind", "source_sha256",
                               "source_bytes", "input_reference")})
    if expected_rows != evidence.rows:
        raise EvidenceError("S3_PARENT_SOURCE_PLAN_DIFFERS_FROM_PRESEALED_PLAN")

    raw_references = []
    canonical_rows = published.get("rows")
    if not isinstance(canonical_rows, list) or len(canonical_rows) != 16:
        raise EvidenceError("S3_PARENT_CANONICAL_ROW_COUNT_INVALID")
    for row in canonical_rows:
        if not isinstance(row, dict):
            raise EvidenceError("S3_PARENT_CANONICAL_ROW_INVALID")
        for key in ("raw_artifact", "error_raw_artifact", "error_frame_raw_artifact"):
            reference = row.get(key)
            if reference is not None:
                if not isinstance(reference, str) or not reference:
                    raise EvidenceError("S3_PARENT_RAW_REFERENCE_INVALID")
                if ("\\" in reference or Path(reference).is_absolute()
                        or ".." in Path(reference).parts or any(
                            part in {"", "."} for part in Path(reference).parts)):
                    raise EvidenceError("S3_PARENT_RAW_REFERENCE_INVALID")
                raw_references.append("temp/s3-quality/" + reference)
    if len(raw_references) != len(set(raw_references)):
        raise EvidenceError("S3_PARENT_RAW_REFERENCE_DUPLICATED")

    evidence.seal_originals(canonical="temp/s3-quality/qd-receipt.json",
        source_plan="temp/s3-quality/" + source_plan["path"], raw=raw_references)
    manifest = evidence.manifest()
    canonical = manifest["originals"]["canonical"]
    if (len(canonical) != 1
            or canonical[0]["bytes"] != terminal_receipt["bytes"]
            or canonical[0]["sha256"] != terminal_receipt["sha256"]):
        raise EvidenceError("S3_PARENT_TERMINAL_ORIGINAL_MISMATCH")
    return manifest


def empty_s3_cases():
    """Return the immutable product denominator in a non-passing state."""
    return {case: "NOT_RUN" for case in S3_CASES}


def _aggregate_receipt_status(receipt):
    if receipt is None:
        return "NOT_RUN", "RECEIPT_MISSING"
    if not isinstance(receipt, dict):
        return "NOT_RUN", "RECEIPT_NOT_A_DOCUMENT"
    if receipt.get("kind") != AGGREGATE_RECEIPT_KIND:
        return "NOT_RUN", "RECEIPT_KIND_NOT_ACCEPTED"
    status = receipt.get("status")
    if status not in ("PASS", "FAIL", "BLOCKED", "NOT_RUN"):
        return "NOT_RUN", "RECEIPT_STATUS_INVALID"
    if receipt.get("stage_pass_claim") is not False:
        return "BLOCKED", "RECEIPT_STAGE_PASS_CLAIM_INVALID"
    return status, None


def aggregate_twelve_keys(*, receipts, binding):
    """Summarize the immutable V0-A01..A12 denominator without signing a gate.

    Callers must supply original receipts already collected and verified by
    the parent evidence owner. This function only classifies those receipts;
    it never fabricates them, accepts a prior S2 case map as a substitute, or
    claims that parent verification/product execution occurred.
    """
    if not isinstance(receipts, dict) or set(receipts) - S3_RECEIPT_NAMES:
        raise EvidenceError("S3 aggregate receipt set is invalid")
    if (not isinstance(binding, dict)
            or set(binding) != {"run_id", "candidate_sha", "authorization_sha256"}
            or not isinstance(binding["run_id"], str) or not binding["run_id"]
            or not re.fullmatch(r"[0-9a-f]{40}", str(binding["candidate_sha"]))
            or not re.fullmatch(r"[0-9a-f]{64}", str(binding["authorization_sha256"]))):
        raise EvidenceError("S3 aggregate binding is invalid")

    keys = {}
    for case_id in S3_CASES:
        status = "PASS"
        reasons = []
        for name in S3_RECEIPT_REQUIREMENTS[case_id]:
            receipt = receipts.get(name)
            state, reason = _aggregate_receipt_status(receipt)
            if reason:
                reasons.append(f"{name}:{reason}")
            if state == "FAIL":
                status = "FAIL"
            elif state == "BLOCKED" and status != "FAIL":
                status = "BLOCKED"
            elif state == "NOT_RUN" and status == "PASS":
                status = "NOT_RUN"
            if isinstance(receipt, dict) and (
                    receipt.get("run_id") != binding["run_id"]
                    or receipt.get("candidate_sha") != binding["candidate_sha"]
                    or receipt.get("authorization_sha256") != binding["authorization_sha256"]):
                if status in {"PASS", "BLOCKED"}:
                    status = "FAIL"
                reasons.append(f"{name}:BINDING_MISMATCH")

        for name, proof_key, stable_reason in (
                ("a06_isolation", "real_isolation", "REAL_ISOLATION_UNPROVEN"),
                ("independent_score", "independent", "INDEPENDENT_SCORE_MISSING")):
            receipt = receipts.get(name)
            if (name in S3_RECEIPT_REQUIREMENTS[case_id]
                    and isinstance(receipt, dict) and receipt.get(proof_key) is not True):
                if status != "FAIL":
                    status = "BLOCKED"
                reasons.append(f"{name}:{stable_reason}")

        cleanup = receipts.get("cleanup")
        if (isinstance(cleanup, dict)
                and cleanup.get("kind") == AGGREGATE_RECEIPT_KIND
                and cleanup.get("cleanup_proven") is not True):
            if status != "FAIL":
                status = "BLOCKED"
            reasons.append("cleanup:CLEANUP_UNPROVEN")
        keys[case_id] = {
            "key": case_id,
            "status": status,
            "required_receipts": list(S3_RECEIPT_REQUIREMENTS[case_id]),
            "reasons": sorted(set(reasons)),
            "stage_pass_claim": False,
            "product_gate0": False,
        }

    statuses = [row["status"] for row in keys.values()]
    cleanup = receipts.get("cleanup")
    cleanup_proven = (isinstance(cleanup, dict)
        and cleanup.get("kind") == AGGREGATE_RECEIPT_KIND
        and cleanup.get("cleanup_proven") is True
        and cleanup.get("run_id") == binding["run_id"]
        and cleanup.get("candidate_sha") == binding["candidate_sha"])
    return {
        "kind": "lvw.s3-twelve-key-summary/1",
        "run_id": binding["run_id"],
        "candidate_sha": binding["candidate_sha"],
        "authorization_sha256": binding["authorization_sha256"],
        "keys": keys,
        "key_count": len(keys),
        "pass_count": statuses.count("PASS"),
        "fail_count": statuses.count("FAIL"),
        "blocked_count": statuses.count("BLOCKED"),
        "not_run_count": statuses.count("NOT_RUN"),
        "cleanup_receipt_required": True,
        "cleanup_proven": bool(cleanup_proven),
        "old_s2_nine_keys_accepted_as_green": False,
        "old_s2_submissions_accepted_as_budget": False,
        "synthetic_fixtures_count_as_product_pass": False,
        "stage_pass_claim": False,
        "product_gate0": False,
        "real_execution_performed": False,
    }


def summarize_parent_verified_run(*, evidence, supervisor, receipts, binding):
    """Join the verified parent-original manifest to the fixed S3 denominator.

    ``receipts`` must still come from their respective verified owners; this
    coordinator does not synthesize A01-A12 evidence. The returned summary
    carries the hash of the parent manifest it consumed and never promotes a
    product Gate0 or Stage PASS.
    """
    if (not isinstance(evidence, ParentOriginalEvidence)
            or not isinstance(binding, dict)
            or binding != {"run_id": evidence.run_id,
                           "candidate_sha": evidence.candidate_sha,
                           "authorization_sha256": evidence.child_sha256}):
        raise EvidenceError("S3_PARENT_AGGREGATION_BINDING_MISMATCH")
    manifest = seal_parent_quality_outputs(evidence=evidence, supervisor=supervisor)
    summary = aggregate_twelve_keys(receipts=receipts, binding=binding)
    summary["parent_originals_manifest_sha256"] = sha256_bytes(
        canonical_json(manifest).encode("utf-8"))
    summary["parent_originals_verified"] = True
    return summary


def run_parent_supervised_quality(*, evidence, worker_plan, receipts):
    """Run the sealed fixed worker through the coordinator's parent boundary.

    This is the explicit S3 integration entry: the caller supplies the already
    sealed parent originals and a worker context plan, while this owner binds
    that context to the same run/root/16-row projection, constructs only the
    fixed production worker command, retains the ParentSupervisor handle, and
    joins the parent-read originals to the twelve-key summary after a verified
    terminal. It never prepares services or claims their cleanup, and it never
    promotes the result to product Gate0 or Stage PASS.

    The function is intentionally not called by an S2 sequence or an implicit
    module entrypoint. Real invocation remains blocked until the S3 execution
    packet supplies its finite admission and runtime owner evidence.
    """
    plan_keys = {
        "python_path", "python_sha256", "context_path", "context_sha256",
        "worker_sha256", "child_deadline", "phase_timeout_seconds",
        "history_timeout_seconds", "grace_seconds",
    }
    if (not isinstance(evidence, ParentOriginalEvidence)
            or not isinstance(worker_plan, dict)
            or set(worker_plan) != plan_keys
            or not isinstance(evidence.rows, list) or len(evidence.rows) != 16
            or evidence.root_identity is None or evidence.plan_sha256 is None):
        raise S3IntegrationError("S3_PARENT_WORKER_PLAN_INCOMPLETE")
    if (worker_plan.get("phase_timeout_seconds") != 10800
            or worker_plan.get("history_timeout_seconds") != 600
            or type(worker_plan.get("child_deadline")) not in (int, float)
            or type(worker_plan.get("grace_seconds")) not in (int, float)
            or worker_plan.get("grace_seconds") != 5.0
            or not math.isfinite(worker_plan["child_deadline"])
            or not 0 < worker_plan["child_deadline"] - time.monotonic() <= 21600
            or not isinstance(worker_plan.get("python_path"), str)
            or not Path(worker_plan["python_path"]).is_absolute()
            or any(not isinstance(worker_plan.get(key), str)
                   or not re.fullmatch(r"[0-9a-f]{64}", worker_plan[key])
                   for key in ("python_sha256", "context_sha256", "worker_sha256"))
            or not isinstance(worker_plan.get("context_path"), str)
            or not Path(worker_plan["context_path"]).is_absolute()):
        raise S3IntegrationError("S3_PARENT_WORKER_DEADLINE_PROFILE_INVALID")
    binding = {"run_id": evidence.run_id,
               "candidate_sha": evidence.candidate_sha,
               "authorization_sha256": evidence.child_sha256}
    try:
        from tools.v0_s3_quality_worker import WorkerContext
        from tools.v0_s3_supervisor import ParentSupervisor

        context_path = worker_plan["context_path"]
        context_sha256 = worker_plan["context_sha256"]
        context = WorkerContext.load(context_path, context_sha256)
        context_value = context.value
        context_root_info = context.root.stat(follow_symlinks=False)
        if (context_value.get("run_id") != evidence.run_id
                or context_value.get("candidate_sha") != evidence.candidate_sha
                or context_value.get("authorization_sha256") != evidence.child_sha256
                or context.root.resolve(strict=True) != evidence.root.resolve(strict=True)
                or context_value.get("root_identity") != list(evidence.root_identity)
                or [context_root_info.st_dev, context_root_info.st_ino]
                    != list(evidence.root_identity)
                or context_value.get("projection_sha256") != evidence.projection_sha256):
            raise S3IntegrationError("S3_PARENT_WORKER_CONTEXT_BINDING_MISMATCH")
        runtime_binding = context.read_json("binding_path", "binding_sha256")
        if (not isinstance(runtime_binding, dict)
                or runtime_binding.get("run_id") != evidence.run_id
                or runtime_binding.get("candidate_sha") != evidence.candidate_sha
                or runtime_binding.get("child_sha256") != evidence.child_sha256
                or runtime_binding.get("stage_id") != "V0-S3"):
            raise S3IntegrationError("S3_PARENT_WORKER_RUNTIME_BINDING_MISMATCH")

        worker_path = Path(__file__).with_name("v0_s3_quality_worker.py").resolve(strict=True)
        if worker_path.is_symlink():
            raise S3IntegrationError("S3_FIXED_WORKER_SOURCE_INVALID")
        worker_fd = os.open(worker_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            worker_before = os.fstat(worker_fd)
            if (not stat.S_ISREG(worker_before.st_mode)
                    or worker_before.st_size > 2 * 1024 * 1024):
                raise S3IntegrationError("S3_FIXED_WORKER_SOURCE_INVALID")
            worker_digest = hashlib.sha256()
            worker_bytes = 0
            while True:
                block = os.read(worker_fd, 64 * 1024)
                if not block:
                    break
                worker_bytes += len(block)
                if worker_bytes > 2 * 1024 * 1024:
                    raise S3IntegrationError("S3_FIXED_WORKER_SOURCE_INVALID")
                worker_digest.update(block)
            worker_after = os.fstat(worker_fd)
        finally:
            os.close(worker_fd)
        if ((worker_before.st_dev, worker_before.st_ino, worker_before.st_size,
             worker_before.st_mtime_ns)
                != (worker_after.st_dev, worker_after.st_ino, worker_after.st_size,
                    worker_after.st_mtime_ns)
                or worker_digest.hexdigest() != worker_plan["worker_sha256"]):
            raise S3IntegrationError("S3_FIXED_WORKER_SOURCE_DRIFT")

        python_path = worker_plan["python_path"]
        if not isinstance(python_path, str) or not Path(python_path).is_absolute():
            raise S3IntegrationError("S3_PARENT_PYTHON_PATH_INVALID")
        row_plan = [{"ordinal": row["ordinal"], "asset_id": row["asset_id"]}
                    for row in evidence.rows]
        if [row["ordinal"] for row in row_plan] != list(range(1, 17)):
            raise S3IntegrationError("S3_PARENT_WORKER_ROW_ORDER_INVALID")
        supervisor = ParentSupervisor(
            run_id=evidence.run_id,
            candidate_sha=evidence.candidate_sha,
            authorization_sha256=evidence.child_sha256,
            row_plan=row_plan,
            python_path=python_path,
            python_sha256=worker_plan["python_sha256"],
            worker_path=str(worker_path),
            worker_sha256=worker_plan["worker_sha256"],
            context_path=context_path,
            context_sha256=context_sha256,
            root=str(evidence.root),
            root_identity=evidence.root_identity,
            journal_path=str(evidence.root / "temp" / "s3-supervision" / "journal.jsonl"),
            child_deadline=worker_plan["child_deadline"],
            phase_timeout_seconds=worker_plan["phase_timeout_seconds"],
            history_timeout_seconds=worker_plan["history_timeout_seconds"],
            grace_seconds=worker_plan["grace_seconds"],
        )
        worker_result = supervisor.run()
        if (worker_result.get("decision") != "WORKER_TERMINAL_RECEIPT_VERIFIED_NOT_STAGE_PASS"
                or worker_result.get("exit_code") != 0
                or supervisor._terminal_verified is not True):
            raise S3IntegrationError("S3_PARENT_WORKER_TERMINAL_NOT_VERIFIED")
        summary = summarize_parent_verified_run(
            evidence=evidence, supervisor=supervisor, receipts=receipts,
            binding=binding)
        if (not isinstance(summary, dict)
                or summary.get("kind") != "lvw.s3-twelve-key-summary/1"
                or summary.get("key_count") != 12
                or summary.get("parent_originals_verified") is not True
                or summary.get("stage_pass_claim") is not False
                or summary.get("product_gate0") is not False):
            raise S3IntegrationError("S3_PARENT_WORKER_SUMMARY_NOT_BOUNDED")
        return {
            "kind": "lvw.s3-parent-supervised-quality/1",
            "run_id": evidence.run_id,
            "candidate_sha": evidence.candidate_sha,
            "authorization_sha256": evidence.child_sha256,
            "worker": worker_result,
            "summary": summary,
            "external_native_cleanup": "UNPROVEN",
            "stage_pass_claim": False,
            "product_gate0": False,
        }
    except S3IntegrationError:
        raise
    except Exception as error:
        raise S3IntegrationError(
            "S3_PARENT_SUPERVISED_QUALITY_FAILED:" + type(error).__name__) from error


