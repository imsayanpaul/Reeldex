import hashlib
import hmac
import json
import time
from uuid import uuid4

from backend import routes, sharing
from backend.models import Collection, CollectionShare, ReelItem, ReelPersonal, User
from conftest import META_SECRET, bearer


def make(db, sender):
    user = User(auth_token="rm_" + uuid4().hex, instagram_sender_id=sender, instagram_username="user")
    db.add(user)
    db.commit()
    return user


def event(client, mid, text, sender="616161", reply=None, urls=(), timestamp=None):
    msg = {"mid": mid, "text": text, "attachments": [{"type": "ig_reel", "payload": {"url": u}} for u in urls]}
    if reply:
        msg["reply_to"] = {"mid": reply}
    data = dict(sender={"id": sender}, message=msg, timestamp=timestamp or int(time.time() * 1000))
    raw = json.dumps({"entry": [{"id": "bot", "messaging": [data]}]}).encode()
    sig = "sha256=" + hmac.new(META_SECRET, raw, hashlib.sha256).hexdigest()
    assert client.post("/api/webhook/instagram", content=raw, headers={"X-Hub-Signature-256": sig}).status_code == 200


def test_commands_and_private_notes(client, db, monkeypatch):
    user = make(db, "616161")
    other = make(db, "616162")
    sent = []
    monkeypatch.setattr(routes, "send_instagram_dm_sync", lambda sender, text, buttons=None: sent.append((sender, text)))
    link = "https://www.instagram.com/reel/REEL001/"
    event(client, "single", "note visit later", urls=[link])
    reel = db.query(ReelItem).filter_by(user_id=user.id).one()
    reel.title = "Bamboo chairs"
    reel.status = "completed"
    reel.action_items = [{"type": "tool", "text": "Figma"}]
    db.add(ReelItem(user_id=other.id, reel_url=link, status="completed", title="Bamboo secret"))
    db.commit()
    for _ in range(2):
        event(client, "follow", "note with friends", reply="single")
    assert len(sent) == 1
    event(client, "explicit", f"note #{reel.id} budget 123456")
    event(client, "foreign", f"note #{reel.id} not yours", sender="616162")
    event(client, "unbound", "note something")
    assert all("Which reel" in msg for _, msg in sent[-2:])
    db.expire_all()
    assert db.get(ReelPersonal, (user.id, reel.id)).note == "visit later\nwith friends\nbudget 123456"
    assert db.get(ReelPersonal, (other.id, reel.id)) is None
    for command, expected in [("latest", "Bamboo"), ("search bamboo", "Bamboo"), ("tools", "Figma"),
                              ("random", "Bamboo"), ("stats", "1 saved"), ("help", "search")]:
        start = len(sent)
        for _ in range(2):
            event(client, "cmd-" + command, command)
        assert len(sent) == start + 1
        sender, text = sent[-1]
        assert sender == "616161" and expected in text and "secret" not in text
        assert user.auth_token in text and other.auth_token not in text
    before = len(sent)
    event(client, "old", "stats", timestamp=int(time.time()) - 86401)
    assert len(sent) == before
    event(client, "multi", "note secret", urls=[link + "?igsh=1", link.replace("001", "002")])
    assert "Which reel" in sent[-1][1]
    event(client, "multi-note", "note guess", reply="multi")
    assert "Which reel" in sent[-1][1]
    db.expire_all()
    assert "secret" not in db.get(ReelPersonal, (user.id, reel.id)).note


def test_share_preview_public_proof_rotation_and_revocation(client, db, monkeypatch):
    user = make(db, "616163")
    other = make(db, "616164")
    folder = Collection(name="Private name", user_id=user.id)
    db.add(folder)
    db.flush()
    rows = [ReelItem(user_id=owner.id, collection_id=folder.id, shortcode=code, title="Private title",
                     reel_url=sharing.link(code) + "?token=personal", status="completed")
            for owner, code in [(user, "PUBLIC1"), (user, "PRIVATE"), (other, "FOREIGN")]]
    db.add_all(rows)
    db.commit()
    headers = bearer(user.auth_token)
    base = f"/api/collections/{folder.id}/share"
    assert client.get(base, headers=bearer(other.auth_token)).status_code == 404
    monkeypatch.setattr(sharing, "public_author", lambda code: "creator" if code == "PUBLIC1" else None)
    selected = {"ids": [r.id for r in rows]}
    preview = client.post(base + "/preview", json=selected, headers=headers).json()["items"]
    assert [r["code"] for r in preview] == ["PUBLIC1"]
    assert client.put(base, json=selected, headers=headers).status_code == 409
    def create():
        return client.put(base, json={"ids": [rows[0].id]}, headers=headers).json()["key"]
    def read(key):
        return client.post("/api/shared-collections/read", json={"key": key})
    key = create()
    assert key != db.get(CollectionShare, folder.id).digest
    assert client.get("/api/reels", headers=bearer(key)).status_code == 401
    assert read(user.auth_token).status_code == 422
    view = read(key)
    assert view.headers["cache-control"] == "private, no-store"
    assert view.json() == {"items": [{"code": "PUBLIC1", "author": "creator", "url": sharing.link("PUBLIC1")}]}
    new = create()
    assert read(key).status_code == 404
    monkeypatch.setattr(sharing, "public_author", lambda code: None)
    assert read(new).json() == {"items": []}
    assert client.delete(base, headers=bearer(other.auth_token)).status_code == 404
    assert client.delete(base, headers=headers).status_code == 200
    assert read(new).status_code == 404
