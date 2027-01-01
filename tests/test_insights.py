"""Regression tests for both newly extracted and existing vault items."""
import json
import sys
from types import SimpleNamespace

import pytest

from conftest import bearer
from backend import carousel, summarizer
from backend.discovery import Scope, scoped_reels
from backend.insights import actions, category_for, key_for, reviewed_summary, supported_tool, tools_for
from backend.library import personal_data
from backend.models import ReelItem, ToolPreference, Transcript, User


def tool(name):
    return {"type": "tool", "text": name}


@pytest.mark.parametrize("fallback", [False, True])
def test_complete_caption_and_source_validation(monkeypatch, fallback):
    prompts = []

    def generate(**options):
        prompts.append(options["messages"][-1]["content"])
        if fallback and len(prompts) == 1:
            raise RuntimeError("primary unavailable")
        content = json.dumps({
            "summary": "68 startup ideas. The speaker introduces Blender.",
            "category": "Tech & AI",
            "action_items": [tool("Blender"), tool("Git"), tool("Figma, GitHub"),
                             tool("Unnamed app"), "Follow for more", "Check the pricing"],
        })
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=generate)))
    monkeypatch.setitem(sys.modules, "groq", SimpleNamespace(Groq=lambda **_: fake))
    monkeypatch.setattr(summarizer.settings, "GROQ_API_KEY", "test")
    monkeypatch.setattr(summarizer.usage, "record", lambda *args: None)
    caption = "\n".join(f"#{i} A startup idea for local shops" for i in range(1, 69))
    caption += "\nTry Figma and GitHub\nFollow @creator for more"
    result = summarizer.extract_reel_insights(".", caption=caption)
    assert len(prompts) == (2 if fallback else 1)
    assert all("#48 A startup" in p and "#68 A startup" in p and "@creator" not in p for p in prompts)
    assert result["category"] == "Career & Business"
    assert result["action_items"] == [tool("Figma"), tool("GitHub"), {"type": "step", "text": "Check the pricing"}]


def test_short_lists_and_real_tutorial_subjects():
    for check in (summarizer.caption_is_useful, summarizer.has_real_speech):
        assert check("Figma, Notion, Canva")
        assert not check("Thank you.")
    result = summarizer.validated_insights({"summary": "Three products."}, "", "Figma, Notion, Canva")
    assert result["action_items"] == [tool("Figma"), tool("Notion"), tool("Canva")]
    items = [tool("Node.js"), tool("VS Code")]
    speech = "Introduction to React.js. Hello coders. We use VS Code and Node.js."
    assert [t["name"] for t in tools_for(items, speech)] == ["Node.js", "Visual Studio Code", "React"]
    assert not list(tools_for([], "A tutorial on Vercel's new font."))
    assert not supported_tool("C++", "This app uses C.")
    assert supported_tool("Visual Studio Code", "Start with VS Code.")
    assert not supported_tool("Git", "Go to GitHub.")


def test_slides_keep_caption_and_validate_against_original_text(monkeypatch):
    caption = "Use Canva to build your next presentation."

    def fake(text, title, caption=None, **kwargs):
        if not caption:
            return {"summary": "A page about Photoshop."}
        assert "Canva" in caption
        return {"summary": "Two tools.", "action_items": [tool("Canva"), tool("Photoshop")]}

    monkeypatch.setattr(carousel, "extract_reel_insights", fake)
    slides = [{"number": 1, "text": "Design ideas " * 1700}]
    original, result = carousel.slide_insights(slides, "Slides", caption)
    assert "Design ideas" in original and result["action_items"] == [tool("Canva")]
    assert carousel.slide_insights([], "Slides", caption)[1]["summary"] == "Two tools."


def test_grouped_names_and_no_invented_links():
    items = [tool("Watermelon UI, Variant, ShadCN, React Spring, Godly"), tool("shadcn/ui"),
             tool("Open SEO"), tool("Open settings"), tool("Instagram Direct Message (DM) to request a reading"),
             tool("Figma Pro"), tool("Example, Inc."), tool("Web browser"), tool("Unknown website"),
             tool("Insurance"), tool("SPR technique"), tool("Subscribe to the channel")]
    expected = ["Watermelon UI", "Variant", "shadcn/ui", "React Spring", "Godly", "Open SEO", "Figma Pro", "Example, Inc."]
    directory = list(tools_for(items))
    assert [t["name"] for t in directory] == expected
    assert list(actions(items)) == [tool(name) for name in expected]
    assert directory[2]["website"] == "https://ui.shadcn.com/"
    assert all(t["website"] is None for t in directory[5:])


def test_filter_engagement_preserves_real_instructions_codes_and_saved_history():
    items = ["Follow the creator", "Follow the practice plan", "Share this reel with friends",
             "Save the file", "Comment below", "Subscribe to my channel", {"type": "promo_code", "code": "SAVE"}]
    assert list(actions(items)) == [{"type": "step", "text": t} for t in ("Follow the practice plan", "Save the file")] + [
        {"type": "promo_code", "text": "SAVE"}]
    old_key = key_for("1:follow the creator")
    old = SimpleNamespace(favourite=True, note="Remember", steps={
        old_key: dict(text=items[0], done=False, kept=True)})
    personal = personal_data(items, old)
    assert [s["text"] for s in personal["steps"]] == [items[1], items[3], items[0]]
    assert personal["steps"][-1]["previous"] and personal["steps"][-1]["kept"]
    assert personal["note"] == "Remember" and personal["favourite"]


def test_keep_numbered_explanations_separate():
    speech = ("10 out of 10 resources. Number 1, Resurface adds classic textures. "
              "Number 2, Terrain Maker converts parts to terrain. Try this for your terrain.")
    summary = "The reel highlights ten essential web design resources."
    assert reviewed_summary(summary, speech) == "The reel highlights essential web design resources."
    assert reviewed_summary(summary, "Ten resources to explore.") == summary
    steps = ["Use Resurface to convert terrain.", "Use Resurface to add classic textures."]
    assert list(actions(steps, speech)) == [dict(type="step", text=steps[1])]


@pytest.mark.parametrize("original,title,expected", [
    ("Tech & AI", "Rahu and Ketu transits", "Astrology"),
    ("Finance & Investing", "Ketu phases and money", "Astrology"),
    ("General Knowledge", "हनुमान मंत्र", "Spirituality"),
    ("Tech & AI", "Building an astrology app", "Tech & AI"),
    ("Career & Business", "राहुल का नया बिजनेस", "Career & Business"),
    ("Entertainment & Humor", "When the horoscope is wrong", "Entertainment & Humor"),
    ("Tech & AI", "Software startups and design", "Tech & AI"),
])
def test_main_topic(original, title, expected):
    assert category_for(original, title, [], None) == expected


def test_existing_reels_scopes_and_preferences(client, db):
    token = client.post("/api/auth/session", json={}).json()["auth_token"]
    headers = bearer(token)
    user = db.query(User).filter_by(auth_token=token).one()
    old = "React Bits (reactbits.dev)"
    legacy = "name-" + key_for(old.casefold())
    first = ReelItem(user_id=user.id, shortcode="DemoOne", reel_url="https://www.instagram.com/reel/DemoOne/",
                     title="Video by creator", category="Tech & AI", status="completed",
                     transcript=Transcript(full_text="Introduction to React.js. Hello.", summary="A component tutorial."),
                     action_items=[tool(old), tool("React Bits"), "Save this reel"])
    second = ReelItem(user_id=user.id, shortcode="DemoTwo", reel_url="https://www.instagram.com/reel/DemoTwo/",
                      title="Birth chart predictions", category="Tech & AI", status="completed",
                      transcript=Transcript(full_text="Read your chart.", summary="The creator introduces Canva."))
    db.add_all([first, second, ToolPreference(user_id=user.id, tool_key=legacy, favourite=True, tried=True)])
    db.commit()
    first_id, second_id = first.id, second.id
    for kind, key, target in [("topic", "Astrology", second_id), ("tool", legacy, first_id),
                              ("tool", "reactbits.dev", first_id), ("tool", "react.dev", first_id)]:
        assert scoped_reels(db, user, Scope(kind=kind, key=key, label=key)).one().id == target
    cards = client.get("/api/reels?category=Astrology", headers=headers).json()
    assert [r["id"] for r in cards] == [second_id]
    detail = client.get(f"/api/reels/{first_id}", headers=headers).json()
    assert detail["title"] == "A component tutorial"
    assert detail["action_items"] == [tool("React Bits"), tool("React")]

    def directory():
        return {t["key"]: t for t in client.get("/api/library", headers=headers).json()["tools"]}

    before = directory()
    assert set(before) == {"reactbits.dev", "react.dev"}
    assert before["reactbits.dev"]["sources"] == [first_id]
    assert before["reactbits.dev"]["favourite"] and before["reactbits.dev"]["tried"]
    body = dict(source_id=first_id, tool_key="reactbits.dev", favourite=False)
    response = client.patch("/api/library/tools", headers=headers, json=body)
    assert response.json() == {"favourite": False, "tried": True}
    after = directory()["reactbits.dev"]
    assert after["tried"] and not after["favourite"]
    assert db.get(ReelItem, first_id).action_items[0]["text"] == old
