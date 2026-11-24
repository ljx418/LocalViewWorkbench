"""SOURCE ONLY: the focused composition of the changed frontend with the model origin.

Two owned API generations and at most two headless browser lifetimes.  Exactly
ONE public image analysis happens and it happens in generation A.  Generation B
performs no analysis at all: it reopens the saved document, edits it, saves it
and exports it while the model is unavailable.

Nothing is simulated.  There is no database mock, no provider mock, no private
service call and no fabricated completed job: every fact is read from the
real public HTTP surface of the running API or from the real browser.

The browser accounting is NOT re-implemented here.  It is borrowed from the
accepted `ui-correction-02/browser-case.py` through `runpy`, exactly like the
accepted `ui-correction-02/context-case.py` does it.  The two-generation
mechanics are NOT re-implemented here either: they live in
`composition-lifecycle.py`.

The provider is NOT owned by this case.  When the authorization binds a start,
the case uses the PUBLIC runtime control of the product, through the user
interface itself, and the runtime of the product stays the owner of that
generation.  This case never spawns a provider and never signals a provider.

This file is source only: it is never imported and never executed before a
separately frozen root ACK.  When it is executed it starts ONE headless
browser of its own, which is bounded and accounted, and it never starts a
service, a provider or a model by itself.
"""
import argparse
import hashlib
import json
import os
import runpy
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

SELECTORS = {
    "naturalZh": "#draft-natural-zh", "naturalEn": "#draft-natural-en",
    "imagePrompt": "#draft-image-prompt", "videoPrompt": "#draft-video-prompt",
    "negative": "#draft-negative", "tags": ".tag-field input",
}
FIELDS = tuple(SELECTORS)
TERMINAL = {"succeeded", "partial", "failed", "cancelled", "interrupted"}

# The result of the phase.  The lifecycle reads it after the case returns.
COMPOSITION_RESULT = None


def sha256_of_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_of_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Recorder:
    """The original responses and request metadata of the case.

    The bodies are the bytes that the real server sent.  They are never
    rewritten and never replaced by a fixture.
    """

    def __init__(self):
        self.responses = []

    def attach(self, page):
        page.on("response", self._record)

    def _record(self, response):
        self.responses.append(response)

    def select(self, predicate):
        return [item for item in self.responses if predicate(item)]

    def text_of(self, response):
        try:
            return response.body().decode("utf-8")
        except Exception as error:  # noqa: BLE001 - the raw bytes may be gone
            return "<<BODY_UNAVAILABLE:%s>>" % repr(error)

    def record(self, response, name):
        """One original exchange, preserved as it was."""
        request = response.request
        try:
            request_body = request.post_data
        except Exception:  # noqa: BLE001
            request_body = None
        headers = {}
        for key in ("idempotency-key", "if-match", "content-type", "x-lvw-control"):
            value = request.headers.get(key)
            if value is not None:
                headers[key] = value
        return {"name": name, "url": response.url, "method": request.method,
                "status": response.status, "request_headers": headers,
                "request_body": request_body, "response_body": self.text_of(response)}


class Composition:
    """One phase of the composition, on one owned API generation."""

    def __init__(self, args, plan, auth, result, write):
        self.args = args
        self.plan = plan
        self.auth = auth
        self.result = result
        self.write = write
        self.base = args.url.rstrip("/")
        self.recorder = Recorder()
        # The ACCEPTED job is tracked as soon as the analysis is accepted, so
        # that the cleanup can cancel it if it is still running.
        self.submitted_job_id = None

    # -- the small helpers ------------------------------------------------
    def check(self, message):
        self.result["checks"].append(message)

    def fail(self, message):
        self.result["failures"].append(message)
        raise AssertionError(message)

    def read_editor(self, page):
        return {key: page.locator(SELECTORS[key]).input_value() for key in FIELDS}

    def fill_editor(self, page, values):
        for key in FIELDS:
            page.locator(SELECTORS[key]).fill(values[key])

    def api_get(self, path):
        """A real read on the real public API, with an absolute same origin URL."""
        response = self.context.request.get(self.base + path)
        return response

    def api_json(self, path):
        response = self.api_get(path)
        assert response.status == 200, "%s -> %s %s" % (path, response.status, response.text())
        return response.json()["data"]

    def history(self, document_id):
        """The real history of the document.

        The route answers a PAGE: the items and the cursor of the next
        page.  This case is bounded, so one page must hold the whole
        history and the cursor must be empty.  The production API is not
        changed to match a broken expectation.
        """
        page = self.api_json("/api/v1/workbench/documents/%s/revisions" % document_id)
        assert isinstance(page, dict) and isinstance(page.get("items"), list), \
            "THE_HISTORY_PAGE_IS_MALFORMED"
        assert page.get("next_cursor") is None, "THE_HISTORY_IS_PAGINATED"
        return page["items"]

    def document_of(self, document_id):
        return self.api_json("/api/v1/workbench/documents/%s" % document_id)

    def save(self, page, name, expected_method):
        """One real save through the user interface.

        The original request and the original response are kept.
        """
        with page.expect_response(lambda response:
                "/api/v1/workbench/documents" in response.url
                and response.request.method in ("POST", "PUT")) as pending:
            page.get_by_test_id("document-save").click()
        response = pending.value
        assert response.request.method == expected_method, \
            "THE_SAVE_METHOD_IS_NOT_THE_EXPECTED_ONE:%s" % response.request.method
        assert response.status == (201 if expected_method == "POST" else 200), response.text()
        expect(page.get_by_test_id("document-state")).to_contain_text("已保存到本机数据库")
        exchange = self.recorder.record(response, name)
        self.write(name + ".exchange.json", exchange)
        return exchange, response.json()["data"]

    def export_json(self, page, name):
        with page.expect_download() as pending:
            page.get_by_role("button", name="导出 JSON", exact=True).click()
        target = self.args.evidence / name
        pending.value.save_as(target)
        return target.read_bytes()

    def export_txt(self, page, name):
        with page.expect_download() as pending:
            page.get_by_role("button", name="导出 TXT", exact=True).click()
        target = self.args.evidence / name
        pending.value.save_as(target)
        return target.read_bytes()

    def wait_for_readiness(self, timeout_seconds, label):
        """The readiness of the real model, read from the public API.

        A model that is unavailable is a FAILURE and it is never replaced by
        a fixture: the case stops here and says so.
        """
        deadline = time.monotonic() + timeout_seconds
        last = None
        while time.monotonic() < deadline:
            response = self.api_get("/api/v1/readiness")
            if response.status == 200:
                last = response.json()["data"]
                if last.get("ready"):
                    return last
            time.sleep(0.5)
        raise AssertionError("MODEL_NOT_READY:%s:%s" % (label, json.dumps(last, ensure_ascii=False)))

    def wait_for_terminal_job(self, job_id, timeout_seconds):
        """Wait for the ONE analysis of the case to reach its terminal state."""
        deadline = time.monotonic() + timeout_seconds
        last = None
        while time.monotonic() < deadline:
            response = self.api_get("/api/v1/jobs/%s" % job_id)
            if response.status == 200:
                last = response.json()["data"]
                if last.get("status") in TERMINAL:
                    return last
            time.sleep(0.5)
        raise AssertionError("ANALYSIS_TIMEOUT:%s" % json.dumps(last, ensure_ascii=False))

    def public_control(self, path, method="POST", headers=None):
        """One call to a PUBLIC control of the running API.

        It is a real same origin HTTP call to the real service.  It is not
        a private call and it is not a direct call to the provider.
        """
        request_headers = {"X-LVW-Control": "local-ui"}
        request_headers.update(headers or {})
        request = urllib.request.Request(self.base + path, headers=request_headers,
                                         method=method)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return {"status": response.status, "body": response.read().decode("utf-8")}
        except urllib.error.HTTPError as error:
            return {"status": error.code, "body": error.read().decode("utf-8")}
        except OSError as error:
            return {"status": None, "body": repr(error)}

    def current_job(self):
        """The real public state of the submitted job, or None."""
        if not self.submitted_job_id:
            return None
        response = self.api_get("/api/v1/jobs/%s" % self.submitted_job_id)
        if response.status != 200:
            return None
        return response.json()["data"]

    def provider_handling(self):
        """The cleanup of the provider generation, on BOTH paths.

        The order is fixed and it is the order of the product:

        1. a job that is still not terminal is cancelled **once** through the
           public control of the product, with the header that the candidate
           requires and a stable idempotency key, and the real public job is
           awaited for a bounded time.  The closing of a request is not a
           cancellation;
        2. only then the production owner is asked for the release of **its
           own** generation, through the public runtime control, and it
           decides the permission;
        3. if no owned generation was ever created, that is recorded as
           NOT_CREATED with the actual returned runtime state, and no
           fictional release is invented.

        Nothing is sent twice, no provider PID is signalled, and a missing or
        unknown terminal stays a failure with its raw evidence.
        """
        provider = self.auth["provider"]
        record = {"job_id": self.submitted_job_id, "cancel": None,
                  "job_after_cancel": None, "job_terminal_released": None}

        # -- 1. the job that may still be running --------------------------
        if self.submitted_job_id:
            current = self.current_job()
            if current and current.get("status") not in TERMINAL:
                cancel = self.public_control(
                    "/api/v1/jobs/%s/cancel" % self.submitted_job_id,
                    headers={"Idempotency-Key": "source-composition-cancel-%s"
                                              % self.submitted_job_id})
                record["cancel"] = cancel
                deadline = time.monotonic() + 30
                last = None
                while time.monotonic() < deadline:
                    last = self.current_job()
                    if last and last.get("status") in TERMINAL:
                        break
                    time.sleep(0.5)
                record["job_after_cancel"] = last
                record["job_terminal_released"] = bool(
                    last and last.get("status") in TERMINAL
                    and last.get("resource_state") == "released")
                self.write("%s-job-cancel.json" % self.args.phase, record)

        # -- 2. the production owner and ITS OWN generation -----------------
        status = self.public_control("/api/v1/runtime/status", method="GET")
        state = None
        try:
            state = json.loads(status["body"])["data"]
        except Exception:  # noqa: BLE001
            state = None
        ollama = (state or {}).get("ollama") or {}
        if not ollama.get("managed"):
            # No owned generation exists: there is no terminal to prove and
            # no release to ask for.  The actual runtime state is the proof.
            record.update({"attempted": False, "state": "NOT_CREATED",
                           "known_terminal": True, "released": True, "failure": None,
                           "runtime_status": status, "runtime_state": state,
                           "reason": "no owned provider generation was created, so there is "
                                     "no release to ask for; the actual runtime state is the "
                                     "evidence"})
            self.write("%s-provider-release.json" % self.args.phase, record)
            return record
        stop = self.public_control("/api/v1/runtime/ollama/stop")
        status = self.public_control("/api/v1/runtime/status", method="GET")
        state = None
        try:
            state = json.loads(status["body"])["data"]
        except Exception:  # noqa: BLE001
            state = None
        ollama = (state or {}).get("ollama") or {}
        known = (stop["status"] == 200 and ollama.get("state") == "stopped"
                 and ollama.get("reachable") is False)
        record.update({"attempted": True, "via": "the public runtime control of the product",
                       "stop": stop, "status": status, "known_terminal": known,
                       "released": known, "failure": None,
                       "state": ollama.get("state"), "reachable": ollama.get("reachable"),
                       "managed": ollama.get("managed"), "reason": ollama.get("reason"),
                       "note": "the terminal proof of the provider generation, taken BEFORE "
                               "the browser accounting of this phase closes"})
        if not known:
            record["failure"] = ("THE_RUNTIME_REFUSED_THE_RELEASE"
                                  if stop.get("status") != 200 else
                                  "THE_TERMINAL_OF_THE_PROVIDER_GENERATION_IS_UNKNOWN")
            record["reason"] = record["failure"]
        self.write("%s-provider-release.json" % self.args.phase, record)
        return record

    def verify_provider_digest(self):
        """The FRESH digest of the model that is really installed.

        ONE explicitly bound read only GET of the tags of the provider,
        taken from this test executor and NOT from the product.  It is
        metadata: there is no preload, no chat, no show and no inference.
        The digest of the previous verified run is the expected identity
        only; it is never the observation.
        """
        provider = self.auth["provider"]
        url = provider.get("tags_endpoint") or "http://127.0.0.1:11434/api/tags"
        expected = provider.get("expected_digest")
        assert expected, "THE_EXPECTED_DIGEST_IS_NOT_BOUND"
        request = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(request, timeout=10) as response:
            raw = response.read()
            observed_at = time.time()
        payload = json.loads(raw.decode("utf-8"))
        models = payload.get("models")
        assert isinstance(models, list), "THE_TAGS_OF_THE_PROVIDER_ARE_MALFORMED"
        matches = [item for item in models if isinstance(item, dict)
                   and provider["model"] in {item.get("name"), item.get("model")}]
        assert len(matches) == 1, "THE_EXPECTED_MODEL_IS_NOT_UNIQUE:%d" % len(matches)
        observed = str(matches[0].get("digest") or "")
        if observed.startswith("sha256:"):
            observed = observed.split(":", 1)[1]
        assert observed == expected, \
            "THE_OBSERVED_DIGEST_IS_NOT_THE_BOUND_ONE:%s" % observed
        self.write("A-model-digest.json", {
            "endpoint": url, "observed_at": observed_at,
            "observed_at_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(observed_at)),
            "model": provider["model"], "expected_digest": expected,
            "observed_digest": observed, "raw_response": raw.decode("utf-8"),
            "note": "one read only metadata GET of the tags of the provider, taken from "
                    "this test executor AFTER the public runtime start and BEFORE the "
                    "one analysis; there is no preload, no chat, no show and no inference"})

    # -- the phase --------------------------------------------------------
    def run(self, phase, record_children):
        args = self.args
        errors, blocked, dialogs = self.result["page_errors"], \
            self.result["blocked_external_requests"], self.result["dialogs"]
        with sync_playwright() as pw:
            if args.profile:
                profile = str(args.profile)
                os.makedirs(profile, exist_ok=True)
                self.context = pw.chromium.launch_persistent_context(
                    profile, executable_path=str(args.chromium), headless=True,
                    viewport={"width": 1440, "height": 1000}, accept_downloads=True,
                    args=["--disable-gpu", "--disable-dev-shm-usage"])
                self.browser = None
                page = self.context.new_page()
            else:
                self.browser = pw.chromium.launch(executable_path=str(args.chromium),
                    headless=True, args=["--disable-gpu", "--disable-dev-shm-usage"])
                self.context = self.browser.new_context(
                    viewport={"width": 1440, "height": 1000}, accept_downloads=True)
                page = self.context.new_page()
            record_children()
            phase_error = None
            try:
                def route(request_route):
                    host = urlsplit(request_route.request.url).hostname
                    if host not in (None, "127.0.0.1", "localhost"):
                        blocked.append(request_route.request.url)
                        request_route.abort()
                    else:
                        request_route.continue_()

                self.context.route("**/*", route)
                self.recorder.attach(page)
                page.on("pageerror", lambda error: errors.append(str(error)))

                def dialog_handler(dialog):
                    dialogs.append({"type": dialog.type, "message": dialog.message})
                    dialog.accept()

                page.on("dialog", dialog_handler)

                # -- the ACTUAL same origin navigation --------------------
                page.goto(self.base + "/", wait_until="domcontentloaded")
                expect(page.get_by_test_id("document-title")).to_be_visible(
                    timeout=self.auth["navigation_timeout_seconds"] * 1000)
                expect(page.get_by_test_id("document-list")).to_be_visible(
                    timeout=self.auth["navigation_timeout_seconds"] * 1000)
                self.check("the page is navigated and the workbench is rendered")

                # -- the served frontend IS the built candidate ----------
                index = self.context.request.get(self.base + "/")
                assert index.status == 200, index.text()
                assert self.auth["expected_script_name"] in index.text(), \
                    "THE_SERVED_SCRIPT_IS_NOT_THE_BUILT_ONE"
                self.check("the served frontend is the built candidate")

                if phase == "A":
                    self.generation_a(page)
                else:
                    self.generation_b(page)
                page.screenshot(path=str(args.evidence / ("%s-desktop.png" % phase)),
                                full_page=True)
                assert not errors, errors
                assert not blocked, blocked
            except BaseException as error:  # noqa: BLE001
                phase_error = error
            finally:
                # The cleanup of the production owner runs on BOTH paths and
                # it runs BEFORE the borrowed accounting of this phase closes.
                # A failure of it never erases the failure of the phase: both
                # are recorded and both are preserved.
                try:
                    self.provider_handling()
                except BaseException as error:  # noqa: BLE001
                    if phase_error is None:
                        raise
                    self.result["provider_handling_error"] = repr(error)
                finally:
                    record_children()
                    if self.browser is not None:
                        self.browser.close()
                    else:
                        self.context.close()
            if phase_error is not None:
                raise phase_error

    # -- generation A -----------------------------------------------------
    def generation_a(self, page):
        auth = self.auth
        provider = auth["provider"]
        manual = self.plan["manual_sentinels"]["A"]
        adopted_edit = self.plan["adopted_edit"]
        title = self.plan["document_title"]

        # -- the provider, through the PUBLIC control of the product ------
        if provider.get("start"):
            self.start_provider_through_the_interface(page)
        readiness = self.wait_for_readiness(auth["readiness_timeout_seconds"], "A")
        self.write("A-readiness.json", readiness)
        assert readiness.get("model") == provider["model"], readiness
        self.check("the model of the readiness is the bound model")
        # The FRESH digest of the model that is really installed, observed
        # AFTER the public runtime start and BEFORE the one analysis.
        self.verify_provider_digest()
        self.check("the fresh digest of the installed model is the bound one")

        # -- 1. the distinctive manual draft, saved and captured ----------
        page.get_by_test_id("document-title").fill(title)
        self.fill_editor(page, manual)
        baseline_editor = self.read_editor(page)
        assert baseline_editor == manual, baseline_editor
        manual_exchange, manual_document = self.save(page, "A-save-manual.json", "POST")
        manual_body = json.loads(manual_exchange["request_body"])
        self.write("A-manual-baseline.json", {
            "editor": baseline_editor, "canonical_spec": manual_body["spec"],
            "request_source": manual_body["source"],
            "mode": page.locator("label:has-text('视觉表达方式') select").input_value(),
            "saved_revision": manual_document["revision"],
            "note": "the canonical specification of the manual draft is the one that the "
                    "OWN request carried and the one that the server stored; it is read "
                    "from the real exchange and it is never invented"})
        assert manual_document["source"]["model_run"] is None, manual_document["source"]
        assert manual_document["source"]["origin_revision_id"] is None, manual_document["source"]
        baseline_export = self.export_json(page, "A-manual-export.json")
        baseline_text = self.export_txt(page, "A-manual-export.txt")
        baseline_revision = manual_document["revision"]["id"]
        document_id = manual_document["shot"]["id"]
        self.check("the manual draft is saved and its baseline is captured")

        # -- 2. the ONE public image analysis -----------------------------
        page.get_by_test_id("image-input").set_input_files(auth["image_path"])
        try:
            expect(page.get_by_test_id("analyze")).to_be_enabled(
                timeout=auth["readiness_timeout_seconds"] * 1000)
        except Exception as error:  # noqa: BLE001
            raise AssertionError("THE_ANALYSIS_BUTTON_NEVER_BECAME_ENABLED:%r" % error)
        with page.expect_response(lambda response:
                response.request.method == "POST"
                and response.url.endswith("/api/v1/jobs/analyze"),
                timeout=auth["analysis_timeout_seconds"] * 1000) as pending:
            page.get_by_test_id("analyze").click()
        analyze_response = pending.value
        analyze_exchange = self.recorder.record(analyze_response, "A-analyze")
        self.write("A-analyze.exchange.json", analyze_exchange)
        assert analyze_response.status == 202, analyze_response.text()
        job = json.loads(analyze_exchange["response_body"])["data"]
        # The ACCEPTED job is tracked immediately.  Its attempt may be null:
        # an accepted job is queued and its attempt is assigned when the job
        # really starts.  The accepted answer is NEVER the attempt oracle.
        self.submitted_job_id = job["id"]
        self.write("A-job.json", {"accepted": job, "job_id": job["id"],
                                  "note": "the accepted answer of the analysis is a queued job; "
                                          "its attempt may be null and it is never the terminal "
                                          "attempt oracle"})
        job = job

        final = self.wait_for_terminal_job(job["id"], auth["analysis_timeout_seconds"])
        self.write("A-job-final.json", final)
        if final["status"] != "succeeded" or not final.get("result_ref"):
            raise AssertionError("THE_ANALYSIS_DID_NOT_SUCCEED:%s"
                                 % json.dumps(final, ensure_ascii=False))
        assert final["resource_state"] == "released", final
        # The attempt belongs to the TERMINAL state of the job and to the
        # real run, and the two must be the same attempt of the same job.
        assert final["attempt_id"], "THE_TERMINAL_JOB_HAS_NO_ATTEMPT"
        model_run = self.api_json("/api/v1/model-runs/%s" % final["result_ref"])
        assert model_run["id"] == final["result_ref"], model_run["id"]
        assert model_run["job_id"] == final["id"], (model_run["job_id"], final["id"])
        assert model_run["attempt_id"] == final["attempt_id"], \
            (model_run["attempt_id"], final["attempt_id"])
        assert model_run["parsed_spec"], "THE_PARSED_SPEC_IS_MISSING"
        assert model_run["model_tag"] == provider["model"], model_run["model_tag"]
        self.write("A-model-identity.json", {
            "model_tag": model_run["model_tag"],
            "model_digest_in_the_run": model_run.get("model_digest"),
            "note": "the product does not carry the digest of the model in the run; the "
                    "digest evidence is the fresh verification that the authorization "
                    "binds and it is recorded as it is",
            "ack_digest_verification": provider.get("digest_verification")})
        media_exchanges = self.recorder.select(lambda item: item.request.method == "POST"
                                               and item.url.endswith("/api/v1/media"))
        assert len(media_exchanges) == 1, "THE_UPLOAD_COUNT_IS_NOT_ONE"
        media_exchange = self.recorder.record(media_exchanges[0], "A-media")
        self.write("A-media.exchange.json", media_exchange)
        media = json.loads(media_exchange["response_body"])["data"]
        assert media["id"], "THE_MEDIA_HAS_NO_ID"
        assert model_run["input_sha256"] == media["sha256"], \
            (model_run["input_sha256"], media["sha256"])
        self.write("A-media.json", media)
        self.check("exactly one public image analysis produced a real run with a "
                   "matching attempt, a released resource and a matching digest")

        # -- 3. the analysis did NOT touch the manual draft ---------------
        expect(page.locator(".topbar .status")).to_contain_text(
            "等待你采纳", timeout=auth["analysis_timeout_seconds"] * 1000)
        assert self.read_editor(page) == baseline_editor, "THE_ANALYSIS_CHANGED_THE_MANUAL_DRAFT"
        status_text = page.locator(".topbar .status").inner_text()
        assert "已采纳到人工稿" not in status_text, status_text
        assert self.export_json(page, "A-after-analysis-export.json") == baseline_export, \
            "THE_ANALYSIS_CHANGED_THE_EXPORTED_SOURCE"
        assert self.export_txt(page, "A-after-analysis-export.txt") == baseline_text
        after = self.document_of(document_id)
        assert after["revision"]["id"] == baseline_revision, "THE_ANALYSIS_MOVED_THE_HEAD"
        assert after["source"]["model_run"] is None, "THE_ANALYSIS_MARKED_THE_SOURCE_AS_ADOPTED"
        self.check("the analysis did not alter the manual draft and did not mark its "
                   "source as adopted")

        # -- 4. the EXPLICIT adoption --------------------------------------
        page.get_by_role("button", name="采纳到人工稿", exact=True).click()
        spec = model_run["parsed_spec"]
        expected = {
            "naturalZh": spec["text_zh"], "naturalEn": spec["text_en"],
            "imagePrompt": spec["text_en"],
            "videoPrompt": "\n".join([value for value in
                                      [spec["text_en"], spec["technical"]["camera_motion"],
                                       spec["technical"]["subject_action"]] if value]),
            "negative": spec["negative"], "tags": ", ".join(spec["tags"]),
        }
        assert self.read_editor(page) == expected, (self.read_editor(page), expected)
        adopted_status = page.locator(".topbar .status").inner_text()
        assert "已采纳到人工稿" in adopted_status, adopted_status
        self.write("A-adopted-editor.json", {"editor": self.read_editor(page),
                                             "status": adopted_status})
        self.check("the explicit adoption replaces the draft with the machine suggestion")

        # -- 5. the save of the adoption -----------------------------------
        adopt_exchange, adopted = self.save(page, "A-save-adopted.json", "PUT")
        request_body = json.loads(adopt_exchange["request_body"])
        assert request_body["source"] == {"kind": "model_adopted",
                                          "model_run_id": model_run["id"],
                                          "origin_revision_id": None}, request_body["source"]
        assert request_body["editor"] == expected, request_body["editor"]
        assert request_body["spec"]["text_zh"] == spec["text_zh"], request_body["spec"]
        origin_revision = adopted["source"]["origin_revision_id"]
        assert origin_revision, "THE_ADOPTION_HAS_NO_ORIGIN"
        assert adopted["source"]["model_run"]["id"] == model_run["id"], adopted["source"]
        self.write("A-adopted-document.json", adopted)
        self.check("the adoption is saved with its real origin and its real source run")

        # -- 6. the ORDINARY edit creates exactly ONE human revision -------
        before = self.history(document_id)
        page.locator(SELECTORS["naturalZh"]).fill(adopted_edit["naturalZh"])
        edit_exchange, edited = self.save(page, "A-save-edited.json", "PUT")
        edit_body = json.loads(edit_exchange["request_body"])
        assert edit_body["source"] == {"kind": "model_adopted", "model_run_id": model_run["id"],
                                       "origin_revision_id": origin_revision}, edit_body["source"]
        after_history = self.history(document_id)
        known = {old["revision"]["id"] for old in before}
        new_items = [item for item in after_history if item["revision"]["id"] not in known]
        assert len(new_items) == 1, "THE_ORDINARY_EDIT_CREATED:%d" % len(new_items)
        created = new_items[0]
        assert created["revision"]["author"] == "human", created["revision"]
        assert edited["revision"]["parent_id"] == adopted["revision"]["id"], edited["revision"]
        assert created["revision"]["parent_id"] == edited["revision"]["parent_id"], created["revision"]
        assert edited["source"]["origin_revision_id"] == origin_revision, edited["source"]
        assert edited["source"]["model_run"]["id"] == model_run["id"], edited["source"]
        again = self.api_json("/api/v1/model-runs/%s" % model_run["id"])
        assert again["raw_response"] == model_run["raw_response"], "THE_RAW_CHANGED"
        self.write("A-history-after-edit.json", after_history)
        self.write("A-human-revision.json", created)
        self.check("the ordinary edit creates exactly one human revision under the same "
                   "adopted base")

        # -- 7. the pre shutdown snapshot of the whole document -------------
        final_document = self.document_of(document_id)
        final_history = self.history(document_id)
        self.write("A-final-document.json", {
            "document": final_document,
            "editor": final_document["editor"],
            "spec": final_document["shot"]["spec"],
            "source": final_document["source"],
            "revision": final_document["revision"],
            "history_ids": [item["revision"]["id"] for item in final_history],
            "history": final_history,
            "raw_response_sha256": sha256_of_text(model_run["raw_response"]),
            "model_run_id": model_run["id"],
            "origin_revision_id": origin_revision,
            "document_id": document_id,
            "document_title": title,
            "note": "this is the truth BEFORE the shutdown; generation B compares the "
                    "reopened document against THIS snapshot and not only against its "
                    "own current record"})
        self.write("A-generation-a-summary.json", {
            "document_id": document_id, "model_run_id": model_run["id"],
            "origin_revision_id": origin_revision,
            "adopted_revision_id": adopted["revision"]["id"],
            "human_revision_id": created["revision"]["id"],
            "raw_response_sha256": sha256_of_text(model_run["raw_response"]),
            "media_sha256": media["sha256"], "input_sha256": model_run["input_sha256"],
            "editor_after_adoption": expected, "document_title": title,
            "history_ids": [item["revision"]["id"] for item in final_history]})

    def start_provider_through_the_interface(self, page):
        """The PUBLIC runtime start, used through the user interface.

        The runtime of the product stays the owner of the generation: this
        case never spawns a provider and it never signals one.
        """
        expect(page.get_by_test_id("runtime-start")).to_be_enabled(
            timeout=self.auth["readiness_timeout_seconds"] * 1000)
        with page.expect_response(lambda response:
                response.request.method == "POST"
                and response.url.endswith("/api/v1/runtime/ollama/start"),
                timeout=self.auth["provider_start_timeout_seconds"] * 1000) as pending:
            page.get_by_test_id("runtime-start").click()
        response = pending.value
        self.write("A-provider-start.json", self.recorder.record(response, "A-provider-start"))
        assert response.status == 200, response.text()
        self.check("the provider was started through the public runtime control")

    # -- generation B -----------------------------------------------------
    def generation_b(self, page):
        auth = self.auth
        evidence = Path(auth["evidence_root"])
        summary = json.loads((evidence / "A-generation-a-summary.json").read_text())
        snapshot = json.loads((evidence / "A-final-document.json").read_text())
        document_id = summary["document_id"]
        origin_revision = summary["origin_revision_id"]
        model_run_id = summary["model_run_id"]
        title = summary["document_title"]
        reopened_edit = self.plan["reopened_edit"]
        dirty_text = self.plan["dirty_export_text"]

        # -- the model state of generation B, as it really is ---------------
        model_state = {"policy": auth["generation_b_model_policy"]}
        readiness = self.api_get("/api/v1/readiness")
        model_state["readiness"] = readiness.json()["data"] if readiness.status == 200 else None
        listener = evidence / "B-model-listener.json"
        if listener.is_file():
            model_state["listener"] = json.loads(listener.read_text())
            model_state["listener_absent"] = model_state["listener"].get("absent")
        self.write("B-model-state.json", model_state)
        policy = auth["generation_b_model_policy"]
        if policy == "require_listener_absent":
            assert model_state.get("listener_absent") is True, "THE_MODEL_LISTENER_IS_STILL_THERE"
        elif policy == "require_not_ready":
            assert not (model_state.get("readiness") or {}).get("ready"), "THE_MODEL_IS_STILL_READY"
        else:
            assert policy == "no_calls_only", policy
        self.check("the model state of generation B is the one that the authorization bound")

        # -- 1. reopen the saved document from the server listed records ----
        button = page.get_by_test_id("document-list").get_by_role("button", name=title, exact=True)
        expect(button).to_be_visible(timeout=auth["navigation_timeout_seconds"] * 1000)
        button.click()
        expect(page.get_by_test_id("document-title")).to_have_value(title)
        opened = self.read_editor(page)
        stored = self.document_of(document_id)

        # -- 2. the reopened document against the PRE SHUTDOWN snapshot -----
        assert opened == snapshot["editor"], (opened, snapshot["editor"])
        assert stored["editor"] == snapshot["editor"], (stored["editor"], snapshot["editor"])
        assert stored["shot"]["spec"] == snapshot["spec"], "THE_SPEC_CHANGED"
        assert stored["revision"]["id"] == summary["human_revision_id"], stored["revision"]
        assert stored["source"]["origin_revision_id"] == origin_revision, stored["source"]
        assert stored["source"]["model_run"]["id"] == model_run_id, stored["source"]
        assert stored["source"]["model_run"]["raw_response"], "THE_CAPTURED_RAW_IS_MISSING"
        assert sha256_of_text(stored["source"]["model_run"]["raw_response"]) == \
            summary["raw_response_sha256"], "THE_CAPTURED_RAW_CHANGED"
        self.write("B-reopened.json", {"editor": opened, "document": stored,
                                       "compared_with": "A-final-document.json"})
        self.check("the reopened document holds the exact six strings, the whole "
                   "specification and the stored source of the pre shutdown snapshot")

        # -- 3. the history of the reopened document -------------------------
        items = self.history(document_id)
        ids = {item["revision"]["id"] for item in items}
        missing = [value for value in snapshot["history_ids"] if value not in ids]
        assert not missing, "THE_ORIGINAL_HISTORY_IS_MISSING:%s" % missing
        self.write("B-history.json", items)
        self.check("every original revision of the document is still there")

        # -- 4. one human descendant, with the model NOT called -------------
        before = self.history(document_id)
        page.locator(SELECTORS["naturalZh"]).fill(reopened_edit["naturalZh"])
        edit_exchange, edited = self.save(page, "B-save-edited.json", "PUT")
        after_history = self.history(document_id)
        known = {old["revision"]["id"] for old in before}
        new_items = [item for item in after_history if item["revision"]["id"] not in known]
        assert len(new_items) == 1, "THE_EDIT_CREATED:%d" % len(new_items)
        created = new_items[0]
        assert created["revision"]["author"] == "human", created["revision"]
        assert edited["revision"]["parent_id"] == summary["human_revision_id"], edited["revision"]
        assert edited["source"]["origin_revision_id"] == origin_revision, edited["source"]
        assert edited["source"]["model_run"]["id"] == model_run_id, edited["source"]
        assert sha256_of_text(edited["source"]["model_run"]["raw_response"]) == \
            summary["raw_response_sha256"], "THE_CAPTURED_RAW_CHANGED_IN_GENERATION_B"
        assert not self.recorder.select(lambda item: item.request.method == "POST"
                                        and item.url.endswith("/api/v1/jobs/analyze")), \
            "THERE_WAS_AN_ANALYSIS_IN_GENERATION_B"
        self.check("the edit in generation B creates exactly one human descendant, "
                   "keeps the original origin and the captured raw, and calls no model")

        # -- 5. the export of the saved document and of the dirty one --------
        saved_export = json.loads(self.export_json(page, "B-export-saved.json"))
        assert saved_export["revision"]["id"] == created["revision"]["id"], saved_export["revision"]
        assert saved_export["revision"]["author"] == "human", saved_export["revision"]
        assert saved_export["origin"]["model_run_id"] == model_run_id, saved_export["origin"]
        assert saved_export["outputs"]["natural_zh"] == reopened_edit["naturalZh"], saved_export
        assert saved_export["outputs"]["tags_text"] == snapshot["editor"]["tags"], saved_export
        self.export_txt(page, "B-export-saved.txt")
        page.locator(SELECTORS["naturalZh"]).fill(dirty_text)
        dirty_export = json.loads(self.export_json(page, "B-export-dirty.json"))
        assert dirty_export["revision"]["id"] is None, dirty_export["revision"]
        assert dirty_export["outputs"]["natural_zh"] == dirty_text, dirty_export
        assert dirty_export["origin"]["model_run_id"] == model_run_id, dirty_export["origin"]
        self.check("the saved and the dirty exports carry their own true metadata")

        self.write("B-generation-b-summary.json", {
            "document_id": document_id, "model_run_id": model_run_id,
            "origin_revision_id": origin_revision,
            "new_human_revision_id": created["revision"]["id"], "model_state": model_state})


def main():
    global COMPOSITION_RESULT
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--phase", choices=["A", "B"], required=True)
    parser.add_argument("--chromium", type=Path, required=True)
    parser.add_argument("--accounting-source", type=Path, required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--profile", type=Path, required=False)
    args = parser.parse_args()

    result = {"result": "NOT_RUN", "phase": args.phase, "checks": [], "failures": [],
              "page_errors": [], "blocked_external_requests": [], "dialogs": [],
              "model_actions_by_case": 0, "stage_pass": False, "independent_review": False,
              "human_signoff": False}
    COMPOSITION_RESULT = result

    def write(name, value):
        (args.evidence / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    gate_error = None
    primary = None
    secondary = None
    try:
        assert urlsplit(args.url).hostname == "127.0.0.1"
        assert args.evidence.is_dir() and not args.evidence.is_symlink()
        plan = json.loads(args.plan.read_text())
        auth = json.loads(args.authorization.read_text())

        # -- the fail closed gates, BEFORE any browser and before any model
        if not auth.get("image_path") or not auth.get("image_sha256"):
            raise AssertionError("NOT_RUN:IMAGE_BINDING_MISSING")
        image = Path(auth["image_path"])
        if not image.is_file():
            raise AssertionError("NOT_RUN:IMAGE_MISSING:%s" % image)
        if sha256_of_file(image) != auth["image_sha256"]:
            raise AssertionError("NOT_RUN:IMAGE_HASH_MISMATCH:%s" % image)
        if not auth.get("expected_script_name"):
            raise AssertionError("NOT_RUN:EXPECTED_SCRIPT_MISSING")
        provider = auth.get("provider") or {}
        if not provider.get("model"):
            raise AssertionError("NOT_RUN:PROVIDER_BINDING_MISSING")
        if not provider.get("expected_digest"):
            raise AssertionError("NOT_RUN:PROVIDER_DIGEST_BINDING_MISSING")
        if auth.get("generation_b_model_policy") not in {
                "require_listener_absent", "require_not_ready", "no_calls_only"}:
            raise AssertionError("NOT_RUN:GENERATION_B_MODEL_POLICY_MISSING")
        for key in ("navigation_timeout_seconds", "readiness_timeout_seconds",
                    "analysis_timeout_seconds", "provider_start_timeout_seconds"):
            if not auth.get(key):
                raise AssertionError("NOT_RUN:TIMEOUT_BINDING_MISSING:%s" % key)

        accounting = runpy.run_path(str(args.accounting_source))["browser_accounting"]
        composition = Composition(args, plan, auth, result, write)
        try:
            with accounting(args.evidence, "composition-%s" % args.phase) as record_children:
                try:
                    composition.run(args.phase, record_children)
                except BaseException as error:  # noqa: BLE001
                    # The PRIMARY failure of the phase.  It is caught here so
                    # that the accounting of the borrowed source cannot
                    # replace it with its own diagnostic.
                    primary = error
        except BaseException as error:  # noqa: BLE001
            # The accounting or the cleanup failed after the phase.  It is a
            # SECONDARY diagnostic and it never erases the primary one.
            secondary = error
        result["model_actions_by_case"] = 1 if args.phase == "A" else 0
        result["result"] = "PASS" if not (result["failures"] or primary or secondary) else "FAIL"
    except BaseException as error:  # noqa: BLE001
        gate_error = error
        text = repr(error)
        result["error"] = text
        result["result"] = "NOT_RUN" if text.startswith("AssertionError('NOT_RUN:") else "FAIL"
    finally:
        if primary is not None:
            result["primary_error"] = repr(primary)
        if secondary is not None:
            result["accounting_or_cleanup_error"] = repr(secondary)
        write("%s-composition-result.json" % args.phase, result)
        COMPOSITION_RESULT = result
    if gate_error is not None:
        raise gate_error
    if primary is not None:
        raise primary
    if secondary is not None:
        raise secondary


if __name__ == "__main__":
    main()
