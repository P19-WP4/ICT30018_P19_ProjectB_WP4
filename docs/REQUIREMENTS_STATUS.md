# Independent WP4 implementation status

This is an implementation handoff, not a declaration that the final capstone submission is complete.

| Requirement | Implemented independently | Remaining evidence/dependency |
| --- | --- | --- |
| Common agent interface and adapters | run(scenario) returns structured evidence; reactive, planning and reviewed architectures | Agreement on final chosen agents/frameworks and actual model experiments |
| Configurations and mitigation | YAML files, freely editable models, prompts, parameters, tools, memory, environment key references; paired guarded variant | Exact installed model versions and final experiment choices |
| Agentic tool behaviour | Actual state-changing tool calls in an isolated virtual environment; guarded path and recipient enforcement | Agree final WP2 state/asset mappings; production-service behaviour is outside the simulated environment |
| Runner | Full supplied suite or subset; repeats, seeds, ordering, timeouts, retries, concurrency and resume | Final WP2 v1.0 suite and budgeted execution |
| Logs | Per-trial JSON, JSONL and readable logs, messages, requests, usage, state and interventions; raw output retained; validated WP3 v0.1 JSON/JSONL, session/source/filter/tool/memory events and failure statuses | WP3 acceptance/freeze of its supplied draft v0.1; old logs require reruns |
| Scoring | Local diagnostics clearly separated; validated external exporter/scorer interface | Real WP3 metric definitions and scorer; draft log format is implemented |
| Comparative analysis | Agent/workflow/risk/type/scenario aggregates, repeat variability, paired mitigation, costs, failure examples | Official metric interpretation and manual review of actual failures |
| Dashboard | Offline evidence, model/agent groups, mitigation, session drill-down, resource totals and WP3 downloads | Other WPs' links/style agreement and real full-suite results |
| Figures and tables | Scripted PNG/SVG and CSV generation; editable SVG text | Final data and approved conclusions |
| Report | Generator for 14-section Markdown/LaTeX, manifest, complete tables and short summary | Final literature, human interpretations, authorship details, final results and presentation screenshots |
| Packaging and repository | Clean artifact command, dependency lists, GitHub Actions test workflow, release instructions | Actual repository history, coordinated v1.0 tag and release upload |

No risk IDs, WP3 metrics, scores from real models, measured API costs, manual reviews, or other WP dashboards have been invented. The included figures and report refer to labelled scripted fixtures only. The template agent configurations use a mutable Qwen example tag until you record the actual installed version/digest.
