"""API integration, upload validation, and the vision client (with a mocked HTTP transport)."""

import io
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import main
from app.config import Settings
from app.vision.images import UploadError, prepare_image
from app.vision.transcriber import VisionError, VisionNotConfigured, normalise_transcription, transcribe

client = TestClient(main.app)


def png(w=400, h=300):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(buf, "PNG")
    return buf.getvalue()


def settings(provider="gemini"):
    return Settings(provider, "g-key", "gemini-test", "a-key", "claude-test", 8, 5)


GOOD = {"readable": True, "task": "solve", "question_text": "Solve", "question_math": "5x - 7 = 3x + 9",
        "lines": [{"text": "5x - 3x = 9 - 7", "confidence": 0.9}, {"text": "2x = ?", "confidence": 0.9}]}


# -- API -------------------------------------------------------------------------

def test_health_and_demos():
    assert client.get("/api/health").json()["ok"] is True
    ids = [d["id"] for d in client.get("/api/demos").json()]
    assert {"riya-quick", "arjun-confused"} <= set(ids)


def test_index_served():
    r = client.get("/")
    assert r.status_code == 200 and "Margin" in r.text


def test_full_session_over_http():
    s = client.post("/api/sessions", json={"source": "demo", "demo_id": "riya-quick"}).json()
    assert s["awaiting"] == "probe" and s["probe"]["kind"] == "choice"
    assert "expected" not in json.dumps(s["probe"])  # answer key never sent to the browser
    s = client.post(f"/api/sessions/{s['id']}/events", json={"type": "probe_answer", "option": 1}).json()
    s = client.post(f"/api/sessions/{s['id']}/events", json={"type": "line", "text": "5x - 3x = 9 + 7"}).json()
    assert s["fixed"] == {"1": "5x - 3x = 9 + 7"}


def test_typed_session_validation():
    assert client.post("/api/sessions", json={"question": "", "lines": [{"text": "x=1"}]}).status_code == 400
    assert client.post("/api/sessions", json={"question": "x = 1", "lines": []}).status_code == 400
    assert client.post("/api/sessions/nope/events", json={"type": "hint"}).status_code == 404


def test_upload_rejects_non_images_and_too_many_files():
    r = client.post("/api/transcribe", files=[("files", ("a.txt", b"hello", "text/plain"))])
    assert r.status_code == 400
    many = [("files", (f"{i}.png", png(), "image/png")) for i in range(3)]
    assert client.post("/api/transcribe", files=many).status_code == 400


def test_missing_credentials_gives_clear_503(monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: Settings("none", "", "m", "", "m", 8, 5))
    r = client.post("/api/transcribe", files=[("files", ("a.png", png(), "image/png"))])
    assert r.status_code == 503 and "GEMINI_API_KEY" in r.json()["detail"]


def test_vision_api_failure_gives_502(monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: settings())

    def boom(images, s):
        raise VisionError("Gemini API error 500")
    monkeypatch.setattr(main, "transcribe", boom)
    r = client.post("/api/transcribe", files=[("files", ("a.png", png(), "image/png"))])
    assert r.status_code == 502


# -- images ----------------------------------------------------------------------

def test_prepare_image_validation():
    assert prepare_image(png(2400, 1800), "p.png", 8).width == 1600  # downscaled
    with pytest.raises(UploadError):
        prepare_image(png(100, 80), "tiny.png", 8)
    with pytest.raises(UploadError):
        prepare_image(b"not an image", "x.jpg", 8)
    with pytest.raises(UploadError):
        prepare_image(png(), "big.png", 0.000001)


# -- vision client -----------------------------------------------------------------

def test_transcribe_gemini_with_mock_transport():
    def handler(request: httpx.Request) -> httpx.Response:
        assert "generateContent" in str(request.url)
        assert "gemini-test" in str(request.url)
        assert request.headers["x-goog-api-key"] == "g-key"  # key in a header…
        assert "g-key" not in str(request.url)  # …never in the URL
        body = json.loads(request.content)
        assert body["contents"][0]["parts"][0]["inline_data"]["mime_type"] == "image/jpeg"
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        body = {"candidates": [{"content": {"parts": [{"text": json.dumps(GOOD)}]}}]}
        return httpx.Response(200, json=body)
    img = prepare_image(png(), "p.png", 8)
    out = transcribe([img], settings(), httpx.Client(transport=httpx.MockTransport(handler)))
    assert out.source == "ai:gemini/gemini-test"
    assert out.lines[0]["text"] == "5x - 3x = 9 - 7"
    assert out.lines[1]["confidence"] <= 0.4  # '?' forces low confidence


def test_transcribe_anthropic_with_fenced_json():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-api-key"] == "a-key"
        assert request.headers["anthropic-version"] == "2023-06-01"
        body = json.loads(request.content)
        assert body["model"] == "claude-test" and "temperature" not in body
        assert body["messages"][0]["content"][0]["source"]["type"] == "base64"
        return httpx.Response(200, json={"content": [{"type": "text", "text": "```json\n" + json.dumps(GOOD) + "\n```"}]})
    img = prepare_image(png(), "p.png", 8)
    out = transcribe([img], settings("anthropic"), httpx.Client(transport=httpx.MockTransport(handler)))
    assert out.question_math == "5x - 7 = 3x + 9"


def test_transcribe_errors():
    img = prepare_image(png(), "p.png", 8)
    with pytest.raises(VisionNotConfigured):
        transcribe([img], Settings("none", "", "", "", "", 8, 5))
    bad_status = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(429, text="quota")))
    with pytest.raises(VisionError):
        transcribe([img], settings(), bad_status)
    not_json = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "sorry"}]}}]})))
    with pytest.raises(VisionError):
        transcribe([img], settings(), not_json)


def test_normalise_transcription_is_defensive():
    out = normalise_transcription({"lines": ["x = 1", {"text": ""}, {"text": "y", "confidence": "high"}, 5],
                                   "task": "dance"}, "t")
    assert [line["text"] for line in out.lines] == ["x = 1", "y"]
    assert out.task == "other" and out.lines[1]["confidence"] == 0.5


@pytest.mark.parametrize("status,phrase", [(401, "API key"), (403, "API key"), (404, "model name"),
                                           (429, "busy"), (503, "temporarily unavailable")])
def test_provider_errors_are_student_friendly(status, phrase):
    img = prepare_image(png(), "p.png", 8)
    c = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(status, text="secret internal detail")))
    with pytest.raises(VisionError) as e:
        transcribe([img], settings(), c)
    assert phrase in str(e.value) and "secret internal detail" not in str(e.value)


def test_timeout_is_reported():
    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)
    img = prepare_image(png(), "p.png", 8)
    with pytest.raises(VisionError, match="too long"):
        transcribe([img], settings(), httpx.Client(transport=httpx.MockTransport(slow)))


def test_default_models_are_current(monkeypatch):
    from app.config import get_settings
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    s = get_settings()
    assert s.gemini_model == "gemini-3.5-flash-lite" and s.anthropic_model == "claude-sonnet-5-5"


def test_model_env_overrides(monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-test-key")
    monkeypatch.setenv("VISION_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-sonnet-5")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    s = get_settings()
    assert s.provider == "anthropic"
    assert s.anthropic_model == "claude-sonnet-5"
    assert s.model == "claude-sonnet-5"
    assert s.gemini_model == "gemini-3.5-flash-lite"

    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["model"] = json.loads(request.content)["model"]
        return httpx.Response(200, json={"content": [{"type": "text", "text": json.dumps(GOOD)}]})

    img = prepare_image(png(), "p.png", 8)
    out = transcribe([img], s, httpx.Client(transport=httpx.MockTransport(handler)))
    assert seen["model"] == "claude-sonnet-5"
    assert out.source == "ai:anthropic/claude-sonnet-5"

    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash")
    s2 = get_settings()
    assert s2.gemini_model == "gemini-3.5-flash"
    assert s2.anthropic_model == "claude-sonnet-5-5"


# -- QA hardening regressions: Issue 1 & Issue 3 --------------------------------


@pytest.mark.parametrize("provider", ["gemini", "anthropic"])
@pytest.mark.parametrize(
    "response_factory",
    [
        lambda: httpx.Response(200, text="<html><body>Bad Gateway Proxy</body></html>",
                               headers={"content-type": "text/html"}),
        lambda: httpx.Response(200, json=[]),
        lambda: httpx.Response(200, json="unexpected-string"),
        lambda: httpx.Response(200, json={}),
        lambda: httpx.Response(200, json={"candidates": [None], "content": "not-a-list"}),
        lambda: httpx.Response(200, json={"candidates": [{"content": None}], "content": [None]}),
        lambda: httpx.Response(200, json={
            "candidates": [{"content": {"parts": [{"text": None}]}}],
            "content": [{"type": "image", "text": "ignored"}, {"type": "text", "text": None}],
        }),
    ],
)
def test_unexpected_200_provider_bodies_return_clean_502(monkeypatch, provider, response_factory):
    from app.vision import transcriber as tr_mod
    real_client = httpx.Client
    main._hits.clear()
    monkeypatch.setattr(main, "get_settings", lambda: settings(provider))
    monkeypatch.setattr(
        tr_mod.httpx, "Client",
        lambda *a, **kw: real_client(transport=httpx.MockTransport(lambda req: response_factory())),
    )
    r = client.post("/api/transcribe", files=[("files", ("work.png", png(), "image/png"))])
    assert r.status_code == 502
    detail = r.json()["detail"]
    assert "Traceback" not in detail and "g-key" not in detail and "a-key" not in detail
    main._hits.clear()


def test_normalise_transcription_malformed_types():
    out = normalise_transcription(
        {
            "readable": True,
            "task": None,
            "question_text": None,
            "question_math": 12345,
            "notes": ["unexpected-list"],
            "lines": "3x = 9",  # non-list must not iterate per character
        },
        "t",
    )
    assert out.readable is False and out.lines == []
    assert out.task == "other" and out.question_text == "" and out.question_math == "" and out.notes == ""

    out2 = normalise_transcription(
        {
            "readable": True,
            "task": "SOLVE",
            "lines": [
                {"text": None, "confidence": 0.9},
                {"text": "3x = 9", "confidence": True},
                {"text": "x = 3", "confidence": float("nan")},
                {"text": "x = ?", "confidence": float("inf")},
            ],
        },
        "t",
    )
    assert out2.lines == [
        {"text": "3x = 9", "confidence": 0.5, "crossed_out": False},
        {"text": "x = 3", "confidence": 0.5, "crossed_out": False},
        {"text": "x = ?", "confidence": 0.4, "crossed_out": False},
    ]


def test_transcribe_endpoint_does_not_block_event_loop(monkeypatch):
    import asyncio
    import threading
    import time

    from app.vision.transcriber import Transcription

    main._hits.clear()
    monkeypatch.setattr(main, "get_settings", lambda: settings("gemini"))
    started = threading.Event()
    release = threading.Event()
    observed_threads: dict[str, int] = {}

    def blocking_transcribe(images, s):
        observed_threads["transcribe_tid"] = threading.get_ident()
        started.set()
        assert release.wait(timeout=5.0)
        return Transcription(
            readable=True,
            task="solve",
            question_text="Solve 3(x + 2) = 15",
            question_math="3(x + 2) = 15",
            lines=[{"text": "3x + 2 = 15", "confidence": 0.95, "crossed_out": False}],
            source="ai:gemini/gemini-test",
        )

    monkeypatch.setattr(main, "transcribe", blocking_transcribe)

    async def scenario():
        observed_threads["loop_tid"] = threading.get_ident()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as ac:
            transcribe_task = asyncio.create_task(
                ac.post("/api/transcribe", files=[("files", ("work.png", png(), "image/png"))])
            )
            # Yield until blocking_transcribe is actively running inside the worker threadpool.
            deadline = time.monotonic() + 2.0
            while not started.is_set() and time.monotonic() < deadline:
                await asyncio.sleep(0.01)
            assert started.is_set()

            t0 = time.monotonic()
            health_res, sess_res = await asyncio.gather(
                ac.get("/api/health"),
                ac.post("/api/sessions", json={
                    "question": "3(x + 2) = 15",
                    "task": "solve",
                    "lines": [{"text": "3(x + 2) = 15"}, {"text": "3x + 2 = 15"}],
                    "lang": "en",
                    "source": "typed",
                }),
            )
            concurrent_elapsed = time.monotonic() - t0
            assert health_res.status_code == 200
            assert sess_res.status_code == 200
            assert concurrent_elapsed < 1.0  # completes immediately without waiting for release.set()
            assert not transcribe_task.done()

            release.set()
            tr_res = await transcribe_task
            assert tr_res.status_code == 200
            assert tr_res.json()["question_math"] == "3(x + 2) = 15"

    asyncio.run(scenario())
    assert observed_threads["transcribe_tid"] != observed_threads["loop_tid"]
    main._hits.clear()


def test_transcribe_endpoint_concurrent_errors_preserve_http_contracts(monkeypatch):
    import asyncio

    main._hits.clear()
    monkeypatch.setattr(main, "get_settings", lambda: settings("gemini"))

    def fail_transcribe(images, s):
        raise VisionError("Upstream failed cleanly")

    monkeypatch.setattr(main, "transcribe", fail_transcribe)

    async def run_concurrent_failures():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as ac:
            r_502, r_400 = await asyncio.gather(
                ac.post("/api/transcribe", files=[("files", ("ok.png", png(), "image/png"))]),
                ac.post("/api/transcribe", files=[("files", ("bad.txt", b"not-an-image", "text/plain"))]),
            )
            return r_502, r_400

    r_502, r_400 = asyncio.run(run_concurrent_failures())
    assert r_502.status_code == 502 and r_502.json()["detail"] == "Upstream failed cleanly"
    assert r_400.status_code == 400
    main._hits.clear()


# -- QA hardening v2 regressions: strict booleans & metadata-only logging -----


@pytest.mark.parametrize(
    "readable_val,lines,expected",
    [
        (True, [{"text": "3x = 9", "confidence": 0.9}], True),
        (True, [], False),
        (False, [{"text": "3x = 9", "confidence": 0.9}], False),
        ("false", [{"text": "3x = 9", "confidence": 0.9}], False),
        ("true", [{"text": "3x = 9", "confidence": 0.9}], False),
        (1, [{"text": "3x = 9", "confidence": 0.9}], False),
        (0, [{"text": "3x = 9", "confidence": 0.9}], False),
        (None, [{"text": "3x = 9", "confidence": 0.9}], False),
        (["true"], [{"text": "3x = 9", "confidence": 0.9}], False),
    ],
)
def test_normalise_transcription_strict_readable_boolean(readable_val, lines, expected):
    out = normalise_transcription(
        {"readable": readable_val, "task": "solve", "question_math": "3x = 9", "lines": lines},
        "t",
    )
    assert out.readable is expected


def test_normalise_transcription_missing_readable_fails_closed():
    out = normalise_transcription(
        {"task": "solve", "question_math": "3x = 9", "lines": [{"text": "3x = 9", "confidence": 0.9}]},
        "t",
    )
    assert out.readable is False


@pytest.mark.parametrize(
    "crossed_val,expected",
    [
        (True, True),
        (False, False),
        ("false", False),
        ("true", False),
        (1, False),
        (None, False),
    ],
)
def test_normalise_transcription_strict_crossed_out_boolean(crossed_val, expected):
    out = normalise_transcription(
        {"readable": True, "lines": [{"text": "3x + 2 = 15", "confidence": 0.9, "crossed_out": crossed_val}]},
        "t",
    )
    assert out.lines[0]["crossed_out"] is expected


def test_malformed_crossed_out_cannot_suppress_unreadable_line():
    out = normalise_transcription(
        {
            "readable": True,
            "task": "solve",
            "question_math": "3(x + 2) = 15",
            "lines": [
                {"text": "3(x + 2) = 15", "confidence": 0.98, "crossed_out": False},
                {"text": "3x + ? = 15", "confidence": 0.95, "crossed_out": "true"},
                {"text": "3x = 13", "confidence": 0.95},
            ],
        },
        "t",
    )
    assert out.readable is True
    assert out.lines[1]["text"] == "3x + ? = 15"
    assert out.lines[1]["confidence"] == 0.4  # '?' confidence reduction preserved
    assert out.lines[1]["crossed_out"] is False  # invalid string never suppresses line
    assert out.lines[2]["crossed_out"] is False  # missing boolean defaults False

    main._hits.clear()
    r = client.post(
        "/api/sessions",
        json={"question": out.question_math, "task": out.task, "lines": out.lines, "lang": "en", "source": "ai"},
    )
    assert r.status_code == 422
    assert r.json()["detail"]["lines"][0]["line"] == 2


@pytest.mark.parametrize("bad_readable", ["false", "true", None, 1])
def test_transcribe_endpoint_rejects_malformed_readable_boolean_with_422(monkeypatch, bad_readable):
    from app.vision import transcriber as tr_mod

    real_client = httpx.Client
    main._hits.clear()
    monkeypatch.setattr(main, "get_settings", lambda: settings("gemini"))
    payload = {
        "readable": bad_readable,
        "task": "solve",
        "question_text": "Solve 3x = 9",
        "question_math": "3x = 9",
        "lines": [{"text": "3x = 9", "confidence": 0.95, "crossed_out": False}],
        "notes": "",
    }
    monkeypatch.setattr(
        tr_mod.httpx,
        "Client",
        lambda *a, **kw: real_client(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]})
            )
        ),
    )
    r = client.post("/api/transcribe", files=[("files", ("work.png", png(), "image/png"))])
    assert r.status_code == 422
    main._hits.clear()


@pytest.mark.parametrize("provider", ["gemini", "anthropic"])
def test_decode_provider_json_logs_only_safe_metadata(caplog, provider):
    import logging

    real_client = httpx.Client
    img = prepare_image(png(), "p.png", 8)
    caplog.set_level(logging.WARNING, logger="margin.vision")

    # 1) HTTP 200 HTML response containing sensitive user/provider body content
    html_body = "<html><body>SECRET_UPSTREAM_BODY_999 user=alice</body></html>"
    caplog.clear()
    with pytest.raises(VisionError):
        transcribe(
            [img],
            settings(provider),
            real_client(
                transport=httpx.MockTransport(
                    lambda req: httpx.Response(200, text=html_body, headers={"content-type": "text/html; charset=utf-8"})
                )
            ),
        )
    assert "status=200" in caplog.text and "content_type=text/html" in caplog.text
    assert f"size={len(html_body.encode())}" in caplog.text
    assert "SECRET_UPSTREAM_BODY_999" not in caplog.text and "user=alice" not in caplog.text
    assert "g-key" not in caplog.text and "a-key" not in caplog.text

    # 2) HTTP 200 unexpected JSON list containing sensitive upstream payload
    list_body = json.dumps(["SECRET_LIST_ITEM_999"])
    caplog.clear()
    with pytest.raises(VisionError):
        transcribe(
            [img],
            settings(provider),
            real_client(
                transport=httpx.MockTransport(
                    lambda req: httpx.Response(200, text=list_body, headers={"content-type": "application/json"})
                )
            ),
        )
    assert "unexpected JSON type list" in caplog.text
    assert "status=200" in caplog.text and "content_type=application/json" in caplog.text
    assert f"size={len(list_body.encode())}" in caplog.text
    assert "SECRET_LIST_ITEM_999" not in caplog.text
    assert "g-key" not in caplog.text and "a-key" not in caplog.text


# -- QA hardening v2.1 regressions: metadata-only non-200 error logging -------


@pytest.mark.parametrize("provider", ["gemini", "anthropic"])
@pytest.mark.parametrize("status", [401, 403, 404, 429, 500, 503])
def test_provider_error_logs_only_safe_metadata(caplog, provider, status):
    import logging

    img = prepare_image(png(), "p.png", 8)
    caplog.set_level(logging.WARNING, logger="margin.vision")
    caplog.clear()
    sensitive_body = json.dumps({
        "error": {"message": "SENSITIVE_NON200_BODY_MARKER_777 student_work=3x+2=15"}
    })

    with pytest.raises(VisionError) as exc:
        transcribe(
            [img],
            settings(provider),
            httpx.Client(
                transport=httpx.MockTransport(
                    lambda req: httpx.Response(
                        status,
                        text=sensitive_body,
                        headers={"content-type": "application/json; charset=utf-8"},
                    )
                )
            ),
        )

    expected_provider = "Gemini" if provider == "gemini" else "Anthropic"
    assert expected_provider in caplog.text
    assert f"status={status}" in caplog.text
    assert "content_type=application/json" in caplog.text
    assert f"size={len(sensitive_body.encode())}" in caplog.text
    assert "SENSITIVE_NON200_BODY_MARKER_777" not in caplog.text
    assert "student_work" not in caplog.text
    assert "SENSITIVE_NON200_BODY_MARKER_777" not in str(exc.value)
    assert "g-key" not in caplog.text and "a-key" not in caplog.text


def test_provider_error_sanitizes_unusual_content_type_header(caplog):
    import logging

    img = prepare_image(png(), "p.png", 8)
    caplog.set_level(logging.WARNING, logger="margin.vision")
    caplog.clear()
    body = "RAW_BODY_LEAK_888"

    with pytest.raises(VisionError):
        transcribe(
            [img],
            settings("gemini"),
            httpx.Client(
                transport=httpx.MockTransport(
                    lambda req: httpx.Response(
                        502,
                        text=body,
                        headers={"content-type": "invalid header value; INJECTED_SECRET_HEADER"},
                    )
                )
            ),
        )

    assert "status=502" in caplog.text
    assert "content_type=unknown" in caplog.text
    assert f"size={len(body.encode())}" in caplog.text
    assert "RAW_BODY_LEAK_888" not in caplog.text
    assert "INJECTED_SECRET_HEADER" not in caplog.text


# -- Live Gemini QA regressions: notes leak & silent crossed-out suppression --


@pytest.mark.parametrize(
    "leaking_notes",
    [
        "3x + 6",
        "Student wrote 3x + 2 instead of 3x + 6",
        "instead of dividing",
        "Student made an error on line 1",
        "Line 2 has a mistake",
        "Should be x = 5",
        "wrong sign after =",
        "Forgot to distribute the 3",
    ],
)
def test_normalise_transcription_drops_leaking_or_math_notes(leaking_notes):
    out = normalise_transcription(
        {
            "readable": True,
            "task": "solve",
            "question_math": "3(x + 2) = 21",
            "lines": [{"text": "3x + 2 = 21", "confidence": 0.95}],
            "notes": leaking_notes,
        },
        "ai:gemini/gemini-3.5-flash-lite",
    )
    assert out.notes == ""


@pytest.mark.parametrize(
    "clean_notes",
    [
        "line 3 partly cut off",
        "lines 1 and 2 slightly blurry",
        "shadow across the right margin",
        "",
    ],
)
def test_normalise_transcription_keeps_plain_legibility_notes(clean_notes):
    out = normalise_transcription(
        {
            "readable": True,
            "task": "solve",
            "question_math": "3(x + 2) = 21",
            "lines": [{"text": "3x + 2 = 21", "confidence": 0.95}],
            "notes": clean_notes,
        },
        "ai:gemini/gemini-3.5-flash-lite",
    )
    assert out.notes == clean_notes


def test_crossed_out_line_is_preserved_and_flagged_in_ui_and_prompt():
    from pathlib import Path

    from app.vision.transcriber import PROMPT

    out = normalise_transcription(
        {
            "readable": True,
            "task": "solve",
            "question_math": "4(x - 2) = 12",
            "lines": [
                {"text": "4x - 2 = 12", "confidence": 0.9, "crossed_out": True},
                {"text": "4x - 8 = 12", "confidence": 1.0, "crossed_out": False},
            ],
            "notes": "Student made an error on line 1 instead of 4x - 8 = 12",
        },
        "ai:gemini/gemini-3.5-flash-lite",
    )
    assert len(out.lines) == 2
    assert out.lines[0] == {"text": "4x - 2 = 12", "confidence": 0.9, "crossed_out": True}
    assert out.notes == ""

    assert "NEVER mention mistakes, corrections, or correct answers" in PROMPT
    assert "smudged, faint or unclear line is NOT crossed out" in PROMPT

    js = (Path(__file__).resolve().parent.parent / "static" / "app.js").read_text(encoding="utf-8")
    assert "The AI thinks this line is crossed out — untick if it isn't" in js
    assert "AI को लगता है यह पंक्ति कटी हुई है" in js


# -- Bounded transient retry regressions (502/503/504 only; never 429/401/403/404) --


@pytest.mark.parametrize("provider", ["gemini", "anthropic"])
def test_transient_503_retries_and_succeeds(monkeypatch, provider):
    from app.vision import transcriber as tr_mod

    monkeypatch.setattr(tr_mod, "_RETRY_BACKOFFS", (0.0, 0.0))
    calls = 0

    def handler(req):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503, json={"error": {"message": "temporarily busy"}})
        if provider == "gemini":
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(GOOD)}]}}]})
        return httpx.Response(200, json={"content": [{"type": "text", "text": json.dumps(GOOD)}]})

    img = prepare_image(png(), "p.png", 8)
    out = transcribe([img], settings(provider), httpx.Client(transport=httpx.MockTransport(handler)))
    assert calls == 2
    assert out.question_math == "5x - 7 = 3x + 9"


def test_persistent_503_exhausts_bounded_retries_and_fails_cleanly(monkeypatch):
    from app.vision import transcriber as tr_mod

    monkeypatch.setattr(tr_mod, "_RETRY_BACKOFFS", (0.0, 0.0))
    calls = 0

    def handler(req):
        nonlocal calls
        calls += 1
        return httpx.Response(503, text="upstream overloaded")

    img = prepare_image(png(), "p.png", 8)
    with pytest.raises(VisionError, match="temporarily unavailable"):
        transcribe([img], settings("gemini"), httpx.Client(transport=httpx.MockTransport(handler)))
    assert calls == 3


@pytest.mark.parametrize("status", [401, 403, 404, 429, 500])
def test_non_retryable_errors_never_retry(monkeypatch, status):
    from app.vision import transcriber as tr_mod

    monkeypatch.setattr(tr_mod, "_RETRY_BACKOFFS", (0.0, 0.0))
    calls = 0

    def handler(req):
        nonlocal calls
        calls += 1
        return httpx.Response(status, text="error")

    img = prepare_image(png(), "p.png", 8)
    with pytest.raises(VisionError):
        transcribe([img], settings("gemini"), httpx.Client(transport=httpx.MockTransport(handler)))
    assert calls == 1
