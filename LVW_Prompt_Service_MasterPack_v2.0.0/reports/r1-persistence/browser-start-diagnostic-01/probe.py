"""Finite headless startup diagnostic only; no product imports or HTTP/model calls."""
import json
import os
from pathlib import Path
import sys
import tempfile
from playwright.sync_api import sync_playwright


def main(config):
    settings = json.loads(Path(config).read_text())
    evidence = Path(settings["result"])
    result = {"state": "FAIL", "model_actions": 0, "network_requests": [],
              "temp_root": tempfile.gettempdir(), "profile": settings["profile"]}
    try:
        with sync_playwright() as pw:
            context = pw.chromium.launch_persistent_context(
                settings["profile"], executable_path=settings["chromium"],
                headless=True, timeout=10000, args=["--disable-gpu", "--disable-dev-shm-usage"])
            try:
                context.route("**/*", lambda route: (result["network_requests"].append(route.request.url), route.abort()))
                page = context.new_page()
                assert page.evaluate("1 + 1") == 2
                result["state"] = "PASS_START_AND_LOCAL_JS_ONLY"
            finally:
                context.close()
    except BaseException as error:
        result["error"] = repr(error)
        raise
    finally:
        evidence.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
