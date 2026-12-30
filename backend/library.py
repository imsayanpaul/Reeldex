"""Private annotations and directories derived from the current user's saves."""
from collections import Counter
from hashlib import sha256
import json
import re

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy.orm import Session

from backend.auth import get_owned_reel, owned_reels, require_user, rate_limit
from backend.database import get_db
from backend.models import ReelItem, ReelPersonal, SavedSearch, ToolPreference, User

def private_response(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(prefix="/library", dependencies=[Depends(private_response)])
writes = [Depends(rate_limit("library-edit", 180, 60))]

# Only link to curated sites. Never turn arbitrary extracted text into a URL.
PRODUCTS = [
    ("Figma", "figma.com", "Design interfaces and interactive prototypes.", []),
    ("Canva", "canva.com", "Create graphics, presentations and social posts.", []),
    ("Notion", "notion.com", "Organise notes, projects and databases.", ["notion.so"]),
    ("ChatGPT", "chatgpt.com", "Ask questions, draft text and work with files.", ["chat gpt", "chat.openai.com"]),
    ("Claude", "claude.ai", "Write, analyse documents and code with AI.", ["claude ai"]),
    ("Perplexity", "perplexity.ai", "Research questions with cited sources.", ["perplexity ai"]),
    ("CapCut", "capcut.com", "Edit videos and add captions.", ["cap cut"]),
    ("Remove.bg", "remove.bg", "Remove backgrounds from images.", ["remove bg"]),
    ("GitHub", "github.com", "Host code and collaborate on projects.", []),
    ("Visual Studio Code", "code.visualstudio.com", "Edit and debug code.", ["vs code", "vscode"]),
    ("Descript", "descript.com", "Edit audio and video through transcripts.", []),
    ("Google Gemini", "gemini.google.com", "Work with text and images using AI.", ["gemini ai"]),
    ("Framer", "framer.com", "Design and publish websites.", []),
    ("Midjourney", "midjourney.com", "Generate images from prompts.", []),
]
ALIASES = {alias.casefold(): (name, domain, purpose)
           for name, domain, purpose, aliases in PRODUCTS
           for alias in [name, domain, *aliases]}


def key_for(text):
    return sha256(text.encode()).hexdigest()[:32]


def actions(items):
    for entry in items if isinstance(items, list) else []:
        if isinstance(entry, str) and entry.lstrip().startswith(("{", "[")):
            try:
                entry = json.loads(entry)
            except ValueError:
                continue
        if isinstance(entry, str):
            entry = {"text": entry}
        if not isinstance(entry, dict):
            continue
        kind = str(entry.get("type", "")).lower()
        if "code" in kind or "promo" in kind:
            continue
        tool = kind in {"tool", "app", "website", "link", "tool/link", "tools"}
        fields = ("text", "name", "value", "title", "action", "item", "tool", "url")
        text = next((entry[k].strip() for k in fields
                     if isinstance(entry.get(k), str) and entry[k].strip()), "")
        if text and not re.match(r"^(none|n/a|not mentioned)\b", text, re.I):
            yield tool, text, entry


def tools_for(items):
    seen = set()
    for tool, text, entry in actions(items):
        if not tool or len(text) > 200 or re.match(r"^(open|click|tap|go to|visit|select|press)\s", text, re.I):
            continue
        normalized = " ".join(text.casefold().split())
        domain = re.sub(r"^(?:https?://)?(?:www\.)?", "", normalized)
        domain = re.split(r"[?#]", domain)[0].rstrip("/")
        product = ALIASES.get(normalized) or (ALIASES.get(domain) if "." in domain else None)
        if product:
            name, domain, purpose = product
            key, url = domain, "https://" + domain + "/"
        else:
            # Preserve variants, paths and subdomains when identity is uncertain.
            name, key, url = text, "name-" + key_for(normalized), None
            purpose = entry.get("purpose") or entry.get("description")
            purpose = purpose[:300] if isinstance(purpose, str) else None
        if key not in seen:
            seen.add(key)
            yield dict(key=key, name=name, website=url, purpose=purpose)


def personal_data(items, personal):
    saved = dict(personal.steps or {}) if personal else {}
    occurrences = Counter()
    steps = []
    for tool, text, _ in actions(items):
        if tool:
            continue
        normalized = " ".join(text.casefold().split()).rstrip(".!? ")
        occurrences[normalized] += 1
        key = key_for(f"{occurrences[normalized]}:{normalized}")
        state = saved.pop(key, {})
        steps.append(dict(key=key, text=text, done=bool(state.get("done")), kept=bool(state.get("kept"))))
    # Keep explicitly saved or completed steps if a new extraction changes the wording.
    steps.extend(dict(**state, key=key, previous=True) for key, state in saved.items())
    return dict(favourite=bool(personal and personal.favourite), note=personal.note if personal else "", steps=steps)


def preferences(pref):
    return dict(favourite=bool(pref and pref.favourite), tried=bool(pref and pref.tried))


@router.get("")
def library(user: User = Depends(require_user), db: Session = Depends(get_db)):
    notes = {r.reel_id: r for r in db.query(ReelPersonal).filter_by(user_id=user.id)}
    prefs = {r.tool_key: r for r in db.query(ToolPreference).filter_by(user_id=user.id)}
    rows = owned_reels(db, user).with_entities(
        ReelItem.id, ReelItem.action_items, ReelItem.category, ReelItem.title,
    ).order_by(ReelItem.created_at.desc(), ReelItem.id.desc())
    reels, tools = {}, {}
    for reel in rows:
        reels[reel.id] = personal_data(reel.action_items, notes.get(reel.id))
        for tool in tools_for(reel.action_items):
            key = tool["key"]
            if key not in tools:
                tools[key] = dict(**tool, **preferences(prefs.get(key)), sources=[],
                                  category=reel.category, context=reel.title)
            if not tools[key]["purpose"] and tool["purpose"]:
                tools[key]["purpose"] = tool["purpose"]
            tools[key]["sources"].append(reel.id)
    reminders = {rid: {"opened": row.opened_at, "dismissed": row.dismissed, "until": row.snoozed_until}
                 for rid, row in notes.items() if rid in reels and (row.opened_at or row.dismissed or row.snoozed_until)}
    searches = db.query(SavedSearch).filter_by(user_id=user.id).order_by(SavedSearch.id.desc())
    return {"reels": reels, "tools": list(tools.values()), "reminders": reminders,
            "searches": [{"id": s.id, "query": s.query} for s in searches]}


class ReelEdit(BaseModel):
    favourite: StrictBool | None = None
    note: str | None = Field(None, max_length=2000)
    step_key: str | None = Field(None, max_length=32)
    done: StrictBool | None = None
    kept: StrictBool | None = None


class ToolEdit(BaseModel):
    source_id: int
    tool_key: str = Field(max_length=200)
    favourite: StrictBool | None = None
    tried: StrictBool | None = None


def lock_user(db, user):
    # Serialize updates across devices, including the first edit of a save.
    db.query(User.id).filter_by(id=user.id).with_for_update().one()


@router.patch("/reels/{reel_id}", dependencies=writes)
def edit_reel(reel_id: int, edit: ReelEdit, user: User = Depends(require_user), db: Session = Depends(get_db)):
    lock_user(db, user)
    reel = get_owned_reel(db, user, reel_id)
    row = db.get(ReelPersonal, (user.id, reel.id)) or ReelPersonal(user_id=user.id, reel_id=reel.id)
    if edit.done is not None or edit.kept is not None:
        step = next((s for s in personal_data(reel.action_items, row)["steps"] if s["key"] == edit.step_key), None)
        if not step:
            raise HTTPException(409, "Steps changed. Refresh your vault.")
        states = dict(row.steps or {})
        state = {k: step[k] for k in ("text", "done", "kept")}
        if edit.done is not None:
            state["done"] = edit.done
        if edit.kept is not None:
            state["kept"] = edit.kept
        if state["kept"] or state["done"]:
            states[edit.step_key] = state
        else:
            states.pop(edit.step_key, None)
        row.steps = states
    if edit.note is not None:
        if "\x00" in edit.note:
            raise HTTPException(422, "Remove null characters from your note.")
        row.note = edit.note.strip()
    if edit.favourite is not None:
        row.favourite = edit.favourite
    db.add(row)
    db.flush()
    result = personal_data(reel.action_items, row)
    db.commit()
    return result


@router.patch("/tools", dependencies=writes)
def edit_tool(edit: ToolEdit, user: User = Depends(require_user), db: Session = Depends(get_db)):
    lock_user(db, user)
    reel = get_owned_reel(db, user, edit.source_id)
    if not any(tool["key"] == edit.tool_key for tool in tools_for(reel.action_items)):
        raise HTTPException(404, "Tool not found")
    row = db.get(ToolPreference, (user.id, edit.tool_key)) or ToolPreference(user_id=user.id, tool_key=edit.tool_key)
    if edit.favourite is not None:
        row.favourite = edit.favourite
    if edit.tried is not None:
        row.tried = edit.tried
    db.add(row)
    db.flush()
    result = preferences(row)
    db.commit()
    return result
