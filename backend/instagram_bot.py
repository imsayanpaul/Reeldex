import re
import time
from urllib.parse import quote, urlsplit
import httpx
from typing import Optional, List, Dict, Any
from backend.config import settings
from backend.instagram_menu import action_for
from backend.instagram_token import current_token, sync_token

# Read lookups (usernames, post links, albums) only go to graph.instagram.com: the bot's
# token is an Instagram-login token, which graph.facebook.com rejects with a 401 every time.
LOOKUP_HOSTS = ("graph.instagram.com",)

def extract_reel_urls_from_text(text: str) -> List[str]:
    """Find all Instagram reel / post URLs in a given text message."""
    pattern = r"https?://(?:www\.)?instagram\.com/(?:reel|reels|p|share/reel)/[A-Za-z0-9_-]+/?(?:\?[^\s]*)?"
    matches = re.findall(pattern, text)
    return matches

# Sends use graph.instagram.com only: the bot's Instagram-login token is always rejected by
# graph.facebook.com (401 "Cannot parse access token").
SEND_URL = "https://graph.instagram.com/v21.0/me/messages"

# An invalid credential affects every sender. Don't try the entire backlog with it.
# A worker restart or a replacement token can resume sends immediately.
_token_backoff = (None, 0.0)


def dm_token_ready() -> bool:
    token = current_token()
    rejected_token, retry_after = _token_backoff
    return bool(token) and (token != rejected_token or time.monotonic() >= retry_after)


async def send_instagram_dm(recipient_id: str, message_text: str, quick_replies=None) -> bool:
    """Async wrapper: the send itself is the same as send_instagram_dm_sync."""
    import asyncio
    return await asyncio.to_thread(send_instagram_dm_sync, recipient_id, message_text, quick_replies)


def send_instagram_dm_sync(recipient_id: str, message_text: str, quick_replies=None) -> bool:
    """Sends a DM. False if it didn't go out, including while Instagram has us paused."""
    from backend import dm_guard
    global _token_backoff
    token = current_token()
    if not token:
        print("[Instagram Bot] Cannot reply: INSTAGRAM_PAGE_ACCESS_TOKEN is missing")
        return False
    if not dm_token_ready():
        return False
    if dm_guard.is_paused():
        print(f"[Instagram Bot] Replies paused (Instagram's spam limit); not sending to {recipient_id}")
        return False
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    payload = {"recipient": {"id": recipient_id}, "message": {"text": message_text}}
    if quick_replies:
        payload["message"]["quick_replies"] = quick_replies
    try:
        with httpx.Client() as client:
            resp = client.post(SEND_URL, json=payload, headers=headers, timeout=12.0)
            # Retry just the text only on an explicit invalid-parameter rejection.
            # Timeouts could already have delivered the link. Never retry them here.
            if quick_replies and resp.status_code == 400 and resp.json().get("error", {}).get("code") == 100:
                print("[Instagram Bot] Quick replies rejected, falling back to text")
                plain = {"recipient": payload["recipient"], "message": {"text": message_text}}
                resp = client.post(SEND_URL, json=plain, headers=headers, timeout=12.0)
    except Exception as error:
        print(f"[Instagram Bot] Send error: {type(error).__name__}")
        return False
    if resp.status_code == 200:
        print(f"[Instagram Bot] Sent DM reply to {recipient_id}")
        return True
    try:
        code = int(resp.json()["error"]["code"])
    except (ValueError, KeyError, TypeError):
        code = None
    if code == 190:
        _token_backoff = (token, time.monotonic() + 600)
        try:
            sync_token()  # another worker may have just renewed it
        except Exception as exc:
            print(f"[Instagram Token] Reload failed: {type(exc).__name__}")
        if current_token() != token:
            print("[Instagram Bot] New credential loaded. Queuing missed reply.")
            return False
        print(f"[Instagram Bot] Send failed: HTTP {resp.status_code}, Meta error 190. "
              "Replace INSTAGRAM_PAGE_ACCESS_TOKEN for the Instagram account and redeploy. "
              "This worker will retry in 10 minutes.")
        return False
    if code in dm_guard.BLOCK_CODES:
        dm_guard.record_block()
    print(f"[Instagram Bot] Send failed: HTTP {resp.status_code} - Meta error {code}")
    return False


def fetch_instagram_username(sender_id: str) -> Optional[str]:
    """The @username of someone who has messaged the account, or None.

    Webhooks only carry an Instagram-scoped id; the profile lookup turns it into a handle.
    """
    token = current_token()
    if not token or not sender_id or not str(sender_id).isdigit():
        return None
    headers = {"Authorization": f"Bearer {token}"}
    with httpx.Client() as client:
        for base in (f"https://{host}/v21.0" for host in LOOKUP_HOSTS):
            try:
                resp = client.get(f"{base}/{sender_id}", params={"fields": "username"}, headers=headers, timeout=8.0)
                if resp.status_code == 200:
                    username = (resp.json() or {}).get("username")
                    if username and re.fullmatch(r"[A-Za-z0-9._]{1,30}", username):
                        return username
                else:
                    print(f"[Instagram Bot] Username lookup {resp.status_code} via {base}: {resp.text[:200]}")
            except Exception as e:
                print(f"[Instagram Bot] Username lookup error via {base}: {e}")
    return None


async def resolve_shared_post(media_id: str) -> Optional[str]:
    """Ask Meta for the permalink when a shared post only supplies a media ID."""
    token = current_token()
    if not token or not re.fullmatch(r"[0-9]{1,20}", media_id):
        return None
    async with httpx.AsyncClient(timeout=3.0) as client:
        for host in LOOKUP_HOSTS:
            try:
                response = await client.get(
                    f"https://{host}/v21.0/{media_id}", params={"fields": "permalink"},
                    headers={"Authorization": f"Bearer {token}"},
                )
                if response.is_success:
                    urls = extract_reel_urls_from_text(response.json().get("permalink") or "")
                    if urls:
                        return urls[0]
                    print(f"[Carousel] Media lookup via {host}: no permalink")
                else:
                    print(f"[Carousel] Media lookup via {host}: HTTP {response.status_code}")
            except (httpx.HTTPError, ValueError) as error:
                print(f"[Carousel] Media lookup via {host}: {type(error).__name__}")
    return None


async def shared_message_links(message_id: str) -> List[str]:
    """Recover post links from the message when its webhook contains only a preview."""
    token = current_token()
    if not token or not isinstance(message_id, str) or not message_id or len(message_id) > 2000:
        return []
    async with httpx.AsyncClient(timeout=3.0) as client:
        for host in LOOKUP_HOSTS:
            try:
                response = await client.get(
                    f"https://{host}/v21.0/{quote(message_id, safe='')}",
                    params={"fields": "shares{link}"}, headers={"Authorization": f"Bearer {token}"},
                )
                if not response.is_success:
                    print(f"[Carousel] Message lookup via {host}: HTTP {response.status_code}")
                    continue
                shares = response.json().get("shares") or {}
                links = []
                for share in shares.get("data", []):
                    link = share.get("link")
                    if isinstance(link, str) and urlsplit(link).hostname in {"instagram.com", "www.instagram.com"}:
                        links.extend(extract_reel_urls_from_text(link.split("?")[0]))
                if links:
                    return list(dict.fromkeys(links))
                print(f"[Carousel] Message lookup via {host}: no post permalink")
            except (httpx.HTTPError, ValueError, AttributeError) as error:
                print(f"[Carousel] Message lookup via {host}: {type(error).__name__}")
    return []


def parse_webhook_payload(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Parses incoming Meta Webhook payload for Instagram messaging events.
    Supports both `entry.messaging` and `entry.changes` formats.
    """
    results = []
    
    entries = payload.get("entry", [])
    for entry in entries:
        account_id = entry.get("id") # The Instagram Business Account ID (Bot)

        # Format A: entry.messaging
        events = list(entry.get("messaging", []))
        
        # Format B: entry.changes (Instagram Webhook format)
        changes = entry.get("changes", [])
        for ch in changes:
            if ch.get("field") in ("messages", "messaging_postbacks") and "value" in ch:
                events.append(ch["value"])

        for event in events:
            # Skip delivery receipts and read receipts
            if "read" in event or "delivery" in event:
                continue

            postback = event.get("postback")
            message = postback if postback is not None else event.get("message", {})
            if not message or not isinstance(message, dict):
                continue

            # CRITICAL: Skip outgoing echo messages sent by our bot
            if (message.get("is_echo") or message.get("is_deleted") or message.get("is_self")
                    or event.get("is_echo") or event.get("app_id")):
                continue

            sender_id = str((event.get("sender") or {}).get("id") or event.get("sender_id") or "")
            if not sender_id.isascii() or not sender_id.isdigit():
                continue
            
            # CRITICAL: If the sender is our own bot/page account ID, ignore completely!
            if account_id and str(sender_id) == str(account_id):
                continue
            button = postback if postback is not None else message.get("quick_reply")
            action = None
            if button is not None:
                action = action_for(button.get("payload")) if isinstance(button, dict) else None
                if not action or not isinstance(message.get("mid"), str) or not message["mid"]:
                    continue
            text = "" if action else message.get("text") or ""
            if not action and not text.strip() and not message.get("attachments") and not message.get("is_unsupported"):
                continue
            
            reel_urls = extract_reel_urls_from_text(text)
            
            # Shared attachments (ig_reel, share, video, etc.)
            attachments = [] if action else message.get("attachments") or []
            shared_post = False
            post_ids = []
            post_previews = {}
            for att in attachments:
                att_type = att.get("type", "")
                shared_post |= att_type in {"ig_post", "share", "post"}
                att_payload = att.get("payload", {})
                url_count = len(reel_urls)
                payload_url = att_payload.get("url") if isinstance(att_payload, dict) else None
                if not payload_url:
                    payload_url = att.get("url")
                
                if isinstance(att_payload, dict) and att_payload.get("permalink"):
                    reel_urls.extend(extract_reel_urls_from_text(str(att_payload["permalink"])))
                if payload_url:
                    reel_urls.extend(extract_reel_urls_from_text(payload_url))
                elif isinstance(att_payload, dict) and att_payload.get("reel_video_id"):
                    # Fallback if URL is missing
                    reel_urls.append(f"https://www.instagram.com/reel/{att_payload.get('reel_video_id')}/")
                if len(reel_urls) == url_count and isinstance(att_payload, dict):
                    # What a linkless share carries: field names and the preview's host only
                    # (no ids, signed URLs or text), so the logs show which fallback can work
                    host = urlsplit(payload_url).hostname if isinstance(payload_url, str) else None
                    print(f"[Carousel] Shared '{att_type}' without a link: fields={sorted(att_payload)} preview_host={host}")
                    post_id = str(att_payload.get("ig_post_media_id", ""))
                    if re.fullmatch(r"[0-9]{1,20}", post_id):
                        shared_post = True
                        post_ids.append(post_id)
                        post_previews[post_id] = {
                            "title": att_payload.get("title"),
                            "url": payload_url,
                        }
            
            mid = message.get("mid")
            results.append({
                "message_id": mid,
                "action": action,
                "has_attachment": bool(attachments or message.get("is_unsupported")),
                "timestamp": event.get("timestamp"),
                "reply_mid": (message.get("reply_to") or {}).get("mid") if isinstance(message.get("reply_to"), dict) else None,
                "shared_post": shared_post,
                "post_ids": list(dict.fromkeys(post_ids)),
                "post_previews": post_previews,
                "sender_id": sender_id,
                "message_text": text,
                "reel_urls": list(dict.fromkeys(reel_urls))
            })

    return results
