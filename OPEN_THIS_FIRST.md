# IMPORTANT: November 2026 runner repair

The provided email fixture runner has been corrected. **Read `FIX_REPORT.md` first** for the bug explanation, offline test results, and rerun steps. Old experiment evidence is historical; do not treat old `runs.jsonl` files as updated results. The new `RUN_EMAIL_RETEST_WINDOWS.bat` can rerun the email test once the model server and dependencies are available.

---

# ICT Project B — One combined solution

This is the complete **29 October 2026 project snapshot with the WP4 compatibility changes from the 1 November handoff already applied**. All application code, templates, local demo evidence, tests and documentation are together in this folder. There are **no ZIP files inside the project** and **no separate patch to install**.

## Quick start on Windows

1. Extract the single ZIP into a normal folder (do not run directly inside the ZIP).
2. Open the `ICT_Project_B_Combined_Solution` folder.
3. Double-click `START_WINDOWS.bat` (or open a terminal in this folder and run it).
4. The first run installs dependencies from `requirements.txt` into a local `.venv` and starts the Flask app. It needs internet for dependencies unless already cached.
5. Visit http://127.0.0.1:5000/ for the Model Tester, http://127.0.0.1:5000/experiments for experiments and http://127.0.0.1:5000/project for the project menu.

For macOS or Linux, run `bash START_MAC_LINUX.sh` from this directory after unpacking.

**Do not press Start experiment unless you deliberately want provider requests.** Some model requests need configuration/API keys and may incur costs. Demonstration results in `experiments/` are scripted fixtures, *not* real measured model safety results.

## Verification without provider calls

From a terminal in the project folder, after installing the requirements and development requirements:

```shell
python -m compileall -q wp4
python -m pytest -q wp4/tests/test_wp2_compat.py
python -m wp4 run --help
```

## What is and is not combined

- The existing web model tester, experiments dashboard, WP3 draft exports, WP4 runner, examples, reports and tests are included.
- The WP4 changes and opt-in `--wp2-format` adapter are already in place. You do **not** need the separate patch or changed-files ZIP.
- **This is not full WP2 final-suite integration**, nor an official WP3 scoring pipeline: the WP2 canonical scenarios/assets, WP3 metrics and other dashboards are still awaiting validation and integration by their owners. See `docs/handoff/OPEN_ISSUES_AND_NEXT_STEPS.md`.
- The original handoff was based on 29 October. This is **not** guaranteed to include anyone's independent changes on 30 October or 1 November. Preserve and review those changes separately before replacing a newer local repository.

## General instructions

- Detailed application usage: `README.md`, `docs/WP4_GUIDE.md`.
- Original change history: `docs/handoff/`.
- Never add real `.env` secrets or API keys to a shared archive. Only `.env.example` is included.

**Saved experiments UI update:** Clicking an experiment in the Saved experiments table now opens a popup with three WP3 export downloads. See `EXPERIMENT_DOWNLOAD_POPUP_CHANGE.md`.
