"""Only a click on an owned, completed reel can recognize or store a track."""
import random

import pytest
from shazamio import Shazam

from backend import music
from backend.models import ReelItem, User
from conftest import bearer


@pytest.fixture()
def item(db, user_a):
    owner = db.query(User).filter_by(auth_token=user_a).one()
    reel = ReelItem(user_id=owner.id, shortcode="MusicTest01", status="completed",
                    reel_url="https://www.instagram.com/reel/MusicTest01/")
    db.add(reel)
    db.commit()
    yield f"/api/reels/{reel.id}"
    db.delete(reel)
    db.commit()


def test_lookup_is_manual_private_and_persisted(item, client, user_a, user_b, monkeypatch):
    calls = []

    def read_post(code):
        calls.append(code)
        return {"clips_metadata": {"music_info": {"music_asset_info": {
            "title": "Test phrase", "display_artist": "Test artist",
            "progressive_download_url": "never-return-this",
        }}}}

    monkeypatch.setattr(music, "instagram_post_data", read_post)
    headers = bearer(user_a)
    assert not client.get(item, headers=headers).json().get("music_tracks")
    assert client.post(item + "/music", headers=bearer(user_b)).status_code == 404
    assert client.post(item + "/music").status_code == 401
    assert not calls
    result = client.post(item + "/music", headers=headers).json()
    tracks = [{"title": "Test phrase", "artist": "Test artist", "source": "instagram"}]
    assert result == {"music_tracks": tracks}
    assert client.get(item, headers=headers).json()["music_tracks"] == tracks
    assert client.post(item + "/music", headers=headers).json() == result
    assert calls == ["MusicTest01"]
    assert client.get("/api/reels?q=phrase", headers=headers).json()[0]["music_tracks"] == tracks


def test_original_audio_is_not_a_match(item, client, user_a, monkeypatch):
    monkeypatch.setattr(music, "instagram_post_data", lambda _: {
        "clips_music_attribution_info": {"song_name": "Original audio", "artist_name": "creator"}
    })
    assert client.post(item + "/music", headers=bearer(user_a)).json() == {"music_tracks": []}
    assert not client.get(item, headers=bearer(user_a)).json().get("music_tracks")


def test_clip_signatures_multiple_matches_and_no_duplicate_tracks(item, client, user_a, monkeypatch):
    sent = []

    async def lookup(self, sig, **kwargs):
        sent.append(sig.signature.uri)
        return {"track": {"title": "First" if len(sent) < 3 else "Second", "subtitle": "Artist"}}

    monkeypatch.setattr(Shazam, "send_recognize_request_v2", lookup)
    pcm = random.Random(21).randbytes(31 * 2 * music.RATE)
    response = client.post(item + "/music", content=pcm,
                           headers={**bearer(user_a), "Content-Type": "application/octet-stream"})
    assert response.status_code == 200
    assert len(set(sent)) == 3
    assert all(s.startswith("data:audio/vnd.shazam.sig;base64,") for s in sent)
    tracks = response.json()["music_tracks"]
    assert [(t["title"], t["sample_start"]) for t in tracks] == [("First", 0), ("Second", 19)]
    detail = client.get(item, headers=bearer(user_a)).json()
    assert detail["music_tracks"] == tracks
    assert "signature" not in str(detail)


def test_bad_clip_is_rejected(item, client, user_a):
    response = client.post(item + "/music", headers=bearer(user_a), json={"url": "untrusted"})
    assert response.status_code == 400
    assert not list(music.windows(b""))
    assert not list(music.windows(bytes(music.RATE * 5)))


def test_provider_failure_is_retryable_and_private(item, client, user_a, monkeypatch):
    def fail(_):
        raise RuntimeError("private details")

    monkeypatch.setattr(music, "instagram_post_data", fail)
    response = client.post(item + "/music", headers=bearer(user_a))
    assert response.status_code == 502 and "private details" not in response.text
    assert not client.get(item, headers=bearer(user_a)).json().get("music_tracks")
