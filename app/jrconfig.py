"""Junior configuration. Stdlib only. Imported by server.py, supervisor.py, brief.py, push.py, the
features and the jr-* CLIs, so every personal or machine-specific value lives in ONE gitignored file.

Lookup order for the config file:
  1. $JUNIOR_CONFIG (explicit path)
  2. $JUNIOR_HOME/config.json   (JUNIOR_HOME defaults to ~/.junior)
  3. <repo>/config.json          (handy for development; gitignored)
Missing keys fall back to DEFAULTS below. See config.example.json for a neutral, documented example.
"""
import copy, json, os

HOME = os.path.expanduser("~")
APP_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(APP_DIR)
JUNIOR_HOME = os.path.realpath(os.path.expanduser(os.environ.get("JUNIOR_HOME") or "~/.junior"))

DEFAULTS = {
    "owner": {"name": "You"},
    "device_label": "My Mac",
    "brand": {"name": "Junior", "short": "Jr"},
    "agent": {"id": "junior"},
    "openclaw": {"home": "~/.openclaw", "bin": "openclaw"},
    "model": {
        # Public Ollama tag; needs Ollama 0.40.22 or newer.
        "verify": "qwen4:35b-a3b",
        "display_name": "Qwen4 35B-A3B (local, via Ollama)",
        "context_max": 262144,
        "ollama_url": "http://127.0.0.1:11434",
    },
    "server": {"port": 18791, "bind": "127.0.0.1"},
    "paths": {
        "state_dir": "",        # default: JUNIOR_HOME
        "workspace": "",        # default: <state_dir>/workspace (the OpenClaw agent workspace)
        "app_db": "",           # default: <state_dir>/app.db
        "token_file": "",       # default: <state_dir>/app-token
        "pause_file": "",       # default: <state_dir>/PAUSE
        "takeover_file": "",    # default: <state_dir>/TAKEOVER
        "guard_log": "",        # default: <state_dir>/guard.log
        "vapid_dir": "",        # default: <state_dir>  (vapid_private.pem, vapid_pub_b64)
        "escalations_log": "",  # default: <workspace>/memory/escalations.md
        "deadlines": "",        # default: <workspace>/memory/deadlines.md
        "alerts": "",           # optional JSONL feed shown in "Needs you" (one {"title","body","ts","url"} per line)
    },
    "escalation": {
        # Who a failed task is "saved for". Empty -> "Save it for later".
        "reviewer": "",
    },
    "channels": [
        {"id": "everything", "name": "Everything", "sub": "Your main channel", "context": "Channel: Everything (main chat)."},
    ],
    "services": {"Local model": 11434, "Agent gateway": 18789},
    "chrome": {"path": ""},     # Chrome / Chromium binary for PDF/PNG export and thumbnails (never bundled)
    "rclone": {"path": ""},     # rclone binary for the Drive connector (never bundled)
    "push": {"vapid_subject": "mailto:junior@localhost.invalid"},
    "addons": {
        "voice": {"path": ""},  # directory with .venv/bin/python + kokoro_say.py (separately installed, GPL parts)
        "image": {"cmd": ""},   # path to a jr-image compatible command
        "video": {"cmd": ""},   # path to a jr-video compatible command (Remotion: check its licence)
    },
    "make": {"file_globs": ["memory/*brief*.md"]},
    "timezone": "",
    "plugins": {"allow_registry_installs": False},
}


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict): out[k] = _merge(out[k], v)
        else: out[k] = v
    return out


def config_path():
    for p in (os.environ.get("JUNIOR_CONFIG"), os.path.join(JUNIOR_HOME, "config.json"), os.path.join(REPO_DIR, "config.json")):
        if p and os.path.isfile(os.path.expanduser(p)): return os.path.expanduser(p)
    return None


def load():
    p = config_path(); raw = {}
    if p:
        with open(p) as f: raw = json.load(f)
    return _merge(DEFAULTS, raw)


CFG = load()


def get(dotted, default=None):
    cur = CFG
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur: return default
        cur = cur[part]
    return cur


def _p(v): return os.path.realpath(os.path.expanduser(v)) if v else ""  # canonical: callers compare realpaths


STATE = _p(get("paths.state_dir")) or JUNIOR_HOME
WS = _p(get("paths.workspace")) or os.path.realpath(os.path.join(STATE, "workspace"))


def path(key):
    """Resolved absolute path for paths.<key>, with the documented defaults."""
    v = _p(get("paths." + key))
    if v: return v
    return {
        "state_dir": STATE, "workspace": WS,
        "app_db": os.path.join(STATE, "app.db"),
        "token_file": os.path.join(STATE, "app-token"),
        "pause_file": os.path.join(STATE, "PAUSE"),
        "takeover_file": os.path.join(STATE, "TAKEOVER"),
        "guard_log": os.path.join(STATE, "guard.log"),
        "vapid_dir": STATE,
        "escalations_log": os.path.join(WS, "memory", "escalations.md"),
        "deadlines": os.path.join(WS, "memory", "deadlines.md"),
        "alerts": "",
    }.get(key, "")


OWNER = str(get("owner.name") or "You")
AGENT_ID = str(get("agent.id") or "junior")
SESSION_PREFIX = "agent:%s:app-" % AGENT_ID
OPENCLAW_HOME = _p(get("openclaw.home")) or os.path.join(HOME, ".openclaw")
OPENCLAW = str(get("openclaw.bin") or "openclaw")
REVIEWER = str(get("escalation.reviewer") or "")
# The exact text a "Needs you" answer is delivered with. Shared by server.py, supervisor.py and features/approvals.py.
ANS_PREFIX = '[%s answered your question "' % OWNER


def which(name, configured=""):
    """A configured binary path if it exists, else the first match on PATH (plus Homebrew/~/.local/bin)."""
    c = _p(configured)
    if c and os.path.isfile(c) and os.access(c, os.X_OK): return c
    import shutil
    extra = os.pathsep.join([os.path.join(HOME, ".local/bin"), "/opt/homebrew/bin", "/usr/local/bin"])
    return shutil.which(name, path=os.environ.get("PATH", "") + os.pathsep + extra) or ""


def chrome_path():
    c = _p(get("chrome.path"))
    if c and os.path.isfile(c): return c
    for cand in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                 "/Applications/Chromium.app/Contents/MacOS/Chromium"):
        if os.path.isfile(cand): return cand
    return which("chromium") or which("google-chrome") or ""


def public():
    """Non-secret values the PWA may show (served at /api/config/public)."""
    return {"owner_name": OWNER, "device_label": str(get("device_label") or "My Mac"),
            "brand": get("brand") or {"name": "Junior", "short": "Jr"}, "reviewer": REVIEWER,
            "channels": [{"id": c.get("id"), "name": c.get("name"), "sub": c.get("sub", "")} for c in (get("channels") or [])],
            "services": list((get("services") or {}).keys())}


def is_primary():
    """True for the production server instance (test instances on other ports must not start background loops)."""
    port = int(get("server.port") or 18791)
    return int(os.environ.get("JR_APP_PORT") or port) == port


# ---- headless Chrome rendering of agent-written HTML (exports, thumbnails).
# The page is untrusted: render a copy with a strict CSP injected, behind a dead proxy, so its scripts cannot
# reach localhost services or the internet while Chrome renders it.
RENDER_CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob: file:; "
              "font-src data: file:; media-src data: blob: file:; connect-src 'none'; form-action 'none'; base-uri 'none'")
CHROME_SAFE_FLAGS = ["--proxy-server=127.0.0.1:9", "--proxy-bypass-list=<-loopback>", "--disable-background-networking",
                     "--disable-component-update", "--disable-sync", "--no-default-browser-check"]


def render_copy(src):
    """Write a CSP-locked sibling copy of src (same dir, so relative assets still load). Caller removes it."""
    import secrets, re as _re
    s = open(src, encoding="utf-8", errors="replace").read()
    meta = '<meta http-equiv="Content-Security-Policy" content="%s">' % RENDER_CSP
    # Exports must capture the finished frame, never a slide mid fade-in.
    meta += ('<style>*,*::before,*::after{transition:none!important;animation-duration:0s!important;'
             'animation-delay:0s!important;animation-iteration-count:1!important}</style>')
    m = _re.search(r"<head[^>]*>", s, _re.I)
    s = (s[:m.end()] + meta + s[m.end():]) if m else ("<head>" + meta + "</head>" + s)
    out = os.path.join(os.path.dirname(src), ".jr-render-%s.html" % secrets.token_hex(6))
    with open(out, "w", encoding="utf-8") as f: f.write(s)
    return out
