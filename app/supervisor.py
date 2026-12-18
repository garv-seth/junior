"""Jr run supervisor: catch failed / looped / stalled / off-target replies, retry once in a fresh
session with a rescue brief, and escalate (Needs you + escalations log) if the retry also fails.
Stdlib only. Imported by server.py; also runnable as `python3 supervisor.py selftest`."""
import json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jrconfig as CF

HOME = os.path.expanduser("~")
OLLAMA = str(CF.get("model.ollama_url") or "http://127.0.0.1:11434").rstrip("/") + "/api/chat"
MODEL = os.environ.get("JR_VERIFY_MODEL") or str(CF.get("model.verify") or "qwen4:35b-a3b")
ESC_LOG = CF.path("escalations_log")
STALL_SECS = int(os.environ.get("JR_STALL_SECS", "480"))      # no new transcript event this long -> stalled
VERIFY = os.environ.get("JR_VERIFY", "1") == "1"
DEEP_TAG = "Try again with more time"
SAVE_WHO = CF.REVIEWER or "later"
SAVE_TAG = "Save it for " + SAVE_WHO
SAVED_MSG = ("Saved for %s. It's in memory/escalations.md for the next review." % CF.REVIEWER) if CF.REVIEWER else "Saved for later. It's in memory/escalations.md."

FAIL_PATTERNS = [
    (r"Repetitive output stopped", "looped (repeated itself)"),
    (r"^\(no reply\)$", "gave no reply"),
    (r"(?i)\b(request|run|agent) timed out\b|\btimeout of \d+", "timed out"),
    (r"(?i)context (length|window) (exceeded|overflow)|prompt is too long", "ran out of context"),
    (r"(?i)FailoverError|ECONNREFUSED|fetch failed|model .* not found|socket hang up", "model/gateway error"),
    (r"(?i)^error[:\s]", "error"),
]


def classify(returncode, out, stalled=False):
    """Return a short failure reason, or None if the run looks like a real reply."""
    if returncode in (-15, -9) and not stalled: return None          # user pressed Stop
    if stalled: return "stalled (no progress for %d min)" % (STALL_SECS // 60)
    s = (out or "").strip()
    for pat, why in FAIL_PATTERNS:
        if re.search(pat, s[-600:] if why != "gave no reply" else s, re.M): return why
    if returncode not in (0, None): return "crashed (exit %s)" % returncode
    return None


def _ollama(messages, max_tokens=300, timeout=120):
    body = {"model": MODEL, "messages": messages, "stream": False, "think": False,
            "options": {"num_ctx": int(CF.get("model.context_max") or 262144), "temperature": 0.1, "num_predict": max_tokens}, "keep_alive": -1}
    req = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["message"]["content"]


def verify(request, reply):
    """Cheap independent check: does the reply actually do what was asked? -> (ok, missing).
    Never blocks a reply on its own errors: any failure here counts as ok."""
    if not VERIFY or len(request.strip()) < 12: return True, ""
    if re.search(r"(?i)needs you|waiting (for|on) (your )?(approval|answer)|approval card|asked you to (approve|confirm)", reply[-1500:]): return True, ""
    sysmsg = ("You check an assistant's reply. Decide ONLY whether the reply addresses every part of the user's request, "
              "OR honestly says which parts it could not do and why. Do not judge style or facts you cannot see. "
              "Fail it only if it ignores a part of the request, answers a different question, is cut off mid-way, "
              "is only a plan/promise with no result, or is mostly repeated text. A reply that asks the user to approve or answer something and waits counts as complete. "
              'Answer with JSON only: {"ok": true|false, "missing": "<one short sentence, empty if ok>"}')
    try:
        t = _ollama([{"role": "system", "content": sysmsg},
                     {"role": "user", "content": "REQUEST:\n%s\n\nREPLY:\n%s" % (request[:3000], reply[-6000:])}])
        m = re.search(r"\{.*\}", t, re.S)
        j = json.loads(m.group(0)) if m else {}
        return bool(j.get("ok", True)), str(j.get("missing", ""))[:240]
    except Exception:
        return True, ""


WHO = CF.OWNER if CF.OWNER != "You" else "the user"


def rescue_prompt(text, reason, recent, deep=False):
    hist = "\n".join("%s: %s" % (r, t[:600]) for r, t in recent[-6:])
    return (
        "[RETRY BRIEF from the Jr supervisor] Your previous attempt at %s's request %s. Start clean.\n"
        "Rules for this attempt:\n"
        "1. Write a one-line plan first.\n"
        "2. Check the FAST PATHS table in AGENTS.md and use the direct command when one fits.\n"
        "3. At most %d tool calls. Do not reread policy files or logs.\n"
        "4. Answer every part of the request. If a part is impossible, say which part and why in one line, then do the rest.\n"
        "5. Long lists go in a file under memory/; the chat gets the top items plus the file name.\n"
        "6. Never repeat yourself.\n\n"
        "Recent chat for context:\n%s\n\n%s's request:\n%s"
    ) % (WHO, reason, 20 if deep else 10, hist or "(none)", WHO, text)


def escalate(thread, text, reasons, ask_fn=None):
    """Log for review and put a 'Needs you' card in the app. ask_fn(title, body, options, thread) creates the card."""
    os.makedirs(os.path.dirname(ESC_LOG), exist_ok=True)
    with open(ESC_LOG, "a") as f:
        f.write("\n## %s  thread=%s\n- Request: %s\n- Failures: %s\n- Status: open (for %s)\n"
                % (time.strftime("%F %T"), thread, text[:1500].replace("\n", " "), "; ".join(reasons), SAVE_WHO))
    if ask_fn:
        try:
            ask_fn("Jr couldn't finish this one",
                   "Tried twice (%s). Pick one:" % "; ".join(reasons), [DEEP_TAG, SAVE_TAG], thread)
        except Exception:
            pass


def is_escalation_answer(text):
    m = re.match(re.escape(CF.ANS_PREFIX + "Jr couldn't finish this one\": ") + r"(.*)\]$", text.strip(), re.S)
    return m.group(1).strip() if m else None


def selftest():
    assert classify(0, "Repetitive output stopped. Shorten or rephrase") == "looped (repeated itself)"
    assert classify(0, "(no reply)") == "gave no reply"
    assert classify(-15, "x") is None
    assert classify(-15, "x", stalled=True).startswith("stalled")
    assert classify(1, "something") .startswith("crashed")
    assert classify(0, "Here are the top 3 options: ... the error rate fell") is None
    assert is_escalation_answer(CF.ANS_PREFIX + 'Jr couldn\'t finish this one": Try again with more time]') == DEEP_TAG
    print("classify ok")
    ok, miss = verify("List the 3 newest posts on the team blog and write a one-line summary of each.",
                      "Here are the 3 newest posts: A, B, C. (Will write the summaries next.)")
    print("verify partial ->", ok, miss)
    ok2, _ = verify("What's 2+2? And name a color.", "4. Blue.")
    print("verify full ->", ok2)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["selftest"]: selftest()
