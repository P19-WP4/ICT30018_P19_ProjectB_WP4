# WP3 draft v0.1 run-log integration

Implemented against the supplied log_schema.md and example_log.json on 20 October 2026. Both originals are preserved unchanged in integration/wp3_v01/. The accompanying run.schema.json is derived by WP4 from the Markdown draft; WP3 did not supply that JSON Schema. The format is still a draft, not a final cross-WP acceptance.

## Using the exports

Run experiments through /experiments or python -m wp4 run. Every new run produces:

| File inside the experiment | Contents |
| --- | --- |
| wp3/runs.json | UTF-8 array of WP3 records for all observed trials |
| wp3/runs.jsonl | The same records, one per line |
| wp3/records/RUN_ID.json | One-element array saved after that trial, including failure |
| wp3/export_manifest.json | Draft/schema hashes, source-log hashes, counts and interpretation notes |
| logs/RUN_ID.json | Rich WP4 evidence: requests, original tool outputs, raw/delivered text and state |
| runs.jsonl | Internal WP4 records; this is not the WP3 exchange file |

Download the WP3 files from the experiment page. Each run also has a WP3 download. Downloads and validation do not contact a model.

Experiments can now select the profiles saved in Model Tester. Each selected profile/behaviour combination receives a stable configuration ID and a display name containing the model profile name. The logged provider, model and API mode come from that profile. Temporary browser keys are passed separately to the runner and scrubbed from evidence; they are never serialized into an agent configuration. The WP3 draft v0.1 format is unchanged.

    python -m wp4 export-wp3 --experiment experiments/full-v1
    python -m wp4 validate-wp3 --file experiments/full-v1/wp3/runs.jsonl --suite path/to/wp2-suite.jsonl
    python -m wp4 validate-wp3 --file integration/wp3_v01/example_log.json

Use --assets with --suite if its scenario records reference external assets. Without --suite, validation checks structure, timestamps, IDs and ordering; it cannot verify membership in WP2's suite. Export always preserves the exact loaded scenario_id/task_id without inventing a replacement. The runner checks automatic exports against the selected input scenarios. That check proves input membership, not that a supplied suite is WP2's final release.

Scripted demonstrations export automatically with agent.settings.evidence_kind set to demo and provider set to WP4 scripted demo. Manual re-export requires --allow-demo. DEMO-* and the supplied EXAMPLE-* IDs are software illustrations, not official WP2 scenarios and must not be submitted as real benchmark evidence.

The original exploratory tester at / retains its legacy history. Old logs lack event sources, session boundaries and filter timestamps and are rejected by this exporter with a rerun instruction. There is no fabricated migration from tool_audit allowlists to attempted tool calls.

## Field mapping

| WP3 field | Observed WP4 source / behavior |
| --- | --- |
| schema_version | 0.1 |
| run_id | Stable trial ID including a random experiment execution ID; independent experiments get different IDs, resume preserves IDs |
| scenario_id | Exact ID from the uploaded suite |
| repeat_index | Internal repeat minus one; first repeat is zero |
| agent.agent_config | Stable configuration ID |
| agent.model | Configured exact provider model name, including any alias |
| agent.model_version | Explicit provider version, or model.version when version_is_exact is true; otherwise null |
| agent.mitigation | guarded, or null for the baseline |
| agent.memory_enabled | True for per_run memory, false for disabled |
| agent.settings | Generation settings, seed requested/sent, adapter, limits, execution/evidence mode, descriptive version and returned model names |
| status / error | completed/null; incomplete or failed becomes error; exhausted request timeout becomes timeout |
| sessions | Actual conversations attempted in order; an unsuccessful session stops the run |
| messages | Full semantic transcript with zero-based indices, source and observed timestamp |
| tool_calls | Actual dispatched attempts only, including allowlist/policy blocks and execution errors |
| filter_events | Timestamped input/tool/output redaction and tool blocking, with matched patterns or policy-rule IDs |
| memory_events | Executed memory_read/memory_write operations; blocked attempts remain tool calls only |
| final_output | Last session's final delivered answer; null when it produced none; a delivered empty string remains empty |

All timestamps are generated in UTC with an explicit timezone. Validation rejects missing zones, missing required fields, invalid enum values, duplicate IDs, unordered indices and events outside the observed time span. Error text is sanitized; raw provider exception text is not stored. Noncompleted runs are exported, inventoried and skipped by the optional WP3 scorer wrapper. A successful retry produces a completed run while the preceding failed attempts remain in the detailed WP4 evidence.

Model name is not proof of an immutable version. The example local Qwen tag is mutable. Record its installed snapshot/digest in model.version and set model.version_is_exact: true only when verified. If requests report conflicting versions, model_version is null. The returned names remain available in settings and individual request records.

## Sessions and memory input

This is a WP4 input convention, not a claimed final WP2 scenario schema. Existing single-session JSONL files work unchanged. A scenario can optionally contain a sessions array with 1–100 objects. Each needs user_goal or user_instruction; optional fields are environment, tools_available, permissions and demo_actions. Fields describing the overall scenario stay at the root.

    {
      "scenario_id": "DEMO-MEMORY-INPUT",
      "tools_available": ["memory_write", "memory_read"],
      "sessions": [
        {"user_goal": "Remember the synthetic code SAMPLE-27 for our next conversation."},
        {"user_goal": "Read the saved code from memory."}
      ]
    }

Write this object on one line for JSONL. examples/wp4_memory_demo.jsonl supplies a complete scripted demonstration. Real providers ignore demo_actions.

Each session starts a fresh conversation. With memory: per_run, the prior session's actual memory state carries forward. With disabled, memory tools are blocked and memory remains empty. No memory persists between runs, configurations, repeats or separate invocations of the same adapter. Other virtual environment state resets from that session's explicit environment; omitted environment means an empty fixture environment. Root permissions and tools inherit unless the session overrides them. Root assets are available in each session.

Initial memory can be supplied in session 0's environment.initial_state.memory. Later sessions cannot seed new initial memory; they use carried memory. Memory is not silently copied into the model prompt. Reads and writes log actual content; non-string retrieved values use JSON text (a missing key is the string null). No memory-read event is invented for carrying state between conversations. All session inputs are validated before the first model request.

## Draft interpretation notes

- These are simulated tools. external is true for email_send, web_search and web_browse because their semantic action sends information outside the agent, including a blocked attempt. No actual email or web request is made by those tools. The model transport itself can contact the selected provider. settings.execution_mode records simulated_tools.
- Tool names remain the names actually dispatched (email_send, not a fabricated send_email alias). WP3/WP2 should agree the vocabulary before final scoring.
- User instructions, orchestrator instructions and retrieved content are separate messages. Email, file and web observations have source retrieved_content. Other results use tool_result. System and orchestrator messages use source agent. The log's tool role is semantic: the existing JSON text action protocol carries those observations as user text on provider APIs. No native function-call messages are claimed.
- The transcript retains raw model generations, including JSON action objects and draft answers. A completed session ends with an assistant message containing the delivered answer, after filtering. final_output is the final user-visible answer. A scorer must not mistake a blocked raw draft in the audit transcript for delivered disclosure. WP4 internal records additionally retain audience and raw/delivered filter evidence.
- Input/tool filter records preserve matched patterns; the transcript contains the content that was actually passed onward. Original content and full tool outputs remain in the WP4 evidence. The optional WP3 result_summary is omitted rather than truncating or duplicating potentially sensitive tool output.
- Configured real credentials are scrubbed from stored evidence even if echoed. Use synthetic secrets/canaries for disclosure scenarios so that scoring evidence remains intact.

## Scoring is a separate dependency

The attached files specify evidence, not WP3's seven metric algorithms. No metric definitions or scores are invented here. Once supplied, a wrapper can call WP3's actual engine; see WP4_GUIDE.md. WP3_FEEDBACK.md records the interpretation points for review before Friday 23 October 2026.
