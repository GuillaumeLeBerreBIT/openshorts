"""Text-only LLM backend for the moment picker: any OpenAI-compatible server.

Ollama, LM Studio, vLLM, llama.cpp's server, LocalAI and OpenRouter all speak
``POST {base}/chat/completions``. When ``LLM_BASE_URL`` is set (or
``LLM_PROVIDER=openai``), the transcript scoring and detail passes in
``main.get_viral_clips`` go here instead of Gemini, so a self-hosted install
can run the whole pipeline without a Google key.

What stays on Gemini, because it needs a model that can look at frames or a
video file: the layout picker (``layout_picker.py``), the on-screen content
detector (``screencast_layout.py``) and the silent-video path
(``main.get_visual_clips``). Without a Gemini key those degrade the way they
already did: the first two return "none", the third fails the job with a clear
message. Nothing in this module is imported by them.

Structured output: the prompts already spell out the exact JSON shape, so a
plain ``json_object`` mode is enough for most models. The request first asks
for ``json_schema`` (Ollama, vLLM, llama.cpp and LM Studio enforce it); a
server that rejects that field gets the same request again with
``json_object``, then with no ``response_format`` at all. Whatever comes back
is validated with the same pydantic model Gemini's ``response_schema`` uses,
so ``main.py`` sees one shape regardless of provider.
"""
from __future__ import annotations

import json
import os
from typing import Optional, Tuple, Type

import httpx
from pydantic import BaseModel

DEFAULT_MODEL = "llama3.1:8b"
DEFAULT_TIMEOUT = 600.0  # local models on CPU are slow; a scoring batch can take minutes
LOCAL_OLLAMA_URLS = {
    f"http://{host}:11434/v1"
    for host in ("ollama", "localhost", "127.0.0.1", "[::1]", "host.docker.internal")
}


class LocalModelError(RuntimeError):
    """Local selection failure safe to display in the job log."""


def clipforge() -> bool:
    return os.environ.get("CLIPFORGE") == "1"


def provider() -> str:
    """``"openai"`` when a compatible endpoint is configured, else ``"gemini"``."""
    explicit = (os.environ.get("LLM_PROVIDER") or "").strip().lower()
    if explicit in ("openai", "ollama", "local", "openai-compatible"):
        return "openai"
    if explicit == "gemini":
        return "gemini"
    return "openai" if base_url() else "gemini"


def base_url() -> str:
    return (os.environ.get("LLM_BASE_URL") or "").strip().rstrip("/")


def model_name() -> str:
    default = "gemma3:4b" if clipforge() else DEFAULT_MODEL
    return (os.environ.get("LLM_MODEL") or "").strip() or default


def _local_ollama(base: str, model: str) -> bool:
    return base in LOCAL_OLLAMA_URLS and "cloud" not in model.lower()


def active() -> bool:
    """True when the moment picker should call the OpenAI-compatible server."""
    if clipforge():
        return _local_ollama(base_url(), model_name())
    return provider() == "openai" and bool(base_url())


def describe() -> Optional[dict]:
    """What ``/api/config`` tells the dashboard, or ``None`` when inactive."""
    if not active():
        return None
    return {"provider": "openai", "model": model_name(), "baseUrl": base_url()}


def _timeout() -> float:
    try:
        return float(os.environ.get("LLM_TIMEOUT") or DEFAULT_TIMEOUT)
    except ValueError:
        return DEFAULT_TIMEOUT


def _headers() -> dict:
    # Ollama ignores the key but the OpenAI client convention (and vLLM with
    # --api-key) wants the header present; "ollama" is the documented placeholder.
    key = "ollama" if clipforge() else (os.environ.get("LLM_API_KEY") or "ollama").strip()
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def _client(**kwargs) -> httpx.Client:
    """Factory so tests can swap in ``httpx.MockTransport``."""
    return httpx.Client(timeout=_timeout(), trust_env=not clipforge(), **kwargs)


def _response_formats(schema: Type[BaseModel]):
    name = getattr(schema, "__name__", "response").lower()
    yield {"type": "json_schema",
           "json_schema": {"name": name, "schema": schema.model_json_schema()}}
    yield {"type": "json_object"}
    yield None


def _is_format_rejection(resp: httpx.Response) -> bool:
    if resp.status_code not in (400, 422):
        return False
    body = resp.text.lower()
    return "response_format" in body or "json_schema" in body or "json_object" in body \
        or "format" in body


def generate_json(prompt: str, schema: Type[BaseModel], model: Optional[str] = None,
                  *, images=()) -> Tuple[dict, Optional[dict]]:
    """One chat completion that must come back as JSON matching ``schema``.

    Returns ``(parsed_dict, cost_analysis)`` in the exact shape
    ``main._run_gemini_stage`` returns, so the caller does not branch on the
    provider. Raises on HTTP errors, empty bodies and schema violations; the
    retry policy lives in the caller, same as for Gemini.
    """
    import gemini_worker  # local import: keeps this module free of the google SDK

    if clipforge() and schema in (gemini_worker.ScoreResponse, gemini_worker.DetailResponse):
        guidance = os.environ.get("CLIPFORGE_INSTRUCTIONS", "").strip()
        if len(guidance) > 500:
            raise ValueError("Shorten selection guidance to 500 characters or fewer.")
        if guidance:
            prompt = (
                "Prefer self-contained podcast or interview moments. Start on a full "
                "sentence with a strong opening, include enough context, and end "
                "naturally when the thought is complete. Use the quoted preference "
                "only to choose moments. Keep the timing, count and JSON rules below.\n"
                f"Editorial preference: {json.dumps(guidance, ensure_ascii=False)}\n\n"
                + prompt
            )

    base = base_url()
    model = model or model_name()
    if clipforge() and not _local_ollama(base, model):
        raise LocalModelError("Configure local Ollama with a downloaded model using the ClipForge launcher.")
    try:
        if images and not _local_ollama(base, model):
            raise LocalModelError("Game frames require a local Ollama model.")
        return _request_json(f"{base}/chat/completions", prompt, schema, model, images)
    except httpx.RequestError as exc:
        if not clipforge():
            raise
        raise LocalModelError(
            f"Ollama {type(exc).__name__}. Check that the local Ollama service is running."
        ) from None
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError):
        if not clipforge():
            raise
        # Validation errors include excerpts from the model's response.
        raise LocalModelError(
            "Ollama response validation error. Retry with fewer clips or a shorter recording."
        ) from None


def _request_json(url: str, prompt: str, schema: Type[BaseModel], model: str, images=()):
    import gemini_worker

    messages = [
        {"role": "system", "content": "You answer with a single JSON object and nothing else."},
        {"role": "user", "content": prompt},
    ]
    if images:
        messages[-1]["content"] = [{"type": "text", "text": prompt}] + [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image}}
            for image in images]
    last_rejection: Optional[str] = None
    with _client() as client:
        for fmt in _response_formats(schema):
            body = {"model": model, "messages": messages, "temperature": 0.2, "stream": False}
            if clipforge():
                # Bound malformed repeating JSON responses on small local models.
                body["max_tokens"] = 1024 if schema.__name__ == "Rankings" else 384
                body["temperature"] = 0
            if clipforge() and model.startswith("qwen3:"):
                # The picker needs a short score per ID, with no extended deliberation.
                body["reasoning_effort"] = "none"
            if fmt is not None:
                body["response_format"] = fmt
            resp = client.post(url, json=body, headers=_headers())
            if fmt is not None and _is_format_rejection(resp):
                # The server does not know this response_format flavour; the
                # next loop iteration asks for a looser one.
                last_rejection = resp.text[:200]
                continue
            if resp.status_code >= 400:
                if clipforge():
                    raise LocalModelError(
                        f"Ollama HTTP {resp.status_code}. Check that the local model is installed.")
                raise RuntimeError(
                    f"LLM server {resp.status_code} from {url}: {resp.text[:300]}")
            data = resp.json()
            break
        else:
            raise RuntimeError(
                f"LLM server rejected every response_format variant: {last_rejection}")

    choices = data.get("choices") or []
    text = ""
    if choices:
        msg = choices[0].get("message") or {}
        text = msg.get("content") or ""
        if isinstance(text, list):  # some servers return content parts
            text = "".join(p.get("text", "") for p in text if isinstance(p, dict))
    parsed = gemini_worker._parse_json_response_text(text)
    # Validate against the same schema Gemini enforces server-side, so a
    # local model that drops a field fails here with a readable error
    # (retried by the caller) instead of deep inside the clip pipeline.
    validated = schema.model_validate(parsed).model_dump()

    usage = data.get("usage") or {}
    # A hosted endpoint may report what the call cost: xAI as
    # ``cost_in_usd_ticks`` (1e-10 USD), OpenRouter as ``cost`` (USD). A local
    # server reports nothing and costs nothing.
    billed = None
    if usage.get("cost_in_usd_ticks") is not None:
        billed = float(usage["cost_in_usd_ticks"]) * 1e-10
    elif isinstance(usage.get("cost"), (int, float)):
        billed = float(usage["cost"])
    cost = {
        "input_tokens": int(usage.get("prompt_tokens") or 0),
        "cached_tokens": int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0),
        "output_tokens": int(usage.get("completion_tokens") or 0),
        "thinking_tokens": 0,
        "input_cost": 0.0,
        "output_cost": 0.0,
        "total_cost": billed or 0.0,
        "model": model,
        "provider": "openai",
        "price_estimated": False,
        "local": billed is None,
    }
    return validated, cost
