import base64
import logging
import os
import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import requests

from core.config import (
    AI_MAX_COMPLETION_TOKENS,
    GEMINI_KEY,
    GEMINI_MODEL,
    GROQ_KEY,
    GROQ_MODEL,
    HF_TOKEN,
)

logger = logging.getLogger("vision.providers")

_health_lock = threading.Lock()
_provider_health: Dict[str, dict] = {}
_COOLDOWN_SECONDS = 60.0


@dataclass(frozen=True)
class ProviderResult:
    text: str
    provider: str
    fallback_used: bool = False
    fallback_reason: str = ""


def _is_valid_secret(val: Optional[str]) -> bool:
    if not val:
        return False
    s = str(val).strip()
    return bool(s) and not s.lower().startswith(("your_", "replace", "<"))


def get_configured_providers() -> Dict[str, bool]:
    return {
        "groq": _is_valid_secret(GROQ_KEY or os.getenv("GROQ_API_KEY")),
        "gemini": _is_valid_secret(GEMINI_KEY or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")),
        "huggingface": _is_valid_secret(HF_TOKEN or os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")),
    }


def record_provider_success(provider: str) -> None:
    with _health_lock:
        _provider_health[provider] = {
            "healthy": True,
            "last_error": None,
            "cooldown_until": 0.0,
            "updated_at": time.time(),
        }


def record_provider_failure(provider: str, reason: str, cooldown: float = _COOLDOWN_SECONDS) -> None:
    with _health_lock:
        _provider_health[provider] = {
            "healthy": False,
            "last_error": str(reason)[:200],
            "cooldown_until": time.time() + max(0.0, cooldown),
            "updated_at": time.time(),
        }


def is_provider_in_cooldown(provider: str) -> bool:
    with _health_lock:
        entry = _provider_health.get(provider)
        if not entry:
            return False
        return time.time() < entry.get("cooldown_until", 0.0)


def get_provider_health_summary() -> dict:
    configured = get_configured_providers()
    with _health_lock:
        snapshot = {k: dict(v) for k, v in _provider_health.items()}
    summary = {}
    now = time.time()
    for name, is_cfg in configured.items():
        state = snapshot.get(name, {})
        in_cooldown = now < state.get("cooldown_until", 0.0)
        summary[name] = {
            "configured": is_cfg,
            "healthy": is_cfg and not in_cooldown and state.get("healthy", True),
            "in_cooldown": in_cooldown,
            "last_error": state.get("last_error"),
        }
    return summary


def classify_exception(exc: Exception) -> Tuple[str, bool]:
    """Return (category, should_fallback) without exposing secrets."""
    status = getattr(exc, "status_code", None)
    resp = getattr(exc, "response", None)
    if status is None and resp is not None:
        status = getattr(resp, "status_code", None)
    msg = str(exc).lower()

    if status in (401, 403) or "invalid_api_key" in msg or "unauthorized" in msg:
        return "auth_error", True  # Try a different provider if configured; never retry same
    if status == 402 or "insufficient_quota" in msg or "billing" in msg or "credit" in msg:
        return "quota_error", True
    if status == 429 or "rate limit" in msg or "ratelimit" in msg:
        return "rate_limit", True
    if status in (500, 502, 503, 504) or isinstance(exc, (requests.exceptions.Timeout, requests.exceptions.ConnectionError, TimeoutError)):
        return "transient", True
    if "timeout" in msg or "connection" in msg:
        return "transient", True
    if status == 404 or "model_not_found" in msg or "not found" in msg:
        return "model_error", True
    return "error", True


def _call_gemini_messages(messages: List[dict], image_attachments: Optional[List[str]] = None, max_tokens: Optional[int] = None) -> str:
    api_key = GEMINI_KEY or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not _is_valid_secret(api_key):
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key.strip())
    system_parts = []
    contents = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role == "system":
            if isinstance(content, str) and content.strip():
                system_parts.append(content.strip())
        elif isinstance(content, str):
            contents.append(content)
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    contents.append(part.get("text", ""))

    part_list: list = ["\n\n".join(contents) if contents else "Hello"]
    for data_url in (image_attachments or []):
        if isinstance(data_url, str) and data_url.startswith("data:") and "," in data_url:
            header, b64_data = data_url.split(",", 1)
            mime = header[5:].split(";", 1)[0] or "image/jpeg"
            raw_bytes = base64.b64decode(b64_data)
            part_list.append(types.Part.from_bytes(data=raw_bytes, mime_type=mime))

    config = types.GenerateContentConfig(
        system_instruction="\n\n".join(system_parts) if system_parts else None,
        max_output_tokens=max_tokens or AI_MAX_COMPLETION_TOKENS,
        temperature=0.7,
    )
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=part_list,
        config=config,
    )
    return (getattr(response, "text", None) or "").strip()


def _call_hf_chat(messages: List[dict], max_tokens: Optional[int] = None) -> str:
    token = HF_TOKEN or os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
    if not _is_valid_secret(token):
        raise RuntimeError("HF_TOKEN is not configured.")
    flat_messages = []
    for msg in messages:
        content = msg.get("content", "")
        if isinstance(content, list):
            text_only = " ".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
            flat_messages.append({"role": msg.get("role", "user"), "content": text_only})
        else:
            flat_messages.append({"role": msg.get("role", "user"), "content": str(content)})

    model_id = os.getenv("HF_CHAT_MODEL", "Qwen/Qwen2.5-7B-Instruct")
    resp = requests.post(
        "https://router.huggingface.co/v1/chat/completions",
        headers={"Authorization": f"Bearer {token.strip()}", "Content-Type": "application/json"},
        json={
            "model": model_id,
            "messages": flat_messages,
            "max_tokens": max_tokens or 1024,
            "temperature": 0.7,
        },
        timeout=45,
    )
    if resp.status_code != 200:
        err = RuntimeError(f"Hugging Face chat HTTP {resp.status_code}")
        err.status_code = resp.status_code  # type: ignore[attr-defined]
        raise err
    data = resp.json()
    return (data["choices"][0]["message"].get("content") or "").strip()


def stream_gemini_messages(messages: List[dict], image_attachments: Optional[List[str]] = None, max_tokens: Optional[int] = None):
    api_key = GEMINI_KEY or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not _is_valid_secret(api_key):
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key.strip())
    system_parts = []
    contents = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role == "system":
            if isinstance(content, str) and content.strip():
                system_parts.append(content.strip())
        elif isinstance(content, str):
            contents.append(content)
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    contents.append(part.get("text", ""))

    part_list: list = ["\n\n".join(contents) if contents else "Hello"]
    for data_url in (image_attachments or []):
        if isinstance(data_url, str) and data_url.startswith("data:") and "," in data_url:
            header, b64_data = data_url.split(",", 1)
            mime = header[5:].split(";", 1)[0] or "image/jpeg"
            raw_bytes = base64.b64decode(b64_data)
            part_list.append(types.Part.from_bytes(data=raw_bytes, mime_type=mime))

    config = types.GenerateContentConfig(
        system_instruction="\n\n".join(system_parts) if system_parts else None,
        max_output_tokens=max_tokens or AI_MAX_COMPLETION_TOKENS,
        temperature=0.7,
    )
    for chunk in client.models.generate_content_stream(
        model=GEMINI_MODEL,
        contents=part_list,
        config=config,
    ):
        text = getattr(chunk, "text", None)
        if text:
            yield text


def select_provider_order(primary: str, requires_vision: bool = False, available_overrides: Optional[Dict[str, bool]] = None) -> List[str]:
    configured = get_configured_providers()
    if available_overrides:
        configured.update({k: bool(v) for k, v in available_overrides.items()})
    if requires_vision:
        candidates = ["gemini"]
    else:
        candidates = [primary] + [p for p in ("groq", "gemini", "huggingface") if p != primary]

    ordered = [p for p in candidates if configured.get(p) and not is_provider_in_cooldown(p)]
    if not ordered:
        ordered = [p for p in candidates if configured.get(p)]
    return ordered


def execute_with_fallback(
    primary: str,
    messages: List[dict],
    callers: dict,
    image_attachments: Optional[List[str]] = None,
    max_tokens: Optional[int] = None,
    available_overrides: Optional[Dict[str, bool]] = None,
) -> ProviderResult:
    """Execute a text or vision request across compatible configured providers."""
    requires_vision = bool(image_attachments)
    order = select_provider_order(primary, requires_vision=requires_vision, available_overrides=available_overrides)
    if not order:
        raise RuntimeError("No compatible AI provider is configured for this request.")

    first_error = None
    first_reason = ""
    for idx, provider in enumerate(order):
        try:
            if provider == "gemini":
                text = _call_gemini_messages(messages, image_attachments=image_attachments, max_tokens=max_tokens)
            elif provider == "huggingface":
                if requires_vision:
                    continue
                text = _call_hf_chat(messages, max_tokens=max_tokens)
            else:
                fn = callers.get(provider)
                if fn is None:
                    continue
                text = fn(messages, max_tokens=max_tokens)
            if text:
                record_provider_success(provider)
                fallback_used = (provider != primary)
                return ProviderResult(
                    text=text,
                    provider=provider,
                    fallback_used=fallback_used,
                    fallback_reason=first_reason if fallback_used else "",
                )
            raise RuntimeError(f"{provider} returned an empty response.")
        except Exception as exc:
            category, should_fallback = classify_exception(exc)
            cooldown = 300.0 if category in ("auth_error", "quota_error") else _COOLDOWN_SECONDS
            record_provider_failure(provider, f"{category}: {type(exc).__name__}", cooldown=cooldown)
            logger.warning("Provider %s failed (%s: %s)", provider, category, type(exc).__name__)
            if first_error is None:
                first_error = exc
                first_reason = category
            if not should_fallback or idx == len(order) - 1:
                break

    raise first_error or RuntimeError("All compatible AI providers failed.")
