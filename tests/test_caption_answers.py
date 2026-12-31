from collections import deque
from types import SimpleNamespace

import groq

from backend import auth, search
from backend.models import ReelItem, User
from backend.passages import caption_lookup, cited_answer
from conftest import bearer


VERSE = "श्री राम राम रामेति रमे रामे मनोरमे।\nसहस्रनाम तत्तुल्यं राम नाम वरानने॥"
CAPTION = "पहले की बात। " * 24 + "\n\n📿 मंत्र:\n" + VERSE + "\n\nकमेंट में लिखिए।"


def test_exact_caption_block_on_owned_reel(client, db, user_a, user_b, monkeypatch):
    monkeypatch.setitem(auth._hits, "ai:testclient", deque())
    owner = db.query(User).filter_by(auth_token=user_a).one()
    reel = ReelItem(user_id=owner.id, status="completed", title="Hindi reel", caption=CAPTION,
                    reel_url="https://www.instagram.com/reel/mantratest/")
    db.add(reel)
    db.commit()
    try:
        body = {"scope": {"kind": "reel", "id": reel.id, "label": "Hindi reel"},
                "question": "whats the mantra"}
        assert client.post("/api/chat/scoped", json=body, headers=bearer(user_b)).status_code == 404
        for question in ("whats the mantra", "What's the full mantra?", "मंत्र क्या है", "mantra kya hai"):
            body["question"] = question
            result = client.post("/api/chat/scoped", json=body, headers=bearer(user_a)).json()
            assert all(line in result["answer"] for line in VERSE.splitlines())
            assert "कमेंट" not in result["answer"]
            assert result["citations"][0]["match"] == {"field": "caption", "text": VERSE}
    finally:
        db.delete(reel)
        db.commit()


def test_partial_quote_or_empty_label_is_not_evidence():
    doc = {"id": 42, "title": "Source", "caption": CAPTION}
    for fragment in ("📿 मंत्र:", "📿 मंत्र: श्री रा", "श्री राम राम रामेत"):
        assert not cited_answer(f"- Incomplete [S1] | {fragment}", {1: doc})["citations"]
    assert cited_answer("- Verified [S1] | " + VERSE.splitlines()[0], {1: doc})["citations"]
    assert not caption_lookup("what does the mantra mean?", doc)
    assert not caption_lookup("what is the mantra?", {**doc, "caption": CAPTION + "\n\n" + CAPTION})
    assert not caption_lookup("what is the mantra?", {**doc, "caption": "मंत्र:\n"})
    assert caption_lookup("full mantra", {**doc, "caption": "intro\nमंत्र:\n" + VERSE})
    recipe = {**doc, "caption": "Ingredients:\nflour and sugar\n\nDirections:\nMix well."}
    assert "flour and sugar" in caption_lookup("what are the ingredients?", recipe)["answer"]


def test_scoped_context_preserves_caption_and_late_transcript(monkeypatch):
    prompts = []
    def generate(**kwargs):
        prompts.append(kwargs["messages"][-1]["content"])
        reply = "- Answer [S1] | " + VERSE.splitlines()[0]
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])

    monkeypatch.setattr(search.settings, "GROQ_API_KEY", "test")
    monkeypatch.setattr(search.usage, "record", lambda *args: None)
    monkeypatch.setattr(groq, "Groq", lambda **kw: SimpleNamespace(chat=SimpleNamespace(
        completions=SimpleNamespace(create=generate))))
    monkeypatch.setattr(search, "AI_QUERY_CACHE", {})
    doc = {"id": 987, "title": "Story", "caption": CAPTION, "full_text": "earlier " * 1000 + "late advice"}
    result = search.ask_reels_ai("Which verse was suggested?", [doc], scope="reel")
    assert result["citations"][0]["match"]["field"] == "caption"
    assert VERSE in prompts[0] and "late advice" in prompts[0]
    doc["caption"] += "\nUpdated caption"
    search.ask_reels_ai("Which verse was suggested?", [doc], scope="reel")
    assert "Updated caption" in prompts[1]
