"""Private annotations and directories derived from the current user's saves."""
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from backend.auth import get_owned_reel, owned_reels, require_user, rate_limit
from backend.database import get_db
from backend.insights import actions, category_for, display_title, key_for, reviewed_summary, tool_records, tools_for
from backend.models import ReelItem, ReelPersonal, SavedSearch, ToolPreference, Transcript, User


def private_response(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(prefix="/library", dependencies=[Depends(private_response)])
writes = [Depends(rate_limit("library-edit", 180, 60))]


def personal_data(items, personal, speech=""):
    saved = dict(personal.steps or {}) if personal else {}
    occurrences = Counter()
    steps = []
    for action in actions(items, speech=speech):
        if action["type"] != "step":
            continue
        text = action["text"]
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


def _directory_rows(db, user):
    # Only numbered lists need source text for checking the boundaries of each explanation.
    numbered = case((Transcript.full_text.ilike("%number %"), Transcript.full_text)).label("numbered")
    return owned_reels(db, user).outerjoin(ReelItem.transcript).with_entities(
        ReelItem.id, ReelItem.action_items, ReelItem.category, ReelItem.title, ReelItem.tags, Transcript.summary,
        numbered, func.substr(Transcript.full_text, 1, 512).label("intro"),
    ).order_by(ReelItem.created_at.desc(), ReelItem.id.desc())


def directory_tools(rows, prefs, only=None):
    """Merge each user's old name-based preferences until they edit the new identity."""
    tools = {}
    for reel in rows:
        for tool, legacy in tool_records(reel.action_items, reel.intro):
            key = tool["key"]
            if only and key != only:
                continue
            if key not in tools:
                tools[key] = dict(**tool, **preferences(prefs.get(key)), sources=[],
                                  category=category_for(reel.category, reel.title, reel.tags, reel.summary),
                                  context=display_title(reel.title, reviewed_summary(reel.summary, reel.numbered)))
            current = tools[key]
            if key not in prefs and legacy in prefs:
                for field, value in preferences(prefs[legacy]).items():
                    current[field] |= value
            if not current["purpose"] and tool["purpose"]:
                current["purpose"] = tool["purpose"]
            if not current["sources"] or current["sources"][-1] != reel.id:
                current["sources"].append(reel.id)
    return tools


@router.get("")
def library(user: User = Depends(require_user), db: Session = Depends(get_db)):
    notes = {r.reel_id: r for r in db.query(ReelPersonal).filter_by(user_id=user.id)}
    prefs = {r.tool_key: r for r in db.query(ToolPreference).filter_by(user_id=user.id)}
    rows = _directory_rows(db, user).all()
    tools = directory_tools(rows, prefs)
    reels = {r.id: personal_data(r.action_items, notes.get(r.id), r.numbered) for r in rows}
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
    speech = reel.transcript.full_text if reel.transcript else ""
    if edit.done is not None or edit.kept is not None:
        step = next((s for s in personal_data(reel.action_items, row, speech)["steps"] if s["key"] == edit.step_key), None)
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
    result = personal_data(reel.action_items, row, speech)
    db.commit()
    return result


@router.patch("/tools", dependencies=writes)
def edit_tool(edit: ToolEdit, user: User = Depends(require_user), db: Session = Depends(get_db)):
    lock_user(db, user)
    reel = get_owned_reel(db, user, edit.source_id)
    speech = reel.transcript.full_text if reel.transcript else ""
    if not any(tool["key"] == edit.tool_key for tool in tools_for(reel.action_items, speech)):
        raise HTTPException(404, "Tool not found")
    row = db.get(ToolPreference, (user.id, edit.tool_key))
    if row is None:
        prefs = {r.tool_key: r for r in db.query(ToolPreference).filter_by(user_id=user.id)
                 if r.tool_key.startswith("name-")}
        previous = directory_tools(_directory_rows(db, user), prefs, edit.tool_key).get(edit.tool_key) if prefs else None
        row = ToolPreference(user_id=user.id, tool_key=edit.tool_key,
                             favourite=bool(previous and previous["favourite"]), tried=bool(previous and previous["tried"]))
    if edit.favourite is not None:
        row.favourite = edit.favourite
    if edit.tried is not None:
        row.tried = edit.tried
    db.add(row)
    db.flush()
    result = preferences(row)
    db.commit()
    return result
