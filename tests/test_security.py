"""Upload handling, privacy and HTTP-level protections."""

import io
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import main
from app.config import Settings
from app.tutor import session as session_mod
from app.vision.images import UploadError, prepare_image


def img_bytes(fmt="PNG", size=(640, 480), exif_rotate=False):
    im = Image.new("RGB", size, "white")
    buf = io.BytesIO()
    if exif_rotate:
        exif = Image.Exif()
        exif[0x0112] = 6  # "rotate 90° CW" orientation tag, as phones write it
        im.save(buf, fmt, exif=exif)
    else:
        im.save(buf, fmt)
    return buf.getvalue()


@pytest.fixture()
def client():
    main._hits.clear()
    return TestClient(main.app)


# ---- image handling -----------------------------------------------------------------

@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP"])
def test_supported_formats(fmt):
    out = prepare_image(img_bytes(fmt), f"a.{fmt.lower()}", 8)
    assert out.media_type == "image/jpeg"


def test_exif_rotation_is_applied():
    out = prepare_image(img_bytes("JPEG", (800, 400), exif_rotate=True), "phone.jpg", 8)
    assert (out.width, out.height) == (400, 800)


def test_metadata_is_stripped_on_reencode():
    out = prepare_image(img_bytes("JPEG", (800, 400), exif_rotate=True), "phone.jpg", 8)
    import base64
    again = Image.open(io.BytesIO(base64.b64decode(out.b64)))
    assert not again.getexif()


@pytest.mark.parametrize("data,why", [
    (b"", "empty"),
    (b"GIF89a" + b"\x00" * 50, "not an image"),
    (img_bytes("PNG")[:200], "truncated"),
])
def test_bad_images_rejected(data, why):
    with pytest.raises(UploadError):
        prepare_image(data, "x.png", 8)


def test_gif_and_bmp_rejected():
    for fmt in ("GIF", "BMP"):
        with pytest.raises(UploadError):
            prepare_image(img_bytes(fmt), "x", 8)


def test_decompression_bomb_rejected_quickly():
    im = Image.new("1", (9000, 6000))  # 54 MP, tiny PNG file
    buf = io.BytesIO()
    im.save(buf, "PNG")
    t0 = time.time()
    with pytest.raises(UploadError):
        prepare_image(buf.getvalue(), "bomb.png", 8)
    assert time.time() - t0 < 2


def test_oversized_upload_413(client):
    big = b"\xff" * (9 * 1024 * 1024)
    r = client.post("/api/transcribe", files=[("files", ("big.jpg", big, "image/jpeg"))])
    assert r.status_code == 413


# ---- HTTP protections ----------------------------------------------------------------

def test_security_headers(client):
    r = client.get("/")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert client.get("/api/health").headers["cache-control"] == "no-store"


def test_api_docs_disabled(client):
    assert client.get("/docs").status_code == 404


def test_transcribe_rate_limited(client, monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: Settings("none", "", "m", "", "m", 8, 5))
    codes = [client.post("/api/transcribe", files=[("files", ("a.png", img_bytes(), "image/png"))]).status_code
             for _ in range(10)]
    assert codes[:8] == [503] * 8 and codes[-1] == 429


def test_unreadable_lines_block_diagnosis(client):
    r = client.post("/api/sessions", json={"question": "5x - 7 = 3x + 9",
                                           "lines": [{"text": "5x - 3x = 9 ? 7"}, {"text": "x = 8"}]})
    assert r.status_code == 422
    assert r.json()["detail"]["lines"][0]["line"] == 1


def test_crossed_out_unreadable_line_is_allowed(client):
    r = client.post("/api/sessions", json={"question": "5x - 7 = 3x + 9",
                                           "lines": [{"text": "5x ? 7", "crossed_out": True}, {"text": "x = 8"}]})
    assert r.status_code == 200


def test_injection_over_http_is_rejected(client):
    r = client.post("/api/sessions", json={"question": "x = 1",
                                           "lines": [{"text": "__import__('os').system('id')"}]})
    assert r.status_code == 422


def test_invalid_event_payloads(client):
    s = client.post("/api/sessions", json={"source": "demo", "demo_id": "riya-quick"}).json()
    assert client.post(f"/api/sessions/{s['id']}/events", json={"type": "rm -rf"}).status_code == 422
    assert client.post(f"/api/sessions/{s['id']}/events", json={"type": "line", "text": "x" * 500}).status_code == 422


def test_session_ids_are_long_and_expire(client, monkeypatch):
    s = client.post("/api/sessions", json={"source": "demo", "demo_id": "riya-quick"}).json()
    assert len(s["id"]) == 32
    real = session_mod.time.time
    monkeypatch.setattr(session_mod.time, "time", lambda: real() + session_mod.SESSION_TTL_SECONDS + 5)
    assert client.get(f"/api/sessions/{s['id']}").status_code == 404


def test_public_state_never_contains_answer_keys(client):
    s = client.post("/api/sessions", json={"source": "demo", "demo_id": "arjun-confused"}).json()
    s = client.post(f"/api/sessions/{s['id']}/events", json={"type": "hint"}).json()
    assert "expected" not in str(s["probe"]) and "correct_option" not in str(s["probe"])


def test_teacher_view_hides_answers_until_finished(client):
    s = client.post("/api/sessions", json={"source": "demo", "demo_id": "riya-quick"}).json()
    t = s["teacher"]
    assert t["answers_hidden"] and t["true_answer"] is None
    assert all(st["solutions"] == "" for st in t["steps"])
    ev = t["first_error"]["evidence"]
    assert not any(k in ev for k in ("correct_term", "fixed_tex", "blank_expected"))
    for step in ({"type": "line", "text": "x = 8"}, {"type": "check_answer", "text": "y = 6"}):
        s = client.post(f"/api/sessions/{s['id']}/events", json=step).json()
    assert s["phase"] == "DONE" and s["teacher"]["true_answer"] == "8"
