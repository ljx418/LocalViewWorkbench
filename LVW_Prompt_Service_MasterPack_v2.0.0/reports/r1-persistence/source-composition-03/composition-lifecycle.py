"""SOURCE ONLY: the two owned API generations of the source composition.

The mechanics are the ones of the accepted `ui-correction-02/browser-lifecycle.py`
and of the accepted `reports/r1-persistence/workbench-browser-lifecycle.py`:
one API child per generation, its own PID and birth, a graceful shutdown, the
absence of its listener afterwards and the reaping of the exact child.

It is NOT a reusable Harness and it adds no guard and no platform.  The
browser accounting is NOT re-implemented here: the case borrows it from the
accepted `ui-correction-02/browser-case.py`.

The provider is NOT owned by this script.  It is started, when the
authorization binds it, by the CASE through the PUBLIC runtime control of the
product, and it is released only through the SAME public control.  This
script never spawns a provider, never signals a provider and never guesses a
PID: the provider is a Windows original handle generation and only its
production owner may stop it.  The terminal of that generation must be
KNOWN; an unknown terminal is a failure and it is preserved as one.

The budget is NOT re-implemented here either: the real reservation of the
existing budget owner (`tools/local_program_authority.py` and the real
`program02.sqlite`) is the one that pays for the ONE model action, through
the environment that the product already reads (`LVW_REQUIRE_BUDGET`,
`LVW_AUTHORIZATION_CHILD`).  The ledger is only READ here, in the read only
mode, and it is never mutated by this script.  `LVW_PROVIDER_LEDGER` is the
ACTION LEDGER of the provider, a file of JSON lines; it is NOT the sqlite
ledger of the budget owner and it is never confused with it.

This file is source only.  It is never imported and never executed before a
separately frozen root ACK.
"""
import hashlib
import json
import os
from pathlib import Path
import runpy
import signal
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request


def birth(pid):
    try:
        raw = Path("/proc/%d/stat" % pid).read_text()
        return raw[raw.rfind(")") + 2:].split()[19]
    except (OSError, IndexError):
        return None


def listener(port):
    with socket.socket() as sock:
        sock.settimeout(.2)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def public_control(port, path, method="POST"):
    """One call to a PUBLIC control of the running API.

    It is a real HTTP call to the real service; it is not a private call and
    it is not a direct call to the provider.
    """
    request = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path),
                                     headers={"X-LVW-Control": "local-ui"}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return {"status": response.status, "body": response.read().decode("utf-8")}
    except urllib.error.HTTPError as error:
        return {"status": error.code, "body": error.read().decode("utf-8")}
    except OSError as error:
        return {"status": None, "body": repr(error)}


def body_of(control):
    try:
        return json.loads(control["body"])["data"]
    except Exception:  # noqa: BLE001
        return None


def read_reservation(ledger, child_path, run=None):
    """The state of the reserved child, READ ONLY.

    The reservation of the existing budget owner is the truth of the budget.
    This script never reserves, never settles and never closes it.
    """
    uri = "file:%s?mode=ro" % ledger
    columns = ("run, stage, cap, seconds, full, cpu, starts, active, calls, "
               "child_path, child_hash")
    child = Path(child_path)
    digest = hashlib.sha256(child.read_bytes()).hexdigest()
    with sqlite3.connect(uri, uri=True) as db:
        if run:
            rows = list(db.execute("SELECT %s FROM children WHERE run = ?" % columns, (run,)))
        else:
            rows = list(db.execute(
                "SELECT %s FROM children WHERE child_path = ? OR child_hash = ?" % columns,
                (str(child.resolve()), digest)))
    return [dict(zip(["run", "stage", "cap", "seconds", "full", "cpu", "starts", "active",
                      "calls", "child_path", "child_hash"], row)) for row in rows]


def assert_bound(row, budget):
    """The reservation must be the reservation of the BOUND child."""
    digest = hashlib.sha256(Path(budget["child"]).read_bytes()).hexdigest()
    assert row["child_hash"] == digest, "THE_BUDGET_RESERVATION_IS_NOT_THE_BOUND_ONE"
    assert row["active"] == 1, "THE_BUDGET_RESERVATION_IS_NOT_ACTIVE"


def provider_calls(action_ledger):
    """The ACTION LEDGER of the provider: the real inference sends.

    It is a file of JSON lines and it is the evidence of the provider and
    NOT the HTTP counter of the analysis requests.
    """
    if not action_ledger or not Path(action_ledger).is_file():
        return {"path": action_ledger, "present": False, "provider_call_started": 0,
                "provider_response_received": 0, "provider_call_failed": 0}
    counts = {"provider_call_started": 0, "provider_response_received": 0,
              "provider_call_failed": 0}
    with open(action_ledger, "r", encoding="utf-8") as stream:
        for line in stream:
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line).get("event")
            except ValueError:
                continue
            if event in counts:
                counts[event] += 1
    return {"path": action_ledger, "present": True, **counts}


def main(authorization_path):
    auth = json.loads(authorization_path.read_text())
    assert auth["kind"] == "R1_WORKBENCH_SOURCE_COMPOSITION_ACK", \
        "THE_AUTHORIZATION_IS_NOT_THE_BOUND_ONE"
    assert time.time() < auth["expires_at"], "THE_AUTHORIZATION_EXPIRED"
    evidence = Path(auth["evidence_root"])
    assert evidence.is_dir() and not evidence.is_symlink()
    (evidence / "execution.claim").open("x").close()
    for file, expected in auth["file_bindings"].items():
        assert hashlib.sha256(Path(file).read_bytes()).hexdigest() == expected, file
    port = auth["api_port"]
    model_port = auth["model_port"]
    assert model_port == 11434, "THE_MODEL_PORT_IS_NOT_THE_ONE_OF_THE_PROVIDER_CONTRACT"
    assert not listener(port), "THE_API_PORT_IS_ALREADY_BUSY"
    assert not Path(auth["data_root"]).exists(), "THE_DATA_ROOT_IS_NOT_FRESH"

    budget = auth.get("budget") or {}
    provider = auth.get("provider") or {}
    environment = dict(auth["environment"])
    if budget.get("required"):
        # The product refuses a model action without the reservation of the
        # existing budget owner.  The binding of the ACK is what is used.
        assert budget.get("ledger"), "THE_BUDGET_LEDGER_IS_NOT_BOUND"
        assert budget.get("child"), "THE_BUDGET_CHILD_IS_NOT_BOUND"
        assert Path(budget["ledger"]).is_file(), "THE_BUDGET_LEDGER_IS_MISSING"
        assert Path(budget["child"]).is_file(), "THE_BUDGET_CHILD_DOCUMENT_IS_MISSING"
        environment["LVW_REQUIRE_BUDGET"] = "1"
        environment["LVW_AUTHORIZATION_CHILD"] = budget["child"]
        if provider.get("action_ledger"):
            environment["LVW_PROVIDER_LEDGER"] = provider["action_ledger"]
    os.environ.update(environment)
    # The launch environment of the API CHILD may be overridden by the
    # frozen authorization, and ONLY for that child: the case and the
    # browser keep the environment of the ACK unchanged.  The reason is the
    # temporary directory: the headless browser needs a Linux temporary
    # directory and the Windows original handle generation of the provider
    # needs the native NTFS scratch.  The budget and the ledger of the
    # provider are passed unchanged.
    api_environment = dict(os.environ)
    api_environment.update(auth.get("api_environment") or {})

    server_code = (
        "from pathlib import Path; import uvicorn; "
        "from app.config import Settings; from app.main import create_app; "
        "import sys; settings=Settings(data_root=Path(sys.argv[1]), "
        "static_root=Path(sys.argv[2]), ollama_endpoint=sys.argv[4], "
        "model=sys.argv[5], ollama_executable=Path(sys.argv[6])); "
        "uvicorn.run(create_app(settings),host='127.0.0.1',port=int(sys.argv[3]),"
        "log_level='info',access_log=True)"
    )
    results = []
    calls_before = None

    def cancel(signum, frame):
        raise RuntimeError("COMPOSITION_CANCELLED:%s" % signum)

    signal.signal(signal.SIGTERM, cancel)
    signal.signal(signal.SIGINT, cancel)
    outcome = {"result": "NOT_FINISHED", "generations": results,
               "candidate_sha": auth["candidate_sha"],
               "analyze_post_count": 0, "provider_action_ledger": None,
               "mother_child_debit_delta": None, "model_actions": None,
               "native_model_starts": 0, "stage_pass": False,
               "independent_review": False, "human_signoff": False}
    try:
        if budget.get("required"):
            reservation = read_reservation(budget["ledger"], budget["child"],
                                          budget.get("run"))
            assert reservation, "THE_BUDGET_RESERVATION_IS_NOT_THE_BOUND_ONE"
            assert_bound(reservation[0], budget)
            calls_before = reservation[0]["calls"]
            outcome["budget_reservation"] = {"child": budget["child"],
                                             "ledger": budget["ledger"], "rows": reservation,
                                             "access": "read only; this script never reserves, "
                                             "never settles and never closes a reservation"}
        for phase in ("A", "B"):
            assert not listener(port)
            if phase == "B":
                # The model state of the second generation is recorded BEFORE
                # the second API starts, so that the case can prove it.
                (evidence / "B-model-listener.json").write_text(json.dumps({
                    "port": model_port, "absent": not listener(model_port),
                    "checked_before_generation_b": True}, indent=2) + "\n")
            profile = Path(auth["scratch_root"]) / ("browser-profile-%s" % phase)
            profile.mkdir(parents=True, exist_ok=True)
            with (evidence / ("%s-api.stdout.log" % phase)).open("xb") as stdout, \
                    (evidence / ("%s-api.stderr.log" % phase)).open("xb") as stderr:
                server = subprocess.Popen([
                    auth["python"], "-B", "-c", server_code,
                    auth["data_root"], auth["static_root"], str(port),
                    "http://127.0.0.1:%d/api/chat" % model_port,
                    provider.get("model") or "gemma4:26b",
                    provider.get("executable") or ""],
                    cwd=auth["pack_root"], env=api_environment,
                    stdout=stdout, stderr=stderr, stdin=subprocess.DEVNULL,
                    start_new_session=True)
                generation = {"phase": phase, "pid": server.pid, "birth": birth(server.pid),
                              "reaped": False, "listener_absent": False}
                results.append(generation)
                try:
                    assert generation["birth"] is not None
                    deadline = time.monotonic() + 20
                    while True:
                        assert server.poll() is None, "API_EXITED_BEFORE_READY"
                        try:
                            with urllib.request.urlopen(
                                    "http://127.0.0.1:%d/health" % port, timeout=1) as response:
                                assert response.status == 200
                                break
                        except OSError:
                            if time.monotonic() >= deadline:
                                raise RuntimeError("API_STARTUP_DEADLINE")
                            time.sleep(.1)
                    sys.argv = [auth["browser_case"], "--url", "http://127.0.0.1:%d" % port,
                        "--evidence", str(evidence), "--plan", auth["browser_plan"],
                        "--phase", phase, "--chromium", auth["chromium"],
                        "--accounting-source", auth["accounting_source"],
                        "--authorization", str(authorization_path),
                        "--profile", str(profile)]
                    namespace = runpy.run_path(auth["browser_case"], run_name="__main__")
                    case_result = namespace.get("COMPOSITION_RESULT") or {}
                    assert case_result.get("result") == "PASS", case_result
                finally:
                    # The production owner of the provider generation must be
                    # asked for the cleanup of ITS OWN generation, also when
                    # the phase failed.  A failure of that release must never
                    # skip the exact termination and the reap of the API
                    # child below, and the outcome is always written.
                    if phase == "A":
                        try:
                            outcome["provider_release"] = reuse_or_fallback(
                                port, provider, evidence)
                        except BaseException as error:  # noqa: BLE001
                            outcome["provider_release"] = {
                                "attempted": True, "released": False, "known_terminal": False,
                                "failure": "THE_RELEASE_OF_THE_PROVIDER_GENERATION_FAILED",
                                "error": repr(error)}
                        try:
                            (evidence / "provider-release.json").write_text(
                                json.dumps(outcome["provider_release"], indent=2,
                                           ensure_ascii=False) + "\n")
                        except OSError:
                            pass
                    try:
                        if server.poll() is None:
                            # Popen owns this unreaped PID.  Only this exact
                            # child is signalled and its birth is verified
                            # first.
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
                    finally:
                        outcome["api_child_reaped"] = generation.get("reaped", False)
                        outcome["api_child_listener_absent"] = generation.get("listener_absent",
                                                                              False)
                    assert generation["reaped"] and generation["listener_absent"]
            api_errors = (evidence / ("%s-api.stderr.log" % phase)).read_text()
            generation["graceful_shutdown_observed"] = (
                "Application shutdown complete" in api_errors
                and not generation.get("forced_kill", False))
            assert generation["graceful_shutdown_observed"], generation
            if phase == "A":
                # The KNOWN terminal of the provider generation is mandatory
                # before the second generation and before any PASS.  An
                # unknown terminal is a failure and it is kept as one.
                release = outcome.get("provider_release") or {}
                if provider.get("release") or provider.get("start"):
                    assert release.get("known_terminal") is True, \
                        "THE_TERMINAL_OF_THE_PROVIDER_GENERATION_IS_UNKNOWN:%s" \
                        % release.get("failure")
        assert len({(item["pid"], item["birth"]) for item in results}) == 2

        # -- the three SEPARATE counts -------------------------------------
        # 1. the HTTP counter of the analysis requests. It is NOT the model
        #    action evidence and it is never labelled as such.
        analyze_posts = 0
        for phase in ("A", "B"):
            text = (evidence / ("%s-api.stdout.log" % phase)).read_text()
            analyze_posts += text.count("POST /api/v1/jobs/analyze")
        outcome["analyze_post_count"] = analyze_posts
        # 2. the ACTION LEDGER of the provider: the real inference sends.
        ledger = provider_calls(provider.get("action_ledger"))
        outcome["provider_action_ledger"] = ledger
        # 3. the debit of the existing mother child in the real ledger.
        if budget.get("required"):
            reservation = read_reservation(budget["ledger"], budget["child"],
                                          budget.get("run"))
            assert reservation, "THE_BUDGET_RESERVATION_VANISHED"
            assert_bound(reservation[0], budget)
            outcome["mother_child_debit_delta"] = reservation[0]["calls"] - calls_before
            outcome["budget_reservation_after"] = reservation
        assert analyze_posts == 1, "THE_ANALYSIS_POST_COUNT_IS_NOT_ONE:%d" % analyze_posts
        assert ledger["provider_call_started"] == 1, \
            "THE_REAL_INFERENCE_COUNT_IS_NOT_ONE:%d" % ledger["provider_call_started"]
        if budget.get("required"):
            assert outcome["mother_child_debit_delta"] == 1, \
                "THE_MOTHER_CHILD_DEBIT_IS_NOT_ONE:%s" % outcome["mother_child_debit_delta"]
        outcome["model_actions"] = ledger["provider_call_started"]
        outcome["result"] = "PASS_SOURCE_COMPOSITION_TWO_GENERATIONS_ONLY"
    except BaseException as error:
        outcome["result"] = "FAIL"
        outcome["error"] = repr(error)
        raise
    finally:
        outcome["api_listener_absent"] = not listener(port)
        outcome["model_listener_present"] = listener(model_port)
        outcome.setdefault("provider_release", {
            "attempted": False, "released": False, "known_terminal": False,
            "reason": "the release happens at the end of the first generation and it was "
                      "not reached"})
        (evidence / "lifecycle-result.json").write_text(
            json.dumps(outcome, indent=2, ensure_ascii=False) + "\n")


def reuse_or_fallback(port, provider, evidence):
    """Reuse the terminal proof of the case, or ask for the fallback cleanup.

    The CASE releases the provider generation BEFORE the browser accounting
    of the phase closes, because that accounting observes every new
    descendant of the case and the Windows wrapper of the provider is one
    of them.  The proof of that terminal is the raw answer of the public
    stop and of the public status.

    A redundant stop of an already released generation is NOT issued: the
    proof is reused and verified.  Only when the proof is missing or its
    terminal is unknown, the production owner is asked for its cleanup
    through the public cleanup control, and the first failure is kept.
    """
    proof = evidence / "A-provider-release.json"
    if not provider.get("release"):
        # The authorization does not bind a release.  The only cleanup path
        # is the public cleanup control of the production owner and its own
        # verdict is the proof of the terminal.
        cleanup = public_control(port, "/api/v1/runtime/resources/cleanup")
        verdict = body_of(cleanup) or {}
        known = bool(cleanup.get("status") == 200 and verdict.get("verified"))
        return {"attempted": False, "known_terminal": known, "released": known,
                "failure": None if known else
                "THE_TERMINAL_OF_THE_PROVIDER_GENERATION_IS_UNKNOWN",
                "cleanup": cleanup, "cleanup_status": verdict.get("status"),
                "cleanup_verified": verdict.get("verified"),
                "fallback_cleanup_requested": True, "reused": False}
    if proof.is_file():
        try:
            record = json.loads(proof.read_text())
        except ValueError:
            record = {"attempted": False, "known_terminal": False,
                      "failure": "THE_PROOF_OF_THE_TERMINAL_IS_UNREADABLE"}
    else:
        record = {"attempted": False, "known_terminal": False,
                  "failure": "THE_PROOF_OF_THE_TERMINAL_IS_MISSING"}
    if record.get("known_terminal") is True:
        record["reused"] = True
        record["fallback_cleanup_requested"] = False
        return record
    record["reused"] = False
    record.setdefault("failure", "THE_TERMINAL_OF_THE_PROVIDER_GENERATION_IS_UNKNOWN")
    cleanup = public_control(port, "/api/v1/runtime/resources/cleanup")
    record["cleanup"] = cleanup
    verdict = body_of(cleanup) or {}
    record["cleanup_status"] = verdict.get("status")
    record["cleanup_verified"] = verdict.get("verified")
    record["fallback_cleanup_requested"] = True
    # The first failure is never erased by a later cleanup that succeeds.
    return record


if __name__ == "__main__":
    main(Path(sys.argv[1]))
