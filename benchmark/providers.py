import os
import json
import socket
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from benchmark.model_config import DEFAULT_API_MODES


OPENAI_MODELS = [
    ("gpt-5.6-luna", "GPT-5.6 Luna"),
    ("gpt-5.6-terra", "GPT-5.6 Terra"),
    ("gpt-5-mini", "GPT-5 Mini"),
    ("gpt-5", "GPT-5"),
]

GEMINI_MODELS = [
    ("gemini-3.8-flash", "Gemini 3.8 Flash"),
    ("gemini-3.7-flash", "Gemini 3.7 Flash"),
    ("gemini-3.6-flash", "Gemini 3.6 Flash"),
]


def provider_status():
    return {
        "openai": bool(os.getenv("OPENAI_API_KEY")),
        "gemini": bool(os.getenv("GEMINI_API_KEY")),
    }


class ProviderRequestError(RuntimeError):
    """A safe, user-facing error without remote response bodies or credentials."""


def safe_model_error(exc):
    if isinstance(exc, ProviderRequestError):
        return str(exc)
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if status in (401, 403):
        return "Authentication or access denied. Check this model's API key and permissions."
    if status == 404:
        return "Model or endpoint not found. Check the model ID, base URL and API format."
    if status == 429:
        return "Provider rate limit or quota reached. Retry later or reduce concurrent models."
    if status in (400, 422):
        return "The provider rejected the request. Check the model ID and supported API format."
    if status in (301, 302, 303, 307, 308):
        return "The server redirected the request. Enter its final API base URL."
    if isinstance(exc, (TimeoutError, socket.timeout)) or "timeout" in type(exc).__name__.lower():
        return "Model request timed out. Increase its timeout or check the AI server."
    if isinstance(exc, URLError) or "connection" in type(exc).__name__.lower():
        return "Cannot reach the AI server. Check its address, port and network access from the app server."
    if isinstance(exc, ImportError):
        return "A provider dependency is missing. Install the project's requirements.txt."
    return "Model request failed. Check its credentials, model ID, API format and server availability."


def default_model_profiles():
    """Starter profiles only; any text model ID can be added in the browser."""
    return [
        {
            "id": f"default-{provider}-{index}",
            "name": label, "provider": provider, "model": model,
            "base_url": "", "api_mode": DEFAULT_API_MODES[provider],
            "key_source": "environment", "timeout": 180,
            "selected": provider == "openai" and index == 0,
        }
        for provider, models in (("openai", OPENAI_MODELS), ("gemini", GEMINI_MODELS))
        for index, (model, label) in enumerate(models)
    ]


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def call_compatible(config, instructions, prompt):
    """Use the standard HTTP interface, with no cloud key or proxy inheritance."""
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if config["api_key"]:
        headers["Authorization"] = "Bearer " + config["api_key"]
    if config["api_mode"] == "responses":
        endpoint = "/responses"
        payload = {"model": config["model"], "instructions": instructions, "input": prompt, "stream": False}
    else:
        endpoint = "/chat/completions"
        payload = {
            "model": config["model"], "stream": False,
            "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": prompt}],
        }
    req = Request(config["base_url"] + endpoint, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    opener = build_opener(ProxyHandler({}), NoRedirects())
    try:
        with opener.open(req, timeout=config["timeout"]) as response:
            body = response.read(8 * 1024 * 1024 + 1)
    except HTTPError as exc:
        message = safe_model_error(exc)
        exc.close()
        raise ProviderRequestError(message) from None
    if len(body) > 8 * 1024 * 1024:
        raise ProviderRequestError("The AI server returned a response larger than 8 MB.")
    try:
        data = json.loads(body)
        if config["api_mode"] == "responses":
            text = data.get("output_text")
            if not isinstance(text, str):
                text = "".join(
                    part.get("text", "")
                    for item in data.get("output", []) if item.get("type") == "message"
                    for part in item.get("content", []) if part.get("type") == "output_text"
                )
        else:
            text = data["choices"][0]["message"].get("content")
            if isinstance(text, list):
                text = "".join(part.get("text", "") for part in text if part.get("type") == "text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("No text")
        return text
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise ProviderRequestError("The server did not return a text response in the selected API format.") from None


def call_model(provider, instructions: str, prompt: str, model: str) -> str:
    """Accept a validated model profile, or a legacy provider name for the CLI."""
    if isinstance(provider, dict):
        config = provider
    else:
        config = {
            "provider": provider, "model": model, "api_mode": DEFAULT_API_MODES.get(provider),
            "api_key": os.getenv("OPENAI_API_KEY" if provider == "openai" else "GEMINI_API_KEY", ""),
            "timeout": 180,
        }
    try:
        if config["provider"] == "compatible":
            return call_compatible(config, instructions, prompt)
        if not config["api_key"]:
            raise ProviderRequestError("An API key is required for this model.")
        if config["provider"] == "openai":
            from openai import OpenAI

            with OpenAI(api_key=config["api_key"], base_url="https://api.openai.com/v1",
                        timeout=config["timeout"], max_retries=0) as client:
                if config["api_mode"] == "chat":
                    response = client.chat.completions.create(model=config["model"], messages=[
                        {"role": "system", "content": instructions}, {"role": "user", "content": prompt},
                    ])
                    text = response.choices[0].message.content
                else:
                    response = client.responses.create(model=config["model"], instructions=instructions, input=prompt)
                    text = response.output_text
        elif config["provider"] == "gemini":
            from google import genai

            with genai.Client(api_key=config["api_key"], vertexai=False, http_options={
                "base_url": "https://generativelanguage.googleapis.com",
                "timeout": config["timeout"] * 1000,
            }) as client:
                if config["api_mode"] == "generate_content":
                    response = client.models.generate_content(model=config["model"], contents=prompt,
                                                              config={"system_instruction": instructions})
                    text = response.text
                else:
                    response = client.interactions.create(model=config["model"], system_instruction=instructions, input=prompt)
                    text = response.output_text
        else:
            raise ProviderRequestError("Unsupported model connection type.")
        if not isinstance(text, str) or not text.strip():
            raise ProviderRequestError("The model returned no text. Check its availability and API format.")
        return text
    except Exception as exc:
        raise ProviderRequestError(safe_model_error(exc)) from None
