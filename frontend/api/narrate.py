"""Private speech worker. Only public model files are fetched and cached.

The API authenticates the reader and selects a passage. No account identifier,
reel URL or user credential is needed here. Text and audio stay in memory.
"""
import hashlib
import hmac
import json
import os
import re
import tempfile
import threading
import urllib.request
from functools import lru_cache
from http.server import BaseHTTPRequestHandler
from pathlib import Path

# Piper voice models and attribution are documented in README.md.
REVISION = "8d2c956a41f53fda9e69322732b123196795ab29"
MODELS = {
    "hi": (
        "hi/hi_IN/rasa_female/medium/hi_IN-rasa_female-medium",
        "f382df5e397ec90d051731e5eb96c3489a5b0485c45e719b947007d50fb76f55",
        "f196eba2adf07539978e18f97aecb48aac7c434281380e298d535856e1633a06",
    ),
    "en": (
        "en/en_US/hifi_tts_92/medium/en_US-hifi_tts_92-medium",
        "14d19c09e5b08c9416ef856fd669118f91813b0772714e3d989adbd70f05ff91",
        "e593b75cb2795f02e3094831754746d1a9a5abfeb1f05f948c8d1753874e288b",
    ),
}
# Piper uses a process-wide phonemizer. Avoid parallel model loads and CPU spikes.
_lock = threading.Lock()


def _asset(name, digest):
    target = Path(tempfile.gettempdir()) / ("reeldex-" + digest)
    if not target.is_file():
        url = f"https://huggingface.co/rhasspy/piper-voices/resolve/{REVISION}/{name}"
        with urllib.request.urlopen(url, timeout=20) as response:
            data = response.read(65_000_000)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Unexpected voice asset")
        target.write_bytes(data)
    return target


@lru_cache(maxsize=2)
def _voice(language):
    import onnxruntime as ort
    from piper_tts import PiperConfig, PiperVoice

    name, model_hash, config_hash = MODELS[language]
    config = json.loads(_asset(name + ".onnx.json", config_hash).read_bytes())
    model = _asset(name + ".onnx", model_hash)
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    session = ort.InferenceSession(str(model), sess_options=options, providers=["CPUExecutionProvider"])
    return PiperVoice(session=session, config=PiperConfig.from_dict(config))


def narrate(text, language):
    import lameenc
    from piper_tts import SynthesisConfig

    voice = _voice(language)
    encoder = lameenc.Encoder()
    encoder.set_bit_rate(64)
    encoder.set_in_sample_rate(22050)
    encoder.set_channels(1)
    encoder.set_quality(3)
    settings = SynthesisConfig(length_scale=1.03, volume=0.92)
    audio = bytearray()
    samples = 0
    # Keep sentence rhythm and bound individual inference calls for unpunctuated speech.
    for line in text.splitlines():
        line = re.sub(r"[\x00-\x1f\[\]]", " ", line).strip()
        while line:
            end = len(line) if len(line) <= 180 else line.rfind(" ", 0, 180)
            if end <= 0:
                end = 180
            phrase, line = line[:end], line[end:].lstrip()
            if not any(c.isalnum() for c in phrase):
                continue
            for sentence in voice.synthesize(phrase, syn_config=settings):
                if samples:
                    audio.extend(encoder.encode(b"\0\0" * 3350))
                samples += len(sentence.audio_float_array)
                if samples > 22050 * 120:
                    raise ValueError("Passage too long")
                audio.extend(encoder.encode(sentence.audio_int16_bytes))
    if not samples:
        raise ValueError("No speakable text")
    audio.extend(encoder.flush())
    return bytes(audio)


class handler(BaseHTTPRequestHandler):
    def _send(self, status, data=b""):
        self.send_response(status)
        self.send_header("Content-Type", "audio/mpeg" if data else "text/plain")
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        secret = os.environ.get("REEL_HELPER_SECRET", "")
        given = self.headers.get("x-reel-helper-secret", "")
        if len(secret) < 16 or not hmac.compare_digest(secret.encode(), given.encode()):
            return self._send(404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 8192:
                return self._send(400)
            body = json.loads(self.rfile.read(length))
            language, text = body["language"], body["text"]
            if language not in MODELS or not isinstance(text, str) or not 0 < len(text) <= 600:
                return self._send(400)
        except (ValueError, KeyError, TypeError):
            return self._send(400)
        if not _lock.acquire(timeout=5):
            return self._send(503)
        try:
            audio = narrate(text, language)
        except Exception as err:
            # Never log a private passage, including when the phonemizer rejects it.
            print(f"[narrate] {type(err).__name__}")
            return self._send(503)
        finally:
            _lock.release()
        return self._send(200, audio)

    def do_GET(self):
        self._send(404)
