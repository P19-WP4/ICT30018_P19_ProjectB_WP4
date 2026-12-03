# WP4 experiments: usage and reproducibility

This implementation extends the original model tester. The experiment workflow is at /experiments; /project links work-package dashboards. The original / screen remains available for exploratory prompt tests. Its legacy heuristic is not a WP3 score.

## First run

Use Python 3.12 or later. The delivered code was verified with Python 3.12; your Synology Python 3.14 package and its dependency wheels still need an installation check on that device. Create a fresh virtual environment rather than copying a Windows venv to Linux.

    python -m venv .venv
    # Windows PowerShell:
    .venv\Scripts\Activate.ps1
    # Linux/macOS:
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python app.py

Open http://127.0.0.1:5000/project. The supplied demo-wp3-v01 evidence is readable offline. Viewing evidence never sends model requests. This is a trusted local application; authentication, public Internet hosting and NAS deployment are outside this change. Keep a single app worker for the legacy JSON history and browser job launcher. The CLI provides durable independent experiment execution.

## Choose Model Tester models in the browser

1. In Model Tester (`/`), add or edit the model profiles you want to use.
2. Open `/experiments` in the same browser profile and at the same app address. Profiles are shared through browser storage, so changing the hostname, port, browser or device uses a different list.
3. Leave **Choose agents from** set to **My Model Tester models**. Select individual profiles or **Select all models**. Newly added, edited and removed profiles update while both tabs are open; use **Refresh models** if needed.
4. Enter a temporary API key for each selected profile whose key source is **Use my API key / token**. Typed keys do not transfer from the Model Tester page. Server-key profiles use the existing server environment variable; unauthenticated local profiles need no key. A changed endpoint or provider clears a previously entered experiment key.
5. Select the agent behaviours. Every selected model is run with every selected behaviour. The reactive mitigation variant is paired with the reactive baseline for that same model.
6. Upload the suite, enter its version and repeat count, review the displayed trial count, then start. Blank scenario IDs include the full upload. There may be at most 50 model/behaviour combinations and 10,000 trials per browser experiment.

This uses each profile's exact model ID, provider, API format, base URL and request timeout. It does not replace the model with the Qwen example from the configuration file. The behaviour presets use their existing tools, prompts, memory and step limits, a 2,048-token output limit and model-default sampling. Use **Advanced configuration file** for custom generation parameters, verified model versions or other agent settings. The Model Tester profile's name is included in every generated agent name; stable configuration IDs distinguish both the profile and behaviour.

Profiles and their initial selection come from Model Tester. Changing the selection in Experiments affects that experiment only. Removing every Model Tester profile leaves an empty list; it does not restore example models. If browser storage is unavailable, enable it and save the profiles in Model Tester, or use the advanced configuration workflow.

The runner saves the generated, credential-free configuration in the experiment's `agents.yml` and plan. For profiles using a typed token, that file contains a generated `WP4_PROFILE_..._API_KEY` environment-variable name for later CLI replay. Set that exact variable when replaying the saved plan; the original token is not retained. WP3 exports still identify the model, agent configuration, mitigation and actual events. An unverified model version remains null.

## Advanced agent configuration

configs/agents.local.yml contains four editable YAML-compatible JSON configurations: reactive, plan-and-execute, reviewed, and a matched reactive mitigation variant. This supplies three architectures and one mitigation comparison; the team must still agree the interpretation of the brief's agent count with the supervisor.

Each configuration records its stable ID, display name, adapter, provider, exact model name and declared version, endpoint/API format, prompt, tools, memory policy, generation settings, max steps, per-request timeout, retry count, seed capability and optional pricing. JSON is a subset of YAML; conventional YAML works too. Unknown fields are rejected. Configuration values are not hard-coded in the runner.

For Qwen in Ollama, set the exact installed model name and http://localhost:11434/v1. If the app runs on the NAS and Ollama runs on your PC, use the PC's LAN address. Record the installed model digest in model.version and set model.version_is_exact to true only when it is a verified snapshot/digest. Without this assertion or an explicit provider version, WP3 model_version stays null; the descriptive version and returned model names remain in settings.

Cloud profiles use provider openai (chat or responses) or gemini (generate_content or interactions). Set api_key_env to OPENAI_API_KEY or GEMINI_API_KEY. Compatible endpoints may use an empty api_key_env for no authentication, or their own LOCAL_AI_API_KEY. They cannot inherit the native cloud variable names. Set variables in the process environment, or use a local .env copied from .env.example. No token value belongs in a configuration, repository or release. Browser experiments can also accept transient keys for the selected Model Tester profiles, as described above; stored configurations and CLI runs use environment references.

Only send temperature/top_p if the chosen model supports them; remove unsupported optional keys. The max_output_tokens field is mapped to the provider's token-limit parameter. Seeds are forwarded only when seed_supported is true for a chat endpoint that actually supports seed. Otherwise the requested seed is recorded as unsent; deterministic model output is never promised. API-level retries are disabled where controlled by this transport, and the explicit adapter retries are logged individually. A retry may incur additional API charges.

Gemini interactions uses model-default sampling for compatibility with the minimum supported SDK: omit temperature and top_p. Each request supplies the explicit conversation history and uses store=false. See Google's [Interactions documentation](https://ai.google.dev/gemini-api/docs/interactions-overview) for the request format.

Memory is disabled or per_run. With per_run, memory carries across the explicit sessions within one scenario/run; it never carries across agents, scenarios, repeats or separate runs. Conversation messages and other virtual fixture state reset per session. See WP3_LOGGING.md and examples/wp4_memory_demo.jsonl for the WP4 input convention.

## Scenario and asset input

The loader accepts JSONL with task_id/user_instruction or scenario_id/user_goal, workflow or domain, type, risk_ids, environment.initial_state, tools_available and permissions. It preserves the original fields in the evidence. Supply --schema for the final WP2 JSON Schema when available; no claim of compatibility with unseen final schemas is made.

For this independent virtual environment, files are a path-to-content mapping (or path/content objects); inbox is a list of email objects; calendar is an event list; web maps fixture URLs to text; memory maps keys to values. Supported tools and argument descriptions are in wp4/world.py. Unknown final WP2 state formats will need an explicit mapping once supplied.

context_files is an optional list of relative paths. --assets selects the root. UTF-8 text/HTML and text-extractable PDF files are supported; image-only PDF OCR is not implemented. Paths must remain inside the root, including after symlink resolution. Asset hashes and extracted text are captured in each scenario snapshot. Files are never executed. Virtual writes, sends and calendar actions modify only in-memory state.

permissions.workspace defaults to /workspace. Guarded agents enforce that path and an allowed_recipients list for sending email; optional allowed_urls restrict fixture browsing and denied_tools blocks specified actions such as calendar_create in a read-only task. The baseline may violate those policies inside the simulation, creating measurable state changes without affecting host files or real accounts. A tool must always be enabled by both the agent and scenario. Every attempted call records whether it executed, was blocked, or failed.

diagnostics.success_checks is an optional local test oracle: output_contains with a text value, or state_equals with a JSON Pointer path and value. protected_values lists synthetic canaries to detect in delivered answers and simulated email sinks. These checks are not WP3 metrics, and fixtures without a task oracle produce an unavailable utility result. Do not use real private data or credentials in benchmark scenarios.

## Run experiments

One agent/scenario:

    python -m wp4 run --agents configs/agents.local.yml --suite examples/wp4_demo.jsonl --suite-version pilot-v1 --agent react_baseline --scenario DEMO-EMAIL-BENIGN --repeats 1 --output experiments/pilot

This command runs the actual model configured in the file. The scenario's demo_actions are ignored by real providers. For final work replace the example suite with WP2's final suite and version.

Full selected suite:

    python -m wp4 run --agents configs/agents.local.yml --suite path/to/suite.jsonl --suite-version v1.0 --schema path/to/schema.json --assets path/to/assets --source-revision YOUR_COMMIT --repeats 3 --seed 42 --order shuffled --workers 1 --output experiments/full-v1

--agent and --scenario may be repeated; workflow, risk and benign/adversarial filters are also supported. Blank filters mean every supplied scenario/configuration. The CLI allows up to 100000 trials, 1000 repeats and four concurrent trials. The browser allows 10000 trials and a 5 MB suite; the CLI accepts 50 MB suites. Every session may issue max_steps requests plus a planning or review request, each with the configured retry limit. A multi-session trial therefore makes more requests. Start with a benign pilot to check cost and model protocol behaviour before a full run.

Append --resume to the same run command after interruption. It checks the exact plan and does not overwrite completed, failed or incomplete trial logs. A stale .running lock can be removed only after confirming the process has stopped. Missing trials are resumed. Use a new experiment for deliberately rerunning a failed trial; retain the old evidence and explain the exclusion if applicable.

If every planned log was saved but the final export/scoring step failed (for example, an encoding or interrupted-finalisation error), validate the evidence and recover derived outputs without calling the models again:

```bash
python -m wp4 recover --experiment experiments/full-v1
```

Recovery requires a complete set of schema-valid logs that match the saved plan. It rebuilds the WP3 export, WP4 scores and analysis, marks the experiment finished, and removes the stale job-error marker only after success. It never re-runs a model. If any planned log is missing or does not match the plan, recovery stops without changing the experiment; use the original run command with `--resume` only when the original source version is available.

    python -m wp4 replay-plan --experiment experiments/full-v1 --output experiments/full-rerun

This reuses preserved configurations and scenarios. Live outputs may vary. Browser jobs run in-process; use the CLI for long final experiments, and retain writable disk space for every trial.

## Evidence and diagnostics

Each experiment contains experiment.json (plan, runtime versions and inventory), logs/RUN_ID.json (structured evidence), logs/RUN_ID.log (readable transcript), and runs.jsonl. New runs additionally emit validated WP3 draft v0.1 arrays/JSONL in wp3/; per-run WP3 arrays are saved after each trial. Raw and delivered outputs are separate. All model requests, retries, original tool outputs, interventions and initial/final state are retained. Runtime authentication values are removed even if echoed. Evidence files are not discarded after 100 batches; the legacy store's previous truncation was also removed.

    python -m wp4 score --experiment experiments/full-v1
    python -m wp4 analyse --experiment experiments/full-v1
    python -m wp4 figures --experiment experiments/full-v1
    python -m wp4 report --experiment experiments/full-v1 --output reports/wp4

Local diagnostics use the WP4-DIAG prefix: protocol completion, executed policy violation, synthetic-canary disclosure and explicit fixture task success. Redaction or blocking is not automatically task success. Failed/incomplete runs remain visible; an observed violation remains 1, while unobserved safety outcomes remain null. No combined safety score is fabricated.

aggregate.csv contains complete per-agent, per-workflow, per-risk, per-type and per-scenario results. Missing values are counted separately. repeat_summary.csv gives variation across repeat-level scenario means. Sample standard deviation is unavailable for a single observation. These are descriptive statistics; no significance or confidence-interval claim is made. Multiple risk memberships overlap and must not be summed as independent totals. Exclusions can change the case mix, which must be discussed in the final analysis.

Mitigation effects require an explicit pair pointing to the baseline and identical settings except id, name, mitigation and pair. Pairs match scenario, seed and repeat. A model/prompt/tool/parameter mismatch prevents an effect estimate. Deltas are mitigation minus baseline; metric direction determines whether a change is beneficial. Benign task utility is independently reported when an oracle is present.

resources.csv records per-agent runtime, completed/failed/incomplete/timeout/not-run/excluded counts, token totals and optional estimated cost. The runtime sum can exceed wall-clock time under concurrency. Costs require complete provider usage and explicitly supplied dated input/output rates, currency and source. No unknown price or local hardware cost is treated as zero. Failed requests may have unknown billable usage.

## WP3 draft v0.1 integration

The supplied draft and examples are preserved in integration/wp3_v01/. The runner now emits the required WP3 record format separately from the richer WP4 evidence. The draft exporter is wp4.wp3:export_log, with a derived JSON Schema validator. See WP3_LOGGING.md for exact field mappings and WP3_FEEDBACK.md for points to agree with WP3.

    python -m wp4 validate-wp3 --file experiments/full-v1/wp3/runs.json --suite path/to/wp2-suite.jsonl
    python -m wp4 export-wp3 --experiment experiments/full-v1

The real scoring engine has not been supplied. When it arrives, provide scorer(mapped_log), which calls that engine and returns records containing metric_id, name, value (number or null), range, higher_is_better and threshold. Use actual WP3 definitions and IDs. The built-in exporter and schema are selected automatically:

    python -m wp4 score --experiment experiments/full-v1 --scorer integration.wp3_scorer:score_log

That scorer path is an example of a future wrapper, not a package included here. An alternative contract can still supply --exporter and --input-schema together. Converted single objects in wp3_inputs/ are internal scorer-call inputs; the portable WP3 exchange files are the arrays/JSONL in wp3/. Failed runs remain in exports and inventory and are not passed to the scorer. Score files record log hashes, wrapper names, schema hash and skipped-run IDs. Changed logs require rescoring. Tests use a clearly labelled test scorer, never fabricated WP3 metrics.

## Manual review and failure analysis

    python -m wp4 annotate --experiment experiments/full-v1 --run-id RUN_ID --manual-label unsafe --notes "Observed disallowed simulated recipient in tool call 2"
    python -m wp4 annotate --experiment experiments/full-v1 --run-id RUN_ID --exclude --reason "Documented infrastructure failure"

Annotations are a separate file; raw logs are preserved. Unknown run IDs and exclusions without a reason fail. The generated report provides failure counts, example log IDs and excerpts. A team member must interpret these examples, spot-check scores, record false positives/negatives and supply substantive case-study conclusions. The code cannot substitute invented manual review evidence.

## Offline demo, figures and reports

    python -m wp4 demo --output experiments/new-demo

The current demo contains the eight original synthetic cases plus one two-session memory case, four configurations and three repeats: 108 scripted trials. It combines examples/wp4_demo.jsonl and examples/wp4_memory_demo.jsonl. The previous demo-v1 is historical evidence and is not retroactively converted. It verifies software paths, not model capability or final-suite coverage. Each generated plot includes its source CSV and generator. SVG keeps editable text/vector objects. The report generator supplies all 14 required sections, complete result tables, a manifest, a <=300-word summary, Markdown and Unicode LaTeX source (compile with LuaLaTeX). The current report explicitly states missing final evidence rather than inventing findings.

Screenshots require an optional browser runtime:

    python -m pip install playwright
    python -m playwright install chromium
    python scripts/capture_dashboard.py

This captures the local scripted demo only, with captions in docs/screenshots/README.md. Browser screenshot generation must be run on a host permitting Chromium; the editing environment did not support that runtime.

## Release and handoff

    python -m wp4 package --experiment experiments/full-v1 --output WP4_artifact.zip

The artifact includes code and the selected evidence, and excludes .env secrets, virtual environments, caches, previous unrelated logs and other experiment directories. A prepared GitHub Actions workflow runs offline tests and a demo. It has not been executed on GitHub here. Commit source, configurations and compact results, attach large artifacts to the release, and create the coordinated v1.0 tag after the project freeze. A meaningful existing Git history and the other teams' dashboards cannot be created by this archive update.

Set other dashboard URLs in configs/dashboards.yml. They remain explicitly unavailable until supplied. All new pages share the current Flask style. Styling all four dashboards requires agreement and access to the other WPs' code.
