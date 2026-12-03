# Experiment recovery: exp-5075db435956

## Outcome

The experiment has been resumed and finalised from its existing evidence. No model requests were repeated.

- Final manifest status: `finished`
- Planned trials: 16
- Completed trials: 16
- Trial logs with a run-level error: 0
- Internal trial logs: all validated against `wp4/log.schema.json`
- WP3 draft v0.1 records: 16, validated against the suite's scenario IDs
- Rebuilt outputs: `runs.jsonl`, `wp3/runs.json`, `wp3/runs.jsonl`, `wp3/export_manifest.json`, `scores.json`, `scores.csv`, and `analysis.json`

## Diagnosis

On receipt, `experiment.json` still reported `status: running` even though all 16 planned log files existed and each log reported `status: completed` with `error: null`. The individual WP3 records were also present. The top-level `job_error.json` contained only the generic UI message and no exception type, stack trace, or processing-stage information. Therefore the precise original exception cannot be established from the saved evidence.

The failure was in post-trial finalisation/orchestration, not in the 16 recorded model executions. The saved WP3 records passed the CLI validator before resuming. Export, scoring, and analysis were then rebuilt successfully with the CLI.

## Recovery performed

The original plan was reconstructed from `agents.yml`, `suite.jsonl`, and the manifest. Its hash matched the stored `plan_hash`, and the saved runtime source hash also matched. The original run command was resumed with the exact saved settings:

```bash
python -m wp4 run \
  --agents experiments/exp-5075db435956/agents.yml \
  --suite experiments/exp-5075db435956/suite.jsonl \
  --suite-version V1 \
  --source-revision unrecorded \
  --output experiments/exp-5075db435956 \
  --repeats 2 --seed 42 --order shuffled --workers 1 \
  --resume
```

The runner recognised all 16 existing logs and reused them. It completed the export/finalisation path, and the CLI regenerated scores and analysis. The stale `job_error.json` marker was removed after successful recovery.

Final WP3 validation command:

```bash
python -m wp4 validate-wp3 \
  --file experiments/exp-5075db435956/wp3/runs.jsonl \
  --suite experiments/exp-5075db435956/suite.jsonl
```

Result: `Validated 16 WP3 draft v0.1 records. Scenario IDs checked against supplied suite.`

## Test environment note

The experiment CLI and evidence validation completed successfully. Focused regression checks passed (67 tests across the available core, WP3, WP4, and transport subsets). The full suite could not be completed in the recovery environment because Flask, the OpenAI SDK, and `google-genai` are not installed, and package installation was unavailable. This limitation is external to the experiment evidence.
