"""On-demand track identification. Never open a media URL or return audio here."""
import asyncio
import io
import json
import math
import re
import subprocess
import time
import wave
import zlib
from types import SimpleNamespace

from backend.carousel import instagram_post_data

RATE = 16_000
MAX_PCM = RATE * 2 * 180  # mono, signed 16-bit, at most three minutes
WINDOW = 12
MAX_WINDOWS = 6


def _track(title, artist, source, start=None):
    if not isinstance(title, str) or not isinstance(artist, str):
        return None
    title, artist = title.strip()[:240], artist.strip()[:200]
    if not artist or not title or title.casefold() in {"original audio", "original sound"}:
        return None
    track = {"title": title, "artist": artist, "source": source}
    if start is not None:
        track["sample_start"] = start
    return track


def instagram_credits(shortcode):
    """Read only Instagram's explicit attribution, never guess from a caption."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{4,28}", shortcode or ""):
        return []
    post = instagram_post_data(shortcode) or {}
    clips = post.get("clips_metadata") or {}
    for source in (clips, post.get("music_metadata") or {}, post):
        music = source.get("music_info") or {}
        asset = music.get("music_asset_info") or {}
        track = _track(asset.get("title"), asset.get("display_artist"), "instagram")
        if track:
            return [track]
    credit = post.get("clips_music_attribution_info") or {}
    if not credit.get("uses_original_audio"):
        track = _track(credit.get("song_name"), credit.get("artist_name"), "instagram")
        if track:
            return [track]
    return []


def windows(pcm):
    """Yield up to six 12-second samples spaced across the chosen clip."""
    length = len(pcm) / (2 * RATE)
    if length < 2 or len(pcm) > MAX_PCM or len(pcm) % 2:
        return
    count = min(MAX_WINDOWS, math.ceil(length / WINDOW))
    step = max(0, length - WINDOW) / max(1, count - 1)
    for i in range(count):
        start = round(i * step * RATE)
        clip = pcm[2 * start:2 * (start + WINDOW * RATE)]
        if not any(clip):
            continue
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", ""))
            wav.writeframes(clip)
        yield round(start / RATE), buf.getvalue()


async def fingerprints(pcm):
    """Only the local signal processor runs here. It has no HTTP client."""
    from shazamio_core import Recognizer, SignatureError

    core = Recognizer(segment_duration_seconds=WINDOW)
    signatures = []
    for start, clip in windows(pcm):
        try:
            result = await core.recognize_bytes(value=clip)
        except SignatureError:
            continue
        song = result.signature
        signatures.append({"start": start, "uri": song.uri, "samples": song.samples})
    return signatures


def prepare_fingerprints(audio_path):
    """Run in the transcription worker on its existing temporary file only."""
    try:
        decoded = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
             "-i", str(audio_path), "-vn", "-t", "180", "-ac", "1", "-ar", str(RATE),
             "-f", "s16le", "pipe:1"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15, check=True,
        )
        signatures = asyncio.run(fingerprints(decoded.stdout))
        if signatures:
            packed = zlib.compress(json.dumps(signatures).encode())
            if len(packed) <= 96 * 1024:
                return packed
    except Exception as exc:
        # A missing codec or unsupported file must never block the save or DM.
        print(f"[Music] Could not prepare fingerprints ({type(exc).__name__})")
    return None


async def recognize(signatures):
    """Only called by the authenticated, user-initiated music endpoint."""
    from aiohttp_retry import ExponentialRetry
    from shazamio import Shazam, HTTPClient

    if not signatures:
        return []
    tracks = {}
    async with HTTPClient(retry_options=ExponentialRetry(attempts=1)) as client:
        shazam = Shazam(http_client=client)
        for entry in signatures:
            # ShazamIO's native Signature has no Python constructor. Restore its
            # public fields with a fresh request timestamp, never the save time.
            signature = SimpleNamespace(
                timestamp=int(time.time() * 1000), timezone="UTC",
                signature=SimpleNamespace(uri=entry["uri"], samples=entry["samples"]),
            )
            try:
                response = await asyncio.wait_for(shazam.send_recognize_request_v2(sig=signature), timeout=5)
            except Exception:
                if tracks:
                    break
                raise
            match = response.get("track") or {}
            track = _track(match.get("title"), match.get("subtitle"), "shazam", entry["start"])
            if track:
                key = (track["title"].casefold(), track["artist"].casefold())
                tracks.setdefault(key, track)
    return list(tracks.values())


async def recognize_saved(packed):
    return await recognize(json.loads(zlib.decompress(packed)))
