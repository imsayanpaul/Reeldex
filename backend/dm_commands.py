"""Commands are scoped to the authenticated webhook sender. No AI or public search."""
from collections import Counter
from datetime import datetime, timedelta
import random
import re

from sqlalchemy import func

from backend.auth import owned_reels
from backend.discovery import search_owned
from backend.instagram_bot import extract_reel_urls_from_text
from backend.library import lock_user, tools_for
from backend.models import ReelItem, ReelPersonal, Transcript, WebhookEvent
from backend.insights import display_title

COMMAND = re.compile(r"/?(latest|random|stats|tools|help|search|note|menu|cancel)(?:\s+(.+))?", re.I | re.S)
HELP = ("ReelDex commands\nlatest · last 3 saves\nsearch <words> · find a reel\ntools · top tools\n"
        "random · revisit one\nstats · vault totals\nhelp · this list\n\n"
        "Add a note with a reel, reply to its share with “note …”, or send “note #123 your text”.")
CHOOSE = "Which reel? Send “latest” for reel numbers, then “note #123 your text”. I haven’t saved a note."


def interpret(action, text, pending, reply_mid):
    """Only a recognized button can start a note. Never guess a reel from recency."""
    if action and action.startswith("note:"):
        return "prompt", action
    command = action or text
    parsed = COMMAND.fullmatch(command)
    if parsed and (not pending or not parsed[2] or parsed[1].lower() in ("search", "note")):
        cmd = parsed[1].lower()
        if cmd == "cancel":
            return "text", "Cancelled." if pending else "Nothing pending."
        if cmd == "menu":
            return "command", "help"
        if cmd == "search" and not parsed[2]:
            return "prompt", "search"
        return "command", command
    if pending and text and not reply_mid and not re.search(r"https?://|www\.|^/|^rm_", text, re.I):
        if pending == "search":
            return "command", f"search {text}"
        if pending.startswith("note:"):
            return "command", f"note #{pending.split(':')[1]} {text}"
    return None


def recent(timestamp):
    if timestamp is None:
        return True  # Some webhook envelopes do not include a timestamp.
    try:
        value = float(timestamp)
        sent = datetime.utcfromtimestamp(value / 1000 if value > 1e11 else value)
        return -timedelta(minutes=5) <= datetime.utcnow() - sent < timedelta(hours=24)
    except (ValueError, OSError, TypeError, OverflowError):
        return False


def append_note(db, user, reel_id, body):
    if not body or not body.strip() or "\x00" in body:
        return "Include a note after the reel number, like “note #123 try this later”."
    lock_user(db, user)
    row = db.get(ReelPersonal, (user.id, reel_id)) or ReelPersonal(user_id=user.id, reel_id=reel_id)
    combined = ((row.note or "") + "\n" + body.strip()).strip()
    if len(combined) > 2000:
        return "Note not saved. Shorten it so the combined note fits in 2,000 characters."
    row.note = combined
    db.add(row)
    return None


def accompanying_note(text):
    for url in extract_reel_urls_from_text(text):
        text = text.replace(url, "")
    text = text.strip()
    return re.sub(r"^/?note(?:\s*:\s*|\s+)", "", text, flags=re.I).strip()


def bind_share(db, user, mid, reel, note):
    if mid:
        db.query(WebhookEvent).filter_by(mid=mid[:255]).update({"reel_id": reel.id})
    problem = append_note(db, user, reel.id, note) if note else None
    db.commit()
    return problem


def command_reply(db, user, message, reply_mid, vault_link):
    parsed = COMMAND.fullmatch(message)
    if not parsed:
        return None
    cmd, arg = parsed[1].lower(), (parsed[2] or "").strip()
    query = owned_reels(db, user)
    target = None
    if cmd == "note":
        explicit = re.fullmatch(r"#([1-9]\d{0,8})\s+(.+)", arg, re.S)
        if explicit:
            target, arg = int(explicit[1]), explicit[2]
        elif reply_mid:
            event = db.get(WebhookEvent, reply_mid[:255])
            if event and event.created_at > datetime.utcnow() - timedelta(days=7):
                target = event.reel_id
        if not target or not query.filter(ReelItem.id == target).first():
            return CHOOSE
        problem = append_note(db, user, target, arg)
        if problem:
            return problem
        db.commit()
        text = f"Private note added to reel #{target}."
    elif cmd == "help":
        text = HELP
    elif cmd in ("tools", "stats"):
        items = query.filter(ReelItem.status == "completed").outerjoin(ReelItem.transcript).with_entities(
            ReelItem.action_items, func.substr(Transcript.full_text, 1, 512).label("intro")).all()
        counts = Counter(t["name"] for row in items for t in tools_for(row.action_items, row.intro))
        if cmd == "stats":
            text = f"{query.count()} saved · {len(items)} ready · {len(counts)} unique tools"
        else:
            text = "\n".join(f"• {name[:48]} · {count}" for name, count in counts.most_common(5)) or "No tools found yet."
    else:
        fields = query.outerjoin(ReelItem.transcript).with_entities(ReelItem.id, ReelItem.title, Transcript.summary)
        if cmd == "search":
            if not arg:
                return "Try “search design tools” or another phrase from a reel."
            ids = [h["id"] for h in search_owned(db, user, arg[:200])[:3]]
            found = {r.id: r for r in fields.filter(ReelItem.id.in_(ids))}
            rows = [found[i] for i in ids if i in found]
        elif cmd == "random":
            options = fields.filter(ReelItem.status == "completed").all()
            rows = [random.choice(options)] if options else []
        else:
            rows = fields.order_by(func.coalesce(ReelItem.saved_at, ReelItem.created_at).desc(),
                                   ReelItem.id.desc()).limit(3).all()
        text = "\n".join(f"#{r.id} · {(display_title(r.title, r.summary) or 'Saved reel')[:78]}" for r in rows)
        if len(rows) == 1:
            target = rows[0].id
        if not rows:
            text = "No matching reels." if cmd == "search" else "Share a reel here to get started."
    return f"{text[:650]}\n\n{vault_link(user, target)}"
