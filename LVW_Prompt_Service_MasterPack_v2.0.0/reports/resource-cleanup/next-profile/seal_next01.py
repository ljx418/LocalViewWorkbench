"""Root-ACKed one-shot seal for the next cleanup profile.

No process, model or browser starts here. The complete candidate membership
is proved against the named Git tree BEFORE the run may create an output
directory, a claim, a budget reservation or any start.

The historical correction-05 sealer stays exactly as it is. This sealer only
adds the tree-derived membership and the new profile.
"""
from __future__ import annotations

from pathlib import Path
from types import ModuleType
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
# The entry path of this script as the caller named it. The canonical root is
# the resolved one and it hides an alias of the package directory or of one of
# its ancestors. The raw root keeps that information: the membership caller
# receives it and an aliased root is refused before the output, the claim and
# the reservation exist.
RAW_ROOT = Path(os.path.abspath(__file__)).parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "lvw/backend")]

# The membership owner is executed exactly as it is sealed. A plain import
# could take an unchecked bytecode cache or an already loaded module.
TRUSTED_HELPERS = {
    "tools/execution/candidate_membership.py":
        "736fb34ff76d8ed6ad693784cdfa882c16b07d8edcd3bf3bb111babc94868711",
}


def _load_trusted(name, relpath):
    """Execute precisely the sealed bytes of one helper module."""
    digest = TRUSTED_HELPERS.get(relpath)
    if digest is None:
        raise ValueError("TRUSTED_HELPER_UNPINNED:" + relpath)
    path = ROOT / relpath
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != digest:
        raise ValueError("TRUSTED_HELPER_DRIFT:" + relpath)
    module = ModuleType(name)
    module.__file__ = str(path)
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


candidate_membership = _load_trusted("lvw_next_sealer_verified_membership",
                                     "tools/execution/candidate_membership.py")

SAMPLE = "reports/unified-media/dev-image.png"
# The package prefix relative to the repository root.
PACK_PREFIX = "LVW_Prompt_Service_MasterPack_v2.0.0/"
EXPLICIT_MEMBERS = (
    "tools/local_program_authority.py",
    "tools/execution/__init__.py",
    "tools/execution/monitor_drain.py",
    "tools/execution/candidate_membership.py",
    "tools/execution/cleanup_terminal.py",
    "reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py",
    "reports/resource-cleanup/next-profile/live_harness_next.py",
    "reports/resource-cleanup/next-profile/seal_next01.py",
    "reports/resource-cleanup/next-profile/profile.md",
)
# The complete set of the tools of one run. A missing tool and an extra tool
# are both refused before the output, the claim and the reservation.
REQUIRED_TOOLS = ("chromium", "git", "nvidia-smi", "ollama", "powershell", "python",
                  "wslpath")
# The tools that this host really resolves by its own PATH selection and that
# the runtime really executes by that selection. A bound file that the host
# does not select is never the tool of the run: the resource probe resolves
# its nvidia-smi by the PATH and the native owner resolves its wslpath by the
# PATH. Only a path that the real caller uses explicitly may be a fallback,
# and that is the interpreter of the run, the fixed executable of the managed
# Ollama, the chromium that is really passed to the browser and the explicit
# fallback of the shell of the host.
PATH_SELECTED_TOOLS = ("git", "nvidia-smi", "wslpath")
# The programs that this host selects from PATH. The python of the run is not
# one of them: the interpreter that really runs the profile is the python of
# the run. The ollama of the run is not one of them either: the managed
# runtime is started with the fixed executable of the runtime.
TOOL_SELECTION = {"git": "git", "nvidia-smi": "nvidia-smi",
                  "powershell": "powershell.exe", "wslpath": "wslpath"}
# The explicit fallback of the shell of the host. It is used when the host
# does not select a powershell of its own.
POWERSHELL_FALLBACK = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
# The fixed executable of the managed Ollama runtime. The runtime of the
# product is started with the configured executable and with this one.
FIXED_OLLAMA_EXECUTABLE = "/mnt/c/Users/Administrator/AppData/Local/Programs/Ollama/ollama.exe"
# The children table of the authority. The column names, their SQLite types
# and the primary key are the contract of the cumulative ledger. A table with
# the very same name is not a proof of that contract.
LEDGER_CHILDREN_COLUMNS = (
    ("run", "TEXT", 1),
    ("stage", "TEXT", 0),
    ("cap", "INTEGER", 0),
    ("seconds", "INTEGER", 0),
    ("full", "INTEGER", 0),
    ("cpu", "INTEGER", 0),
    ("starts", "TEXT", 0),
    ("issued", "REAL", 0),
    ("expires", "REAL", 0),
    ("calls", "INTEGER", 0),
    ("checkpoint", "INTEGER", 0),
    ("active", "INTEGER", 0),
    ("elapsed", "INTEGER", 0),
    ("child_path", "TEXT", 0),
    ("child_hash", "TEXT", 0),
    ("bindings_path", "TEXT", 0),
    ("bindings_hash", "TEXT", 0),
)
# The defaults the unchanged authority INSERT relies on. Its INSERT names the
# run, the stage, the budget and the starts and it omits these four columns,
# so the defaults of the existing table are part of the contract of the
# ledger: a row without them is a row with a NULL state.
LEDGER_CHILDREN_DEFAULTS = {
    "calls": 0,
    "checkpoint": 0,
    "active": 1,
    "elapsed": 0,
}


def verified_authority():
    """Execute precisely the bytes the root ACK bound."""
    source = (ROOT / "tools/local_program_authority.py").read_bytes()
    if hashlib.sha256(source).hexdigest() != "677998fa2ab5b51017b5437fecd07d6ca31c26473a7ac0acede4637f6470f787":
        raise ValueError("TRUSTED_AUTHORITY_DRIFT_BEFORE_IMPORT")
    module = ModuleType("verified_next_profile_sealer")
    module.__file__ = str(ROOT / "tools/local_program_authority.py")
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    return module


def split_manifest(manifest):
    """The fixed sample is listed separately and is also a verified member."""
    members = [item for item in manifest if item["path"] != SAMPLE]
    samples = [item for item in manifest if item["path"] == SAMPLE]
    if len(samples) != 1:
        raise candidate_membership.MembershipError("FIXED_SAMPLE_MISSING")
    return members, samples


def prove_membership(root, candidate_sha, *, prefix=PACK_PREFIX, extras=EXPLICIT_MEMBERS,
                     working_root=None, git=None):
    """The complete membership, derived from the named tree and never from the
    surviving working files."""
    manifest = candidate_membership.manifest_from_tree(root, candidate_sha, prefix, extras=extras,
                                                      git=git)
    report = candidate_membership.verify_candidate_membership(root, candidate_sha, prefix, manifest,
                                                             extras=extras, sample=SAMPLE,
                                                             working_root=working_root, git=git)
    return manifest, report


def reject_source_root_alias(root=None):
    """The raw package root of this entry may not be an alias.

    The canonical root is the resolved one and it hides an alias of the
    package directory or of one of its ancestors. The raw root keeps that
    information and the refusal happens before the output directory, the
    private root, the claim, the reservation and any start exist.
    """
    target = Path(root) if root is not None else RAW_ROOT
    try:
        candidate_membership.reject_alias(target, "SOURCE_ROOT_ALIAS")
    except Exception as error:  # noqa: BLE001 - an alias is a refusal
        raise ValueError("ROOT_ACK_SOURCE_ROOT_ALIAS:" + str(target)) from error
    return str(target)


def seal_candidate(root, candidate_sha, *, out, authority, budget, run_id, extras=EXPLICIT_MEMBERS,
                   prefix=PACK_PREFIX, working_root=None, tool_bindings=None, extra_child=None,
                   git=None, ledger=None, git_dir=None, source_root=None):
    """Prove the membership first. Create the output, the claim and the
    reservation only afterwards.

    The caller supplies the authority module, so a refusal can be observed
    without any budget, ledger or process side effect. The raw package root of
    this entry is the working root of the comparison and an aliased root is
    refused before the output directory exists.
    """
    if working_root is None:
        working_root = RAW_ROOT
    reject_source_root_alias(working_root)
    manifest, report = prove_membership(root, candidate_sha, prefix=prefix, extras=extras,
                                        working_root=working_root, git=git)
    members, samples = split_manifest(manifest)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    private = Path(tempfile.mkdtemp(prefix="lvw-cleanup-next-"))
    data = private / "data"
    data.mkdir(mode=0o700)
    marker = json.dumps({"run": run_id, "nonce": uuid.uuid4().hex})
    (private / "owner-marker.json").write_text(marker)

    def identity(path):
        value = path.stat()
        return [value.st_dev, value.st_ino, value.st_uid]

    bindings = tool_bindings or {}
    toolpath = out / "tool-bindings.json"
    toolpath.write_text(json.dumps(bindings, indent=2) + "\n")
    issued = time.time()
    child = dict(kind="RESOURCE_CLEANUP_NEXT_LOADED_CHILD/1", run_id=run_id, stage_id="R1",
                 program=authority.COMPLETE_APPROVAL,
                 program_sha256=authority.digest(ROOT / authority.COMPLETE_APPROVAL),
                 budget_ledger=str(authority.LEDGER), candidate_sha=candidate_sha, fixture=False,
                 private_root=str(private), private_identity=identity(private), private_marker=marker,
                 data_root=str(data), data_identity=identity(data), budget=budget,
                 frozen_files=members, samples=samples,
                 harness_sha256=authority.digest(BASE / "live_harness_next.py"),
                 issued_at=issued, expires_at=issued + 350, root_ack=True,
                 execution_bindings_required=True,
                 # The deadline of the drain of the continuous monitor. The
                 # run binds it and the profile never exceeds it.
                 drain_deadline_seconds=30.0,
                 # The kind of the run. The sealer of a production run binds
                 # the production kind; a controlled run that seals its own
                 # child binds its own kind in that child.
                 result_kind="production_run",
                 # The tools that the run will really start. The profile
                 # re-proves them against the same selection rule.
                 ollama_executable=bindings.get("ollama", {}).get("path"),
                 python_executable=bindings.get("python", {}).get("path"),
                 # The roots of the root ACK stay bound for the profile, so the
                 # profile re-proves them before the claim exists.
                 source_root=str(source_root or root), git_dir=git_dir, ledger=ledger,
                 cleanup="Original private job per generation; stop only on the original wrapper "
                         "pipe; drained monitor; tree-derived candidate membership; unknown drain "
                         "retains the whole reservation; no recursive deletion")
    if extra_child:
        child.update(extra_child)
    childpath = out / "authorization.json"
    childpath.write_text(json.dumps(child, indent=2) + "\n")
    authority.reserve(run_id, "R1", budget, 360, full=False)
    authority.bind(run_id, childpath)
    authority.bind_execution(run_id, toolpath)
    return {"sealed": run_id, "candidate": candidate_sha, "budget": budget,
            "members": len(members), "sample": samples[0]["path"], "report": report}


def actual_git_dir(source_root, git_executable):
    """The Git directory of the repository that will really run."""
    return candidate_membership.repository_git_dir(source_root, git=git_executable)


def verify_tool_set(tools, expected=REQUIRED_TOOLS):
    """The complete set of the acknowledged tools.

    A missing tool and an extra tool are both refused. The sealer never seals
    a partial set of the tools of the run.
    """
    if not isinstance(tools, dict) or not tools:
        raise ValueError("ROOT_ACK_TOOL_BINDINGS_MISSING")
    names = set(tools)
    if names != set(expected):
        raise ValueError("ROOT_ACK_TOOL_SET_MISMATCH:" + ",".join(sorted(names ^ set(expected))))
    return names


def python_executable():
    """The interpreter that really runs this sealer and this profile.

    The python of a run is the interpreter of the run. It is never a program
    of an ambient search order.
    """
    return str(Path(sys.executable).resolve())


def ollama_executable():
    """The fixed executable of the managed Ollama runtime.

    The runtime of the product is started with the configured executable of
    the product. The path is never derived from an ambient search order and
    never from the file that happens to have the bound digest.
    """
    configured = os.environ.get("LVW_OLLAMA_EXE")
    if configured:
        return str(Path(configured).resolve())
    return FIXED_OLLAMA_EXECUTABLE


def selected_tool_paths(*, chromium_executable=None):
    """The path of every tool that this host really selects.

    This is the one rule of the tool selection. The sealer and the profile
    both use it, so a tool that the root ACK bound is the tool that will
    really run:

    * python is the interpreter that runs the profile;
    * ollama is the fixed executable of the managed runtime;
    * chromium is the path that is really passed to the browser;
    * git, nvidia-smi, wslpath and powershell are the programs of the host,
      with the explicit fallback of the shell.
    """
    return {
        "python": python_executable(),
        "ollama": ollama_executable(),
        "chromium": str(Path(chromium_executable)) if chromium_executable else None,
        "git": shutil.which("git"),
        "nvidia-smi": shutil.which("nvidia-smi"),
        "wslpath": shutil.which("wslpath"),
        "powershell": shutil.which("powershell.exe") or POWERSHELL_FALLBACK,
    }


def verify_tool_selection(bindings, *, chromium_executable=None):
    """The tool of the ACK is the tool that is really selected.

    A tool that this host selects is the tool of the ACK. A tool that this
    host does not select must exist as the very file the ACK bound. The
    python of the ACK is the interpreter of the run and the ollama of the
    ACK is the fixed executable of the managed runtime: a file with the very
    same digest is not the tool of the run.

    A tool that this host really resolves by its own PATH selection has no
    fallback at all: when the host does not select it, the bound file is not
    the tool of the run and the run is refused before it starts anything.
    """
    if not isinstance(bindings, dict) or not bindings:
        raise ValueError("ROOT_ACK_TOOL_BINDINGS_MISSING")
    selected = selected_tool_paths(chromium_executable=chromium_executable)
    for name in REQUIRED_TOOLS:
        value = bindings.get(name)
        if not isinstance(value, dict) or not isinstance(value.get("path"), str) \
                or not value["path"]:
            raise ValueError("ROOT_ACK_TOOL_MALFORMED:" + str(name))
        bound = Path(value["path"])
        chosen = selected.get(name)
        if chosen:
            if bound.resolve() != Path(chosen).resolve():
                raise ValueError("ROOT_ACK_TOOL_SELECTION_MISMATCH:" + name)
        elif name in PATH_SELECTED_TOOLS:
            raise ValueError("ROOT_ACK_TOOL_SELECTION_MISSING:" + name)
        elif not bound.is_file():
            raise ValueError("ROOT_ACK_TOOL_ABSENT:" + name)


def verify_ledger_schema(columns):
    """The actual children table is the table of the authority.

    Every required column exists with its declared SQLite type and the
    primary key of the table is the run of the child. A table with the very
    same name is not a proof. The schema is never upgraded and never
    repaired here.

    The defaults of the columns the unchanged authority INSERT omits are part
    of the very same contract. They are read from the DDL of the existing
    table; the real ledger is never written to find them out.
    """
    actual = {}
    for row in columns:
        name = row[1]
        if name in actual:
            raise ValueError("ROOT_ACK_LEDGER_STRUCTURE_INVALID:" + str(name))
        actual[name] = ((row[2] or "").upper(), row[5], row[4])
    for name, kind, primary in LEDGER_CHILDREN_COLUMNS:
        if name not in actual:
            raise ValueError("ROOT_ACK_LEDGER_MISSING_COLUMN:" + name)
        if actual[name][0] != kind:
            raise ValueError("ROOT_ACK_LEDGER_COLUMN_TYPE_MISMATCH:" + name)
        if actual[name][1] != primary:
            raise ValueError("ROOT_ACK_LEDGER_PRIMARY_KEY_MISMATCH:" + name)
    extra = sorted(set(actual) - {name for name, _, _ in LEDGER_CHILDREN_COLUMNS})
    if extra:
        raise ValueError("ROOT_ACK_LEDGER_EXTRA_COLUMN:" + ",".join(extra))
    for name, expected in LEDGER_CHILDREN_DEFAULTS.items():
        found = _default_integer(actual[name][2])
        if found is None:
            raise ValueError("ROOT_ACK_LEDGER_DEFAULT_ABSENT:" + name)
        if found != expected:
            raise ValueError("ROOT_ACK_LEDGER_DEFAULT_MISMATCH:" + name)


def _default_integer(value):
    """The integer a SQLite column default really carries.

    A default that is absent, that is NULL and that is a text value is no
    integer at all. A literal that means the very same integer, such as 0 or
    0.0, is the very same default.
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if number != int(number):
        return None
    return int(number)


def verify_ledger(ledger):
    """The cumulative ledger of the parent programme.

    It must exist already, it must be the very regular file the ACK bound,
    neither the file nor one of its ancestors may be an alias, and its
    structure must be the structure of the authority. It is never created
    here and never repaired here.
    """
    if not isinstance(ledger, dict):
        raise ValueError("ROOT_ACK_LEDGER_MALFORMED")
    path = Path(ledger.get("path", ""))
    # The ledger may never be an alias: neither the file itself nor any of
    # its ancestors. A symlink would bind the inode of the link while
    # SQLite would read the resolved target.
    candidate_membership.reject_alias(path, "ROOT_ACK_LEDGER_ALIAS")
    try:
        value = path.lstat()
    except OSError as error:
        raise ValueError("ROOT_ACK_LEDGER_ABSENT") from error
    if not stat.S_ISREG(value.st_mode):
        raise ValueError("ROOT_ACK_LEDGER_NOT_A_REGULAR_FILE")
    if (ledger.get("path") != str(path) or ledger.get("device") != value.st_dev
            or ledger.get("inode") != value.st_ino):
        raise ValueError("ROOT_ACK_LEDGER_IDENTITY_MISMATCH")
    import sqlite3
    db = None
    try:
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        names = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if "children" not in names:
            raise ValueError("ROOT_ACK_LEDGER_STRUCTURE_INVALID")
        columns = list(db.execute("PRAGMA table_info(children)"))
        opened = list(db.execute("PRAGMA database_list"))
    except sqlite3.Error as error:
        raise ValueError("ROOT_ACK_LEDGER_STRUCTURE_INVALID") from error
    finally:
        if db is not None:
            db.close()
    verify_ledger_schema(columns)
    # The connection may have opened another file than the one that was
    # checked. The identity of the opened target is re-checked.
    try:
        after = path.lstat()
    except OSError as error:
        raise ValueError("ROOT_ACK_LEDGER_IDENTITY_MISMATCH") from error
    if (after.st_dev != value.st_dev or after.st_ino != value.st_ino
            or not stat.S_ISREG(after.st_mode)):
        raise ValueError("ROOT_ACK_LEDGER_IDENTITY_MISMATCH")
    main = [row for row in opened if row[1] == "main"]
    if len(main) != 1 or Path(main[0][2]).resolve() != path.resolve():
        raise ValueError("ROOT_ACK_LEDGER_IDENTITY_MISMATCH")
    return {"path": str(path), "device": value.st_dev, "inode": value.st_ino}


def verify_root_ack(ack, *, source_root, expected_ledger, digest):
    """The root ACK of one run.

    The acknowledged source root, the complete set of the acknowledged tools
    and the existing cumulative ledger are verified here, before the output
    directory, the claim, the reservation and any Git child process exist.
    """
    if not isinstance(ack, dict):
        raise ValueError("ROOT_ACK_MALFORMED")
    if ack.get("root_ack") is not True:
        raise ValueError("ROOT_ACK_MISSING")
    if ack.get("source_root") != str(source_root):
        raise ValueError("ROOT_ACK_SOURCE_ROOT_MISMATCH")
    ledger = ack.get("ledger")
    if not isinstance(ledger, dict) or ledger.get("path") != str(expected_ledger):
        raise ValueError("ROOT_ACK_LEDGER_MISMATCH")
    verified_ledger = verify_ledger(ledger)
    tools = ack.get("tool_bindings")
    verify_tool_set(tools)
    bindings = verify_tool_bindings(tools, digest)
    verify_tool_selection(bindings)
    git_dir = actual_git_dir(source_root, bindings["git"]["path"])
    if ack.get("git_dir") != git_dir:
        raise ValueError("ROOT_ACK_GIT_DIR_MISMATCH")
    return {"ledger": verified_ledger, "tool_bindings": bindings, "git": bindings["git"]["path"],
            "git_dir": git_dir}


def verify_tool_bindings(tools, digest):
    """The root ACK binds the tool bytes.

    The digest the root ACK carries is the authority. A tool whose bytes
    changed after the ACK is refused before the output directory, the claim,
    the reservation and any start exist. A drifted tool is never sealed again
    as a normal one.
    """
    if not isinstance(tools, dict) or not tools:
        raise ValueError("ROOT_ACK_TOOL_BINDINGS_MISSING")
    bindings = {}
    for key in sorted(tools):
        value = tools[key]
        if not isinstance(value, dict) or not isinstance(value.get("path"), str) or not value["path"]:
            raise ValueError("ROOT_ACK_TOOL_MALFORMED:" + str(key))
        expected = value.get("sha256")
        path = Path(value["path"])
        if not path.is_file():
            raise ValueError("ROOT_ACK_TOOL_ABSENT:" + str(key))
        actual = digest(path)
        if not isinstance(expected, str) or actual != expected:
            raise ValueError("ROOT_ACK_TOOL_DRIFT:" + str(key))
        bindings[key] = {"path": value["path"], "sha256": actual}
    return bindings


def main(ack_path=None):
    """Seal one approved run. The root ACK binds the candidate and the tools."""
    # The raw package root of this entry is checked before the authority, the
    # ACK and the membership are read: an aliased entry is refused before any
    # output directory, private root, claim, reservation or start exists.
    reject_source_root_alias()
    authority = verified_authority()
    authority.approved(ROOT)
    ack = json.loads(Path(ack_path or (BASE / "root-ack.json")).read_text())
    # Every root, the complete set of the tools and the existing cumulative
    # ledger are verified before the output directory, the claim, the
    # reservation and any Git child process exist.
    verified = verify_root_ack(ack, source_root=ROOT, expected_ledger=str(authority.LEDGER),
                                digest=authority.digest)
    candidate_sha = ack["candidate_sha"]
    for path, expected in ack["source_hashes"].items():
        if authority.digest(ROOT / path) != expected:
            raise ValueError("ROOT_ACK_SOURCE_DRIFT:" + path)
    run_id = ack["run_id"]
    out = BASE / "runs" / run_id
    tools = verified["tool_bindings"]
    return seal_candidate(ROOT, candidate_sha, out=out, authority=authority, budget=ack["budget"],
                          run_id=run_id, tool_bindings=tools, git=verified["git"],
                          ledger=verified["ledger"], git_dir=verified["git_dir"],
                          source_root=ROOT,
                          extra_child={"port": ack["port"],
                                       "chromium_executable": tools["chromium"]["path"],
                                       "model_tag": ack["model_tag"],
                                       "model_digest": ack["model_digest"]})


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
