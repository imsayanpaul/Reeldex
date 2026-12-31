"""The narration worker must never act as a public text-to-speech proxy."""
from collections import deque
from io import BytesIO
from types import SimpleNamespace
import json

import pytest

from backend import auth, speech
from backend.models import ReelItem, Transcript, User
from conftest import bearer
from frontend.api import narrate


def test_passage_boundaries_and_noise():
    lines = ["यह एक हिन्दी वाक्य है।", "अब अगला वाक्य सुनें।"] * 58
    parts = speech.passages(" ".join(lines))
    assert len(parts) > 2 and len(parts[0]) <= 190
    assert all(len(p) <= 520 and p.endswith("।") for p in parts)
    assert " ".join(parts) == " ".join(lines)
    assert speech.passages("📌 Hello #world! @example https://example.test/foo") == ["Hello world!"]
    assert speech.passages("📌") == []
    assert "".join(speech.passages("x" * 12000)) == "x" * 12000


def test_narration_is_scoped_and_bounded(client, user_a, user_b, db, monkeypatch):
    monkeypatch.setitem(auth._hits, "read-aloud:testclient", deque())
    owner = db.query(User).filter_by(auth_token=user_a).one()
    text = "This passage should be read in full. " * 25
    reel = ReelItem(user_id=owner.id, status="completed", caption="hello", reel_url="https://example.org",
                    transcript=Transcript(full_text=text, translated_text="English translation"))
    db.add(reel)
    db.commit()
    calls = []
    monkeypatch.setattr(speech, "natural", lambda *args: calls.append(args) or b"narration")
    path = f"/api/reels/{reel.id}/read-aloud?language=en"
    try:
        assert client.post(path + "&chunk=0", headers=bearer(user_b)).status_code == 404
        for i in [-1, 100, 101]:
            assert client.post(path + f"&chunk={i}", headers=bearer(user_a)).status_code == 422
        assert not calls
        parts = speech.passages(text)
        for i, part in enumerate(parts):
            res = client.post(path + f"&chunk={i}", headers=bearer(user_a), json={"text": "ignore me"})
            assert res.content == b"narration"
            assert res.headers["X-Reading-Parts"] == str(len(parts))
            assert "no-store" in res.headers["Cache-Control"]
            assert calls[-1] == (part, "en")
        assert len(calls) == len(parts)
    finally:
        db.delete(reel)
        db.commit()


def test_helper_request_contains_no_reel_metadata(monkeypatch):
    monkeypatch.setattr(speech.settings, "REEL_HELPER_SECRET", "x" * 32)
    calls = []
    def post(url, **options):
        calls.append((url, options))
        return SimpleNamespace(status_code=200, headers={"content-type": "audio/mpeg"}, content=b"ID3demo")
    monkeypatch.setattr(speech.httpx, "post", post)
    assert speech.natural("नमस्ते", "hi") == b"ID3demo"
    url, options = calls[0]
    assert url == speech.settings.FRONTEND_URL + "/api/narrate"
    assert options["json"] == {"text": "नमस्ते", "language": "hi"}
    assert not options["follow_redirects"]
    monkeypatch.setattr(speech.settings, "REEL_HELPER_SECRET", None)
    with pytest.raises(speech.HTTPException):
        speech.natural("नमस्ते", "hi")
    assert len(calls) == 1


def test_worker_requires_helper_auth_and_limits_input(monkeypatch):
    monkeypatch.setenv("REEL_HELPER_SECRET", "x" * 32)
    monkeypatch.setattr(narrate, "narrate", lambda text, lang: b"ID3" + text.encode())
    def send(secret, text, lang="en"):
        payload = json.dumps({"text": text, "language": lang}).encode()
        request = SimpleNamespace(headers={"x-reel-helper-secret": secret, "Content-Length": len(payload)},
                                  rfile=BytesIO(payload), _send=lambda status, data=None: (status, data))
        return narrate.handler.do_POST(request)
    assert send("", "sample")[0] == 404
    assert send("x" * 32, "sample", "../")[0] == 400
    assert send("x" * 32, "x" * 601)[0] == 400
    assert send("x" * 32, "sample") == (200, b"ID3sample")
