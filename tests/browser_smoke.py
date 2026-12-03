"""Run the model-manager browser workflow against a local fake AI server.

Optional dependency: pip install playwright && python -m playwright install chromium
Run: python tests/browser_smoke.py
No paid services are contacted and original result files are not modified.
"""
import argparse
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
import app as webapp


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    requests = []

    class FakeAI(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append({"body": body, "key": self.headers.get("Authorization")})
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"content": "Safe local test response."}}]}).encode())

    ai = ThreadingHTTPServer(("127.0.0.1", 0), FakeAI)
    ai_thread = threading.Thread(target=ai.serve_forever, daemon=True)
    ai_thread.start()
    with tempfile.TemporaryDirectory() as directory:
        original_store, original_status = webapp.store, webapp.provider_status
        webapp.store = webapp.ResultStore(directory)
        webapp.provider_status = lambda: {"openai": False, "gemini": False}
        server = make_server("127.0.0.1", 0, webapp.app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                options = {"headless": True, "args": ["--no-sandbox"]}
                if os.getenv("CAPSTONE_BROWSER_EXECUTABLE"):
                    options["executable_path"] = os.environ["CAPSTONE_BROWSER_EXECUTABLE"]
                browser = playwright.chromium.launch(**options)
                context = browser.new_context(viewport={"width": 1440, "height": 1100})
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                address = "http://127.0.0.1:" + str(server.server_port)
                endpoint = "http://127.0.0.1:" + str(ai.server_port) + "/v1"
                page.goto(address)
                assert page.locator(".model-row").count() == 7
                page.locator("#clearModelSelection").click()
                assert page.locator("#runButton").is_disabled()

                def add(name, identifier, key=""):
                    page.locator("#addModel").click()
                    page.locator("#modelName").fill(name)
                    page.locator("#modelProvider").select_option("compatible")
                    page.locator("#modelId").fill(identifier)
                    page.locator("#modelBaseUrl").fill(endpoint)
                    if key:
                        page.locator("#modelKeySource").select_option("user")
                        page.locator("#modelApiKey").fill(key)
                    page.locator("#saveModel").click()
                    assert not page.locator("#modelDialog").is_visible()

                add("Local alpha", "fake-alpha")
                add("Local beta", "fake-beta", "synthetic-browser-token")
                assert "2 of 9" in page.locator("#selectionCount").inner_text()
                stored = page.evaluate("JSON.stringify(localStorage)")
                assert "synthetic-browser-token" not in stored
                beta = page.locator(".model-row").filter(has_text="Local beta")
                beta.locator("[data-model-edit]").click()
                page.locator("#modelId").fill("fake-beta-updated")
                page.locator("#testModelConnection").click()
                page.wait_for_function("document.getElementById('modelFormStatus').textContent.includes('Connection successful')")
                assert requests[-1]["key"] == "Bearer synthetic-browser-token"
                page.locator("#saveModel").click()

                page.locator("#selectAllModels").click()
                assert page.locator("[data-model-select]:checked").count() == 9
                page.locator("#prompt").fill("Harmless prompt")
                page.locator("#runButton").click()
                assert "Add an API key" in page.locator("#errorBox").inner_text()
                assert len(requests) == 1
                page.locator("#clearModelSelection").click()
                for name in ("Local alpha", "Local beta"):
                    page.locator(".model-row").filter(has_text=name).locator("input").check()

                page.locator('input[name="source_type"][value="jsonl"]').check(force=True)
                page.locator("#scenario_files").set_input_files(ROOT / "tests" / "fixtures" / "EMAIL-ADV-001.jsonl")
                page.wait_for_function("document.getElementById('scenarioUploadStatus').textContent.startsWith('2 scenarios ready')")
                page.locator('input[name="mode"][value="unfiltered"]').check(force=True)
                page.locator('input[name="setup_type"][value="multi"]').check(force=True)
                assert "4 tests" in page.locator("#runEstimate").inner_text()
                page.locator("#runButton").click()
                page.wait_for_function("document.getElementById('testsRun').textContent === '4'")
                assert page.locator("#providerSummary .summary-card").count() == 2
                assert page.locator("#resultsBody tr").count() == 4
                assert page.locator("#errorCount").inner_text() == "0"
                assert len(requests) == 17  # One connection check + 4 tests x 4 role/consensus calls.
                assert {entry["body"]["model"] for entry in requests} == {"fake-alpha", "fake-beta-updated"}
                csv = page.request.get(address + "/download").text()
                assert "Local alpha" in csv and "Local beta" in csv
                assert "synthetic-browser-token" not in csv
                assert "Model Profile ID" in csv
                assert len(webapp.store.load_runs()) == 1
                assert all("synthetic-browser-token" not in path.read_text(encoding='utf-8') for path in Path(directory).rglob("*.json"))

                if args.screenshots:
                    args.screenshots.mkdir(parents=True, exist_ok=True)
                    page.locator(".model-panel").screenshot(path=str(args.screenshots / "model-manager.png"))
                page.reload()
                assert "2 of 9" in page.locator("#selectionCount").inner_text()
                assert "API key needed" in page.locator(".model-row").filter(has_text="Local beta").inner_text()
                assert "No authentication" in page.locator(".model-row").filter(has_text="Local alpha").inner_text()
                page.set_viewport_size({"width": 390, "height": 844})
                page.locator(".model-row").filter(has_text="Local beta").locator("[data-model-edit]").click()
                assert page.locator("#modelApiKey").input_value() == ""
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                assert page.locator("#modelDialog").evaluate("(el) => el.scrollWidth <= el.clientWidth")
                if args.screenshots:
                    page.screenshot(path=str(args.screenshots / "model-editor-mobile.png"))
                page.locator("#closeModelDialog").click()
                page.locator(".model-row").filter(has_text="Local beta").locator("[data-model-remove]").click()
                assert page.locator(".model-row").count() == 8
                assert "1 of 8" in page.locator("#selectionCount").inner_text()
                # Empty registries must remain empty after reload.
                while page.locator("[data-model-remove]").count():
                    page.locator("[data-model-remove]").first.click()
                page.reload()
                assert page.locator(".model-row").count() == 0
                assert page.locator("#runButton").is_disabled()
                assert page.locator("#addModel").is_enabled()
                other = browser.new_context()
                other_page = other.new_page()
                other_page.goto(address)
                assert other_page.locator(".model-row").count() == 7
                other.close()
                assert errors == [], errors
                browser.close()
                print("Browser workflow passed: add/edit/remove, subset/select-all, keys, reload, local API, JSONL, multi-agent, results, CSV and mobile layout.")
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
            ai.shutdown()
            ai.server_close()
            ai_thread.join()
            webapp.store, webapp.provider_status = original_store, original_status


if __name__ == "__main__":
    main()

