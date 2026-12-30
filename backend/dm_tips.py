"""A short feature hint inside every fifth successful Instagram save confirmation."""
from sqlalchemy import func, update
from sqlalchemy.exc import SQLAlchemyError

from backend.models import ReelItem, User

INTERVAL = 5
TIPS = (
    ("search", "Tap Search and enter a topic, or send “search AI tools” to find saved reels."),
    ("note:{id}", "Add a private reminder to reel #{id}. Tap Add note or send “note #{id} try later”."),
    ("random", "Forgot what you saved? Tap Surprise me or send “random” to revisit a reel."),
    ("tools", "Send “tools” to see which tools come up most in your saved reels."),
    ("stats", "Send “stats” to see how many reels and tools are in your vault."),
)


def number_save(db, reel, replaced) -> bool:
    """Assign one number per completed save. Commit before contacting Instagram."""
    if (replaced or not reel.user_id or reel.status != "completed" or reel.source != "instagram_dm"
            or reel.dm_save_number is not None):
        return False
    try:
        # An atomic increment serializes simultaneous completions for this account.
        # Roll it back if a different worker already numbered the same reel.
        number = db.scalar(update(User).where(User.id == reel.user_id).values(
            dm_save_count=func.coalesce(User.dm_save_count, 0) + 1
        ).returning(User.dm_save_count))
        claimed = db.query(ReelItem).filter_by(id=reel.id, user_id=reel.user_id, dm_save_number=None).update(
            {"dm_save_number": number}, synchronize_session=False)
        if not claimed:
            db.rollback()
            return False
        db.commit()
        return True
    except SQLAlchemyError as error:
        # An optional hint must never prevent delivery of the private link.
        db.rollback()
        print(f"[DM tips] Counter unavailable: {type(error).__name__}")
        return False


def with_tip(message, reel, replace_hint=None):
    number = reel.dm_save_number
    if not number or number % INTERVAL:
        return message, None
    key, hint = TIPS[(number // INTERVAL - 1) % len(TIPS)]
    tip = f"💡 {hint.format(id=reel.id)}"
    combined = message.replace(replace_hint, tip) if replace_hint else f"{message}\n\n{tip}"
    # Leave the original link and instructions intact on long carousel replies.
    if len(combined.encode("utf-8")) > 1000:
        return message, None
    return combined, key.format(id=reel.id)
