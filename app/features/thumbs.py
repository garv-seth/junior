"""Static JPEG thumbnails for Make artifacts and templates, rendered on the Mac with headless Chrome/Chromium (config chrome.path).
Scaled live iframes paint blank on high-DPR phones and are heavy, so the app shows these images instead.
GET /api/make2/thumb/<artifact_id|template-<type>>  -> image/jpeg (generated on demand, cached by source mtime)."""
import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.dirname(_o.path.abspath(__file__)))); import jrconfig as APP_CF
import os, re, subprocess, threading, time, glob, tempfile, shutil
CHROME = APP_CF.chrome_path()
APP = None; LOCK = threading.Lock()
def src_for(key):
    if key.startswith("template-"):
        t = key[9:]
        return os.path.join(APP.D, "templates", t + ".html") if re.fullmatch(r"[a-z]{2,20}", t) else None
    return os.path.join(APP.WS, "make", key, "index.html") if re.fullmatch(r"[A-Za-z0-9_-]{4,60}", key) else None
def out_for(key):
    d = os.path.join(APP.WS, "make", ".thumbs"); os.makedirs(d, exist_ok=True); return os.path.join(d, key + ".jpg")
def render(key):
    src = src_for(key)
    if not src or not os.path.isfile(src) or not CHROME: return None
    out = out_for(key)
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(src): return out
    with LOCK:
        if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(src): return out
        tmp = tempfile.mkdtemp(prefix="jrthumb-"); png = os.path.join(tmp, "s.png"); safe = APP_CF.render_copy(src)
        try:
            subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--mute-audio", "--no-first-run", "--force-device-scale-factor=1", *APP_CF.CHROME_SAFE_FLAGS,
                            "--window-size=820,1000", "--virtual-time-budget=2500", "--user-data-dir=" + tmp + "/p", "--screenshot=" + png, "file://" + safe],
                           capture_output=True, timeout=45)
            if not os.path.exists(png): return None
            subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "72", "-Z", "520", png, "--out", out], capture_output=True, timeout=30)
            return out if os.path.exists(out) else None
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            try: os.remove(safe)
            except OSError: pass
def r_thumb(h, qs):
    key = h.path.split("?")[0].rsplit("/", 1)[-1]
    f = render(key)
    if not f: return h.raw(b"", "image/jpeg", 404) or None
    h.raw(open(f, "rb").read(), "image/jpeg", 200, {"Cache-Control": "private, max-age=300"}); return None
def prewarm():
    time.sleep(5)
    for t in glob.glob(os.path.join(APP.D, "templates", "*.html")): render("template-" + os.path.basename(t)[:-5])
    for d in glob.glob(os.path.join(APP.WS, "make", "*", "index.html")): render(os.path.basename(os.path.dirname(d)))
    while True:  # keep fresh after Jr edits
        time.sleep(20)
        for d in glob.glob(os.path.join(APP.WS, "make", "*", "index.html")):
            try: render(os.path.basename(os.path.dirname(d)))
            except Exception: pass
def register(app):
    global APP; APP = app
    app.ROUTES_GET["/api/make2/thumb/*"] = r_thumb
    if APP_CF.is_primary(): threading.Thread(target=prewarm, daemon=True).start()
