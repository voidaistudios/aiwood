#!/usr/bin/env python3
"""Void Voice engine (29 Nov 2026): Kyutai Pocket TTS behind a tiny local HTTP API.

Only the site API talks to it, on 127.0.0.1:8820. It makes one voice at a time, loads the model on first use and
unloads it after VV_IDLE_SECONDS without work, so it costs no memory while nobody is using it.

    POST /speak  {"text": "...", "voice": "alba" | "/var/lib/voidtools/voice/refs/x.wav", "out": ".../x.wav"}
    GET  /health

Every file path must be inside VV_ROOT. VV_FAKE=1 writes a test tone instead of loading the model (for tests).
Pocket TTS: https://github.com/kyutai-labs/pocket-tts (code MIT, model weights CC-BY-4.0, credit Kyutai).
"""
import gc
import json
import math
import os
import struct
import sys
import threading
import time
import traceback
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

E = os.environ.get
HOST, PORT = E("VV_HOST", "127.0.0.1"), int(E("VV_PORT", "8820"))
ROOT = os.path.realpath(E("VV_ROOT", "/var/lib/voidtools/voice"))
IDLE = int(E("VV_IDLE_SECONDS", "900"))
THREADS = int(E("VV_THREADS", "2"))
FAKE = E("VV_FAKE", "") == "1"
MODEL_ID = E("VV_MODEL", "")            # empty = Pocket TTS default English model
NOCLONE_ID = E("VV_MODEL_NOCLONE", "kyutai/pocket-tts-without-voice-cloning")
BUILTIN = ["alba", "anna", "azelma", "bill_boerst", "caro_davy", "charles", "cosette", "eponine", "eve", "fantine",
           "george", "jane", "jean", "javert", "marius", "mary", "michael", "paul", "peter_yearsley", "stuart_bell",
           "vera"]

work = threading.Lock()          # one voice at a time
M = {"model": None, "cloning": None, "sr": 24000, "used": 0.0, "error": None, "loads": 0, "made": 0}
states = {}                      # voice -> prepared voice state (slow to make, so kept while loaded)


def log(*a):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, file=sys.stderr, flush=True)


def inside(p):
    rp = os.path.realpath(p or "")
    return rp.startswith(ROOT + os.sep)


def load():
    if FAKE or M["model"] is not None:
        return
    import torch
    torch.set_num_threads(THREADS)
    from pocket_tts import TTSModel
    t = time.time()
    try:
        m = TTSModel.load_model(MODEL_ID) if MODEL_ID else TTSModel.load_model()
        M["cloning"] = True
    except Exception as e:  # the voice-cloning weights can be gated on Hugging Face
        log("full model failed, trying the built-in voices model:", repr(e)[:300])
        m = TTSModel.load_model(NOCLONE_ID)
        M["cloning"] = False
    M["model"], M["sr"], M["error"] = m, int(m.sample_rate), None
    M["loads"] += 1
    log(f"model loaded in {time.time() - t:.1f}s  cloning={M['cloning']}  sr={M['sr']}")


def unload():
    if M["model"] is None:
        return
    M["model"] = None
    states.clear()
    gc.collect()
    log("model unloaded (idle)")


def state_for(voice):
    st = states.get(voice)
    if st is None:
        st = M["model"].get_state_for_audio_prompt(voice)
        if len(states) >= 24:
            states.pop(next(iter(states)))
        states[voice] = st
    return st


def write_wav(path, samples, sr):
    """samples: floats in -1..1 (numpy array or list)."""
    try:
        import numpy as np
        a = np.clip(np.asarray(samples, dtype="float32").reshape(-1), -1.0, 1.0)
        data = (a * 32767.0).astype("<i2").tobytes()
        n = a.shape[0]
    except ImportError:
        vals = [max(-1.0, min(1.0, float(x))) for x in samples]
        data = b"".join(struct.pack("<h", int(v * 32767)) for v in vals)
        n = len(vals)
    tmp = path + ".part"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data)
    os.replace(tmp, path)
    return n / float(sr)


def fake_speak(text, out):
    sr, secs = 24000, max(0.4, min(60.0, len(text) * 0.06))
    n = int(sr * secs)
    s = [0.2 * math.sin(2 * math.pi * 220 * i / sr) for i in range(n)]
    return write_wav(out, s, sr)


def speak(text, voice, out):
    if FAKE:
        if "/" in voice and not os.path.isfile(voice):
            raise ValueError("Voice file not found.")
        time.sleep(0.2)
        return fake_speak(text, out)
    load()
    if "/" in voice:
        if not M["cloning"]:
            raise PermissionError("Voice cloning isn't switched on on this server yet.")
        if not os.path.isfile(voice):
            raise ValueError("Voice file not found.")
    elif voice not in BUILTIN:
        raise ValueError("Unknown voice.")
    st = state_for(voice)
    audio = M["model"].generate_audio(st, text)
    try:
        audio = audio.detach().cpu().numpy()
    except AttributeError:
        pass
    return write_wav(out, audio, M["sr"])


def idle_watch():
    while True:
        time.sleep(30)
        if M["model"] is not None and time.time() - M["used"] > IDLE and work.acquire(blocking=False):
            try:
                if time.time() - M["used"] > IDLE:
                    unload()
            finally:
                work.release()


class H(BaseHTTPRequestHandler):
    server_version = "VoidVoice/1.0"
    sys_version = ""

    def log_message(self, *a):
        pass

    def send(self, status, obj):
        b = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/health":
            return self.send(200, {"ok": True, "fake": FAKE, "loaded": M["model"] is not None or FAKE,
                                   "cloning": True if FAKE else M["cloning"], "busy": work.locked(),
                                   "voices": BUILTIN, "error": M["error"], "made": M["made"]})
        self.send(404, {"ok": False, "error": "Not found."})

    def do_POST(self):
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            return self.send(403, {"ok": False, "error": "Local only."})
        if self.path != "/speak":
            return self.send(404, {"ok": False, "error": "Not found."})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            d = json.loads(self.rfile.read(n) if 0 < n < 200_000 else b"{}")
            text, voice, out = str(d.get("text") or "").strip(), str(d.get("voice") or ""), str(d.get("out") or "")
            if not text or len(text) > 20000:
                return self.send(400, {"ok": False, "error": "Text is empty or too long."})
            if not inside(out) or ("/" in voice and not inside(voice)):
                return self.send(400, {"ok": False, "error": "Bad path."})
            t = time.time()
            with work:
                M["used"] = time.time()
                secs = speak(text, voice, out)
                M["used"] = time.time()
                M["made"] += 1
            return self.send(200, {"ok": True, "duration": round(secs, 2), "took": round(time.time() - t, 2),
                                   "sr": 24000 if FAKE else M["sr"]})
        except (ValueError, PermissionError) as e:
            return self.send(400, {"ok": False, "error": str(e)})
        except Exception as e:
            M["error"] = repr(e)[:300]
            log("ERROR", traceback.format_exc())
            return self.send(500, {"ok": False, "error": "The voice engine hit an error."})


def main():
    os.makedirs(ROOT, exist_ok=True)
    threading.Thread(target=idle_watch, daemon=True).start()
    srv = ThreadingHTTPServer((HOST, PORT), H)
    srv.daemon_threads = True
    log(f"Void Voice engine on http://{HOST}:{PORT}  root={ROOT}  threads={THREADS}  fake={FAKE}")
    if E("VV_WARM", "") == "1" and not FAKE:
        try:
            with work:
                load()
                M["used"] = time.time()
        except Exception:
            M["error"] = "model failed to load"
            log("ERROR loading model", traceback.format_exc())
    srv.serve_forever()


if __name__ == "__main__":
    main()
