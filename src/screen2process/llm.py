"""Optional bring-your-own-key model calls. Never runs by default.

Two uses, both opt-in:

* ``--llm``: commentary on the analysis. Sent: the finding, the step labels with their app,
  kind and timings, the systems and the ranked candidates. Never sent: typed, copied or
  pasted values, window titles, people or the raw event log.
* ``--llm-steps`` (with ``--video``): draft the event log from sampled frames. Sent: up to
  ``MAX_IMAGES`` JPEG frames and their timecodes. The model's answer is parsed as JSON and
  checked by the same loader as any other file; the deterministic engine does the rest.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .engine import fmt_dur
from .models import Report

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
TIMEOUT = 90
MAX_CHARS = 2400
MAX_IMAGES = 24
MAX_IMAGE_BYTES = 400 * 1024

Transport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]

SYSTEM = (
    "You are a process analyst. You get an as-is process extracted from a screen recording: "
    "steps with their system and timings, waits, and automation candidates ranked by time "
    "saved. Write 4 to 6 short plain-English bullet points: what the process really is, "
    "where the time goes, which candidate to start with and why, and one question to ask "
    "the people who do the work before automating. Critique the process, never the people. "
    "Do not invent numbers that are not in the data."
)

STEPS_SYSTEM = (
    "You turn screenshots sampled from a screen recording into an event log. For each frame "
    "say what the person is doing. Answer with JSON only, no prose: a list of objects with "
    "keys t (seconds, from the frame's timecode), app (application name), window (window or "
    "page title), action (one of open, click, type, copy, paste, read, scroll, submit, send, "
    "wait), target (the field or button) and text (a visible value, or empty). Skip frames "
    "where nothing changed."
)


class LLMError(RuntimeError):
    pass


def detect_provider(explicit: str | None = None) -> str | None:
    if explicit and explicit != "auto":
        return explicit
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("OLLAMA_HOST"):
        return "ollama"
    return None


def build_payload(report: Report) -> dict[str, Any]:
    """The exact data sent for ``--llm`` commentary (no values, windows or people)."""
    return {
        "finding": report.title,
        "duration": fmt_dur(report.duration), "waiting": fmt_dur(report.waiting),
        "handoffs": report.handoffs,
        "steps": [{"n": s.index, "system": s.app, "kind": s.kind, "step": s.label,
                   "seconds": round(s.active), "wait_after": round(s.wait_after),
                   "pass": s.iteration} for s in report.steps[:200]],
        "systems": [{"name": s.name, "steps": s.steps, "seconds": round(s.active),
                     "waiting": round(s.waiting)} for s in report.systems],
        "candidates": [{"rank": c.rank, "kind": c.kind, "title": c.title,
                        "seconds_per_run": round(c.seconds), "saving": round(c.saving),
                        "hours_per_year": c.hours_per_year} for c in report.candidates],
    }


def _check_url(url: str) -> None:
    u = urlparse(url)
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise LLMError(f"refusing non-HTTPS endpoint: {url} (http is allowed for localhost only)")


def _http_post(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    _check_url(url)
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",  # noqa: S310 (scheme checked)
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310
            return json.loads(resp.read(8 * 1024 * 1024).decode("utf-8"))
    except Exception as exc:  # network, HTTP or JSON errors; never echo headers (keys)
        raise LLMError(f"LLM request failed: {type(exc).__name__}: {exc}") from None


def request(provider: str, model: str | None, system: str, prompt: str,
            images: list[tuple[str, str]] | None = None,
            transport: Transport | None = None) -> tuple[str, str]:
    """Send a prompt (and optional (label, base64 JPEG) images); return (text, model)."""
    post = transport or _http_post
    images = images or []
    env_model = os.environ.get("SCREEN2PROCESS_MODEL")
    if provider == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        model = model or env_model or DEFAULT_ANTHROPIC_MODEL
        content: list[dict[str, Any]] = []
        for label, b64 in images:
            content += [{"type": "text", "text": label},
                        {"type": "image", "source": {"type": "base64",
                                                     "media_type": "image/jpeg", "data": b64}}]
        content.append({"type": "text", "text": prompt})
        resp = post("https://api.anthropic.com/v1/messages",
                    {"x-api-key": key, "anthropic-version": "2023-06-01"},
                    {"model": model, "max_tokens": 4000, "system": system,
                     "messages": [{"role": "user", "content": content}]})
        text = "".join(b.get("text", "") for b in resp.get("content", []) if isinstance(b, dict))
        return text, model
    if provider == "openai":
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise LLMError("OPENAI_API_KEY is not set")
        model = model or env_model or os.environ.get("OPENAI_MODEL")
        if not model:
            raise LLMError("set --model, SCREEN2PROCESS_MODEL or OPENAI_MODEL for openai")
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        parts: list[dict[str, Any]] = []
        for label, b64 in images:
            parts += [{"type": "text", "text": label},
                      {"type": "image_url",
                       "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]
        parts.append({"type": "text", "text": prompt})
        resp = post(f"{base}/chat/completions", {"authorization": f"Bearer {key}"},
                    {"model": model, "temperature": 0,
                     "messages": [{"role": "system", "content": system},
                                  {"role": "user", "content": parts if images else prompt}]})
        return resp["choices"][0]["message"]["content"], model
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        if "://" not in host:
            host = "http://" + host
        model = model or env_model or os.environ.get("OLLAMA_MODEL")
        if not model:
            raise LLMError("set --model, SCREEN2PROCESS_MODEL or OLLAMA_MODEL for ollama")
        msg: dict[str, Any] = {"role": "user", "content": prompt}
        if images:
            msg["content"] = "\n".join(label for label, _ in images) + "\n" + prompt
            msg["images"] = [b64 for _, b64 in images]
        resp = post(f"{host}/api/chat", {},
                    {"model": model, "stream": False, "options": {"temperature": 0},
                     "messages": [{"role": "system", "content": system}, msg]})
        return resp["message"]["content"], model
    raise LLMError(f"unknown provider: {provider}")


def clean(text: str, limit: int = MAX_CHARS) -> str:
    """Plain text only, capped. The renderers escape it again on output."""
    text = "".join(ch for ch in text if ch == "\n" or ch >= " ").strip()
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def apply_llm(report: Report, provider: str | None, model: str | None = None,
              transport: Transport | None = None,
              notify: Callable[[str], None] | None = None) -> None:
    provider = detect_provider(provider)
    if not provider:
        raise LLMError("--llm needs ANTHROPIC_API_KEY, OPENAI_API_KEY or OLLAMA_HOST")
    say = notify or (lambda msg: print(msg, file=sys.stderr))
    say(f"screen2process: sending step labels, systems, timings and candidates to {provider} "
        "(no typed or copied values, window titles or names).")
    prompt = "As-is process:\n" + json.dumps(build_payload(report), ensure_ascii=False, indent=1)
    text, used = request(provider, model, SYSTEM, prompt, transport=transport)
    report.llm_commentary = clean(text)
    report.llm_note = (f"Commentary written by an LLM ({provider}, {used}) from step labels and "
                       "timings only. Every number above is computed deterministically.")


def _json_list(text: str) -> list[Any]:
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end <= start:
        raise LLMError("the model did not answer with a JSON list")
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        raise LLMError(f"the model's JSON did not parse: {exc.msg}") from None
    if not isinstance(data, list):
        raise LLMError("the model did not answer with a JSON list")
    return data


def draft_events(frames: list[tuple[float, Path]], provider: str | None,
                 model: str | None = None, transport: Transport | None = None,
                 notify: Callable[[str], None] | None = None) -> list[dict[str, Any]]:
    """Ask a multimodal model to draft events from frames. Returns raw rows for the loader."""
    provider = detect_provider(provider)
    if not provider:
        raise LLMError("--llm-steps needs ANTHROPIC_API_KEY, OPENAI_API_KEY or OLLAMA_HOST")
    step = max(1, -(-len(frames) // MAX_IMAGES))
    chosen = frames[::step][:MAX_IMAGES]
    images: list[tuple[str, str]] = []
    for t, path in chosen:
        data = path.read_bytes()
        if len(data) > MAX_IMAGE_BYTES:
            continue
        images.append((f"Frame at t={t:g}s", base64.b64encode(data).decode("ascii")))
    if not images:
        raise LLMError("no frames small enough to send")
    say = notify or (lambda msg: print(msg, file=sys.stderr))
    say(f"screen2process: sending {len(images)} video frames to {provider} to draft the "
        "event log. Frames can show anything that was on screen.")
    text, _ = request(provider, model, STEPS_SYSTEM,
                      "Return the JSON event list for these frames.", images, transport)
    rows = [r for r in _json_list(text) if isinstance(r, dict)]
    if not rows:
        raise LLMError("the model returned no events")
    return rows
