"""Jr App feature: browser. Live view of Jr's managed Chrome (CDP) + "Take control".

Stdlib only (runs under the production server's system python 3.9): a tiny RFC 6455 websocket
client speaks CDP to Chrome at 127.0.0.1:$JR_CDP_PORT (default 18800).

Safety decisions (recorded here on purpose):
- Input endpoints (click/type/key/scroll/nav/activate) are refused with 409 unless the user holds control
  (<state_dir>/TAKEOVER exists). Jr and the user must never fight over the browser.
- Taking control writes TAKEOVER and creates PAUSE (config paths.*) if it was absent; release removes
  PAUSE only if take created it.
- Text typed through take-control is never logged, cached or persisted. Errors from /type never echo it.
- Screenshots never change the page viewport (no Emulation.*): downscaling uses the clip scale of
  Page.captureScreenshot only.
- take {url}: if a tab already shows that URL it is activated; otherwise a NEW tab is opened, so an
  in-progress tab of a background worker is never navigated away underneath it.
"""
import base64, json, os, socket, struct, threading, time, urllib.parse, urllib.request

CDP_PORT = int(os.environ.get("JR_CDP_PORT", "18800"))
HOST = "127.0.0.1"
APP = None
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jrconfig as CF
# JR_BROWSER_STATE_DIR only exists so tests never pause the real Jr; production uses config paths.
SD = os.environ.get("JR_BROWSER_STATE_DIR")
TAKEOVER, PAUSE = (SD + "/TAKEOVER", SD + "/PAUSE") if SD else (CF.path("takeover_file"), CF.path("pause_file"))


# ---------------------------------------------------------------- minimal websocket client
class WS:
    def __init__(self, url, timeout=5.0):
        u = urllib.parse.urlparse(url)
        self.s = socket.create_connection((u.hostname, u.port or 80), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = ("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n") % (u.path or "/", u.hostname, u.port or 80, key)
        self.s.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            ch = self.s.recv(4096)
            if not ch: raise ConnectionError("ws handshake: closed")
            buf += ch
        head, self.buf = buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n", 1)[0]: raise ConnectionError("ws handshake: " + head[:80].decode("latin1"))

    def _read(self, n):
        while len(self.buf) < n:
            ch = self.s.recv(max(65536, n - len(self.buf)))
            if not ch: raise ConnectionError("ws closed")
            self.buf += ch
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, text, opcode=1):
        data = text.encode() if isinstance(text, str) else text
        n = len(data); hdr = bytes([0x80 | opcode])
        if n < 126: hdr += bytes([0x80 | n])
        elif n < 65536: hdr += bytes([0x80 | 126]) + struct.pack(">H", n)
        else: hdr += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        masked = bytes(b ^ mask[i & 3] for i, b in enumerate(data)) if n < 4096 else _xor(data, mask)
        self.s.sendall(hdr + mask + masked)

    def recv(self):
        parts, first_op = [], None
        while True:
            b0, b1 = self._read(2)
            fin, op, n = b0 & 0x80, b0 & 0x0F, b1 & 0x7F
            if n == 126: n = struct.unpack(">H", self._read(2))[0]
            elif n == 127: n = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if b1 & 0x80 else None
            data = self._read(n)
            if mask: data = _xor(data, mask)
            if op == 8: raise ConnectionError("ws close frame")
            if op == 9: self.send(data, 10); continue
            if op == 10: continue
            if op != 0: first_op = op
            parts.append(data)
            if fin: return b"".join(parts).decode("utf-8", "replace")

    def settimeout(self, t): self.s.settimeout(t)

    def close(self):
        try: self.s.close()
        except Exception: pass


def _xor(data, mask):
    # fast XOR via int arithmetic (avoids a slow per-byte python loop on big payloads)
    n = len(data); m = (mask * (n // 4 + 1))[:n]
    return (int.from_bytes(data, "big") ^ int.from_bytes(m, "big")).to_bytes(n, "big")


# ---------------------------------------------------------------- CDP
class Tab:
    def __init__(self, tid):
        self.tid, self.lock, self.ws, self.n = tid, threading.Lock(), None, 0

    def call(self, method, params=None, timeout=6.0, wait=None):
        # bounded wait for the per-tab lock so one slow tab never stalls every request behind it
        if not self.lock.acquire(timeout=timeout + 2 if wait is None else wait):
            raise TimeoutError(method + ": tab busy")
        try:
            for attempt in (0, 1):
                try:
                    if self.ws is None:
                        self.ws = WS("ws://%s:%d/devtools/page/%s" % (HOST, CDP_PORT, self.tid), timeout=3)
                    self.n += 1; mid = self.n
                    self.ws.settimeout(timeout)
                    self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
                    end = time.time() + timeout
                    while time.time() < end:
                        m = json.loads(self.ws.recv())
                        if m.get("id") == mid:
                            if "error" in m: raise RuntimeError("%s: %s" % (method, m["error"].get("message", "error")))
                            return m.get("result", {})
                    raise TimeoutError(method + " timed out")
                except RuntimeError:
                    raise
                except Exception as e:
                    if self.ws: self.ws.close()
                    self.ws = None
                    # only a broken/stale socket is worth one reconnect; a slow page is not retried
                    if attempt or isinstance(e, (TimeoutError, socket.timeout)): raise
        finally:
            self.lock.release()


TABS, TABS_LOCK = {}, threading.Lock()


def tab(tid):
    with TABS_LOCK:
        t = TABS.get(tid)
        if t is None: t = TABS[tid] = Tab(tid)
        return t


def http_json(path, method="GET", timeout=3):
    req = urllib.request.Request("http://%s:%d%s" % (HOST, CDP_PORT, path), method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read()
    try: return json.loads(b)
    except Exception: return b.decode("utf-8", "replace")


def list_pages():
    out = []
    for t in http_json("/json/list"):
        if t.get("type") != "page": continue
        u = t.get("url", "")
        if u.startswith("devtools://"): continue
        out.append({"id": t["id"], "title": t.get("title") or u, "url": u})
    live = {p["id"] for p in out}
    with TABS_LOCK:
        for k in [k for k in TABS if k not in live]:
            if TABS[k].ws: TABS[k].ws.close()
            TABS.pop(k, None); DPR.pop(k, None)
    return out


_vis = {"ts": 0, "active": None}
ACTIVE_HINT = {"id": None, "ts": 0}


def active_of(pages):
    """Front tab: one we just activated, else the first page reporting visibilityState=='visible'."""
    ids = [p["id"] for p in pages]
    if not ids: return None
    if ACTIVE_HINT["id"] in ids and time.time() - ACTIVE_HINT["ts"] < 3: return ACTIVE_HINT["id"]
    if time.time() - _vis["ts"] < 2.5 and _vis["active"] in ids: return _vis["active"]
    act = None
    for p in pages[:8]:
        if not p["url"].startswith(("http", "file", "data", "about")): continue
        try:
            r = tab(p["id"]).call("Runtime.evaluate", {"expression": "document.visibilityState", "returnByValue": True}, timeout=1.2, wait=0.3)
            if r.get("result", {}).get("value") == "visible": act = p["id"]; break
        except Exception:
            continue
    act = act or ids[0]
    _vis.update(ts=time.time(), active=act)
    return act


def resolve(tid):
    pages = list_pages()
    tid = tid if isinstance(tid, str) else ""
    if tid and any(p["id"] == tid for p in pages): return tid, pages
    act = active_of(pages)
    if not act: raise ConnectionError("no open tabs")
    return act, pages


# ---------------------------------------------------------------- control state
def control():
    return "you" if os.path.exists(TAKEOVER) else "jr"


def takeover_info():
    try: return json.load(open(TAKEOVER))
    except Exception: return {}


def jr_busy():
    try:
        c = APP.db()
        if c.execute("select count(*) from runs where status='running'").fetchone()[0]: return True
    except Exception: pass
    return False


def need_you(h):
    if control() != "you":
        h.js({"error": "Jr has the browser. Take control first."}, 409); return False
    touch_activity()
    return True


class Bad(ValueError):
    pass


def num(b, k, d, lo=-1e6, hi=1e6):
    """Finite number from a request body, clamped; anything else is a 400 (never a 500 or an Infinity sent to CDP)."""
    v = b.get(k, d)
    if isinstance(v, bool) or not isinstance(v, (int, float, str)): raise Bad("%s must be a number" % k)
    try: f = float(v)
    except (TypeError, ValueError): raise Bad("%s must be a number" % k)
    if f != f or f in (float("inf"), float("-inf")): raise Bad("%s must be a finite number" % k)
    return max(lo, min(hi, f))


def qint(qs, k, d, lo, hi):
    try: return max(lo, min(hi, int(float((qs.get(k) or [d])[0]))))
    except (TypeError, ValueError, OverflowError): return d


def guarded(fn):
    """Uniform input checking for POST handlers: body must be an object; Bad -> 400; browser down -> 503."""
    def w(h, b):
        if not isinstance(b, dict): return h.js({"error": "body must be a JSON object"}, 400)
        try: return fn(h, b)
        except Bad as e: return h.js({"error": str(e)}, 400)
        except (ConnectionError, OSError, TimeoutError) as e:
            if fn is type_: return h.js({"error": "could not reach the page"}, 503)  # never echo typed text
            return h.js({"error": "browser not reachable: %s" % str(e)[:100]}, 503)
    w.__name__ = fn.__name__
    return w


# ---------------------------------------------------------------- takeover idle timeout
IDLE_S = float(os.environ.get("JR_TAKEOVER_IDLE_S", "900"))  # auto hand-back after 15 min without any input


def touch_activity():
    try: os.utime(TAKEOVER, None)
    except OSError: pass


def idle_watch():
    while True:
        time.sleep(min(30.0, max(1.0, IDLE_S / 4)))
        try:
            if os.path.exists(TAKEOVER) and time.time() - os.path.getmtime(TAKEOVER) > IDLE_S:
                r = do_release(None, auto=True)
                try: APP.notify("Jr has its browser back", "You were idle in take-control, so Jr resumed." if not r["paused"] else "You were idle in take-control. Jr is still paused.", "/")
                except Exception: pass
        except Exception:
            pass


# ---------------------------------------------------------------- screenshots
SHOT_CACHE, SHOT_LOCK, SHOT_KEYLOCKS = {}, threading.Lock(), {}
DPR = {}


def capture(tid, q, w):
    t = tab(tid)
    m = t.call("Page.getLayoutMetrics", timeout=4)
    vv = m.get("cssVisualViewport") or m.get("visualViewport") or {}
    cw, ch = float(vv.get("clientWidth") or 1280), float(vv.get("clientHeight") or 800)
    px, py = float(vv.get("pageX") or 0), float(vv.get("pageY") or 0)
    if tid not in DPR:
        try: DPR[tid] = float(t.call("Runtime.evaluate", {"expression": "devicePixelRatio", "returnByValue": True}, timeout=2)["result"]["value"]) or 1.0
        except Exception: DPR[tid] = 1.0
    scale = max(0.1, min(1.0, w / (cw * DPR[tid])))
    r = t.call("Page.captureScreenshot", {"format": "jpeg", "quality": q, "fromSurface": True,
                                          "clip": {"x": px, "y": py, "width": cw, "height": ch, "scale": scale}}, timeout=5)
    return base64.b64decode(r["data"]), cw, ch


def shot(h, qs):
    g = lambda k, d: (qs.get(k) or [d])[0]
    try:
        tid, _ = resolve(g("tab", ""))
    except Exception:
        return h.js({"error": "browser not reachable"}, 503)
    if not tid: return h.js({"error": "no tabs"}, 404)
    q = qint(qs, "q", 55, 20, 90); w = qint(qs, "w", 780, 200, 1600)
    key = (tid, q, w)
    with SHOT_LOCK:
        kl = SHOT_KEYLOCKS.setdefault(key, threading.Lock())
    # one capture per (tab,q,w) at a time; concurrent pollers wait briefly then share the cached frame
    if not kl.acquire(timeout=7):
        c = SHOT_CACHE.get(key)
        if not c: return h.js({"error": "capture busy (tab may be in the background)"}, 503)
    else:
        try:
            c = SHOT_CACHE.get(key)
            if not (c and time.time() - c[0] < 0.7):
                try:
                    img, cw, ch = capture(tid, q, w)
                except Exception as e:
                    return h.js({"error": "capture failed (tab may be in the background): %s" % str(e)[:120]}, 503)
                c = SHOT_CACHE[key] = (time.time(), img, cw, ch)
                with SHOT_LOCK:
                    for k in [k for k, v in list(SHOT_CACHE.items()) if time.time() - v[0] > 10]:
                        SHOT_CACHE.pop(k, None); SHOT_KEYLOCKS.pop(k, None)
        finally:
            kl.release()
    h.raw(c[1], "image/jpeg", headers={"X-Page-Width": "%d" % round(c[2]), "X-Page-Height": "%d" % round(c[3]),
                                       "X-Tab": tid, "Cache-Control": "no-store"})


# ---------------------------------------------------------------- endpoints
def state(h, qs):
    info = takeover_info()
    base = {"control": control(), "jr_busy": jr_busy(), "paused": os.path.exists(PAUSE), "since": info.get("at"),
            "idle_timeout_s": IDLE_S}
    if base["control"] == "you" and (qs.get("live") or [""])[0] == "1": touch_activity()  # live view open = not idle
    if (qs.get("lite") or [""])[0] == "1": return base  # cheap poll for the in-control banner
    try:
        pages = list_pages()
    except Exception:
        return dict(base, available=False, tabs=[], active_tab=None)
    return dict(base, available=True, tabs=pages, active_tab=active_of(pages))


def take(h, b):
    url, tid = str(b.get("url") or "").strip(), b.get("tab")
    tid = tid if isinstance(tid, str) and tid else None
    if url and not url.startswith(("http://", "https://")): raise Bad("url must be http(s)")
    try:
        pages = list_pages()
    except Exception:
        # do not pause Jr for nothing when its browser is not even running
        return h.js({"error": "Jr's browser isn't running"}, 503)
    had_pause = os.path.exists(PAUSE)
    if control() != "you":
        created = False
        if not had_pause:
            open(PAUSE, "w").write(time.strftime("%F %T") + " take-control"); created = True
        info = {"by": "user", "at": time.time(), "prev_pause": had_pause, "created_pause": created,
                "resume_thread": str(b.get("resume_thread") or "")[:80]}
        tmp = TAKEOVER + ".tmp"; open(tmp, "w").write(json.dumps(info)); os.replace(tmp, TAKEOVER)
    elif b.get("resume_thread"):
        info = takeover_info(); info["resume_thread"] = str(b["resume_thread"])[:80]
        open(TAKEOVER, "w").write(json.dumps(info))
    out = {"control": "you"}
    try:
        if url:
            same = next((p for p in pages if p["url"].rstrip("/") == url.rstrip("/")), None)
            if same: tid = same["id"]
            # encode EVERYTHING: Chrome reads /json/new?<url> raw, so an unencoded '&' or '#' would truncate it
            else: tid = http_json("/json/new?" + urllib.parse.quote(url, safe=""), "PUT").get("id")
        if tid and any(p["id"] == tid for p in pages) or (url and tid):
            http_json("/json/activate/" + tid); ACTIVE_HINT.update(id=tid, ts=time.time())
        out["tab"] = tid or active_of(pages)
    except Exception as e:
        out["warning"] = "browser: " + str(e)[:120]
    return out


REL_LOCK = threading.Lock()


def release(h, b):
    return do_release(b)


def do_release(b, auto=False):
    b = b or {}
    with REL_LOCK:
        active = os.path.exists(TAKEOVER)
        info = takeover_info() if active else {}
        try: os.remove(TAKEOVER)
        except FileNotFoundError: pass
    if info.get("created_pause"):
        try: os.remove(PAUSE)
        except FileNotFoundError: pass
    # only a real hand-back may wake Jr up; a stray release never starts an agent run
    th = str(b.get("resume_thread") or info.get("resume_thread") or "")[:80] if active and not b.get("no_resume") else ""
    if th and not APP.good_thread(th): th = ""
    sent = None
    if th and not os.path.exists(PAUSE):
        try: sent = APP.Adapter.send(th, "%s finished in your browser; continue where you left off." % (CF.OWNER if CF.OWNER != "You" else "The user"))
        except Exception: sent = None
    return {"control": "jr", "was_in_control": active, "auto": auto, "paused": os.path.exists(PAUSE), "resumed_thread": th if sent else None}


def click(h, b):
    if not need_you(h): return None
    tid, _ = resolve(b.get("tab"))
    x, y = num(b, "x", 0, 0, 20000), num(b, "y", 0, 0, 20000); t = tab(tid)
    t.call("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    t.call("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "buttons": 1, "clickCount": 1})
    t.call("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "buttons": 0, "clickCount": 1})
    SHOT_CACHE.clear(); return {"ok": True}


def type_(h, b):
    if not need_you(h): return None
    txt = b.get("text")
    if txt is None: txt = ""
    if not isinstance(txt, str): raise Bad("text must be a string")
    tid, _ = resolve(b.get("tab"))
    try:
        tab(tid).call("Input.insertText", {"text": txt[:5000]})
    except Exception:
        return h.js({"error": "could not type into the page"}, 500)  # never echo the text
    SHOT_CACHE.clear(); return {"ok": True}


KEYS = {"Enter": ("Enter", 13, "\r"), "Backspace": ("Backspace", 8, ""), "Tab": ("Tab", 9, ""), "Escape": ("Escape", 27, ""),
        "ArrowUp": ("ArrowUp", 38, ""), "ArrowDown": ("ArrowDown", 40, ""), "ArrowLeft": ("ArrowLeft", 37, ""),
        "ArrowRight": ("ArrowRight", 39, ""), "PageDown": ("PageDown", 34, ""), "PageUp": ("PageUp", 33, ""), "Delete": ("Delete", 46, "")}


def key(h, b):
    if not need_you(h): return None
    k = str(b.get("key") or "")
    if k not in KEYS: return h.js({"error": "unsupported key"}, 400)
    code, vk, text = KEYS[k]; tid, _ = resolve(b.get("tab")); t = tab(tid)
    # NO nativeVirtualKeyCode: on macOS Chrome reads it as a Mac key code, and Windows VK values (8, 27, 37-39, 46)
    # map to browser shortcuts (e.g. it opened chrome://settings/help). windowsVirtualKeyCode is all the page needs.
    down = {"type": "keyDown" if text else "rawKeyDown", "key": k, "code": code, "keyCode": vk, "windowsVirtualKeyCode": vk}
    if text: down.update(text=text, unmodifiedText=text)
    t.call("Input.dispatchKeyEvent", down)
    t.call("Input.dispatchKeyEvent", {"type": "keyUp", "key": k, "code": code, "keyCode": vk, "windowsVirtualKeyCode": vk})
    SHOT_CACHE.clear(); return {"ok": True}


def scroll(h, b):
    if not need_you(h): return None
    dy = num(b, "dy", 400, -20000, 20000)
    tid, _ = resolve(b.get("tab")); t = tab(tid)
    m = t.call("Page.getLayoutMetrics", timeout=4).get("cssVisualViewport", {})
    x, y = (m.get("clientWidth") or 800) / 2, (m.get("clientHeight") or 600) / 2
    t.call("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": x, "y": y, "deltaX": 0, "deltaY": dy})
    SHOT_CACHE.clear(); return {"ok": True}


def nav(h, b):
    if not need_you(h): return None
    tid, _ = resolve(b.get("tab")); t = tab(tid)
    url, act = str(b.get("url") or "").strip(), b.get("action")
    if url:
        if "://" not in url and "." in url and " " not in url: url = "https://" + url
        if not url.startswith(("http://", "https://")): return h.js({"error": "only http(s) links"}, 400)
        t.call("Page.navigate", {"url": url})
    elif act == "reload": t.call("Page.reload", {})
    elif act in ("back", "forward"):
        hst = t.call("Page.getNavigationHistory"); i = hst["currentIndex"] + (-1 if act == "back" else 1)
        if 0 <= i < len(hst["entries"]): t.call("Page.navigateToHistoryEntry", {"entryId": hst["entries"][i]["id"]})
        else: return {"ok": False, "reason": "no history"}
    else: return h.js({"error": "need url or action"}, 400)
    SHOT_CACHE.clear(); return {"ok": True}


def activate(h, b):
    if not need_you(h): return None
    tid = str(b.get("tab") or "")
    if not any(p["id"] == tid for p in list_pages()): return h.js({"error": "no such tab"}, 404)
    http_json("/json/activate/" + tid); ACTIVE_HINT.update(id=tid, ts=time.time()); SHOT_CACHE.clear()
    return {"ok": True, "active_tab": tid}


def register(app):
    global APP
    APP = app
    G, P = app.ROUTES_GET, app.ROUTES_POST
    G["/api/browser/state"] = state
    G["/api/browser/shot"] = shot
    for name, fn in (("take", take), ("release", release), ("click", click), ("type", type_), ("key", key),
                     ("scroll", scroll), ("nav", nav), ("activate", activate)):
        P["/api/browser/" + name] = guarded(fn)
    threading.Thread(target=idle_watch, daemon=True, name="jr-browser-idle").start()
