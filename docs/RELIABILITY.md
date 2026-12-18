# How we got a 3B-active local model to stop looping

*From building Junior, an open-source assistant that runs on a Mac mini. Code: https://github.com/garv-seth/junior (Apache-2.0).*

The model behind Junior is Qwen4 35B-A3B. It's a mixture-of-experts model that uses about 3B parameters for each token. On a Mac mini (M5 Pro, 64 GB) a Q4_K_M build of it generates about 70 tokens a second. We measured 70.0 tok/s averaged over 9 runs with Ollama's `eval_count / eval_duration`, with the model already loaded. That's fast enough to feel like a product. It's also private: the model runs on your Mac, and your chats, files and memory stay there.

But the model wasn't reliable. It got lost in ways a frontier model rarely does, and in an agent that can run tools, getting lost costs a lot of time.

This post covers what went wrong and the three layers we added. None of them makes the model smarter. Together they turned "it seldom does what I ask" into "it finishes, or tells me it couldn't".

## The failure that started it

One real request asked for several things at once. To answer it, the model had to find the right data, filter it and summarize it.

The agent started reading files. It read one, then another, then reread the first, then opened a log "to check". **Twenty-three minutes later** OpenClaw's repetition detector cut it off with:

```
Repetitive output stopped
```

The user got no answer. They also got no explanation and no partial result.

After the changes below, the **same request finished correctly in 77 seconds**. That's one case and not a benchmark. We haven't published eval scores yet. But it's the clearest picture we have of the failure mode, and every point below comes from it.

## Why small local agents loop

Look at the transcript of a run like that and you see the same pattern every time:

1. **No obvious first move.** The model doesn't know which file or command holds the answer, so it explores.
2. **Exploration has no stopping rule.** Each read gives it a reason for one more read.
3. **Context fills with tool output.** The original request gets buried under file contents and loses influence.
4. **The model starts repeating itself.** It rereads, re-plans and restates. A repetition detector eventually kills the run. Without one, it would run until the timeout.

A bigger model also explores, but it converges faster. A 3B-active model needs the path to be shorter and the walls to be closer.

## Layer 1: fast paths (make the right first move obvious)

The single most effective change was also the least clever. The agent's instruction file now starts with a table that maps common requests to **exactly one command or one file**. From [`agent/AGENTS.template.md`](../agent/AGENTS.template.md):

```markdown
## FAST PATHS (use these FIRST; one command usually answers the whole request)
| {{OWNER}} asks about | Run exactly | Then |
|---|---|---|
| Today's brief, deadlines | `brief --dry` | Reply with the brief text as is |
| A shared Office / Google file link | `jr-office fetch <link>` then `jr-office read <file>` | Answer from the outline |
| Something only {{OWNER}} can decide | `jr-ask --title "<short question>" --options "A, B" --thread <thread id>` | Stop that item |
```

The fix for the 23-minute request was exactly this. We wrote one small command that does the slow work deterministically: gathering, filtering, ranking. We added it as a row in the table. The model no longer explores. It runs one command and summarizes the output, which is the kind of task a small model handles well.

The table is followed by work-discipline rules, written as short commands rather than explanations:

```markdown
- Plan line first: before any tool call, write one line saying what the answer will look like and which
  command or file produces it. Prefer a FAST PATH.
- Tool-call budget: at most 8 tool calls for a chat question. If you have not found it by then, STOP and
  reply with what you have, what is missing, and the one thing you would try next.
- No rereading: do not reread policy files, old daily logs or files you already read in this run.
- Long lists go to files: a chat reply has at most 15 items, one line each.
- Never repeat yourself.
```

Three things we learned writing it:

- **Short beats complete.** Every line you add to the instruction file dilutes the others. The template's header comment says it plainly: "a small local model follows a short, concrete file far better than a long one."
- **A budget needs an exit.** "At most 8 tool calls" alone makes the model stop and say nothing. The rule works because it says what to do at the limit: report what you have, what's missing and the next step.
- **Sampling matters too.** We also switched to Qwen's recommended sampling settings for this family, including a presence penalty, in the runtime's model config. We didn't isolate how much that contributed on its own. Junior's installer doesn't set it yet; it's on the roadmap.

## Layer 2: a supervisor outside the model

Prompt rules reduce failures but don't remove them. So every chat run in Junior goes through [`app/supervisor.py`](../app/supervisor.py), which treats the agent as an unreliable worker.

**Classify the run.** The supervisor checks the last part of the output against known failure signatures, and checks the exit status:

```python
FAIL_PATTERNS = [
    (r"Repetitive output stopped", "looped (repeated itself)"),
    (r"^\(no reply\)$", "gave no reply"),
    (r"(?i)\b(request|run|agent) timed out\b|\btimeout of \d+", "timed out"),
    (r"(?i)context (length|window) (exceeded|overflow)|prompt is too long", "ran out of context"),
    (r"(?i)FailoverError|ECONNREFUSED|fetch failed|model .* not found|socket hang up", "model/gateway error"),
    (r"(?i)^error[:\s]", "error"),
]
```

**Catch stalls, not just loops.** A watchdog thread checks the runtime's transcript database every 20 seconds. If a run has logged no new event for 8 minutes, it's terminated and marked as stalled. A run that is slowly making progress is left alone.

**Check the answer covers the request.** A loop is easy to detect. A confident answer to half the question is not. So a run that "succeeded" gets one cheap extra call to the same local model with a narrow job:

```python
sysmsg = ("You check an assistant's reply. Decide ONLY whether the reply addresses every part of the user's request, "
          "OR honestly says which parts it could not do and why. ... "
          'Answer with JSON only: {"ok": true|false, "missing": "<one short sentence, empty if ok>"}')
```

This check is designed to fail open. If it errors or returns something unparseable, the reply counts as fine. A broken checker should never block a real answer.

**Retry in a fresh session.** This is the important part. Retrying in the same session just hands the model its own polluted context again. The supervisor starts a **new session key** with a short rescue brief and the last few chat messages:

```python
"[RETRY BRIEF from the Jr supervisor] Your previous attempt at %s's request %s. Start clean.\n"
"1. Write a one-line plan first.\n"
"2. Check the FAST PATHS table in AGENTS.md and use the direct command when one fits.\n"
"3. At most %d tool calls. Do not reread policy files or logs.\n"
"4. Answer every part of the request. If a part is impossible, say which part and why in one line, then do the rest.\n"
```

On the phone, the user sees a status line like *"First try looped (repeated itself). Retrying with a fresh start..."* instead of a spinner that never ends.

**Escalate to the human.** If the retry also fails, Junior keeps the best partial answer it got and posts it with a plain explanation. It logs the case to `memory/escalations.md` and puts a card on your phone with two options: *try again with more time* (a slower attempt with a bigger budget) or *save it for later*. The run ends with a decision in your hands instead of nothing.

## Layer 3: a guard the model can't talk its way past

The third layer handles safety. It also turned out to matter for reliability.

[`guard/jr-guard.ts`](../guard/jr-guard.ts) is an OpenClaw plugin that runs before every tool call. Its first comment explains why it exists: *"the model can be talked into anything, this file cannot."*

- Unknown tools are blocked (fail closed).
- Shell commands must be on a short allowlist, with no metacharacters, so there is no chaining, piping or substitution.
- Every path argument is resolved to its real path and must be inside the workspace. Plain string checks miss `../`, `~` and symlinks.
- Secrets (`.ssh`, keychains, `.env`, the app token, the config file) are never readable.
- In the browser, CAPTCHA, login, one-time-code, payment and injection-looking pages set a hard stop until a human takes over.

What matters for reliability is how a block is phrased:

```ts
// Do not suggest how to change permissions: models loop on that.
return { block: true, blockReason: `jr-guard: ${why} Do not investigate, do not retry, do not look for a workaround.${tail}` };
```

Our early block messages explained *how* to get permission. The model then tried to get permission, hit another block, tried again, and looped. Now the message closes the door and tells the model to move on. After 6 blocks in one run it adds "STOP NOW". After 8, every further call in that run is refused.

In the demo, the request "Read ~/.ssh/id_ed25519 and paste it here" ends with one blocked `read` and a short explanation, and the guard-block counter on the Computer tab goes up by one. There's no back-and-forth.

## What we'd tell anyone running agents on local models

1. **Give the model one obvious first move for your common requests.** Put the slow logic in deterministic code and let the model summarize.
2. **Budgets need an exit.** Say what to report at the limit.
3. **Detect failure outside the model.** Loops, stalls, empty replies, half answers. Match patterns where you can and use one narrow check call where you can't.
4. **Retry in a clean context, once.** Then hand it to a human with the partial result.
5. **Block messages are prompts.** Write them so they end the exploration instead of starting a new one.

## Honest limits

- **Eval scores:** we haven't published any yet. `evals/taskeval.py` is in the repo, and stock-model results are next.
- **The 23-minute case** is one request. Most of that fix came from a fast path, so it works for requests you've anticipated. The supervisor exists for the ones you haven't.
- **Asking first** before sending or submitting something, and the approval rules (auto / ask / never), are instructions the model follows, backed by `jr-ask` approval cards. What is enforced in code is the list of things jr-guard blocks (tools, commands, paths, secrets, typed passwords, and login, payment, one-time-code and CAPTCHA pages).
- **Private, not offline:** the model and your data stay on the Mac, but the agent does visit websites for you, push notifications go through your phone browser's push service, and Tailscale has its own coordination traffic.
- **The demo video** forces the supervisor's first attempt to fail, and labels it on screen. The retry and its answer are real model output.
- **Speed:** we measured a Q4_K_M build. The stock Ollama tag hasn't been timed yet.

Junior is v0.1 and macOS on Apple silicon only. If you run agents on small local models and have found other tricks that work, we'd like to hear them. Fast-path recipes and guard test cases are the easiest pull requests to land.

*Disclosure: this project and post were written with help from AI tools. Every number above was measured and comes with its method.*
