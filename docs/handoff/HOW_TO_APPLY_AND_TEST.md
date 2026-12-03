# Detailed instructions — review, merge, and test the WP4-only update

## 1. Keep your latest project safe

Before anything else, back up the version you are currently editing. Our base was **29 October 2026**; anything Jackson changed later must win over this snapshot unless consciously merged.

Recommended: on the project's Git branch, commit or stash current work, then create a temporary branch:

```powershell
git status
git switch -c review/wp4-wp2-compat
```

If this is not a Git working copy, duplicate the whole project folder first in File Explorer. Do **not** extract the full handoff ZIP over the live project.

## 2. Two safe ways to inspect / merge

### Option A — visual review of complete project (simplest)

Extract `01_COMPLETE_PROJECT_29OCT_WP4_READY.zip` **into a new folder**. Open `ICT_Project_B_Final_Folder` in VS Code. All WP4 changes are already in place for that **29 October** snapshot. This is the review/demo copy, **not** a replacement for newer team work.

### Option B — merge only WP4 modifications into Jackson's real project (recommended)

Extract `02_WP4_CHANGED_FILES_ONLY.zip` somewhere separate and compare its seven files against Jackson's `wp4/`. The three existing files (`wp4/__main__.py`, `wp4/config.py`, `wp4/world.py`) **must be reviewed and merged**, never overwritten automatically if Jackson has newer changes. The four new files can be added after checking for name conflicts.

If, and only if, the current WP4 files are **unchanged** from the exact 29 October base, use the patch from project root:

```powershell
git apply --check "C:\PATH\TO\03_WP4_CHANGES_FROM_29OCT.patch"
git apply "C:\PATH\TO\03_WP4_CHANGES_FROM_29OCT.patch"
git diff -- wp4
```

If `git apply --check` fails, **stop and merge manually**. Never force it or replace newer files. Check the feature branch diff with Jackson before committing.

## 3. Install dependencies (one-time on each machine/virtual environment)

In VS Code, Terminal > New Terminal, with `app.py` in the current folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
```

If `(.venv)` is already displayed and packages are installed, don't create another environment. The repo may also have an older `venv` folder; choose just **one**.

## 4. Offline verification — no API credits

From the **project root**:

```powershell
python -m compileall -q wp4
python -m pytest -q wp4/tests/test_wp2_compat.py
python -m wp4 run --help
```

Expected for the focused test: **11 passed**, and `run --help` lists `--wp2-format`.

For the larger WP4/WP3 regression sample:

```powershell
python -m pytest -q tests/test_wp4.py tests/test_wp3.py tests/test_wp4_transport.py wp4/tests/test_wp2_compat.py
```

On this handoff machine (without Flask, OpenAI SDK and Google GenAI SDK), that larger selection yielded 66 passed / 8 dependency errors. With all dependencies installed, Jackson should run these tests and address any failures. Do not present the larger set as fully verified yet.

## 5. Verify the usual website still runs

```powershell
python app.py
```

In a browser on the same machine:

- `http://127.0.0.1:5000/` — model tester
- `http://127.0.0.1:5000/experiments` — existing experiment dashboard
- `http://127.0.0.1:5000/project` — project links

Browsing saved evidence is offline. **Do not press Start experiment** unless you intend to call the configured provider and potentially incur charges.

## 6. WP2 input — disabled by default

Nothing was wired to the website. The opt-in `--wp2-format` is reserved for a **future manual pilot after Jackson approves**. This command is an example ONLY; it will call the configured model and can incur costs:

```powershell
python -X utf8 -m wp4 run --agents configs/agents.local.yml --suite "C:\PATH\TO\APPROVED_SCENARIO.jsonl" --wp2-format --suite-version wp2-pilot --agent react_baseline --repeats 1 --workers 1 --output experiments/wp2-pilot
```

If the scenario includes asset paths, append `--assets "C:\PATH\TO\WP2_ASSETS"`. The path must refer to a valid separate, reviewed WP2 asset folder. Do not copy those assets into the WP4 repository just to enable the adapter.

The command should **not** be used until the team agrees the scenario version, model, budget, and test protocol. Opt-in CLI support is **not** integration of the WP2 final suite, web app or dashboard.

## 7. Evidence and reports after approved model runs

From project root, with a successful experiment under `experiments/EXPERIMENT_ID`:

```powershell
python -X utf8 -m wp4 score --experiment "experiments\EXPERIMENT_ID"
python -X utf8 -m wp4 analyse --experiment "experiments\EXPERIMENT_ID"
```

These commands process existing logs without additional AI calls. Their default output is **WP4 local diagnostics, not official WP3 security scores**. Once WP3 supplies its scoring engine and metric definitions, integrate and validate it separately. Check failed tool events and missing input state before declaring any result valid.

## 8. What to send back to the team

Send (a) the reviewed/merged WP4 source diff or commit, (b) the output of focused offline tests, (c) a record of which source revision was used, and (d) open issues in `OPEN_ISSUES_AND_NEXT_STEPS.md`.

Do not send `.env`, API keys, a Windows virtual environment, or cached token values. Do not describe `demo-v1` or other scripted fixtures as real model benchmark measurements.
