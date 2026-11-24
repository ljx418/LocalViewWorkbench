"""SOURCE ONLY: actual START_LVW.cmd acceptance, not a general Harness.

The existing bounded_exec supervisor must own this finite case. A fresh root
ACK supplies a presealed native Windows staging directory and two .ps1 entry
files that only set isolated overrides and invoke the exact candidate batch.
No existing user data/profile, arbitrary process search or model startup.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import signal
import socket
import subprocess
import sys
import time
import urllib.request


def identity(pid):
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
        fields = raw[raw.rfind(")") + 2:].split()
        return {"pid": pid, "birth": fields[19], "state": fields[0]}
    except (OSError, IndexError):
        return None


def listening(port):
    with socket.socket() as sock:
        sock.settimeout(.2)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def main(ack_path):
    ack = json.loads(ack_path.read_text())
    assert ack["kind"] == "R1_WORKBENCH_ACTUAL_WINDOWS_ENTRY_ACK"
    assert time.time() < ack["expires_at"]
    evidence = Path(ack["evidence_root"])
    assert evidence.is_dir() and not evidence.is_symlink()
    (evidence / "execution.claim").open("x").close()
    for name, expected in ack["file_bindings"].items():
        assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == expected, name
    stable = Path(ack["data_root"])
    assert not stable.exists(), "FRESH_PRIVATE_STABLE_ROOT_REQUIRED"
    assert not listening(ack["port"]) and not listening(11434)
    os.environ.update(ack["environment"])
    outcome = {"candidate_sha": ack["candidate_sha"], "result": "NOT_FINISHED",
               "generations": [], "model_actions": 0, "stage_pass": False}

    def api(path, *, body=None, content_type="application/json", key=None):
        headers = {"X-LVW-Control": "local-ui"}
        if body is not None:
            headers["Content-Type"] = content_type
        if key:
            headers["Idempotency-Key"] = key
        request = urllib.request.Request(f"http://127.0.0.1:{ack['port']}" + path,
                                         data=body, headers=headers)
        with urllib.request.urlopen(request, timeout=5) as response:
            return json.load(response)["data"]

    def cancel(signum, frame):
        raise RuntimeError(f"CASE_CANCELLED:{signum}")

    signal.signal(signal.SIGTERM, cancel)
    signal.signal(signal.SIGINT, cancel)
    try:
        for phase in ("A", "B"):
            assert not listening(ack["port"]) and not listening(11434)
            scratch = Path(ack["scratch_roots"][phase])
            assert not scratch.exists(), "FRESH_SCRATCH_REQUIRED"
            record = {"phase": phase, "api_identity": None, "api_exited_observed": False,
                      "api_reaped_by_case": False, "native_entry_reaped": False}
            outcome["generations"].append(record)
            stdout_path, stderr_path = evidence / f"{phase}-entry.stdout.log", evidence / f"{phase}-entry.stderr.log"
            # Use the actual cmd entry, without a PowerShell script-policy override.
            # Process-local WSLENV bridges only these explicit test overrides.
            native_env = dict(os.environ)
            overrides = {
                "LVW_STABLE_ROOT_OVERRIDE": ack["windows_data_root"],
                "LVW_SCRATCH_ROOT_OVERRIDE": ack["windows_scratch_roots"][phase],
                "LVW_PORT_OVERRIDE": str(ack["port"]),
                "LVW_NO_BROWSER": "1", "LVW_NO_PAUSE": "1", "LVW_REQUIRE_BUDGET": "1",
            }
            native_env.update(overrides)
            native_env["WSLENV"] = ":".join(key + "/w" for key in overrides)
            probe = subprocess.run([ack["cmd"], "/d", "/c",
                "echo LVW_NO_BROWSER=%LVW_NO_BROWSER% & echo LVW_NO_PAUSE=%LVW_NO_PAUSE% & echo LVW_PORT_OVERRIDE=%LVW_PORT_OVERRIDE% & echo LVW_CASE_CWD=%CD%"],
                env=native_env, cwd=ack["pack_root"], stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
            probe_text = probe.stdout.decode("ascii", errors="replace")
            (evidence / f"{phase}-environment-probe.json").write_text(json.dumps({
                "returncode": probe.returncode, "stdout": probe_text,
                "stderr_hex": probe.stderr.hex()}, indent=2) + "\n")
            assert probe.returncode == 0
            assert "LVW_NO_BROWSER=1" in probe_text and "LVW_NO_PAUSE=1" in probe_text
            assert f"LVW_PORT_OVERRIDE={ack['port']}" in probe_text
            windows_pack = ack["windows_pack_root"]
            assert not any(char in windows_pack for char in '\r\n"%&|<>')
            cwd_lines = [line.strip() for line in probe_text.splitlines() if line.startswith("LVW_CASE_CWD=")]
            assert len(cwd_lines) == 1 and cwd_lines[0].split("=", 1)[1].casefold() == windows_pack.casefold()
            command = ".\\START_LVW.cmd"
            with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
                entry = subprocess.Popen([ack["cmd"], "/d", "/c", command],
                    env=native_env, stdout=stdout, stderr=stderr,
                    stdin=subprocess.DEVNULL, cwd=ack["pack_root"], start_new_session=True)
                record["native_entry_linux_handle"] = identity(entry.pid)
                (evidence / f"{phase}-entry-identity.json").write_text(json.dumps({
                    "handle": record["native_entry_linux_handle"], "candidate_sha": ack["candidate_sha"],
                    "pack_root": ack["pack_root"]}, indent=2) + "\n")
                try:
                    deadline = time.monotonic() + 35
                    while True:
                        text = stdout_path.read_text(errors="replace") + stderr_path.read_text(errors="replace")
                        matches = re.findall(r"Started server process \[(\d+)\]", text)
                        if matches and record["api_identity"] is None:
                            pid = int(matches[-1])
                            current = identity(pid)
                            if current is not None:
                                # Only a PID reported by this invocation's exclusive log
                                # can be adopted, and its private startup identity must match.
                                env = dict(part.split(b"=", 1) for part in Path(f"/proc/{pid}/environ").read_bytes().split(b"\0") if b"=" in part)
                                assert Path(env[b"LVW_DATA_ROOT"].decode()).samefile(stable)
                                assert env[b"LVW_PORT"].decode() == str(ack["port"])
                                assert Path(f"/proc/{pid}/cwd").samefile(Path(ack["pack_root"]))
                                command = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
                                assert b"lvw/run_local.py" in command
                                record["api_identity"] = current
                                (evidence / f"{phase}-api-identity.json").write_text(json.dumps({
                                    "identity": current, "candidate_sha": ack["candidate_sha"],
                                    "pack_root": ack["pack_root"], "data_root": str(stable),
                                    "port": ack["port"]}, indent=2) + "\n")
                        if record["api_identity"] is not None:
                            try:
                                with urllib.request.urlopen(f"http://127.0.0.1:{ack['port']}/health", timeout=.5) as response:
                                    if response.status == 200:
                                        break
                            except OSError:
                                pass
                        assert entry.poll() is None, "ENTRY_EXITED_BEFORE_READY"
                        assert time.monotonic() < deadline, "ENTRY_STARTUP_DEADLINE"
                        time.sleep(.1)
                    sys.argv = [ack["browser_case"], "--url", f"http://127.0.0.1:{ack['port']}",
                        "--evidence", str(evidence), "--plan", ack["browser_plan"],
                        "--phase", phase, "--chromium", ack["chromium"]]
                    runpy.run_path(ack["browser_case"], run_name="__main__")
                    if phase == "A":
                        # Separately labelled API fixture for controlled-media retention;
                        # the primary document above was created through the real UI.
                        sample = Path(ack["media_fixture"]).read_bytes()
                        boundary = "LVWOwnedRetentionFixture"
                        multipart = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"retention.png\"\r\n"
                                     "Content-Type: image/png\r\n\r\n").encode() + sample + f"\r\n--{boundary}--\r\n".encode()
                        media = api("/api/v1/media", body=multipart,
                                    content_type=f"multipart/form-data; boundary={boundary}",
                                    key="owned-native-media-upload")
                        baseline = json.loads((evidence / "A-save-beta.json").read_text())["data"]
                        request = {"title": "API fixture: media retention, no inference",
                            "media_ref_id": media["id"], "spec": baseline["shot"]["spec"],
                            "editor": baseline["editor"], "source": {
                                "kind": "manual", "model_run_id": None, "origin_revision_id": None}}
                        saved = api("/api/v1/workbench/documents", body=json.dumps(request).encode(),
                                    key="owned-native-entry-retention")
                        (evidence / "A-api-media-fixture.json").write_text(json.dumps({
                            "label": "API manual fixture, not UI attachment or model inference",
                            "media": media, "document": saved}, ensure_ascii=False, indent=2) + "\n")
                    else:
                        prior = json.loads((evidence / "A-api-media-fixture.json").read_text())
                        media = api("/api/v1/media/" + prior["media"]["id"])
                        saved = api("/api/v1/workbench/documents/" + prior["document"]["shot"]["id"])
                        assert media == prior["media"]
                        assert saved == prior["document"]
                        assert saved["shot"]["media_ref_id"] == media["id"]
                        (evidence / "B-api-media-fixture.json").write_text(json.dumps({
                            "media": media, "document": saved}, ensure_ascii=False, indent=2) + "\n")
                        if ack.get("context_case"):
                            sys.argv = [ack["context_case"], "--url", f"http://127.0.0.1:{ack['port']}",
                                "--evidence", str(evidence), "--plan", ack["browser_plan"],
                                "--chromium", ack["chromium"], "--accounting-source", ack["browser_case"]]
                            runpy.run_path(ack["context_case"], run_name="__main__")
                finally:
                    owned = record["api_identity"]
                    if owned is not None:
                        current = identity(owned["pid"])
                        if current and current["birth"] == owned["birth"] and current["state"] != "Z":
                            os.kill(owned["pid"], signal.SIGINT)
                        deadline = time.monotonic() + 8
                        while time.monotonic() < deadline:
                            current = identity(owned["pid"])
                            if current is None or current["birth"] != owned["birth"] or current["state"] == "Z":
                                record["api_exited_observed"] = True
                                break
                            time.sleep(.1)
                    try:
                        entry.wait(timeout=10)
                        record["native_entry_reaped"] = True
                        record["native_entry_returncode"] = entry.returncode
                    except subprocess.TimeoutExpired:
                        # No arbitrary Windows tree kill: preserve an explicit cleanup failure.
                        record["native_entry_cleanup"] = "UNCONFIRMED_NO_TREE_KILL"
                    record["listener_absent"] = not listening(ack["port"])
            assert record["api_exited_observed"] and record["native_entry_reaped"] and record["listener_absent"], record
            logs = stdout_path.read_text(errors="replace") + stderr_path.read_text(errors="replace")
            assert "Application shutdown complete" in logs, "GRACEFUL_SHUTDOWN_NOT_PROVEN"
            assert not scratch.exists(), "OWNED_SCRATCH_NOT_REMOVED"
            assert (stable / "lvw.sqlite3").is_file(), "STABLE_DATABASE_REMOVED"
            assert not listening(11434)
        outcome["result"] = "PASS_ACTUAL_ENTRY_TWO_GENERATIONS_ONLY"
    except BaseException as error:
        outcome["result"] = "FAIL"
        outcome["error"] = repr(error)
        raise
    finally:
        outcome["listener_absent"] = not listening(ack["port"])
        (evidence / "launcher-lifecycle-result.json").write_text(json.dumps(outcome, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
