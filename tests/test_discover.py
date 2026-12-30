from datetime import datetime, timedelta
from uuid import uuid4

import pytest

from backend import discover as d
from backend.models import DiscoverMember, DiscoverListing, DiscoverState, ReelItem, User
from conftest import bearer


def create(db, n=6):
    users = [User(auth_token=uuid4().hex, instagram_sender_id=uuid4().hex) for _ in range(n)]
    db.add_all(users)
    db.flush()
    for u in users:
        db.add(DiscoverMember(user_id=u.id, since=datetime(2020, 1, 1)))
    db.commit()
    return users


def vote(db, owner, code, **kw):
    r = ReelItem(user_id=owner.id, shortcode=code, title="Never publish", sender_username="hidden",
                 caption="Private message", reel_url=d.link(code) + "?token=private",
                 status=kw.pop("status", "completed"), **kw)
    db.add(r)
    db.flush()
    return r.id


def approved(db, code, category="Tech & AI", **kw):
    db.add(DiscoverListing(code=code, title="Reviewed", author="studio", tools=["figma.com"],
                           category=category, verified=True, checked_at=datetime.utcnow(), **kw))
    db.commit()


@pytest.fixture(autouse=True)
def isolate(db, monkeypatch):
    monkeypatch.setattr(d, "instagram_post_data", lambda code: None)
    monkeypatch.setattr(d, "_cache", {})
    state = db.get(DiscoverState, 1)
    started = state.started
    yield
    db.rollback()
    db.query(DiscoverMember).delete()
    db.query(DiscoverListing).delete()
    db.get(DiscoverState, 1).started = started
    db.commit()


def test_consent_and_suppression(client, db, user_a, monkeypatch):
    assert client.get("/api/discover").status_code == 401
    path = "/api/discover/participation"
    assert client.put(path, headers=bearer(user_a), json={"enabled": True}).status_code == 403
    who = create(db)
    headers = bearer(who[0].auth_token)
    monkeypatch.setattr(d.settings, "DISCOVER_TEST_USER_IDS", str(who[-1].id))
    assert client.put(path, headers=headers, json={"enabled": False}).status_code == 200
    approved(db, "hello01")
    for u in who:
        vote(db, u, "hello01")
    for _ in range(10):
        vote(db, who[2], "hello01")
    db.commit()
    assert client.put(path, headers=headers, json={"enabled": True}).json()["joined"]
    db.expire_all()
    since = db.get(DiscoverMember, who[0].id).since
    assert client.put(path, headers=headers, json={"enabled": True}).status_code == 200
    db.expire_all()
    assert db.get(DiscoverMember, who[0].id).since == since
    vote(db, who[0], "hello01", saved_at=since - timedelta(seconds=1))
    vote(db, who[0], "hello01", source="test")
    vote(db, who[0], "hello01", status="failed")
    db.commit()
    res = client.get("/api/discover", headers=headers)
    assert res.headers["cache-control"] == "private, no-store"
    assert res.json()["reels"] == res.json()["tools"] == []
    vote(db, who[0], "hello01")
    db.commit()
    d._cache.clear()
    res = client.get("/api/discover", headers=headers)
    assert res.json()["reels"] == [dict(code="hello01", count=5, url=d.link("hello01"),
                                       category="Tech & AI", title="Reviewed", author="studio")]
    assert res.json()["tools"][0]["count"] == 5
    for secret in ["Never publish", "token=", "hidden", "Private message", who[2].auth_token, who[2].instagram_sender_id]:
        assert secret not in res.text
    client.put(path, headers=headers, json={"enabled": False})
    res = client.get("/api/discover", headers=headers).json()
    assert not res["joined"] and not res["reels"] and not res["tools"]


def test_tool_union_filters_and_delete(db, client):
    who = create(db, 5)
    headers = bearer(who[0].auth_token)
    approved(db, "tech001")
    approved(db, "design1", "Design & Creativity")
    first = vote(db, who[0], "tech001")
    for u in who[1:3]:
        vote(db, u, "tech001")
        vote(db, u, "design1")
    for u in who[3:]:
        vote(db, u, "design1")
    db.commit()
    data = client.get("/api/discover", headers=headers).json()
    assert not data["reels"] and data["tools"][0]["count"] == 5
    for cat in ["Tech & AI", "Design & Creativity"]:
        assert not client.get("/api/discover", params={"category": cat}, headers=headers).json()["tools"]
    assert client.delete(f"/api/reels/{first}", headers=headers).status_code == 200
    assert not client.get("/api/discover", headers=headers).json()["tools"]


def test_public_metadata_and_moderation(db, client, monkeypatch):
    who = create(db, 5)
    admin = bearer(who[0].auth_token)
    monkeypatch.setattr(d.settings, "ADMIN_USER_IDS", str(who[0].id))
    path = "/api/discover/review"
    assert client.get(path, headers=bearer(who[1].auth_token)).status_code == 404
    item = dict(code="public1", title="Reviewed", category="Tech & AI", suitable=True,
                tools=["Figma", "figma.com", "https://www.figma.com/"])
    assert client.put(path, headers=admin, json=item).status_code == 422
    public = dict(code="public1", user={"username": "Studio", "is_private": False},
                  media_type=2, product_type="clips", video_versions=[{"url": "https://example.invalid/"}])
    for change in [dict(is_restricted=True), dict(code="another"), dict(user={"username": "a"}),
                   dict(user={"username": "a", "is_private": True}), dict(video_versions=[]),
                   dict(is_deleted=True), dict(audience="close_friends"), dict(product_type="feed")]:
        monkeypatch.setattr(d, "instagram_post_data", lambda code: {**public, **change})
        assert not d.public_author("public1")
    monkeypatch.setattr(d, "instagram_post_data", lambda code: public)
    db.get(DiscoverState, 1).started = datetime(2020, 1, 1)
    for u in who:
        vote(db, u, "public1")
        vote(db, u, "public1", created_at=datetime(2022, 2, 1))
        vote(db, u, "private1")
    db.commit()
    assert client.post("/api/discover/candidates", headers=admin).json() == [{"code": "public1", "author": "studio"}]
    assert client.put(path, headers=admin, json=item).status_code == 200
    assert db.get(DiscoverListing, "public1").tools == ["figma.com"]
    assert client.get("/api/discover?month=2019-12", headers=admin).status_code == 422
    assert client.get("/api/discover?month=2022-13", headers=admin).status_code == 422
    for url in ["/api/discover", "/api/discover?month=2022-02"]:
        assert client.get(url, headers=admin).json()["reels"][0]["count"] == 5
    assert client.delete(path + "/public1", headers=admin).status_code == 200
    for url in ["/api/discover", "/api/discover?month=2022-02"]:
        data = client.get(url, headers=admin).json()
        assert not data["reels"] and not data["tools"]


def test_expiry_fails_closed_and_rechecks(client, db, monkeypatch):
    who = create(db, 5)
    headers = bearer(who[0].auth_token)
    approved(db, "check01")
    db.get(DiscoverListing, "check01").checked_at = datetime(2021, 1, 1)
    for u in who:
        vote(db, u, "check01")
    db.commit()
    res = client.get("/api/discover", headers=headers).json()
    assert res["checking"] and not res["reels"]
    db.expire_all()
    assert not db.get(DiscoverListing, "check01").verified
    db.get(DiscoverListing, "check01").checked_at = datetime(2021, 1, 1)
    db.commit()
    monkeypatch.setattr(d, "public_author", lambda code: "studio")
    assert not client.get("/api/discover", headers=headers).json()["reels"]
    assert client.get("/api/discover", headers=headers).json()["reels"][0]["author"] == "studio"


def test_limit_and_ties(client, db):
    who = create(db)
    for i in range(7):
        code = f"order0{i}"
        approved(db, code)
        for u in who[:6 if i == 6 else 5]:
            vote(db, u, code)
    db.commit()
    data = client.get("/api/discover", headers=bearer(who[0].auth_token)).json()
    assert [r["code"] for r in data["reels"]] == ["order06", "order00", "order01", "order02", "order03"]
    assert data["tools"][0]["count"] == 6
