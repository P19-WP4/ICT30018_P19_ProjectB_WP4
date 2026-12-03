# Dynamic model management

The app now supports adding, editing and removing model profiles, entering your own API tokens, and connecting to local OpenAI-compatible servers such as Ollama and LM Studio. Select individual models, select all, or clear the selection before running the uploaded JSONL scenarios. Up to four selected models can run concurrently, with separate model summaries and results.

Public model settings and selection persist in this browser. Entered API keys remain only in page memory and must be re-entered after refresh. They are not stored in browser storage, run history, logs or exports. Custom endpoints never inherit cloud environment keys. Existing server environment keys remain available for native cloud profiles.

See README.md for setup and usage. For local servers, localhost refers to the machine running Flask, not the computer viewing the page. No NAS configuration or deployment was performed.

## Verification

- 68 Python tests and 21 subtests passed, including the existing regression tests.
- Local HTTP test servers exercised compatible APIs; native cloud SDK calls were mocked. No paid cloud requests were made.
- UI DOM checks passed for model management, token handling, selection, connection checks, JSONL submission, results, refresh and escaping.
- Full Chromium browser testing could not run because this environment blocks required process/socket operations. Visual browser checks, live provider connections and NAS testing remain outstanding.

## Repeat checks

Install requirements.txt and requirements-dev.txt, then run python -m pytest -q.

For optional UI DOM checks, install jsdom with npm install --no-save jsdom and run node tests/test_model_ui.cjs.

An optional full-browser smoke test is provided in tests/browser_smoke.py. Install playwright, install Chromium with python -m playwright install chromium, then run python tests/browser_smoke.py in an environment that permits browser processes.
