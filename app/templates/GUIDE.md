# Make templates: what Jr writes

Every artifact is a self-contained HTML template with one content slot. Jr only writes the
slot content to a separate file (content.json or content.html); the app puts it into the
template. Rules for every type:
- No external URLs of any kind: no CDN, no web fonts, no remote images, no <link>, no <script src>.
  Pictures are inline <svg> or CSS shapes. Links inside the page use "#section" anchors only.
- Real, specific content. No lorem ipsum, no "[placeholder]". Short and punchy beats long.
- Never invent facts about real people (resumes, the user, family members). If context files are given, use only their facts.
- First line of the chat reply: `TITLE: <short title, max 6 words>`.

## document  (slot: content.html, inner HTML of the article)
Elements: `<p class="kicker">`, `<h1>`, `<p class="lead">`, `<div class="meta"><span>…</span></div>`, `<h2>`, `<h3>`,
`<p>`, `<ul>/<ol>`, `<blockquote>`, `<table>` (use `<thead>`), `<div class="callout">` (variants `tip`, `warn`, `key`),
`<div class="stats"><div class="stat"><b>62%</b><span>label</span></div>…</div>`, `<div class="cols">` (2 columns),
`<figure><svg viewBox="0 0 640 240">…</svg><figcaption>…</figcaption></figure>`, `<pre><code>`.
Example:
```html
<p class="kicker">Brief</p><h1>Q3 plan</h1><p class="lead">One-line summary.</p>
<h2>Goals</h2><ul><li><strong>Ship v2</strong> by Aug 1</li></ul>
<div class="callout key"><p><strong>Decision:</strong> focus on repairs.</p></div>
```

## presentation  (slot: content.json)
```json
{"title":"Deck title","theme":"midnight","slides":[
 {"layout":"title","kicker":"Seed pitch","title":"Spokes & Co.","subtitle":"48-hour bike repair"},
 {"layout":"bullets","title":"Problem","bullets":["Waits of **5-9 days**","Second point"],"notes":"speaker notes"},
 {"layout":"two-col","title":"Us vs them","left":{"heading":"Them","bullets":["a","b"]},"right":{"heading":"Us","bullets":["c","d"]}},
 {"layout":"big-number","number":"62%","label":"of revenue is repairs","context":"one line"},
 {"layout":"stats","title":"Traction","stats":[{"value":"410","label":"signups"},{"value":"4.9","label":"rating"}]},
 {"layout":"quote","quote":"Fixed by Monday.","by":"Customer"},
 {"layout":"section","title":"Part 2"},
 {"layout":"image-svg","title":"Map","svg":"<svg viewBox='0 0 800 400'>…</svg>","caption":"…"}]}
```
themes: midnight (dark, terracotta), paper (light), ocean, forest, sunset. 3 to 5 bullets per slide,
under 10 words each. `**bold**` highlights. Usually 5 to 10 slides, start with "title", end with a strong close.

## sheets  (slot: content.json)
```json
{"title":"Monthly budget","columns":["Category","Budget","Actual","Diff"],
 "formats":{"B":"currency","C":"currency","D":"currency"},
 "rows":[["Rent",900,880,"=B1-C1"],["Food",300,340,"=B2-C2"],["Total","=SUM(B1:B2)","=SUM(C1:C2)","=SUM(D1:D2)"]]}
```
Cell refs: column letter + row number, where row 1 = the first entry in `rows` (the header is not a row).
Formulas start with `=`: SUM, AVERAGE, MIN, MAX, COUNT, COUNTA, MEDIAN, ROUND(x,n), ABS, IF(cond,a,b), + - * / ^, ranges like B1:B8.
Numbers must be JSON numbers (900, not "$900"). formats per column letter: currency | percent (0.25 = 25%) | number | text.
A last row starting with "Total" is styled as a total row.

## data  (slot: content.json)  dashboard
```json
{"title":"Store dashboard","subtitle":"Jan to Jun",
 "kpis":[{"label":"Revenue","value":"$18.4k","delta":"+12%","good":true,"trend":[9,11,13,18]}],
 "charts":[{"type":"bar","title":"Sales by month","labels":["Jan","Feb"],"series":[{"name":"2026","values":[10,12]}],"unit":"$"},
           {"type":"line","title":"…","labels":[…],"series":[…]},
           {"type":"donut","title":"Mix","labels":["A","B","C"],"series":[{"name":"Share","values":[50,30,20]}],"unit":"%"}],
 "table":{"title":"Details","columns":["Name","Value"],"rows":[["A",1]]}}
```
chart types: bar, line, area, pie, donut. values are numbers. Max 4 series per chart, max 6 slices per pie.
unit: "$", "%", or a word. 2 to 4 KPIs, 2 to 4 charts.

## whiteboard  (slot: content.json)
```json
{"title":"Launch map","nodes":[
 {"id":"goal","text":"Open shop","kind":"circle","color":"orange"},
 {"id":"a","text":"Find space","kind":"box","color":"blue"},
 {"id":"b","text":"Sticky note idea","kind":"sticky","color":"yellow"}],
 "edges":[{"from":"goal","to":"a"},{"from":"a","to":"b","label":"needs"}]}
```
kind: sticky | box | circle | text. color: yellow pink blue green orange purple gray red teal.
Leave out x/y and the app lays it out as a tree from the roots. 5 to 20 nodes, short text.

## design  (slot: content.html, one or more artboards)
Each artboard: `<section class="art" data-size="poster" data-name="Name" style="background:…;color:…">…</section>`.
data-size: poster 1080x1350, square 1080x1080, story 1080x1920, phone 390x844, a4 794x1123, slide 1280x720, card 1050x600, banner 1500x500
(or omit data-size and set style="width:…px;height:…px").
Place layers with `class="abs"` + inline `style="left:…px;top:…px"`. Helpers: `.display` (huge tight headline),
`.eyebrow` (small caps label), `.pill` (rounded tag/button). Shapes = divs with border-radius / inline SVG.
Bold color blocks, one big headline, generous margins (80px+), max 3 colors.

## web  (slot: content.html, the whole page body)
Use the template's sections and classes: `nav.nav > .container`, `.logo`, `header.hero` (`.badge`, `h1`, `p.lead`, `.btns .btn`,
`.btn.ghost`, `.proof`, `.art` with inline SVG), `section > .container`, `.center` (heading block), `.eyebrow`,
`.grid > .card` (`.ic` icon with inline svg, h3, p), `.quote` (blockquote + `.who`), `.plans > .plan` (`.featured`, `.price`, ul),
`.faq details/summary`, `form.form` (inputs; never submits), `.cta`, `footer > .container`.
Rebrand by adding a style tag first: `<style>:root{--brand:#2f6fd6;--brand-soft:#e3edfb}</style>`. Dark page: wrap in `<div class="dark">`.

## video  (slot: content.json)  storyboard rendered to MP4 by the app (Remotion + local voice)
```json
{"title":"Jr in 60 seconds","theme":"executive","format":"16:9","voice":"am_michael","brand":"Jr",
 "scenes":[
  {"type":"title","kicker":"Product demo","title":"Meet **Jr**","subtitle":"one line","narration":"What the voice says."},
  {"type":"bullets","title":"What it does","bullets":["3 to 4 short points","**bold** = accent"],"narration":"..."},
  {"type":"split","title":"Before vs after","left":{"heading":"Before","bullets":["a","b"]},"right":{"heading":"After","bullets":["c","d"]},"narration":"..."},
  {"type":"stat","value":"48h","label":"turnaround","context":"one line","narration":"..."},
  {"type":"quote","quote":"...","by":"...","narration":"..."},
  {"type":"image","image_prompt":"cinematic photo of a bright bike workshop, golden hour, shallow depth of field","title":"...","caption":"...","narration":"..."},
  {"type":"outro","title":"Thanks","subtitle":"...","cta":"short call to action","narration":"..."}]}
```
themes: executive (navy, polished), midnight, paper, ocean, forest, sunset. format: 16:9 (default), 9:16 (phone/reels), 1:1.
voice: am_michael (default, US male), af_heart (US female), bm_george (UK male), bf_emma (UK female).
5 to 9 scenes, 30 to 90 seconds total. Narration: one or two short spoken sentences per scene, plain words, no symbols.
Each scene lasts as long as its narration. At most 2 image scenes (each takes about a minute to generate); image_prompt describes
a photo or illustration with no text in it. For "screenshot" scenes use "image":"<path to a png in the workspace>".
Executive look: few words per scene, strong numbers, one idea per scene. Only state features, numbers and facts that are in the request or the context files; never invent integrations, metrics, customers or claims about real people or companies.
