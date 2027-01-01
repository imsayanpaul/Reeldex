"""Community charts use consenting accounts and a separate, reviewed public catalog."""
from collections import defaultdict
from datetime import datetime, timedelta
from threading import Lock
import re

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from backend.auth import is_admin, rate_limit, require_admin, require_user
from backend.carousel import instagram_post_data, shortcode_from_media_id
from backend.config import settings
from backend.database import SessionLocal, get_db
from backend.library import lock_user, private_response
from backend.insights import PRODUCTS, tools_for
from backend.models import DiscoverListing, DiscoverMember, DiscoverState, ReelItem, User
from backend.summarizer import CATEGORIES

router = APIRouter(prefix="/discover", dependencies=[Depends(private_response)])
MINIMUM = 5
PUBLIC_TTL = timedelta(minutes=10)
TOPICS = [*CATEGORIES, "Music / Visual"]
CODE = re.compile(r"[A-Za-z0-9_-]{5,32}")
PRODUCT_MAP = {domain: {"name": name, "url": "https://" + domain + "/", "purpose": purpose}
               for name, domain, purpose, _ in PRODUCTS}
_cache = {}
_guard = Lock()


def invalidate(db):
    # Commit together with the change. Older workers cannot serve a superseded revision.
    db.query(DiscoverState).filter_by(id=1).update(
        {DiscoverState.revision: DiscoverState.revision + 1}, synchronize_session=False)


def leave_discover(db, user_id):
    if db.query(DiscoverMember).filter_by(user_id=user_id).delete(synchronize_session=False):
        invalidate(db)


def excluded():
    return {int(n) for n in settings.DISCOVER_TEST_USER_IDS.replace(" ", "").split(",") if n.isdigit()}


def link(code):
    return f"https://www.instagram.com/reel/{code}/"


def public_author(code):
    """Metadata only, logged out. Reject missing evidence, redirects and gated posts."""
    if not CODE.fullmatch(code):
        return None
    try:
        post = instagram_post_data(code)
        owner = post["user"]
        handle = owner["username"]
        identity = post.get("code") or shortcode_from_media_id(str(post.get("pk", "")))
        if (identity != code or owner.get("is_private") is not False
                or not re.fullmatch(r"[A-Za-z0-9._]{1,30}", handle)
                or post.get("media_type") != 2 or post.get("product_type") != "clips"
                or not any(v.get("url", "").startswith("https://") for v in post.get("video_versions", []))
                or post.get("audience") not in (None, "public", "everyone")
                or any(post.get(k) or owner.get(k) for k in (
                    "is_private", "is_restricted", "is_unavailable", "is_deleted", "is_archived",
                    "is_age_restricted", "is_removed", "is_paid", "is_exclusive", "is_sensitive",
                    "is_embeds_disabled", "has_blocked_viewer", "gating_info", "sensitivity_friction_info"))):
            return None
        return handle.lower()
    except Exception:
        return None


def verify_again(code, author, lease):
    # No open database transaction while waiting on Instagram. A withdrawal wins any race.
    ok = public_author(code) == author
    with SessionLocal() as db:
        changed = db.query(DiscoverListing).filter_by(
            code=code, author=author, withdrawn=False, checking_until=lease,
        ).update({"verified": ok, "checked_at": datetime.utcnow(), "checking_until": None})
        if changed:
            invalidate(db)
        db.commit()


def schedule_checks(db, background, now):
    due = db.query(DiscoverListing).filter(
        DiscoverListing.withdrawn.is_(False), DiscoverListing.checked_at <= now - PUBLIC_TTL,
    )
    pending = due.first() is not None
    available = or_(DiscoverListing.checking_until.is_(None), DiscoverListing.checking_until <= now)
    for item in due.filter(available).order_by(DiscoverListing.checked_at).limit(3):
        lease = now + timedelta(minutes=3)
        if due.filter(available, DiscoverListing.code == item.code).update(
                {"checking_until": lease}, synchronize_session=False):
            background.add_task(verify_again, item.code, item.author, lease)
    if pending:
        db.commit()
    return pending


def contributions(db, start, end):
    saved = func.coalesce(ReelItem.saved_at, ReelItem.created_at)
    return db.query(ReelItem.shortcode, DiscoverMember.user_id).select_from(DiscoverMember).join(
        User, User.id == DiscoverMember.user_id,
    ).join(ReelItem, ReelItem.user_id == User.id).filter(
        User.instagram_sender_id.isnot(None), User.instagram_sender_id != "",
        User.id.notin_(excluded()), ReelItem.source.in_(["instagram_dm", "web_ui"]),
        ReelItem.status == "completed", ReelItem.shortcode.isnot(None),
        saved >= DiscoverMember.since, saved >= start, saved < end,
    )


def charts(db, month, revision, now):
    key = month, revision, settings.DISCOVER_TEST_USER_IDS
    with _guard:
        hit = _cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
    start = datetime.strptime(month, "%Y-%m")
    end = (start + timedelta(days=32)).replace(day=1)
    entries = db.query(DiscoverListing).filter(
        DiscoverListing.withdrawn.is_(False), DiscoverListing.verified.is_(True),
        DiscoverListing.checked_at > now - PUBLIC_TTL,
    ).all()
    catalog = {r.code: r for r in entries if r.category in TOPICS}
    people = defaultdict(set)
    tools = defaultdict(set)
    if catalog:
        for code, uid in contributions(db, start, min(now, end)).filter(
                ReelItem.shortcode.in_(catalog)).distinct():
            entry = catalog[code]
            people[code].add(uid)
            for tool in entry.tools:
                if tool in PRODUCT_MAP:
                    tools["All", tool].add(uid)
                    tools[entry.category, tool].add(uid)

    result = {}
    for topic in ["All", *TOPICS]:
        reels = []
        for code, savers in people.items():
            r = catalog[code]
            if len(savers) >= MINIMUM and topic in ("All", r.category):
                reels.append(dict(code=code, title=r.title, author=r.author,
                                  category=r.category, url=link(code), count=len(savers)))
        products = [dict(**PRODUCT_MAP[k], count=len(ids)) for (cat, k), ids in tools.items()
                    if cat == topic and len(ids) >= MINIMUM]
        result[topic] = {
            "reels": sorted(reels, key=lambda r: (-r["count"], r["code"]))[:5],
            "tools": sorted(products, key=lambda t: (-t["count"], t["url"]))[:5],
        }
    # Cache only displayable aggregates, never identities or below-threshold counts.
    expires = min([now + timedelta(minutes=2)] + [r.checked_at + PUBLIC_TTL for r in entries])
    with _guard:
        if len(_cache) >= 24:
            _cache.clear()
        _cache[key] = expires, result
    return result


@router.get("", dependencies=[Depends(rate_limit("discover", 80, 60))])
def discover(background: BackgroundTasks, month: str | None = Query(None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
             category: str = "All", user: User = Depends(require_user), db: Session = Depends(get_db)):
    now = datetime.utcnow()
    current = now.strftime("%Y-%m")
    month = month or current
    state = db.get(DiscoverState, 1)
    first = state.started.strftime("%Y-%m")
    if not first <= month <= current or category not in ["All", *TOPICS]:
        raise HTTPException(422, "Choose a valid Discover month and category.")
    checking = schedule_checks(db, background, now)
    data = charts(db, month, state.revision, now)[category]
    return dict(**data, month=month, first=first, current=current, categories=TOPICS,
                checking=checking, minimum=MINIMUM, admin=is_admin(user),
                linked=bool(user.instagram_sender_id), joined=bool(db.get(DiscoverMember, user.id)))


class Participation(BaseModel):
    enabled: StrictBool


@router.put("/participation", dependencies=[Depends(rate_limit("discover-join", 15, 60))])
def participate(choice: Participation, user: User = Depends(require_user), db: Session = Depends(get_db)):
    lock_user(db, user)
    if choice.enabled:
        if not user.instagram_sender_id or user.id in excluded():
            raise HTTPException(403, "Participation requires an eligible linked Instagram account.")
        if not db.get(DiscoverMember, user.id):
            db.add(DiscoverMember(user_id=user.id))
            invalidate(db)
    else:
        leave_discover(db, user.id)
    db.commit()
    return {"joined": choice.enabled}


moderators = [Depends(require_admin), Depends(rate_limit("discover-review", 20, 60))]


@router.get("/review", dependencies=moderators)
def review(db: Session = Depends(get_db)):
    listings = db.query(DiscoverListing).order_by(DiscoverListing.checked_at.desc()).all()
    return {"listings": [dict(code=r.code, title=r.title, withdrawn=r.withdrawn, verified=r.verified,
                              category=r.category, tools=r.tools, author=r.author) for r in listings],
            "products": PRODUCT_MAP}


@router.post("/candidates", dependencies=moderators)
def candidates(db: Session = Depends(get_db)):
    # Only on explicit admin request. Never expose a private/unverified shortcode.
    now = datetime.utcnow()
    n = func.count(func.distinct(DiscoverMember.user_id))
    codes = contributions(db, now - timedelta(days=62), now).filter(
        ~ReelItem.shortcode.in_(db.query(DiscoverListing.code)),
    ).with_entities(ReelItem.shortcode).group_by(ReelItem.shortcode).having(
        n >= MINIMUM).order_by(n.desc(), ReelItem.shortcode).limit(5).all()
    db.commit()
    return [{"code": code, "author": author} for code, in codes if (author := public_author(code))]


class Review(BaseModel):
    code: str = Field(pattern=r"^[a-zA-Z0-9_-]{5,32}$")
    title: str = Field(min_length=1, max_length=120)
    category: str
    tools: list[str] = Field(default_factory=list, max_length=20)
    suitable: StrictBool


@router.put("/review", dependencies=moderators)
def approve(item: Review, db: Session = Depends(get_db)):
    if (not item.suitable or item.category not in TOPICS or not item.title.strip()
            or re.search(r"(?i)https?:|www\.|token=|rm_|@|[\x00-\x1f]", item.title)):
        raise HTTPException(422, "Confirm suitability and enter a public title without links or handles.")
    tools = [tool["key"] for tool in tools_for([{"type": "tool", "text": t} for t in item.tools])]
    if any(t not in PRODUCT_MAP for t in tools):
        raise HTTPException(422, "Choose tools from the public catalog.")
    db.commit()
    author = public_author(item.code)
    if not author:
        raise HTTPException(422, "Could not verify a public, unrestricted Instagram reel. No approval saved.")
    listing = db.get(DiscoverListing, item.code, with_for_update=True) or DiscoverListing(code=item.code)
    listing.title, listing.author, listing.category = item.title.strip(), author, item.category
    listing.tools, listing.checked_at, listing.verified = tools, datetime.utcnow(), True
    listing.withdrawn, listing.checking_until = False, None
    db.add(listing)
    invalidate(db)
    db.commit()
    return {"approved": True}


@router.delete("/review/{code}", dependencies=moderators)
def withdraw(code: str, db: Session = Depends(get_db)):
    if not CODE.fullmatch(code):
        raise HTTPException(422, "Invalid shortcode.")
    listing = db.get(DiscoverListing, code, with_for_update=True) or DiscoverListing(code=code)
    listing.withdrawn, listing.verified, listing.checking_until = True, False, None
    db.add(listing)
    invalidate(db)
    db.commit()
    return {"withdrawn": True}
