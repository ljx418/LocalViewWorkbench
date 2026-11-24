"""Two-generation lifecycle for the single workbench UI acceptance case.

Not a reusable Harness. Requires a frozen finite authorization JSON and the
existing bounded_exec supervisor. No product code is replaced or patched.
"""
import hashlib
import json
import os
from pathlib import Path
import runpy
import signal
import socket
import subprocess
import sys
import time
import urllib.request


def birth(pid):
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
        return raw[raw.rfind(")") + 2:].split()[19]
    except (OSError, IndexError):
        return None


def listener(port):
    with socket.socket() as sock:
        sock.settimeout(.2)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def main(authorization_path):
    auth = json.loads(authorization_path.read_text())
    assert auth["kind"] == "R1_WORKBENCH_TWO_GENERATION_UI_ACK"
    assert time.time() < auth["expires_at"]
    evidence = Path(auth["evidence_root"])
    assert evidence.is_dir() and not evidence.is_symlink()
    (evidence / "execution.claim").open("x").close()
    for file, expected in auth["file_bindings"].items():
        assert hashlib.sha256(Path(file).read_bytes()).hexdigest() == expected, file
    port, model_port = auth["api_port"], auth["unavailable_model_port"]
    assert not listener(port) and not listener(model_port)
    assert not Path(auth["data_root"]).exists()
    os.environ.update(auth["environment"])
    server_code = (
        "from pathlib import Path; import uvicorn; "
        "from app.config import Settings; from app.main import create_app; "
        "import sys; settings=Settings(data_root=Path(sys.argv[1]), "
        "static_root=Path(sys.argv[2]), ollama_endpoint=sys.argv[4]); "
        "uvicorn.run(create_app(settings),host='127.0.0.1',port=int(sys.argv[3]),"
        "log_level='info',access_log=True)"
    )
    results = []

    def cancel(signum, frame):
        raise RuntimeError(f"ACCEPTANCE_CANCELLED:{signum}")

    signal.signal(signal.SIGTERM, cancel)
    signal.signal(signal.SIGINT, cancel)
    outcome = {"result": "NOT_FINISHED", "generations": results,
               "candidate_sha": auth["candidate_sha"], "model_actions": 0,
               "native_model_starts": 0, "stage_pass": False}
    try:
        for phase in ("A", "B"):
            assert not listener(port) and not listener(model_port)
            with (evidence / f"{phase}-api.stdout.log").open("xb") as stdout, \
                    (evidence / f"{phase}-api.stderr.log").open("xb") as stderr:
                server = subprocess.Popen([
                    auth["python"], "-B", "-c", server_code,
                    auth["data_root"], auth["static_root"], str(port),
                    f"http://127.0.0.1:{model_port}/api/chat"],
                    cwd=auth["pack_root"], env=dict(os.environ),
                    stdout=stdout, stderr=stderr, stdin=subprocess.DEVNULL,
                    start_new_session=True)
                generation = {"phase": phase, "pid": server.pid, "birth": birth(server.pid),
                              "reaped": False, "listener_absent": False}
                results.append(generation)
                try:
                    assert generation["birth"] is not None
                    deadline = time.monotonic() + 12
                    while True:
                        assert server.poll() is None, "API_EXITED_BEFORE_READY"
                        try:
                            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as response:
                                assert response.status == 200
                                break
                        except OSError:
                            if time.monotonic() >= deadline:
                                raise RuntimeError("API_STARTUP_DEADLINE")
                            time.sleep(.1)
                    sys.argv = [auth["browser_case"], "--url", f"http://127.0.0.1:{port}",
                        "--evidence", str(evidence), "--plan", auth["browser_plan"],
                        "--phase", phase, "--chromium", auth["chromium"]]
                    runpy.run_path(auth["browser_case"], run_name="__main__")
                    assert not listener(model_port)
                finally:
                    # Popen owns this unreaped PID. Signal only this exact child.
                    if server.poll() is None:
                        assert birth(server.pid) == generation["birth"]
                        server.terminate()
                        try:
                            server.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            generation["forced_kill"] = True
                            assert birth(server.pid) == generation["birth"]
                            server.kill()
                            server.wait(timeout=2)
                    generation["returncode"] = server.returncode
                    generation["reaped"] = server.poll() is not None
                    generation["listener_absent"] = not listener(port)
                    assert generation["reaped"] and generation["listener_absent"]
            api_errors = (evidence / f"{phase}-api.stderr.log").read_text()
            generation["graceful_shutdown_observed"] = (
                "Application shutdown complete" in api_errors
                and not generation.get("forced_kill", False))
            assert generation["graceful_shutdown_observed"], generation
        assert len({(item["pid"], item["birth"]) for item in results}) == 2
        for phase in ("A", "B"):
            text = (evidence / f"{phase}-api.stdout.log").read_text()
            assert 'POST /api/v1/jobs/analyze' not in text
            assert 'POST /api/v1/runtime/' not in text
        outcome["result"] = "PASS_MANUAL_UI_TWO_GENERATIONS_ONLY"
    except BaseException as error:
        outcome["result"] = "FAIL"
        outcome["error"] = repr(error)
        raise
    finally:
        outcome["api_listener_absent"] = not listener(port)
        outcome["model_listener_absent"] = not listener(model_port)
        (evidence / "lifecycle-result.json").write_text(json.dumps(outcome, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
