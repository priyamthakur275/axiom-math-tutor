"""HTTP API + static frontend.

Routes
------
GET  /api/health                 -> is a vision model configured?
GET  /api/demos                  -> the seeded demo scenarios
POST /api/transcribe             -> photo(s) -> editable transcription (vision model)
POST /api/sessions               -> confirmed lines -> diagnosis + first tutor turn
POST /api/sessions/{id}/events   -> student action -> next tutor turn(s)
GET  /api/sessions/{id}          -> current session state

Privacy: uploaded photos are processed in memory, forwarded once to the
configured vision provider, and never written to disk or logged. Sessions hold
only the typed/confirmed maths lines and expire after a few hours.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .config import get_settings
from .demo.scenarios import SCENARIOS, get_scenario
from .math_engine.parsing import ParseError, parse_line
from .tutor.practice import create_practice_session, get_practice_session
from .tutor.session import ERROR_LABELS, create_session, get_session
from .vision.images import UploadError, prepare_image
from .vision.transcriber import VisionError, VisionNotConfigured, transcribe

STATIC = Path(__file__).resolve().parent.parent / "static"
log = logging.getLogger("axiom")

app = FastAPI(title="AXIOM — AI maths tutor", version="1.1.0", docs_url=None, redoc_url=None)

# ---------------------------------------------------------------------------
# security headers + simple per-client rate limits (single-instance prototype)

CSP = ("default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
       "font-src 'self' data:; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
       "base-uri 'none'; form-action 'self'")

RATE_LIMITS = {"transcribe": (8, 60.0), "sessions": (40, 60.0), "events": (240, 60.0)}
_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def _rate_limit(request: Request, bucket: str) -> None:
    limit, window = RATE_LIMITS[bucket]
    client = request.client.host if request.client else "unknown"
    q = _hits[(bucket, client)]
    now = time.monotonic()
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many requests — please wait a minute and try again.")
    q.append(now)


@app.middleware("http")
async def security_headers(request: Request, call_next: Any) -> Any:
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Never leak stack traces or internals to the browser.
    log.exception("unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on our side. Please try again."})


# ---------------------------------------------------------------------------
# models


class LineIn(BaseModel):
    text: str = Field(max_length=200)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    crossed_out: bool = False


class SessionIn(BaseModel):
    question: str = Field(default="", max_length=200)
    task: Literal["solve", "simplify", "evaluate", "factorise", "other"] = "other"
    lines: list[LineIn] = Field(default_factory=list, max_length=25)
    lang: Literal["en", "hi"] = "en"
    source: Literal["ai", "typed", "demo"] = "typed"
    demo_id: str = Field(default="", max_length=40)


class EventIn(BaseModel):
    type: Literal["probe_answer", "line", "check_answer", "hint", "simpler", "confused", "explain", "retry"]
    text: str = Field(default="", max_length=200)
    option: int | None = Field(default=None, ge=0, le=10)
    lang: Literal["en", "hi"] | None = None


class PracticeIn(BaseModel):
    session_id: str = Field(default="", max_length=64)
    error_type: str = Field(default="", max_length=64)
    lang: Literal["en", "hi"] = "en"


class PracticeAnswerIn(BaseModel):
    text: str = Field(default="", max_length=200)
    option: int | None = Field(default=None, ge=0, le=10)
    lang: Literal["en", "hi"] | None = None


# ---------------------------------------------------------------------------
# routes


@app.get("/api/health")
def health() -> dict[str, Any]:
    s = get_settings()
    return {"ok": True, "vision": {"configured": s.vision_ready, "provider": s.provider, "model": s.model}}


@app.get("/api/demos")
def demos() -> list[dict[str, Any]]:
    return SCENARIOS


async def _read_limited(f: UploadFile, max_bytes: int) -> bytes:
    """Read an upload without holding more than max_bytes + 1 bytes of it."""
    data = await f.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, f"'{f.filename}' is too large. Please upload a photo under "
                                 f"{max_bytes // (1024 * 1024)} MB.")
    return data


@app.post("/api/transcribe")
async def transcribe_photos(request: Request, files: list[UploadFile] = File(...)) -> dict[str, Any]:
    _rate_limit(request, "transcribe")
    settings = get_settings()
    if not 1 <= len(files) <= 2:
        raise HTTPException(400, "Upload one photo (question + working) or two photos (question, then working).")
    max_bytes = int(settings.max_upload_mb * 1024 * 1024)
    prepared = []
    for f in files:
        data = await _read_limited(f, max_bytes)
        try:
            prepared.append(await run_in_threadpool(prepare_image, data, f.filename or "photo", settings.max_upload_mb))
        except UploadError as exc:
            raise HTTPException(400, str(exc)) from exc
    try:
        result = await run_in_threadpool(transcribe, prepared, settings)
    except VisionNotConfigured as exc:
        raise HTTPException(503, str(exc)) from exc
    except VisionError as exc:
        raise HTTPException(502, str(exc)) from exc
    if not result.readable:
        raise HTTPException(422, "I couldn't find handwritten working in that photo. Try a clearer, closer photo "
                                 "in good light — or type your working instead.")
    return result.to_dict()


def _unreadable(question: str, lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Lines (and the question) that cannot be parsed. We refuse to diagnose around them."""
    problems = []
    try:
        parse_line(question)
    except ParseError as exc:
        problems.append({"line": 0, "reason": str(exc)})
    for i, li in enumerate(lines, start=1):
        if li.get("crossed_out"):
            continue
        try:
            parse_line(str(li["text"]))
        except ParseError as exc:
            problems.append({"line": i, "reason": str(exc)})
    return problems


@app.post("/api/sessions")
def new_session(request: Request, body: SessionIn) -> dict[str, Any]:
    _rate_limit(request, "sessions")
    lines = [li.model_dump() for li in body.lines if li.text.strip()]
    question, task = body.question.strip(), body.task
    if body.source == "demo":
        scenario = get_scenario(body.demo_id)
        if scenario is None:
            raise HTTPException(404, "Unknown demo scenario.")
        question, task, lines = scenario["question"], scenario["task"], scenario["lines"]
    if not lines:
        raise HTTPException(400, "Add at least one line of working.")
    if not question:
        raise HTTPException(400, "Add the question's equation or expression so I can check your steps against it.")
    problems = _unreadable(question, lines)
    if problems:
        # The student must fix (or cross out) unreadable lines first — we never guess around them.
        raise HTTPException(422, {"message": "Some lines can't be read as maths yet.", "lines": problems})
    session = create_session(question, task, lines, body.lang, body.source, body.demo_id)
    return session.public()


@app.post("/api/sessions/{session_id}/events")
def session_event(request: Request, session_id: str, body: EventIn) -> dict[str, Any]:
    _rate_limit(request, "events")
    session = get_session(session_id)
    if session is None:
        raise HTTPException(404, "This session has expired. Please start again.")
    with session.lock:  # one event at a time per session
        session.handle(body.model_dump())
        return session.public()


@app.get("/api/sessions/{session_id}")
def session_state(session_id: str) -> dict[str, Any]:
    session = get_session(session_id)
    if session is None:
        raise HTTPException(404, "This session has expired. Please start again.")
    return session.public()


@app.post("/api/practice")
def start_practice(request: Request, body: PracticeIn) -> dict[str, Any]:
    _rate_limit(request, "sessions")
    exclude: set[str] | None = None
    sid = body.session_id.strip()
    if sid:
        session = get_session(sid)
        if session is None:
            raise HTTPException(404, "This session has expired. Please start again.")
        if session.phase != "DONE":
            raise HTTPException(409, "Finish this lesson before starting trap practice.")
        etype = session.diagnosis.first_error.type if session.diagnosis.first_error else "transposition_sign"
        if session.check and session.check.problem:
            exclude = {session.check.problem}
        seed = session._seed() + (int(time.time() * 1000) % 10000)
    else:
        etype = body.error_type.strip()
        if etype not in ERROR_LABELS:
            raise HTTPException(400, "Unknown mistake type for practice.")
        seed = int(time.time() * 1000) & 0xFFFF
    ps = create_practice_session(etype, body.lang, seed, session_id=sid, exclude=exclude)
    return ps.public(body.lang)


@app.get("/api/practice/{practice_id}")
def get_practice(practice_id: str, lang: Literal["en", "hi"] | None = None) -> dict[str, Any]:
    ps = get_practice_session(practice_id)
    if ps is None:
        raise HTTPException(404, "Practice session has expired. Please start again.")
    return ps.public(lang)


@app.post("/api/practice/{practice_id}/answer")
def answer_practice(request: Request, practice_id: str, body: PracticeAnswerIn) -> dict[str, Any]:
    _rate_limit(request, "events")
    ps = get_practice_session(practice_id)
    if ps is None:
        raise HTTPException(404, "Practice session has expired. Please start again.")
    with ps.lock:
        return ps.submit(body.text, body.option, body.lang)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
