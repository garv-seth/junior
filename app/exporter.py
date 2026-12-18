#!/usr/bin/env python3
"""Export a Make artifact to an office/interchange format.
usage: exporter.py <artifact_dir> <type> <fmt> <out_path>
Formats by type:
  presentation: pptx pdf png        document: docx pdf md
  sheets: xlsx csv pdf               data: xlsx pdf png
  whiteboard: drawio mermaid svg png pdf
  design/web: html png pdf
Runs in the Junior venv (python-pptx, python-docx, openpyxl). PDF/PNG need a separately installed
Chrome/Chromium (config chrome.path, never bundled); without one those formats fail with a clear error."""
import os, re, sys, json, html, subprocess, tempfile, shutil, csv
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jrconfig as CF
CHROME = CF.chrome_path()


def need_chrome():
    if not CHROME: raise RuntimeError("PDF/PNG export needs Chrome or Chromium. Install it, or set chrome.path in config.json.")
JSON_RE = re.compile(r'<script type="application/json" id="jr-data">(.*?)</script>', re.S)
HTML_RE = re.compile(r'<!-- jr-content:start -->(.*?)<!-- jr-content:end -->', re.S)
THEMES = {  # bg, fg, muted, accent, card
    "midnight": ("141414", "F5F2EC", "A8A29A", "D97757", "1E1E1E"),
    "paper":    ("FAF8F3", "1F1D1A", "6B655C", "C2410C", "FFFFFF"),
    "ocean":    ("0B1E2D", "EAF6FF", "8FB3C9", "38BDF8", "12293B"),
    "forest":   ("0F1A14", "ECF7EF", "93AD9B", "4ADE80", "15241B"),
    "sunset":   ("1F1020", "FFF1E8", "C7A3A8", "FB923C", "2A1629"),
}
NODE_COLORS = {"yellow": "FFF2A8", "pink": "FFD1DC", "blue": "CFE3FF", "green": "CFF5D6", "orange": "FFD8B8",
               "purple": "E4D4FF", "gray": "E5E5E5", "red": "FFC9C9", "teal": "C8F1EE"}


def load(adir, typ):
    h = open(os.path.join(adir, "index.html"), encoding="utf-8").read()
    if typ in ("presentation", "sheets", "data", "whiteboard"):
        m = JSON_RE.search(h)
        return h, json.loads(m.group(1).strip().replace("<\\/", "</")) if m else {}
    m = HTML_RE.search(h)
    return h, (m.group(1) if m else h)


def runs(par, text, size=None, color=None, bold=None, accent=None):
    """Add text with **bold** spans (accent-coloured) to a python-pptx paragraph."""
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", str(text))):
        if not part: continue
        r = par.add_run(); r.text = part; r.font.name = "Arial"
        if size: r.font.size = Pt(size)
        hi = i % 2 == 1
        c = accent if (hi and accent) else color
        if c: r.font.color.rgb = RGBColor.from_string(c)
        r.font.bold = True if hi else bold


def pptx_export(d, out):
    from pptx import Presentation
    from pptx.util import Inches, Pt, Emu
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    bg, fg, mu, ac, card = THEMES.get(d.get("theme"), THEMES["midnight"])
    p = Presentation(); p.slide_width, p.slide_height = Inches(13.333), Inches(7.5)
    blank = p.slide_layouts[6]
    W, H = p.slide_width, p.slide_height

    def tb(s, x, y, w, h, anchor=MSO_ANCHOR.TOP):
        t = s.shapes.add_textbox(x, y, w, h).text_frame; t.word_wrap = True; t.vertical_anchor = anchor
        return t

    def rect(s, x, y, w, h, color, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
        r = s.shapes.add_shape(shape, x, y, w, h); r.fill.solid(); r.fill.fore_color.rgb = RGBColor.from_string(color)
        r.line.fill.background(); r.shadow.inherit = False
        if shape == MSO_SHAPE.ROUNDED_RECTANGLE: r.adjustments[0] = 0.06
        return r

    def title(s, text, y=Inches(0.7)):
        t = tb(s, Inches(0.9), y, W - Inches(1.8), Inches(1.1)); runs(t.paragraphs[0], text, 36, fg, True, ac)
        rect(s, Inches(0.9), y + Inches(1.1), Inches(0.8), Emu(50000), ac, MSO_SHAPE.RECTANGLE)

    def bullets(s, items, x, y, w, h, size=22):
        t = tb(s, x, y, w, h)
        for i, b in enumerate(items or []):
            par = t.paragraphs[0] if i == 0 else t.add_paragraph()
            runs(par, "•  ", size, ac, True); runs(par, b, size, fg, None, ac); par.space_after = Pt(14)

    for i, sl in enumerate(d.get("slides", [])):
        s = p.slides.add_slide(blank)
        s.background.fill.solid(); s.background.fill.fore_color.rgb = RGBColor.from_string(bg)
        L = sl.get("layout", "bullets")
        if L in ("title", "section"):
            if sl.get("kicker"):
                t = tb(s, Inches(0.9), Inches(2.2), Inches(11), Inches(0.5)); runs(t.paragraphs[0], str(sl["kicker"]).upper(), 14, ac, True)
            t = tb(s, Inches(0.9), Inches(2.7), Inches(11.5), Inches(2)); runs(t.paragraphs[0], sl.get("title", ""), 54 if L == "title" else 44, fg, True, ac)
            if sl.get("subtitle"):
                t = tb(s, Inches(0.9), Inches(4.6), Inches(11), Inches(1)); runs(t.paragraphs[0], sl["subtitle"], 22, mu)
        elif L == "two-col":
            title(s, sl.get("title", ""))
            for j, side in enumerate(("left", "right")):
                c = sl.get(side) or {}; x = Inches(0.9 + j * 6.0)
                rect(s, x, Inches(2.3), Inches(5.6), Inches(4.4), card)
                t = tb(s, x + Inches(0.35), Inches(2.5), Inches(5), Inches(0.6)); runs(t.paragraphs[0], c.get("heading", ""), 24, ac if j else fg, True)
                bullets(s, c.get("bullets"), x + Inches(0.35), Inches(3.2), Inches(5), Inches(3.4), 20)
        elif L == "big-number":
            t = tb(s, Inches(0.9), Inches(1.6), Inches(11.5), Inches(2.6)); runs(t.paragraphs[0], sl.get("number", ""), 140, ac, True)
            t = tb(s, Inches(0.9), Inches(4.3), Inches(11.5), Inches(0.9)); runs(t.paragraphs[0], sl.get("label", ""), 30, fg, True)
            if sl.get("context"):
                t = tb(s, Inches(0.9), Inches(5.2), Inches(11), Inches(0.9)); runs(t.paragraphs[0], sl["context"], 20, mu)
        elif L == "stats":
            title(s, sl.get("title", ""))
            st = sl.get("stats") or []; n = max(1, len(st)); gw = (11.5 - 0.4 * (n - 1)) / n
            for j, x0 in enumerate(st):
                x = Inches(0.9 + j * (gw + 0.4)); rect(s, x, Inches(2.6), Inches(gw), Inches(3.2), card)
                t = tb(s, x + Inches(0.3), Inches(2.9), Inches(gw - 0.6), Inches(1.6)); runs(t.paragraphs[0], x0.get("value", ""), 60, ac, True)
                t = tb(s, x + Inches(0.3), Inches(4.5), Inches(gw - 0.6), Inches(1.1)); runs(t.paragraphs[0], x0.get("label", ""), 18, mu)
        elif L == "quote":
            t = tb(s, Inches(1.2), Inches(1.8), Inches(11), Inches(3.2), MSO_ANCHOR.MIDDLE); runs(t.paragraphs[0], "“" + str(sl.get("quote", "")) + "”", 40, fg, True, ac)
            if sl.get("by"):
                t = tb(s, Inches(1.2), Inches(5.2), Inches(11), Inches(0.7)); runs(t.paragraphs[0], "— " + str(sl["by"]), 20, ac)
        elif L == "image-svg":
            title(s, sl.get("title", ""))
            png = svg_to_png(sl.get("svg", ""))
            if png: s.shapes.add_picture(png, Inches(1.5), Inches(2.2), height=Inches(4.4))
            if sl.get("caption"):
                t = tb(s, Inches(0.9), Inches(6.7), Inches(11.5), Inches(0.5)); runs(t.paragraphs[0], sl["caption"], 14, mu)
        else:
            title(s, sl.get("title", "")); bullets(s, sl.get("bullets"), Inches(0.9), Inches(2.3), Inches(11.5), Inches(4.6))
        foot = tb(s, Inches(0.9), H - Inches(0.6), Inches(8), Inches(0.4)); runs(foot.paragraphs[0], d.get("title", ""), 10, mu)
        pg = tb(s, W - Inches(1.9), H - Inches(0.6), Inches(1), Inches(0.4)); pg.paragraphs[0].alignment = PP_ALIGN.RIGHT
        runs(pg.paragraphs[0], "%d / %d" % (i + 1, len(d["slides"])), 10, mu)
        if sl.get("notes"): s.notes_slide.notes_text_frame.text = sl["notes"]
    p.core_properties.title = d.get("title", ""); p.core_properties.author = "Junior"; p.core_properties.last_modified_by = "Junior"
    p.save(out)


def svg_to_png(svg):
    if not svg or "<svg" not in svg: return None
    tmp = tempfile.mkdtemp(prefix="jrsvg-"); f = os.path.join(tmp, "a.html")
    open(f, "w").write('<html><body style="margin:0;background:transparent">' + svg.replace("<svg", '<svg width="1600" height="800"', 1) + "</body></html>")
    out = os.path.join(tmp, "a.png"); chrome_shot(f, out, 1600, 800)
    return out if os.path.exists(out) else None


def chrome_shot(src, out, w, h):
    need_chrome(); tmp = tempfile.mkdtemp(prefix="jrshot-"); safe = CF.render_copy(src)
    try:
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--force-device-scale-factor=2", *CF.CHROME_SAFE_FLAGS,
                        "--window-size=%d,%d" % (w, h), "--virtual-time-budget=3000", "--user-data-dir=" + tmp, "--screenshot=" + out, "file://" + safe],
                       capture_output=True, timeout=60)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        try: os.remove(safe)
        except OSError: pass


def chrome_pdf(src, out):
    need_chrome(); tmp = tempfile.mkdtemp(prefix="jrpdf-"); safe = CF.render_copy(src)
    try:
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--no-pdf-header-footer", "--virtual-time-budget=3000", *CF.CHROME_SAFE_FLAGS,
                        "--user-data-dir=" + tmp, "--print-to-pdf=" + out, "file://" + safe], capture_output=True, timeout=90)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        try: os.remove(safe)
        except OSError: pass


class H2D(HTMLParser):
    """Small HTML -> python-docx converter for Jr documents (headings, paragraphs, lists, tables, bold/italic/code)."""
    def __init__(self, doc):
        super().__init__(); self.doc = doc; self.par = None; self.fmt = []; self.lists = []; self.table = None; self.row = None; self.cell = None; self.skip = 0
    def _p(self, style=None):
        tgt = self.cell if self.cell is not None else self.doc
        if self.cell is not None and not self.cell.paragraphs[0].text and self.par is None: self.par = self.cell.paragraphs[0]; return
        try: self.par = tgt.add_paragraph(style=style) if style else tgt.add_paragraph()
        except KeyError: self.par = tgt.add_paragraph()
    def handle_starttag(self, t, a):
        if t in ("style", "script", "svg"): self.skip += 1; return
        if t in ("h1", "h2", "h3", "h4"): self._p("Heading %d" % min(int(t[1]), 3) if t != "h1" else "Title" if not self.doc.paragraphs else "Heading 1")
        elif t in ("p", "div", "blockquote", "figcaption"): self._p("Quote" if t == "blockquote" else None)
        elif t in ("ul", "ol"): self.lists.append(t)
        elif t == "li": self._p("List Number" if self.lists and self.lists[-1] == "ol" else "List Bullet")
        elif t in ("strong", "b", "em", "i", "code", "mark"): self.fmt.append(t)
        elif t == "br" and self.par is not None: self.par.add_run().add_break()
        elif t == "table": self.table = None; self.rows = []
        elif t == "tr": self.rows.append([])
        elif t in ("td", "th"): self.rows[-1].append([t == "th", ""])
    def handle_endtag(self, t):
        if t in ("style", "script", "svg"): self.skip = max(0, self.skip - 1); return
        if t in ("h1", "h2", "h3", "h4", "p", "li", "div", "blockquote"): self.par = None
        elif t in ("ul", "ol") and self.lists: self.lists.pop()
        elif t in ("strong", "b", "em", "i", "code", "mark") and t in self.fmt: self.fmt.remove(t)
        elif t == "table" and getattr(self, "rows", None):
            n = max(len(r) for r in self.rows); tb = self.doc.add_table(rows=len(self.rows), cols=n); tb.style = "Table Grid"
            for i, r in enumerate(self.rows):
                for j, (th, txt) in enumerate(r):
                    c = tb.cell(i, j); c.text = txt.strip()
                    if th: [setattr(run.font, "bold", True) for run in c.paragraphs[0].runs]
            self.rows = None; self.doc.add_paragraph()
    def handle_data(self, s):
        if self.skip: return
        if getattr(self, "rows", None):
            if self.rows and self.rows[-1]: self.rows[-1][-1][1] += s
            return
        if not s.strip() and self.par is None: return
        if self.par is None: self._p()
        r = self.par.add_run(re.sub(r"\s+", " ", s))
        if "strong" in self.fmt or "b" in self.fmt: r.bold = True
        if "em" in self.fmt or "i" in self.fmt: r.italic = True
        if "code" in self.fmt: r.font.name = "Menlo"


def docx_export(content, title, out):
    import docx
    from docx.shared import Pt
    d = docx.Document(); st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)
    H2D(d).feed(content); d.core_properties.title = title; d.core_properties.author = "Junior"; d.core_properties.last_modified_by = "Junior"; d.save(out)


def md_export(content, out):
    s = content
    for n in range(4, 0, -1): s = re.sub(r"<h%d[^>]*>(.*?)</h%d>" % (n, n), lambda m: "\n" + "#" * n + " " + m.group(1) + "\n", s, flags=re.S)
    s = re.sub(r"<li[^>]*>(.*?)</li>", r"- \1\n", s, flags=re.S); s = re.sub(r"</?(strong|b)>", "**", s); s = re.sub(r"</?(em|i)>", "*", s)
    s = re.sub(r"</?code>", "`", s); s = re.sub(r"</(p|div|tr|table|ul|ol)>", "\n\n", s); s = re.sub(r"</t[dh]>", " | ", s)
    s = re.sub(r"<style.*?</style>|<script.*?</script>", "", s, flags=re.S); s = re.sub(r"<[^>]+>", "", s)
    open(out, "w").write(re.sub(r"\n{3,}", "\n\n", html.unescape(s)).strip() + "\n")


def xlsx_sheets(d, out):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook(); ws = wb.active; ws.title = (d.get("title") or "Sheet")[:31]
    cols = d.get("columns", []); ws.append(cols)
    for c in ws[1]: c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="D97757"); c.alignment = Alignment(horizontal="center")
    fix = lambda v: re.sub(r"([A-Z])(\d+)", lambda m: m.group(1) + str(int(m.group(2)) + 1), v) if isinstance(v, str) and v.startswith("=") else v
    fm = {"currency": '"$"#,##0.00', "percent": "0.0%", "number": "#,##0.##"}
    for r in d.get("rows", []): ws.append([fix(v) for v in r])
    for L, f in (d.get("formats") or {}).items():
        if f in fm:
            for c in ws[L][1:]: c.number_format = fm[f]
    last = ws.max_row
    if last > 1 and str(ws.cell(last, 1).value).lower().startswith("total"):
        for c in ws[last]: c.font = Font(bold=True)
    for i, c in enumerate(cols, 1): ws.column_dimensions[chr(64 + i)].width = max(12, min(40, len(str(c)) + 6, max((len(str(r[i - 1])) for r in d.get("rows", []) if len(r) >= i), default=8) + 4))
    ws.freeze_panes = "A2"; wb.save(out)


def csv_sheets(d, out):
    with open(out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(d.get("columns", [])); [w.writerow(r) for r in d.get("rows", [])]


def xlsx_data(d, out):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, LineChart, PieChart, DoughnutChart, AreaChart, Reference
    from openpyxl.styles import Font
    wb = Workbook(); ws = wb.active; ws.title = "Summary"
    ws.append([d.get("title", "")]); ws["A1"].font = Font(bold=True, size=16)
    if d.get("subtitle"): ws.append([d["subtitle"]])
    ws.append([]); ws.append(["KPI", "Value", "Change"]); [setattr(c, "font", Font(bold=True)) for c in ws[ws.max_row]]
    for k in d.get("kpis", []): ws.append([k.get("label"), k.get("value"), k.get("delta", "")])
    kinds = {"bar": BarChart, "line": LineChart, "area": AreaChart, "pie": PieChart, "donut": DoughnutChart}
    for i, ch in enumerate(d.get("charts", []), 1):
        s = wb.create_sheet(re.sub(r"[\[\]\*\?/\\:]", "", ch.get("title") or "Chart %d" % i)[:31] or "Chart %d" % i)
        ser = ch.get("series", []); s.append([""] + [x.get("name", "") for x in ser])
        for j, lab in enumerate(ch.get("labels", [])): s.append([lab] + [(x.get("values") or [None] * 99)[j] if j < len(x.get("values", [])) else None for x in ser])
        n = len(ch.get("labels", []))
        if not n or not ser: continue
        c = kinds.get(ch.get("type"), BarChart)(); c.title = ch.get("title"); c.height, c.width = 9, 16
        c.add_data(Reference(s, min_col=2, max_col=1 + len(ser), min_row=1, max_row=1 + n), titles_from_data=True)
        c.set_categories(Reference(s, min_col=1, min_row=2, max_row=1 + n)); s.add_chart(c, "E2")
    t = d.get("table")
    if t:
        s = wb.create_sheet((t.get("title") or "Table")[:31]); s.append(t.get("columns", [])); [setattr(c, "font", Font(bold=True)) for c in s[1]]
        for r in t.get("rows", []): s.append(r)
    wb.save(out)


def wb_layout(d):
    nodes = d.get("nodes", []); edges = d.get("edges", [])
    if all("x" in n and "y" in n for n in nodes): return {n["id"]: (n["x"], n["y"]) for n in nodes}
    kids = {}; has_parent = set()
    for e in edges: kids.setdefault(e["from"], []).append(e["to"]); has_parent.add(e["to"])
    roots = [n["id"] for n in nodes if n["id"] not in has_parent] or [nodes[0]["id"]] if nodes else []
    pos, seen, col = {}, set(), [0]
    def walk(nid, depth):
        if nid in seen: return
        seen.add(nid); ch = [k for k in kids.get(nid, []) if k not in seen]
        if not ch: pos[nid] = (col[0] * 220, depth * 160); col[0] += 1; return
        for k in ch: walk(k, depth + 1)
        xs = [pos[k][0] for k in ch if k in pos]; pos[nid] = (sum(xs) / len(xs) if xs else col[0] * 220, depth * 160)
    for r in roots: walk(r, 0)
    for n in nodes:
        if n["id"] not in pos: pos[n["id"]] = (col[0] * 220, 0); col[0] += 1
    return pos


def drawio(d, out):
    pos = wb_layout(d); cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']; E = lambda s: html.escape(str(s), quote=True)
    for n in d.get("nodes", []):
        x, y = pos[n["id"]]; col = NODE_COLORS.get(n.get("color"), "FFFFFF"); k = n.get("kind", "box")
        shape = {"circle": "ellipse;", "sticky": "shape=note;size=12;", "text": "text;strokeColor=none;fillColor=none;"}.get(k, "rounded=1;")
        w, h = (140, 140) if k == "circle" else (180, 80)
        cells.append('<mxCell id="n_%s" value="%s" style="%swhiteSpace=wrap;html=1;fillColor=#%s;strokeColor=#555555;fontSize=14;" vertex="1" parent="1"><mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry"/></mxCell>'
                     % (E(n["id"]), E(n.get("text", "")), shape, col, x, y, w, h))
    for i, e in enumerate(d.get("edges", [])):
        cells.append('<mxCell id="e%d" value="%s" style="endArrow=classic;html=1;rounded=1;edgeStyle=orthogonalEdgeStyle;" edge="1" parent="1" source="n_%s" target="n_%s"><mxGeometry relative="1" as="geometry"/></mxCell>'
                     % (i, E(e.get("label", "")), E(e["from"]), E(e["to"])))
    open(out, "w").write('<mxfile host="Jr"><diagram name="%s"><mxGraphModel><root>%s</root></mxGraphModel></diagram></mxfile>' % (E(d.get("title", "Whiteboard")), "".join(cells)))


def mermaid(d, out):
    q = lambda s: '"' + str(s).replace('"', "'") + '"'; sid = lambda s: re.sub(r"\W", "_", s)
    L = ["flowchart TD"]
    for n in d.get("nodes", []):
        k = n.get("kind"); t = q(n.get("text", ""))
        L.append("  %s%s" % (sid(n["id"]), "((%s))" % t if k == "circle" else "[%s]" % t if k != "sticky" else ">%s]" % t))
    for e in d.get("edges", []): L.append("  %s -->%s %s" % (sid(e["from"]), "|%s|" % q(e["label"]) if e.get("label") else "", sid(e["to"])))
    open(out, "w").write("\n".join(L) + "\n")


def svg_wb(d, out):
    pos = wb_layout(d); E = lambda s: html.escape(str(s))
    xs = [p[0] for p in pos.values()] or [0]; ys = [p[1] for p in pos.values()] or [0]
    W, H = max(xs) + 240, max(ys) + 180; parts = []
    for e in d.get("edges", []):
        if e["from"] in pos and e["to"] in pos:
            (x1, y1), (x2, y2) = pos[e["from"]], pos[e["to"]]
            parts.append('<path d="M%d %d C%d %d %d %d %d %d" stroke="#888" stroke-width="2" fill="none" marker-end="url(#a)"/>' % (x1 + 110, y1 + 80, x1 + 110, (y1 + y2) / 2 + 60, x2 + 110, (y1 + y2) / 2 + 20, x2 + 110, y2 + 20))
    for n in d.get("nodes", []):
        x, y = pos[n["id"]]; col = NODE_COLORS.get(n.get("color"), "FFFFFF")
        shp = '<ellipse cx="%d" cy="%d" rx="80" ry="45"' % (x + 110, y + 50) if n.get("kind") == "circle" else '<rect x="%d" y="%d" width="200" height="80" rx="12"' % (x + 10, y + 10)
        parts.append(shp + ' fill="#%s" stroke="#555"/><text x="%d" y="%d" text-anchor="middle" font-family="Helvetica" font-size="14">%s</text>' % (col, x + 110, y + 55, E(n.get("text", ""))[:40]))
    open(out, "w").write('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d"><defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#888"/></marker></defs><rect width="100%%" height="100%%" fill="#fafafa"/>%s</svg>' % (W, H, W, H, "".join(parts)))


def main():
    adir, typ, fmt, out = sys.argv[1:5]
    page, data = load(adir, typ)
    title = (data.get("title") if isinstance(data, dict) else None) or os.path.basename(adir)
    src = os.path.join(adir, "index.html")
    if fmt == "pdf":
        if typ == "whiteboard":
            s = out + ".svg"; svg_wb(data, s); chrome_pdf(s, out); os.remove(s)
        else: chrome_pdf(src, out)
    elif fmt == "png":
        if typ == "whiteboard":
            s = out + ".svg.html"; svg_wb(data, s + ".svg"); sv = open(s + ".svg").read()
            m = re.search(r'width="(\d+)" height="(\d+)"', sv); w, hh = (int(m.group(1)), int(m.group(2))) if m else (1400, 900)
            sc = min(1.0, 1600.0 / w); open(s, "w").write('<body style="margin:0;background:#fafafa"><div style="width:%dpx;height:%dpx">' % (w * sc, hh * sc) + sv.replace('width="%d" height="%d"' % (w, hh), 'width="%d" height="%d"' % (w * sc, hh * sc), 1) + "</div></body>")
            chrome_shot(s, out, int(w * sc), int(hh * sc)); os.remove(s); os.remove(s + ".svg")
        else: chrome_shot(src, out, 1280, 800 if typ in ("presentation", "data", "design", "web") else 1600)
    elif fmt == "pptx" and typ == "presentation": pptx_export(data, out)
    elif fmt == "docx" and typ == "document": docx_export(data, title_of(data, page), out)
    elif fmt == "md" and typ == "document": md_export(data, out)
    elif fmt == "xlsx" and typ == "sheets": xlsx_sheets(data, out)
    elif fmt == "csv" and typ == "sheets": csv_sheets(data, out)
    elif fmt == "xlsx" and typ == "data": xlsx_data(data, out)
    elif fmt == "drawio" and typ == "whiteboard": drawio(data, out)
    elif fmt == "mermaid" and typ == "whiteboard": mermaid(data, out)
    elif fmt == "svg" and typ == "whiteboard": svg_wb(data, out)
    elif fmt == "html": shutil.copy(src, out)
    else: sys.exit("unsupported %s for %s" % (fmt, typ))
    if not os.path.exists(out) or os.path.getsize(out) == 0: sys.exit("export produced nothing")


def title_of(content, page):
    m = re.search(r"<title>(.*?)</title>", page, re.S); return html.unescape(m.group(1)).strip() if m else "Document"


if __name__ == "__main__":
    main()
