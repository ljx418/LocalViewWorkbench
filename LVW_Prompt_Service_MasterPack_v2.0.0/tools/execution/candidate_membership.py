"""Derive the complete candidate input set from a named Git tree.

The membership authority lives here and is shared by the new sealer and the
new profile:

* the required set comes from the named commit's own tree. It is never
  derived from the working tree, so a deleted tracked asset cannot quietly
  disappear from the comparison;
* the expected set and the manifest set must be exactly equal before any byte
  is compared;
* every member is then checked for blob type, digest and working bytes.
  Duplicates, extras, missing members, symlinks, submodules, out-of-bounds
  paths and incomplete Git objects are refused;
* the actual selected working directories are scanned on their own, so an
  untracked file inside a selected root and an alias of a member or of a
  parent directory are refused as well;
* the actual scan fails closed: a selected subtree that cannot be
  enumerated is a refusal and never a silent omission, and the working root
  and every one of its ancestors may never be an alias;
* the Git that will really run is the Git of the root ACK. It is never taken
  from an ambient search order when the ACK bound one;
* a required root that is empty, or a fixed member that does not exist, is a
  refusal. An empty set is never "equal" to an empty expectation.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

SHA_RE = re.compile(r"[0-9a-f]{40}")
REGULAR_MODES = ("100644", "100755")

BACKEND_APP = "lvw/backend/app"
FRONTEND_DIST = "lvw/frontend/dist"
TEMPLATES = "templates"
BRIDGE = "LVW_V0_RuntimePatch/custom_nodes/lvw_v0_bridge"
SAMPLE = "reports/unified-media/dev-image.png"

# root -> suffix rule. Every entry under a root is a tracked blob of the
# named tree; the suffix rule selects the tracked source of that root.
RULES = (
    ("backend_app", BACKEND_APP, (".py",)),
    ("frontend_dist", FRONTEND_DIST, ()),
    ("templates", TEMPLATES, (".txt",)),
    ("bridge", BRIDGE, (".py",)),
)


class MembershipError(ValueError):
    """The candidate membership is not provable. Never a partial pass."""


def _git_executable(git=None):
    """The Git that will really run.

    The root ACK binds the Git of the run. It is never taken from an ambient
    search order when the ACK bound one.
    """
    value = git or shutil.which("git")
    if not value:
        raise MembershipError("GIT_EXECUTABLE_ABSENT")
    return str(value)


def _git(root, *args, stdin=None, timeout=30, git=None):
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.run([_git_executable(git), "-C", str(root), *args], input=stdin, check=True,
                          capture_output=True, env=env, timeout=timeout).stdout


def commit_type(root, candidate_sha, git=None) -> str:
    """The named object must be a commit, never a tree or a blob."""
    if not isinstance(candidate_sha, str) or not SHA_RE.fullmatch(candidate_sha):
        raise MembershipError("CANDIDATE_NOT_A_COMMIT_NAME")
    try:
        value = _git(root, "cat-file", "-t", candidate_sha, git=git).decode().strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
        raise MembershipError("CANDIDATE_OBJECT_INCOMPLETE") from error
    if value != "commit":
        raise MembershipError("CANDIDATE_NOT_A_COMMIT")
    return value


def _repo_root(root, git=None) -> Path:
    """The repository root. Every later git call is anchored there."""
    try:
        value = _git(root, "rev-parse", "--show-toplevel", git=git).decode().strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
        raise MembershipError("CANDIDATE_REPOSITORY_UNREADABLE") from error
    if not value:
        raise MembershipError("CANDIDATE_REPOSITORY_UNREADABLE")
    return Path(value)


def repository_git_dir(root, git=None) -> str:
    """The Git directory of the repository that will really run.

    The root ACK binds it and the sealer and the profile compare it with the
    actual repository before any output, claim, reservation or start.
    """
    try:
        value = _git(root, "rev-parse", "--absolute-git-dir", git=git).decode().strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
        raise MembershipError("CANDIDATE_REPOSITORY_UNREADABLE") from error
    if not value:
        raise MembershipError("CANDIDATE_REPOSITORY_UNREADABLE")
    return value


def tree_entries(root, candidate_sha, prefix="", git=None) -> dict:
    """Every leaf of the named tree under the package prefix.

    The enumeration is anchored at the repository root and uses full names, so
    the result never depends on the current working directory.
    """
    if prefix and not prefix.endswith("/"):
        prefix += "/"
    repo = _repo_root(root, git=git)
    try:
        raw = _git(repo, "ls-tree", "-r", "-z", "--full-name", candidate_sha, git=git)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
        raise MembershipError("CANDIDATE_TREE_UNREADABLE") from error
    entries = {}
    for chunk in raw.split(b"\0"):
        if not chunk:
            continue
        try:
            header, path = chunk.split(b"\t", 1)
            mode, kind, oid = header.decode().split()
        except ValueError as error:
            raise MembershipError("CANDIDATE_TREE_MALFORMED") from error
        name = path.decode("utf-8", "surrogateescape")
        if prefix:
            if not name.startswith(prefix):
                continue
            name = name[len(prefix):]
        if name in entries:
            raise MembershipError("CANDIDATE_DUPLICATE_MEMBER")
        entries[name] = {"mode": mode, "type": kind, "oid": oid}
    return entries


def required_paths(entries: dict, extras=(), sample: str = SAMPLE) -> list:
    """The complete expected membership of one candidate."""
    required = []
    for name, root, suffixes in RULES:
        selected = sorted(path for path in entries
                          if path.startswith(root + "/")
                          and (not suffixes or path.endswith(suffixes)))
        if not selected:
            raise MembershipError("REQUIRED_ROOT_EMPTY:" + root)
        required.extend(selected)
    for path in extras:
        if path not in entries:
            raise MembershipError("EXPLICIT_MEMBER_MISSING:" + path)
        required.append(path)
    if sample is not None:
        if sample not in entries:
            raise MembershipError("FIXED_SAMPLE_MISSING:" + sample)
        required.append(sample)
    unique = sorted(set(required))
    if len(unique) != len(required):
        raise MembershipError("CANDIDATE_DUPLICATE_MEMBER")
    return unique


def _check_regular(entries: dict, path: str) -> None:
    entry = entries.get(path)
    if entry is None:
        raise MembershipError("MEMBER_NOT_IN_CANDIDATE_TREE:" + path)
    if entry["type"] != "blob" or entry["mode"] not in REGULAR_MODES:
        raise MembershipError("MEMBER_NOT_A_REGULAR_BLOB:" + path)


def compare_membership(expected, manifest_paths) -> None:
    """The expected set and the manifest set must be exactly the same."""
    if len(manifest_paths) != len(set(manifest_paths)):
        raise MembershipError("MANIFEST_DUPLICATE_MEMBER")
    expected_set = set(expected)
    manifest_set = set(manifest_paths)
    missing = sorted(expected_set - manifest_set)
    extra = sorted(manifest_set - expected_set)
    if missing:
        raise MembershipError("MANIFEST_MISSING_MEMBER:" + ",".join(missing))
    if extra:
        raise MembershipError("MANIFEST_EXTRA_MEMBER:" + ",".join(extra))


def _alias_components(path):
    """Every component of a path, from the top of the tree down to it."""
    current = Path(path)
    parts = []
    while True:
        parts.append(current)
        parent = current.parent
        if parent == current:
            break
        current = parent
    return list(reversed(parts))


def reject_alias(path, label="WORKING_ROOT_ALIAS") -> None:
    """No component of a path may be a symlink.

    A symlink at the path itself or at any of its ancestors is an alias of
    another location and never the location that was named. The check is
    level by level; the leaf alone is never enough.
    """
    for component in _alias_components(path):
        try:
            alias = component.is_symlink()
        except OSError as error:
            raise MembershipError(label + ":UNREADABLE:" + str(path)) from error
        if alias:
            raise MembershipError(label + ":" + str(path))


def owned_member_path(working_root, relative) -> Path:
    """Every component of a member path stays inside the working root.

    A parent directory that is a symlink, or an alias of a path outside the
    root, is refused. Only the leaf of a member is never enough. The working
    root itself and every one of its ancestors are refused as well: the root
    is the baseline of the comparison and it may never be an alias.
    """
    root = Path(working_root)
    reject_alias(root, "WORKING_ROOT_ALIAS")
    current = root
    for part in Path(relative).parts:
        current = current / part
        if current.is_symlink():
            raise MembershipError("MEMBER_PATH_ALIAS:" + relative)
    try:
        base = root.resolve()
        resolved = (root / relative).resolve()
    except OSError as error:
        raise MembershipError("MEMBER_PATH_UNREADABLE:" + relative) from error
    if resolved != base and base not in resolved.parents:
        raise MembershipError("MEMBER_PATH_OUT_OF_BOUNDS:" + relative)
    return root / relative


def _walk_error(error):
    """An unreadable subtree is a refusal and never a silent omission.

    The default behaviour of ``os.walk`` ignores an unreadable directory.
    An extra code that this account cannot enumerate would then disappear
    from the actual scan and the membership would pass without it.
    """
    filename = getattr(error, "filename", None)
    raise MembershipError("SELECTED_ROOT_UNREADABLE:" + str(filename or ""))


def _selected_working_files(working_root, rule):
    """The actual files of one selected root in the working tree.

    The walk never follows a symlinked directory. A symlinked root or a
    symlinked member is an alias and never a member. A subtree that cannot be
    enumerated is a refusal: it is never skipped silently.
    """
    name, root, suffixes = rule
    base = Path(working_root) / root
    if not base.exists():
        return []
    if base.is_symlink():
        raise MembershipError("SELECTED_ROOT_ALIAS:" + root)
    found = []
    for directory, subdirectories, filenames in os.walk(base, followlinks=False,
                                                       onerror=_walk_error):
        here = Path(directory)
        for sub in subdirectories:
            if (here / sub).is_symlink():
                raise MembershipError("SELECTED_ROOT_ALIAS:" + root + "/" + sub)
        for filename in filenames:
            path = here / filename
            relative = path.relative_to(working_root).as_posix()
            if path.is_symlink():
                raise MembershipError("MEMBER_PATH_ALIAS:" + relative)
            if suffixes and not relative.endswith(suffixes):
                continue
            found.append(relative)
    return sorted(found)


def verify_working_selection(working_root, expected, rules=RULES) -> dict:
    """The actual selected working files are compared with the expected set.

    The expected set comes from the named tree. The working directory is
    scanned on its own, so an untracked file inside a selected root and an
    alias of a member or of a parent directory are both refused. No
    navigation file and no run receipt is added to the source denominator.
    """
    working_root = Path(working_root)
    expected_set = set(expected)
    # The working root is the baseline of every comparison below. It may
    # never be an alias of another location, and neither may any of its
    # ancestors.
    reject_alias(working_root, "WORKING_ROOT_ALIAS")
    scanned = {}
    for rule in rules:
        name, root, suffixes = rule
        actual = set(_selected_working_files(working_root, rule))
        wanted = {path for path in expected_set if path.startswith(root + "/")}
        extra = sorted(actual - wanted)
        if extra:
            raise MembershipError("WORKTREE_EXTRA_MEMBER:" + ",".join(extra))
        missing = sorted(wanted - actual)
        if missing:
            raise MembershipError("WORKTREE_MISSING_MEMBER:" + ",".join(missing))
        scanned[name] = sorted(actual)
    for path in sorted(expected_set):
        owned_member_path(working_root, path)
    return scanned


def _blob_digests(root, candidate_sha, prefix, paths, git=None) -> dict:
    """Content digest of every named blob, read from the named tree."""
    if prefix and not prefix.endswith("/"):
        prefix += "/"
    repo = _repo_root(root, git=git)
    references = b"".join(f"{candidate_sha}:{prefix}{path}\n".encode() for path in paths)
    try:
        payload = _git(repo, "cat-file", "--batch", stdin=references, timeout=60, git=git)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
        raise MembershipError("CANDIDATE_OBJECT_INCOMPLETE") from error
    digests = {}
    offset = 0
    for path in paths:
        end = payload.find(b"\n", offset)
        if end < 0:
            raise MembershipError("CANDIDATE_BATCH_MALFORMED")
        header = payload[offset:end].split()
        if len(header) != 3 or header[1] != b"blob":
            raise MembershipError("CANDIDATE_BLOB_MISSING:" + path)
        size = int(header[2])
        offset = end + 1
        blob = payload[offset:offset + size]
        offset += size
        if payload[offset:offset + 1] != b"\n":
            raise MembershipError("CANDIDATE_BATCH_MALFORMED")
        offset += 1
        digests[path] = hashlib.sha256(blob).hexdigest()
    if offset != len(payload):
        raise MembershipError("CANDIDATE_BATCH_TRAILING")
    return digests


def manifest_from_tree(root, candidate_sha, prefix="", extras=(), sample: str = SAMPLE,
                       git=None) -> list:
    """Build the manifest from the named tree. Never from the working tree."""
    entries = tree_entries(root, candidate_sha, prefix, git=git)
    paths = required_paths(entries, extras=extras, sample=sample)
    digests = _blob_digests(root, candidate_sha, prefix, paths, git=git)
    return [{"path": path, "sha256": digests[path]} for path in paths]


def verify_candidate_membership(root, candidate_sha, prefix, manifest_entries, *,
                                extras=(), sample: str = SAMPLE, working_root=None,
                                git=None) -> dict:
    """Prove the complete candidate membership and its bytes.

    ``root`` is any directory of the candidate repository. ``prefix`` is the
    package prefix relative to the repository root. The manifest paths are
    relative to that package. ``working_root`` is the directory that holds
    the package, and its bytes are compared with the named blobs.

    Nothing outside this function writes, claims, reserves or starts. The
    caller must call it before any of those.
    """
    root = Path(root)
    commit_type(root, candidate_sha, git=git)
    entries = tree_entries(root, candidate_sha, prefix, git=git)
    expected = required_paths(entries, extras=extras, sample=sample)
    if not isinstance(manifest_entries, (list, tuple)) or not manifest_entries:
        raise MembershipError("MANIFEST_EMPTY")
    paths = []
    digests = {}
    for item in manifest_entries:
        if not isinstance(item, dict):
            raise MembershipError("MANIFEST_ENTRY_MALFORMED")
        path = item.get("path")
        digest = item.get("sha256")
        if (not isinstance(path, str) or not path or Path(path).is_absolute()
                or ".." in Path(path).parts or "\n" in path):
            raise MembershipError("MANIFEST_PATH_OUT_OF_BOUNDS")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise MembershipError("MANIFEST_DIGEST_MALFORMED")
        paths.append(path)
        digests[path] = digest
    compare_membership(expected, paths)
    for path in expected:
        _check_regular(entries, path)
    tree_digests = _blob_digests(root, candidate_sha, prefix, expected, git=git)
    for path in expected:
        if tree_digests[path] != digests[path]:
            raise MembershipError("CANDIDATE_BLOB_DIGEST_MISMATCH:" + path)
    scanned = {}
    if working_root is not None:
        # The working root holds the package. The manifest paths are relative
        # to the package, not to the repository root. The actual selected
        # files are scanned on their own, so an untracked file inside a
        # selected root and an alias of a member or of a parent directory are
        # refused as well.
        working_root = Path(working_root)
        scanned = verify_working_selection(working_root, expected)
        for path in expected:
            target = working_root / path
            try:
                if target.is_symlink() or not target.is_file():
                    raise MembershipError("CANDIDATE_WORKTREE_MISSING:" + path)
                content = target.read_bytes()
            except OSError as error:
                raise MembershipError("CANDIDATE_WORKTREE_UNREADABLE:" + path) from error
            if hashlib.sha256(content).hexdigest() != digests[path]:
                raise MembershipError("CANDIDATE_WORKTREE_MISMATCH:" + path)
    return {"candidate_sha": candidate_sha, "prefix": prefix,
            "expected": list(expected), "manifest": list(paths),
            "scanned": scanned,
            "digests": {path: digests[path] for path in expected}}
