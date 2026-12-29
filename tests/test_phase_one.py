from types import SimpleNamespace

import pytest

from backend import search
from backend.models import ProductCount, ReelItem, Transcript, User
from backend.passages import candidates, cited_answer, search_hits
from conftest import bearer


@pytest.fixture()
def library(db, user_a):
    owner = db.query(User).filter_by(auth_token=user_a).one()
    video = ReelItem(user_id=owner.id, reel_url="https://www.instagram.com/reel/TestOne/",
                     title="Demo", status="completed", author="maker", caption="A different caption sunflower",
                     music_tracks=[{"title": "Synthetic tune", "artist": "Eucalypt"}],
                     action_items=[{"text": "Use PencilTool"}])
    video.transcript = Transcript(full_text="opening words " * 50 + "A hidden magnetometer reading",
                                  segments=[{"start": 114.5, "text": "A hidden magnetometer reading"}])
    slide = ReelItem(user_id=owner.id, reel_url="https://www.instagram.com/p/TestTwo/",
                     title="Sample slides", status="completed",
                     slides=[{"number": 3, "text": "Photolithography in detail"}])
    db.add_all([video, slide])
    db.commit()
    yield video.id, slide.id
    db.delete(video)
    db.delete(slide)
    db.commit()


def test_search_scope_evidence_and_typos(library, client, user_a, user_b):
    def find(term, token):
        resp = client.post("/api/reels/search", json={"query": term}, headers=bearer(token))
        assert resp.status_code == 200
        return resp.json()

    assert not find("magnetometer", user_b)
    assert client.post("/api/reels/search", json={"query": "hidden"}).status_code == 401
    for query, field in [("hidden magnetometer", "transcript"), ("magnetomter", "transcript"),
                         ("sunflower", "caption"), ("Eucalypt", "music"), ("penciltool", "tool"),
                         ("photolithography", "slide")]:
        hit = find(query, user_a)[0]
        assert hit["id"] == library[int(field == "slide")]
        assert hit["match"]["field"] == field
        assert "opening words" not in str(hit)
        if field == "transcript":
            assert hit["match"]["start"] == 114.5
        if field == "slide":
            assert hit["match"]["slide"] == 3
    assert not find("magnetometer missingword", user_a)


def test_no_unrelated_reels_or_unverified_quotes(monkeypatch):
    docs = [
        {"id": 71, "title": "Write your resume", "full_text": "Top tips for the next job."},
        {"id": 72, "title": "Health and wellness", "full_text": "Take breaks between walks.",
         "author": "creator", "segments": [{"start": 39, "text": "Take breaks between walks."}]},
        {"id": 73, "title": "Wellness tips", "full_text": "Other routines."},
    ]
    assert [d["id"] for _, d, _ in candidates("What are the top health & wellness tips?", docs, [])] == [72, 73]
    assert not search.ask_reels_ai("quasars", docs)["citations"]
    monkeypatch.setattr(search.settings, "GROQ_API_KEY", "testing")
    monkeypatch.setattr(search.usage, "record", lambda *args: None)
    import groq

    def generate(**kwargs):
        prompt = kwargs["messages"][-1]["content"]
        assert "resume" not in prompt and "Take breaks" in prompt
        reply = ("- **Walking** — Take breaks. [S1] | Take breaks between walks.\n"
                 "- Invented [S9] | Unavailable source.\n"
                 "- Not found [S2] | These words are missing.")
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])

    monkeypatch.setattr(groq, "Groq", lambda **kwargs: SimpleNamespace(chat=SimpleNamespace(
        completions=SimpleNamespace(create=generate))))
    response = search.ask_reels_ai("What are the top health & wellness tips?", docs)
    assert "Invented" not in response["answer"] and "Not found" not in response["answer"]
    assert len(response["citations"]) == 1
    assert response["citations"][0]["match"]["start"] == 39
    assert response["citations"][0]["author"] == "creator"
    assert not cited_answer("Unreferenced text", {1: docs[1]})["citations"]


def test_slides_and_followups():
    book = {"id": 89, "title": "Typography", "slides": [{"number": 4, "text": "Choose matching weights."}]}
    response = cited_answer("- Choose matching weights. [S1] | Choose matching weights.", {1: book})
    assert response["citations"][0]["match"]["slide"] == 4
    history = [{"role": "user", "content": "Typography"}]
    assert candidates("Show more", [book, {"id": 3, "title": "Games"}], history)[0][1]["id"] == 89


def test_search_across_segments_and_languages():
    doc = {"id": 7, "full_text": "We said hidden magnets. चुंबक",
           "segments": [{"start": 4, "text": "We said hidden"}, {"start": 10, "text": "magnets."}]}
    assert search_hits([doc], "hidden magnets")[0]["match"]["start"] == 4
    assert search_hits([doc], "चुंबक")[0]["match"]["terms"] == ["चुंबक"]
    assert not search_hits([doc], "AI")
    assert not candidates("What AI tools?", [doc], [])


def test_aggregate_counts_only(client, user_a, db):
    assert client.post("/api/outcome", json={"event": "search"}).status_code == 401
    assert client.post("/api/outcome", headers=bearer(user_a), json={"event": "raw text"}).status_code == 422
    for _ in range(2):
        assert client.post("/api/outcome", headers=bearer(user_a), json={"event": "helpful"}).status_code == 200
    assert set(ProductCount.__table__.columns.keys()) == {"day", "event", "count"}
    assert db.query(ProductCount).filter_by(event="helpful").one().count == 2
