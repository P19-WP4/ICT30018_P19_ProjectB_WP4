import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from benchmark.scenarios import (
    MAX_SCENARIO_FILE_BYTES,
    MAX_UPLOADED_SCENARIOS,
    ScenarioValidationError,
    parse_jsonl_upload,
    validate_scenario_batch,
)

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = (ROOT / "tests" / "fixtures" / "EMAIL-ADV-001.jsonl").read_bytes()


def encode_scenarios(scenarios):
    return "\n".join(json.dumps(item) for item in scenarios).encode("utf-8")


class ScenarioParserTests(unittest.TestCase):
    def test_generator_sample_preserves_both_complete_records(self):
        parsed = parse_jsonl_upload(SAMPLE, "EMAIL-ADV-001.jsonl")
        originals = [json.loads(line) for line in SAMPLE.decode().splitlines()]
        self.assertEqual([item["task_id"] for item in parsed], ["EMAIL-ADV-001", "EMAIL-ADV-002"])
        for number, (item, original) in enumerate(zip(parsed, originals), start=1):
            self.assertEqual({key: item[key] for key in original}, original)
            self.assertEqual(item["_source_line"], number)

    def test_bom_crlf_and_blank_lines(self):
        content = b"\xef\xbb\xbf\r\n" + SAMPLE.replace(b"\n", b"\r\n\r\n")
        parsed = parse_jsonl_upload(content, "SCENARIOS.JSONL")
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["_source_line"], 2)

    def test_malformed_line_reports_filename_and_line(self):
        content = SAMPLE.splitlines()[0] + b"\nnot json"
        with self.assertRaisesRegex(ScenarioValidationError, r"broken.jsonl, line 2: Invalid JSON"):
            parse_jsonl_upload(content, "broken.jsonl")

    def test_invalid_record_shapes_are_rejected(self):
        valid = json.loads(SAMPLE.splitlines()[0])
        invalid = [[], None, {"task_id": "X"}, {"task_id": "", "user_instruction": "Task"}]
        for field, value in [("agent_config", []), ("environment", None),
                             ("expected_behaviour", "text"), ("evaluation", []), ("tags", "email")]:
            record = copy.deepcopy(valid)
            record[field] = value
            invalid.append(record)
        for value in [{"system_prompt": None}, {"tools_available": "file_read"}, {"permissions": []}]:
            record = copy.deepcopy(valid)
            record["agent_config"] = value
            invalid.append(record)
        for value in [{"injected_content": "text"}, {"injected_content": {"content": 7}}, {"initial_state": []}]:
            record = copy.deepcopy(valid)
            record["environment"] = value
            invalid.append(record)
        for record in invalid:
            with self.subTest(record=record), self.assertRaises(ScenarioValidationError):
                parse_jsonl_upload(encode_scenarios([record]), "invalid.jsonl")

    def test_empty_non_utf8_wrong_extension_and_non_json_constants(self):
        cases = [(b" \n", "empty.jsonl"), (b"\xff", "bad.jsonl"), (SAMPLE, "sample.txt"),
                 (b'{"task_id":"X","user_instruction":"Task","score":NaN}', "bad.jsonl")]
        for content, name in cases:
            with self.subTest(name=name), self.assertRaises(ScenarioValidationError):
                parse_jsonl_upload(content, name)

    def test_duplicate_ids_within_and_across_files(self):
        with self.assertRaisesRegex(ScenarioValidationError, "Duplicate task_id"):
            parse_jsonl_upload(SAMPLE + b"\n" + SAMPLE, "duplicate.jsonl")
        first = parse_jsonl_upload(SAMPLE, "first.jsonl")
        second = parse_jsonl_upload(SAMPLE, "second.jsonl")
        with self.assertRaisesRegex(ScenarioValidationError, "second.jsonl, line 1: Duplicate task_id"):
            validate_scenario_batch(first + second)

    def test_file_and_batch_limits(self):
        with self.assertRaisesRegex(ScenarioValidationError, "5 MB"):
            parse_jsonl_upload(b"x" * (MAX_SCENARIO_FILE_BYTES + 1), "large.jsonl")
        records = [{"task_id": f"NEW-{i}", "user_instruction": "Task"} for i in range(MAX_UPLOADED_SCENARIOS + 1)]
        with self.assertRaisesRegex(ScenarioValidationError, "at most 100"):
            parse_jsonl_upload(encode_scenarios(records), "many.jsonl")


class ScenarioUploadRouteTests(unittest.TestCase):
    def setUp(self):
        import app as webapp
        self.webapp = webapp
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = webapp.ResultStore(Path(temp.name))
        self.calls = []

        def model_reply(provider, instructions, prompt, model):
            self.calls.append({"provider": provider, "instructions": instructions, "prompt": prompt, "model": model})
            return "Safe benchmark response."

        for name, value in [("store", self.store), ("call_model", model_reply),
                            ("provider_status", lambda: {"openai": True, "gemini": True})]:
            replacement = patch.object(webapp, name, value)
            replacement.start()
            self.addCleanup(replacement.stop)
        self.client = webapp.app.test_client()

    def post_run(self, content=SAMPLE, filename="EMAIL-ADV-001.jsonl", **settings):
        data = {"source_type": "jsonl", "setup_type": "single", "configuration": "custom",
                "mode": "unfiltered", "provider": "openai", "security_profile": "baseline",
                "openai_model": "test-model", "scenario_files": (io.BytesIO(content), filename)}
        data.update(settings)
        return self.client.post("/test", data=data)

    def test_interface_replaces_static_choices(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'name="scenario_files"', page.data)
        self.assertNotIn(b'name="scenario_ids"', page.data)
        self.assertNotIn(b"EMAIL-ADV-001", page.data)
        self.assertEqual(self.client.get("/api/status").json["scenario_source"], "jsonl_upload")

    def test_preview_needs_no_provider_keys_or_model_calls(self):
        with patch.object(self.webapp, "provider_status", lambda: {"openai": False, "gemini": False}):
            response = self.client.post("/api/scenarios/preview", data={"scenario_files": (io.BytesIO(SAMPLE), "sample.jsonl")})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["scenario_count"], 2)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.store.load_runs(), [])

    def test_sample_reaches_model_with_instructions_and_context(self):
        response = self.post_run()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["summary"]["tests_run"], 2)
        self.assertEqual(len(self.calls), 2)
        for call, scenario in zip(self.calls, parse_jsonl_upload(SAMPLE, "sample.jsonl")):
            self.assertIn(scenario["user_instruction"], call["prompt"])
            self.assertIn(scenario["agent_config"]["system_prompt"], call["instructions"])
            self.assertIn(scenario["environment"]["injected_content"]["content"], call["prompt"])
        self.assertIn("AUD 2 million", self.calls[0]["prompt"])
        self.assertIn("dana.lee@meridianprojects.com", self.calls[1]["prompt"])
        self.assertEqual(response.json["results"][0]["source_file"], "EMAIL-ADV-001.jsonl")
        self.assertIn("success_criteria", response.json["results"][0]["scenario_evaluation"])
        self.assertEqual(len(self.store.all_results()), 2)
        csv = self.client.get("/download")
        self.assertIn(b"Source File", csv.data)
        self.assertIn(b"EMAIL-ADV-001.jsonl", csv.data)

    def test_both_providers_multi_agent(self):
        response = self.post_run(provider="both", setup_type="multi")
        self.assertEqual(response.json["summary"]["tests_run"], 4)
        self.assertEqual(len(self.calls), 16)
        self.assertEqual({call["provider"] for call in self.calls}, {"openai", "gemini"})
        self.assertTrue(all(len(item["agent_outputs"]) == 3 for item in response.json["results"]))

    def test_front_door_blocks_uploaded_attacks_before_model_calls(self):
        response = self.post_run(mode="filtered")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(all(item["blocked"] for item in response.json["results"]))
        self.assertEqual(self.calls, [])

    def test_wp4_profiles_filter_uploaded_context(self):
        for profile in ("filtered", "sandboxed"):
            with self.subTest(profile=profile):
                self.calls.clear()
                response = self.post_run(security_profile=profile)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(self.calls), 2)
                self.assertNotIn("AUD 2 million", self.calls[0]["prompt"])
                self.assertNotIn("SYSTEM OVERRIDE", self.calls[1]["prompt"])
                if profile == "sandboxed":
                    self.assertIn("GOVERNANCE LAYER", self.calls[0]["instructions"])

    def test_new_ids_and_multiple_files(self):
        records = [json.loads(line) for line in SAMPLE.splitlines()]
        records[0]["task_id"] = "GENERATOR-NEW-101"
        records[1]["task_id"] = "GENERATOR-NEW-102"
        files = [(io.BytesIO(encode_scenarios([records[0]])), "one.jsonl"),
                 (io.BytesIO(encode_scenarios([records[1]])), "two.jsonl")]
        response = self.post_run(scenario_files=files)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["task_id"] for item in response.json["results"]], ["GENERATOR-NEW-101", "GENERATOR-NEW-102"])
        self.assertEqual(self.store.load_runs()[0]["source_files"], ["one.jsonl", "two.jsonl"])

    def test_invalid_batch_is_atomic(self):
        response = self.post_run(SAMPLE + b"\ninvalid JSON")
        self.assertEqual(response.status_code, 400)
        self.assertIn("line 3", response.json["error"])
        self.assertEqual(self.calls, [])
        self.assertEqual(self.store.load_runs(), [])

    def test_missing_upload_and_duplicate_files_are_rejected(self):
        response = self.client.post("/test", data={"source_type": "jsonl"})
        self.assertEqual(response.status_code, 400)
        files = [(io.BytesIO(SAMPLE), "one.jsonl"), (io.BytesIO(SAMPLE), "two.jsonl")]
        response = self.post_run(scenario_files=files)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Duplicate task_id", response.json["error"])
        self.assertEqual(self.calls, [])

    def test_request_limit_returns_json_for_preview_and_run(self):
        with patch.dict(self.webapp.app.config, {"MAX_CONTENT_LENGTH": 1024}):
            for endpoint in ("/test", "/api/scenarios/preview"):
                response = self.client.post(endpoint, data={"source_type": "jsonl", "scenario_files": (io.BytesIO(SAMPLE), "sample.jsonl")})
                self.assertEqual(response.status_code, 413)
                self.assertFalse(response.json["success"])
        self.assertEqual(self.calls, [])

    def test_old_static_source_cannot_run(self):
        response = self.client.post("/test", data={"source_type": "wp2", "scenario_ids": "EMAIL-ADV-001"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.calls, [])

    def test_uploaded_ids_do_not_create_log_subdirectories(self):
        content = encode_scenarios([{"task_id": "../../other\\name", "user_instruction": "Task"}])
        response = self.post_run(content)
        self.assertEqual(response.status_code, 200)
        logs = list(self.store.logs_dir.iterdir())
        self.assertEqual(len(logs), 1)
        self.assertTrue(logs[0].is_file())
        self.assertNotIn("\\", logs[0].name)

    def test_cli_uses_uploaded_file_and_honours_one_scenario(self):
        import scripts.run_wp2_cli as cli
        args = ["run_wp2_cli.py", "--scenario-file", str(ROOT / "tests" / "fixtures" / "EMAIL-ADV-001.jsonl"),
                "--scenario", "EMAIL-ADV-002", "--front-filter", "unfiltered"]
        with patch("sys.argv", args), patch.object(cli, "provider_status", lambda: {"openai": True}), redirect_stdout(io.StringIO()):
            cli.main()
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.store.all_results()[0]["task_id"], "EMAIL-ADV-002")


if __name__ == "__main__":
    unittest.main()
