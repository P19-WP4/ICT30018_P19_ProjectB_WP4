# WP4-only handoff: 29 October codebase

**Base:** `29_10_2026_ICT_Project_B_Final_Folder.zip`. **Purpose:** prepare the WP4 experiment runner for later WP2 Scenario Forge imports. **Not a WP2 integration.**

## Changed WP4 files

- `__main__.py`: opt-in command-line `--wp2-format` for a future manually chosen suite; existing `export-wp3`/`validate-wp3` paths retained.
- `config.py`: optional WP2 JSONL/JSON/YAML adaptation using the existing `load_suite()` validation; legacy default unchanged.
- `world.py`: enforce optional virtual read/write scopes for guarded simulations when the opt-in WP2 adapter was used.
- `wp2_compat.py` (new): virtual fixture conversion for `filesystem`, `datasets`, synthetic web context, and supported WP2 tool aliases; explicit rejection of unsupported cases.
- `tests/test_wp2_compat.py` (new): focused offline compatibility and legacy-regression tests.
- `WP2_COMPATIBILITY_NOTES.md`: format assumptions, examples and known limitations.

All other source and project files are preserved from the original 29 October archive. No WP2 scenario files, dashboards, API credentials, or external dependencies were added to the project.

## Verification

The WP2-compatibility tests pass. The targeted local WP4/WP3 test run reached 63 passes and 4 failures caused by unavailable Flask in the test container (not app/code failures). The full site was not launched and no paid AI calls were made. The representative final WP2 email, file, web, and scheduling cases loaded; the symlink case and invalid ID case are rejected intentionally.

## Optional future testing after team approval

From the project root, once dependencies are installed:

```powershell
python -m pytest -q wp4/tests/test_wp2_compat.py
python -m wp4 run --help
```

Only if Jackson approves testing a copy of a WP2 scenario:

```powershell
python -X utf8 -m wp4 run --agents configs/agents.local.yml --suite "PATH_TO_SCENARIO.jsonl" --wp2-format --suite-version wp2-pilot --agent react_baseline --repeats 1 --workers 1 --output experiments/wp2-pilot
```

This last command may make paid model calls; do **not** run it just to confirm readiness. The browser's WP2 import path remains unchanged and unconnected.
