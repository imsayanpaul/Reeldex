from collections import deque
import shutil

import pytest

from backend import auth, speech
from backend.models import ReelItem, Transcript, User
from conftest import bearer


@pytest.fixture
def spoken_reel(db, user_a, monkeypatch):
    monkeypatch.setitem(auth._hits, "read-aloud:testclient", deque())
    owner = db.query(User).filter_by(auth_token=user_a).one()
    reel = ReelItem(user_id=owner.id, status="completed", caption="सुप्रभात दोस्तों",
                    reel_url="https://www.instagram.com/reel/testspeech/",
                    transcript=Transcript(full_text="नमस्ते दुनिया", translated_text="Hello world", language="hindi"))
    db.add(reel)
    db.commit()
    yield reel
    db.delete(reel)
    db.commit()


def test_read_only_saved_owned_text(spoken_reel, client, user_a, user_b, monkeypatch):
    calls = []
    monkeypatch.setattr(speech, "render", lambda *args: calls.append(args) or b"test-audio")
    path = f"/api/reels/{spoken_reel.id}"
    headers = bearer(user_a)
    assert client.get(path, headers=headers).status_code == 200
    path += "/read-aloud?language=hi"
    assert client.post(path).status_code == 401
    assert client.post(path, headers=bearer(user_b)).status_code == 404
    assert client.post(path + "&part=note", headers=headers).status_code == 422
    assert client.post(path + "&language=../x", headers=headers).status_code == 422
    assert calls == []
    response = client.post(path, headers=headers, json={"text": "never speak caller input"})
    assert response.content == b"test-audio"
    assert response.headers["content-type"] == "audio/mpeg"
    assert "no-store" in response.headers["cache-control"]
    assert client.post(path + "&part=translation", headers=headers).status_code == 200
    assert client.post(path + "&part=caption", headers=headers).status_code == 200
    assert calls == [("नमस्ते दुनिया", "hi"), ("Hello world", "en"), ("सुप्रभात दोस्तों", "hi")]


def test_missing_text_and_segment_fallback(spoken_reel, client, db, user_a, monkeypatch):
    calls = []
    monkeypatch.setattr(speech, "render", lambda *args: calls.append(args) or b"test-audio")
    spoken_reel.transcript.translated_text = None
    spoken_reel.transcript.full_text = ""
    spoken_reel.transcript.segments = [{"start": 2, "text": "Hello"}, {"start": 4, "text": "there"}]
    db.commit()
    path = f"/api/reels/{spoken_reel.id}/read-aloud?language=en"
    assert client.post(path + "&part=translation", headers=bearer(user_a)).status_code == 409
    assert client.post(path, headers=bearer(user_a)).status_code == 200
    spoken_reel.status = "processing"
    db.commit()
    assert client.post(path, headers=bearer(user_a)).status_code == 409
    assert calls == [("Hello there", "en")]


def test_long_text_rejected_before_encoding():
    with pytest.raises(speech.HTTPException) as error:
        speech.render("x" * 12001, "en")
    assert error.value.status_code == 413


@pytest.mark.skipif(not (shutil.which("espeak-ng") and shutil.which("ffmpeg")), reason="Requires speech binaries")
def test_real_hindi_and_english_audio():
    for lang, phrase in [("hi", "नमस्ते दुनिया"), ("en", "Hello world")]:
        audio = speech.render(phrase, lang)
        assert len(audio) > 1000 and audio.startswith((b"ID3", b"\xff"))
