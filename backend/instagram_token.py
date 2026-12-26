"""Renew Instagram Login credentials independently of reel processing.

The Render secret is the bootstrap token and encryption key material. Rotating that
secret starts a separate chain. Never log URLs, responses or exception messages.
"""
import base64
import datetime as dt
import hashlib
import http.client
import json
from urllib.parse import urlencode

from cryptography.fernet import Fernet
from sqlalchemy.exc import IntegrityError

from backend.config import settings
from backend.database import SessionLocal
from backend.models import InstagramCredential

FIRST_REFRESH = dt.timedelta(hours=25)
CHECK_INTERVAL = dt.timedelta(hours=12)
RETRY = dt.timedelta(hours=3)
LEASE = dt.timedelta(minutes=2)
_active = (None, None)


def _now():
    return dt.datetime.utcnow()


def _key(seed):
    return hashlib.sha256(b"reeldex/instagram/id/" + seed.encode()).hexdigest()


def _cipher(seed):
    # The seed is a high-entropy OAuth credential, never a user's password.
    key = hashlib.sha256(b"reeldex/instagram/encryption/" + seed.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def current_token():
    seed = settings.INSTAGRAM_PAGE_ACCESS_TOKEN
    cached_seed, token = _active
    return token if seed and cached_seed == seed else seed


def _read(row, seed):
    if row.encrypted_token:
        return _cipher(seed).decrypt(row.encrypted_token.encode()).decode()
    return seed


def _graph(token, refresh):
    # Meta requires the token in the refresh query. Avoid logging HTTP clients
    # and redirects so that the URL cannot appear in routine request logs.
    headers = {}
    if refresh:
        path = "/refresh_access_token?" + urlencode({
            "grant_type": "ig_refresh_token", "access_token": token,
        })
    else:
        path = "/me?fields=id"
        headers["Authorization"] = f"Bearer {token}"
    conn = http.client.HTTPSConnection("graph.instagram.com", timeout=12)
    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        data = json.loads(response.read(65536))
        if response.status != 200 or not isinstance(data, dict) or "error" in data:
            error = data.get("error") if isinstance(data, dict) else None
            code = error.get("code") if isinstance(error, dict) else None
            print(f"[Instagram Token] HTTP {response.status}, Meta code {code if isinstance(code, int) else 'unknown'}")
            raise ValueError("Instagram rejected credential check")
        return data
    finally:
        conn.close()


def _get_or_create(db, seed, now):
    key = _key(seed)
    row = db.get(InstagramCredential, key)
    if row is None:
        row = InstagramCredential(seed_id=key, refresh_at=now + FIRST_REFRESH, next_check=now)
        db.add(row)
        try:
            db.commit()
        except IntegrityError:  # A second worker started at the same time.
            db.rollback()
            row = db.get(InstagramCredential, key)
            if row is None:
                raise
    return row


def sync_token():
    """Restore the latest committed token before the first webhook after a restart."""
    global _active
    seed = settings.INSTAGRAM_PAGE_ACCESS_TOKEN
    if seed:
        with SessionLocal() as db:
            row = db.get(InstagramCredential, _key(seed))
            if row:
                _active = (seed, _read(row, seed))


def maintain_token():
    """Run at startup and every ten minutes. Only one worker contacts Meta per check."""
    global _active
    seed = settings.INSTAGRAM_PAGE_ACCESS_TOKEN
    if not seed:
        return
    now = _now()
    with SessionLocal() as db:
        row = _get_or_create(db, seed, now)
        token = _read(row, seed)
        _active = (seed, token)
        if row.next_check > now:
            return
        # Commit the lease before contacting Meta so no DB lock spans an HTTP call.
        due = row.refresh_at
        refresh = due <= now
        key = row.seed_id
        lease = now + LEASE
        rows = db.query(InstagramCredential).filter(InstagramCredential.seed_id == key)
        claimed = rows.filter(InstagramCredential.next_check <= now).update(
            {"next_check": lease}, synchronize_session=False)
        db.commit()
        if not claimed:
            return
        updates = {}
        try:
            data = _graph(token, refresh)
            if refresh:
                new_token = data.get("access_token")
                lifetime = int(data["expires_in"])
                if not isinstance(new_token, str) or not new_token.strip() or lifetime <= 0:
                    raise ValueError("Invalid renewal")
                expires = now + dt.timedelta(seconds=lifetime)
                due = now + max(FIRST_REFRESH, min(dt.timedelta(days=30), (expires - now) / 2))
                updates.update(encrypted_token=_cipher(seed).encrypt(new_token.encode()).decode(),
                               refresh_at=due, expires_at=expires)
                token = new_token
            elif not data.get("id"):
                raise ValueError("Missing account id")
        except Exception as exc:
            print(f"[Instagram Token] Check failed ({type(exc).__name__}). Retrying in 3 hours.")
            updates = {"failed": True, "next_check": now + RETRY}
        else:
            updates.update(failed=False, last_success=now, next_check=min(now + CHECK_INTERVAL, due))
        saved = rows.filter(InstagramCredential.next_check == lease).update(updates, synchronize_session=False)
        db.commit()
        if saved and not updates["failed"]:
            _active = (seed, token)
            action = "Renewed" if refresh else "Validated"
            print(f"[Instagram Token] {action}. Next renewal due {due:%Y-%m-%d %H:%M} UTC")


def healthy():
    """Expose only a success flag to the scheduled check, never credentials or ids."""
    seed = settings.INSTAGRAM_PAGE_ACCESS_TOKEN
    if not seed:
        return False
    now = _now()
    with SessionLocal() as db:
        row = db.get(InstagramCredential, _key(seed))
        return bool(row and not row.failed and row.last_success
                    and row.last_success > now - dt.timedelta(hours=26)
                    and row.refresh_at > now - dt.timedelta(hours=24)
                    and (not row.expires_at or row.expires_at > now + dt.timedelta(days=7)))
