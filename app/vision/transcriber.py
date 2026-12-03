"""Read the question and the student's handwritten working from photos.

The vision model has exactly one job: **transcribe**. It must copy the
student's lines *including their mistakes*, and say how sure it is about each
line. It is never asked whether the work is right — the math engine decides
that. After transcription the student reviews and can correct every line
before anything is diagnosed.

Two providers are supported through their plain REST APIs (no SDKs):
Google Gemini and Anthropic Claude.
"""

from __future__ import annotations

import json
import logging
import math
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any

import httpx

from ..config import Settings
from .images import PreparedImage

log = logging.getLogger("margin.vision")

PROMPT = """You are transcribing a Class 10 student's maths notebook for a tutor.
You will see a photo (or two photos) containing a maths question and the student's handwritten attempt.

Your ONLY job is to copy exactly what is written. Do NOT solve the problem. Do NOT fix mistakes.
If the student made an error (wrong sign, wrong number, wrong step), copy the error exactly.
Never add steps the student did not write. Never complete an unfinished line.

Write maths in plain ASCII:
- powers with ^ (x^2), multiplication with * or juxtaposition (3x, 3(x+2)), division with / and brackets,
  fractions as (a)/(b), mixed numbers with a space as a + (b)/(c) or a b/c (NEVER a(b)/(c)), square root as sqrt(...), plus-minus as ±.
- one line of working per entry, in the order written; skip problem numbers/letters ("1)", "c)") and words/punctuation like "Sol.", "Sol:-", "Solution", "Ans", "therefore" (never turn "Sol:-" into a minus sign).
- if a character is unreadable, write ? in its place and lower the confidence. A smudged, faint or unclear line is NOT crossed out — use ? and lower confidence instead of marking crossed_out.
- set crossed_out to true ONLY when there is a clear strike-through line drawn across the working; still include its text.

Return ONLY a JSON object with this shape:
{
  "readable": true or false,
  "task": "solve" | "simplify" | "evaluate" | "factorise" | "other",
  "question_text": "the question as written, in words",
  "question_math": "the main equation or expression of the question in ASCII, or empty string",
  "lines": [ {"text": "...", "confidence": 0.0-1.0, "crossed_out": false} ],
  "notes": "photo legibility or framing only (e.g. 'line 3 partly cut off', or empty string); NEVER mention mistakes, corrections, or correct answers"
}
confidence means: how sure you are that the text matches what is written (not whether the maths is right)."""


class VisionNotConfigured(RuntimeError):
    pass


class VisionError(RuntimeError):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


@dataclass
class Transcription:
    readable: bool
    task: str
    question_text: str
    question_math: str
    lines: list[dict[str, Any]] = field(default_factory=list)
    notes: str = ""
    source: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise VisionError("The vision model did not return JSON.")
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        raise VisionError("The vision model returned malformed JSON.") from exc
    if not isinstance(data, dict):
        raise VisionError("The vision model returned an unexpected structure.")
    return data


def _clean_str(value: Any, limit: int) -> str:
    return value.strip()[:limit] if isinstance(value, str) else ""


def _strict_bool(value: Any) -> bool:
    return value if isinstance(value, bool) else False


_NOTE_LEAK_WORDS = re.compile(
    r"\b(?:instead|should|correct(?:ed|ion|ly)?|wrong|mistake|error|slip|answer|solution|"
    r"fix(?:ed)?|forgot|multiply|distribut\w*|transpos\w*|expand\w*|simplif\w*|solv\w*|factor\w*)\b",
    re.IGNORECASE,
)
_NOTE_LINE_REF = re.compile(
    r"\b(?:lines?|rows?|pages?|photos?)\s*\d+(?:\s*(?:,|and|&|-|to)\s*\d+)*\b",
    re.IGNORECASE,
)
_NOTE_MATH = re.compile(r"[=+*/^×÷±√]|\d|(?<!\w)-[A-Za-z0-9]|\s-\s")


def _sanitise_notes(value: Any) -> str:
    """Keep notes only when they describe plain photo legibility — never maths or corrections."""
    text = _clean_str(value, 400)
    if not text:
        return ""
    if _NOTE_LEAK_WORDS.search(text):
        return ""
    stripped = _NOTE_LINE_REF.sub("", text)
    if _NOTE_MATH.search(stripped):
        return ""
    return text


def normalise_transcription(data: dict[str, Any], source: str) -> Transcription:
    """Validate and clean whatever the model returned. Never trust it blindly."""
    raw_lines = data.get("lines")
    if not isinstance(raw_lines, list):
        raw_lines = []
    lines = []
    for item in raw_lines[:25]:
        if isinstance(item, str):
            item = {"text": item}
        if not isinstance(item, dict):
            continue
        text = _clean_str(item.get("text"), 160)
        if not text:
            continue
        raw_conf = item.get("confidence", 0.5)
        if isinstance(raw_conf, bool):
            conf = 0.5
        else:
            try:
                conf = float(raw_conf)
            except (TypeError, ValueError):
                conf = 0.5
        if not math.isfinite(conf):
            conf = 0.5
        conf = max(0.0, min(1.0, conf))
        if "?" in text:
            conf = min(conf, 0.4)
        lines.append({"text": text, "confidence": round(conf, 2), "crossed_out": _strict_bool(item.get("crossed_out"))})
    task = str(data.get("task", "other") or "other").lower()
    if task not in ("solve", "simplify", "evaluate", "factorise", "other"):
        task = "other"
    return Transcription(
        readable=_strict_bool(data.get("readable")) and bool(lines),
        task=task,
        question_text=_clean_str(data.get("question_text"), 400),
        question_math=_clean_str(data.get("question_math"), 160),
        lines=lines,
        notes=_sanitise_notes(data.get("notes")),
        source=source,
    )


def _response_metadata(r: httpx.Response) -> tuple[str, int]:
    """Extract sanitized MIME type and byte length without exposing body or raw headers."""
    mime = r.headers.get("content-type", "").split(";", 1)[0].strip()
    content_type = mime if re.fullmatch(r"[A-Za-z0-9!#$&^_.+-]+/[A-Za-z0-9!#$&^_.+-]+", mime) else "unknown"
    return content_type, len(r.content)


def _provider_error(provider: str, r: httpx.Response) -> VisionError:
    """Turn a provider HTTP error into a student-friendly message.

    Logs only metadata (provider, status, sanitized content type, response byte size)
    — never the raw response body, API key, image, or student working.
    """
    content_type, size_bytes = _response_metadata(r)
    log.warning(
        "%s vision API returned HTTP error (status=%s, content_type=%s, size=%d)",
        provider,
        r.status_code,
        content_type,
        size_bytes,
    )
    if r.status_code in (401, 403):
        msg = "The photo-reading service rejected this server's API key. Ask the app owner to check the key."
    elif r.status_code == 404:
        msg = "The configured vision model name was not found. Ask the app owner to update the model setting."
    elif r.status_code == 429:
        msg = "The photo-reading service is busy (rate limit). Wait a minute and try again, or type your working."
    elif r.status_code >= 500:
        msg = "The photo-reading service is temporarily unavailable. Try again shortly, or type your working."
    else:
        msg = "The photo-reading service could not process this photo. Try another photo, or type your working."
    return VisionError(msg, r.status_code)


_NO_TEXT_MSG = (
    "The vision model returned no text — the photo may be unreadable. "
    "Try a clearer photo, or type your working."
)


def _decode_provider_json(provider: str, r: httpx.Response) -> dict[str, Any]:
    """Safely parse a 2xx provider body into a JSON object or raise VisionError."""
    content_type, size_bytes = _response_metadata(r)
    try:
        data = r.json()
    except ValueError as exc:
        log.warning(
            "%s vision API returned non-JSON response (status=%s, content_type=%s, size=%d)",
            provider,
            r.status_code,
            content_type,
            size_bytes,
        )
        raise VisionError(
            "The photo-reading service returned an unreadable response. Try again, or type your working."
        ) from exc
    if not isinstance(data, dict):
        log.warning(
            "%s vision API returned unexpected JSON type %s (status=%s, content_type=%s, size=%d)",
            provider,
            type(data).__name__,
            r.status_code,
            content_type,
            size_bytes,
        )
        raise VisionError(
            "The photo-reading service returned an unexpected response. Try again, or type your working."
        )
    return data


def _extract_text_parts(parts: Any, *, require_text_type: bool = False) -> str:
    if not isinstance(parts, list):
        raise VisionError(_NO_TEXT_MSG)
    chunks = [
        p.get("text", "")
        for p in parts
        if isinstance(p, dict)
        and isinstance(p.get("text"), str)
        and (not require_text_type or p.get("type") == "text")
    ]
    text = "".join(chunks)
    if not text.strip():
        raise VisionError(_NO_TEXT_MSG)
    return text


_RETRYABLE_STATUSES = frozenset({502, 503, 504})
_RETRY_BACKOFFS = (0.4, 0.8)  # max 2 retries for transient gateway/overload errors; never retries 429 or auth


def _post_with_retry(
    provider: str,
    client: httpx.Client,
    url: str,
    *,
    headers: dict[str, str],
    json_body: dict[str, Any],
    timeout: float,
) -> httpx.Response:
    """POST to the vision provider with bounded backoff on transient 502/503/504 responses."""
    for attempt in range(len(_RETRY_BACKOFFS) + 1):
        r = client.post(url, headers=headers, json=json_body, timeout=timeout)
        if r.status_code not in _RETRYABLE_STATUSES or attempt == len(_RETRY_BACKOFFS):
            return r
        delay = _RETRY_BACKOFFS[attempt]
        content_type, size_bytes = _response_metadata(r)
        log.warning(
            "%s vision API transient HTTP error (status=%s, content_type=%s, size=%d); retrying in %.2fs",
            provider,
            r.status_code,
            content_type,
            size_bytes,
            delay,
        )
        time.sleep(delay)
    raise AssertionError("unreachable")


def _gemini(images: list[PreparedImage], s: Settings, client: httpx.Client) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{s.gemini_model}:generateContent"
    parts: list[dict[str, Any]] = [{"inline_data": {"mime_type": im.media_type, "data": im.b64}} for im in images]
    parts.append({"text": PROMPT})
    # No temperature override: Gemini 3.x models are tuned for their default.
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseMimeType": "application/json"}}
    # The key goes in a header, never in the URL, so it cannot leak through logged URLs.
    headers = {"x-goog-api-key": s.gemini_key, "content-type": "application/json"}
    r = _post_with_retry("Gemini", client, url, headers=headers, json_body=body, timeout=s.request_timeout)
    if r.status_code != 200:
        raise _provider_error("Gemini", r)
    data = _decode_provider_json("Gemini", r)
    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
        raise VisionError(_NO_TEXT_MSG)
    content = candidates[0].get("content")
    content_parts = content.get("parts") if isinstance(content, dict) else None
    return _extract_text_parts(content_parts)


def _anthropic(images: list[PreparedImage], s: Settings, client: httpx.Client) -> str:
    content: list[dict[str, Any]] = [
        {"type": "image", "source": {"type": "base64", "media_type": im.media_type, "data": im.b64}} for im in images
    ]
    content.append({"type": "text", "text": PROMPT})
    body = {"model": s.anthropic_model, "max_tokens": 1500,
            "messages": [{"role": "user", "content": content}]}
    headers = {"x-api-key": s.anthropic_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    r = _post_with_retry(
        "Anthropic",
        client,
        "https://api.anthropic.com/v1/messages",
        headers=headers,
        json_body=body,
        timeout=s.request_timeout,
    )
    if r.status_code != 200:
        raise _provider_error("Anthropic", r)
    data = _decode_provider_json("Anthropic", r)
    return _extract_text_parts(data.get("content"), require_text_type=True)


def transcribe(images: list[PreparedImage], settings: Settings, client: httpx.Client | None = None) -> Transcription:
    if not settings.vision_ready:
        raise VisionNotConfigured(
            "No vision model is configured. Add GEMINI_API_KEY or ANTHROPIC_API_KEY to your .env file "
            "to read photos. You can still type your working or use the demo scenarios.")
    own = client is None
    client = client or httpx.Client()
    try:
        call = _gemini if settings.provider == "gemini" else _anthropic
        raw = call(images, settings, client)
    except httpx.TimeoutException as exc:
        raise VisionError("Reading the photo took too long. Try again, or type your working.") from exc
    except httpx.HTTPError as exc:
        log.warning("vision request failed: %s", exc.__class__.__name__)
        raise VisionError("Could not reach the photo-reading service. Check the connection and try again.") from exc
    finally:
        if own:
            client.close()
    return normalise_transcription(_extract_json(raw), f"ai:{settings.provider}/{settings.model}")
