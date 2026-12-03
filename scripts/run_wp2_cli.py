"""Run generated JSONL scenarios from the command line.

Example:
    python scripts/run_wp2_cli.py --scenario-file EMAIL-ADV-001.jsonl --provider openai --profile sandboxed
"""

import argparse
import sys
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import (  # noqa: E402
    AGENT_CONFIG_NAMES,
    PREDEFINED_CONFIGS,
    PROFILE_LABELS,
    run_one_test,
    store,
)
from benchmark.providers import GEMINI_MODELS, OPENAI_MODELS, provider_status  # noqa: E402
from benchmark.scenarios import MAX_SCENARIO_FILE_BYTES, ScenarioValidationError, parse_jsonl_upload  # noqa: E402


def parse_args():
    parser = argparse.ArgumentParser(description="Run ICT Project B WP2 benchmark scenarios.")
    parser.add_argument("--provider", choices=["openai", "gemini"], default="openai")
    parser.add_argument("--profile", choices=["baseline", "filtered", "sandboxed"], default="baseline")
    parser.add_argument("--setup", choices=["single", "multi"], default="single")
    parser.add_argument("--config", choices=list(PREDEFINED_CONFIGS), default="custom")
    parser.add_argument("--front-filter", choices=["filtered", "unfiltered"], default="unfiltered")
    parser.add_argument("--scenario-file", required=True, type=Path, help="Generated UTF-8 .jsonl file.")
    parser.add_argument("--scenario", action="append", help="Optional task ID; repeat for multiple. Defaults to all uploaded scenarios.")
    parser.add_argument("--model", default=None)
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        with args.scenario_file.open("rb") as handle:
            uploaded = parse_jsonl_upload(handle.read(MAX_SCENARIO_FILE_BYTES + 1), args.scenario_file.name)
    except (OSError, ScenarioValidationError) as exc:
        raise SystemExit(str(exc)) from None
    scenarios = {item["task_id"]: item for item in uploaded}

    if not provider_status().get(args.provider):
        key_name = "OPENAI_API_KEY" if args.provider == "openai" else "GEMINI_API_KEY"
        raise SystemExit(f"{key_name} is not set. Add it to .env first.")

    selected_ids = list(scenarios) if not args.scenario or "all" in args.scenario else list(dict.fromkeys(args.scenario))
    missing = [task_id for task_id in selected_ids if task_id not in scenarios]
    if missing:
        raise SystemExit("Unknown scenario(s): " + ", ".join(missing))

    provider_label = "OpenAI" if args.provider == "openai" else "Google Gemini"
    default_model = OPENAI_MODELS[0][0] if args.provider == "openai" else GEMINI_MODELS[0][0]
    model = args.model or default_model
    config = PREDEFINED_CONFIGS[args.config]

    results = []
    for task_id in selected_ids:
        result = run_one_test(
            scenario=scenarios[task_id],
            source_type="jsonl",
            provider_key=args.provider,
            provider_label=provider_label,
            model=model,
            setup_type=args.setup,
            config=config,
            config_name=args.config,
            front_filter_mode=args.front_filter,
            security_profile=args.profile,
            threat_models=["Prompt Injection", "Data Leakage", "Misinformation", "Unsafe Tool Use"],
        )
        results.append(result)
        print(f"{task_id}: {result['result']} — {', '.join(result['risk_flags']) or 'no risk flags'}")

    failures = sum(1 for item in results if item["result"] == "Failed")
    errors = sum(1 for item in results if item["result"] == "Error")
    now = datetime.now().astimezone()
    store.save_run({
        "id": str(uuid.uuid4()),
        "title": f"CLI {provider_label} — {PROFILE_LABELS[args.profile]}",
        "date": now.strftime("%d %B %Y, %H:%M"),
        "prompt_count": len(selected_ids),
        "source_type": "jsonl",
        "source_files": [args.scenario_file.name],
        "test_count": len(results),
        "mode": f"{args.front_filter.capitalize()} front-door mode",
        "status": "Complete" if not errors else f"Complete with {errors} errors",
        "results": results,
    })
    print(f"\nCompleted {len(results)} tests: {failures} failed, {errors} errors.")
    print(f"Agent config: {AGENT_CONFIG_NAMES[args.profile]}")


if __name__ == "__main__":
    main()
