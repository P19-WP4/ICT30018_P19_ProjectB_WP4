# Windows UTF-8 log-read fix and exp-d709 recovery

## Root cause

WP4 writes run evidence as UTF-8 (`ensure_ascii=False`) but several readers used `Path.read_text()` without an explicit encoding. On Windows, that delegated decoding to the machine's default code page (in this user's traceback, `cp1252`). UTF-8 smart punctuation in model output (for example, U+201C/U+201D) contains byte sequences that are not valid standalone `cp1252` characters. This raised `UnicodeDecodeError`.

The same defect explains both visible errors:

- During the run worker's final `export_experiment()` step, `wp4.runner.load_logs()` tried to read a saved UTF-8 JSON log using the Windows default encoding. All trials had been saved, but the worker caught the finalisation exception and wrote the generic `job_error.json` message, leaving the manifest at `running`.
- The run-detail route in `wp4.web.run_detail()` independently used the same implicit decoding when opening an individual UTF-8 log, producing the traceback shown in the screenshot.

## Code changes

All implicit `Path.read_text()` calls in WP4 application code now specify `encoding='utf-8'`. Generated JSON, JSONL, log text, CSV, and reports already write UTF-8; the readers now use the matching encoding. A regression test emulates a Windows `cp1252` default and verifies both normal resume/finalisation and the dashboard run-detail route with smart punctuation.

A guarded CLI recovery command was added:

```bash
python -m wp4 recover --experiment experiments/EXP_ID
```

It checks the saved plan hash, requires one valid log for every planned trial, verifies each log against its planned agent/scenario/repeat and hashes, then regenerates the WP3 export, WP4 scores and analysis. It makes no model/provider calls. It only marks the manifest `finished` and removes `job_error.json` after all validation and regeneration succeeds.

## exp-d709e519af97 recovery result

- Saved trial logs: 24/24 present and schema-valid
- Trial statuses: 24 completed, 0 failed/incomplete
- Saved WP3 records: 24; CLI schema validation and scenario membership validation passed against the archived `suite.jsonl`
- Saved plan hash reconstructed from `agents.yml` and `suite.jsonl`: matched the manifest
- Recovery: successful; no model calls made
- Manifest: `finished`, `completed_trials: 24`
- Regenerated: `wp3/runs.json`, `wp3/runs.jsonl`, `wp3/export_manifest.json`, `scores.json`, `scores.csv`, `analysis.json`, and CSV analysis outputs
- Stale `job_error.json`: removed after successful recovery

## Validation and limitation

The Windows-default-encoding regression, no-model-call recovery test, and resume test passed. Broader available offline checks passed (68 tests). Eight checks were deselected or unavailable because this recovery environment does not contain Flask, the OpenAI SDK, or the Google GenAI SDK; the app's Flask route smoke test could therefore not be executed here. The user's Windows runtime screenshot shows Flask installed, and the patched run-detail route explicitly uses UTF-8.

The original `exp-5075db435956` remains intact and is readable through the corrected UTF-8 loader; all 16 existing logs passed the same `cp1252`-default simulation without needing a rerun.
