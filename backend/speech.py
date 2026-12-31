"""Bounded, on-demand speech for clients without a matching device voice."""
import re
import subprocess
import tempfile
from threading import BoundedSemaphore

from fastapi import HTTPException


_slot = BoundedSemaphore(1)  # one encoder per API worker on the free host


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
