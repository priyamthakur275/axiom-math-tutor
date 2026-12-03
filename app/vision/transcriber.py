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
import re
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
  fractions as (a)/(b), square root as sqrt(...), plus-minus as ±.
- one line of working per entry, in the order written; skip words like "Solution", "Ans", "therefore".
- if a character is unreadable, write ? in its place and lower the confidence.
- if a line is crossed out, still include it and set crossed_out to true.

Return ONLY a JSON object with this shape:
{
  "readable": true or false,
  "task": "solve" | "simplify" | "evaluate" | "factorise" | "other",
  "question_text": "the question as written, in words",
  "question_math": "the main equation or expression of the question in ASCII, or empty string",
  "lines": [ {"text": "...", "confidence": 0.0-1.0, "crossed_out": false} ],
  "notes": "anything the tutor should know (e.g. 'line 3 partly cut off')"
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


def normalise_transcription(data: dict[str, Any], source: str) -> Transcription:
    """Validate and clean whatever the model returned. Never trust it blindly."""
    lines = []
    for item in (data.get("lines") or [])[:25]:
        if isinstance(item, str):
            item = {"text": item}
        if not isinstance(item, dict):
            continue
        text = str(item.get("text", "")).strip()[:160]
        if not text:
            continue
        try:
            conf = float(item.get("confidence", 0.5))
        except (TypeError, ValueError):
            conf = 0.5
        conf = max(0.0, min(1.0, conf))
        if "?" in text:
            conf = min(conf, 0.4)
        lines.append({"text": text, "confidence": round(conf, 2), "crossed_out": bool(item.get("crossed_out", False))})
    task = str(data.get("task", "other")).lower()
    if task not in ("solve", "simplify", "evaluate", "factorise", "other"):
        task = "other"
    return Transcription(
        readable=bool(data.get("readable", bool(lines))) and bool(lines),
        task=task,
        question_text=str(data.get("question_text", "")).strip()[:400],
        question_math=str(data.get("question_math", "")).strip()[:160],
        lines=lines,
        notes=str(data.get("notes", "")).strip()[:400],
        source=source,
    )


def _provider_error(provider: str, r: httpx.Response) -> VisionError:
    """Turn a provider HTTP error into a student-friendly message.

    Details go to the server log (never the API key, never the image) so the
    owner can debug; the student sees a plain explanation.
    """
    log.warning("%s vision API returned HTTP %s: %s", provider, r.status_code, r.text[:300])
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


def _gemini(images: list[PreparedImage], s: Settings, client: httpx.Client) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{s.gemini_model}:generateContent"
    parts: list[dict[str, Any]] = [{"inline_data": {"mime_type": im.media_type, "data": im.b64}} for im in images]
    parts.append({"text": PROMPT})
    # No temperature override: Gemini 3.x models are tuned for their default.
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseMimeType": "application/json"}}
    # The key goes in a header, never in the URL, so it cannot leak through logged URLs.
    headers = {"x-goog-api-key": s.gemini_key, "content-type": "application/json"}
    r = client.post(url, headers=headers, json=body, timeout=s.request_timeout)
    if r.status_code != 200:
        raise _provider_error("Gemini", r)
    data = r.json()
    try:
        return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
    except (KeyError, IndexError, TypeError) as exc:
        raise VisionError("The vision model returned no text — the photo may be unreadable. "
                          "Try a clearer photo, or type your working.") from exc


def _anthropic(images: list[PreparedImage], s: Settings, client: httpx.Client) -> str:
    content: list[dict[str, Any]] = [
        {"type": "image", "source": {"type": "base64", "media_type": im.media_type, "data": im.b64}} for im in images
    ]
    content.append({"type": "text", "text": PROMPT})
    body = {"model": s.anthropic_model, "max_tokens": 1500,
            "messages": [{"role": "user", "content": content}]}
    headers = {"x-api-key": s.anthropic_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    r = client.post("https://api.anthropic.com/v1/messages", headers=headers, json=body, timeout=s.request_timeout)
    if r.status_code != 200:
        raise _provider_error("Anthropic", r)
    data = r.json()
    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")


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
