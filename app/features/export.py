"""Export Make artifacts to office formats. GET /api/make2/export/<id>?fmt=pptx|docx|xlsx|csv|md|pdf|png|drawio|mermaid|svg|html
Uses app/venv + exporter.py; output cached per artifact version in <artifact>/exports/."""
import os, re, json, sqlite3, subprocess
APP = None
import sys as _sys
VENV = _sys.executable   # the server runs in the Junior venv (python-pptx, python-docx, openpyxl)
EXP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exporter.py")
FORMATS = {"presentation": ["pptx", "pdf", "png"], "document": ["docx", "pdf", "md"], "sheets": ["xlsx", "csv", "pdf"],
           "data": ["xlsx", "pdf", "png"], "whiteboard": ["drawio", "png", "svg", "mermaid", "pdf"], "design": ["png", "pdf", "html"], "web": ["html", "png", "pdf"], "video": ["mp4"], "image": ["png", "jpg"]}
MIME = {"pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "csv": "text/csv", "md": "text/markdown", "pdf": "application/pdf",
        "png": "image/png", "drawio": "application/vnd.jgraph.mxfile", "mermaid": "text/plain", "svg": "image/svg+xml", "html": "text/html", "mp4": "video/mp4", "jpg": "image/jpeg"}
EXT = {"mermaid": "mmd"}
def row(aid):
    c = sqlite3.connect(APP.APPDB); c.row_factory = sqlite3.Row
    r = c.execute("select * from make_artifacts where id=?", (aid,)).fetchone(); c.close(); return dict(r) if r else None
def export(aid, fmt):
    r = row(aid) if re.fullmatch(r"m[a-z0-9]{6,20}", aid or "") else None
    if not r or not r["version"]: raise ValueError("not found")
    if fmt not in FORMATS.get(r["type"], []): raise ValueError("can't export %s as %s" % (r["type"], fmt))
    d = os.path.join(APP.WS, "make", aid); src = os.path.join(d, "index.html"); od = os.path.join(d, "exports"); os.makedirs(od, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9 _-]+", "", r["title"] or "Jr").strip().replace(" ", "-")[:60] or "Jr"
    out = os.path.join(od, "v%d.%s" % (r["version"], EXT.get(fmt, fmt)))
    if r["type"] == "video":
        try: st = json.load(open(os.path.join(d, "render.json")))
        except Exception: st = {}
        name = os.path.basename(str(st.get("file") or "")); f = os.path.join(d, name)
        ok = re.fullmatch(r"video-v\d+\.mp4", name) and os.path.realpath(f).startswith(os.path.realpath(d) + os.sep)
        if st.get("state") != "ready" or not ok or not os.path.isfile(f): raise ValueError("the video is still rendering")
        return f, name + ".mp4", r
    if r["type"] == "image":
        src_img = os.path.join(d, "image-v%d.%s" % (r["version"], fmt))
        if not os.path.isfile(src_img): raise ValueError("image not found")
        return src_img, name + "." + fmt, r
    if not (os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(src)):
        p = subprocess.run([VENV, EXP, d, r["type"], fmt, out], capture_output=True, text=True, timeout=180)
        if p.returncode or not os.path.exists(out): raise RuntimeError((p.stderr or p.stdout or "export failed").strip().splitlines()[-1][:200])
    return out, name + "." + EXT.get(fmt, fmt), r
def r_export(h, qs):
    aid = h.path.split("?")[0].rstrip("/").rsplit("/", 1)[-1]; fmt = qs.get("fmt", ["pdf"])[0]
    try: f, name, _ = export(aid, fmt)
    except ValueError as e: return h.raw(json.dumps({"error": str(e)}), "application/json", 404) or None
    except Exception as e: return h.raw(json.dumps({"error": str(e)}), "application/json", 500) or None
    h.raw(open(f, "rb").read(), MIME[fmt], 200, {"Content-Disposition": 'attachment; filename="%s"' % name, "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", "Content-Security-Policy": "sandbox; default-src 'none'"}); return None
def register(app):
    global APP; APP = app
    app.ROUTES_GET["/api/make2/export/*"] = r_export
    app.ROUTES_GET["/api/make2/formats"] = lambda h, qs: FORMATS
