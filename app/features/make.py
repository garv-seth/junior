"""Make feature: Jr creates real artifacts (Document, Presentation, Sheets, Data dashboard,
Whiteboard, Design, Web page) from polished self-contained templates.

Design decision (differs slightly from the first spec, on purpose): Jr does NOT edit the big
template file. It writes only the content slot to a small sidecar file
(<workspace>/make/<id>/content.json or content.html). This module validates that content
and assembles index.html = template engine + content. A local 35B model is far more reliable
writing a 2 KB JSON/HTML fragment than surgically editing a 20 KB file, and the template engine
can never be broken. If Jr edits index.html directly anyway, that is accepted when it still has
the engine marker. As a last resort the content is pulled out of a fenced block in Jr's reply.

API prefix /api/make2/ (the old /api/make list stays in server.py).
"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.dirname(_o.path.abspath(__file__)))); import jrconfig as APP_CF
import json, os, re, shutil, threading, time, glob, random, string, html as _html

app = None
TPL = None      # templates dir
MK = None       # artifacts root
MARK = "<!-- jr-engine -->"
TYPES = {
    "document":     {"label": "Document",     "slot": "html"},
    "presentation": {"label": "Presentation", "slot": "json"},
    "sheets":       {"label": "Sheets",       "slot": "json"},
    "data":         {"label": "Data",         "slot": "json"},
    "whiteboard":   {"label": "Whiteboard",   "slot": "json"},
    "design":       {"label": "Design",       "slot": "html"},
    "web":          {"label": "Web page",     "slot": "html"},
    "video":        {"label": "Video",        "slot": "json"},
    "image":        {"label": "Image",        "slot": "html"},
}
# 'sandbox' gives the page an opaque origin even when opened top-level, so agent-written script can never read the
# app's localStorage (where the token lives).
CSP = ("sandbox allow-scripts allow-downloads; default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
       "img-src data: blob:; font-src data:; media-src data: blob:; connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'self'")
JSON_RE = re.compile(r'(<script type="application/json" id="jr-data">)(.*?)(</script>)', re.S)
HTML_RE = re.compile(r'(<!-- jr-content:start -->)(.*?)(<!-- jr-content:end -->)', re.S)
RUN_TIMEOUT = 40 * 60
_lock = threading.Lock()
_watching = set()


# ---------------------------------------------------------------- storage
def db():
    c = app.db()
    c.execute("""create table if not exists make_artifacts(id text primary key, type text, title text, prompt text,
                 status text, version int default 0, created real, updated real, thread text, error text default '',
                 context text default '', run_started real default 0)""")
    return c

def row(aid):
    r = db().execute("select * from make_artifacts where id=?", (aid,)).fetchone()
    return dict(r) if r else None

def upd(aid, **kw):
    if not kw: return
    kw.setdefault("updated", time.time())
    c = db(); c.execute("update make_artifacts set " + ",".join(k + "=?" for k in kw) + " where id=?", list(kw.values()) + [aid]); c.commit()

def adir(aid):
    if not re.fullmatch(r"m[a-z0-9]{6,20}", aid or ""): raise ValueError("bad id")
    return os.path.join(MK, aid)

def new_id():
    return "m" + format(int(time.time() * 1000), "x")[-9:] + "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(3))

def template(t):
    return open(os.path.join(TPL, t + ".html"), encoding="utf-8").read()

def cfile(aid, t):
    return os.path.join(adir(aid), "content." + ("json" if TYPES[t]["slot"] == "json" else "html"))

def versions(aid):
    out = []
    for f in glob.glob(os.path.join(adir(aid), "v*.html")):
        m = re.search(r"/v(\d+)\.html$", f)
        if m and int(m.group(1)) > 0: out.append({"v": int(m.group(1)), "ts": os.path.getmtime(f), "size": os.path.getsize(f)})
    return sorted(out, key=lambda x: x["v"])


# ---------------------------------------------------------------- slot handling
def get_slot(html, t):
    m = (JSON_RE if TYPES[t]["slot"] == "json" else HTML_RE).search(html)
    if not m: return None
    s = m.group(2).strip()
    return s.replace("<\\/", "</") if TYPES[t]["slot"] == "json" else s

def put_slot(html, t, content):
    rx = JSON_RE if TYPES[t]["slot"] == "json" else HTML_RE
    if not rx.search(html): raise ValueError("template has no slot")
    return rx.sub(lambda m: m.group(1) + "\n" + content + "\n" + m.group(3), html, count=1)

def strip_fences(s):
    s = s.strip()
    m = re.match(r"^```[a-zA-Z]*\s*\n(.*?)\n?```\s*$", s, re.S)
    return m.group(1) if m else s

def pretty(o, ind=0):
    """Readable JSON that keeps short arrays/objects on one line (easier for Jr to read and edit)."""
    flat = json.dumps(o, ensure_ascii=False)
    if not isinstance(o, (dict, list)) or len(flat) + ind < 110: return flat
    pad = " " * (ind + 1)
    if isinstance(o, dict):
        return "{\n" + ",\n".join(pad + json.dumps(k, ensure_ascii=False) + ": " + pretty(v, ind + 1) for k, v in o.items()) + "\n" + " " * ind + "}"
    return "[\n" + ",\n".join(pad + pretty(v, ind + 1) for v in o) + "\n" + " " * ind + "]"

def norm_json(s, t):
    """Parse and sanity-check Jr's JSON. Returns (text_for_slot, obj) or raises ValueError."""
    s = strip_fences(s)
    try: obj = json.loads(s)
    except Exception:
        a, b = s.find("{"), s.rfind("}")
        if a < 0 or b <= a: raise ValueError("content is not JSON")
        frag = re.sub(r",\s*([}\]])", r"\1", s[a:b + 1])      # forgive trailing commas
        obj = json.loads(frag)
    if t == "presentation":
        if isinstance(obj, list): obj = {"slides": obj}
        if not isinstance(obj.get("slides"), list) or not obj["slides"]: raise ValueError("presentation needs slides")
    elif t == "sheets":
        if not isinstance(obj.get("rows"), list): raise ValueError("sheet needs rows")
    elif t == "data":
        if not (obj.get("charts") or obj.get("kpis")): raise ValueError("dashboard needs charts or kpis")
    elif t == "whiteboard":
        if not isinstance(obj.get("nodes"), list) or not obj["nodes"]: raise ValueError("whiteboard needs nodes")
    elif t == "video":
        if isinstance(obj, list): obj = {"scenes": obj}
        if not isinstance(obj.get("scenes"), list) or not obj["scenes"]: raise ValueError("video needs scenes")
    txt = pretty(obj)
    if len(txt) > 2_000_000: raise ValueError("content too large")
    return txt.replace("</", "<\\/"), obj

def clean_html(s):
    s = strip_fences(s)
    if re.search(r"<body[\s>]", s, re.I):                      # Jr wrote a whole page: keep its body
        m = re.search(r"<body[^>]*>(.*)</body>", s, re.S | re.I)
        if m: s = m.group(1)
        hm = re.search(r"<main id=\"jr-content\"[^>]*>(.*)</main>", s, re.S)
        if hm: s = hm.group(1)
    if HTML_RE.search(s): s = HTML_RE.search(s).group(2)
    s = re.sub(r"<script\b[^>]*\bsrc=[^>]*>\s*</script>", "", s, flags=re.I)
    s = re.sub(r"<link\b[^>]*>", "", s, flags=re.I)
    s = re.sub(r"@import\s+url\([^)]*\);?", "", s, flags=re.I)
    s = s.replace("<!-- jr-content:start -->", "").replace("<!-- jr-content:end -->", "").replace(MARK, "")
    if len(re.sub(r"<[^>]+>", "", s).strip()) < 20: raise ValueError("content is empty")
    return s.strip()

def valid_page(h):
    return len(h) > 500 and "</html>" in h.lower() and MARK in h

def title_from(t, content_obj, html_text, reply):
    m = re.search(r"^[\s>*_#`]*TITLE\s*[:\-]\s*(.+)$", reply or "", re.M | re.I)
    if m:
        v = re.sub(r"[*_`\"]", "", m.group(1)).strip().strip(".")
        if v: return v[:70]
    if isinstance(content_obj, dict) and content_obj.get("title"): return str(content_obj["title"])[:70]
    if isinstance(content_obj, dict) and t == "presentation":
        s = content_obj.get("slides") or []
        if s and isinstance(s[0], dict) and s[0].get("title"): return str(s[0]["title"])[:70]
    for rx in (r"<h1[^>]*>(.*?)</h1>", r'data-name="([^"]+)"', r'class="logo"[^>]*>(.*?)</a>'):
        mm = re.search(rx, html_text or "", re.S | re.I)
        if mm:
            v = _html.unescape(re.sub(r"<[^>]+>", "", mm.group(1))).strip()
            if v: return v[:70]
    return None

def provisional_title(prompt, t):
    w = re.sub(r"\s+", " ", prompt).strip().rstrip(".")
    w = re.sub(r"^(make|create|build|design|write|draft)\s+(me\s+)?(an?\s+|the\s+)?", "", w, flags=re.I)
    w = " ".join(w.split()[:7])
    return (w[:1].upper() + w[1:]) if w else "Untitled " + TYPES[t]["label"].lower()


# ---------------------------------------------------------------- instructions for Jr
def guide_section(t):
    try: g = open(os.path.join(TPL, "GUIDE.md"), encoding="utf-8").read()
    except Exception: return ""
    head = g.split("\n## ")[0]
    rules = "\n".join(l for l in head.splitlines() if l.startswith("- "))
    for sec in g.split("\n## ")[1:]:
        if sec.split()[0] == t: return rules + "\n\n## " + sec.strip()
    return rules

def context_block(rel):
    if not rel: return ""
    f = os.path.realpath(os.path.join(app.WS, rel))
    if not f.startswith(app.WS + "/") or not os.path.isfile(f): return ""
    ext = f.rsplit(".", 1)[-1].lower()
    text = None
    if ext in ("md", "txt", "csv", "json", "html", "htm", "tsv"):
        text = open(f, encoding="utf-8", errors="replace").read()
    elif ext == "pdf":
        for sib in (f[:-4] + ".md", f[:-4] + ".txt"):
            if os.path.exists(sib): text = open(sib, encoding="utf-8", errors="replace").read(); break
    if text is not None:
        text = text[:24000]
        return ("\n\nCONTEXT FILE (" + f + "). Use its facts; do not invent new ones:\n<<<\n" + text + "\n>>>\n")
    return ("\n\nCONTEXT FILE: " + f + " . Read it with your read tool and use its facts; do not invent new ones.\n")

def instructions(r, prompt, edit):
    t = r["type"]; lab = TYPES[t]["label"]; cf = cfile(r["id"], t)
    kind = "JSON" if TYPES[t]["slot"] == "json" else "HTML fragment"
    fmt = ("Valid JSON only: double quotes, no comments, no trailing commas, numbers as numbers."
           if kind == "JSON" else
           "An HTML fragment only: no <html>, <head>, <body> or <script> tags. Inline <svg> and a <style> block are fine.")
    if not edit:
        head = (f"Make a {lab} in the Jr app's Make tab.\nREQUEST: {prompt}\n\n"
                f"HOW TO DELIVER (follow exactly):\n"
                f"1. Use your write tool to write the {kind} for this {lab} to exactly this file, replacing all of it:\n   {cf}\n"
                f"   It now holds EXAMPLE content that only shows the format. Replace ALL of it with new content for the request.\n")
    else:
        head = (f"Change the {lab} \"{r['title']}\" in the Jr app's Make tab.\nCHANGE REQUESTED: {prompt}\n\n"
                f"HOW TO DELIVER (follow exactly):\n"
                f"1. Read the current content in this file, apply the change, then write the full updated {kind} back to the same file\n"
                f"   with your write tool (keep everything that was not asked to change):\n   {cf}\n")
    return (head +
            f"2. {fmt}\n"
            f"3. Self-contained: no http/https links, no CDN, no web fonts, no remote images. Pictures are inline SVG or CSS shapes.\n"
            f"4. The app puts that file into a finished template ({os.path.join(adir(r['id']), 'index.html')}). Do not edit index.html or any other file, and do not run commands.\n"
            f"5. After the file is saved, reply with first line exactly: TITLE: <short title, max 6 words>\n"
            f"   then one short sentence about what you made. Do not paste the content into the reply.\n\n"
            f"FORMAT GUIDE FOR {lab.upper()}:\n{guide_section(t)}"
            + (context_block(r.get("context")) if not edit else ""))


# ---------------------------------------------------------------- run + watch
def start_run(aid, prompt, edit):
    r = row(aid)
    os.makedirs(adir(aid), exist_ok=True)
    cur = open(os.path.join(adir(aid), "index.html"), encoding="utf-8").read()
    content = get_slot(cur, r["type"]) or ""
    open(cfile(aid, r["type"]), "w", encoding="utf-8").write(content + "\n")
    t0 = time.time()
    upd(aid, status="generating", error="", run_started=t0)
    text = instructions(r, prompt, edit)
    def go():
        try:
            rid = app.Adapter.send(r["thread"], text)
        except Exception as e:
            upd(aid, status="failed" if not r["version"] else "ready", error="Could not start Jr: " + str(e)[:200]); return
        watch(aid, rid, t0, content)
    threading.Thread(target=go, daemon=True).start()

def alive(thread):
    """Is Jr's process for this thread still running? (the runs table can be wrong when another server
    instance restarts and marks every running run as failed, so check the process itself)."""
    p = getattr(app.Adapter, "procs", {}).get(thread)
    if p is not None: return p.poll() is None
    try:
        import subprocess
        return subprocess.run(["pgrep", "-f", re.escape("session-key " + app.SKEY + thread + " ")], capture_output=True, timeout=5).returncode == 0
    except Exception: return False

def watch(aid, rid, t0, before):
    key = (aid, round(t0, 3))
    if key in _watching: return
    _watching.add(key)
    try:
        st = "failed"; thread = "make-" + aid
        time.sleep(2)
        while time.time() - t0 < RUN_TIMEOUT:
            rr = app.db().execute("select status from runs where id=?", (rid,)).fetchone() if rid else None
            running = bool(rr and rr["status"] == "running")
            if not running and not alive(thread):
                st = rr["status"] if rr else "failed"; break
            time.sleep(3)
        else:
            try: app.Adapter.stop(thread)
            except Exception: pass
            st = "timeout"
        time.sleep(1)
        finalize(aid, t0, before, st)
    finally:
        _watching.discard(key)

def last_reply(thread, since):
    r = app.db().execute("select text from msgs where thread=? and role='assistant' and ts>=? order by ts desc limit 1", (thread, since - 1)).fetchone()
    return r["text"] if r else ""

def jr_said(reply):
    """First meaningful line of Jr's reply (so a failed change shows Jr's real reason)."""
    for l in (reply or "").splitlines():
        l = re.sub(r"[*_`#>]+", "", l).strip()
        if not l or re.match(r"^TITLE\s*[:\-]", l, re.I) or l.startswith("("): continue
        return (l[:157] + "…") if len(l) > 160 else l
    return ""

def finalize(aid, t0, before, run_status):
    with _lock:
        r = row(aid)
        if not r or r["status"] != "generating": return
        if r["run_started"] and abs(float(r["run_started"]) - t0) > 0.01: return   # a newer run owns this artifact
        t = r["type"]; d = adir(aid); cf = cfile(aid, t); reply = last_reply(r["thread"], t0)
        tpl = template(t); idx = os.path.join(d, "index.html")
        page, obj, why = None, None, ""
        try:  # 1. sidecar content file
            if os.path.exists(cf) and os.path.getmtime(cf) >= t0 - 1:
                raw = open(cf, encoding="utf-8").read()
                if raw.strip() and raw.strip() != (before or "").strip():
                    if TYPES[t]["slot"] == "json": slot, obj = norm_json(raw, t)
                    else: slot = clean_html(raw)
                    base = open(idx, encoding="utf-8").read() if os.path.exists(idx) else tpl
                    page = put_slot(base if valid_page(base) else tpl, t, slot)
                else: why = "Jr finished without saving any content"
        except Exception as e: why = "content: " + str(e)[:160]
        if page is None:  # 2. Jr edited index.html directly
            try:
                h = open(idx, encoding="utf-8").read()
                if os.path.getmtime(idx) >= t0 - 1 and valid_page(h) and get_slot(h, t) and get_slot(h, t).strip() != (before or "").strip():
                    page = h; why = ""
                    if TYPES[t]["slot"] == "json":
                        try: obj = json.loads(get_slot(h, t))
                        except Exception: page = None; why = "index.html JSON broken"
            except Exception: pass
        if page is None and reply:  # 3. content pasted in the reply
            for m in re.finditer(r"```(?:json|html)?\s*\n(.*?)```", reply, re.S):
                try:
                    if TYPES[t]["slot"] == "json": slot, obj = norm_json(m.group(1), t)
                    else: slot = clean_html(m.group(1))
                    page = put_slot(tpl, t, slot); why = ""; break
                except Exception: continue
        if page is not None and not valid_page(page): page, why = None, "assembled page failed validation"
        if page is None:
            # restore last good
            last = os.path.join(d, "v%d.html" % r["version"])
            if os.path.exists(last): shutil.copy(last, idx)
            reason = why or ("Jr's run " + run_status)
            if run_status in ("failed", "stopped", "timeout") and not why.startswith("content"): reason = "Jr's run " + run_status + (" (" + why + ")" if why else "")
            if os.path.exists(app.PAUSE): reason = "Jr was paused while working. Resume Jr, then try again"
            else:
                said = jr_said(reply)
                if said and not why.startswith("content"): reason += ". Jr said: " + said
            if r["version"] == 0:
                upd(aid, status="failed", error=reason)
                app.notify("Make failed", (r["title"] or "") + ": " + reason[:100], "/#make")
            else:
                upd(aid, status="ready", error="Last change did not apply: " + reason)
                app.notify("Change failed", (r["title"] or "") + ": " + reason[:100], "/#make")
            return
        v = r["version"] + 1
        open(idx, "w", encoding="utf-8").write(page)
        shutil.copy(idx, os.path.join(d, "v%d.html" % v))
        try: open(cf, "w", encoding="utf-8").write((get_slot(page, t) or "") + "\n")
        except Exception: pass
        title = (title_from(t, obj, page, reply) or r["title"]) if v == 1 else r["title"]
        upd(aid, status="ready", version=v, title=title, error="")
        if t == "video":
            start_render(aid, v); app.notify("Storyboard ready: " + title, "Rendering the video now (about 1 to 3 minutes)", "/#make/" + aid)
        else:
            app.notify("Ready: " + title, TYPES[t]["label"] + (" is ready" if v == 1 else " updated (v%d)" % v), "/#make/" + aid)


# ---------------------------------------------------------------- existing files
IMG = ("png", "jpg", "jpeg", "gif", "webp", "heic")
def files():
    fs = list(app.make_files())
    seen = {f["path"] for f in fs}
    for f in glob.glob(app.WS + "/uploads/*"):
        p = f.replace(app.WS + "/", "")
        if p in seen or not os.path.isfile(f): continue
        fs.append({"name": os.path.basename(f), "path": p, "ts": os.path.getmtime(f), "size": os.path.getsize(f)})
    out = []
    for f in fs:
        ext = f["name"].rsplit(".", 1)[-1].lower() if "." in f["name"] else ""
        typ = "Image" if ext in IMG else ("Document" if ext in ("pdf", "md", "docx", "doc", "txt", "rtf") else "File")
        name = f["name"]
        if f["path"].startswith("uploads/"): name = re.sub(r"^\d{8}-\d{6}-", "", name)
        out.append({"id": "f:" + f["path"], "kind": "file", "type": typ, "ext": ext, "title": name, "path": f["path"],
                    "updated": f["ts"], "size": f["size"], "status": "ready"})
    return out


# ---------------------------------------------------------------- routes
class HttpErr(Exception):
    def __init__(self, code, msg): Exception.__init__(self, msg); self.code = code; self.msg = msg

def _body_id(b):
    if not isinstance(b, dict): raise HttpErr(400, "bad request")
    aid = str(b.get("id", ""))
    r = row(aid) if re.fullmatch(r"m[a-z0-9]{6,20}", aid) else None
    if not r: raise HttpErr(404, "not found")
    return aid, r

def _clean(fn):
    """Route wrapper: 404/400 with a short message instead of a 500 with internals."""
    def w(h, x):
        try:
            if h.command == "POST" and not isinstance(x, dict): raise HttpErr(400, "bad request")
            return fn(h, x)
        except HttpErr as e:
            h.raw(json.dumps({"error": e.msg}), "application/json", e.code); return None
        except Exception as e:
            import sys, traceback; traceback.print_exc(file=sys.stderr)
            h.raw(json.dumps({"error": "Something went wrong"}), "application/json", 500); return None
    w.__name__ = fn.__name__
    return w

def _ver(x):
    x = str(x if x is not None else "").strip()
    if not x.isdigit() or len(x) > 6: raise HttpErr(400, "bad version")
    return int(x)

ADDON_TYPES = {"image": "image", "video": "video"}   # type -> addons.<name>.cmd
def addon_cmd(t):
    c = os.path.expanduser(str(APP_CF.get("addons.%s.cmd" % ADDON_TYPES[t]) or "")) if t in ADDON_TYPES else ""
    return c if c and os.path.isfile(c) and os.access(c, os.X_OK) else ""
def type_ok(t): return t in TYPES and (t not in ADDON_TYPES or bool(addon_cmd(t)))
ADDON_MSG = "The %s add-on is not installed (see docs/ADDONS.md)."

def r_types(h, qs):
    return [{"id": k, "label": v["label"]} for k, v in TYPES.items() if type_ok(k)]

def r_list(h, qs):
    c = db()
    arts = [{"id": r["id"], "kind": "artifact", "type": TYPES.get(r["type"], {}).get("label", r["type"]), "tkey": r["type"],
             "title": r["title"], "prompt": r["prompt"], "updated": r["updated"], "created": r["created"], "status": r["status"],
             "version": r["version"], "error": r["error"] or "", "thread": r["thread"]}
            for r in c.execute("select * from make_artifacts order by updated desc")]
    return {"artifacts": arts, "files": files()}

def r_get(h, qs):
    aid = qs.get("id", [""])[0]
    r = row(aid) if re.fullmatch(r"m[a-z0-9]{6,20}", aid or "") else None
    if not r: raise HttpErr(404, "not found")
    r["label"] = TYPES.get(r["type"], {}).get("label", r["type"]); r["versions"] = versions(r["id"])
    return r

def r_create(h, b):
    if os.path.exists(app.PAUSE): return {"error": "Jr is paused. Resume Jr on the Computer tab first."}
    t = str(b.get("type", "")).strip()
    t = {"web page": "web", "webpage": "web", "page": "web", "doc": "document", "slides": "presentation", "deck": "presentation",
         "sheet": "sheets", "spreadsheet": "sheets", "dashboard": "data"}.get(t.lower(), t.lower())
    if t not in TYPES: return {"error": "unknown type"}
    if not type_ok(t): return {"error": ADDON_MSG % t}
    prompt = str(b.get("prompt", "")).strip()[:4000]
    if not prompt: return {"error": "Tell Jr what to make"}
    ctx = str(b.get("context_path") or "")[:300]
    aid = new_id(); d = adir(aid); os.makedirs(d, exist_ok=True)
    tpl = template(t)
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(tpl)
    open(os.path.join(d, "v0.html"), "w", encoding="utf-8").write(tpl)
    now = time.time()
    c = db(); c.execute("insert into make_artifacts(id,type,title,prompt,status,version,created,updated,thread,context) values(?,?,?,?,?,?,?,?,?,?)",
                        (aid, t, provisional_title(prompt, t), prompt, "generating", 0, now, now, "make-" + aid, ctx)); c.commit()
    if t == "image": start_image(aid, prompt)
    else: start_run(aid, prompt, edit=False)
    return {"id": aid, "status": "generating", "thread": "make-" + aid}

def r_edit(h, b):
    if os.path.exists(app.PAUSE): return {"error": "Jr is paused. Resume Jr on the Computer tab first."}
    aid, r = _body_id(b)
    if r["status"] == "generating": return {"error": "Jr is still working on this one"}
    if not type_ok(r["type"]): return {"error": ADDON_MSG % r["type"]}
    prompt = str(b.get("prompt", "")).strip()[:4000]
    if not prompt: return {"error": "Say what to change"}
    if r["type"] == "image":
        np = (r["prompt"] + ". Change: " + prompt) if r["version"] else (r["prompt"] + ". " + prompt)
        upd(aid, prompt=np[:4000]); start_image(aid, np[:1500]); return {"id": aid, "status": "generating"}
    if r["status"] == "failed" and r["version"] == 0:   # retry a failed first build
        start_run(aid, r["prompt"] + "\n\nAlso: " + prompt, edit=False)
    else:
        start_run(aid, prompt, edit=True)
    return {"id": aid, "status": "generating"}

def r_retry(h, b):
    aid, r = _body_id(b)
    if r["status"] == "generating": return {"error": "already working"}
    if os.path.exists(app.PAUSE): return {"error": "Jr is paused. Resume Jr on the Computer tab first."}
    if not type_ok(r["type"]): return {"error": ADDON_MSG % r["type"]}
    if r["type"] == "image": start_image(aid, r["prompt"]); return {"ok": True}
    if r["type"] == "video" and r["version"] and render_state(aid).get("state") == "failed": start_render(aid, r["version"]); return {"ok": True}
    start_run(aid, r["prompt"], edit=r["version"] > 0)
    return {"ok": True}

def r_stop(h, b):
    aid, r = _body_id(b)
    return {"stopped": app.Adapter.stop(r["thread"])}

def upgraded(f, aid):
    """Serve the artifact through the CURRENT template engine (so engine fixes reach old artifacts);
    fall back to the stored file if its slot can't be read."""
    raw = open(f, encoding="utf-8").read()
    r = row(aid)
    if r and r["type"] in TYPES:
        try:
            slot = get_slot(raw, r["type"])
            if slot:
                if TYPES[r["type"]]["slot"] == "json": slot = slot.replace("</", "<\\/")
                page = put_slot(template(r["type"]), r["type"], slot)
                if valid_page(page): return page.encode("utf-8")
        except Exception: pass
    return raw.encode("utf-8")

def r_view(h, qs):
    aid = h.path.split("?")[0].rstrip("/").split("/")[-1]
    try: d = adir(aid)
    except ValueError: return h.raw("not found", "text/plain", 404)
    v = qs.get("v", [""])[0]
    f = os.path.join(d, "v%d.html" % int(v)) if v.isdigit() else os.path.join(d, "index.html")
    if not os.path.isfile(f): return h.raw("not found", "text/plain", 404)
    h.raw(upgraded(f, aid), "text/html; charset=utf-8", 200,
          {"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

def r_download(h, qs):
    aid = h.path.split("?")[0].rstrip("/").split("/")[-1]
    r = row(aid) if re.fullmatch(r"m[a-z0-9]{6,20}", aid or "") else None
    if not r: return h.raw("not found", "text/plain", 404)
    v = qs.get("v", [""])[0]
    f = os.path.join(adir(aid), "v%d.html" % _ver(v)) if v else os.path.join(adir(aid), "index.html")
    if not os.path.isfile(f): return h.raw("not found", "text/plain", 404)
    name = re.sub(r"[^A-Za-z0-9 _-]+", "", r["title"] or "artifact").strip().replace(" ", "-")[:60] or "artifact"
    h.raw(upgraded(f, aid), "text/html; charset=utf-8", 200,
          {"Content-Disposition": 'attachment; filename="%s.html"' % name, "X-Content-Type-Options": "nosniff", "Content-Security-Policy": CSP})

def r_rename(h, b):
    aid, r = _body_id(b)
    t = re.sub(r"\s+", " ", str(b.get("title", ""))).strip()[:80]
    if not t: return {"error": "empty title"}
    upd(aid, title=t); return {"ok": True}

def r_duplicate(h, b):
    aid, r = _body_id(b)
    nid = new_id(); nd = adir(nid); os.makedirs(nd)
    src = os.path.join(adir(aid), "index.html")
    shutil.copy(src, os.path.join(nd, "index.html")); shutil.copy(src, os.path.join(nd, "v1.html"))
    shutil.copy(os.path.join(adir(aid), "v0.html"), os.path.join(nd, "v0.html")) if os.path.exists(os.path.join(adir(aid), "v0.html")) else None
    now = time.time()
    c = db(); c.execute("insert into make_artifacts(id,type,title,prompt,status,version,created,updated,thread,context) values(?,?,?,?,?,?,?,?,?,?)",
                        (nid, r["type"], (r["title"] or "Untitled") + " copy", r["prompt"], "ready" if r["status"] != "failed" else "failed",
                         1 if r["version"] else 0, now, now, "make-" + nid, r["context"] or "")); c.commit()
    return {"id": nid}

def r_delete(h, b):
    aid, r = _body_id(b)
    if r["status"] == "generating":
        try: app.Adapter.stop(r["thread"])
        except Exception: pass
    os.makedirs(os.path.join(MK, ".trash"), exist_ok=True)
    if os.path.isdir(adir(aid)): shutil.move(adir(aid), os.path.join(MK, ".trash", aid + "-" + str(int(time.time()))))
    c = db(); c.execute("delete from make_artifacts where id=?", (aid,)); c.commit()
    return {"ok": True}

def r_versions(h, qs):
    aid = qs.get("id", [""])[0]
    if not re.fullmatch(r"m[a-z0-9]{6,20}", aid or "") or not row(aid): raise HttpErr(404, "not found")
    return versions(aid)

def r_restore(h, b):
    aid, r = _body_id(b)
    if r["status"] == "generating": return {"error": "Jr is working on this one"}
    v = _ver(b.get("v")); f = os.path.join(adir(aid), "v%d.html" % v)
    if v < 1 or not os.path.isfile(f): raise HttpErr(404, "no such version")
    nv = r["version"] + 1
    shutil.copy(f, os.path.join(adir(aid), "index.html")); shutil.copy(f, os.path.join(adir(aid), "v%d.html" % nv))
    upd(aid, version=nv, error=""); return {"ok": True, "version": nv}

def r_save(h, b):
    aid, r = _body_id(b)
    t = r["type"]
    if TYPES[t]["slot"] != "json": return {"error": "this type has no saved state"}
    if r["status"] == "generating": return {"error": "Jr is working on this one"}
    data = b.get("data")
    if not isinstance(data, (dict, list)): return {"error": "data must be an object"}
    txt = json.dumps(data, ensure_ascii=False, indent=1)
    if len(txt) > 2_000_000: return {"error": "too large"}
    try: slot, obj = norm_json(txt, t)
    except Exception as e: return {"error": str(e)[:200]}
    idx = os.path.join(adir(aid), "index.html")
    page = put_slot(open(idx, encoding="utf-8").read(), t, slot)
    if not valid_page(page): return {"error": "invalid page"}
    tmp = idx + ".tmp"; open(tmp, "w", encoding="utf-8").write(page); os.replace(tmp, idx)
    try: open(cfile(aid, t), "w", encoding="utf-8").write(slot + "\n")
    except Exception: pass
    upd(aid); return {"ok": True}

def r_templates(h, qs):
    """Raw template preview (sample content), for the hero illustration."""
    t = h.path.split("?")[0].rstrip("/").split("/")[-1]
    if t not in TYPES: return h.raw("not found", "text/plain", 404)
    h.raw(template(t), "text/html; charset=utf-8", 200, {"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"})


# ---------------------------------------------------------------- register
def _resume_pending():
    """After a server restart, the Adapter's run threads are gone. Finalize from whatever Jr wrote."""
    time.sleep(2)
    try:
        for r in db().execute("select * from make_artifacts where status='generating'").fetchall():
            r = dict(r)
            run = app.db().execute("select id,status from runs where thread=? order by started desc limit 1", (r["thread"],)).fetchone()
            before = ""
            try:
                prev = os.path.join(adir(r["id"]), "v%d.html" % r["version"])
                before = get_slot(open(prev, encoding="utf-8").read(), r["type"]) or ""
            except Exception: pass
            threading.Thread(target=watch, args=(r["id"], run["id"] if run else None, r["run_started"] or r["updated"], before), daemon=True).start()
    except Exception: pass

class _Wrap:
    def __init__(self, d): self.d = d
    def __setitem__(self, k, fn): self.d[k] = _clean(fn)

# ---------------------------------------------------------------- image + video media
import subprocess, base64
# Image and video are optional add-on packs (not part of Junior core). Their commands come from config
# addons.image.cmd / addons.video.cmd and must follow the jr-image / jr-video CLI contract (docs/ADDONS.md).
def render_state(aid):
    try: return json.load(open(os.path.join(adir(aid), "render.json")))
    except Exception: return {}
def _set_render(aid, **kw):
    st = render_state(aid); st.update(kw, ts=time.time()); json.dump(st, open(os.path.join(adir(aid), "render.json"), "w"))
def start_render(aid, v):
    _set_render(aid, state="rendering", version=v, error="")
    def go():
        d = adir(aid); sb = os.path.join(d, "storyboard.json"); out = os.path.join(d, "video-v%d.mp4" % v)
        try:
            slot = get_slot(open(os.path.join(d, "index.html"), encoding="utf-8").read(), "video")
            open(sb, "w").write(slot.replace("<\\/", "</"))
            if not addon_cmd("video"): raise RuntimeError(ADDON_MSG % "video")
            p = subprocess.run([addon_cmd("video"), "render", sb, "--out", out], capture_output=True, text=True, timeout=3600)
            if p.returncode or not os.path.exists(out): raise RuntimeError((p.stdout or p.stderr).strip().splitlines()[-1][:300] if (p.stdout or p.stderr).strip() else "render failed")
            for f in glob.glob(os.path.join(d, "video-v*.mp4")):
                if f != out and not f.endswith("-v%d.mp4" % (v - 1)): os.remove(f)
            _set_render(aid, state="ready", version=v, file=os.path.basename(out), error="")
            r = row(aid); app.notify("Video ready: " + (r["title"] if r else ""), "Tap to watch", "/#make/" + aid)
        except Exception as e:
            _set_render(aid, state="failed", version=v, error=str(e)[:300])
            r = row(aid); app.notify("Video render failed", (r["title"] if r else "") + ": " + str(e)[:80], "/#make/" + aid)
    threading.Thread(target=go, daemon=True).start()
def start_image(aid, prompt):
    upd(aid, status="generating", error="", run_started=time.time())
    def go():
        d = adir(aid); r = row(aid); v = (r["version"] or 0) + 1; png = os.path.join(d, "image-v%d.png" % v)
        try:
            if not addon_cmd("image"): raise RuntimeError(ADDON_MSG % "image")
            p = subprocess.run([addon_cmd("image"), "--prompt", prompt, "--size", "1024x1024", "--out", png], capture_output=True, text=True, timeout=2400)
            if p.returncode or not os.path.exists(png): raise RuntimeError((p.stdout or p.stderr).strip()[-200:] or "image failed")
            jpg = png[:-4] + ".jpg"; subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "88", png, "--out", jpg], capture_output=True, timeout=60)
            b64 = base64.b64encode(open(jpg if os.path.exists(jpg) else png, "rb").read()).decode()
            mime = "image/jpeg" if os.path.exists(jpg) else "image/png"
            page = put_slot(template("image"), "image", '<img alt="" src="data:%s;base64,%s">\n<p>%s</p>' % (mime, b64, html_escape(prompt[:400])))
            idx = os.path.join(d, "index.html"); open(idx, "w", encoding="utf-8").write(page); shutil.copy(idx, os.path.join(d, "v%d.html" % v))
            title = r["title"] if r["version"] else provisional_title(prompt, "image")
            upd(aid, status="ready", version=v, title=title, error="")
            app.notify("Image ready: " + title, "Tap to see it", "/#make/" + aid)
        except Exception as e:
            upd(aid, status="failed" if not r["version"] else "ready", error=("Image failed: " if not r["version"] else "Last change did not apply: ") + str(e)[:200])
    threading.Thread(target=go, daemon=True).start()
def html_escape(x): return x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
def safe_video(d, name):
    """render.json sits in the agent-writable workspace: only accept a bare video-vN.mp4 that really lives in d."""
    name = os.path.basename(str(name or ""))
    if not re.fullmatch(r"video-v\d+\.mp4", name): return None
    f = os.path.join(d, name); rd = os.path.realpath(d)
    if not os.path.realpath(f).startswith(rd + os.sep) or not os.path.isfile(f): return None
    return f
def r_media_state(h, qs):
    aid = qs.get("id", [""])[0]
    if not re.fullmatch(r"m[a-z0-9]{6,20}", aid): raise HttpErr(404, "not found")
    return render_state(aid)
def r_media(h, qs):
    aid = h.path.split("?")[0].rstrip("/").split("/")[-1]
    if not re.fullmatch(r"m[a-z0-9]{6,20}", aid): return h.raw("not found", "text/plain", 404)
    st = render_state(aid); f = safe_video(adir(aid), st.get("file"))
    if st.get("state") not in ("ready", "rendering") or not f:
        olds = sorted([x for x in glob.glob(os.path.join(adir(aid), "video-v*.mp4")) if safe_video(adir(aid), os.path.basename(x))], key=os.path.getmtime)
        if not olds: return h.raw("not found", "text/plain", 404)
        f = olds[-1]
    size = os.path.getsize(f); rng = h.headers.get("Range", ""); m = re.match(r"bytes=(\d*)-(\d*)", rng)
    hdr = {"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    if qs.get("dl"): r = row(aid); hdr["Content-Disposition"] = 'attachment; filename="%s.mp4"' % (re.sub(r"[^A-Za-z0-9 _-]+", "", (r or {}).get("title") or "video").strip().replace(" ", "-") or "video")
    with open(f, "rb") as fh:
        if m and (m.group(1) or m.group(2)):
            a = int(m.group(1)) if m.group(1) else max(0, size - int(m.group(2))); b = int(m.group(2)) if m.group(1) and m.group(2) else size - 1
            b = min(b, size - 1, a + 8 * 1024 * 1024 - 1); fh.seek(a); data = fh.read(b - a + 1)
            hdr["Content-Range"] = "bytes %d-%d/%d" % (a, b, size); return h.raw(data, "video/mp4", 206, hdr)
        return h.raw(fh.read(), "video/mp4", 200, hdr)


def register(a):
    global app, TPL, MK
    app = a
    TPL = os.path.join(a.D, "templates")
    MK = os.path.join(a.WS, "make")
    os.makedirs(os.path.join(MK, ".trash"), exist_ok=True)
    db().commit()
    # One push per make run: suppress the generic "Jr replied" push for make-* threads (this module sends "Ready: <title>").
    _orig = a.notify
    def notify(title, body, url="/"):
        if str(url).startswith("/#chat/make-"): return
        return _orig(title, body, url)
    a.notify = notify
    G, P = _Wrap(a.ROUTES_GET), _Wrap(a.ROUTES_POST)
    G["/api/make2/types"] = r_types
    G["/api/make2/list"] = r_list
    G["/api/make2/get"] = r_get
    G["/api/make2/versions"] = r_versions
    G["/api/make2/view/*"] = r_view
    G["/api/make2/download/*"] = r_download
    G["/api/make2/template/*"] = r_templates
    G["/api/make2/media/*"] = r_media
    G["/api/make2/media_state"] = r_media_state
    P["/api/make2/create"] = r_create
    P["/api/make2/edit"] = r_edit
    P["/api/make2/retry"] = r_retry
    P["/api/make2/stop"] = r_stop
    P["/api/make2/rename"] = r_rename
    P["/api/make2/duplicate"] = r_duplicate
    P["/api/make2/delete"] = r_delete
    P["/api/make2/restore"] = r_restore
    P["/api/make2/save"] = r_save
    # Only the production server owns in-flight runs. Test instances on other ports share app.db, and must
    # not watch, finalize or fail production's runs.
    if APP_CF.is_primary():
        threading.Thread(target=_resume_pending, daemon=True).start()
