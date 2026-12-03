"""Validate per-run model connections. Credentials are never persisted here."""

import ipaddress
import os
import re
from urllib.parse import urlsplit, urlunsplit

MAX_MODELS = 50
MAX_CONCURRENT_MODELS = 4
MAX_TESTS_PER_RUN = 1000
PROVIDER_LABELS = {
    "openai": "OpenAI",
    "gemini": "Google Gemini",
    "compatible": "OpenAI-compatible",
}
API_MODES = {
    "openai": {"responses", "chat"},
    "gemini": {"interactions", "generate_content"},
    "compatible": {"chat", "responses"},
}
DEFAULT_API_MODES = {"openai": "responses", "gemini": "interactions", "compatible": "chat"}
KEY_VARIABLES = {"openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY"}


class ModelValidationError(ValueError):
    pass


def clean_text(value, field, maximum, required=True):
    if not isinstance(value, str):
        raise ModelValidationError(f"{field} must be text.")
    value = value.strip()
    if (required and not value) or len(value) > maximum:
        raise ModelValidationError(f"{field} must contain {'1' if required else '0'}–{maximum} characters.")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ModelValidationError(f"{field} cannot contain control characters.")
    return value


def validate_base_url(value):
    value = clean_text(value, "Base URL", 2048)
    try:
        parsed = urlsplit(value)
        port = parsed.port
        host = parsed.hostname
    except ValueError:
        raise ModelValidationError("Enter a valid HTTP or HTTPS base URL.") from None
    if parsed.scheme not in {"http", "https"} or not host or "\\" in value:
        raise ModelValidationError("Base URL must start with http:// or https:// and include a host.")
    if parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment:
        raise ModelValidationError("Use the API key field for tokens; the base URL cannot contain credentials, a query or a fragment.")
    if port == 0:
        raise ModelValidationError("Base URL must use a valid server port.")
    # Localhost and private LAN addresses are intentionally supported.
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address and (address.is_link_local or address.is_multicast or address.is_unspecified):
        raise ModelValidationError("Use the AI server's reachable host or LAN address.")
    if host.lower() in {"metadata.google.internal", "metadata.goog"}:
        raise ModelValidationError("Use an AI server address.")
    path = parsed.path.rstrip("/")
    if path.endswith(("/chat/completions", "/responses", "/api/chat", "/api/generate")):
        raise ModelValidationError("Enter the API base URL, such as http://localhost:11434/v1, without the request endpoint.")
    return urlunsplit((parsed.scheme, parsed.netloc, path, "", ""))


def validate_model_configs(items, require_credentials=True):
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_MODELS:
        raise ModelValidationError(f"Select between 1 and {MAX_MODELS} models.")
    validated = []
    seen_ids = set()
    for item in items:
        if not isinstance(item, dict):
            raise ModelValidationError("Each model must be an object.")
        identifier = clean_text(item.get("id", ""), "Model profile ID", 100)
        if not re.fullmatch(r"[A-Za-z0-9_-]+", identifier) or identifier in seen_ids:
            raise ModelValidationError("Model profile IDs must be unique and use letters, numbers, hyphens or underscores.")
        seen_ids.add(identifier)
        provider = item.get("provider")
        if not isinstance(provider, str) or provider not in PROVIDER_LABELS:
            raise ModelValidationError("Choose OpenAI, Google Gemini or an OpenAI-compatible connection.")
        name = clean_text(item.get("name", ""), "Display name", 100)
        model = clean_text(item.get("model", ""), "Model ID", 200)
        api_mode = item.get("api_mode", DEFAULT_API_MODES[provider])
        if not isinstance(api_mode, str) or api_mode not in API_MODES[provider]:
            raise ModelValidationError("The selected API format is not supported by this connection type.")
        base_url = clean_text(item.get("base_url", ""), "Base URL", 2048, required=False)
        if provider == "compatible":
            base_url = validate_base_url(base_url)
        elif base_url:
            raise ModelValidationError("Use OpenAI-compatible for a custom endpoint.")
        key_source = item.get("key_source", "user")
        if key_source not in ("user", "environment", "none"):
            raise ModelValidationError("Invalid API key source.")
        if provider == "compatible" and key_source == "environment":
            raise ModelValidationError("Custom endpoints cannot use the server's cloud API keys.")
        if provider != "compatible" and key_source == "none":
            raise ModelValidationError("Cloud connections require your API key or the server's key.")
        api_key = clean_text(item.get("api_key", ""), "API key", 4096, required=False)
        if key_source == "environment":
            api_key = os.getenv(KEY_VARIABLES[provider], "").strip()
        elif key_source == "none":
            api_key = ""
        if require_credentials and key_source != "none" and not api_key:
            raise ModelValidationError(f"An API key is required for model profile {len(validated) + 1}. Edit its credentials first.")
        timeout = item.get("timeout", 180)
        if isinstance(timeout, bool) or not isinstance(timeout, int) or not 10 <= timeout <= 600:
            raise ModelValidationError("Request timeout must be a whole number between 10 and 600 seconds.")
        validated.append({
            "id": identifier, "name": name, "provider": provider,
            "model": model, "base_url": base_url, "api_mode": api_mode,
            "key_source": key_source, "api_key": api_key, "timeout": timeout,
        })
    return validated


def public_model_config(config):
    """Only these non-secret fields may appear in results and saved history."""
    return {field: config[field] for field in ("id", "name", "provider", "model", "base_url", "api_mode")}


def validate_concurrency(value):
    try:
        workers = int(value)
    except (ValueError, TypeError):
        raise ModelValidationError("Choose a valid number of concurrent models.") from None
    if not 1 <= workers <= MAX_CONCURRENT_MODELS:
        raise ModelValidationError(f"Run between 1 and {MAX_CONCURRENT_MODELS} models concurrently.")
    return workers

