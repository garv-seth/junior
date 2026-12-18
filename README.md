<h1 align="center">
  <img src="app/static/mark.png" width="72" alt=""><br>
  Junior
</h1>

<p align="center"><b>Keeps a ~3B-active local model on task, and puts it on your phone.</b><br>
Fast paths, a tool-call guard and a supervisor that catches loops, stalls and half-answers and retries them,<br>
wrapped around a local model on your Mac mini. A phone app shows live steps and asks you when it needs a decision.</p>

<p align="center">
  <img src="docs/media/junior-hero.gif" width="720" alt="Junior on a phone: a looped run retried in a fresh session, a guard block on reading an SSH key, and an approval card">
  <br><sub>Real app. Sample data. Sped up. Model replies are real local-model output; the user is fictional. The first looped try is forced for the demo; 23 min to 77 s is one real case, not a benchmark.
  <a href="https://github.com/garv-seth/junior/releases/download/v0.1.0/junior-launch-16x9.mp4">Watch the 41-second video (with sound)</a>.</sub>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-9da8ff"></a>
  <img alt="macOS on Apple silicon" src="https://img.shields.io/badge/macOS-Apple%20silicon-15122f">
  <img alt="Model: local, via Ollama" src="https://img.shields.io/badge/model-local%20via%20Ollama-ffc46b">
  <img alt="Agent runtime: OpenClaw" src="https://img.shields.io/badge/runtime-OpenClaw-7fd6a8">
  <img alt="Status: v0.1 release candidate" src="https://img.shields.io/badge/status-v0.1%20RC-a49ed0">
</p>

## Why Junior

- **It makes a small local model finish the job.** A 3B-active model loops, stalls and answers half the question. Junior gives it fast paths for common requests and a tool-call budget, then a supervisor checks every run, retries a failed one once in a fresh session and, if that fails too, hands you the partial answer and a decision. [How that works](#how-a-3b-active-local-model-stays-reliable).
- **It's a phone app for your Mac mini.** An installable web app over your own Tailscale network: chat, live tool steps, Needs you cards, a browser you can watch and take over, and a pause switch.
- **The model runs on your Mac. Your chats, files and memory stay there.** No cloud model and no per-token bill. [What does go out](#security-model) is listed below.
- **Some things it cannot do, and some it asks about.** The jr-guard plugin checks every tool call in code. It blocks tools and commands that aren't on an allowlist, reads and writes outside the workspace, secrets and typing passwords, and it hard-stops the browser on login, payment, one-time-code and CAPTCHA pages. Asking you before it sends or submits something is a different kind of rule: the agent is told to put a Needs you card on your phone (`jr-ask`) and wait. The model follows that rule; code doesn't enforce it.

## Status: early and honest

v0.1.0 release candidate. Junior grew out of daily use on one Mac mini. This is the first public version. The core works, the installer is new, and you will hit rough edges. **macOS on Apple silicon only.**

What we have measured so far:

| What | Number | How |
|---|---|---|
| Generation speed | **70.0 tokens/s** (mean of 9 runs, range 69.8 to 70.1) | Mac mini, M5 Pro, 64 GB. Ollama `/api/chat`, `eval_count / eval_duration`, model already loaded, `num_ctx` 262144. Model: a Q4_K_M build of Qwen4 35B-A3B. The stock `qwen4:35b-a3b` tag has not been timed yet. |
| Prompt processing | about 380 to 465 tokens/s | Same runs, short (~70 token) prompts |
| A 7-slide deck from call notes | about 20 to 35 s, from tapping Create to slides on screen | Wall clock, during the demo recording |

Not published yet: task-eval scores on the stock model (`evals/taskeval.py` exists). We won't quote a success rate until we can link to a run.

## What it does

- **Briefs you.** A morning and evening note with deadlines, open questions and anything that didn't finish.
- **Asks first.** Needs you cards with one-tap answers. You set what it may do on its own (auto, ask, never); the model follows these settings, and the guard's blocks apply whatever they say.
- **Makes real files.** The Make tab produces documents, slide decks, spreadsheets and PDFs that open in Word, PowerPoint and Excel.
- **Uses a browser you can watch.** Watch it live from your phone and take control with one tap when a password or a judgement call comes up.
- **Works with your files.** Reads and edits copies of your OneDrive and Google Drive files after you sign in yourself. It never deletes or overwrites the originals.
- **Stops itself.** A pause switch, a guard log, and hard stops on login, payment, one-time-code and CAPTCHA pages.

Optional add-ons (installed separately): read-aloud voice, image generation, short videos. See [docs/ADDONS.md](docs/ADDONS.md).

## Quick start

What you need before you start:

| | |
|---|---|
| Mac | Apple silicon, 32 GB of memory or more (64 GB recommended; our numbers come from an M5 Pro with 64 GB) |
| Free disk | about 60 GB |
| Model download | about 35 GB for the Q4_K_M build we measured. The default tag is `qwen4:35b-a3b`; other builds are roughly 20 to 35 GB, and `ollama list` shows the size after you pull. |
| Python | 3.10 or newer (the `python3` that ships with macOS is older) |
| Node.js | for the OpenClaw CLI |
| [Ollama](https://ollama.com) 0.40.22 or newer | runs the model (`qwen4:35b-a3b` needs at least this version; the installer checks) |
| [OpenClaw](https://docs.openclaw.ai) CLI | the agent runtime |
| [Tailscale](https://tailscale.com) | on the Mac and on your phone, signed in to the same tailnet |

Time: plan for about an hour the first time. Most of it is the model download (35 GB takes about 45 minutes at 100 Mbit/s); the rest is the installer and a few printed manual steps. That's an estimate, not a timed install.

```bash
git clone https://github.com/garv-seth/junior && cd junior
./install.sh                                      # add --dry-run first to see every step without changing anything
./install.sh --install-service --install-guard    # optional: start at login, install the guard plugin
tailscale serve --bg 18791                        # tailnet only. Never use Funnel.
```

The installer only starts the model download if you say yes. At the end it prints the remaining manual steps (create the OpenClaw agent, allow Junior's commands, load the guard) and a one-time pairing link for your phone. Open it, then choose Add to Home Screen.

The installer writes everything personal to `~/.junior/config.json` (gitignored). It never installs anything system-wide without asking.

## How a 3B-active local model stays reliable

Qwen4 35B-A3B is a mixture-of-experts model that uses about 3B parameters per token. On a Mac it is fast and private, but it gets lost more often than a frontier model. It loops, stalls, answers half the question or wanders through files. One real example: a multi-part request read files for **23 minutes**, then OpenClaw stopped it with `Repetitive output stopped`. After the changes below, the same request finished correctly in **77 seconds**. That's one case, not a benchmark. [The write-up](docs/RELIABILITY.md) has the details.

Junior wraps the model in three layers:

**1. Fast paths, on the prompt side.** [`agent/AGENTS.template.md`](agent/AGENTS.template.md) opens with a table that maps common requests to exactly one command or one file, followed by work-discipline rules:

```markdown
| You ask about                  | Run exactly    | Then                          |
| Today's brief, deadlines       | `brief --dry`  | Reply with the brief text as is |
| Something only you can decide  | `jr-ask --title "<short question>" --options "A, B" --thread <id>` | Stop that item |

- Tool-call budget: at most 8 tool calls for a chat question. If you have not found it by then, STOP
  and reply with what you have, what is missing, and the one thing you would try next.
```

**2. The supervisor, on the app side.** [`app/supervisor.py`](app/supervisor.py) checks every run:

- It classifies the reply as looped, stalled (no transcript progress for 8 minutes), crashed, out of context or empty.
- One cheap call to the local model checks whether the reply covers every part of the request.
- A failed or partial run is retried once in a **fresh session**, with a short rescue brief: plan first, use a fast path, at most 10 tool calls.
- If that fails too, Junior keeps the best partial answer, logs it to `memory/escalations.md` and puts a Needs you card on your phone.

```python
FAIL_PATTERNS = [
    (r"Repetitive output stopped", "looped (repeated itself)"),
    (r"^\(no reply\)$", "gave no reply"),
    (r"(?i)context (length|window) (exceeded|overflow)|prompt is too long", "ran out of context"),
    ...
]
```

**3. The guard, on the runtime side.** [`guard/jr-guard.ts`](guard/jr-guard.ts) is an OpenClaw plugin that sees every tool call before it runs:

- Tools are allowlisted.
- Shell commands must be on a short allowlist, with no metacharacters.
- Reads and writes are checked on the real path, so `../`, `~` and symlink tricks fail.
- Secrets are never readable.
- The browser hard-stops on CAPTCHA, login, one-time-code, payment and prompt-injection pages.

A blocked call tells the model not to look for a workaround, and a run that keeps hitting blocks is halted:

```ts
return { block: true, blockReason: `jr-guard: ${why} Do not investigate, do not retry, do not look for a workaround.${tail}` };
```

None of this makes the model smarter. It makes failures visible and bounded instead of silent and endless.

## Security model

Junior gives a language model a shell, a browser and your files. Treat it like a remote-access tool for your Mac.

- **Not on the internet.** The app server listens on 127.0.0.1 only and refuses other addresses unless you set `JUNIOR_UNSAFE_BIND=1`. Your phone reaches it through `tailscale serve` on your private tailnet. Tailscale Funnel is never used.
- **Token.** One random 256-bit app token (generated at install, mode 600) authenticates the phone. It is sent only in a request header and never in a URL the app makes.
- **Agent-written pages are sandboxed.** Make artifacts and exports are served with a sandboxing Content-Security-Policy and rendered headless behind a dead proxy.
- **What is enforced and what is advisory.** jr-guard enforces its blocks in code: the tool and command allowlists, workspace-only paths, unreadable secrets, no typed passwords, and browser hard stops on login, payment, one-time-code, CAPTCHA and injection-looking pages. Asking before it sends or submits something, and the auto / ask / never rules you set in the app, are instructions the model follows, backed by `jr-ask` approval cards. They are not code checks. We say this plainly because it matters.
- **What leaves your Mac.** The model, your chats, files and memory stay on the Mac. Three kinds of traffic do go out: the websites the agent visits for you (and the services you connect, like OneDrive or Google Drive), push notifications (sent through your phone browser's push service, with an encrypted payload), and Tailscale's coordination traffic (your app traffic itself goes over the tailnet).

Read [SECURITY.md](SECURITY.md) for the threat model, the known limitations of v0.1 and a hardening checklist.

## How Junior compares

This is about where things run and what is enforced, not about which is smarter. A frontier cloud model is more capable than a 3B-active local one.

| | Cloud phone assistants | A bare agent runtime + local model (DIY) | Junior |
|---|---|---|---|
| Where the model runs | Provider's servers | Your machine | Your Mac |
| Your chats and files | Sent to the provider | Stay on your machine | Stay on your Mac |
| Cost model | Subscription or per-token | Your electricity | Your electricity |
| Phone app | Yes | Build or pick your own | Included (installable web app over your tailnet) |
| Approvals before sending or spending | Varies by product | You build it | Needs you cards (a rule the model follows) |
| Tool policy enforced in code | Provider-defined | Runtime defaults plus your config | jr-guard blocks on every tool call |
| Loop, stall and partial-answer recovery | Provider-defined | You build it | Supervisor: retry in a fresh session, then escalate to you |
| Raw capability | Highest | Depends on your model | Limited by a local model |

## Architecture

```
your phone (PWA)  --(Tailscale, tailnet only)-->  your Mac at home
                                                  - Junior app server (app/server.py, 127.0.0.1:18791)
                                                  - supervisor: classify / verify / retry / escalate
                                                  - agent runtime (OpenClaw CLI) + jr-guard policy plugin
                                                  - local language model (Ollama)
                                                  - managed browser for web tasks
```

No cloud AI service is used. Junior visits websites only when a task needs it; see [What leaves your Mac](#security-model). Details are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

| Path | What |
|---|---|
| `app/` | App server, supervisor, feature modules, PWA (`static/`), Make templates, CLIs (`jr-ask`, `jr-suggest`, `jr-office`, `jr-drive`, `brief.py`) |
| `guard/` | The jr-guard OpenClaw policy plugin |
| `agent/` | `AGENTS.template.md` with the fast-paths and work-discipline pattern |
| `evals/` | Task eval harness |
| `docs/` | Architecture, add-ons, media |

## Roadmap

Near term (v0.1.x):
- [ ] Publish `evals/taskeval.py` results on the stock model, and time the stock `qwen4:35b-a3b` tag
- [ ] One-command setup for the OpenClaw agent, exec allowlist and guard (today these are printed manual steps)
- [ ] One-time pairing codes instead of a token in the pairing link
- [ ] Show tokens/s on the Usage page
- [ ] Ship Qwen's recommended sampling settings in the setup
- [ ] Supervisor: don't treat "waiting for your approval" as an unfinished answer
- [ ] Fix PNG/PDF export of slides captured mid-animation
- [ ] Google Drive `drive.readonly` option, pinned MCP versions, drop `'unsafe-inline'` from the app CSP

Later:
- [ ] Homebrew tap
- [ ] More fast-path recipes and Make templates contributed by users
- [ ] Other agent runtimes behind the same `Adapter` interface

## Contributing

Good first contributions:
- a **fast-path recipe** (one request mapped to one command)
- a **guard policy test case**
- a **Make template**

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) first.

Two house rules:
- No personal data in code.
- Every number in the docs must come from a run you can point to.

Report security issues privately; see [SECURITY.md](SECURITY.md).

## Licence

Apache-2.0, see [LICENSE](LICENSE). Third-party software that Junior uses (none of it bundled) is listed in [LICENSES.md](LICENSES.md). The "Junior" name and logo are not covered by the code licence.
