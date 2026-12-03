# Outstanding items — owner and action

**Status:** WP4 compatibility readiness only. This is *not* the final validated WP2 + WP3 + WP4 pipeline.

| Priority | Owner | Required action | Why it matters |
| --- | --- | --- | --- |
| 1 | Jackson / WP4 | Review the 3 modified and 4 new WP4 files against any commits made after 29 October. | Avoid overwriting latest work. |
| 1 | WP4 | Run the 11 focused tests and broader regression suite on a machine with all `requirements.txt` / `requirements-dev.txt` dependencies. | Flask/cloud-SDK-dependent tests weren't available in the handoff container. |
| 1 | WP2 team | Supply the validated, canonical, unique-ID **versioned** Scenario Suite v1.0, full manifest/schema, and assets. | The submission contains contributor files with duplicate IDs, some malformed/placeholder IDs, and nonuniform formats. |
| 1 | WP4 + WP2 | Agree scenario fixture fidelity: files, virtual pages, web datasets, calendar/profile CSVs, and path permissions. | A passing adapter test is not evidence that a scenario genuinely simulates the intended attack. |
| 1 | WP4 + WP2 | Decide how to handle symlink attacks or exclude them with documented reasons. | Current virtual filesystem does not emulate real symlink semantics; opt-in adapter deliberately rejects these. |
| 1 | WP3 team + WP4 | Confirm WP3 log contract and supply the real metric definitions/scoring engine. | Existing WP4-DIAG scores aren't validated WP3 safety scores. |
| 2 | WP4 | After approval, test one benign and one adversarial scenario in each of four workflows with a real model; inspect virtual tool execution and failures. | Previous email and file runs had missing virtual documents and misleading completed statuses. |
| 2 | WP4 | Run approved full suite with three architectures, guarded mitigation, documented repeats, seeds, model versions, and costs. | Client needs reproducible agent comparison and mitigation effect. |
| 2 | WP4 / team | Produce audit-ready run inventory, results, figures, annotations, reports and a release ZIP. | Client needs final documented evidence and handover. |
| 2 | All WP teams | Connect the four WP dashboards **only after formal integration decision**, and align traceable WP1 risks / WP2 scenarios / WP3 metrics. | Client's final deliverables require linked, offline reproducible outputs. |

### Known boundaries

- A simulated web fixture is not a real web page. The `calendar_read` and `user_profile_read` aliases use virtual CSV file reads, **not live service APIs**.
- WP2 records' expected behaviours and evaluations are preserved as metadata, not converted to validated scores.
- No API experiments have been executed in this handoff; there are no claimed new measured success rates.
- Earlier recovered email experiment logs were useful as **pilot evidence**, but had virtual `file_read` errors; rerun approved cases after fixture issues are resolved.
- Handoff is based on 29 October, not a claim that it contains commits created on 30 October or 1 November.
- Final technical deliverables from the client are due **30 November 2026**. Check the university and client PDF for exact requirements.
