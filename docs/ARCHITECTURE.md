# Architecture and the feature-module contract

```
phone (PWA, app/static) -> tailscale serve (tailnet only) -> app/server.py (127.0.0.1:18791, stdlib ThreadingHTTPServer)
   -> openclaw agent --agent <agent.id> --session-key agent:<agent.id>:app-<thread>  -> local model (Ollama)
   jr-guard (guard/jr-guard.ts) sees every tool call the agent makes.
```

- `app/jrconfig.py` loads `config.json` (`$JUNIOR_CONFIG`, else `$JUNIOR_HOME/config.json`, else `<repo>/config.json`)
  over built-in defaults. Every personal or machine-specific value comes from there.
- `app/server.py` keeps chats, runs and push subscriptions in `app.db` (sqlite), starts agent runs through the
  `Adapter` class (OpenClaw today; another harness only needs `send`, `steps`, `stop`), and reads live progress from
  OpenClaw's transcript database.
- `app/supervisor.py` classifies each run (looped, stalled, empty, crashed, out of context), verifies the reply against
  the request with one cheap local-model call, retries once in a fresh session with a rescue brief, and escalates to
  a "Needs you" card plus `memory/escalations.md`.
- `app/brief.py` writes the morning / evening brief into a chat thread and adds rule-based suggestions.
- CLIs the agent runs: `jr-ask` (ask the owner, answer arrives as a message), `jr-suggest` (propose work),
  `jr-office` (fetch / read / edit Office and Google files), `jr-drive` (rclone-backed drives), `brief`.

## Feature modules

- Backend: `app/features/<name>.py` defining `register(app)`. `app` is the server module. Add handlers with
  `app.ROUTES_GET["/api/<name>/x"] = fn` / `app.ROUTES_POST[...] = fn`; a path ending in `*` is a prefix match.
  `fn(handler, qs)` for GET (qs = `parse_qs` dict of lists), `fn(handler, body)` for POST (parsed JSON object).
  Return a JSON-able object, or write the response with `handler.raw(bytes_or_str, ctype, code=200, headers=None)` and
  return None. Token auth is enforced for every `/api/*` route before your function runs.
- Frontend: `app/static/feat-<name>.js`, loaded with `defer` after the main script. Inject CSS from JS.
- Data: `app.db()` returns a sqlite connection (row_factory Row); create your own tables with
  `create table if not exists <name>_...`. Files go under `app.WS/<your-area>/`.
- Background loops: start them only when `jrconfig.is_primary()` is true, so test instances on other ports never
  touch production runs.

Useful server globals: `D` (app dir), `WS` (workspace), `STATE`, `PAUSE`, `TRANS`, `AGENT`, `SKEY` (session key prefix),
`db()`, `Adapter.send(thread, text)` -> run id, `Adapter.stop(thread)`, `notify(title, body, url)`, `health()`,
`tasks()`, `cli_json(args, ttl)`, `good_thread(id)`, `CHANNEL_FEEDS` (channel id -> fn returning feed items, for add-on packs).

Frontend globals (plain scripts): `$`, `api(path, opts)` (adds the token header), `esc(s)`, `md(s)`, `TOKEN`, `PUB`
(public config: owner name, device label, channels), `mk()` (current media key for URLs the browser loads itself),
`show(view)` with views chat | tasks | make | computer, `thread`, `send()`, `poll()`, `sheet(html)` / `closeSheet()`,
`openPage(title, rightHtml, bodyHtml)` / `closePage()`. Never put `TOKEN` in a URL; use `mk()`.

## Testing a change

Run your own instance on another port with a throwaway home:

```bash
JUNIOR_HOME=/tmp/jr-test JR_APP_PORT=18899 .venv/bin/python app/server.py &
curl -H "X-Jr-Token: $(cat /tmp/jr-test/app-token)" http://127.0.0.1:18899/api/features
```

`/api/features` lists loaded routes and import errors. `app/tools/check.sh` compiles Python, parses JS, checks
protected paths and looks for committed secrets. `python3 app/supervisor.py selftest` checks the run classifier.
