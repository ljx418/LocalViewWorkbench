"""Install or roll back the two files of the plugin, with bound hashes.

The order of this file is the order of the gates:

* every precondition that can be checked is checked **before the first byte is
  written**: the package hashes, the state of the target, the state of the
  backups and the ability to fall back,
* a backup is created with an exclusive create and is never overwritten, so
  the original baseline stays the original baseline,
* an unknown or a mixed state without a bound manifest is refused and nothing
  is written; the answer says that it needs attention,
* the state of the last action is written before the first file, so an
  interruption between the two files is recognizable and can be finished or
  rolled back,
* the two files are **not** replaced atomically. A termination between them
  leaves a mixed state, and the next run either completes it (when the state
  file explains it) or refuses it. It never claims an atomic replacement.

This is a narrow tool for two files. It is not an installation platform.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
from pathlib import Path

FILES = ("nodes.py", "rea_clip/vlm.py")
STATE_NAME = ".minimax-native-video-01.state.json"
BACKUP_SUFFIX = ".bak-minimax-native-video-01"
PHASE_WRITING = "writing"
PHASE_INSTALLED = "installed"
CANDIDATE_HASHES = {
    "nodes.py": "581d1e36817ca11c6ada42d83b6e8783813235578aefa76b4e085605f0d8c306",
    "rea_clip/vlm.py": "b7191970482f52a55d61a15ff72c14a81d142a7dcfa1d6d636949a1216420050",
}
BASELINE_HASHES = {
    "nodes.py": "40a632cb4a6bec308a3583f6b923a188623549baba4fdf7a57338034c8a45ead",
    "rea_clip/vlm.py": "36f9c06705656e2043b71ff9a3590c3635334d44c1bd89b6e1c036042be7d762",
}


def reject_redirects(path):
    """Inspect lexical ancestors without following links or NTFS reparse points."""
    path = Path(path).absolute()
    if ".." in path.parts:
        raise ValueError("PARENT_PATH_COMPONENT")
    for entry in reversed((path, *path.parents)):
        try:
            info = entry.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("REDIRECTED_PATH:%s" % entry)
    return path


def validate_paths(target, package_root):
    """Windows targets require native lstat, not WSL's incomplete attributes."""
    target = reject_redirects(target)
    package_root = reject_redirects(package_root)
    if os.name != "nt" and len(target.parts) > 2 and target.parts[1] == "mnt" and len(target.parts[2]) == 1:
        raise ValueError("WINDOWS_TARGET_REQUIRES_NATIVE_PYTHON")
    for name in FILES:
        reject_redirects(target / name)
        reject_redirects(target / (name + BACKUP_SUFFIX))
        reject_redirects(package_root / "candidate" / "ComfyUI-ReaVideoBreakdown" / name)
    reject_redirects(state_path(target))
    reject_redirects(package_root / "baseline" / "BASELINE.sha256")


def refusal(error):
    return {"ok": False, "needs_attention": True, "reason": "NEEDS_ATTENTION:" + str(error)}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_manifest(package_root):
    """The baseline and the candidate hashes of this package."""
    baseline = {}
    for line in (Path(package_root) / "baseline" / "BASELINE.sha256").read_text(
            encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, name = line.split()
        # The baseline keeps the flat name of the file, the target keeps the
        # path of the plugin.
        flat = name.rsplit("/", 1)[-1]
        key = "rea_clip/vlm.py" if flat.endswith("vlm.py") else flat
        baseline[key] = digest
    if baseline != BASELINE_HASHES:
        raise ValueError("BASELINE_MANIFEST_MISMATCH")
    for name in FILES:
        path = Path(package_root) / "candidate" / "ComfyUI-ReaVideoBreakdown" / name
        reject_redirects(path)
        if sha(path) != CANDIDATE_HASHES[name]:
            raise ValueError("CANDIDATE_HASH_MISMATCH:%s" % name)
    return baseline, dict(CANDIDATE_HASHES)


def target_paths(target):
    target = Path(target)
    return {name: target / name for name in FILES}


def backup_paths(target):
    target = Path(target)
    return {name: target / (name + BACKUP_SUFFIX) for name in FILES}


def state_path(target):
    return Path(target) / STATE_NAME


def read_state(target):
    path = state_path(target)
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return {"phase": "unreadable"}


def write_state(target, value):
    state_path(target).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                                  encoding="utf-8")


def create_backup(source, backup):
    """Create a backup without ever overwriting an existing one."""
    data = Path(source).read_bytes()
    descriptor = os.open(str(backup), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def inspect(target, baseline, candidate):
    """The state of the target, without changing anything."""
    paths, backups = target_paths(target), backup_paths(target)
    result = {"target": {}, "backups": {}, "missing": [], "unknown": [],
              "backup_unknown": [], "state": None}
    for name in FILES:
        path = paths[name]
        if not path.exists():
            result["target"][name] = None
            result["missing"].append(name)
            continue
        digest = sha(path)
        if digest == baseline[name]:
            result["target"][name] = "baseline"
        elif digest == candidate[name]:
            result["target"][name] = "candidate"
        else:
            result["target"][name] = "unknown"
            result["unknown"].append(name)
    for name in FILES:
        path = backups[name]
        if not path.exists():
            result["backups"][name] = None
            continue
        digest = sha(path)
        if digest == baseline[name]:
            result["backups"][name] = "baseline"
        else:
            result["backups"][name] = "unknown"
            result["backup_unknown"].append(name)
    values = [value for value in result["target"].values() if value is not None]
    if result["unknown"]:
        result["state"] = "unknown"
    elif result["missing"] and not values:
        result["state"] = "empty"
    elif len(values) == len(FILES) and all(value == "candidate" for value in values):
        result["state"] = "installed"
    elif len(values) == len(FILES) and all(value == "baseline" for value in values):
        result["state"] = "baseline"
    elif values:
        result["state"] = "mixed"
    else:
        result["state"] = "empty"
    return result


def _mixed_is_explainable(last, state, baseline, candidate):
    """Whether the state file explains the mixed state of the target.

    The manifest of the last action must be the one of this package and the
    phase must say that the run was writing. A file that is already the
    candidate was written, a file that is still the baseline was not written
    yet. Anything else is unknown and needs attention.
    """
    if not isinstance(last, dict):
        return False
    if last.get("phase") not in (PHASE_WRITING, PHASE_INSTALLED):
        return False
    if last.get("baseline") != baseline or last.get("candidate") != candidate:
        return False
    if any(state["backups"][name] != "baseline" for name in FILES):
        return False
    if last["phase"] == PHASE_INSTALLED:
        # A completed, hash-bound deployment can repair a missing candidate
        # file, but cannot explain a file replaced with the old baseline.
        return all(state["target"][name] in (None, "candidate") for name in FILES)
    written = 0
    for name in FILES:
        value = state["target"][name]
        if value == "candidate":
            written += 1
        elif value != "baseline":
            return False
    return written > 0


def install(target, package_root, dry_run=False, interrupt=None):
    """Install the candidate.

    ``interrupt`` is called with the name of the file after it was written.
    It exists for the test that terminates the run between the two files.
    """
    try:
        validate_paths(target, package_root)
        baseline, candidate = read_manifest(package_root)
    except (ValueError, OSError) as error:
        return refusal(error)
    target = Path(target)
    paths, backups = target_paths(target), backup_paths(target)
    state = inspect(target, baseline, candidate)
    last = read_state(target)

    # ---- every precondition, before the first write ----
    if state["unknown"]:
        return {"ok": False, "needs_attention": True,
                "reason": "NEEDS_ATTENTION:UNKNOWN_TARGET_STATE:%s" % ",".join(state["unknown"]),
                "state": state}
    if state["backup_unknown"]:
        return {"ok": False, "needs_attention": True,
                "reason": "NEEDS_ATTENTION:BACKUP_IS_NOT_THE_BASELINE:%s"
                          % ",".join(state["backup_unknown"]),
                "state": state}
    if state["state"] == "mixed" and not _mixed_is_explainable(last, state, baseline, candidate):
        return {"ok": False, "needs_attention": True,
                "reason": "NEEDS_ATTENTION:MIXED_STATE_WITHOUT_A_BOUND_MANIFEST",
                "state": state}
    for name in FILES:
        if state["target"][name] is None and state["backups"][name] != "baseline":
            # The original is gone and there is no backup of it: there is
            # nothing to fall back to, so nothing is written.
            return {"ok": False, "needs_attention": True,
                    "reason": "NO_ORIGINAL_TO_BACK_UP:%s" % name, "state": state}
        if state["backups"][name] is None and state["target"][name] != "baseline":
            return {"ok": False, "needs_attention": True,
                    "reason": "NEEDS_ATTENTION:NO_BASELINE_BACKUP:%s" % name,
                    "state": state}
    if state["state"] == "installed":
        # The files are already the candidate. The backups stay as they are.
        return {"ok": True, "action": "already_installed", "state": state}

    plan = {"phase": PHASE_WRITING, "baseline": baseline, "candidate": candidate,
            "backups": {name: str(backups[name]) for name in FILES},
            "targets": {name: str(paths[name]) for name in FILES},
            "target_hashes": {name: "candidate" for name in FILES}}
    if dry_run:
        return {"ok": True, "action": "would_install", "state": state, "plan": plan}

    # The backups are created with an exclusive create. An existing backup is
    # never overwritten, and a file that cannot be copied stops the run.
    for name in FILES:
        if state["backups"][name] == "baseline":
            continue
        try:
            validate_paths(target, package_root)
            create_backup(paths[name], backups[name])
        except FileExistsError:
            return {"ok": False, "needs_attention": True,
                    "reason": "NEEDS_ATTENTION:BACKUP_APPEARED_DURING_THE_RUN:%s" % name,
                    "state": state}
        if sha(backups[name]) != baseline[name]:
            return {"ok": False, "needs_attention": True,
                    "reason": "NEEDS_ATTENTION:BACKUP_IS_NOT_THE_BASELINE:%s" % name,
                    "state": state}
    write_state(target, plan)
    for name in FILES:
        validate_paths(target, package_root)
        source = Path(package_root) / "candidate" / "ComfyUI-ReaVideoBreakdown" / name
        if sha(source) != candidate[name]:
            return refusal("CANDIDATE_HASH_MISMATCH:%s" % name)
        shutil.copyfile(source, paths[name])
        if interrupt is not None:
            interrupt(name)
    write_state(target, dict(plan, phase=PHASE_INSTALLED))
    return {"ok": True, "action": "installed", "state": inspect(target, baseline, candidate),
            "plan": plan}


def rollback(target, package_root):
    """Restore the baseline. A missing or wrong backup refuses the rollback."""
    try:
        validate_paths(target, package_root)
        baseline, candidate = read_manifest(package_root)
    except (ValueError, OSError) as error:
        return refusal(error)
    target = Path(target)
    paths, backups = target_paths(target), backup_paths(target)
    state = inspect(target, baseline, candidate)
    if state["unknown"]:
        return {"ok": False, "needs_attention": True,
                "reason": "NEEDS_ATTENTION:UNKNOWN_TARGET_STATE:%s" % ",".join(state["unknown"]),
                "state": state}
    for name in FILES:
        if state["backups"][name] != "baseline":
            return {"ok": False, "needs_attention": True,
                    "reason": "NEEDS_ATTENTION:BACKUP_MISSING_OR_NOT_THE_BASELINE:%s" % name,
                    "state": state}
    for name in FILES:
        validate_paths(target, package_root)
        shutil.copyfile(backups[name], paths[name])
    if state_path(target).exists():
        state_path(target).unlink()
    return {"ok": True, "action": "rolled_back",
            "state": inspect(target, baseline, candidate)}


def status(target, package_root):
    try:
        validate_paths(target, package_root)
        baseline, candidate = read_manifest(package_root)
    except (ValueError, OSError) as error:
        return refusal(error)
    return {"ok": True, "action": "status", "state": inspect(target, baseline, candidate),
            "last_state": read_state(target)}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Install or roll back the MiniMax native-video reader files.")
    parser.add_argument("action", choices=("install", "rollback", "status"))
    parser.add_argument("--target", required=True, help="the plugin directory")
    parser.add_argument("--package", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.action == "install":
        result = install(args.target, args.package, dry_run=args.dry_run)
    elif args.action == "rollback":
        result = rollback(args.target, args.package)
    else:
        result = status(args.target, args.package)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
