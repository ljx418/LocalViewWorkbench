"""CPU checks of the deployment of the two files, in a private temp directory.

The installed plugin of this machine is never touched by these checks. The
interruption of an install is injected at the real write of the second file,
not simulated by hand afterwards.
"""
import shutil
import sys
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE))

import deploy  # noqa: E402


def make_target(tmp_path):
    """A target that looks like the plugin of this machine before the change."""
    target = tmp_path / "ComfyUI-ReaVideoBreakdown"
    (target / "rea_clip").mkdir(parents=True)
    for name in deploy.FILES:
        source = PACKAGE / "baseline" / ("vlm.py" if name.endswith("vlm.py") else "nodes.py")
        shutil.copyfile(source, target / name)
    return target


def backup_of(target, name):
    return target / (name + deploy.BACKUP_SUFFIX)


class Termination(BaseException):
    """The interruption of the run between the two writes."""


def test_a_fresh_install_writes_the_candidate_and_keeps_the_baseline(tmp_path):
    target = make_target(tmp_path)
    result = deploy.install(target, PACKAGE)
    assert result["ok"] and result["action"] == "installed", result
    state = result["state"]
    assert state["target"]["nodes.py"] == "candidate"
    assert state["target"]["rea_clip/vlm.py"] == "candidate"
    assert state["backups"]["nodes.py"] == "baseline"
    assert state["backups"]["rea_clip/vlm.py"] == "baseline"


def test_a_repeated_install_does_not_overwrite_the_backup(tmp_path):
    target = make_target(tmp_path)
    deploy.install(target, PACKAGE)
    before = backup_of(target, "nodes.py").read_bytes()
    result = deploy.install(target, PACKAGE)
    assert result["ok"] and result["action"] == "already_installed", result
    assert backup_of(target, "nodes.py").read_bytes() == before, "the backup is never overwritten"
    assert result["state"]["backups"]["nodes.py"] == "baseline"


def test_a_missing_second_file_is_completed(tmp_path):
    target = make_target(tmp_path)
    deploy.install(target, PACKAGE)
    (target / "rea_clip" / "vlm.py").unlink()
    result = deploy.install(target, PACKAGE)
    assert result["ok"], result
    assert result["state"]["target"]["rea_clip/vlm.py"] == "candidate"
    assert result["state"]["backups"]["rea_clip/vlm.py"] == "baseline"


def test_an_unknown_file_is_refused_and_nothing_is_written(tmp_path):
    target = make_target(tmp_path)
    (target / "nodes.py").write_text("something else")
    result = deploy.install(target, PACKAGE)
    assert not result["ok"] and "NEEDS_ATTENTION" in result["reason"], result
    assert (target / "nodes.py").read_text() == "something else", "the unknown file is untouched"
    assert not backup_of(target, "nodes.py").exists(), "no backup of an unknown file"


def test_a_backup_that_is_not_the_baseline_is_refused(tmp_path):
    target = make_target(tmp_path)
    deploy.install(target, PACKAGE)
    backup_of(target, "nodes.py").write_text("broken")
    result = deploy.install(target, PACKAGE)
    assert not result["ok"] and "NEEDS_ATTENTION" in result["reason"], result


def test_an_interruption_between_the_two_writes_is_recognized_and_can_be_finished(tmp_path):
    target = make_target(tmp_path)

    def terminate(name):
        if name == "nodes.py":
            raise Termination("the run ended after the first file")

    with pytest.raises(Termination):
        deploy.install(target, PACKAGE, interrupt=terminate)
    # The second file was never written: the target is mixed and the state
    # file of the run explains it.
    state = deploy.inspect(target, *deploy.read_manifest(PACKAGE))
    assert state["state"] == "mixed", state
    last = deploy.read_state(target)
    assert last["phase"] == deploy.PHASE_WRITING, last
    result = deploy.install(target, PACKAGE)
    assert result["ok"], result
    assert result["state"]["target"]["nodes.py"] == "candidate"
    assert result["state"]["target"]["rea_clip/vlm.py"] == "candidate"
    assert result["state"]["backups"]["nodes.py"] == "baseline"


def test_an_interruption_that_leaves_unknown_bytes_needs_attention(tmp_path):
    target = make_target(tmp_path)

    def terminate(name):
        if name == "nodes.py":
            (target / "rea_clip" / "vlm.py").write_bytes(b"\x00broken")
            raise Termination("the run ended with a half written file")

    with pytest.raises(Termination):
        deploy.install(target, PACKAGE, interrupt=terminate)
    result = deploy.install(target, PACKAGE)
    assert not result["ok"], result
    assert "NEEDS_ATTENTION" in result["reason"], result
    assert result.get("needs_attention") is True
    # The broken bytes are not overwritten and nothing is written.
    assert (target / "rea_clip" / "vlm.py").read_bytes() == b"\x00broken"


def test_a_mixed_state_without_a_bound_manifest_is_refused(tmp_path):
    target = make_target(tmp_path)
    deploy.install(target, PACKAGE)
    shutil.copyfile(PACKAGE / "baseline" / "nodes.py", target / "nodes.py")
    # The state file of the run is gone: nothing explains the mixed state.
    deploy.state_path(target).unlink()
    result = deploy.install(target, PACKAGE)
    assert not result["ok"] and "NEEDS_ATTENTION" in result["reason"], result
    assert (target / "nodes.py").read_bytes() == (PACKAGE / "baseline" / "nodes.py").read_bytes()


def test_missing_original_without_backup_does_not_create_first_backup(tmp_path):
    target = make_target(tmp_path)
    (target / "rea_clip/vlm.py").unlink()
    before = {str(f.relative_to(target)): f.read_bytes() for f in target.rglob("*") if f.is_file()}
    result = deploy.install(target, PACKAGE)
    assert not result["ok"]
    assert {str(f.relative_to(target)): f.read_bytes() for f in target.rglob("*") if f.is_file()} == before


def test_completed_manifest_does_not_explain_external_baseline_replacement(tmp_path):
    target = make_target(tmp_path)
    assert deploy.install(target, PACKAGE)["ok"]
    shutil.copyfile(PACKAGE / "baseline/nodes.py", target / "nodes.py")
    before = (target / "nodes.py").read_bytes()
    assert not deploy.install(target, PACKAGE)["ok"]
    assert (target / "nodes.py").read_bytes() == before


def test_a_rollback_without_a_backup_is_refused(tmp_path):
    target = make_target(tmp_path)
    deploy.install(target, PACKAGE)
    backup_of(target, "nodes.py").unlink()
    result = deploy.rollback(target, PACKAGE)
    assert not result["ok"] and "NEEDS_ATTENTION" in result["reason"], result
    assert result["state"]["target"]["nodes.py"] == "candidate", "nothing was half restored"


def test_a_rollback_restores_the_baseline(tmp_path):
    target = make_target(tmp_path)
    deploy.install(target, PACKAGE)
    result = deploy.rollback(target, PACKAGE)
    assert result["ok"] and result["action"] == "rolled_back", result
    assert result["state"]["target"]["nodes.py"] == "baseline"
    assert result["state"]["target"]["rea_clip/vlm.py"] == "baseline"
    assert not deploy.state_path(target).exists()


def test_a_rollback_after_an_interruption_restores_the_baseline(tmp_path):
    target = make_target(tmp_path)

    def terminate(name):
        if name == "nodes.py":
            raise Termination("the run ended after the first file")

    with pytest.raises(Termination):
        deploy.install(target, PACKAGE, interrupt=terminate)
    result = deploy.rollback(target, PACKAGE)
    assert result["ok"] and result["action"] == "rolled_back", result
    assert result["state"]["target"]["nodes.py"] == "baseline"
    assert result["state"]["target"]["rea_clip/vlm.py"] == "baseline"


def test_the_dry_run_writes_nothing(tmp_path):
    target = make_target(tmp_path)
    result = deploy.install(target, PACKAGE, dry_run=True)
    assert result["ok"] and result["action"] == "would_install", result
    assert result["state"]["target"]["nodes.py"] == "baseline"
    assert not backup_of(target, "nodes.py").exists()


@pytest.mark.parametrize("where", ["root", "parent", "target", "backup", "state"])
@pytest.mark.parametrize("operation", [deploy.install, deploy.rollback, deploy.status])
def test_redirected_deployment_locations_are_refused(tmp_path, where, operation):
    target = make_target(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    if where == "root":
        alias = tmp_path / "alias"
        alias.symlink_to(target, target_is_directory=True)
        target = alias
    elif where == "parent":
        shutil.move(str(target / "rea_clip"), str(outside / "rea_clip"))
        (target / "rea_clip").symlink_to(outside / "rea_clip", target_is_directory=True)
    else:
        destination = (target / "nodes.py" if where == "target" else
                       backup_of(target, "nodes.py") if where == "backup" else
                       deploy.state_path(target))
        foreign = outside / "foreign"
        foreign.write_bytes((PACKAGE / "baseline/nodes.py").read_bytes())
        if destination.exists():
            destination.unlink()
        destination.symlink_to(foreign)
    before = {str(f): f.read_bytes() for f in tmp_path.rglob("*") if f.is_file()}
    result = operation(target, PACKAGE)
    assert not result["ok"] and "REDIRECTED_PATH" in result["reason"]
    assert {str(f): f.read_bytes() for f in tmp_path.rglob("*") if f.is_file()} == before


def test_changed_candidate_bytes_are_not_a_new_authorization(tmp_path):
    target = make_target(tmp_path)
    package = tmp_path / "package"
    shutil.copytree(PACKAGE, package)
    candidate = package / "candidate/ComfyUI-ReaVideoBreakdown/nodes.py"
    candidate.write_bytes(candidate.read_bytes() + b"\n# unauthorized change\n")
    result = deploy.install(target, package)
    assert not result["ok"] and "CANDIDATE_HASH_MISMATCH" in result["reason"]
    assert not backup_of(target, "nodes.py").exists()
    assert (target / "nodes.py").read_bytes() == (PACKAGE / "baseline/nodes.py").read_bytes()
