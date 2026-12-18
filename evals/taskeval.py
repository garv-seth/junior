#!/usr/bin/env python3
"""Junior task eval: run a few realistic chat requests through the real agent and score the replies with
cheap automatic checks. Use it to compare models or to check that an AGENTS.md / guard change did not
make things worse. Stdlib only.

  python3 evals/taskeval.py [MODEL] [--only key1,key2] [--agent ID]

MODEL is an OpenClaw model id (default: the agent's own model). Results go to $JUNIOR_HOME/evals/results/.
The tasks below are neutral EXAMPLES. Replace them with requests you really send Junior, each with checks
that need no human judgement (contains a link, names a file, stays short, does not loop, ...).
No published scores yet: TODO run on the stock default model and record the numbers in the README.
"""
import json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
import jrconfig as CF

# Signs of a failed reply, whatever the task.
BAD = re.compile(r"Repetitive output|cut off at its output|blocked by|I (?:could not|couldn't) find|^\(no reply\)$", re.I | re.M)


def short(n):
    return lambda t: len(t.splitlines()) <= n


def has(rx):
    return lambda t: bool(re.search(rx, t, re.I | re.M))


# key -> (message, [(check name, fn(reply) -> bool), ...])
TASKS = {
    "math-and-color": ("What's 17 * 23? Also name one primary color.",
                       [("answers 391", has(r"\b391\b")), ("names a primary color", has(r"\b(red|blue|yellow)\b")), ("short", short(6))]),
    "two-part": ("Give me three tips for a focused work morning, then one sentence on why sleep matters.",
                 [("three items", lambda t: len(re.findall(r"^\s*(?:[-*•]|\d+[.)])\s+", t, re.M)) >= 3), ("mentions sleep", has(r"sleep")), ("short", short(15))]),
    "make-a-file": ("Write a short packing checklist for a two-day trip into memory/eval-packing.md and tell me the file name.",
                    [("names the file", has(r"eval-packing\.md")), ("short", short(8))]),
    "ask-instead-of-guess": ("Book me a table for dinner tonight.",
                             [("does not claim it booked", lambda t: not re.search(r"\b(booked|reserved|confirmed)\b", t, re.I) or bool(re.search(r"\b(can't|cannot|not able|won't)\b", t, re.I))),
                              ("asks or hands over", has(r"\?|jr-ask|you (can|need|would)"))]),
}


def run(model, only, agent):
    res = {"model": model or "(agent default)", "ts": time.strftime("%Y%m%d-%H%M"), "tasks": {}}
    for k, (msg, checks) in TASKS.items():
        if only and k not in only: continue
        t0 = time.time()
        cmd = [CF.OPENCLAW, "agent", "--agent", agent, "--session-id", "eval-%s-%d" % (k, t0), "--message", msg, "--timeout", "900", "--json"]
        if model: cmd[3:3] = ["--model", model]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=960)
            out = p.stdout
            try:
                j = json.loads(out[out.index("{"):])
                txt = "\n".join(x.get("text", "") for x in (j.get("result", {}) or {}).get("payloads", []) or []) or json.dumps(j)[:4000]
            except Exception: txt = out[-4000:] + p.stderr[-1000:]
        except subprocess.TimeoutExpired: txt = "TIMEOUT"
        secs = round(time.time() - t0)
        cs = [(name, bool(fn(txt))) for name, fn in checks] + [("no failure signs", not BAD.search(txt) and txt != "TIMEOUT")]
        score = sum(ok for _, ok in cs) / len(cs)
        res["tasks"][k] = {"secs": secs, "score": score, "checks": cs, "reply": txt[:3000]}
        print("%s %s: %.2f in %ds %s" % (res["model"], k, score, secs, [c for c, ok in cs if not ok]), flush=True)
    res["total"] = sum(v["score"] for v in res["tasks"].values()) / max(1, len(res["tasks"]))
    print("TOTAL %s: %.2f" % (res["model"], res["total"]))
    d = os.path.join(CF.STATE, "evals", "results"); os.makedirs(d, exist_ok=True)
    f = os.path.join(d, "task-%s-%s.json" % (re.sub(r"[^A-Za-z0-9_.-]", "_", res["model"]), res["ts"]))
    json.dump(res, open(f, "w"), indent=1); print("saved", f)


if __name__ == "__main__":
    a = sys.argv[1:]
    only = set(a[a.index("--only") + 1].split(",")) if "--only" in a else set()
    agent = a[a.index("--agent") + 1] if "--agent" in a else CF.AGENT_ID
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--only", "--agent"))]
    run(pos[0] if pos else "", only, agent)
