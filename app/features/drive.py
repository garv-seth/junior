"""Jr App feature: OneDrive / Google Drive via rclone.

Sign-in: POST /api/drive/connect {id} starts `rclone config create` with the browser sign-in flow but
without opening a browser; we return rclone's local sign-in URL (127.0.0.1:53682) and the phone opens it
in Jr's browser with take-control, so the user signs in themselves. Jr never sees the password; rclone stores
only the OAuth token in ~/.config/rclone/rclone.conf (mode 600).
"""
import os, re, subprocess, threading, time, json, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jrconfig as CF

RCLONE = CF.which("rclone", CF.get("rclone.path") or "") or "rclone"
CONF = os.path.expanduser("~/.config/rclone/rclone.conf")
PROVIDERS = {
    "gdrive": ("jr-gdrive", "drive", ["scope=drive"]),
    "onedrive-api": ("jr-onedrive", "onedrive", []),
}
JOBS = {}  # id -> {proc, url, state, err, at}
LOCK = threading.Lock()
APP = None


def remotes():
    try:
        out = subprocess.run([RCLONE, "listremotes"], capture_output=True, text=True, timeout=10).stdout
        return [l.strip().rstrip(":") for l in out.splitlines() if l.strip()]
    except Exception:
        return []


def _watch(pid, job):
    p = job["proc"]
    buf = ""
    for line in p.stdout:
        m = re.search(r"(http://127\.0\.0\.1:53682/auth\?state=[A-Za-z0-9_\-]+)", line)
        if m and not job.get("url"):
            job["url"] = m.group(1)
        buf += line
    rc = p.wait()
    name, typ, extra = PROVIDERS[pid]
    tok = re.search(r"--->\s*(\{.*?\})\s*<---", buf, re.S)
    if rc == 0 and tok:
        # token goes straight into rclone's config; it is never logged or returned
        c = subprocess.run([RCLONE, "config", "create", name, typ, *extra, "token=" + tok.group(1).strip(),
                            "config_is_local=false"], capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        job["log"] = (c.stderr or "")[-300:]
    job["state"] = "connected" if name in remotes() else "failed"
    if job["state"] == "failed" and not job.get("err"):
        job["err"] = "Sign-in was not completed or was cancelled."
    try: os.chmod(CONF, 0o600)
    except OSError: pass


def connect(h, b):
    pid = str((b or {}).get("id") or "")
    if pid not in PROVIDERS: return h.js({"error": "unknown connector"}, 400)
    name, typ, extra = PROVIDERS[pid]
    with LOCK:
        j = JOBS.get(pid)
        if j and j["state"] == "waiting" and j["proc"].poll() is None and time.time() - j["at"] < 600:
            return {"url": j.get("url"), "state": "waiting"}
        # only one rclone sign-in at a time (they share port 53682)
        for k, o in JOBS.items():
            if o["state"] == "waiting" and o["proc"].poll() is None:
                o["proc"].terminate(); o["state"] = "failed"; o["err"] = "replaced by a new sign-in"
        if name in remotes():
            subprocess.run([RCLONE, "config", "delete", name], capture_output=True, timeout=10)
        p = subprocess.Popen([RCLONE, "authorize", typ, "--auth-no-open-browser"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, stdin=subprocess.DEVNULL)
        job = {"proc": p, "state": "waiting", "at": time.time()}
        JOBS[pid] = job
        threading.Thread(target=_watch, args=(pid, job), daemon=True).start()
    for _ in range(100):
        if job.get("url") or job["state"] != "waiting": break
        time.sleep(0.1)
    if not job.get("url"):
        return h.js({"error": "could not start sign-in"}, 500)
    # stop waiting after 10 minutes
    def reaper():
        time.sleep(600)
        if job["state"] == "waiting" and job["proc"].poll() is None:
            job["proc"].terminate(); job["state"] = "failed"; job["err"] = "Sign-in timed out."
    threading.Thread(target=reaper, daemon=True).start()
    return {"url": job["url"], "state": "waiting"}


def status(h, qs):
    rs = remotes()
    out = {}
    for pid, (name, _, _) in PROVIDERS.items():
        j = JOBS.get(pid) or {}
        st = "connected" if name in rs else (j.get("state") or "not connected")
        if st == "connected" and j.get("state") == "waiting": st = "waiting"
        out[pid] = {"remote": name, "state": st, "error": j.get("err")}
    return out


def disconnect(h, b):
    pid = str((b or {}).get("id") or "")
    if pid not in PROVIDERS: return h.js({"error": "unknown connector"}, 400)
    subprocess.run([RCLONE, "config", "delete", PROVIDERS[pid][0]], capture_output=True, timeout=10)
    JOBS.pop(pid, None)
    return {"ok": True}


def register(app):
    global APP
    APP = app
    G, P = app.ROUTES_GET, app.ROUTES_POST
    G["/api/drive/status"] = status
    P["/api/drive/connect"] = connect
    P["/api/drive/disconnect"] = disconnect
    # plugins list: mark drive connectors connected when their rclone remote exists
    orig = app.plugins_list
    def plugins_list():
        r = orig()
        rs = remotes()
        for p in r:
            if p.get("id") in PROVIDERS:
                p["drive"] = True
                if PROVIDERS[p["id"]][0] in rs:
                    p = p
                    p["status"] = "connected"
                    p["desc"] = p["desc"].split(" Needs")[0] + " Connected: Jr browses and saves new copies with jr-drive."
        return r
    app.plugins_list = plugins_list
