from datetime import datetime, timezone

from backend.models import ReelItem, ReelPersonal, RevisitCount, User
from backend.recap import build_recap, period, utc
from conftest import bearer


def account(db, client):
    token = client.post("/api/auth/session", json={}).json()["auth_token"]
    return db.query(User).filter_by(auth_token=token).one(), bearer(token)


def save(db, owner, date, name="demo.1", tools=()):
    row = ReelItem(user_id=owner.id, reel_url="https://www.instagram.com/reel/fixture/",
                   created_at=datetime.fromisoformat(date), title="Hidden reel name", status="completed",
                   category="Design", author_handle=name, action_items=[
                       *[dict(type="tool", text=tool) for tool in tools],
                       dict(type="step", text="Open settings")])
    db.add(row)
    db.commit()
    return row.id


def test_timezone_history_and_ownership(client, db):
    owner, headers = account(db, client)
    other, _ = account(db, client)
    save(db, other, "2024-02-09", tools=["Canva"])
    first = save(db, owner, "2024-01-31T18:30:00", tools=["Figma", "figma.com"])
    second = save(db, owner, "2024-02-29T18:29:59", name="DEMO.1", tools=["https://figma.com", "Canva"])
    march = save(db, owner, "2024-02-29T18:30:00", name="", tools=["VS Code"])
    db.add(ReelPersonal(user_id=owner.id, reel_id=first, note="Private test note", favourite=True))
    db.commit()
    url = "/api/recap?month=2024-02"
    assert client.get(url).status_code == 401
    response = client.get(url + "&zone=Asia/Kolkata", headers=headers)
    assert response.headers["cache-control"] == "private, no-store"
    report = response.json()
    assert report["ongoing"] is False and report["comparison"] is None
    assert report["days"] == {"1": 1, "29": 1}
    assert report["counts"] == {"saves": 2, "creators": 1, "tools": 2, "topics": 1}
    assert report["tools"][0] == {"name": "Figma", "sources": [second, first]}
    assert report["creators"] == [{"name": "demo.1", "count": 2}]
    assert "Private test note" not in response.text and "Hidden reel name" not in response.text
    assert owner.auth_token not in response.text and "instagram.com" not in response.text
    assert client.get(url + "&zone=UTC", headers=headers).json()["ids"] == [march, second]
    assert client.get(url + "&zone=Invalid/Timezone", headers=headers).status_code == 422
    assert client.get("/api/recap?month=2999-01", headers=headers).status_code == 422
    assert client.get("/api/recap?month=2024-13", headers=headers).status_code == 422


def test_current_month_comparison_and_shorter_month(client, db):
    user, _ = account(db, client)
    for date in ("2024-02-02", "2024-02-08T12:00:00", "2024-03-01", "2024-03-08T10:01:00", "2024-03-30"):
        save(db, user, date)
    report = build_recap(db, user, None, "UTC", datetime(2024, 3, 8, 11, tzinfo=timezone.utc))
    assert report["ongoing"] and report["through_day"] == 8
    assert report["counts"]["saves"] == 2 and report["comparison"]["previous"]["saves"] == 1
    report = build_recap(db, user, None, "UTC", datetime(2024, 3, 31, 11, tzinfo=timezone.utc))
    assert report["counts"]["saves"] == 3
    assert report["comparison"]["full_days"] == 29
    assert report["comparison"]["current"]["saves"] == report["comparison"]["previous"]["saves"] == 2
    start, end, *_ = period("2024-03", "America/New_York", datetime(2024, 4, 15, tzinfo=timezone.utc))
    assert utc(start) == datetime(2024, 3, 1, 5) and utc(end) == datetime(2024, 4, 1, 4)


def test_only_observed_repeat_opens_are_ranked(client, db):
    owner, headers = account(db, client)
    _, stranger = account(db, client)
    rid = save(db, owner, "2023-11-01")
    visit = f"/api/discovery/reels/{rid}/visit"
    assert client.post(visit, headers=stranger).status_code == 404
    assert client.post(visit, headers=headers).is_success
    assert client.get("/api/recap", headers=headers).json()["revisits"] == []
    for _ in range(2):
        assert client.post(visit, headers=headers).is_success
    report = client.get("/api/recap", headers=headers).json()
    assert report["counts"]["saves"] == 0 and report["revisits"] == [{"id": rid, "count": 2}]
    assert client.get("/api/recap", headers=stranger).json()["revisits"] == []
    assert client.get("/api/recap?month=2023-11", headers=headers).json()["revisits"] == []
    assert client.delete(f"/api/reels/{rid}", headers=headers).is_success
    assert not db.query(RevisitCount).filter_by(reel_id=rid).count()


def test_retry_keeps_the_original_month_and_matches_vault(client, db):
    owner, headers = account(db, client)
    rid = save(db, owner, "2024-12-31T23:00:00")
    assert client.post(f"/api/reels/{rid}/retry", headers=headers).is_success
    cards = client.get("/api/reels", headers=headers).json()
    assert cards[0]["created_at"] == "2024-12-31T23:00:00"
    assert client.get("/api/recap?month=2024-12", headers=headers).json()["ids"] == [rid]
    assert client.get("/api/recap?month=2025-01", headers=headers).json()["ids"] == []
