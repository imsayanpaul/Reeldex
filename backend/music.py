"""On-demand track identification. Never open a media URL or return audio here."""
import asyncio
import io
import math
import re
import wave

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


async def recognize(pcm):
    """ShazamIO fingerprints locally and sends the signature for each sample."""
    from aiohttp_retry import ExponentialRetry
    from shazamio import Shazam, HTTPClient

    tracks = {}
    async with HTTPClient(retry_options=ExponentialRetry(attempts=1)) as client:
        shazam = Shazam(http_client=client)
        for start, clip in windows(pcm):
            try:
                response = await asyncio.wait_for(shazam.recognize(clip), timeout=5)
            except Exception:
                if tracks:
                    break
                raise
            match = response.get("track") or {}
            track = _track(match.get("title"), match.get("subtitle"), "shazam", start)
            if track:
                key = (track["title"].casefold(), track["artist"].casefold())
                tracks.setdefault(key, track)
    return list(tracks.values())
