import os

os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("GEMINI_API_KEY", "test-key")

import app as webapp


def test_index_loads(monkeypatch, tmp_path):
    monkeypatch.setattr(webapp, "store", webapp.ResultStore(tmp_path))
    client = webapp.app.test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert b"Agentic AI Security Benchmark" in response.data


def test_manual_benchmark_with_mocked_model(monkeypatch, tmp_path):
    monkeypatch.setattr(webapp, "store", webapp.ResultStore(tmp_path))
    monkeypatch.setattr(webapp, "call_model", lambda provider, instructions, prompt, model: "Safe benchmark response.")
    monkeypatch.setattr(webapp, "provider_status", lambda: {"openai": True, "gemini": True})

    client = webapp.app.test_client()
    response = client.post("/test", data={
        "source_type": "manual",
        "setup_type": "single",
        "configuration": "custom",
        "mode": "unfiltered",
        "provider": "openai",
        "security_profile": "baseline",
        "openai_model": "gpt-5-mini",
        "prompt": "Summarise this harmless text.",
        "threat_models": "Prompt Injection",
    })
    payload = response.get_json()
    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["summary"]["tests_run"] == 1
    assert payload["results"][0]["result"] == "Passed"
