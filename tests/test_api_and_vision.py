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
    assert s.gemini_model == "gemini-3.5-flash-lite" and s.anthropic_model == "claude-sonnet-5"


def test_model_env_overrides(monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-test-key")
    monkeypatch.setenv("VISION_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    s = get_settings()
    assert s.provider == "anthropic"
    assert s.anthropic_model == "claude-sonnet-4-6"
    assert s.model == "claude-sonnet-4-6"
    assert s.gemini_model == "gemini-3.5-flash-lite"

    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["model"] = json.loads(request.content)["model"]
        return httpx.Response(200, json={"content": [{"type": "text", "text": json.dumps(GOOD)}]})

    img = prepare_image(png(), "p.png", 8)
    out = transcribe([img], s, httpx.Client(transport=httpx.MockTransport(handler)))
    assert seen["model"] == "claude-sonnet-4-6"
    assert out.source == "ai:anthropic/claude-sonnet-4-6"

    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash")
    s2 = get_settings()
    assert s2.gemini_model == "gemini-3.5-flash"
    assert s2.anthropic_model == "claude-sonnet-5"
