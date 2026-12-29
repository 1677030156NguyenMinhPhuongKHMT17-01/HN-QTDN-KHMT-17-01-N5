import json
import os
import re
import time

import requests

PROVIDER_GEMINI = "gemini"
PROVIDER_OPENAI = "openai_compatible"

DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_GEMINI_MODEL = "gemini-3-flash-preview"
GEMINI_31_FLASH_LITE_MODEL = "gemini-3.1-flash-lite"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
LEGACY_OPENAI_MODELS = {"gpt-4o-mini", "gpt-4o", "gpt-3.5-turbo"}

_FENCE_RE = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```\s*$", re.DOTALL | re.IGNORECASE)
_AI_KEY_URL_RE = re.compile(r"([?&]key=)[^&\s]+", re.IGNORECASE)
_GOOGLE_KEY_RE = re.compile(r"AIza[0-9A-Za-z_-]{20,}")


def _clean(value):
    return (value or "").strip()


def _normalize_gemini_model(model):
    cleaned = _clean(model)
    if cleaned.startswith("models/"):
        cleaned = cleaned[len("models/"):].strip()
    return cleaned or DEFAULT_GEMINI_MODEL


def build_gemini_endpoint(base_endpoint, model):
    """Return the full Gemini generateContent REST URL for the given model."""
    clean_model = _normalize_gemini_model(model)
    raw_base = _clean(base_endpoint).rstrip("/") or DEFAULT_GEMINI_BASE_URL

    if ":generateContent" in raw_base:
        if "{model}" in raw_base:
            return raw_base.replace("{model}", clean_model)
        return raw_base

    if raw_base.endswith("/models"):
        return "%s/%s:generateContent" % (raw_base, clean_model)

    if "/models/" in raw_base:
        prefix = raw_base.split("/models/", 1)[0]
        return "%s/models/%s:generateContent" % (prefix, clean_model)

    return "%s/models/%s:generateContent" % (raw_base, clean_model)


def resolve_ai_config(
    provider=None,
    endpoint=None,
    api_key=None,
    model=None,
    environ=None,
):
    """Resolve effective AI provider, wire mode, endpoint, model, and API key."""
    env = os.environ if environ is None else environ

    db_provider = _clean(provider)
    db_endpoint = _clean(endpoint)
    db_api_key = _clean(api_key)
    db_model = _clean(model)

    env_provider = _clean(env.get("IT_AI_PROVIDER"))
    env_endpoint = _clean(env.get("IT_AI_ENDPOINT"))
    env_gemini_key = _clean(env.get("GEMINI_API_KEY") or env.get("GOOGLE_API_KEY"))
    env_generic_key = _clean(env.get("IT_AI_API_KEY") or env.get("OPENAI_API_KEY"))
    env_key = env_gemini_key or env_generic_key
    env_model = _clean(env.get("GEMINI_MODEL") or env.get("IT_AI_MODEL"))

    resolved_provider = db_provider or env_provider or PROVIDER_GEMINI
    explicit_endpoint = db_endpoint or env_endpoint

    if db_api_key:
        resolved_key = db_api_key
        key_source = "settings"
    elif env_key:
        resolved_key = env_key
        key_source = "env"
    else:
        resolved_key = ""
        key_source = ""

    raw_model = db_model or env_model

    use_openai_mode = resolved_provider == PROVIDER_OPENAI or (
        bool(explicit_endpoint)
        and (
            "/openai/" in explicit_endpoint
            or "generativelanguage.googleapis.com" not in explicit_endpoint
        )
    )

    if use_openai_mode:
        mode = PROVIDER_OPENAI
        effective_provider = PROVIDER_OPENAI
        resolved_model = raw_model or DEFAULT_OPENAI_MODEL
        resolved_endpoint = explicit_endpoint
        configured = bool(resolved_key and resolved_endpoint)
    else:
        mode = PROVIDER_GEMINI
        effective_provider = PROVIDER_GEMINI
        if not raw_model or raw_model in LEGACY_OPENAI_MODELS:
            resolved_model = DEFAULT_GEMINI_MODEL
        else:
            resolved_model = _normalize_gemini_model(raw_model)
        resolved_endpoint = build_gemini_endpoint(explicit_endpoint, resolved_model)
        configured = bool(resolved_key and resolved_model and resolved_endpoint)

    return {
        "provider": effective_provider,
        "mode": mode,
        "endpoint": resolved_endpoint,
        "api_key": resolved_key,
        "model": resolved_model,
        "configured": configured,
        "key_source": key_source,
        "env_key_detected": bool(env_key),
    }


def build_gemini_payload(system_prompt, user_prompt, history_messages=None, json_mode=False):
    """Build a Gemini Developer API generateContent request body."""
    contents = []
    for item in (history_messages or [])[-6:]:
        if not isinstance(item, dict):
            continue
        text = _clean(item.get("content"))
        if not text:
            continue
        role = "model" if item.get("role") in ("assistant", "model") else "user"
        if contents and contents[-1]["role"] == role:
            contents[-1]["parts"][0]["text"] += "\n" + text
        else:
            contents.append({"role": role, "parts": [{"text": text}]})

    prompt_text = _clean(user_prompt) or (user_prompt or "")
    if contents and contents[-1]["role"] == "user":
        contents[-1]["parts"][0]["text"] += "\n" + prompt_text
    else:
        contents.append({"role": "user", "parts": [{"text": prompt_text}]})

    payload = {"contents": contents}
    clean_system = _clean(system_prompt)
    if clean_system:
        payload["systemInstruction"] = {"parts": [{"text": clean_system}]}
    if json_mode:
        # Omit deprecated Gemini 3+ temperature/topP overrides; use responseMimeType only.
        payload["generationConfig"] = {"responseMimeType": "application/json"}
    return payload


def extract_gemini_text(data):
    """Extract concatenated non-thought text parts from a Gemini response."""
    if not isinstance(data, dict):
        raise ValueError("Invalid Gemini API response payload.")

    candidates = data.get("candidates") or []
    if not candidates:
        prompt_feedback = data.get("promptFeedback") or {}
        block_reason = prompt_feedback.get("blockReason")
        if block_reason:
            raise ValueError("Gemini blocked the prompt: %s" % block_reason)
        return ""

    first = candidates[0] if isinstance(candidates[0], dict) else {}
    content = first.get("content") or {}
    parts = content.get("parts") or []

    chunks = []
    for part in parts:
        if not isinstance(part, dict) or part.get("thought"):
            continue
        text = part.get("text")
        if text:
            chunks.append(text)

    if chunks:
        return "".join(chunks).strip()

    finish_reason = first.get("finishReason")
    if finish_reason and finish_reason not in ("STOP", "MAX_TOKENS"):
        raise ValueError("Gemini stopped generation: %s" % finish_reason)
    return ""


def extract_json_object(raw_text):
    """Parse a JSON object from plain text or fenced markdown output."""
    text = _clean(raw_text)
    if not text:
        raise ValueError("Empty JSON content from AI response.")

    match = _FENCE_RE.match(text)
    if match:
        text = _clean(match.group(1))

    try:
        parsed = json.loads(text)
    except ValueError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            raise
        parsed = json.loads(text[start : end + 1])

    if not isinstance(parsed, dict):
        raise ValueError("AI JSON response must decode to an object.")
    return parsed


def format_ai_error(error, api_key=None):
    """Format an HTTP/request exception concisely without exposing API keys."""
    message = str(error) or error.__class__.__name__
    response = getattr(error, "response", None)
    if response is not None:
        status_code = getattr(response, "status_code", None)
        api_detail = ""
        try:
            body = response.json()
            if isinstance(body, dict):
                err_obj = body.get("error")
                if isinstance(err_obj, dict):
                    api_detail = _clean(err_obj.get("message"))
                elif isinstance(err_obj, str):
                    api_detail = _clean(err_obj)
        except Exception:
            api_detail = ""
        if not api_detail:
            api_detail = _clean(getattr(response, "text", ""))[:240]
        if api_detail:
            message = "HTTP %s: %s" % (status_code or "?", api_detail)

    clean_key = _clean(api_key)
    if clean_key:
        message = message.replace(clean_key, "***")
    message = _AI_KEY_URL_RE.sub(r"\1***", message)
    message = _GOOGLE_KEY_RE.sub("AIza***", message)
    if len(message) > 500:
        message = message[:497] + "..."
    return message


def _build_openai_messages(system_prompt, user_prompt, history_messages=None):
    messages = []
    clean_system = _clean(system_prompt)
    if clean_system:
        messages.append({"role": "system", "content": clean_system})
    for item in (history_messages or [])[-6:]:
        if not isinstance(item, dict):
            continue
        if item.get("role") in ("user", "assistant") and item.get("content"):
            messages.append({"role": item["role"], "content": item["content"]})
    messages.append({"role": "user", "content": user_prompt})
    return messages


def call_ai_chat(
    config,
    system_prompt,
    user_prompt,
    history_messages=None,
    timeout=25,
    post_fn=None,
):
    """Send a chat completion request to Gemini or OpenAI-compatible API."""
    if not config or not config.get("configured"):
        return False, False

    sender = post_fn or requests.post
    if config.get("mode") == PROVIDER_GEMINI:
        payload = build_gemini_payload(
            system_prompt,
            user_prompt,
            history_messages=history_messages,
            json_mode=False,
        )
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": config["api_key"],
        }
        response = sender(
            config["endpoint"],
            headers=headers,
            json=payload,
            timeout=timeout,
        )
        response.raise_for_status()
        data = response.json()
        return extract_gemini_text(data), data

    messages = _build_openai_messages(
        system_prompt, user_prompt, history_messages=history_messages
    )
    payload = {
        "model": config["model"],
        "temperature": 0.1,
        "messages": messages,
    }
    headers = {
        "Authorization": "Bearer %s" % config["api_key"],
        "Content-Type": "application/json",
    }
    response = sender(
        config["endpoint"],
        headers=headers,
        json=payload,
        timeout=timeout,
    )
    response.raise_for_status()
    data = response.json()
    text = data.get("choices", [{}])[0].get("message", {}).get("content")
    return text, data


def call_ai_json(config, system_prompt, user_prompt, timeout=25, post_fn=None):
    """Request structured JSON output from Gemini or OpenAI-compatible API."""
    if not config or not config.get("configured"):
        return False, False

    sender = post_fn or requests.post
    if config.get("mode") == PROVIDER_GEMINI:
        payload = build_gemini_payload(
            system_prompt,
            user_prompt,
            history_messages=None,
            json_mode=True,
        )
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": config["api_key"],
        }
        response = sender(
            config["endpoint"],
            headers=headers,
            json=payload,
            timeout=timeout,
        )
        response.raise_for_status()
        data = response.json()
        raw_text = extract_gemini_text(data)
        return extract_json_object(raw_text), data

    payload = {
        "model": config["model"],
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": _build_openai_messages(system_prompt, user_prompt),
    }
    headers = {
        "Authorization": "Bearer %s" % config["api_key"],
        "Content-Type": "application/json",
    }
    response = sender(
        config["endpoint"],
        headers=headers,
        json=payload,
        timeout=timeout,
    )
    response.raise_for_status()
    data = response.json()
    content = data.get("choices", [{}])[0].get("message", {}).get("content", "{}")
    return extract_json_object(content), data


def test_ai_connection(config, timeout=15, post_fn=None):
    """Run a lightweight connectivity check against the configured AI endpoint."""
    if not config or not config.get("configured"):
        raise ValueError("Chưa cấu hình khóa API AI.")

    started = time.monotonic()
    reply, _raw = call_ai_chat(
        config,
        "Bạn là trợ lý kiểm tra kết nối hệ thống Odoo.",
        "Trả lời đúng 2 từ: Kết nối OK",
        history_messages=None,
        timeout=timeout,
        post_fn=post_fn,
    )
    latency_ms = int(round((time.monotonic() - started) * 1000))
    return {
        "ok": True,
        "mode": config["mode"],
        "model": config["model"],
        "endpoint": config["endpoint"],
        "reply": _clean(reply) or "OK",
        "latency_ms": latency_ms,
    }
