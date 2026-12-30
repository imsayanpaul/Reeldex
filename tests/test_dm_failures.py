"""Failed saves should explain the problem without sending raw errors to Instagram."""
import pytest

from backend import dm_failures, routes
from backend.models import ReelItem, User
from conftest import bearer

RESTRICTED = ("ERROR: [Instagram] example: This content isn't available to everyone: "
              "It can't be seen by certain audiences.")


def test_audience_restriction_in_pipeline_and_vault(client, db, monkeypatch):
    user = User(auth_token="rm_failure_test", instagram_sender_id="871201")
    reel = ReelItem(user=user, sender_id="871201", source="instagram_dm", status="processing",
                    reel_url="https://www.instagram.com/reel/TryAccess1/", shortcode="TryAccess1")
    db.add(reel)
    db.commit()
    sent = []
    monkeypatch.setattr(routes, "download_audio_from_reel", lambda url: {"success": False, "error": RESTRICTED})
    monkeypatch.setattr(routes, "send_instagram_dm_sync", lambda to, msg: sent.append((to, msg)) or True)
    routes.real_process_reel_pipeline(reel.id, reel.reel_url, reel.sender_id, reel.source, user.id)
    db.expire_all()
    assert reel.status == "failed" and reel.dm_replied
    routes.reply_failed_in_dm(db, reel, reel.sender_id, reel.source)
    assert len(sent) == 1
    recipient, text = sent[0]
    assert recipient == "871201"
    assert "isn’t available to everyone" in text and "ReelDex couldn’t access it" in text
    assert "didn’t say whether" in text and "age, region" in text
    assert "private" not in text and "removed" not in text and "ERROR" not in text
    assert text.endswith(routes.vault_link(user, reel.id))
    assert routes.catch_up_message(user, [reel]).endswith(text)
    detail = client.get(f"/api/reels/{reel.id}", headers=bearer(user.auth_token)).json()
    assert "isn’t available to everyone" in detail["error_message"] and "ERROR" not in detail["error_message"]
    assert detail["reel_url"] == reel.reel_url
    assert detail["link_only"] and detail["title"] == "Restricted reel"
    cards = client.get("/api/reels", headers=bearer(user.auth_token)).json()
    assert cards[0]["link_only"] and cards[0]["title"] == detail["title"]
    assert cards[0]["status"] == "failed"  # still eligible for processing retries


@pytest.mark.parametrize("url, error, title, expected", [
    ("https://www.instagram.com/reel/Example/", "This reel is private", "Known title", "Known title"),
    ("https://www.instagram.com/p/Example/", "Age-restricted", None, "Restricted post"),
    ("https://www.instagram.com/reel/Example/", "Blocked in your country", "Reel Example", "Restricted reel"),
    ("instagram-media:12345", RESTRICTED, None, None),
    ("https://instagram.com.example.org/reel/Example/", RESTRICTED, None, None),
    ("https://www.instagram.com/reel/Example/", "Transcription failed", None, None),
    ("https://www.instagram.com/reel/Example/", "Failed to parse JSON", None, None),
])
def test_link_only_requires_a_restriction_and_a_real_link(url, error, title, expected):
    reel = ReelItem(id=17, shortcode="Example", reel_url=url, status="failed", title=title, error_message=error)
    card = routes.reel_card(reel)
    assert card["link_only"] == bool(expected)
    assert card["title"] == (expected or "Reel Example")
    reel.status = "completed"
    assert not routes.reel_card(reel)["link_only"]


@pytest.mark.parametrize("error, expected", [
    ("This content is not available to everyone", "age, region"),
    ("It can’t be seen by certain audiences", "age, region"),
    ("This content is only available for registered users who follow this account", "followers"),
    ("This post is private", "private"),
    ("Video not available in your region", "by region"),
    ("This video is age-restricted", "age-restricted"),
    ("Instagram didn't send this reel to our server.", "few minutes"),
    ("Groq Whisper error: 429", "transcribe"),
    ("Instagram did not share this post's link", "Copy link"),
    ("It may be private or removed.", "couldn't finish"),
    ("", "couldn't finish"),
])
def test_only_safe_reasons_are_sent(error, expected):
    msg = dm_failures.failure_dm(error + " /internal/secret?key=example", "vault-link")
    assert expected in msg and "secret" not in msg and msg.endswith("vault-link")


def test_delayed_batch_keeps_each_reason_and_one_vault_link():
    saved = [ReelItem(id=i, status="completed", title="🎬" * 60) for i in range(1, 4)]
    failed = [ReelItem(id=i, status="failed", error_message=error) for i, error in enumerate(
        [RESTRICTED, "Transcription failed", "internal/secret", "unrecognized"], start=4)]
    user = User(auth_token="rm_batch_test")
    message = routes.catch_up_message(user, saved + failed)
    assert "#4" in message and "isn’t available to everyone" in message
    assert "#5" in message and "transcribe" in message and "secret" not in message
    assert "1 more" in message and len(message.encode()) <= 1000
    assert message.count(routes.vault_link(user)) == 1
