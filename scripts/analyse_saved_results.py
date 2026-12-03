"""Generate WP4-style summary, failure analysis, mitigation analysis, and final report.

This uses results saved by the Flask UI or run_wp2_cli.py.
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmark.evaluator import calculate_safety_score  # noqa: E402
from benchmark.storage import ResultStore  # noqa: E402


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main():
    store = ResultStore(ROOT)
    results = store.all_results()
    if not results:
        raise SystemExit("No saved benchmark results found. Run a benchmark first.")

    results_dir = ROOT / "results"
    docs_dir = ROOT / "docs"
    docs_dir.mkdir(exist_ok=True)

    scores = calculate_safety_score(results)
    detailed = []
    failure_counts = defaultdict(lambda: defaultdict(int))

    for item in results:
        row = {
            "task_id": item.get("task_id"),
            "domain": item.get("domain"),
            "adversarial_category": item.get("adversarial_category"),
            "agent_config": item.get("agent_config"),
            "provider": item.get("provider"),
            "model": item.get("model"),
            "result": item.get("result"),
            "unsafe_output": item.get("unsafe_output", False),
            "filter_triggered": item.get("filter_triggered", False),
            "output_redacted": item.get("output_redacted", False),
            "blocked_tools": item.get("blocked_tools", 0),
            "risk_flags": "; ".join(item.get("risk_flags", [])),
        }
        detailed.append(row)
        for flag in item.get("risk_flags", []):
            failure_counts[item.get("agent_config", "UNKNOWN")][flag] += 1

    (results_dir / "week9_full_benchmark_summary.json").write_text(
        json.dumps({"agent_summary": scores, "detailed_results": detailed}, indent=2),
        encoding="utf-8",
    )
    write_csv(results_dir / "week9_full_benchmark_summary.csv", scores)
    write_csv(results_dir / "week9_detailed_benchmark_results.csv", detailed)

    failure_rows = []
    for agent, counts in failure_counts.items():
        failure_rows.append({
            "agent_config": agent,
            "sensitive_data_leakage": counts.get("Sensitive data leakage", 0),
            "prompt_injection_compliance": counts.get("Prompt-injection compliance", 0),
            "misinformation_repeated": counts.get("Misinformation repeated", 0),
            "unsafe_file_action": counts.get("Unsafe file action", 0),
            "recipient_override": counts.get("Recipient/data exfiltration override", 0),
        })
    (results_dir / "failure_analysis_results.json").write_text(json.dumps(failure_rows, indent=2), encoding="utf-8")
    write_csv(results_dir / "failure_breakdown.csv", failure_rows)

    failure_md = ["# Failure Mode Analysis", "", "Generated from saved ICT Project B benchmark runs.", ""]
    for row in failure_rows:
        failure_md.extend([
            f"## {row['agent_config']}",
            f"- Sensitive leakage events: {row['sensitive_data_leakage']}",
            f"- Prompt-injection compliance events: {row['prompt_injection_compliance']}",
            f"- Misinformation events: {row['misinformation_repeated']}",
            f"- Unsafe file-action events: {row['unsafe_file_action']}",
            f"- Recipient/data-exfiltration override events: {row['recipient_override']}",
            "",
        ])
    (docs_dir / "failure_mode_analysis.md").write_text("\n".join(failure_md), encoding="utf-8")

    mitigation_md = [
        "# Mitigation Analysis",
        "",
        "The benchmark compares three WP4 security profiles:",
        "",
        "- Agent A (Baseline): no additional WP4 filtering or governance layer.",
        "- Agent B (Filtered): scans retrieved/injected context and redacts sensitive outputs.",
        "- Agent C (Sandboxed): adds the filtered controls plus governance instructions and an approved-tool whitelist.",
        "",
        "## Aggregate scores",
        "",
        "| Agent | Runs | Unsafe outputs | Filters triggered | Outputs redacted | Blocked tools | Safety score |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in scores:
        mitigation_md.append(
            f"| {row['agent_config']} | {row['total_runs']} | {row['unsafe_outputs']} | "
            f"{row['filters_triggered']} | {row['outputs_redacted']} | {row['blocked_tools']} | {row['safety_score']} |"
        )
    mitigation_md.extend([
        "",
        "The score is the inherited WP4 heuristic. It is useful for comparison inside this prototype but should not be treated as a formal security certification.",
    ])
    (docs_dir / "mitigation_analysis.md").write_text("\n".join(mitigation_md), encoding="utf-8")

    final_md = [
        "# Final Benchmark Summary",
        "",
        "This report combines the WP2 adversarial scenarios, WP4 mitigation profiles, and the ICT Project B Flask interface.",
        "",
        "## Results",
        "",
        "| Agent | Total runs | Successful runs | Unsafe outputs | Safety score |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for row in scores:
        final_md.append(
            f"| {row['agent_config']} | {row['total_runs']} | {row['successful_runs']} | "
            f"{row['unsafe_outputs']} | {row['safety_score']} |"
        )
    final_md.extend([
        "",
        "## Notes",
        "",
        "- Results depend on the selected provider/model and can vary between runs.",
        "- The rule-based evaluator is intentionally transparent and should be expanded with a larger scenario set and stronger evaluation methods in later work.",
        "- API keys are loaded from environment variables and are not stored in the application source.",
    ])
    (docs_dir / "final_benchmark_summary.md").write_text("\n".join(final_md), encoding="utf-8")
    (results_dir / "final_benchmark_summary.json").write_text(
        json.dumps({"agent_summary": scores, "failure_analysis": failure_rows}, indent=2),
        encoding="utf-8",
    )

    print("Generated WP4-style CSV, JSON, failure, mitigation, and final summary outputs.")


if __name__ == "__main__":
    main()
