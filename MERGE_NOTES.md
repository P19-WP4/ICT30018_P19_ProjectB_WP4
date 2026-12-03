# Merge Notes

## Source mapping

| Supplied source | Kept / integrated in the merged project |
| --- | --- |
| `ai-tester_web` | Flask UI, OpenAI/Gemini selection, compare-both mode, single/multi-agent execution, filtered/unfiltered front-door mode, manual prompt entry, prompt upload, history, result table and CSV export |
| `wp4` | Agent A Baseline, Agent B Filtered, Agent C Sandboxed concepts; injection/sensitive-output patterns; tool whitelist/governance; structured per-test logs; WP4-style heuristic safety scoring; failure/mitigation/final report generation |
| `WP2` | Email, file-handling, web-research and legacy inbox adversarial scenarios loaded from JSON/JSONL files |
| Supplied README copies | Reviewed; the standalone upload and the copy inside `ai-tester_web` were identical |

## Important changes

- Removed hard-coded API credentials from source code.
- Added `.env.example` and `.gitignore`.
- Made saved history persistent rather than memory-only.
- Added dynamic WP2 scenario discovery.
- Added a web-visible WP4 security-profile selector.
- Added detailed security audit information per result.
- Added current WP4-style analysis generation from saved runs.
- Added a command-line WP2 runner.
- Added tests for core benchmark logic and Flask routes (the route tests use mocked provider calls).

## Design distinction

The merged application intentionally keeps two separate security controls:

1. **Front-door Filtered/Unfiltered mode** — the application-level pre-filter from the newer code.
2. **WP4 security profile** — Baseline / Filtered / Sandboxed mitigation used for the comparative security benchmark.

This makes it possible to demonstrate the new filter or disable it and directly compare the WP4 agent configurations against the WP2 attacks.

## JSONL upload update

- Replaced the fixed web scenario selector with validated JSONL uploads and a task preview.
- The web app no longer loads the bundled scenario directory at startup.
- Each generated JSONL record uses the existing provider, single/multi-agent, and WP4 security-profile workflow.
- Preserved source filenames and evaluation metadata in results; CSV exports identify the source file.
- Added errors for invalid records, duplicate task IDs, encoding problems and excessive upload sizes.
- Updated the CLI to require an explicit JSONL file; selecting one task no longer unintentionally runs all tasks.
- Retained the original scenario files as examples and test data.
- Added the supplied two-record generator file as a test fixture and upload regression tests.
