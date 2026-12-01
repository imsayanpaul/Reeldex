"""Instagram's spam limit for the bot's DMs.

When Instagram answers a send with error 368 ("We limit how often you can post..."), the
bot account is temporarily blocked from messaging. Sending more only makes the block
longer, so every worker stops replying until a shared pause runs out. Replies that
couldn't go out are caught up afterwards (see routes.send_missed_replies).
"""
import datetime
from typing import Optional

BLOCK_CODES = {368}  # Instagram's "action blocked" for spam-like activity
FIRST_PAUSE = datetime.timedelta(hours=2)
LONGEST_PAUSE = datetime.timedelta(hours=24)
# Instagram only lets a business reply within 24 hours of the person's last message
REPLY_WINDOW = datetime.timedelta(hours=23)

_UNTIL = "dm_paused_until"
_LENGTH = "dm_pause_hours"


def _now():
    return datetime.datetime.utcnow()


def _read(db, key) -> Optional[str]:
    from backend.models import BotSetting
    row = db.get(BotSetting, key)
    return row.value if row else None


def _write(db, key, value: str):
    from backend.models import BotSetting
    row = db.get(BotSetting, key)
    if row:
        row.value = value
    else:
        db.add(BotSetting(key=key, value=value))


def paused_until() -> Optional[datetime.datetime]:
    """When replies may resume, or None if they aren't paused."""
    from backend.database import SessionLocal
    db = SessionLocal()
    try:
        raw = _read(db, _UNTIL)
        until = datetime.datetime.fromisoformat(raw) if raw else None
        return until if until and until > _now() else None
    except Exception as error:
        print(f"[DM Pause] Couldn't read the pause: {type(error).__name__}")
        return None
    finally:
        db.close()


def is_paused() -> bool:
    return paused_until() is not None


def record_block() -> datetime.datetime:
    """Instagram blocked a send: pause every reply. A block soon after the last pause
    ended doubles the pause (up to a day), since Instagram is still unhappy."""
    from backend.database import SessionLocal
    db = SessionLocal()
    try:
        now = _now()
        last_until = _read(db, _UNTIL)
        last_hours = float(_read(db, _LENGTH) or 0)
        recent = last_until and now - datetime.datetime.fromisoformat(last_until) < datetime.timedelta(hours=24)
        length = min(datetime.timedelta(hours=last_hours * 2), LONGEST_PAUSE) if recent and last_hours else FIRST_PAUSE
        until = now + length
        _write(db, _UNTIL, until.isoformat())
        _write(db, _LENGTH, str(length.total_seconds() / 3600))
        db.commit()
        print(f"[DM Pause] Instagram blocked our replies (error 368). Pausing all DMs for {length} until {until:%Y-%m-%d %H:%M} UTC")
        return until
    finally:
        db.close()
