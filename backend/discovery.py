"""Account-scoped reel sets used by smart collections, Ask Dex and rediscovery."""
import datetime
import re
from collections import Counter
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from backend.database import get_db

from backend.auth import owned_reels, get_owned_reel, require_user, rate_limit
from backend.library import tools_for, lock_user, private_response
from backend.insights import actions, category_for, display_title, reviewed_summary, tool_records
from backend.models import User, Collection, ReelItem, ReelPersonal, RevisitCount, SavedSearch, Transcript
from backend.passages import search_hits, topics


class Scope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["collection", "reel", "selection", "topic", "creator", "language", "tool", "search"]
    label: str = Field(min_length=1, max_length=350)
    id: int | None = Field(None, gt=0)
    ids: list[int] = Field(default_factory=list, max_length=5)
    key: str | None = Field(None, max_length=200)


def search_owned(db, user, query):
    rows = owned_reels(db, user).options(
        joinedload(ReelItem.transcript), joinedload(ReelItem.collection),
    ).order_by(ReelItem.created_at.desc()).all()
    notes = dict(db.query(ReelPersonal.reel_id, ReelPersonal.note).filter_by(user_id=user.id).all())

    def documents():
        for reel in rows:
            t = reel.transcript
            summary = reviewed_summary(t.summary, t.full_text) if t else ""
            yield {"id": reel.id, "title": reel.title, "author": reel.author_handle or reel.author, "note": notes.get(reel.id),
                   "caption": reel.caption, "slides": reel.slides,
                   "category": category_for(reel.category, reel.title, reel.tags, summary),
                   "tags": reel.tags, "action_items": list(actions(reel.action_items, t.full_text if t else "")),
                   "music_tracks": reel.music_tracks,
                   "collection_name": reel.collection.name if reel.collection else None,
                   "full_text": t.full_text if t else "", "segments": t.segments if t else [],
                   "summary": summary}
    return search_hits(documents(), query)


def creator(handle, author):
    raw = handle if handle is not None else author or ""
    if not re.fullmatch(r"@?[a-zA-Z0-9._]{1,30}", raw) or raw.lower() in ("unknown", "instagram", "user"):
        return ""
    if handle is None and raw.lower() != raw and not re.search(r"[@._0-9]", raw):
        return ""
    return raw.lstrip("@").lower()


def scoped_reels(db, user, scope):
    """Always start from ownership and resolve live membership again on each turn."""
    rows = owned_reels(db, user)
    if scope is None:
        return rows
    missing = HTTPException(404, "This source is no longer available. Choose another scope.")
    if scope.kind in ("reel", "selection"):
        ids = set(scope.ids if scope.kind == "selection" else [scope.id])
        if None in ids or (scope.kind == "selection" and len(ids) < 2):
            raise HTTPException(422, "Choose a reel or select two to five different reels.")
        subset = rows.filter(ReelItem.id.in_(ids), ReelItem.status == "completed")
        if subset.count() != len(ids):
            raise missing
        return subset
    if scope.kind == "collection":
        if not db.query(Collection.id).filter_by(user_id=user.id, id=scope.id).first():
            raise missing
        return rows.filter(ReelItem.collection_id == scope.id)
    if scope.kind == "search":
        saved = db.query(SavedSearch).filter_by(user_id=user.id, id=scope.id).first()
        if not saved:
            raise missing
        ids = [hit["id"] for hit in search_owned(db, user, saved.query)]
        return rows.filter(ReelItem.id.in_(ids))
    if not scope.key:
        raise missing
    if scope.kind == "language":
        return rows.outerjoin(ReelItem.transcript).filter(func.coalesce(Transcript.language, "en") == scope.key)
    if scope.kind == "topic":
        fields = rows.outerjoin(ReelItem.transcript).with_entities(
            ReelItem.id, ReelItem.category, ReelItem.title, ReelItem.tags, Transcript.summary)
        ids = [r.id for r in fields if category_for(r.category, r.title, r.tags, r.summary) == scope.key]
    elif scope.kind == "creator":
        ids = [r.id for r in rows.with_entities(ReelItem.id, ReelItem.author_handle, ReelItem.author)
               if creator(r.author_handle, r.author) == scope.key]
    elif scope.kind == "tool":
        fields = rows.outerjoin(ReelItem.transcript).with_entities(
            ReelItem.id, ReelItem.action_items, func.substr(Transcript.full_text, 1, 512).label("intro"))
        ids = [r.id for r in fields if any(scope.key in (t["key"], legacy)
                                          for t, legacy in tool_records(r.action_items, r.intro))]
    else:
        raise missing
    return rows.filter(ReelItem.id.in_(ids))


STOP = set("about after before check click content could creator example first follow instagram "
           "learn people please really right share should something start these thing things those "
           "today using video watch where which would going their there every".split())


def related(db, user, reel_id):
    # Bounded excerpts keep this independent of media downloads and transcription services.
    rows = owned_reels(db, user).outerjoin(ReelItem.transcript).filter(ReelItem.status == "completed").with_entities(
        ReelItem.id, ReelItem.shortcode, ReelItem.reel_url, ReelItem.title, ReelItem.category,
        ReelItem.action_items, ReelItem.tags, func.substr(Transcript.full_text, 1, 2600).label("spoken"),
        func.substr(Transcript.summary, 1, 500).label("summary"))
    entries, frequency = {}, Counter()
    for row in rows:
        tools = {t["key"]: t["name"] for t in tools_for(row.action_items, row.spoken)}
        tags = {s.strip("# ").casefold() for s in row.tags or [] if isinstance(s, str) and len(s.strip("# ")) >= 3}
        words = {w for w in topics(" ".join([row.title or "", row.spoken or "", row.summary or ""]))
                 if len(w) >= 5 and w not in STOP and not w.isnumeric()}
        frequency.update(words)
        entries[row.id] = (row, tools, tags, words)
    if reel_id not in entries:
        return []
    ref, ref_tools, ref_tags, ref_words = entries[reel_id]
    ref_category = category_for(ref.category, ref.title, ref.tags, ref.summary)
    ranked = []
    for row, tools, tags, words in entries.values():
        if row.id == ref.id:
            continue
        matches = sorted(tools.keys() & ref_tools.keys())
        common = sorted((tags & ref_tags) - STOP - {"reels", "viral", "trending", "explore", "fyp"})
        rare = sorted((w for w in words & ref_words if frequency[w] <= max(2, len(entries) * .25)),
                      key=lambda w: (frequency[w], w))
        same = category_for(row.category, row.title, row.tags, row.summary) == ref_category
        if matches:
            reason = "Both mention " + tools[matches[0]]
        elif common and (same or rare or len(common) >= 2):
            reason = "Shared topic · " + common[0]
        elif len(rare) >= (2 if same else 3):
            reason = "Both discuss " + " and ".join(rare[:2])
        else:
            continue
        score = 6 * len(matches) + 3 * len(common) + min(len(rare), 5) + int(same)
        ranked.append((score, row.id, row, reason))

    seen, results = {ref.shortcode or ref.reel_url}, []
    for _, _, row, reason in sorted(ranked, reverse=True):
        identity = row.shortcode or row.reel_url
        if identity in seen:
            continue
        seen.add(identity)
        results.append({"id": row.id, "title": display_title(row.title, row.summary) or "Saved reel", "reason": reason})
        if len(results) == 3:
            break
    return results


router = APIRouter(prefix="/discovery", dependencies=[Depends(private_response)])
writes = [Depends(rate_limit("discovery", 120, 60))]


class SearchInput(BaseModel):
    query: str = Field(min_length=1, max_length=200)


@router.post("/searches", dependencies=writes)
def save_search(body: SearchInput, db: Session = Depends(get_db), user: User = Depends(require_user)):
    text = body.query.strip()
    if not text or "\x00" in text:
        raise HTTPException(422, "Enter a search.")
    lock_user(db, user)
    searches = db.query(SavedSearch).filter_by(user_id=user.id)
    saved = searches.filter_by(query=text).first()
    if not saved:
        if searches.count() >= 50:
            raise HTTPException(409, "Remove a saved search first. You can keep up to 50.")
        saved = SavedSearch(user_id=user.id, query=text)
        db.add(saved)
        db.commit()
    return {"id": saved.id, "query": saved.query}


@router.delete("/searches/{search_id}", dependencies=writes)
def remove_search(search_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    if not db.query(SavedSearch).filter_by(id=search_id, user_id=user.id).delete():
        raise HTTPException(404, "Search not found.")
    db.commit()
    return {"success": True}


@router.post("/reels/{reel_id}/{action}", dependencies=writes)
def remember(reel_id: int, action: Literal["visit", "dismiss", "snooze", "restore"],
             db: Session = Depends(get_db), user: User = Depends(require_user)):
    lock_user(db, user)
    get_owned_reel(db, user, reel_id)
    row = db.get(ReelPersonal, (user.id, reel_id)) or ReelPersonal(user_id=user.id, reel_id=reel_id)
    now = datetime.datetime.utcnow()
    if action == "visit":
        # Only the detail sheet reports a visit. A first open is not a revisit.
        if row.opened_at is not None:
            minute = now.replace(second=0, microsecond=0)
            bucket = db.get(RevisitCount, (user.id, reel_id, minute))
            if bucket:
                bucket.count += 1
            else:
                db.add(RevisitCount(user_id=user.id, reel_id=reel_id, minute=minute))
        row.opened_at = now
    else:
        row.dismissed = action == "dismiss"
        row.snoozed_until = now + datetime.timedelta(days=7) if action == "snooze" else None
    db.add(row)
    db.commit()
    return {"related": related(db, user, reel_id) if action == "visit" else []}
