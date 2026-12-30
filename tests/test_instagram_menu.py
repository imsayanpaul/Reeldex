import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta

import httpx
import pytest

from backend import dm_guard, dm_prompts, instagram_bot as bot, instagram_menu as menu, routes
from backend.models import BotSetting, ReelItem, ReelPersonal, User
from conftest import META_SECRET


def incoming(client, mid, text="", action=None, postback=False, sender="87401", age=0, **fields):
    message = {"mid": mid, "text": text, **fields}
    if action:
        message["quick_reply"] = {"payload": action}
    item = {"sender": {"id": sender}, "timestamp": int((time.time() - age) * 1000)}
    if postback:
        item["postback"] = {"mid": mid, "payload": action, "title": "Menu"}
        entry = {"changes": [{"field": "messaging_postbacks", "value": item}]}
    else:
        item["message"] = message
        entry = {"messaging": [item]}
    raw = json.dumps({"entry": [{"id": "123", **entry}]}).encode()
    sig = "sha256=" + hmac.new(META_SECRET, raw, hashlib.sha256).hexdigest()
    assert client.post("/api/webhook/instagram", content=raw, headers={"X-Hub-Signature-256": sig}).status_code == 200


@pytest.fixture
def sent(monkeypatch):
    out = []
    monkeypatch.setattr(routes, "send_missed_replies", lambda: None)
    monkeypatch.setattr(routes, "fill_instagram_username", lambda *_: None)
    monkeypatch.setattr(routes, "send_instagram_dm_sync", lambda *args: out.append(args) or True)
    return out


def test_welcome_and_postbacks(client, sent):
    incoming(client, "intro-1", "hello")
    assert "Share a reel here" in sent[0][1] and "send menu" in sent[0][1] and sent[0][2] == menu.buttons()
    for i, button in enumerate(menu.buttons()):
        assert len(button["title"]) <= 20
        for _ in range(2):
            incoming(client, f"tap-menu-{i}", action=button["payload"], postback=True)
        assert len(sent) == i + 2
        if button["payload"] == "reeldex:search":
            assert "few words" in sent[-1][1]
    incoming(client, "ignored-1", "stats", "unknown")
    incoming(client, "ignored-2", "stats", "reeldex:help", is_echo=True)
    incoming(client, "ignored-3", action="reeldex:stats", postback=True, age=86430)
    incoming(client, "ignored-4", "stats", "reeldex:note:9 extra")
    incoming(client, None, "stats", "reeldex:stats")
    assert len(sent) == 7
    incoming(client, "intro-2", "menu")
    assert "ReelDex commands" in sent[-1][1] and sent[-1][2] == menu.buttons()


def test_search_and_note_ownership(client, sent, db):
    owner = User(instagram_sender_id="87402", auth_token="menu-test-owner")
    db.add(owner)
    db.flush()
    first = ReelItem(user_id=owner.id, title="Copper lamp", status="completed", reel_url="https://www.instagram.com/reel/menu1/")
    other = ReelItem(user_id=owner.id, title="Table", status="completed", reel_url="https://www.instagram.com/reel/menu2/")
    db.add_all([first, other])
    db.commit()
    routes.reply_in_dm(db, first, "87402", "instagram_dm")
    assert routes.vault_link(owner, first.id) in sent[-1][1]
    action = sent[-1][2][0]["payload"]
    assert action == f"reeldex:note:{first.id}"
    incoming(client, "deny-1", action=action, sender="87403")
    assert "can't find" in sent[-1][1] and "Copper" not in sent[-1][1]
    incoming(client, "tap-1", action=action, sender="87402")
    assert "Copper lamp" in sent[-1][1]
    for _ in range(2):
        incoming(client, "answer-1", "Buy at weekend", sender="87402")
    db.expire_all()
    assert db.get(ReelPersonal, (owner.id, first.id)).note == "Buy at weekend"
    assert db.get(ReelPersonal, (owner.id, other.id)) is None
    incoming(client, "tap-2", action="reeldex:search", sender="87402")
    incoming(client, "answer-2", "Copper", sender="87402")
    assert "Copper lamp" in sent[-1][1] and "Table" not in sent[-1][1]
    incoming(client, "tap-3", action=action, sender="87402")
    incoming(client, "cancel-1", action="reeldex:cancel", sender="87402")
    assert "Cancelled" in sent[-1][1]
    incoming(client, "tap-4", action=action, sender="87402")
    row = db.get(BotSetting, dm_prompts.key_for(owner))
    row.updated_at = datetime.utcnow() - timedelta(minutes=6)
    db.commit()
    incoming(client, "expired-1", "Do not save", sender="87402")
    db.expire_all()
    assert db.get(ReelPersonal, (owner.id, first.id)).note == "Buy at weekend"


def test_prompt_only_armed_after_delivery(client, db, sent, monkeypatch):
    monkeypatch.setattr(routes, "send_instagram_dm_sync", lambda *args: False)
    incoming(client, "pending-fail", "search", sender="87404")
    user = db.query(User).filter_by(instagram_sender_id="87404").one()
    assert db.get(BotSetting, dm_prompts.key_for(user)) is None


@pytest.mark.parametrize("code", [100, 368, 190, 4])
def test_quick_reply_fallback(monkeypatch, code):
    calls = []
    def send(self, url, json, **kwargs):
        calls.append(json)
        if len(calls) == 1:
            return httpx.Response(400, json={"error": {"code": code}})
        return httpx.Response(200, json={})
    monkeypatch.setattr(bot, "current_token", lambda: "fake")
    monkeypatch.setattr(bot, "sync_token", lambda: None)
    monkeypatch.setattr(bot, "_token_backoff", (None, 0))
    monkeypatch.setattr(dm_guard, "is_paused", lambda: False)
    monkeypatch.setattr(dm_guard, "record_block", lambda: None)
    monkeypatch.setattr(httpx.Client, "post", send)
    assert bot.send_instagram_dm_sync("123", "link", menu.buttons()) == (code == 100)
    assert calls[0]["message"]["quick_replies"] == menu.buttons()
    if code == 100:
        assert calls[1]["message"] == {"text": "link"}
    else:
        assert len(calls) == 1


def test_provision_only_empty_menu_and_verify():
    posts = []
    items = []
    def graph(req):
        if req.url.path == "/me":
            return httpx.Response(200, json={"username": "reeldex.io", "id": "123"})
        assert req.url.path == "/123/messenger_profile"
        if req.method == "POST":
            posts.append(json.loads(req.content))
            items.append({"persistent_menu": posts[-1]["persistent_menu"]})
            return httpx.Response(200, json={"result": "success"})
        return httpx.Response(200, json={"data": items})
    with httpx.Client(base_url="https://graph.instagram.com/", transport=httpx.MockTransport(graph)) as client:
        assert menu.install(client, "other") == "account mismatch"
        assert not posts
        assert menu.install(client, "reeldex.io") == "verified"
        assert menu.install(client, "reeldex.io") == "verified"
        items[0]["persistent_menu"][0]["call_to_actions"] = [{"title": "custom"}]
        assert menu.install(client, "reeldex.io") == "existing menu preserved"
        assert len(posts) == 1
