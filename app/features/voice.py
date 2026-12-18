"""Voice (optional add-on): local Kokoro TTS on demand (process runs only per request; nothing stays in RAM).
POST /api/voice/tts {text, voice?, speed?} -> audio/mp4 (AAC). Cached by hash. GET /api/voice/voices.
The TTS engine is NOT part of Junior (it pulls in GPL components): install it separately and set addons.voice.path
to a directory containing .venv/bin/python and kokoro_say.py. Without it the endpoint returns 503."""
import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.dirname(_o.path.abspath(__file__)))); import jrconfig as APP_CF
import os, re, json, hashlib, subprocess, threading, time
TTS = os.path.expanduser(str(APP_CF.get("addons.voice.path") or ""))
CACHE = os.path.join(APP_CF.WS, ".tts-cache")
def installed(): return bool(TTS) and os.path.isfile(TTS + "/.venv/bin/python") and os.path.isfile(TTS + "/kokoro_say.py")
VOICES = [("af_heart", "Heart (US, warm)"), ("af_bella", "Bella (US)"), ("af_nicole", "Nicole (US, soft)"), ("am_michael", "Michael (US)"), ("am_fenrir", "Fenrir (US, deep)"),
          ("bf_emma", "Emma (UK)"), ("bm_george", "George (UK)"), ("bm_fable", "Fable (UK)")]
SEM = threading.Semaphore(2)
def clean(t):
    t = re.sub(r"```.*?```", " code block omitted. ", t, flags=re.S)
    t = re.sub(r"`([^`]*)`", r"\1", t); t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"https?://\S+", "a link", t); t = re.sub(r"[*_#>|~]+", "", t)
    t = re.sub(r"~/\S+|/Users/\S+", "a file", t)
    return re.sub(r"\s+", " ", t).strip().lstrip("-").strip()[:1200]  # never starts with "-" (would read as an option)
def tts(text, voice="af_heart", speed=1.05):
    text = clean(text)
    if not text: raise ValueError("empty")
    if voice not in dict(VOICES): voice = "af_heart"
    speed = max(0.7, min(1.5, float(speed)))
    os.makedirs(CACHE, exist_ok=True)
    h = hashlib.sha1(f"{voice}|{speed}|{text}".encode()).hexdigest()[:20]; out = f"{CACHE}/{h}.m4a"
    if os.path.exists(out): return out
    wav = f"{CACHE}/{h}.wav"
    with SEM:
        env = dict(os.environ, JR_VOICE=voice, JR_SPEED=str(speed))
        subprocess.run([TTS + "/.venv/bin/python", TTS + "/kokoro_say.py", text, wav], env=env, capture_output=True, timeout=120)
        if not os.path.exists(wav): raise RuntimeError("tts failed")
        subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "64000", wav, out], capture_output=True, timeout=60)
        os.remove(wav)
    return out
def prune():
    while True:
        time.sleep(3600)
        try:
            if not os.path.isdir(CACHE): continue
            fs = sorted((os.path.getmtime(f"{CACHE}/{f}"), f) for f in os.listdir(CACHE))
            for _, f in fs[:-400]: os.remove(f"{CACHE}/{f}")
        except Exception: pass
def r_tts(h, b):
    if not installed(): return h.raw(json.dumps({"error": "voice add-on not installed (see docs/ADDONS.md)"}), "application/json", 503) or None
    try: f = tts(str(b.get("text", "")), b.get("voice") or "af_heart", b.get("speed") or 1.05)
    except ValueError: return h.raw(json.dumps({"error": "empty"}), "application/json", 400) or None
    except Exception as e: return h.raw(json.dumps({"error": str(e)[:200]}), "application/json", 500) or None
    h.raw(open(f, "rb").read(), "audio/mp4", 200, {"Cache-Control": "private, max-age=86400"}); return None
def register(app):
    app.ROUTES_POST["/api/voice/tts"] = r_tts
    app.ROUTES_GET["/api/voice/voices"] = lambda h, qs: [{"id": a, "name": b} for a, b in VOICES] if installed() else []
    if APP_CF.is_primary(): threading.Thread(target=prune, daemon=True).start()
