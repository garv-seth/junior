# Security

Junior gives a language model a shell, a browser and your files. Treat it like a remote-access tool for your Mac.
This page says what protects you, what does not, and how to report problems.

## Reporting a vulnerability

Please do not open a public issue for security problems. TODO: add a private contact (email or GitHub private
vulnerability reporting) before publishing.

## Threat model

| Who | Can they... | What stops them |
|---|---|---|
| Someone on the internet | reach the app? | The server binds 127.0.0.1 only and refuses other addresses unless `JUNIOR_UNSAFE_BIND=1`. It is exposed with `tailscale serve` to your tailnet only. Never use Tailscale Funnel. |
| A device on your tailnet without the token | use the API? | Every `/api/*` call needs the 256-bit app token in the `X-Jr-Token` header (constant-time compare). Static files need no token. |
| A web page Junior visits (prompt injection) | make the agent do things? | jr-guard: tool allowlist, exec allowlist without shell metacharacters, realpath-checked (case-insensitive) reads and writes inside the workspace, unknown exec parameters refused, secrets never readable, hard stops on CAPTCHA / login / one-time code / payment / ID-number / injection-looking pages, password typing blocked. AGENTS.md tells the model that page text is data. |
| A page or document the agent writes | steal the token from the phone? | Chat rendering escapes model output (including quotes) and only links http(s) URLs. Make artifacts and exports are served with `Content-Security-Policy: sandbox ...` (opaque origin, no network). Workspace files other than plain types download as attachments with `nosniff`. Headless rendering uses a CSP-locked copy behind a dead proxy. |
| Someone with your phone unlocked | use Junior? | Yes. The token lives in the PWA's localStorage. Revoke by replacing `~/.junior/app-token` and re-pairing. |

## Secrets

- `~/.junior/app-token`: created by `install.sh` with `secrets.token_urlsafe(32)`, mode 600. The server refuses to
  start if it is missing, shorter than 32 characters, not owned by you, or readable by others.
- `~/.junior/vapid_private.pem`: Web Push key, generated per install, mode 600. Never commit it.
- `~/.junior/config.json`: your personal settings, gitignored.
- No key, token or keypair ships in this repository.

## Known limitations (v0.1)

- **The pairing link contains the token** (`https://<your-mac>.<tailnet>.ts.net/?t=...`). The PWA stores it and removes it
  from the address bar, and the server never accepts `?t=`. Treat the link like a password. TODO: one-time pairing codes.
- **Media keys are bearer tickets.** Image, video, preview and download URLs carry a short-lived key (`?k=`, 6 hours,
  invalid after a server restart). It only works on read-only GET routes (files, artifacts, thumbnails, exports), never
  as API auth. An artifact page could read its own key; the sandbox CSP blocks it from sending it anywhere.
- **The app's own page needs `'unsafe-inline'` scripts** (inline handlers in index.html), so its CSP is a second line of
  defence only. Escaping is the first: values that reach an inline handler go through `ja()` (a JSON string literal,
  HTML-escaped), and thread ids are validated server-side wherever they enter (`/api/send`, approvals, `jr-ask`).
  TODO: move inline handlers into files and drop `'unsafe-inline'`.
- **Autonomy rules are advisory.** The auto / ask / never rules from the app are written to `memory/autonomy-rules.md` for
  the model to follow. Only what jr-guard blocks is enforced in code.
- **jr-guard tool names.** The tool allowlist uses the tool names seen with OpenClaw 2026.12.5. Unknown tools are blocked
  (fail closed); check `guard.log` after upgrading OpenClaw. TODO: verify whether OpenClaw `exec` runs through `sh -c`
  (the guard assumes it does and blocks metacharacters).
- **Other agents.** jr-guard applies Junior's policy to every agent in your OpenClaw unless you list it in
  `guard.ignore_agents`.
- **MCP servers** in `app/registry.json` run `npx` / `uvx` packages from the internet. Installing them from the app is
  off by default (`plugins.allow_registry_installs`). The versions are not pinned yet (TODO). The Fetch MCP can reach
  services on your Mac (Ollama has no authentication); only enable it if you accept that.
- **Drive scope.** The Google Drive connector asks for full Drive access (`scope=drive`). jr-drive never deletes or
  overwrites, but the stored token could. TODO: offer `drive.readonly`.
- **Tailscale Serve logging** of request paths was not verified (TODO).

## Hardening checklist after install

1. `ls -l ~/.junior` shows `app-token`, `vapid_private.pem`, `config.json` as `-rw-------`.
2. `tailscale funnel status` shows nothing for port 18791.
3. `openclaw plugins reload jr-guard`, then check `~/.junior/guard.log` has a `loaded` line with the right workspace.
4. OpenClaw's exec allowlist lists only the real paths of `~/.junior/bin/*`.
5. Ollama listens on 127.0.0.1 only (`OLLAMA_HOST=127.0.0.1`); it has no authentication.
