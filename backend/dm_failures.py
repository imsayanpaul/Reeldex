"""Safe explanations for Instagram replies. Never echo raw exceptions into DMs."""
from typing import NamedTuple


class Failure(NamedTuple):
    reason: str
    guidance: str


UNKNOWN = Failure("ReelDex couldn't finish processing this reel.",
                  "Try again later from your vault.")


def explain(error: str | None) -> Failure:
    text = (error or "").casefold().replace("’", "'")
    if any(part in text for part in ("whisper error", "transcription failed", "transcription timed out",
                                     "no valid whisper provider")):
        return Failure("ReelDex couldn't transcribe the audio.",
                       "Try again later from your vault.")
    if any(part in text for part in ("not available in your country", "not available in your region",
                                     "blocked in your country", "blocked in your region")):
        return Failure("Instagram restricts this reel by region.",
                       "You may be able to watch it where you are, but ReelDex couldn’t access it.")
    if "age-restricted" in text or "age restricted" in text:
        return Failure("Instagram marked this reel as age-restricted.",
                       "Your account may be able to watch it, but ReelDex couldn’t access it.")
    if any(part in text for part in ("isn't available to everyone", "not available to everyone",
                                     "can't be seen by certain audiences", "cannot be seen by certain audiences")):
        return Failure("Instagram says this reel isn’t available to everyone.",
                       "You may be able to watch it, but ReelDex couldn’t access it. "
                       "Instagram didn’t say whether this was due to age, region or another audience restriction.")
    if "only available for registered users who follow this account" in text:
        return Failure("Instagram limits this reel to followers.",
                       "You may be able to watch it from your account. ReelDex couldn’t access it.")
    if any(part in text for part in ("this account is private", "this reel is private", "this post is private")):
        return Failure("Instagram marked this content as private.",
                       "You may be able to watch it from your account. ReelDex couldn’t access it.")
    if "send the post link" in text or "did not share this post's link" in text:
        return Failure("Instagram didn’t include the post link.",
                       "Tap Share on Instagram, choose Copy link and send it to @reeldex.io.")
    if any(part in text for part in ("failed to parse json", "empty media response",
                                     "instagram didn't send this reel", "exceeded the rate-limit")):
        return Failure("Instagram didn’t return the reel to ReelDex.",
                       "This may be temporary. Try again in a few minutes from your vault.")
    return UNKNOWN


def vault_error(error: str | None) -> str | None:
    """Translate known errors on read, including reels saved before these messages shipped."""
    failure = explain(error)
    if failure is UNKNOWN:
        return error
    return f"{failure.reason} {failure.guidance}"


def failure_dm(error: str | None, link: str) -> str:
    failure = explain(error)
    return f"😕 {failure.reason}\n\n{failure.guidance}\n\n🔗 Open in your vault\n{link}"
