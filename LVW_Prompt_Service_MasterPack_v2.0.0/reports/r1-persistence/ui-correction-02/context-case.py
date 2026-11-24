"""SOURCE ONLY: focused real-HTTP manual document lifecycle acceptance.

The sole injected fault drops an ORIGINAL response after the real server has
committed. Delays retain original response bytes; no DB/storage/provider mock.
Requires a separately frozen ACK, existing owned API and private browser root.
"""
import argparse
import asyncio
import json
from pathlib import Path
import runpy
from urllib.parse import urlsplit

from playwright.async_api import async_playwright, expect, Error as PlaywrightError


async def exercise(args, record_children):
    sentinels = json.loads(args.plan.read_text())["manual_sentinels"]
    alpha = sentinels["A"]
    beta = {**alpha, **sentinels["B_changes"]}
    errors, external, dialogs, checks = [], [], [], []
    dialog_action = ["accept"]

    def write(name, value):
        (args.evidence / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=str(args.chromium), headless=True,
            args=["--disable-gpu", "--disable-dev-shm-usage"])
        record_children()
        try:
            context = await browser.new_context(accept_downloads=True)

            async def local_only(route):
                if urlsplit(route.request.url).hostname not in (None, "localhost", "127.0.0.1"):
                    external.append(route.request.url)
                    await route.abort()
                else:
                    await route.continue_()

            await context.route("**/*", local_only)
            page = await context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))

            async def dialog_handler(dialog):
                dialogs.append({"type": dialog.type, "action": dialog_action[0]})
                await (dialog.dismiss() if dialog_action[0] == "dismiss" else dialog.accept())

            page.on("dialog", dialog_handler)
            await page.goto(args.url, wait_until="domcontentloaded")
            fields = {"naturalZh": "#draft-natural-zh", "naturalEn": "#draft-natural-en",
                "imagePrompt": "#draft-image-prompt", "videoPrompt": "#draft-video-prompt",
                "negative": "#draft-negative", "tags": ".tag-field input"}

            async def fill(values):
                for key, value in values.items():
                    await page.locator(fields[key]).fill(value)

            async def save(method, name):
                async with page.expect_response(lambda response: "/api/v1/workbench/documents" in response.url
                                                and response.request.method == method) as pending:
                    await page.get_by_test_id("document-save").click()
                response = await pending.value
                assert response.status == (201 if method == "POST" else 200), await response.text()
                body = (await response.json())["data"]
                write(name, body)
                await expect(page.get_by_test_id("document-state")).to_contain_text("已保存到本机数据库")
                return body

            # One response is lost only AFTER the actual public save commits.
            attempts, committed = [], []
            async def lost_after_commit(route):
                if route.request.method != "POST":
                    await route.continue_()
                    return
                attempts.append(route.request.headers.get("idempotency-key"))
                response = await route.fetch()
                committed.append((await response.json())["data"])
                if len(attempts) == 1:
                    write("context-ambiguous-first-commit.json", committed[-1])
                    await route.abort("failed")
                else:
                    await route.fulfill(response=response)

            endpoint = "**/api/v1/workbench/documents"
            await page.route(endpoint, lost_after_commit)
            await page.get_by_test_id("document-title").fill("Context Alpha")
            await fill(alpha)
            await page.get_by_test_id("document-save").click()
            await expect(page.get_by_test_id("document-state")).to_contain_text("保存失败")
            first = await save("POST", "context-alpha.json")
            assert len(attempts) == 2 and attempts[0] and attempts[0] == attempts[1]
            assert committed[0] == first == committed[1]
            await page.unroute(endpoint, lost_after_commit)
            checks.append("ambiguous committed POST replays same key and snapshot")

            await page.get_by_test_id("document-new").click()
            await page.get_by_test_id("document-title").fill("Context Beta")
            await fill(beta)
            second = await save("POST", "context-beta.json")
            assert first["shot"]["id"] != second["shot"]["id"]

            # The original GET is delayed while the user edits the previous draft.
            seen, release, delivered = asyncio.Event(), asyncio.Event(), asyncio.Event()
            async def delayed_open(route):
                response = await route.fetch()
                seen.set()
                await release.wait()
                await route.fulfill(response=response)
                delivered.set()

            pattern = "**/api/v1/workbench/documents/" + first["shot"]["id"]
            await page.route(pattern, delayed_open)
            await page.get_by_test_id("document-list").get_by_role("button", name="Context Alpha", exact=True).click()
            await asyncio.wait_for(seen.wait(), 5)
            await page.locator(fields["naturalZh"]).fill("NEWER_LOCAL_EDIT_DURING_OPEN")
            release.set()
            await asyncio.wait_for(delivered.wait(), 5)
            await expect(page.get_by_test_id("document-title")).to_have_value("Context Beta")
            await expect(page.locator(fields["naturalZh"])).to_have_value("NEWER_LOCAL_EDIT_DURING_OPEN")
            await page.unroute(pattern, delayed_open)
            checks.append("delayed Open preserves newer local draft")

            dialog_action[0] = "dismiss"
            await page.get_by_test_id("document-list").get_by_role("button", name="Context Alpha", exact=True).click()
            await expect(page.locator(fields["naturalZh"])).to_have_value("NEWER_LOCAL_EDIT_DURING_OPEN")
            assert any(item["type"] == "confirm" and item["action"] == "dismiss" for item in dialogs)
            dialog_action[0] = "accept"
            await page.get_by_test_id("document-list").get_by_role("button", name="Context Alpha", exact=True).click()
            await expect(page.get_by_test_id("document-title")).to_have_value("Context Alpha")
            await expect(page.locator(fields["naturalZh"])).to_have_value(alpha["naturalZh"])
            checks.append("dirty document switch requires explicit discard")

            # A late original A history must not replace B's visible versions.
            seen_h, release_h, delivered_h = asyncio.Event(), asyncio.Event(), asyncio.Event()
            async def delayed_history(route):
                response = await route.fetch()
                seen_h.set()
                await release_h.wait()
                await route.fulfill(response=response)
                delivered_h.set()

            history_pattern = "**/api/v1/workbench/documents/" + first["shot"]["id"] + "/revisions*"
            await page.route(history_pattern, delayed_history)
            await page.get_by_test_id("document-list").get_by_role("button", name="Context Alpha", exact=True).click()
            await asyncio.wait_for(seen_h.wait(), 5)
            await page.get_by_test_id("document-list").get_by_role("button", name="Context Beta", exact=True).click()
            await expect(page.get_by_test_id("document-title")).to_have_value("Context Beta")
            release_h.set()
            await asyncio.wait_for(delivered_h.wait(), 5)
            await expect(page.get_by_test_id("document-history")).to_contain_text(second["revision"]["id"].removeprefix("rev_")[:8])
            await expect(page.get_by_test_id("document-history")).not_to_contain_text(first["revision"]["id"].removeprefix("rev_")[:8])
            await page.unroute(history_pattern, delayed_history)
            checks.append("late A history cannot surface under B")

            await page.locator(fields["naturalZh"]).fill("DIRTY_EXPORT_HAS_NO_SAVED_REVISION_ID")
            await page.locator(fields["tags"]).fill("literal,  double space")
            dialog_action[0] = "dismiss"
            await page.get_by_test_id("document-history").get_by_role("button").first.click()
            await expect(page.locator(fields["naturalZh"])).to_have_value("DIRTY_EXPORT_HAS_NO_SAVED_REVISION_ID")
            async with page.expect_download() as pending:
                await page.get_by_role("button", name="导出 JSON", exact=True).click()
            output = args.evidence / "context-dirty-export.json"
            await (await pending.value).save_as(output)
            exported = json.loads(output.read_text())
            assert exported["revision"]["id"] is None
            assert exported["outputs"]["natural_zh"] == "DIRTY_EXPORT_HAS_NO_SAVED_REVISION_ID"
            assert exported["outputs"]["tags_text"] == "literal,  double space"
            checks.append("dirty restore declines and dirty export identifies unsaved contents")

            try:
                await page.reload(wait_until="commit", timeout=1500)
            except PlaywrightError:
                pass
            assert any(item["type"] == "beforeunload" and item["action"] == "dismiss" for item in dialogs)
            await expect(page.locator(fields["naturalZh"])).to_have_value("DIRTY_EXPORT_HAS_NO_SAVED_REVISION_ID")
            checks.append("dirty reload warns and decline preserves draft")
            assert not errors and not external
            await page.screenshot(path=str(args.evidence / "context-desktop.png"), full_page=True)
            write("context-result.json", {"result": "PASS_FOCUSED_MANUAL_CONTEXT_ONLY", "checks": checks,
                "dialogs": dialogs, "page_errors": errors, "external_requests": external,
                "model_actions": 0, "fault": "original POST response dropped after actual commit; no body replacement",
                "not_covered": ["live model adoption", "model cancellation", "stale canonical recovery", "native launcher lifetime"]})
            await context.close()
        finally:
            record_children()
            await browser.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--chromium", type=Path, required=True)
    parser.add_argument("--accounting-source", type=Path, required=True)
    args = parser.parse_args()
    assert urlsplit(args.url).hostname == "127.0.0.1"
    assert args.evidence.is_dir() and not args.evidence.is_symlink()
    accounting = runpy.run_path(str(args.accounting_source))["browser_accounting"]
    with accounting(args.evidence, "context") as record_children:
        asyncio.run(exercise(args, record_children))


if __name__ == "__main__":
    main()
