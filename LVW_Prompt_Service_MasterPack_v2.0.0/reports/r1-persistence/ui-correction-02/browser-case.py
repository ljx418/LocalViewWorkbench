"""Scoped UI acceptance case. SOURCE ONLY until candidate-bound runtime ACK.

An external owned-process controller starts/stops the actual API between A/B.
This case never substitutes API routes, database writes or provider responses.
"""
import argparse
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect


def process_records():
    records = {}
    for entry in Path('/proc').iterdir():
        if not entry.name.isdigit():
            continue
        try:
            raw = (entry / 'stat').read_text()
            fields = raw[raw.rfind(')') + 2:].split()
            records[int(entry.name)] = {'birth': fields[19], 'state': fields[0],
                                        'parent': int(fields[1])}
        except (OSError, IndexError, ValueError):
            continue
    return records


@contextmanager
def browser_accounting(evidence, phase):
    """Observe this case's descendants, excluding its already-owned API child."""
    baseline = process_records()
    observed = {}

    def capture():
        records = process_records()
        parents = {os.getpid()}
        while True:
            children = {pid for pid, record in records.items() if record['parent'] in parents}
            if children <= parents:
                break
            parents |= children
        for pid in parents - {os.getpid()}:
            record = records[pid]
            if pid not in baseline or baseline[pid]['birth'] != record['birth']:
                observed[(pid, record['birth'])] = record

    try:
        yield capture
    finally:
        capture()
        deadline = time.monotonic() + 2
        while True:
            records = process_records()
            alive = [pid for pid, born in observed if pid in records
                     and records[pid]['birth'] == born and records[pid]['state'] != 'Z']
            if not alive or time.monotonic() >= deadline:
                break
            time.sleep(.05)
        (evidence / f'{phase}-browser-processes.json').write_text(json.dumps({
            'observed': [{'pid': pid, **record} for (pid, born), record in observed.items()],
            'active_after_context_and_driver_close': alive,
            'scope': 'Observed own descendants only; no parent-crash or hostile-tree guarantee',
        }, indent=2) + '\n')
        assert not alive, ('OWN_BROWSER_PROCESS_STILL_ACTIVE', alive)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--phase", choices=["A", "B"], required=True)
    parser.add_argument("--chromium", type=Path, required=True)
    args = parser.parse_args()
    assert urlsplit(args.url).hostname == "127.0.0.1"
    assert args.evidence.is_dir() and not args.evidence.is_symlink()
    markers = json.loads(args.plan.read_text())["manual_sentinels"]
    alpha = markers["A"]
    beta = {**alpha, **markers["B_changes"]}
    selectors = {
        "naturalZh": "#draft-natural-zh", "naturalEn": "#draft-natural-en",
        "imagePrompt": "#draft-image-prompt", "videoPrompt": "#draft-video-prompt",
        "negative": "#draft-negative", "tags": ".tag-field input",
    }
    errors, blocked = [], []
    phase = args.phase

    def write(name, value):
        (args.evidence / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")

    with browser_accounting(args.evidence, phase) as record_children, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=str(args.chromium), headless=True,
            args=["--disable-gpu", "--disable-dev-shm-usage"])
        record_children()
        try:
            context = browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True)

            def route(request_route):
                host = urlsplit(request_route.request.url).hostname
                if host not in (None, "127.0.0.1", "localhost"):
                    blocked.append(request_route.request.url)
                    request_route.abort()
                else:
                    request_route.continue_()

            context.route("**/*", route)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("dialog", lambda dialog: dialog.accept())
            page.goto(args.url, wait_until="domcontentloaded")

            def fill(fields):
                for key, value in fields.items():
                    page.locator(selectors[key]).fill(value)

            def verify(fields):
                for key, value in fields.items():
                    expect(page.locator(selectors[key])).to_have_value(value)

            def save(method, filename):
                with page.expect_response(lambda response:
                        "/api/v1/workbench/documents" in response.url
                        and response.request.method == method) as pending:
                    page.get_by_test_id("document-save").click()
                response = pending.value
                assert response.status == (201 if method == "POST" else 200), response.text()
                envelope = response.json()
                write(filename, envelope)
                expect(page.get_by_test_id("document-state")).to_contain_text("已保存到本机数据库")
                return envelope["data"]

            def history(document_id):
                response = context.request.get(args.url.rstrip("/") +
                    f"/api/v1/workbench/documents/{document_id}/revisions")
                assert response.status == 200, response.text()
                return response.json()["data"]["items"]

            def exports(suffix):
                for kind in ("JSON", "TXT"):
                    with page.expect_download() as pending:
                        page.get_by_role("button", name=f"导出 {kind}", exact=True).click()
                    pending.value.save_as(args.evidence / f"{phase}-{suffix}.{kind.lower()}")

            if phase == "A":
                page.get_by_test_id("document-title").fill("保存重开独立六字段核验")
                fill(alpha)
                first = save("POST", "A-save-alpha.json")
                fill(beta)
                second = save("PUT", "A-save-beta.json")
                assert first["shot"]["id"] == second["shot"]["id"]
                assert first["revision"]["id"] != second["revision"]["id"]
                verify(beta)
                snapshots = history(second["shot"]["id"])
                assert next(item for item in snapshots if item["revision"]["id"] == first["revision"]["id"])["editor"] == alpha
                write("A-history.json", snapshots)
                exports("beta")
            else:
                first = json.loads((args.evidence / "A-save-alpha.json").read_text())["data"]
                second = json.loads((args.evidence / "A-save-beta.json").read_text())["data"]
                assert context.cookies() == []
                page.get_by_test_id("document-list").get_by_role("button", name=second["shot"]["title"], exact=True).click()
                verify(beta)
                exports("beta")
                for kind in ("json", "txt"):
                    assert (args.evidence / f"A-beta.{kind}").read_bytes() == (args.evidence / f"B-beta.{kind}").read_bytes()
                before = history(second["shot"]["id"])
                original = {item["revision"]["id"]: item for item in before}
                assert original[first["revision"]["id"]]["editor"] == alpha
                assert original[second["revision"]["id"]]["editor"] == beta
                expect(page.get_by_test_id("document-history").get_by_role("button")).to_have_count(len(before))
                index = next(i for i, item in enumerate(before) if item["revision"]["id"] == first["revision"]["id"])
                page.get_by_test_id("document-history").get_by_role("button").nth(index).click()
                verify(alpha)
                third = save("PUT", "B-save-restored-alpha.json")
                assert third["revision"]["id"] not in original
                assert third["revision"]["parent_id"] == second["revision"]["id"]
                after = history(second["shot"]["id"])
                assert {item["revision"]["id"] for item in after} == set(original) | {third["revision"]["id"]}
                for item in after:
                    if item["revision"]["id"] in original:
                        assert item == original[item["revision"]["id"]]
                write("B-history.json", after)
            page.screenshot(path=str(args.evidence / f"{phase}-desktop.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(args.evidence / f"{phase}-mobile.png"), full_page=True)
            assert not errors, errors
            assert not blocked, blocked
            write(f"{phase}-ui-result.json", {"result": "PASS", "page_errors": errors, "blocked_external_requests": blocked,
                "phase": phase, "model_actions_by_case": 0, "server_restart_proof": "external controller must supply PID/birth and exit evidence"})
            context.close()
        finally:
            record_children()
            browser.close()


if __name__ == "__main__":
    main()
