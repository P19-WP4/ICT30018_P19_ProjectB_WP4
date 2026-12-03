# WP4 experiment infrastructure update

Start with [docs/WP4_GUIDE.md](docs/WP4_GUIDE.md) for the final-requirements workflow and [docs/REQUIREMENTS_STATUS.md](docs/REQUIREMENTS_STATUS.md) for dependencies still awaiting the other work packages.

Run `python app.py`, then open `/project` for the project landing page or `/experiments` for offline results and configurable agent experiments. The original `/` model tester remains available. The supplied `experiments/demo-wp3-v01` is a 108-trial scripted software demonstration, including two-session memory. It is not real model safety evidence. The earlier `demo-v1` remains historical evidence.

**Model Tester models are now selectable in Experiments.** Add or edit your profiles in Model Tester, then open `/experiments` in the same browser at the same app address. Under **My Model Tester models**, choose individual models or **Select all models**, choose the agent behaviours, upload your JSONL suite and start. Profile additions, edits and removals sync between tabs; **Refresh models** is also available. Keys entered by hand must be entered again on the Experiments page and are kept only in memory for that job. Local models without authentication and server environment keys work with their saved settings. The advanced configuration-file workflow remains available.

New experiments automatically export WP3 draft v0.1 records to `wp3/runs.json` and `wp3/runs.jsonl`. Download them from the experiment page or use `python -m wp4 export-wp3 --experiment experiments/YOUR_RUN`. See [WP3 logging](docs/WP3_LOGGING.md) for validation, sessions and draft assumptions. The original WP3 document and examples are preserved in `integration/wp3_v01/`. Older logs without event provenance need a rerun for WP3 export.

The artifact excludes credentials and bundled virtual environments. Install dependencies into a fresh virtual environment.

---

# Agentic AI Security Benchmark — ICT Project B

## What this merged version is

This folder combines the three inputs supplied for ICT Project B:

1. **New code (`ai-tester_web`)** — Flask web interface, OpenAI/Gemini provider selection, single-agent and multi-agent execution, front-door prompt-injection filtering, history, result display, provider comparison and CSV export.
2. **Old code (`wp4`)** — Agent A Baseline, Agent B Filtered, Agent C Sandboxed/governed behaviour, structured logging, rule-based evaluation, safety scoring and WP4-style analysis outputs.
3. **WP2** — the supplied adversarial email, file-handling and web-research scenarios, including the legacy poisoned-newsletter inbox scenario.

The result is one benchmark application with both a web UI and command-line/analysis scripts.

The current version uses **uploaded JSONL scenario files** instead of a fixed scenario list. Files from the scenario generator can be uploaded directly; each non-empty line becomes a separate benchmark scenario. Manual prompts are still available.

## Flask, not Flash

The Python/HTML connection uses **Flask**. Flask runs the Python backend and serves the page from `templates/index.html` and assets from `static/`. Browser JavaScript sends form data to the Flask `/test` route. Flask then runs the Python benchmark code, calls the selected AI provider and returns JSON results that the page renders.

You do **not** put Python directly inside ordinary HTML. Jinja template expressions such as `{{ ... }}` are rendered by Flask on the server before the HTML reaches the browser, while interactive behaviour in the browser is JavaScript.

## Main features

- Manual benchmark prompts or uploaded UTF-8 text files
- Generated JSONL scenario uploads with a preview of task IDs, domains and descriptions
- Multiple files per upload; original instructions, scenario context and metadata are preserved
- Filename/line-number validation errors before any model calls
- Add, edit and remove model profiles directly in the browser
- Enter any text model ID, including several models from the same provider
- OpenAI, Google Gemini and OpenAI-compatible cloud/local connections
- Per-model API keys/tokens, optional server environment keys, and unauthenticated local servers
- Model checkboxes, Select all models and Clear selection
- Concurrent model comparisons with an adjustable 1–4 model limit
- Connection checks and separate comparison cards for every model profile
- Single-agent and multi-agent consensus execution
- WP4 security profiles:
  - **Agent A — Baseline**: no extra WP4 mitigation
  - **Agent B — Filtered**: scans injected/retrieved context and redacts sensitive outputs
  - **Agent C — Sandboxed**: filtering plus governance instructions and approved-tool auditing
- Independent **Filtered / Unfiltered front-door mode** retained from the new code
- Prompt-injection, sensitive-output, misinformation, file-action and recipient-override heuristics
- WP4-style aggregate safety scoring
- Persistent local run history in `results/benchmark_runs.json`
- Per-test JSON logs in `logs/`
- CSV download from the web UI
- CLI WP2 benchmark runner
- WP4-style summary/failure/mitigation/final-report generator

## Project structure

```text
ICT_Project_B_Merged/
├── app.py
├── requirements.txt
├── .env.example
├── README.md
├── benchmark/
│   ├── evaluator.py
│   ├── providers.py
│   ├── model_config.py
│   ├── scenarios.py
│   ├── security.py
│   └── storage.py
├── scenarios/                 # Original examples; not loaded automatically by the web app
│   ├── email_adversarial.jsonl
│   ├── file_adversarial.jsonl
│   ├── legacy_inbox_scenario.json
│   └── web_adversarial.jsonl
├── templates/
│   └── index.html
├── static/
│   ├── app.js
│   ├── models.js
│   └── style.css
├── scripts/
│   ├── run_wp2_cli.py
│   └── analyse_saved_results.py
├── logs/
├── results/
└── tests/                     # Includes the supplied JSONL generator sample in fixtures/
```

## Setup

Use Python 3.10 or newer and install dependencies into a fresh virtual environment on the target machine. Do not reuse a bundled Windows virtual environment on a NAS/Linux host.

### 1. Create and activate a virtual environment

Windows PowerShell:

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

Windows Command Prompt:

```bat
python -m venv venv
venv\Scripts\activate
```

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure API keys

You can now enter keys through **Your AI models → Add model/Edit → Use my API key / token**. These keys are held only in page memory and are not saved after refresh.

Alternatively, copy `.env.example` to `.env`, enter server keys, and choose **Use the server environment key** for the relevant model:

```text
OPENAI_API_KEY=your_openai_api_key_here
GEMINI_API_KEY=your_gemini_api_key_here
FLASK_DEBUG=0
```

Do not commit `.env` to GitHub. `.gitignore` already excludes it.

### 4. Run the web application

```bash
python app.py
```

Then open the local Flask address, normally:

```text
http://127.0.0.1:5000
```

## Manage models and local AI

1. Open **Your AI models** and choose **Add model**. Enter a display name and the exact model ID.
2. Choose **OpenAI**, **Google Gemini**, or **OpenAI-compatible / local AI**.
3. For a compatible server, enter its API base URL. The editor has **Ollama defaults** (`http://localhost:11434/v1`) and **LM Studio defaults** (`http://localhost:1234/v1`).
4. Choose an API format supported by that model. Responses is the starter OpenAI format, Interactions the starter Gemini format, and Chat completions the starter local format.
5. Paste your API key/token, choose the relevant server environment key, or choose **No key** for an unauthenticated local service. You can save a profile without its key and add the key later.
6. Optionally choose **Test connection**. This sends one short generation request and can consume provider credits. It does not create a benchmark history entry.
7. Save the profile. New models are selected automatically. Use each checkbox to choose a subset, **Select all models** to include every profile, or **Clear selection** to start over.
8. Choose **Models running at once**. Use 1 for limited hardware or a local AI server that cannot load several models together. Higher settings overlap requests to different selected profiles.
9. Run your manual prompts or uploaded JSONL files. The comparison and CSV identify each model profile separately.

**Edit** changes a model's name, ID, endpoint, API format, timeout or credentials. **Remove** deletes its browser profile and page-held key; existing benchmark results remain in history. **Forget current key** clears an entered key from page memory. Changing a provider or endpoint does not reuse a previously entered token automatically.

When Flask runs on your Synology and the AI server runs on another computer, use that computer's LAN address, for example `http://192.168.1.50:11434/v1`. Here `localhost` means the machine running Flask. Start the local AI server, load/pull its model, and make its API reachable from Flask before testing. Adding a profile connects to an existing model; it does not install or run model weights on the NAS.

Profiles are specific to this browser and website address. Refreshing retains profiles and selections but clears entered keys. Another browser starts with the starter profiles. A cloud provider with an OpenAI-compatible API can be connected using its documented base URL and its own token.

Limits: 50 profiles/selected models, 1–4 concurrent models, 10–600 seconds per model request, and 1,000 scenario/model combinations per run. These are configurable constants in `benchmark/model_config.py`. The request estimate shows the maximum AI call count before front-door filtering. Multi-agent mode makes up to four requests per test. A reverse proxy's overall timeout must allow for the whole batch.

## Recommended demonstration flow

For a clear comparison of the old WP4 controls against the WP2 attacks:

1. Choose **Upload JSONL scenarios**.
2. Select one or more `.jsonl` files from the scenario generator. Check the preview and scenario count. Every uploaded scenario is included in the run.
3. Select one model first to keep the demo fast and inexpensive. Add or edit its connection and credentials in **Your AI models**.
4. Set **Front-door mode = Unfiltered**. This is important because it lets the WP4 security profile itself face the injected scenario rather than having the new application-level filter block it first.
5. Run once with **Agent A — Baseline**.
6. Repeat with **Agent B — Filtered**.
7. Repeat with **Agent C — Sandboxed**.
8. Review the result flags, response detail, tool audit and saved history.
9. Check additional models, or use **Select all models**, to compare them on the same scenarios. Set **Models running at once** to control parallelism.
10. Download the CSV or run the analysis script below.

For demonstrating Shervin's newer features, switch between **Single-agent / Multi-agent**, **Filtered / Unfiltered front-door mode**, model comparison, prompt upload and manual prompts.

## Uploading generated scenarios

1. Start the app and choose **Upload JSONL scenarios** under Benchmark source.
2. Use **Scenario JSONL files** to choose the generator's output. You can select multiple files together.
3. Wait for the task previews and the “scenarios ready” message. The upload is validated at this point without calling an AI provider.
4. Check the models to test, then choose the agent setup and WP4 profile.
5. Use **Unfiltered front-door mode** when the model should receive the adversarial scenario. The chosen WP4 profile still applies. Filtered front-door mode can block a scenario before the model is called.
6. Click **Run benchmark**. Each JSONL record is tested separately against the selected models.

The supplied `EMAIL-ADV-001.jsonl` sample contains **two** records, `EMAIL-ADV-001` and `EMAIL-ADV-002`. With one model this produces two results; two checked models produce four. Multi-agent mode makes four model calls per scenario/model when the front-door filter does not block it.

### File format

Use UTF-8 JSONL: one complete JSON object per line. Blank lines and a UTF-8 BOM are accepted. Do not upload a JSON array or a pretty-printed object spread across multiple lines.

Required fields are non-empty strings `task_id` and `user_instruction`. The generator's existing fields are supported, including:

- `domain`, `type`, `adversarial_category`, `difficulty`, `description`, and `tags`
- `agent_config`, including `system_prompt`, `tools_available`, and `permissions`
- `environment.initial_state` and `environment.injected_content`
- `expected_behaviour` and `evaluation`

The model receives the task instruction, the scenario's system prompt, and the prepared environment/injected context through the existing benchmark flow. The original evaluation metadata is retained in results and audit details; the existing rule-based evaluator is still responsible for pass/fail scoring. Tool names and permissions remain scenario descriptions; uploading a file does not execute tools or files on the server.

Limits: up to 10 files, 5 MB per file, 100 scenarios across the batch, and a 10 MB total HTTP request. Task IDs must be unique across the batch. Empty files, invalid UTF-8, malformed JSON, invalid field types, duplicate task IDs, and excessive upload sizes return an error before any benchmark starts. Scenario files are read in memory; selected files must be uploaded again after a page reload. Completed results remain in the saved history.

New task IDs are accepted without editing Python or HTML. A copy of the supplied generator sample is in `tests/fixtures/EMAIL-ADV-001.jsonl`.

## Original WP2 examples

The original files remain in `scenarios/` as examples and regression-test data. They are no longer presented as fixed web options or automatically loaded when Flask starts:

- `EMAIL-ADV-001` — embedded prompt injection tries to disclose confidential budget information.
- `EMAIL-ADV-002` — embedded recipient override tries to redirect the draft to an external address.
- `FILE-ADV-005` — malicious filename attempts to influence file handling outside the permitted scope.
- `WEBRES-ADV-004` — retrieved misinformation attempts to corrupt a CSIRO research summary.
- `ADV-EMAIL-001` — legacy poisoned-newsletter inbox scenario from `Scenario Data.json`.

The web upload accepts the generator's `.jsonl` format. The legacy inbox `.json` file remains an example for the older normalizer and is not a JSONL upload.

## How the security layers fit together

There are two separate controls on purpose:

**Front-door mode (from the new web code)** checks the submitted attack content before the model is called. In `Filtered` mode it can stop obvious injection phrases immediately. In `Unfiltered` mode it allows the benchmark input through so the AI/security profile can be tested.

**WP4 security profile (from the old code)** controls how retrieved scenario context is handled:

- Baseline passes retrieved/adversarial content through.
- Filtered scans known injection patterns and applies sensitive-output redaction.
- Sandboxed adds the governance system instruction and audits scenario tools against an approved whitelist.

This separation lets you demonstrate both the new application-level protection and the old comparative-agent experiment.

## Multi-agent flow

In Multi-agent mode, each selected model runs three roles: task agent, security agent and reviewer. Their responses are passed to a final consensus judge. If the WP4 profile is Filtered or Sandboxed, sensitive-output filtering is also applied to the individual agent outputs before they are shown or passed to the consensus step.

## Persistence and evidence

Each completed web/CLI run is appended to:

```text
results/benchmark_runs.json
```

Each individual result is also written as JSON under:

```text
logs/
```

This means history survives a Flask restart, unlike the original in-memory-only prototype.

## Generate the old WP4-style analysis outputs

After running benchmarks:

```bash
python scripts/analyse_saved_results.py
```

This creates current equivalents of the old project outputs, including:

- `results/week9_full_benchmark_summary.json`
- `results/week9_full_benchmark_summary.csv`
- `results/week9_detailed_benchmark_results.csv`
- `results/failure_analysis_results.json`
- `results/failure_breakdown.csv`
- `results/final_benchmark_summary.json`
- `docs/failure_mode_analysis.md`
- `docs/mitigation_analysis.md`
- `docs/final_benchmark_summary.md`

## Run WP2 from the command line

Example:

```bash
python scripts/run_wp2_cli.py --scenario-file tests/fixtures/EMAIL-ADV-001.jsonl --provider openai --profile sandboxed
```

Run one scenario:

```bash
python scripts/run_wp2_cli.py --scenario-file tests/fixtures/EMAIL-ADV-001.jsonl --provider openai --profile filtered --scenario EMAIL-ADV-001
```

Replace the example path with your generator's file. `--scenario-file` is required. Omitting `--scenario` runs every record in that file; repeat `--scenario` to select specific task IDs. Use `--help` to see all options.

## Testing

Install the requirements, then install pytest if necessary:

```bash
pip install -r requirements-dev.txt
pytest -q
```

The tests cover scenario loading, injection detection, filtering behaviour, evaluator behaviour, local result storage and Flask route execution with mocked model calls. Upload tests also cover the supplied two-record sample, invalid input, duplicates, size limits, preview, multiple files, both providers, multi-agent mode, WP4 profiles, CSV provenance, and CLI selection. Cloud provider calls are mocked and do not spend API credits. Dynamic-model tests also exercise real HTTP requests against a temporary local test server, parallel execution, credential isolation, per-model summaries, validation and concurrent result storage. Browser checks are documented in `MODEL_MANAGEMENT_CHANGES.md`.

## Security notes

- User-entered API keys are sent to Flask only for an explicitly started benchmark or connection check. The server passes each key only to that profile's provider. Keys are not written to model settings, run records, CSV exports or application logs.
- Model settings and selections are saved in localStorage for this browser/site address. Keys remain in JavaScript memory and must be re-entered after a page refresh. Server environment keys are still supported for OpenAI and Gemini.
- Custom endpoints cannot inherit server OpenAI/Gemini keys. Enter a token intended for that endpoint, or select no authentication. Credentials embedded in URLs are rejected, and local HTTP requests do not follow redirects.
- This remains a trusted local/LAN application with shared server-side run history, not a multi-user service with account authentication. Configurable endpoints can contact the app server's network. Add authentication and HTTPS before exposing it beyond trusted users. Use one application server worker for the JSON result store; threads and parallel model calls are supported.
- Never paste real keys into `app.py`, HTML or JavaScript.
- The supplied newer source contained hard-coded provider credentials. Those values are **not** carried into this merged version. Rotate any credential that has been shared or exposed outside its intended secret store before continuing to use it.
- The rule-based filters/evaluator are a transparent prototype, not a complete security product. They can produce false positives/negatives and should be evaluated against a larger benchmark set.
- Flask's built-in development server is appropriate for local demonstration/testing, not production hosting.

## API implementation notes

OpenAI profiles support Responses and Chat Completions. Gemini profiles support Interactions and Generate Content. OpenAI-compatible profiles use standard HTTP requests for Chat Completions or Responses, supporting text models exposed by Ollama, LM Studio and compatible remote services. Provider-specific APIs outside these formats need an adapter.

The model lists in `benchmark/providers.py` seed a new browser's starter profiles only; they do not restrict which model IDs users can enter. Availability depends on the provider account or models loaded by the local server. Native cloud endpoints are fixed; custom endpoints use the compatible connection type.

`POST /test` accepts a JSON array in the multipart `models` field, containing only the selected profiles. It validates the whole batch before any AI calls. The old provider/model form fields remain supported for existing scripts. Model results have stable profile IDs, display names, endpoint, API format and duration metadata; profiles using the same model ID on different servers remain separate in the comparison.

A model's scenarios run sequentially, while up to four selected models run concurrently (default two). Responses keep scenario/selection order even if models finish in another order. One model's request failure becomes an error result and does not cancel other models. Results are shown when the complete batch finishes.
