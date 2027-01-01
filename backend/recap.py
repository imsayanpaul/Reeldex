"""Private monthly rollups. Use summary metadata, never speech, notes, links or media."""
import calendar
from collections import Counter
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.auth import owned_reels, rate_limit, require_user
from backend.database import get_db
from backend.discovery import creator
from backend.library import private_response, tools_for
from backend.models import ReelItem, RevisitCount, Transcript, User
from backend.insights import category_for

router = APIRouter(dependencies=[Depends(private_response)])
UTC = timezone.utc


def utc(local):
    return local.astimezone(UTC).replace(tzinfo=None)


def period(month, zone, now):
    """Use local calendar boundaries, including daylight saving and fractional offsets."""
    try:
        tz = ZoneInfo(zone)
        today = now.astimezone(tz)
        start = datetime.strptime(month or today.strftime("%Y-%m"), "%Y-%m").replace(tzinfo=tz)
        if start.year < 2000 or start > today:
            raise ValueError
    except (ZoneInfoNotFoundError, ValueError, OverflowError):
        raise HTTPException(422, "Choose a valid time zone and a month up to today.")
    previous = (start - timedelta(days=1)).replace(day=1)
    following = (start + timedelta(days=32)).replace(day=1)
    ongoing = today < following
    end = today if ongoing else following
    previous_end = start
    comparable_end = end
    if ongoing:
        # March 31 vs February, for example, compares the first 28/29 days of each.
        elapsed = today - start
        span = min(elapsed, start - previous)
        previous_end = previous + span
        comparable_end = start + span
    return start, end, previous, previous_end, comparable_end, ongoing


def ranked(counts):
    return [{"name": key, "count": n} for key, n in counts.most_common()]


def summarise(rows, zone):
    creators, categories, tools = Counter(), Counter(), {}
    days = Counter()
    for r in rows:
        days[r.saved.replace(tzinfo=UTC).astimezone(zone).day] += 1
        categories[category_for(r.category, r.title, r.tags, r.summary)] += 1
        handle = creator(r.author_handle, r.author)
        if handle:
            creators[handle] += 1
        # tools_for already resolves aliases and deduplicates each source.
        for tool in tools_for(r.action_items):
            entry = tools.setdefault(tool["key"], {"name": tool["name"], "sources": []})
            entry["sources"].append(r.id)
    top_tools = sorted(tools.values(), key=lambda item: (-len(item["sources"]), item["name"].casefold()))
    return {
        "counts": {"saves": len(rows), "tools": len(tools), "creators": len(creators), "topics": len(categories)},
        "tools": top_tools, "creators": ranked(creators), "topics": ranked(categories),
        "days": days, "ids": [r.id for r in rows],
    }


def build_recap(db, user, month, zone, now):
    start, end, previous, previous_end, comparable_end, ongoing = period(month, zone, now)
    saved = func.coalesce(ReelItem.saved_at, ReelItem.created_at)
    owned = owned_reels(db, user)
    earliest = owned.with_entities(func.min(saved)).scalar()
    tz = start.tzinfo
    current_start, current_end = utc(start), utc(end)
    prior_cutoff, cutoff = utc(previous_end), utc(comparable_end)
    rows = owned.outerjoin(ReelItem.transcript).with_entities(
        ReelItem.id, saved.label("saved"), ReelItem.author_handle, ReelItem.author,
        ReelItem.category, ReelItem.action_items, ReelItem.title, ReelItem.tags, Transcript.summary,
    ).filter(saved >= utc(previous), saved < current_end).order_by(saved.desc(), ReelItem.id.desc()).all()
    selected = [r for r in rows if r.saved >= current_start]
    summary = summarise(selected, tz)
    comparison = None
    if earliest and earliest < prior_cutoff:
        baseline = summarise([r for r in rows if r.saved < prior_cutoff], tz)["counts"]
        comparable = summary["counts"] if cutoff == current_end else summarise(
            [r for r in selected if r.saved < cutoff], tz)["counts"]
        comparison = {
            "previous": baseline, "current": comparable,
            "full_days": (comparable_end - start).days if comparable_end < end else None,
        }

    # Revisits can be to older saves. Limit by the date of the repeat open.
    total = func.sum(RevisitCount.count)
    repeats = owned.join(RevisitCount, RevisitCount.reel_id == ReelItem.id).with_entities(
        ReelItem.id, total.label("count"),
    ).filter(RevisitCount.user_id == user.id, RevisitCount.minute >= current_start,
             RevisitCount.minute < current_end).group_by(ReelItem.id).order_by(total.desc(), ReelItem.id).all()
    return {
        **summary, "comparison": comparison, "month": start.strftime("%Y-%m"),
        "current_month": now.astimezone(tz).strftime("%Y-%m"), "zone": zone, "ongoing": ongoing,
        "first_month": earliest.replace(tzinfo=UTC).astimezone(tz).strftime("%Y-%m") if earliest else None,
        "days_in_month": calendar.monthrange(start.year, start.month)[1],
        "through_day": end.day if ongoing else None,
        "revisits": [{"id": r.id, "count": r.count} for r in repeats],
    }


@router.get("/recap", dependencies=[Depends(rate_limit("recap", 90, 60))])
def recap(month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
          zone: str = Query("UTC", min_length=1, max_length=80),
          user: User = Depends(require_user), db: Session = Depends(get_db)):
    return build_recap(db, user, month, zone, datetime.now(UTC))
