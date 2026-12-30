"""DM save counters, tips and retry paths. No real Instagram sends."""
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from backend import dm_guard, dm_tips, instagram_menu, routes
from backend.database import SessionLocal
from backend.models import ReelItem, Transcript, User


def owner(db, sender):
    user = User(instagram_sender_id=sender, auth_token="fake_" + uuid4().hex)
    db.add(user)
    db.commit()
    return user


def save(db, user, **kwargs):
    reel = ReelItem(user_id=user.id, sender_id=user.instagram_sender_id, source="instagram_dm",
                    reel_url="https://www.instagram.com/reel/" + uuid4().hex, status="completed", **kwargs)
    db.add(reel)
    db.commit()
    return reel


@pytest.fixture
def sent(monkeypatch):
    messages = []
    monkeypatch.setattr(routes, "send_instagram_dm_sync", lambda *args: messages.append(args) or True)
    return messages


def test_rotation_and_isolation(db, sent):
    user = owner(db, "88101")
    other = owner(db, "88102")
    for n in range(1, 31):
        reel = save(db, user)
        routes.reply_in_dm(db, reel, "88101", "instagram_dm")
        routes.reply_in_dm(db, reel, "88101", "instagram_dm")
        assert len(sent) == n
        sender, text, controls = sent[-1]
        assert sender == "88101" and routes.vault_link(user, reel.id) in text
        assert reel.dm_save_number == n
        assert len({b["payload"] for b in controls}) == len(controls)
        if n % 5:
            assert "💡" not in text and controls == instagram_menu.saved_buttons(reel.id)
        else:
            key = ["search", f"note:{reel.id}", "random", "tools", "stats", "search"][n // 5 - 1]
            assert text.count("💡") == 1
            assert instagram_menu.action_for(controls[0]["payload"]) == key
        if n == 5:
            # A retry for the same save can't advance the counter or repeat a delivered tip.
            reel.dm_replied = False
            db.commit()
            routes.reply_in_dm(db, reel, "88101", "instagram_dm")
            assert "💡" not in sent.pop()[1]
    routes.reply_in_dm(db, save(db, other), "88102", "instagram_dm")
    assert "💡" not in sent[-1][1] and other.dm_save_count == 1
    assert user.dm_save_count == 30


def test_ineligible_and_quiet_saves(db, sent):
    user = owner(db, "88103")
    user.dm_save_count = 4
    routes.reply_in_dm(db, save(db, user), "88103", "web_ui")
    routes.reply_in_dm(db, save(db, user), "88103", "instagram_dm", replaced=1)
    failed = save(db, user)
    failed.status = "failed"
    db.commit()
    routes.reply_failed_in_dm(db, failed, "88103", "instagram_dm")
    assert user.dm_save_count == 4
    quiet = save(db, user)
    db.add(Transcript(reel_id=quiet.id, full_text="", language="und"))
    db.commit()
    routes.reply_in_dm(db, quiet, "88103", "instagram_dm")
    assert sent[-1][1].count("💡") == 1 and "search AI tools" in sent[-1][1]
    long_reply = "🎬" * 240 + "\nhttps://example.org/reel"
    assert dm_tips.with_tip(long_reply, quiet) == (long_reply, None)


def test_missed_milestones_use_one_catch_up(db, sent, monkeypatch):
    user = owner(db, "88104")
    user.dm_save_count = 4
    monkeypatch.setattr(routes, "dm_token_ready", lambda: True)
    monkeypatch.setattr(dm_guard, "is_paused", lambda: False)
    monkeypatch.setattr(routes, "claim_message", lambda *_: True)
    monkeypatch.setattr("time.sleep", lambda _: None)
    with monkeypatch.context() as retry:
        retry.setattr(routes, "send_instagram_dm_sync", lambda *_: False)
        for _ in range(6):
            reel = save(db, user)
            routes.reply_in_dm(db, reel, "88104", "instagram_dm")
    routes.send_missed_replies()
    routes.send_missed_replies()
    replies = [item for item in sent if item[0] == "88104"]
    assert len(replies) == 1
    _, text, controls = replies[0]
    assert text.count("💡") == 1 and f"note #{reel.id}" in text
    assert controls[0]["payload"] == f"reeldex:note:{reel.id}"
    db.expire_all()
    assert user.dm_save_count == 10 and reel.dm_replied


def test_concurrent_completions_and_duplicate_claim(db):
    user = owner(db, "88105")
    ids = [save(db, user).id for _ in range(6)]
    db.commit()

    def assign(reel_id):
        with SessionLocal() as session:
            return dm_tips.number_save(session, session.get(ReelItem, reel_id), replaced=0)

    with ThreadPoolExecutor(max_workers=3) as pool:
        assert sum(pool.map(assign, ids + ids)) == 6
    db.expire_all()
    assert user.dm_save_count == 6
    assert sorted(db.get(ReelItem, i).dm_save_number for i in ids) == list(range(1, 7))
