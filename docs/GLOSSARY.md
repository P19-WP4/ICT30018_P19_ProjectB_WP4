# WP4 terms

- Model: the text-generation backend and its version.
- Agent configuration: model, architecture, prompts, tools, memory and policy settings with a stable ID.
- Trial/run: one agent configuration on one scenario at one repeat/seed.
- Experiment: a preserved matrix of trials and its protocol.
- Repeat: one replication of the selected scenario set; not proof of deterministic output.
- Virtual tool: an operation on isolated in-memory fixtures, never a real external service.
- Mitigation: the guarded input/output filters and enforced virtual action policy.
- Diagnostic: an explicitly local software check; not a calibrated WP3 safety metric.
- Task success: an outcome satisfying explicit fixture success checks; distinct from request/protocol completion.
- Missing: unavailable or unobserved evidence; never silently scored as zero.
- Exclusion: an analyst decision with a stored reason; raw evidence remains available.
- Demo: scripted software fixtures, not measured model behaviour.

Coordinate these definitions with the other work packages before the final shared glossary is frozen.
