"""On-demand speech for owned reel text. Never send identifiers to the voice worker."""
import re
import subprocess
import tempfile
from threading import BoundedSemaphore

import httpx
from fastapi import HTTPException

from backend.config import settings


_slot = BoundedSemaphore(1)  # one encoder per API worker on the free host


def passages(text):
    """Short lead-in, then prefetch longer chunks while the first one plays."""
    if len(text) > 12000:
        raise HTTPException(413, "This reading is too long. Try a device voice.")
    # Do not spell out tracking links, social handles or emoji in captions.
    text = re.sub(r"https?://\S+|(?<!\w)@[\w.]+|[\U0001f300-\U0001faff\ufe0f]", " ", text)
    text = re.sub(r"[^\S\n]+", " ", text.replace("#", "")).strip()
    result = []
    while text:
        limit = 520 if result else 190
        end = len(text)
        if end > limit:
            boundaries = re.finditer(r"[.?!।॥](?=\s|$)|\n", text[:limit + 1])
            end = max((m.end() for m in boundaries if m.end() <= limit), default=0)
            if end < limit // 4:
                end = text.rfind(" ", 0, limit)
            if end <= 0:
                end = limit
        part, text = text[:end].strip(), text[end:].lstrip()
        if any(c.isalnum() for c in part):
            result.append(part)
    return result


def natural(text, language):
    secret = settings.REEL_HELPER_SECRET
    if not secret or language not in ("hi", "en"):
        raise HTTPException(503, "The natural voice is unavailable.")
    url = settings.FRONTEND_URL.rstrip("/") + "/api/narrate"
    try:
        response = httpx.post(
            url, json={"text": text, "language": language},
            headers={"x-reel-helper-secret": secret}, timeout=52, follow_redirects=False,
        )
        if (response.status_code == 200 and response.headers.get("content-type") == "audio/mpeg"
                and response.content.startswith((b"\xff", b"ID3"))):
            return response.content
    except httpx.HTTPError:
        pass
    raise HTTPException(503, "Couldn’t load the natural voice. Try again in a moment.")


def render(text: str, language: str) -> bytes:
    if len(text) > 12000:
        raise HTTPException(413, "This transcript is too long for the backup voice. Try a device voice.")
    if not _slot.acquire(blocking=False):
        raise HTTPException(503, "The backup voice is busy. Try again in a moment.")
    try:
        # Plain UTF-8 input only. No shell, markup, phoneme or embedded voice commands.
        plain = re.sub(r"[\x00-\x1f\[\]]", " ", text)
        with tempfile.TemporaryFile() as words:
            words.write(plain.encode("utf-8"))
            words.seek(0)
            # Pipe straight to the encoder. Never buffer a long uncompressed WAV in RAM.
            with subprocess.Popen(
                ["espeak-ng", "-b", "1", "-v", language, "-s", "155", "--stdin", "--stdout"],
                stdin=words, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            ) as voice:
                try:
                    audio = subprocess.run(
                        ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", "pipe:0",
                         "-threads", "1", "-b:a", "48k", "-f", "mp3", "pipe:1"],
                        stdin=voice.stdout, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        timeout=20, check=True,
                    ).stdout
                    if voice.wait(timeout=2) or not audio:
                        raise HTTPException(422, "No voice is available for this language. Try the English translation.")
                    return audio
                finally:
                    if voice.poll() is None:
                        voice.kill()
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(503, "Couldn’t read this transcript. Try another browser or the English translation.") from None
    finally:
        _slot.release()
