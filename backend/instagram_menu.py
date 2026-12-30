"""Instagram DM controls. Payloads never contain a private link or account token."""
import os
import re

import httpx

from backend.instagram_token import current_token

MENU = {
    "latest": "📚 Latest reels",
    "search": "🔍 Search",
    "tools": "🛠 My tools",
    "random": "🎲 Surprise me",
    "stats": "📊 My stats",
    "help": "❓ Help",
}
LABELS = {**MENU, "cancel": "Cancel", "note": "📝 Add note", "menu": "Menu"}
PREFIX = "reeldex:"


class MenuError(Exception):
    """Only include safe Graph API error codes in logs."""


def action_for(payload):
    if not isinstance(payload, str) or not payload.startswith(PREFIX):
        return None
    action = payload[len(PREFIX):]
    if action in (*MENU, "cancel", "menu") or re.fullmatch(r"note:[1-9][0-9]{0,8}", action):
        return action
    return None


def buttons(*actions):
    return [{"content_type": "text", "title": LABELS[key.split(":")[0]], "payload": PREFIX + key}
            for key in actions or MENU]


def saved_buttons(reel_id, suggestion=None):
    actions = [f"note:{reel_id}", "latest", "random", "menu"]
    if suggestion:
        actions = [suggestion] + [key for key in actions if key != suggestion]
    return buttons(*actions)


def menu_config():
    return [{"locale": "default", "composer_input_disabled": False, "call_to_actions": [
        {"type": "postback", "title": label, "payload": PREFIX + key}
        for key, label in MENU.items()
    ]}]


def install(client, username):
    """Create only an empty menu on the configured account. Never replace an existing menu."""
    def request(method, path, **kwargs):
        response = client.request(method, path, **kwargs)
        data = response.json()
        if not response.is_success or "error" in data:
            error = data.get("error", {})
            code = error.get("code")
            sub = error.get("error_subcode")
            raise MenuError(f"{method} {path.split('/')[-1]} HTTP {response.status_code} "
                            f"code={code} subcode={sub}")
        return data

    me = request("GET", "me", params={"fields": "id,username"})
    if me.get("username") != username or not str(me.get("id", "")).isdigit():
        return "account mismatch"
    path = f"{me['id']}/messenger_profile"

    def read():
        rows = request("GET", path, params={"fields": "persistent_menu", "platform": "instagram"})["data"]
        if rows == []:
            return []
        if len(rows) != 1 or not isinstance(rows[0].get("persistent_menu"), list):
            raise MenuError("Unrecognized menu response, skipped setup")
        return rows[0]["persistent_menu"]

    desired = menu_config()
    menu = read()
    if not menu:
        request("POST", path, json={"platform": "instagram", "persistent_menu": desired})
        menu = read()
    if not menu:
        return "awaiting confirmation"
    actions = menu[0].get("call_to_actions", [])
    if (len(menu) == 1 and len(actions) == len(MENU) and
            all(all(actual.get(k) == v for k, v in expected.items())
                for actual, expected in zip(actions, desired[0]["call_to_actions"]))):
        return "verified"
    return "existing menu preserved"


def setup_menu():
    """Opt-in once per account. Don't restore a manually removed menu on future restarts."""
    from backend.database import SessionLocal
    from backend.models import BotSetting
    from backend.routes import claim_message
    from datetime import timedelta

    username = os.getenv("INSTAGRAM_MENU_ACCOUNT", "").strip().lower()
    if not re.fullmatch(r"[a-z0-9_.]{1,30}", username) or not current_token():
        return
    key = "ig-menu-v1:" + username
    with SessionLocal() as db:
        if db.get(BotSetting, key) or not claim_message(db, key, window=timedelta(minutes=2)):
            return
        with httpx.Client(base_url="https://graph.instagram.com/v26.0/",
                          headers={"Authorization": f"Bearer {current_token()}"}, timeout=10) as client:
            result = install(client, username)
        if result == "verified":
            db.add(BotSetting(key=key, value="verified"))
            db.commit()
        print(f"[Instagram Menu] {result}", flush=True)
