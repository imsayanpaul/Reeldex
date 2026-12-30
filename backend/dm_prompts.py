"""One short-lived, single-use follow-up per account, shared across workers."""
from datetime import datetime, timedelta
from uuid import uuid4

from backend.auth import owned_reels
from backend.database import SessionLocal
from backend.instagram_menu import buttons
from backend.library import lock_user
from backend.models import BotSetting, ReelItem

TTL = timedelta(minutes=5)


def key_for(user):
    return f"dm-prompt:{user.id}"


def consume(db, user):
    """Any new message cancels the last prompt, including another button or a share."""
    key = key_for(user)
    prompt = db.query(BotSetting).filter_by(key=key).with_for_update().first()
    if prompt is None:
        return None
    action = prompt.value
    fresh = prompt.updated_at > datetime.utcnow() - TTL
    db.delete(prompt)
    db.commit()
    if fresh and not action.startswith("pending-"):
        return action
    return None


def deliver(send, sender, text, key, pending, action):
    # A failed DM must never cause someone's next message to become a private note.
    sent = send(sender, text, buttons("cancel"))
    with SessionLocal() as db:
        row = db.query(BotSetting).filter_by(key=key, value=pending)
        if sent:
            row.update({"value": action, "updated_at": datetime.utcnow()})
        else:
            row.delete()
        db.commit()


def start(db, user, action, tasks, send):
    if action == "search":
        question = "What are you looking for? Send a few words, like “design tools”."
    else:
        reel_id = int(action.split(":")[1])
        reel = owned_reels(db, user).filter_by(id=reel_id).first()
        if not reel:
            tasks.add_task(send, user.instagram_sender_id, "I can't find that reel in your vault.", buttons())
            return
        question = f"Send your private note for #{reel.id} · {(reel.title or 'Saved reel')[:80]}."
    text = question + "\n\nReply within 5 minutes or send cancel."
    pending = "pending-" + uuid4().hex
    key = key_for(user)
    lock_user(db, user)
    db.query(BotSetting).filter(BotSetting.key.startswith("dm-prompt:"),
                                BotSetting.updated_at < datetime.utcnow() - TTL).delete(synchronize_session=False)
    db.merge(BotSetting(key=key, value=pending))
    db.commit()
    tasks.add_task(deliver, send, user.instagram_sender_id, text, key, pending, action)
