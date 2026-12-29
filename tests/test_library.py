from conftest import bearer
from backend.models import ReelItem, ReelPersonal, User
from backend.library import personal_data, tools_for


def save(db, token, code, tool="Figma"):
    owner = db.query(User).filter_by(auth_token=token).one()
    r = ReelItem(user_id=owner.id, shortcode=code, reel_url=f"https://www.instagram.com/reel/{code}/",
                 caption="Creator caption", status="completed",
                 action_items=[{"type": "step", "text": "Open settings"}, {"type": "tool", "text": tool}])
    db.add(r)
    db.commit()
    return r.id


def test_account_isolation_and_search(client, db):
    a, b = [client.post("/api/auth/session", json={}).json()["auth_token"] for _ in range(2)]
    first, second = [save(db, token, "SameVideo") for token in (a, b)]

    def library(token):
        return client.get("/api/library", headers=bearer(token)).json()

    assert client.get("/api/library").status_code == 401
    path = f"/api/library/reels/{first}"
    step = library(a)["reels"][str(first)]["steps"][0]
    body = dict(note="  PrivateQuasar  ", favourite=True, done=True, kept=True, step_key=step["key"])
    assert client.patch(path, headers=bearer(b), json=body).status_code == 404
    assert client.patch(path, headers=bearer(a), json={"note": "a" * 2001}).status_code == 422
    assert client.patch(path, headers=bearer(a), json={"step_key": "invalid", "done": True}).status_code == 409
    assert client.patch(path, headers=bearer(a), json=body).status_code == 200
    stored = library(a)["reels"][str(first)]
    assert stored["note"] == "PrivateQuasar" and stored["favourite"]
    assert stored["steps"] == [{**step, "done": True, "kept": True}]
    assert library(b)["reels"] == {str(second): dict(note="", favourite=False, steps=[step])}
    assert "PrivateQuasar" not in client.get("/api/reels", headers=bearer(a)).text
    assert db.get(ReelItem, first).caption == "Creator caption"
    query = dict(query="PrivateQuasar")
    hits = client.post("/api/reels/search", headers=bearer(a), json=query).json()
    assert hits[0]["match"]["field"] == "note"
    assert not client.post("/api/reels/search", headers=bearer(b), json=query).json()

    db.get(ReelItem, first).action_items = ["Try it", "OPEN   settings."]
    db.commit()
    after = library(a)["reels"][str(first)]["steps"]
    assert after[1]["done"] and after[1]["kept"] and not after[0]["done"]
    db.get(ReelItem, first).action_items = []
    db.commit()
    assert library(a)["reels"][str(first)]["steps"][0]["previous"]
    cleared = client.patch(path, headers=bearer(a), json={"note": ""}).json()
    assert cleared["favourite"] and not cleared["note"]
    assert client.delete(f"/api/reels/{first}", headers=bearer(a)).is_success
    assert not db.get(ReelPersonal, (db.query(User).filter_by(auth_token=a).one().id, first))


def test_directory_sources_and_preferences(client, db):
    a, b = [client.post("/api/auth/session", json={}).json()["auth_token"] for _ in range(2)]
    sources = [save(db, a, "Tool" + str(i), name) for i, name in enumerate(
        ["Figma", "figma.com", "https://www.figma.com/"])]
    save(db, b, "Tool0")

    def tools(token):
        return client.get("/api/library", headers=bearer(token)).json()["tools"]

    tool, = tools(a)
    assert tool["name"] == "Figma" and set(tool["sources"]) == set(sources)
    body = dict(tool_key=tool["key"], source_id=sources[0], favourite=True, tried=True)
    path = "/api/library/tools"
    assert client.patch(path, headers=bearer(b), json=body).status_code == 404
    assert client.patch(path, headers=bearer(a), json={**body, "tool_key": "bogus"}).status_code == 404
    assert client.patch(path, headers=bearer(a), json=body).is_success
    assert tools(a)[0]["tried"] and tools(a)[0]["favourite"]
    assert not tools(b)[0]["tried"] and not tools(b)[0]["favourite"]
    assert client.patch(path, headers=bearer(a), json={**body, "tried": False}).is_success
    assert not tools(a)[0]["tried"] and tools(a)[0]["favourite"]


def test_conservative_tool_matching_and_duplicate_steps():
    items = ["Open settings", "Open settings", {"type": "step", "text": "Figma"},
             {"type": "promo_code", "text": "ABC"}, '{"type":"tool","name":"VS Code"}']
    items += [dict(type="tool", text=name) for name in
              ["Open settings", "Visual Studio Code", "Visual Studio", "Figma Pro", "figma.com.fake", "Figma"]]
    assert len({s["key"] for s in personal_data(items, None)["steps"]}) == 3
    tools = list(tools_for(items))
    assert [t["name"] for t in tools] == ["Visual Studio Code", "Visual Studio", "Figma Pro", "figma.com.fake", "Figma"]
    assert all(t["website"] is None for t in tools[1:4])
