"""Jr App feature: approvals ("Needs you"), suggestions, review states, per-action autonomy rules.
API prefix /api/approvals/. Tables live in app.db (shared with the jr-ask / jr-suggest CLIs)."""
import json, os, sqlite3, threading, time

SCHEMA = """
create table if not exists approvals(id integer primary key, created real, source text, thread text, title text, body text,
  kind text default 'choice', options text, status text default 'pending', answer text, answered_at real, ref text);
create table if not exists suggestions(id integer primary key, created real, title text, body text, prompt text,
  status text default 'new', source text);
create table if not exists task_state(task_id text primary key, state text, updated real);
create table if not exists rules(key text primary key, label text, value text, locked integer default 0, note text);
create table if not exists approvals_outbox(id integer primary key, approval_id integer, thread text, text text,
  created real, delivered real, run_id integer);
"""
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jrconfig as CF
OWNER = CF.OWNER
WHO = OWNER if OWNER != "You" else "the user"
# Generic defaults. Add-on packs may add their own rules. These are ADVISORY: the model reads them from
# memory/autonomy-rules.md. Only what jr-guard blocks is enforced in code.
SEED_RULES = [
    ("send_email", "Send email", "ask", 0, ""),
    ("draft_email", "Draft email (not send)", "auto", 0, ""),
    ("calendar_changes", "Change the calendar", "ask", 0, "Create, move or cancel events."),
    ("install_plugins", "Install plugins and skills", "ask", 0, ""),
    ("create_artifacts", "Make docs, decks, sites, artifacts", "auto", 0, "Local, self-contained files only."),
    ("research_web", "Research the web", "auto", 0, "Read-only browsing."),
    ("message_people", "Message people", "ask", 0, "Any DM, chat or text to a person."),
    ("post_publicly", "Post publicly", "never", 0, "Social posts, comments, reviews."),
    ("spend_money", "Spend money", "never", 1, "No purchases, payments or subscriptions."),
    ("passwords_codes", "Passwords, 2FA and email codes", "never", 1, "Typed by %s only, through Take control." % WHO),
    ("captcha", "Solve CAPTCHAs", "never", 1, "Stop and hand over to %s." % WHO),
    ("account_creation", "Create accounts", "never", 1, "Only %s creates accounts." % WHO),
]
VALUES = ("auto", "ask", "never")
APP = None
_started = False
_kick = threading.Event()


def nopush():
    return os.environ.get("JR_APPROVALS_NOPUSH") == "1"


def conn():
    c = APP.db()
    c.executescript(SCHEMA)
    return c


def migrate():
    c = conn()
    cols = [r[1] for r in c.execute("pragma table_info(approvals)")]
    if "waiting_until" not in cols:
        try: c.execute("alter table approvals add column waiting_until real"); c.commit()
        except sqlite3.OperationalError: pass


class Err(Exception):
    def __init__(self, msg, code=400):
        Exception.__init__(self, msg); self.code = code


def guard(fn):
    def w(h, arg):
        try:
            if not isinstance(arg, dict): raise Err("JSON object body required")
            return fn(h, arg)
        except Err as e:
            h.js({"error": str(e)}, e.code); return None
    return w


def sfield(b, k, maxlen, required=False, dflt=""):
    """String field with type check: None/missing -> default, numbers are not silently accepted."""
    v = b.get(k, dflt)
    if v is None: v = dflt
    if not isinstance(v, str): raise Err("%s must be a string" % k)
    v = v.strip()
    if required and not v: raise Err("%s required" % k)
    return v[:maxlen]


def safe_url(u):
    u = (u or "").strip() if isinstance(u, str) else ""
    return u if u.lower().startswith(("https://", "http://")) else ""


ANS_PREFIX = CF.ANS_PREFIX


def row(r):
    d = dict(r)
    if "options" in d:
        try: d["options"] = json.loads(d["options"] or "[]")
        except Exception: d["options"] = []
    return d


def q1(qs, k, dflt=""):
    return (qs.get(k) or [dflt])[0]


def as_int(v):
    if isinstance(v, bool) or v is None: raise Err("bad id")
    if isinstance(v, int): return v
    if isinstance(v, str) and v.strip().isdigit(): return int(v.strip())
    raise Err("bad id")


# ---------- approvals
def split_options(s):
    """'A|B' or 'A, B' or 'A / B' -> list. Pipe wins (legacy); comma is what Jr uses (jr-guard blocks '|')."""
    s = s.strip()
    for sep in ("|", ",", " / ", ";"):
        if sep in s: return [o.strip() for o in s.split(sep) if o.strip()]
    return [s] if s else []


def norm_options(kind, options):
    if options is None: options = []
    if isinstance(options, str): options = split_options(options)
    elif isinstance(options, list):
        if not all(isinstance(o, str) for o in options): raise Err("options must be strings")
        if len(options) == 1 and "|" in options[0]: options = split_options(options[0])
    else: raise Err("options must be a list of strings or a comma separated string")
    seen, out = set(), []
    for o in options:
        o = o.strip()[:60]
        if o and o.lower() not in seen: seen.add(o.lower()); out.append(o)
    options = out[:6]
    if kind == "confirm" and not options: options = ["Yes", "No"]
    if kind == "choice" and not options: options = ["Yes", "No"]
    return options


def create_approval(title, body="", options=None, kind="choice", thread="", ref="", source="api"):
    title = (title or "").strip()
    if not title: raise Err("title required")
    if not isinstance(kind, str) or kind not in ("choice", "text", "confirm"): raise Err("kind must be choice, text or confirm")
    opts = norm_options(kind, options) if kind != "text" else []
    thread = (thread or "").strip()
    if thread and not APP.good_thread(thread): raise Err("bad thread id")
    c = conn()
    i = c.execute("insert into approvals(created,source,thread,title,body,kind,options,status,ref) values(?,?,?,?,?,?,?,?,?)",
                  (time.time(), source, thread, title[:300], (body or "")[:4000], kind, json.dumps(opts), "pending", (ref or "")[:300])).lastrowid
    c.commit()
    if not nopush():
        APP.notify("Jr needs you", title[:140], "/#tasks")
    return i


def busy(thread):
    r = APP.db().execute("select status from runs where thread=? order by started desc limit 1", (thread,)).fetchone()
    return bool(r and r["status"] == "running")


def deliver_one(oid):
    """Claim and deliver one outbox row. Safe across processes (atomic claim)."""
    c = conn()
    r = c.execute("select * from approvals_outbox where id=? and delivered is null", (oid,)).fetchone()
    if not r or busy(r["thread"]) or os.path.exists(APP.PAUSE): return False
    if not APP.good_thread(r["thread"]): return False   # never deliver into a forged thread id
    cur = c.execute("update approvals_outbox set delivered=? where id=? and delivered is null", (time.time(), oid)); c.commit()
    if cur.rowcount != 1: return False
    try:
        rid = APP.Adapter.send(r["thread"], r["text"])
        c.execute("update approvals_outbox set run_id=? where id=?", (rid, oid)); c.commit()
        return True
    except Exception:
        c.execute("update approvals_outbox set delivered=null where id=?", (oid,)); c.commit()
        return False


def outbox_loop():
    while True:
        _kick.wait(5); _kick.clear()
        try:
            for (oid,) in conn().execute("select id from approvals_outbox where delivered is null and created>? order by id", (time.time() - 3 * 86400,)).fetchall():
                deliver_one(oid)
        except Exception:
            pass


def answer(h, b):
    i = as_int(b.get("id"))
    ans = sfield(b, "answer", 4000, required=True)
    c = conn()
    r = c.execute("select * from approvals where id=?", (i,)).fetchone()
    if not r: raise Err("no such approval", 404)
    if r["status"] != "pending": raise Err("already " + r["status"], 409)
    cur = c.execute("update approvals set status='answered', answer=?, answered_at=? where id=? and status='pending'", (ans[:4000], time.time(), i)); c.commit()
    if cur.rowcount != 1: raise Err("already answered", 409)
    delivery = "none"
    waiting = (r["waiting_until"] or 0) > time.time() if "waiting_until" in r.keys() else False
    if r["thread"] and waiting:
        delivery = "waiter"  # Jr is polling with jr-ask --wait inside its own run; a second message would start a duplicate run
    elif r["thread"] and APP.good_thread(r["thread"]):
        text = ANS_PREFIX + '%s": %s]' % (r["title"], ans[:4000])
        oid = c.execute("insert into approvals_outbox(approval_id,thread,text,created) values(?,?,?,?)", (i, r["thread"], text, time.time())).lastrowid; c.commit()
        if busy(r["thread"]) or os.path.exists(APP.PAUSE):
            delivery = "queued"
        else:
            delivery = "sending"
            threading.Thread(target=deliver_one, args=(oid,), daemon=True).start()
    return {"ok": True, "id": i, "delivery": delivery}


def api_list(h, qs):
    st = q1(qs, "status", "pending"); th = q1(qs, "thread")
    if st not in ("all", "pending", "answered", "expired"): raise Err("status must be pending, answered, expired or all")
    sql, args = "select * from approvals where 1=1", []
    if st != "all": sql += " and status=?"; args.append(st)
    if th: sql += " and thread=?"; args.append(th)
    sql += " order by created desc limit 100"
    return [row(r) for r in conn().execute(sql, args)]


def api_get(h, qs):
    r = conn().execute("select * from approvals where id=?", (as_int(q1(qs, "id")),)).fetchone()
    if not r: raise Err("no such approval", 404)
    return row(r)


def api_create(h, b):
    i = create_approval(sfield(b, "title", 300, required=True), sfield(b, "body", 4000), b.get("options"), b.get("kind") or "choice",
                        sfield(b, "thread", 120), sfield(b, "ref", 300), "app-api")
    return {"ok": True, "id": i}


def api_expire(h, b):
    i = as_int(b.get("id")); c = conn()
    cur = c.execute("update approvals set status='expired', answered_at=? where id=? and status='pending'", (time.time(), i)); c.commit()
    if cur.rowcount != 1: raise Err("not pending or no such approval", 409)
    return {"ok": True}


# ---------- needs (unified)
def failed_runs(c):
    done = {r["task_id"] for r in c.execute("select task_id from task_state where state='done'")}
    out = []
    for r in c.execute("select r.* from runs r where r.status='failed' and r.started>? and r.id=(select max(id) from runs r2 where r2.thread=r.thread) order by r.started desc limit 10", (time.time() - 3 * 86400,)):
        if "run%d" % r["id"] in done: continue
        out.append({"type": "run", "id": r["id"], "thread": r["thread"], "prompt": r["prompt"], "ts": r["ended"] or r["started"]})
    return out


def api_needs(h, qs):
    c = conn()
    items = [dict(row(r), type="approval") for r in c.execute("select * from approvals where status='pending' order by created desc limit 50")]
    items += failed_runs(c)
    return {"items": items, "count": len(items)}


# ---------- suggestions
def create_suggestion(title, prompt, body="", source="api"):
    title = (title or "").strip(); prompt = (prompt or "").strip()
    if not title or not prompt: raise Err("title and prompt required")
    c = conn()
    i = c.execute("insert into suggestions(created,title,body,prompt,status,source) values(?,?,?,?,?,?)", (time.time(), title[:200], (body or "")[:2000], prompt[:8000], "new", source)).lastrowid
    c.commit(); return i


def api_suggestions_get(h, qs):
    st = q1(qs, "status", "new")
    if st not in ("all", "new", "done", "dismissed"): raise Err("status must be new, done, dismissed or all")
    c = conn()
    if st == "all": rs = c.execute("select * from suggestions order by created desc limit 100")
    else: rs = c.execute("select * from suggestions where status=? order by created desc limit 100", (st,))
    return [dict(r) for r in rs]


def act_suggestion(b):
    i = as_int(b.get("id")); act = b.get("action")
    if not isinstance(act, str) or act not in ("do", "dismiss"): raise Err("action must be do or dismiss")
    c = conn()
    r = c.execute("select * from suggestions where id=?", (i,)).fetchone()
    if not r: raise Err("no such suggestion", 404)
    if r["status"] != "new": raise Err("already " + r["status"], 409)
    if act == "dismiss":
        c.execute("update suggestions set status='dismissed' where id=?", (i,)); c.commit(); return {"ok": True}
    if os.path.exists(APP.PAUSE): raise Err("Jr is paused", 409)
    cur = c.execute("update suggestions set status='done' where id=? and status='new'", (i,)); c.commit()
    if cur.rowcount != 1: raise Err("already handled", 409)
    th = "sug-%d" % i
    rid = APP.Adapter.send(th, r["prompt"])
    return {"ok": True, "thread": th, "run": rid}


def api_suggestions_post(h, b):
    if "action" in b: return act_suggestion(b)
    return {"ok": True, "id": create_suggestion(sfield(b, "title", 200, required=True), sfield(b, "prompt", 8000, required=True), sfield(b, "body", 2000), "app-api")}


# ---------- review states + tasks (enriched app.tasks())
def api_review(h, b):
    tid = b.get("task_id"); st = b.get("state")
    if not isinstance(tid, str) or not tid.strip() or len(tid) > 80: raise Err("task_id required (string)")
    tid = tid.strip()
    if not isinstance(st, str) or st not in ("done", "review"): raise Err("state must be done or review")
    c = conn(); c.execute("insert or replace into task_state values(?,?,?)", (tid, st, time.time())); c.commit()
    return {"ok": True}


def api_tasks(h, qs):
    """app.tasks() enriched: chat runs are folded into one task per thread (a session is a task; answer
    deliveries and follow-ups continue it), task_state marks applied."""
    c = conn()
    marks = {r["task_id"]: r["state"] for r in c.execute("select task_id,state from task_state")}
    SM = {"running": "working", "done": "review", "failed": "needs", "stopped": "closed"}
    groups = {}
    for r in c.execute("select id,thread,status,started,ended,prompt from runs order by id desc limit 200"):
        groups.setdefault(r["thread"], []).append(dict(r))
    out = []
    for th, rs in list(groups.items())[:25]:
        last = rs[0]
        asks = [x for x in rs if not (x["prompt"] or "").startswith(ANS_PREFIX)]
        head = asks[0] if asks else last
        title = (head["prompt"] or "").strip()
        if not asks:  # thread only has answer deliveries (e.g. jr-ask from a non-app session)
            q, _, ans = title[len(ANS_PREFIX):].rstrip("]").rpartition('": ')
            title = 'You answered "%s": %s' % (ans, q) if q else "You answered a question"
        try:
            if th.startswith("make-"):
                ar = c.execute("select title,type from make_artifacts where id=?", (th[5:],)).fetchone()
                if ar: title = "Make %s: %s" % (ar["type"], ar["title"] or "untitled")
            elif th.startswith("sug-"):
                sr = c.execute("select title from suggestions where id=?", (int(th[4:]),)).fetchone()
                if sr: title = "Suggested: " + sr["title"]
            else:
                tr = c.execute("select name from threads where id=?", (th,)).fetchone()
                if tr and tr["name"]: title = tr["name"]
        except Exception: pass
        x = {"id": "run%d" % last["id"], "title": title[:90], "state": SM.get(last["status"], "closed"), "ts": last["ended"] or last["started"],
             "started": rs[-1]["started"], "thread": th, "src": "chat", "prompt": head["prompt"], "ended": last["ended"],
             "run_status": last["status"], "runs": len(rs)}
        if last["status"] == "failed" and marks.get(x["id"]) == "done": x["state"] = "closed"; x["marked"] = True
        elif marks.get(x["id"]) == "done" and x["state"] == "review": x["state"] = "done"; x["marked"] = True
        out.append(x)
    return out


# ---------- autonomy rules
def write_rules_md(c=None):
    c = c or conn()
    rs = c.execute("select * from rules order by locked, rowid").fetchall()
    L = ["# Autonomy rules (from %s)" % WHO, "",
         "These are %s's per-action autonomy rules, set in the Jr app (menu > Autonomy rules). Read them before acting." % WHO,
         "Hard rules are locked and cannot be changed by anyone, including %s from the app." % WHO, "",
         "- **auto**: just do it, then report.",
         "- **ask**: ask first with `jr-ask --title \"Short question\" --options \"Option A, Option B\" --thread THREAD_ID`, where THREAD_ID is your current app thread id. Options are comma separated; never use a pipe character (jr-guard blocks it). Then stop that item: the answer arrives later as a new message in that thread. Do not also use `--wait` (one mode only). You can look up an answer with `jr-ask --check ID`.",
         "- **never**: do not do it. Tell %s what they would need to do themselves." % WHO, "",
         "If something is not covered, treat it as **ask**. To propose work %s did not request, use `jr-suggest --title \"...\" --prompt \"...\"`." % WHO, "",
         "## %s's rules" % WHO, ""]
    for r in rs:
        if not r["locked"]: L.append("- %s (`%s`): **%s**%s" % (r["label"], r["key"], r["value"], (" - " + r["note"]) if r["note"] else ""))
    L += ["", "## Hard rules (locked)", ""]
    for r in rs:
        if r["locked"]: L.append("- %s (`%s`): **%s**%s" % (r["label"], r["key"], r["value"], (" - " + r["note"]) if r["note"] else ""))
    L += ["", "_Last updated %s._" % time.strftime("%Y-%m-%d %H:%M"), ""]
    d = APP.WS + "/memory"; os.makedirs(d, exist_ok=True)
    tmp = d + "/.autonomy-rules.md.tmp"
    open(tmp, "w").write("\n".join(L)); os.replace(tmp, d + "/autonomy-rules.md")


def seed_rules():
    c = conn()
    if c.execute("select count(*) from rules").fetchone()[0] == 0:
        c.executemany("insert into rules(key,label,value,locked,note) values(?,?,?,?,?)", SEED_RULES); c.commit()
    write_rules_md(c)  # always regenerate so wording fixes reach Jr


def api_rules_get(h, qs):
    return [dict(r) for r in conn().execute("select * from rules order by locked, rowid")]


def api_rules_post(h, b):
    k = b.get("key"); v = b.get("value")
    if not isinstance(k, str) or not k: raise Err("key required (string)")
    if not isinstance(v, str) or v not in VALUES: raise Err("value must be auto, ask or never")
    c = conn()
    r = c.execute("select * from rules where key=?", (k,)).fetchone()
    if not r: raise Err("no such rule", 404)
    if r["locked"]: raise Err("hard rule, can't be changed", 403)
    c.execute("update rules set value=? where key=?", (v, k)); c.commit()
    write_rules_md(c)
    return {"ok": True, "key": k, "value": v}


def register(app):
    global APP, _started
    APP = app
    migrate()
    seed_rules()
    G, P = app.ROUTES_GET, app.ROUTES_POST
    G["/api/approvals/list"] = guard(api_list)
    G["/api/approvals/get"] = guard(api_get)
    G["/api/approvals/needs"] = guard(api_needs)
    G["/api/approvals/suggestions"] = guard(api_suggestions_get)
    G["/api/approvals/rules"] = guard(api_rules_get)
    G["/api/approvals/tasks"] = guard(api_tasks)
    P["/api/approvals/create"] = guard(api_create)
    P["/api/approvals/answer"] = guard(answer)
    P["/api/approvals/expire"] = guard(api_expire)
    P["/api/approvals/suggestions"] = guard(api_suggestions_post)
    P["/api/approvals/suggestions/act"] = guard(lambda h, b: act_suggestion(b))
    P["/api/approvals/review"] = guard(api_review)
    P["/api/approvals/rules"] = guard(api_rules_post)
    if not _started and CF.is_primary():
        _started = True
        threading.Thread(target=outbox_loop, daemon=True).start()
