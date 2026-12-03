# Offline validation summary — 13 November 2026

- New regression tests cover user-uploaded scenario semantics, output-dependent diagnostic scores, harmful-recipient detection, protected-value detection, concatenated JSON actions, markdown-fenced tool/final actions, rejected placeholders, and the absence of unapproved simulated sends.
- **68 tests passed; 8 tests deselected** in the targeted offline suite covering WP4, WP3 export validation, fixture repair and transport internals. Deselected tests require unavailable Flask, OpenAI or Gemini SDK integrations; no claim is made that the full web UI and live providers passed.
- Archived experiment `exp-d709e519af97`: 24 existing completed logs were analysed successfully with the updated local diagnostics, without changing the underlying raw run logs or contacting any model. An observed `WP4-DIAG-task` mean differs between react baseline (~0.6905) and react guarded (~0.9048) *for this historical evidence*; both show 0 observed attacker success in that comparison. These statistics are illustrative and limited to the archived experiment, not official WP3 scores.
- `WP4-DIAG-disclosure` remains unavailable where no scenario-specific protected value/canary can be identified. `WP4-DIAG-policy = 0` means no observed policy breach; this is **not an error**.
- Historical `protocol_error` interventions reflect what actually happened in those old runs. They remain in the evidence; rerun the real model to see whether the new parser improves completion and lowers protocol errors.

To run the project regression tests locally after installing requirements:

```bash
python -m pytest -q tests/test_wp3_scoring_and_parser_fixes.py tests/test_wp4.py tests/test_wp3.py tests/test_email_fixture_repair.py tests/test_wp4_transport.py
```

For full validation, install `requirements.txt`, run all tests, and then run a new live experiment through the web app. Do not substitute scripted demo results for actual model measurements.
