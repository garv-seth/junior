#!/usr/bin/env python3
"""Junior morning/evening brief + proactive suggestions. Deterministic (no LLM), local only.
  brief.py            write today's brief into the app (thread brief-YYYY-MM-DD), push it, add suggestions
  brief.py --suggest  only refresh suggestions (run hourly)
  brief.py --dry      print, change nothing

Core sections: deadlines, questions waiting on you, suggestions, runs that failed in the last day.
Deadlines live in <workspace>/memory/deadlines.json (config paths.deadlines; a .md value uses the .json sibling):
  [{"title", "due": "YYYY-MM-DDTHH:MM", "tz": "Europe/Berlin", "channel", "prompt"}]
Add-on packs can add sections: list module names in config brief.sections; each module (importable from
the app dir or PYTHONPATH) defines section(ctx) -> (heading, [lines]) and optionally suggest(ctx, add)."""
import os, sys, json, time, sqlite3, subprocess, importlib, datetime as dt
D = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, D)
import jrconfig as CF

APPDB = CF.path("app_db")
_dl = CF.path("deadlines")
DEADLINES = _dl[:-3] + ".json" if _dl.endswith(".md") else _dl
TZ = str(CF.get("timezone") or "")
DRY = "--dry" in sys.argv; ONLY_SUG = "--suggest" in sys.argv
now = time.time(); today = time.strftime("%Y-%m-%d"); hour = time.localtime().tm_hour
OWNER = CF.OWNER
WHO = OWNER if OWNER != "You" else "the user"


def q(sql, *a):
    if not os.path.exists(APPDB): return []
    c = sqlite3.connect(APPDB, timeout=10); c.row_factory = sqlite3.Row
    try: return [dict(r) for r in c.execute(sql, a).fetchall()]
    except sqlite3.OperationalError: return []
    finally: c.close()


def deadlines():
    try: items = json.load(open(DEADLINES))
    except Exception: return []
    out = []
    for d in items:
        try:
            due = dt.datetime.fromisoformat(d["due"])
            tz = d.get("tz") or TZ
            if tz:
                from zoneinfo import ZoneInfo
                due = due.replace(tzinfo=ZoneInfo(tz))
            t = due.timestamp()   # no tz -> this Mac's local time
        except Exception: continue
        if t > now - 3600: out.append(dict(d, ts=t, days=(t - now) / 86400))
    return sorted(out, key=lambda x: x["ts"])


def when(days):
    if days < 1: return "in %d hours" % max(1, round(days * 24))
    if days < 2: return "tomorrow"
    return "in %d days" % round(days)


def addon_modules():
    mods = []
    for name in CF.get("brief.sections") or []:
        try: mods.append(importlib.import_module(str(name)))
        except Exception as e: print("brief: add-on section %s failed to load: %s" % (name, e), file=sys.stderr)
    return mods


def gather():
    return dict(needs=q("select title from approvals where status='pending'"),
                sugg=q("select title from suggestions where status='new'"),
                failed=q("select thread, prompt from runs where status='failed' and started>?", now - 86400),
                dl=deadlines(), addons=addon_modules())


def brief_text(g):
    part = "Good morning" if hour < 12 else "Good evening"
    L = ["%s%s. Here's your %s brief." % (part, (", " + OWNER) if OWNER != "You" else "", "morning" if hour < 12 else "evening")]
    if g["dl"]:
        L += ["", "**Deadlines**"]
        for d in g["dl"][:4]: L.append("- %s, due %s." % (d["title"], when(d["days"])))
    for m in g["addons"]:
        try:
            head, lines = m.section({"now": now, "hour": hour, "owner": OWNER})
            if lines: L += ["", "**%s**" % head] + ["- " + x for x in lines]
        except Exception as e: print("brief: section %s failed: %s" % (m.__name__, e), file=sys.stderr)
    if g["needs"] or g["sugg"]:
        L += ["", "**Waiting on you**"]
        if g["needs"]: L.append("- %d question%s in Tasks: %s." % (len(g["needs"]), "" if len(g["needs"]) == 1 else "s", "; ".join(n["title"][:60] for n in g["needs"][:3])))
        if g["sugg"]: L.append("- %d suggestion%s from me in Tasks." % (len(g["sugg"]), "" if len(g["sugg"]) == 1 else "s"))
    if g["failed"]:
        L += ["", "**Didn't finish in the last day**"]
        for r in g["failed"][:4]: L.append("- %s" % (r["prompt"] or "")[:90])
    if len(L) == 1: L += ["", "Nothing is due and nothing is waiting on you."]
    L += ["", "Reply here to change anything, or tap a suggestion in Tasks."]
    return "\n".join(L)


def push_line(g):
    bits = []
    if g["dl"]: bits.append("%s due %s" % (g["dl"][0]["title"][:30], when(g["dl"][0]["days"])))
    if g["needs"]: bits.append("%d questions" % len(g["needs"]))
    if g["failed"]: bits.append("%d unfinished" % len(g["failed"]))
    return " · ".join(bits) or "All clear"


def suggest(g):
    """Rule-based proactive suggestions, deduped by source key."""
    os.makedirs(os.path.dirname(APPDB), exist_ok=True)
    c = sqlite3.connect(APPDB, timeout=10)
    c.execute("create table if not exists suggestions(id integer primary key, created real, title text, body text, prompt text, status text default 'new', source text)")
    have = {r[0] for r in c.execute("select source from suggestions where source like 'auto:%'")}
    new = []
    def add(key, title, body, prompt):
        k = "auto:" + key
        if k in have: return
        have.add(k); new.append(title)
        if not DRY: c.execute("insert into suggestions(created,title,body,prompt,status,source) values(?,?,?,?,?,?)", (now, title[:200], body[:2000], prompt[:8000], "new", k))
    for d in g["dl"]:
        if d["days"] <= 5:
            add("deadline:%s:%s" % (d["title"], time.strftime("%Y-%m-%d", time.localtime(d["ts"]))), "Prep for %s (due %s)" % (d["title"], when(d["days"])),
                "Deadline: %s." % d["title"], d.get("prompt") or "Check what is still missing for '%s' (due %s) and make a short checklist of what only %s can provide." % (d["title"], when(d["days"]), WHO))
    for m in g["addons"]:
        if hasattr(m, "suggest"):
            try: m.suggest({"now": now, "owner": OWNER}, add)
            except Exception as e: print("brief: suggest %s failed: %s" % (m.__name__, e), file=sys.stderr)
    if not DRY: c.commit()
    c.close(); return new


def post(text, g):
    tid = "brief-" + today + ("" if hour < 12 else "-pm")
    nm = ("Morning" if hour < 12 else "Evening") + " brief " + time.strftime("%b %-d")
    main = ((CF.get("channels") or [{}])[0] or {}).get("id") or "everything"
    c = sqlite3.connect(APPDB, timeout=10)
    c.execute("create table if not exists threads(id text primary key,name text,ts real)")
    cols = [r[1] for r in c.execute("pragma table_info(threads)")]
    for col, d in (("channel", "text default 'everything'"), ("pinned", "integer default 0"), ("deleted", "real"), ("gen", "integer default 0")):
        if col not in cols: c.execute("alter table threads add column %s %s" % (col, d))
    c.execute("create table if not exists msgs(id integer primary key, thread text, role text, text text, ts real, kind text default 'text')")
    c.execute("insert or ignore into threads(id,name,ts,channel) values(?,?,?,?)", (tid, nm, now, main))
    c.execute("update threads set ts=?, deleted=null where id=?", (now, tid))
    c.execute("insert into msgs(thread,role,text,ts,kind) values(?,?,?,?,?)", (tid, "assistant", text, now, "text")); c.commit(); c.close()
    subprocess.run([sys.executable, D + "/push.py", nm, push_line(g), "/#chat/" + tid], capture_output=True, timeout=60)
    return tid


if __name__ == "__main__":
    g = gather(); new = suggest(g)
    if ONLY_SUG: print("new suggestions:", new); sys.exit(0)
    t = brief_text(g)
    if DRY: print(t); print("\npush:", push_line(g)); print("suggestions:", new); sys.exit(0)
    print("posted", post(t, g), "| suggestions:", new)
