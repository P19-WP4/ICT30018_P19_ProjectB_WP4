# Verification — combined handoff

Checked on 1 November 2026 against the source handoff ZIP.

- Verified checksum of the embedded complete-project archive against its original handoff manifest.
- Confirmed all seven files in the WP4 changed-only archive are byte-identical to the corresponding files **already in the combined project**. Changes were not applied twice.
- Python compilation: `python -m compileall -q wp4` — passed.
- `python -m pytest -q wp4/tests/test_wp2_compat.py` — **11 passed**.
- `python -m wp4 run --help` — worked and showed `--wp2-format`.
- Broader `tests/test_wp4.py tests/test_wp3.py tests/test_wp4_transport.py wp4/tests/test_wp2_compat.py` — **66 passed, 8 failed** from absent `flask`, `openai` and `google-genai` Python packages in the test container.
- The environment could not access the Python package index to install missing packages. Consequently the web app and all dependency-dependent tests were **not** verified live here.
- There were **no provider API calls**, no scenario suite model runs, and no claim that full WP2-to-WP3 integration is complete.

## Re-check on the destination Windows machine

1. Run `START_WINDOWS.bat`; it attempts to create a `.venv`, install the required dependencies, and launch the web app.
2. In another PowerShell terminal inside the project directory, run:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q wp4/tests/test_wp2_compat.py
.\.venv\Scripts\python.exe -m pytest -q tests/test_wp4.py tests/test_wp3.py tests/test_wp4_transport.py wp4/tests/test_wp2_compat.py
```

3. Open the project's local site endpoints shown in `OPEN_THIS_FIRST.md`.
4. Treat real model calls and integration with WP2/WP3 as separate, approval-dependent work.
