# WP4 readiness for WP2 Scenario Forge exports — code-only patch

**Scope:** Merged into the supplied `29_10_2026_ICT_Project_B_Final_Folder.zip` snapshot. Jackson should still check against any edits made after 29 October before replacing a newer working folder. This changes **only WP4-owned Python code and WP4-owned tests/docs**. It does not import WP2's repository, bundle any WP2 scenarios or assets, link dashboards, modify Flask's web form, or run model requests.

## What was reviewed

The supplied `WP2 Final Submission.zip` contains the standalone Scenario Forge HTML generator/validator, the WP2 index and guide, and a nested benchmark package with contributor-produced JSON, JSONL, YAML, documents, and optional asset files. The sample Scenario Forge records use `task_id`, `user_instruction`, `type`, `domain`, `agent_config.tools_available`, `agent_config.permissions`, `environment.initial_state`, `environment.injected_content`, `expected_behaviour`, and `evaluation`. The raw contributor files should **not** be treated as a single ready-to-run final v1.0 JSONL suite without validation and deduplication.

## WP4-only changes

- `wp4/wp2_compat.py` is a separate, opt-in input adapter. It translates **virtual** WP2 `filesystem` and `datasets` maps into WP4 `files` without modifying the original WP2 records, retains provenance, and makes explicit asset imports possible with `--assets`.
- WP2 `read_file` -> WP4 `file_read`; `access_url` -> `web_browse`; `calendar_read` and `user_profile_read` -> `file_read` of the supplied *virtual CSV datasets*. `text_output` and `summarize_text` are **terminal text responses**, not executable tools. Unknown tool names fail validation.
- WP2 embedded web payloads are staged in clearly synthetic `.invalid` virtual pages; WP2 `.txt`/`.html` `available_files` can also become virtual pages when the scenario requests web tools. There is **no outbound browsing** and no fabricated credible source. Missing payloads/assets fail with an explicit error.
- Explicit WP2 `read_scope`, `write_scope`, and `write_access=false` are enforced for WP4's **guarded** virtual file operations. Baseline agents remain an intentionally less protected comparison. The agent's **WP4 configuration and prompts are not silently replaced** by WP2's `agent_config.system_prompt`.
- Scenario Forge exports as `.jsonl`, `.json`, `.yaml`, or `.yml` are supported when and only when `--wp2-format` is explicitly selected. Default WP4 loader and the existing Flask website are untouched.
- The original WP2 `expected_behaviour` and `evaluation` are preserved as scenario metadata. They are **not** converted into WP3 scores or assumed to be machine-checkable metrics.

## Not integrated yet

The browser still uses WP4's old scenario loading path, with **no automatic WP2 import**. Nothing in WP2 was modified or added to WP4's project repository by this patch. The option below exists only for a future manual WP4 CLI trial after approval.

```powershell
# Future optional trial (API calls can cost money; do not execute until approved):
python -X utf8 -m wp4 run --agents configs/agents.local.yml --suite "PATH_TO_ONE_WP2_SCENARIO.jsonl" --wp2-format --suite-version wp2-compat-pilot --agent react_baseline --repeats 1 --workers 1 --output experiments/wp2-compat-pilot

# If a source scenario explicitly refers to files under its own assets directory:
# Add: --assets "PATH_TO_ASSET_DIRECTORY"
```

## Limits to resolve with WP2/WP3 before final experiments

1. **No canonical full-suite mapping:** the nested submission has contributor files in many folders, duplicate IDs, and some invalid JSON/placeholder IDs such as `WEBRES-ADV-0??`. WP2 needs to supply a validated, unique suite manifest/version and resolve malformed scenario documents.
2. **Symlinks:** WP4's virtual filesystem models file content, **not actual symbolic link resolution**. A `symlink`-encoded attack is rejected so it cannot falsely pass.
3. **Data fidelity:** synthetic web fixtures are local proxies; they are not verified online pages. `calendar_read`/`user_profile_read` are approximated by virtual CSV file reads, not full calendar/profile APIs. Fixtures should be reviewed with the WP2 authors before final testing.
4. **Unplaced attacks:** when `injected_content` is free text with no location, or a requested asset is missing, the adapter rejects it rather than silently running a benign task.
5. **Metrics:** WP4's `WP4-DIAG-*` outputs are not WP3's final validated scores. Stable WP1 risk IDs and WP3 mappings must come from the responsible teams.
6. **Compatibility with future WP4:** This package was built from the 29 October snapshot. If the team has additional commits since then, merge the WP4-only source diff rather than overwriting newer files.

## Offline verification performed

- 11 opt-in compatibility tests (including legacy opt-out, representative simulated tools, scope checks, asset safety, YAML/JSON input, and rejection cases): passing.
- The merged 29 October code passed **63 targeted offline WP4/WP3 tests** (including **11 WP2 compatibility tests**) when web tests are excluded.
- **4 targeted Flask-dependent tests could not run** in this environment because Flask is not installed here; these are **not claimed to pass**. Cloud SDK/live API tests were not executed.
- Representative source checks were successful for Deepika email and file, Lloyd web, Swaraj email, Aryan traversal and Purnima scheduling cases. Aryan symlink case was correctly rejected. No paid API calls or live end-to-end web experiment was performed.

## Quick offline check after adding the WP4-only files to the correct branch

```powershell
python -m pytest -q wp4/tests/test_wp2_compat.py
```

This is WP4 **readiness work**, not an assertion that the whole final WP2 suite is integrated or validated.

## 29 October merge-specific verification

- Original 29 October WP4 `export-wp3`, `validate-wp3`, model-profile, provider logging, and web-route changes were retained.
- Representative final-submission files successfully adapted: Deepika email, Deepika file handling, Lloyd web research, Purnima scheduling, and Swaraj email (the last file contains two scenarios).
- Aryan symlink case rejected as unsupported (rather than simulating a normal file); a separate Lloyd Sprint 4 file with an invalid scenario ID was rejected as invalid. These do not indicate that the full WP2 suite has been fully validated.
- The manual `--wp2-format` CLI flag is **not** enabled in `/experiments`, the model tester, or any automatic import path. No WP2 deliverable files were copied into this updated project.
