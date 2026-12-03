import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path


class ResultStore:
    def __init__(self, root):
        self.root = Path(root)
        self.logs_dir = self.root / "logs"
        self.results_dir = self.root / "results"
        self.runs_file = self.results_dir / "benchmark_runs.json"
        self._lock = threading.RLock()
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.results_dir.mkdir(parents=True, exist_ok=True)

    def load_runs(self):
        if not self.runs_file.exists():
            return []
        try:
            return json.loads(self.runs_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []

    def save_run(self, run):
        with self._lock:
            runs = self.load_runs()
            runs.insert(0, run)
            temporary = self.results_dir / f".runs-{uuid.uuid4().hex}.tmp"
            try:
                temporary.write_text(json.dumps(runs, indent=2), encoding="utf-8")
                temporary.replace(self.runs_file)
            finally:
                temporary.unlink(missing_ok=True)

        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_tag = uuid.uuid4().hex[:12]
        for index, result in enumerate(run.get("results", []), start=1):
            task = re.sub(r"[^A-Za-z0-9_.-]", "-", str(result.get("task_id", "unknown")))[:100] or "unknown"
            profile = str(result.get("security_profile", "unknown"))
            path = self.logs_dir / f"{stamp}_{run_tag}_{index:03d}_{task}_{profile}.json"
            path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    def history(self, limit=20):
        items = []
        for run in self.load_runs()[:limit]:
            items.append({
                "id": run.get("id"),
                "title": run.get("title"),
                "date": run.get("date"),
                "prompt_count": run.get("prompt_count", 0),
                "test_count": run.get("test_count", 0),
                "mode": run.get("mode", ""),
                "status": run.get("status", "Complete"),
            })
        return items

    def all_results(self):
        results = []
        for run in reversed(self.load_runs()):
            results.extend(run.get("results", []))
        return results
