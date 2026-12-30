from types import SimpleNamespace as NS

from conftest import bearer
from backend import routes, search
from backend.models import Collection, ReelItem, Transcript, User


def account(client, db):
    token = client.post("/api/auth/session", json={}).json()["auth_token"]
    user = db.query(User).filter_by(auth_token=token).one()
    return bearer(token), user.id


def save(db, user_id, title, folder=None, tool=None, code=None, text="Try a different approach."):
    reel = ReelItem(user_id=user_id, title=title, status="completed", collection_id=folder,
                    author="artist.1", category="Design", shortcode=code or title,
                    reel_url="https://www.instagram.com/reel/" + (code or title) + "/",
                    action_items=[{"type": "tool", "text": tool}] if tool else [])
    db.add(reel)
    db.flush()
    db.add(Transcript(reel_id=reel.id, full_text=text, language="en"))
    db.commit()
    return reel.id


def test_scope_never_falls_back_to_vault(client, db, monkeypatch):
    me, owner = account(client, db)
    other, stranger = account(client, db)
    folder = Collection(user_id=owner, name="Art")
    db.add(folder)
    db.commit()
    a = save(db, owner, "First", folder.id, "Figma")
    b = save(db, owner, "Second")
    outsider = save(db, stranger, "Outside", tool="Figma")
    calls = []

    def ask(question, docs, **kwargs):
        calls.append({d["id"] for d in docs})
        return {"citations": [{"id": d["id"]} for d in docs]}

    monkeypatch.setattr(routes, "ask_reels_ai", ask)

    def chat(scope, headers=me):
        return client.post("/api/chat", headers=headers, json={
            "scope": {"label": "Art", **scope}, "question": "Show more",
            "history": [{"role": "user", "content": "What did I save?"}]})

    scope = dict(kind="collection", id=folder.id)
    assert chat(scope).json()["citations"] == [{"id": a}]
    assert client.post("/api/chat/scoped", headers=me, json={"question": "No scope"}).status_code == 422
    plan = client.post("/api/chat/scoped", headers=me, json={"question": "Plan", "scope": {**scope, "label": "Art"},
                                                          "evidence_ids": [b, outsider]})
    assert not plan.json()["citations"]
    assert chat(scope, other).status_code == 404
    assert chat(dict(kind="selection", ids=[a, outsider])).status_code == 404
    assert chat(dict(kind="reel", id=outsider)).status_code == 404
    assert chat(dict(kind="unsupported")).status_code == 422
    assert chat(dict(kind="selection", ids=[a, a])).status_code == 422
    assert calls == [{a}]
    assert chat(dict(kind="selection", ids=[a, b])).is_success and calls[-1] == {a, b}
    for kind, key, ids in [("tool", "figma.com", {a}), ("creator", "artist.1", {a, b}),
                           ("topic", "Design", {a, b}), ("language", "en", {a, b})]:
        assert chat(dict(kind=kind, key=key)).is_success and calls[-1] == ids

    body = {"scope": {**scope, "label": "Art"}, "messages": [
        {"role": "assistant", "content": "Evidence", "checked": [0], "citations": [{"id": a}]}]}
    saved = client.post("/api/chats", headers=me, json=body).json()
    path = "/api/chats/" + str(saved["id"])
    loaded = client.get(path, headers=me).json()
    assert loaded["scope"]["id"] == folder.id and loaded["messages"][0]["checked"] == [0]
    assert client.put(path, headers=me, json={**body, "scope": None}).status_code == 409
    db.get(ReelItem, a).collection_id = None
    db.commit()
    assert not chat(loaded["scope"]).json()["citations"]
    db.get(ReelItem, b).collection_id = folder.id
    db.commit()
    assert chat(loaded["scope"]).json()["citations"] == [{"id": b}]


def test_smart_search_is_live_and_private(client, db, monkeypatch):
    me, owner = account(client, db)
    other, _ = account(client, db)
    path = "/api/discovery/searches"
    body = {"query": "linocut"}
    saved = client.post(path, headers=me, json=body).json()
    assert client.post(path, headers=me, json=body).json() == saved
    assert client.get("/api/library", headers=other).json()["searches"] == []
    assert client.delete(path + "/" + str(saved["id"]), headers=other).status_code == 404
    scope = {"kind": "search", "id": saved["id"], "label": "Linocut"}
    payload = {"question": "Explain", "scope": scope}
    assert not client.post("/api/chat", headers=me, json=payload).json()["citations"]
    reel = save(db, owner, "Making prints", text="Linocut landscapes")
    save(db, owner, "Extraneous")
    monkeypatch.setattr(routes, "ask_reels_ai", lambda q, docs, **kw: [r["id"] for r in docs])
    assert client.post("/api/chat", headers=me, json=payload).json() == [reel]
    assert client.delete(path + "/" + str(saved["id"]), headers=me).is_success
    assert client.post("/api/chat", headers=me, json=payload).status_code == 404


def test_related_and_reminders(client, db):
    me, owner = account(client, db)
    other, stranger = account(client, db)
    ref = save(db, owner, "Original", tool="Figma", text="Watercolour gradients")
    save(db, owner, "Duplicate", code="Original", tool="Figma")
    a = save(db, owner, "Tool", tool="figma.com")
    b = save(db, owner, "Painting", text="Create watercolour gradients")
    save(db, owner, "Same category only")
    save(db, stranger, "Not mine", tool="Figma")
    path = f"/api/discovery/reels/{ref}/"
    assert client.post(path + "visit", headers=other).status_code == 404
    found = client.post(path + "visit", headers=me).json()["related"]
    assert {r["id"] for r in found} == {a, b}
    assert all(r["reason"] for r in found)
    for action in ["dismiss", "restore", "snooze"]:
        assert client.post(path + action, headers=me).is_success
        flags = client.get("/api/library", headers=me).json()["reminders"][str(ref)]
        assert flags["opened"]
        assert bool(flags["dismissed"]) == (action == "dismiss")
        assert bool(flags["until"]) == (action == "snooze")


def test_scoped_ai_verifies_claims_and_ignores_old_answers(monkeypatch):
    import groq
    seen = []
    def generate(**kw):
        seen.extend(kw["messages"])
        reply = "- Compare. [S1] | Layer the colours carefully.\n- Bogus [S9] | Made up words."
        return NS(choices=[NS(message=NS(content=reply))])
    monkeypatch.setattr(search.settings, "GROQ_API_KEY", "fixture")
    monkeypatch.setattr(search.usage, "record", lambda *args: None)
    monkeypatch.setattr(groq, "Groq", lambda **kwargs: NS(chat=NS(completions=NS(create=generate))))
    docs = [{"id": 1, "title": "Paint", "full_text": "Layer the colours carefully."},
            {"id": 2, "title": "Ink", "full_text": "Use a wide brush."}]
    response = search.ask_reels_ai("Compare these", docs, history=[{"role": "assistant", "content": "Old secret"}],
                                   scope="selection")
    assert "Old secret" not in str(seen) and "wide brush" in str(seen)
    assert "Bogus" not in response["answer"] and "1 of 2" in response["answer"]
    assert [c["id"] for c in response["citations"]] == [1]
