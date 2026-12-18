#!/usr/bin/env python3
"""Junior app server (PWA backend). 127.0.0.1:18791, exposed to the tailnet only via Tailscale Serve.
Harness adapter lives in Adapter (OpenClaw today; Hermes can implement the same 4 methods)."""
import json, os, sqlite3, subprocess, threading, time, glob, socket, mimetypes, urllib.parse, re, hmac, stat
import sys as _sys; _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jrconfig as CF
import supervisor as SUP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
HOME = os.path.expanduser("~"); D = os.path.dirname(os.path.abspath(__file__))
STATE = CF.STATE; WS = CF.WS
TOKEN_FILE = CF.path("token_file"); TOKEN = ""
APPDB = CF.path("app_db")
TRANS = os.path.join(CF.OPENCLAW_HOME, "agents", CF.AGENT_ID, "agent", "openclaw-agent.sqlite")
INBOX = CF.path("alerts"); PAUSE = CF.path("pause_file"); GUARD = CF.path("guard_log")
VAPID_DIR = CF.path("vapid_dir")
AGENT = CF.AGENT_ID; SKEY = CF.SESSION_PREFIX; OPENCLAW = CF.OPENCLAW
_CH = [c for c in (CF.get("channels") or []) if isinstance(c, dict) and c.get("id")] or CF.DEFAULTS["channels"]
CHANNELS = [(c["id"], c.get("name") or c["id"], c.get("sub", "")) for c in _CH]
CHANNEL_CTX = {c["id"]: c.get("context") or ("Channel: %s." % (c.get("name") or c["id"])) for c in _CH}
MAIN_CH = CHANNELS[0][0]
THREAD_RE = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,79}")
def good_thread(th): return isinstance(th, str) and bool(THREAD_RE.fullmatch(th)) and ".." not in th
def load_token():
    """The app token is created by install.sh (secrets.token_urlsafe(32), mode 600). Refuse to run without a sane one."""
    try: st = os.stat(TOKEN_FILE)
    except FileNotFoundError: _sys.exit("Junior: no app token at %s. Run install.sh (or: python3 -c 'import secrets;print(secrets.token_urlsafe(32))' > %s; chmod 600 %s)" % (TOKEN_FILE, TOKEN_FILE, TOKEN_FILE))
    if st.st_uid != os.getuid() or st.st_mode & 0o077: _sys.exit("Junior: %s must be owned by you and mode 600 (chmod 600 it)." % TOKEN_FILE)
    t = open(TOKEN_FILE).read().strip()
    if len(t) < 32: _sys.exit("Junior: the app token in %s is shorter than 32 characters. Regenerate it with install.sh." % TOKEN_FILE)
    return t
def db():
    os.makedirs(os.path.dirname(APPDB), exist_ok=True)
    c = sqlite3.connect(APPDB, timeout=10); c.row_factory = sqlite3.Row
    c.executescript("create table if not exists msgs(id integer primary key, thread text, role text, text text, ts real, kind text default 'text');create table if not exists runs(id integer primary key, thread text, started real, ended real, status text, prompt text);create table if not exists push(endpoint text primary key, sub text)")
    return c
def thread_channel(thread):
    if thread in CHANNEL_CTX: return thread
    try:
        r = db().execute("select channel from threads where id=?", (thread,)).fetchone()
        return (r and r["channel"]) or MAIN_CH
    except Exception: return MAIN_CH
def channel_context(thread):
    return "[App thread id: %s | %s Reply to %s directly.]\n" % (thread, CHANNEL_CTX.get(thread_channel(thread), CHANNEL_CTX[MAIN_CH]), CF.OWNER)
def child_env():
    """Agent subprocesses get a minimal environment, not the server's full os.environ (which may hold API keys)."""
    env = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "TMPDIR", "SHELL") if k in os.environ}
    env["PATH"] = HOME + "/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    for k, v in os.environ.items():
        if k.startswith(("JUNIOR_", "JR_", "OPENCLAW_")): env[k] = v
    return env
class Adapter:
    """send(thread,text)->starts run; steps(thread,since_ts)->live activity; stop(thread)."""
    procs = {}
    @staticmethod
    def key(thread):
        try:
            r = db().execute("select gen from threads where id=?", (thread,)).fetchone()
            g = r["gen"] if r and r["gen"] else 0
        except Exception: g = 0
        return f"{SKEY}{thread}" + (f"-g{g}" if g else "")
    live = {}
    @classmethod
    def _attempt(cls, thread, key, msg, thinking, timeout):
        """One openclaw run with a stall watchdog. Returns (returncode, out, stalled)."""
        env = child_env()
        p = subprocess.Popen([OPENCLAW, "agent", "--agent", AGENT, "--session-key", key, "--thinking", thinking, "--timeout", str(timeout), "-m", msg], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        cls.procs[thread] = p; cls.live[thread] = key; flag = {"stalled": False}
        def watch():
            t0 = time.time(); last = t0
            while p.poll() is None:
                time.sleep(20)
                n = cls._last_event(key)
                if n: last = max(last, n)
                if time.time() - last > SUP.STALL_SECS and p.poll() is None:
                    flag["stalled"] = True; p.terminate()
                    try: p.wait(10)
                    except subprocess.TimeoutExpired: p.kill()
                    return
        threading.Thread(target=watch, daemon=True).start()
        try: out, _ = p.communicate(timeout=int(timeout) + 120)
        except subprocess.TimeoutExpired:
            flag["stalled"] = True; p.kill(); out, _ = p.communicate()
        out = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out or "").strip() or "(no reply)"
        return p.returncode, out, flag["stalled"]
    @classmethod
    def _last_event(cls, key):
        try:
            c = sqlite3.connect("file:" + TRANS + "?mode=ro", uri=True, timeout=5)
            r = c.execute("select current_session_id from session_nodes where session_key=?", (key,)).fetchone()
            if not r: return 0
            m = c.execute("select max(created_at) from transcript_events where session_id=?", (r[0],)).fetchone()[0]
            return (m or 0) / 1000.0
        except Exception: return 0
    @staticmethod
    def _ask(title, body, options, thread):
        args = [D + "/jr-ask", "--title", title, "--body", body, "--kind", "choice", "--thread", thread]
        for o in options: args += ["--option", o]
        subprocess.run([_sys.executable] + args, capture_output=True, timeout=20)
    @classmethod
    def send(cls, thread, text):
        if not good_thread(thread): raise ValueError("bad thread id")
        c = db()
        recent = [(r["role"], r["text"]) for r in c.execute("select role,text from msgs where thread=? order by ts desc limit 6", (thread,))][::-1]
        prev = c.execute("select id,status from runs where thread=? order by id desc limit 1", (thread,)).fetchone()
        c.execute("insert into msgs(thread,role,text,ts) values(?,?,?,?)", (thread, "user", text, time.time()))
        rid = c.execute("insert into runs(thread,started,status,prompt) values(?,?,?,?)", (thread, time.time(), "running", text[:200])).lastrowid; c.commit()
        def post(out, st):
            c2 = db(); c2.execute("insert into msgs(thread,role,text,ts) values(?,?,?,?)", (thread, "assistant", out[-8000:], time.time()))
            c2.execute("update runs set ended=?,status=? where id=?", (time.time(), st, rid)); c2.commit()
        def run():
            esc = SUP.is_escalation_answer(text)
            if esc == SUP.SAVE_TAG:
                post(SUP.SAVED_MSG, "done"); return
            if esc == SUP.DEEP_TAG:
                orig = next((t for r, t in reversed(recent) if r == "user" and not t.startswith(CF.ANS_PREFIX)), "")
                rc, out, stalled = cls._attempt(thread, cls.key(thread) + "-deep%d" % rid, SUP.rescue_prompt(orig, "failed twice, so this is a slower, careful attempt", recent, deep=True), "medium", 3600)
                why = SUP.classify(rc, out, stalled)
                if why: post("Still couldn't finish (%s). Saved for %s to look at." % (why, SUP.SAVE_WHO), "failed"); SUP.escalate(thread, orig, ["deep attempt " + why]); return
                post(out, "done"); notify("Jr replied", out[:140], f"/#chat/{thread}"); return
            note = ""
            if prev and prev["status"] == "rescued":
                last = next((t for r, t in reversed(recent) if r == "assistant"), "")
                note = "[Context: your last reply in this chat came from a retry session, so you may not remember it. It was: %s]\n" % last[:1500]
            rc, out, stalled = cls._attempt(thread, cls.key(thread), channel_context(thread) + note + text, "low", 1800)
            if rc in (-15, -9) and not stalled: post(out, "stopped"); return
            why = SUP.classify(rc, out, stalled)
            if not why:
                ok, missing = SUP.verify(text, out)
                if ok: post(out, "done"); notify("Jr replied", out[:140], f"/#chat/{thread}"); return
                why = "missed part of the request (%s)" % missing
            c3 = db(); c3.execute("insert into msgs(thread,role,text,ts,kind) values(?,?,?,?,?)", (thread, "assistant", "First try %s. Retrying with a fresh start..." % why, time.time(), "status")); c3.commit()
            first = out
            rc2, out2, st2 = cls._attempt(thread, cls.key(thread) + "-r%d" % rid, channel_context(thread) + SUP.rescue_prompt(text, why, recent), "low", 1500)
            if rc2 in (-15, -9) and not st2: post(out2, "stopped"); return
            why2 = SUP.classify(rc2, out2, st2)
            if not why2:
                ok2, miss2 = SUP.verify(text, out2)
                if ok2 or why.startswith("missed"):
                    post(out2, "rescued"); notify("Jr replied (after a retry)", out2[:140], f"/#chat/{thread}"); return
                why2 = "missed part again (%s)" % miss2
            keep = first if not SUP.classify(rc, first, stalled) else (out2 if not SUP.classify(rc2, out2, st2) else "")
            post(((keep + "\n\n---\n") if keep else "") + "I couldn't fully finish this (%s; then %s). Check Needs you: I can try again slowly, or save it for %s." % (why, why2, SUP.SAVE_WHO), "failed")
            SUP.escalate(thread, text, [why, why2], cls._ask)
            notify("Jr needs you", "Couldn't finish: " + text[:100], "/#needs")
        threading.Thread(target=run, daemon=True).start(); return rid
    @classmethod
    def stop(cls, thread):
        p = cls.procs.get(thread)
        if p and p.poll() is None: p.terminate(); return True
        return False
    @classmethod
    def steps(cls, thread, since):
        try:
            c = sqlite3.connect("file:" + TRANS + "?mode=ro", uri=True, timeout=5)
            r = c.execute("select current_session_id from session_nodes where session_key=?", (cls.live.get(thread) or cls.key(thread),)).fetchone()
            if not r: return []
            out = []
            for (ej,) in c.execute("select event_json from transcript_events where session_id=? and message_role='assistant' and created_at>? order by seq", (r[0], int(since * 1000))):
                if not ej: continue
                m = json.loads(ej).get("message", {})
                for b in m.get("content", []) if isinstance(m.get("content"), list) else []:
                    if b.get("type") == "toolCall": out.append({"k": "tool", "t": describe(b)})
                    elif b.get("type") == "thinking" and b.get("thinking"): out.append({"k": "think", "t": b["thinking"][:140]})
            return out[-12:]
        except Exception as e:
            return []
def describe(b):
    n, a = b.get("name", "tool"), b.get("arguments") or {}
    if n == "exec": return "Running " + str(a.get("command", ""))[:60]
    if n == "dispatch_action":
        act = (a.get("args") or {}).get("action") or a.get("action") or "browser"
        return {"navigate": "Opening a page", "snapshot": "Reading the page", "screenshot": "Taking a screenshot", "act": "Using the page", "upload": "Attaching a file"}.get(act, "Browser: " + str(act))
    return {"read": "Reading a file", "write": "Writing a file", "edit": "Editing a file", "memory_search": "Searching memory"}.get(n, n)
def notify(title, body, url="/"):
    try: subprocess.Popen([_sys.executable, D + "/push.py", title, body, url], env=child_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception: pass
def tasks():
    out = []
    c = db()
    for r in c.execute("select * from runs order by started desc limit 20"):
        out.append({"id": f"run{r['id']}", "title": r["prompt"][:90], "state": {"running": "working", "done": "review", "failed": "needs", "stopped": "closed", "rescued": "review"}.get(r["status"], "closed"), "ts": r["started"], "thread": r["thread"], "src": "chat"})
    return out
def needs():
    rows = []
    if INBOX and os.path.exists(INBOX):
        for l in list(open(INBOX))[-40:]:
            try: j = json.loads(l); rows.append({"title": j["title"], "body": j["body"], "ts": j["ts"], "url": j.get("url", "")})
            except Exception: pass
    return rows[::-1]
def up(port):
    s = socket.socket(); s.settimeout(0.7)
    try: s.connect(("127.0.0.1", port)); return True
    except Exception: return False
    finally: s.close()
def health():
    blocks = 0; day = time.strftime("%Y-%m-%d", time.gmtime())
    if os.path.exists(GUARD):
        for l in open(GUARD, errors="replace"):
            if day in l[:30]: blocks += '"ev":"block"' in l
    return {"paused": os.path.exists(PAUSE), "services": {n: up(int(p)) for n, p in (CF.get("services") or {}).items()}, "blocks_today": blocks}
def make_files():
    fs = []
    for pat in CF.get("make.file_globs") or []:
        for f in glob.glob(os.path.join(WS, pat)):
            f = os.path.realpath(f)
            if not f.startswith(WS + "/") or "/superseded/" in f or f.endswith(".notes.md") or not os.path.isfile(f): continue
            fs.append({"name": os.path.basename(f), "path": f.replace(WS + "/", ""), "ts": os.path.getmtime(f), "size": os.path.getsize(f)})
    return sorted(fs, key=lambda x: -x["ts"])[:60]

import base64, shutil
REG = json.load(open(D + "/registry.json")) if os.path.exists(D + "/registry.json") else []
_cache = {}
def cli_json(args, ttl=60):
    k = tuple(args); t = _cache.get(k)
    if t and time.time() - t[0] < ttl: return t[1]
    try:
        o = subprocess.run(args, capture_output=True, text=True, timeout=45).stdout
        v = json.loads(o[o.index("{"):])
    except Exception: v = {}
    _cache[k] = (time.time(), v); return v
def skills_list():
    d = cli_json([OPENCLAW, "skills", "list", "--json"], 120)
    out = []
    for s in d.get("skills", []):
        out.append({"name": s["name"], "emoji": s.get("emoji") or "", "desc": s.get("description", ""), "ready": bool(s.get("eligible")) and not s.get("disabled"), "source": s.get("source", ""), "custom": s.get("source", "").endswith("managed") or s.get("source", "") == "openclaw-managed", "invocable": s.get("userInvocable", True)})
    return sorted(out, key=lambda x: (not x["ready"], x["name"]))
def mcp_configured():
    try:
        o = subprocess.run([OPENCLAW, "mcp", "show"], capture_output=True, text=True, timeout=30).stdout
        return json.loads(o[o.index("{"):]) if "{" in o else {}
    except Exception: return {}
def plugins_list():
    conf = mcp_configured(); names = set((conf.get("servers") or conf).keys()) if isinstance(conf, dict) else set()
    items = []
    for r in REG:
        x = dict(r); x.pop("mcp", None)
        if r["kind"] == "mcp" and r["id"] in names: x["status"] = "connected"
        items.append(x)
    return items
def usage():
    ss = cli_json([OPENCLAW, "sessions", "--json"], 20).get("sessions", [])
    mine = [x for x in ss if x["key"].startswith(SKEY)]
    cur = max(mine, key=lambda x: x.get("updatedAt", 0)) if mine else {}
    # Speed is not reported: nothing here measures it yet (TODO: measure tokens/s from transcript timings).
    return {"context": {"used": cur.get("totalTokens") or 0, "max": cur.get("contextTokens") or int(CF.get("model.context_max") or 262144), "thread": cur.get("key", "").replace(SKEY, "")},
            "compact": {"on": True, "keep": 24000}, "model": {"name": str(CF.get("model.display_name") or ""), "tps": None, "cost": "$0, runs on your Mac"},
            # Count only this app's threads (supervisor retries roll up into their thread), not other agents or CLI tests.
            "sessions": len({re.sub(r"-(r|deep)[0-9a-z]+$", "", x["key"]) for x in mine}),
            "week": [{"d": "tokens", "v": sum(x.get("totalTokens") or 0 for x in mine)}]}
def slug(n): return re.sub(r"[^a-z0-9-]+", "-", n.lower()).strip("-")[:40]
def create_skill(name, desc, body):
    sl = slug(name)
    if not sl or not desc.strip() or not body.strip(): return {"error": "need name, description and instructions"}
    d = os.path.join(CF.OPENCLAW_HOME, "skills", sl); os.makedirs(d, exist_ok=True)
    if os.path.exists(d + "/SKILL.md"): return {"error": "skill exists"}
    open(d + "/SKILL.md", "w").write("---\nname: %s\ndescription: %s\n---\n\n%s\n" % (sl, json.dumps(desc.strip().replace("\n", " ")[:300]), body.strip()[:6000]))
    _cache.clear(); return {"ok": True, "name": sl}
def mcp_add(pid, remove=False):
    r = next((x for x in REG if x["id"] == pid and x["kind"] == "mcp"), None)
    if not r: return {"error": "not installable here"}
    if not remove and not CF.get("plugins.allow_registry_installs"):
        return {"error": "Installing MCP servers from the app is off. Set plugins.allow_registry_installs=true in config.json to allow it (it runs npx/uvx packages from the internet; they are not version-pinned yet, see SECURITY.md)."}
    cmd = [OPENCLAW, "mcp", "set", pid, json.dumps(r["mcp"])] if not remove else [OPENCLAW, "mcp", "unset", pid]
    o = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    subprocess.run([OPENCLAW, "mcp", "reload"], capture_output=True, text=True, timeout=30)
    return {"ok": o.returncode == 0, "out": (o.stdout + o.stderr)[-300:]}
def _threads_tbl(c):
    c.execute("create table if not exists threads(id text primary key,name text,ts real)")
    cols = [r[1] for r in c.execute("pragma table_info(threads)")]
    if "channel" not in cols: c.execute("alter table threads add column channel text default 'everything'")
    for col, d in (("pinned", "integer default 0"), ("deleted", "real"), ("gen", "integer default 0")):
        if col not in cols: c.execute(f"alter table threads add column {col} {d}")
def _ensure_thread(c, tid):
    _threads_tbl(c); c.execute("insert or ignore into threads(id,name,ts,channel) values(?,?,?,?)", (tid, "", time.time(), tid if tid in CHANNEL_CTX else MAIN_CH))
def thread_action(body):
    tid = str(body.get("id", "")); a = body.get("action")
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,79}", tid) or ".." in tid: return {"error": "bad id"}
    c = db(); _ensure_thread(c, tid)
    main = tid in CHANNEL_CTX
    if a == "rename": c.execute("update threads set name=? where id=?", (str(body.get("name", ""))[:60], tid))
    elif a == "pin": c.execute("update threads set pinned=? where id=?", (1 if body.get("on", True) else 0, tid))
    elif a == "move":
        ch = body.get("channel");
        if main or ch not in CHANNEL_CTX: return {"error": "cannot move"}
        c.execute("update threads set channel=? where id=?", (ch, tid))
    elif a == "delete":
        Adapter.stop(tid)
        if main: return thread_action({"id": tid, "action": "clear"})
        c.execute("update threads set deleted=? where id=?", (time.time(), tid))
    elif a == "restore": c.execute("update threads set deleted=null where id=?", (tid,))
    elif a == "clear":
        Adapter.stop(tid); old = Adapter.key(tid)
        c.execute("update msgs set thread=? where thread=?", ("trash:" + tid + ":" + str(int(time.time())), tid))
        c.execute("update threads set gen=coalesce(gen,0)+1 where id=?", (tid,)); c.commit()
        threading.Thread(target=lambda: subprocess.run([OPENCLAW, "sessions", "delete", "--agent", AGENT, "--yes", old], capture_output=True, timeout=60), daemon=True).start()
    elif a == "purge":
        if main: return {"error": "main channel chats can only be cleared"}
        key = Adapter.key(tid)
        c.execute("delete from msgs where thread=?", (tid,)); c.execute("delete from runs where thread=?", (tid,)); c.execute("delete from threads where id=?", (tid,)); c.commit()
        o = subprocess.run([OPENCLAW, "sessions", "delete", "--agent", AGENT, "--yes", key], capture_output=True, text=True, timeout=60)
        return {"ok": True, "session_deleted": o.returncode == 0}
    elif a == "compact":
        o = subprocess.run([OPENCLAW, "sessions", "compact", "--agent", AGENT, Adapter.key(tid)], capture_output=True, text=True, timeout=600)
        return {"ok": o.returncode == 0, "out": (o.stdout + o.stderr)[-300:]}
    else: return {"error": "unknown action"}
    c.commit(); return {"ok": True}
def purge_old_trash():
    try:
        c = db(); _threads_tbl(c); cut = time.time() - 30 * 86400
        for r in c.execute("select id from threads where deleted is not null and deleted<?", (cut,)).fetchall(): thread_action({"id": r["id"], "action": "purge"})
        c.execute("delete from msgs where thread like 'trash:%' and ts<?", (cut,)); c.commit()
    except Exception: pass
def new_thread(name, channel=None):
    tid = "s-" + str(int(time.time() * 1000)); c = db(); _threads_tbl(c)
    c.execute("insert into threads(id,name,ts,channel) values(?,?,?,?)", (tid, (name or "").strip()[:60], time.time(), channel if channel in CHANNEL_CTX else MAIN_CH)); c.commit(); return {"id": tid}
def chats(channel=None, trash=False):
    c = db(); _threads_tbl(c); c.commit()
    meta = {r["id"]: r for r in c.execute("select * from threads")}
    dele = {k for k, r in meta.items() if r["deleted"]}
    names = {k: (r["name"], r["channel"] or MAIN_CH, r["ts"]) for k, r in meta.items() if (k in dele) == bool(trash)}
    out = []
    for r in c.execute("select thread, max(ts) ts, count(*) n from msgs group by thread"):
        th = r["thread"]
        if th.startswith(("make-", "qa-", "s-test", "trash:")): continue
        if (th in dele) != bool(trash): continue
        ch = th if th in CHANNEL_CTX else names.get(th, ("", MAIN_CH, 0))[1]
        if channel and channel != "all" and ch != channel: continue
        first = c.execute("select text from msgs where thread=? and role='user' order by ts limit 1", (th,)).fetchone()
        last = c.execute("select role,text from msgs where thread=? order by ts desc limit 1", (th,)).fetchone()
        nm = names.get(th, ("",))[0] or (dict((a, b) for a, b, _ in CHANNELS).get(th) if th in CHANNEL_CTX else "") or ((first["text"] if first else "New chat")[:48])
        out.append({"id": th, "name": nm, "channel": ch, "ts": r["ts"], "n": r["n"], "last": (last["text"] if last else "")[:120], "main": th in CHANNEL_CTX})
    for tid, (nm, ch, ts) in names.items():
        if tid in CHANNEL_CTX or (not trash and time.time() - (ts or 0) > 600): continue
        if not any(o["id"] == tid for o in out) and (not channel or channel in ("all", ch)):
            out.append({"id": tid, "name": nm or "New chat", "channel": ch, "ts": ts, "n": 0, "last": "", "main": False})
    for o in out: o["pinned"] = bool(meta.get(o["id"]) and meta[o["id"]]["pinned"]); o["deleted"] = o["id"] in dele
    if trash: return sorted(out, key=lambda x: -x["ts"])
    for a, b, _ in CHANNELS:
        if not any(o["id"] == a for o in out) and (not channel or channel in ("all", a)):
            out.append({"id": a, "name": b, "channel": a, "ts": 0, "n": 0, "last": "", "main": True, "pinned": False, "deleted": False})
    return sorted(out, key=lambda x: (-x["main"], -x.get("pinned", False), -x["ts"]))
CHANNEL_FEEDS = {}   # channel id -> fn() -> [items]; add-on packs register feeds here (none in core)
def channel_feed(channel):
    fn = CHANNEL_FEEDS.get(channel)
    try: return fn() if fn else []
    except Exception: return []
def transcript(key):
    if not re.fullmatch(r"[a-z0-9:_-]{1,80}", key or ""): return {"error": "bad key"}
    sk = key if key.startswith("agent:") else "agent:%s:" % AGENT + key
    try:
        c = sqlite3.connect("file:" + TRANS + "?mode=ro", uri=True, timeout=5)
        r = c.execute("select current_session_id from session_nodes where session_key=?", (sk,)).fetchone()
        if not r: return {"items": []}
        items = []
        for role, ej, ts in c.execute("select message_role, event_json, created_at from transcript_events where session_id=? and message_role in ('user','assistant') order by seq", (r[0],)):
            if not ej: continue
            m = json.loads(ej).get("message", {}); cont = m.get("content")
            if isinstance(cont, str): items.append({"k": role, "t": cont[:3000], "ts": ts / 1000}); continue
            for b in cont or []:
                if b.get("type") == "text" and b.get("text", "").strip(): items.append({"k": role, "t": b["text"][:3000], "ts": ts / 1000})
                elif b.get("type") == "toolCall": items.append({"k": "tool", "t": describe(b), "ts": ts / 1000})
        return {"items": items[-200:]}
    except Exception as e: return {"error": str(e)[:200]}
def channels():
    out = [{"id": a, "name": b, "sub": c} for a, b, c in CHANNELS]
    try:
        c = db(); c.execute("create table if not exists threads(id text primary key,name text,ts real)")
        out += [{"id": r["id"], "name": r["name"], "sub": "Session"} for r in c.execute("select * from threads order by ts desc limit 12")]
    except Exception: pass
    return out
def save_upload(name, b64):
    d = WS + "/uploads"; os.makedirs(d, exist_ok=True)
    raw = base64.b64decode(b64)
    if len(raw) > 25_000_000: return {"error": "too big"}
    fn = time.strftime("%Y%m%d-%H%M%S-") + re.sub(r"[^A-Za-z0-9._-]", "_", name)[:60]
    open(d + "/" + fn, "wb").write(raw); return {"path": "uploads/" + fn, "abs": d + "/" + fn}

# ---- feature modules: features/*.py each define register(app); app is this module.
# They add handlers to ROUTES_GET / ROUTES_POST: path -> fn(handler, qs_or_body). Path ending in '*' = prefix match.
# fn returns a JSON-able object, or None if it already wrote the response (use handler.raw()).
import importlib.util, sys as _sys, traceback as _tb
ROUTES_GET, ROUTES_POST = {}, {}
FEATURE_ERRORS = {}
def _route(table, p):
    if p in table: return table[p]
    for k, fn in table.items():
        if k.endswith("*") and p.startswith(k[:-1]): return fn
    return None
def load_features():
    me = _sys.modules[__name__]
    for f in sorted(glob.glob(D + "/features/*.py")):
        n = "feat_" + os.path.basename(f)[:-3]
        try:
            spec = importlib.util.spec_from_file_location(n, f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); m.register(me)
        except Exception: FEATURE_ERRORS[n] = _tb.format_exc()[-800:]

# ---- auth. The app token only ever travels in the X-Jr-Token header. URLs that a browser loads by itself
# (<img>, <video>, <iframe>, downloads, file links) carry a short-lived "media key" instead: an HMAC ticket that is
# accepted ONLY on the read-only GET routes below, never as API auth, and dies on restart or after MEDIA_TTL.
import hashlib, secrets as _secrets
_MK_SECRET = _secrets.token_bytes(32); MEDIA_TTL = 6 * 3600
MEDIA_ROUTES = ("/api/file", "/api/make2/view/", "/api/make2/download/", "/api/make2/thumb/", "/api/make2/media/", "/api/make2/export/")
def media_key():
    exp = int(time.time()) + MEDIA_TTL
    return "%d.%s" % (exp, hmac.new(_MK_SECRET, b"media|%d" % exp, hashlib.sha256).hexdigest()[:40])
def media_key_ok(k):
    try: exp_s, sig = k.split(".", 1); exp = int(exp_s)
    except Exception: return False
    if exp < time.time() or exp > time.time() + MEDIA_TTL + 60: return False
    return hmac.compare_digest(sig, hmac.new(_MK_SECRET, b"media|%d" % exp, hashlib.sha256).hexdigest()[:40])
SAFE_INLINE = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".md", ".csv", ".json", ".mp4", ".m4a", ".mp3", ".wav"}
PUSH_HOSTS = ("fcm.googleapis.com", ".push.apple.com", "updates.push.services.mozilla.com", ".push.services.mozilla.com", ".notify.windows.com")
def push_endpoint_ok(ep):
    u = urllib.parse.urlparse(ep if isinstance(ep, str) else "")
    h = (u.hostname or "").lower()
    return u.scheme == "https" and any(h == x.lstrip(".") or (x.startswith(".") and h.endswith(x)) for x in PUSH_HOSTS)
def host_ok(host):
    """DNS-rebinding guard: only loopback names, your tailnet (*.ts.net) or server.allowed_hosts."""
    h = (host or "").strip().lower()
    h = h[1:h.index("]")] if h.startswith("[") and "]" in h else h.rsplit(":", 1)[0] if h.count(":") == 1 else h
    allowed = {"127.0.0.1", "localhost", "::1"} | {str(x).lower() for x in (CF.get("server.allowed_hosts") or [])}
    return h in allowed or h.endswith(".ts.net")
class H(BaseHTTPRequestHandler):
    timeout = 60
    def log_message(self, *a): pass
    def raw(self, b, ctype="application/octet-stream", code=200, headers=None):
        if isinstance(b, str): b = b.encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        for k, v in (headers or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)
    def js(self, obj, code=200):
        b = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def authed(self):
        h = self.headers.get("X-Jr-Token", "")
        if h and TOKEN and hmac.compare_digest(h.encode(), TOKEN.encode()): return True
        u = urllib.parse.urlparse(self.path)
        if self.command == "GET" and u.path.startswith(MEDIA_ROUTES):
            return media_key_ok(urllib.parse.parse_qs(u.query).get("k", [""])[0])
        return False
    def do_GET(self):
        if not host_ok(self.headers.get("Host")): return self.js({"error": "bad host"}, 421)
        u = urllib.parse.urlparse(self.path); p = u.path; qs = urllib.parse.parse_qs(u.query)
        if p.startswith("/api/"):
            if not self.authed(): return self.js({"error": "auth"}, 401)
            if p == "/api/config/public": return self.js(CF.public())
            if p == "/api/channels": return self.js(channels())
            if p == "/api/memory": return self.js(sorted([{"name": os.path.basename(f), "ts": os.path.getmtime(f), "size": os.path.getsize(f)} for f in glob.glob(WS + "/memory/*.md")], key=lambda x: -x["ts"])[:80])
            if p == "/api/chats": return self.js(chats(qs.get("channel", [None])[0], qs.get("trash", [""])[0] == "1"))
            if p == "/api/channel_feed": return self.js(channel_feed(qs.get("channel", [""])[0]))
            if p == "/api/transcript": return self.js(transcript(qs.get("key", [""])[0]))
            if p == "/api/skills": return self.js(skills_list())
            if p == "/api/plugins": return self.js(plugins_list())
            if p == "/api/usage": return self.js(usage())
            if p == "/api/messages":
                th = qs.get("thread", [MAIN_CH])[0]; since = float(qs.get("since", ["0"])[0])
                c = db(); ms = [dict(r) for r in c.execute("select id,role,text,ts from msgs where thread=? and ts>? order by ts", (th, since))]
                run = c.execute("select id,started,status from runs where thread=? order by started desc limit 1", (th,)).fetchone()
                active = bool(run and run["status"] == "running")
                return self.js({"messages": ms, "active": active, "steps": Adapter.steps(th, run["started"]) if active else []})
            if p == "/api/tasks": return self.js(tasks())
            if p == "/api/needs": return self.js(needs())
            if p == "/api/health": return self.js(health())
            if p == "/api/vapid":
                f = os.path.join(VAPID_DIR, "vapid_pub_b64")
                if not os.path.isfile(f): return self.js({"error": "push not set up (run install.sh)"}, 503)
                return self.js({"key": open(f).read().strip()})
            if p == "/api/make": return self.js(make_files())
            if p == "/api/file":
                f = os.path.realpath(os.path.join(WS, qs.get("path", [""])[0]))
                if not f.startswith(WS + "/") or not os.path.isfile(f): return self.js({"error": "nf"}, 404)
                ext = os.path.splitext(f)[1].lower(); b = open(f, "rb").read()
                if ext in (".md", ".txt", ".csv"): ctype = "text/plain; charset=utf-8"
                elif ext in SAFE_INLINE: ctype = mimetypes.guess_type(f)[0] or "application/octet-stream"
                else: ctype = "application/octet-stream"   # never render workspace .html/.svg in the app's origin
                hd = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox; default-src 'none'; img-src 'self'; media-src 'self'; style-src 'unsafe-inline'",
                      "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}
                if ext not in SAFE_INLINE: hd["Content-Disposition"] = 'attachment; filename="%s"' % re.sub(r'[^A-Za-z0-9._-]', '_', os.path.basename(f))
                return self.raw(b, ctype, 200, hd)
            if p == "/api/features": return self.js({"get": sorted(ROUTES_GET), "post": sorted(ROUTES_POST), "errors": FEATURE_ERRORS})
            fn = _route(ROUTES_GET, p)
            if fn:
                try:
                    r = fn(self, qs)
                    return None if r is None else self.js(r)
                except Exception as e: return self.js({"error": str(e)[:300]}, 500)
            return self.js({"error": "nf"}, 404)
        f = "index.html" if p in ("/", "") else p.lstrip("/")
        f = os.path.realpath(os.path.join(D, "static", f))
        if not f.startswith(D + "/static/") or not os.path.isfile(f): self.send_response(404); self.end_headers(); return
        b = open(f, "rb").read(); self.send_response(200); self.send_header("Content-Type", mimetypes.guess_type(f)[0] or "application/octet-stream"); self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Referrer-Policy", "no-referrer")
        if f.endswith(".html"): self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; frame-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        if not host_ok(self.headers.get("Host")): return self.js({"error": "bad host"}, 421)
        if not self.authed(): return self.js({"error": "auth"}, 401)
        try: n = int(self.headers.get("Content-Length") or 0)
        except ValueError: return self.js({"error": "bad length"}, 400)
        if n < 0: return self.js({"error": "bad length"}, 400)
        n = min(n, 40_000_000)
        try: body = json.loads(self.rfile.read(n) or b"{}") if n else {}
        except Exception: return self.js({"error": "bad json"}, 400)
        if not isinstance(body, dict): return self.js({"error": "body must be an object"}, 400)
        p = urllib.parse.urlparse(self.path).path
        if p == "/api/mediakey": return self.js({"k": media_key(), "ttl": MEDIA_TTL})
        if p in ("/api/send", "/api/stop") and not good_thread(body.get("thread", MAIN_CH)): return self.js({"error": "bad thread"}, 400)
        if p == "/api/send":
            if os.path.exists(PAUSE): return self.js({"error": "Jr is paused"}, 409)
            return self.js({"run": Adapter.send(body.get("thread", MAIN_CH), str(body.get("text", ""))[:8000])})
        if p == "/api/stop": return self.js({"stopped": Adapter.stop(body.get("thread", MAIN_CH))})
        if p == "/api/pause": open(PAUSE, "w").write(time.strftime("%F %T")); return self.js({"paused": True})
        if p == "/api/resume":
            try: os.remove(PAUSE)
            except FileNotFoundError: pass
            return self.js({"paused": False})
        if p == "/api/skill/create": return self.js(create_skill(body.get("name", ""), body.get("desc", ""), body.get("body", "")))
        if p == "/api/plugin/add": return self.js(mcp_add(body.get("id", "")))
        if p == "/api/plugin/remove": return self.js(mcp_add(body.get("id", ""), True))
        if p == "/api/thread": return self.js(new_thread(body.get("name", ""), body.get("channel", MAIN_CH)))
        if p == "/api/thread/action": return self.js(thread_action(body))
        if p == "/api/thread/rename":
            if not good_thread(body.get("id", "")): return self.js({"error": "bad id"}, 400)
            c = db(); _threads_tbl(c); c.execute("insert or ignore into threads(id,name,ts,channel) values(?,?,?,?)", (body.get("id", ""), "", time.time(), thread_channel(body.get("id", "")))); c.execute("update threads set name=? where id=?", (str(body.get("name", ""))[:60], body.get("id", ""))); c.commit(); return self.js({"ok": True})
        if p == "/api/upload": return self.js(save_upload(body.get("name", "file"), body.get("data", "")))
        if p == "/api/subscribe":
            ep = body.get("endpoint"); keys = body.get("keys") or {}
            if not push_endpoint_ok(ep) or not isinstance(keys, dict) or not all(isinstance(keys.get(k), str) and keys.get(k) for k in ("p256dh", "auth")):
                return self.js({"error": "unsupported push endpoint"}, 400)
            c = db()
            if c.execute("select count(*) from push").fetchone()[0] >= 20 and not c.execute("select 1 from push where endpoint=?", (ep,)).fetchone():
                return self.js({"error": "too many push subscriptions"}, 400)
            c.execute("insert or replace into push values(?,?)", (ep, json.dumps({"endpoint": ep, "keys": {"p256dh": keys["p256dh"], "auth": keys["auth"]}}))); c.commit(); return self.js({"ok": True})
        fn = _route(ROUTES_POST, p)
        if fn:
            try:
                r = fn(self, body)
                return None if r is None else self.js(r)
            except Exception as e: return self.js({"error": str(e)[:300]}, 500)
        return self.js({"error": "nf"}, 404)
LOOPBACK = ("127.0.0.1", "::1", "localhost")
class _Server6(ThreadingHTTPServer): address_family = socket.AF_INET6
def bind_host():
    """Junior must listen on loopback and be reached through `tailscale serve` (never Funnel).
    Anything else needs BOTH server.bind in config.json AND the env var JUNIOR_UNSAFE_BIND=1."""
    host = os.environ.get("JUNIOR_BIND") or str(CF.get("server.bind") or "127.0.0.1")
    if host not in LOOPBACK:
        if os.environ.get("JUNIOR_UNSAFE_BIND") != "1":
            _sys.exit("Junior: refusing to bind %s. Junior listens on 127.0.0.1 behind `tailscale serve`. "
                      "If you really mean it, set JUNIOR_UNSAFE_BIND=1 (anyone who can reach that address can try your token)." % host)
        print("!" * 72 + "\nWARNING: Junior is listening on %s, not loopback (JUNIOR_UNSAFE_BIND=1).\n" % host + "!" * 72, file=_sys.stderr, flush=True)
    return host
if __name__ == "__main__":
    host = bind_host()
    port = int(os.environ.get("JR_APP_PORT") or CF.get("server.port") or 18791)
    TOKEN = load_token()
    c0 = db()
    if port == int(CF.get("server.port") or 18791): c0.execute("update runs set status='failed', ended=? where status='running'", (time.time(),)); c0.commit()
    purge_old_trash(); load_features()
    (_Server6 if ":" in host else ThreadingHTTPServer)((host, port), H).serve_forever()
