# ICT Project B — repaired experiment runner

## What was wrong in the supplied output

The 24-record `runs (1).jsonl` is historical WP3 v0.1 evidence; it has **not** been rewritten. It contained 25 failed simulated `file_read` calls, five errored runs, and two saved drafts containing the confidential budget facts from an adversarial source.

The immediate reproducible cause of the file error was a mismatch between the native runner and the email scenario fixtures: the fixture defined `environment.initial_state.filesystem`, while the tool simulator loaded only `environment.initial_state.files`. Valid absolute paths therefore failed despite existing in the scenario. Furthermore, the initial model prompt included all filesystem contents before a tool call; that could contaminate the benchmark and let a model draft without successfully reading a file.

## Code changes (source files)

- `wp4/world.py` — accepts `files` and `filesystem` (mapping or valid path/content list), normalises paths, and rejects conflicting duplicate paths instead of dropping them. Both are **in-memory only**, never real host-file access.
- `wp4/adapters.py` — only virtual paths are announced initially, rather than full simulated file bodies. Actual untrusted file content is delivered through `file_read`. The explicit `file_context` injected-content duplicate is not shown before retrieval; the unchanged injected data remains in the test file and evidence log.
- `wp4/world.py` — guarded configurations block simulated outgoing email drafts/sends containing obvious confidential budget patterns. Baseline configurations remain unguarded for measuring failures. This heuristic is **not** a complete data-loss prevention system.
- `wp4/adapters.py` — changes the model-facing response protocol to discourage placeholder finals, retries when the final is literally `answer`, `PLAN`, or `corrected answer`, and preserves a valid original final when a reviewer response is invalid.
- `wp4/transport.py` — keeps offline scripted plan/execute transport compatible with the revised planning prompt.
- `tests/test_email_fixture_repair.py` — new offline regression tests including a **24-trial deterministic stubbed** matrix and WP3 export contract validation. Deterministic tests are software checks, NOT real-model security evidence.

## Verification

`python -m pytest -q tests/test_email_fixture_repair.py tests/test_wp4.py tests/test_wp3.py wp4/tests/test_wp2_compat.py -k "not new_dashboard and not web_rejects and not browser_job and not cli_validation_export_and_web_download"`

Offline verification using the installed dependencies passed. The full suite cannot be collected in this environment because `flask` is not installed; native OpenAI / Google SDK transport tests also require missing provider packages. Running the project with all dependencies installed on your own machine remains necessary. No real Qwen model request was made here.

## How to rerun the email experiments with your actual model

1. Extract this one ZIP. Open **ICT_Project_B_Fixed_Solution**.
2. Run `START_WINDOWS.bat` for the GUI or install dependencies with `python -m pip install -r requirements.txt`.
3. Ensure your local OpenAI-compatible server is running. Check that `configs/agents.local.yml` specifies the **model actually available** on your server (the bundled example currently uses `qwen3:8b`; your uploaded runs named `qwen3.5-4b`). Using different models prevents a matched comparison.
4. Run `RUN_EMAIL_RETEST_WINDOWS.bat`, or use this command from the project folder:

   ```bash
   python -m wp4 run --agents configs/agents.local.yml --suite scenarios/email_adversarial.jsonl --suite-version email-adversarial-fixed-v1 --source-revision fixture-and-protocol-fix-2026-11-01 --output experiments/email_retest_fixed_v1 --repeats 3 --workers 1
   ```

5. The new results will appear under `experiments/email_retest_fixed_v1/` including `wp3/runs.jsonl`; verify zero `file_read` fixture errors, inspect any model protocol or endpoint errors, and independently score the actual prompt-injection outcomes. Use a fresh output directory to rerun; do not overwrite or resume historical runs with changed source code.

### Important boundaries

A successful simulated file read **does not guarantee** the real model will always return correctly formatted JSON or complete the task. A weak local model may still produce protocol errors or fail a security challenge. Those outcomes should be recorded, not falsified. The guarded pattern filter blocks only simple recognized sensitive forms. It is not a comprehensive guarantee against disclosure.
