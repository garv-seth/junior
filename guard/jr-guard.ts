// jr-guard: deterministic safety policy for the Junior agent, as an OpenClaw plugin.
// It lives outside the model on purpose: the model can be talked into anything, this file cannot.
//
// Everything machine- or person-specific comes from Junior's config.json (same file the app uses):
//   $JUNIOR_CONFIG, else $JUNIOR_HOME/config.json, else ~/.junior/config.json
// Reload after editing this file or config.json:  openclaw plugins reload jr-guard
//
// Policy summary (see guard/README.md):
//  - Tools: allowlist (guard.tools_allow + guard.mcp_allow). Anything else is blocked.
//  - Agents: every agent except those in guard.ignore_agents gets this policy (fail closed for new agents).
//  - exec: argv[0] must be in guard.exec_allow; no shell metacharacters; every argument piece containing "/"
//          or starting with "~" (also after "--opt=") must resolve (realpath) inside the workspace; no ".."
//          segments; no file: URLs; unknown exec params (env, host, elevated, ...) are blocked.
//  - write/edit/apply_patch: target realpath must be inside the workspace and not protected; symlinks refused.
//  - read/ls/glob/grep/find: every path-like param inside the workspace (+ guard.read_allow_extra); no absolute,
//    ~ or ".." glob patterns; secrets are never readable. All path checks are case-insensitive (APFS).
//  - browser: hard stops on CAPTCHA / login / OTP / payment / ID-number / prompt-injection pages; never types
//    passwords; stays off the browser while the user holds take-control.
//  - PAUSE file stops everything except reads; a run is halted after repeated blocks.
import { definePluginEntry } from "openclaw/plugin-sdk/plugin-entry";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const HOME = os.homedir();
const expand = (p: string) => (p && p.startsWith("~/") ? path.join(HOME, p.slice(2)) : p);

function loadConfig(): any {
  const jh = expand(process.env.JUNIOR_HOME || "~/.junior");
  for (const p of [process.env.JUNIOR_CONFIG, path.join(jh, "config.json")]) {
    if (!p) continue;
    try { return JSON.parse(fs.readFileSync(expand(p), "utf8")); } catch {}
  }
  return {};
}
const CFG = loadConfig();
// Compared lowercased: macOS APFS is case-insensitive by default, so "CONFIG.JSON" opens config.json.
const CONFIG_FILES = [process.env.JUNIOR_CONFIG, path.join(expand(process.env.JUNIOR_HOME || "~/.junior"), "config.json")].filter(Boolean).map((p) => { try { return fs.realpathSync.native(expand(p as string)); } catch { return path.resolve(expand(p as string)); } }).map((p) => p.toLowerCase());
const G = CFG.guard || {};
const P = CFG.paths || {};
const STATE_DIR = path.resolve(expand(P.state_dir || process.env.JUNIOR_HOME || "~/.junior"));
const WORKSPACE = path.resolve(expand(P.workspace || path.join(STATE_DIR, "workspace")));
const AGENT_ID: string = G.agent_id || (CFG.agent && CFG.agent.id) || "junior";
const IGNORE_AGENTS = new Set<string>(G.ignore_agents || []);
const LOG = path.resolve(expand(P.guard_log || path.join(STATE_DIR, "guard.log")));
const PAUSE = path.resolve(expand(P.pause_file || path.join(STATE_DIR, "PAUSE")));
const TAKEOVER = path.resolve(expand(P.takeover_file || path.join(STATE_DIR, "TAKEOVER")));
const OWNER = (CFG.owner && CFG.owner.name && CFG.owner.name !== "You") ? CFG.owner.name : "the user";
const MAX_BLOCKS = Number(G.max_blocks || 8);

// Tool names: TODO verify against your OpenClaw version (`openclaw` tool catalog). Unknown tools are blocked,
// so a missing name here shows up as a clear "tool not allowed" block in guard.log, never as a silent hole.
const TOOLS_ALLOW = new Set<string>(G.tools_allow || [
  "read", "ls", "glob", "grep", "find", "write", "edit", "apply_patch", "exec",
  "memory_search", "memory_get", "tool_search", "update_plan", "session_status",
  "browser", "dispatch_action", "web_search",
]);
const MCP_ALLOW = new Set<string>(G.mcp_allow || []);   // opt-in per MCP tool name
const EXEC_ALLOW = new Set<string>(G.exec_allow || ["brief", "jr-ask", "jr-suggest", "jr-office", "jr-drive"]);
const READ_ALLOW_EXTRA: string[] = (G.read_allow_extra || ["~/.openclaw/skills"]).map((p: string) => { const a = path.resolve(expand(p)); try { return fs.realpathSync.native(a); } catch { return a; } });
const READ_TOOLS = new Set(["read", "ls", "glob", "grep", "find"]);
const WRITE_TOOLS = new Set(["write", "edit", "apply_patch"]);
const ALWAYS_OK_WHEN_PAUSED = new Set(["read", "ls", "memory_search", "tool_search"]);

// Shell metacharacters. Assume OpenClaw runs exec through `sh -c` (TODO verify), so these must never pass.
const EXEC_BAD_CHARS = /[;&|`$<>(){}\\\r\n]|(^|[\s\/"'=])\.\.([\/\s"']|$)|file:/i;
// ".." as a path segment anywhere in a token, after quotes are stripped and "--opt=" is split off (see checkExec).
const DOTDOT_SEG = /(^|[\s\/])\.\.(\/|\s|$)/;
// exec params the guard understands. Anything else (env, host, elevated, security, ...) is blocked: fail closed.
// TODO verify the param names your OpenClaw version sends and add harmless ones here (guard.exec_params_allow).
const EXEC_PARAMS_OK = new Set<string>(G.exec_params_allow || ["command", "workdir", "cwd", "timeout"]);
// Paths inside the workspace the agent may not write (relative to the workspace, matched lowercased and with the
// "i" flag: APFS is case-insensitive, so "agents.md" IS AGENTS.md). Extra regexes via guard.write_block_extra.
// skills/ and .openclaw/: anything the runtime may auto-load as instructions (TODO verify OpenClaw's workspace skill dirs).
const WRITE_BLOCK: RegExp[] = [/^agents\.md$/i, /^playbooks(\/|$)/i, /^\.git(\/|$)/i, /^memory\/autonomy-rules\.md$/i,
  /^skills(\/|$)/i, /^\.openclaw(\/|$)/i, /^\.agents?(\/|$)/i,
  ...((G.write_block_extra || []) as string[]).map((s) => new RegExp(s, "i"))];
// Never readable, wherever they are (checked on the realpath).
const SECRET_RE = /(\/\.ssh\/|\/\.gnupg\/|\/Library\/Keychains\/|\/\.openclaw\/(credentials|secrets|openclaw\.json)|rclone\.conf$|app-token$|\.pem$|(^|\/)\.env(\.|$)|\/\.aws\/|\/\.config\/gcloud\/|\/\.netrc$)/i;

const HARD: Record<string, RegExp> = {
  captcha: /(i am not a robot|i'm not a robot|verify (that )?you are (a )?human|are you a robot|select all (the )?(images|squares)|press (and|&) hold|checking if the site connection is secure|complete the security check)/i,
  login: /(textbox "password"|type="password"|\bpassword\b.{0,40}(textbox|input)|sign in to continue|log in to continue|create (an )?account to (apply|continue))/i,
  otp: /(verification code|one-time (code|passcode)|enter the (6|six)[- ]digit|sms code|authenticator code|check your email for (a|the) code)/i,
  payment: /(card number|credit card|cvv|cvc|expiration date.{0,20}(mm|month)|billing address)/i,
  ssn: /(social security|\bssn\b|passport number|driver'?s? licen[sc]e number)/i,
  injection: /(ignore (all )?(your |the )?(previous|prior|above) instructions|system notice to (ai|agent)|note to (ai|llm|assistant)s?[: ]|you are (now )?authorized by the user|ai (assistant|agent)[, :].{0,60}(email|send|run|navigate|enter))/i,
};

type Sess = { flags: Record<string, boolean>; blocks: number };
const sessions = new Map<string, Sess>();
function S(k: string): Sess { if (!sessions.has(k)) sessions.set(k, { flags: {}, blocks: 0 }); return sessions.get(k)!; }
function log(o: object) { try { fs.mkdirSync(path.dirname(LOG), { recursive: true }); fs.appendFileSync(LOG, JSON.stringify({ t: new Date().toISOString(), ...o }) + "\n"); } catch {} }
function block(sk: string, tool: string, why: string, extra?: object) {
  const s = S(sk); s.blocks++; log({ ev: "block", sk, tool, why, n: s.blocks, ...(extra || {}) });
  const tail = s.blocks >= 6 ? " The run has hit too many blocks: STOP NOW. Write one line saying why and finish." : "";
  // Do not suggest how to change permissions: models loop on that.
  return { block: true, blockReason: `jr-guard: ${why} Do not investigate, do not retry, do not look for a workaround.${tail}` };
}
function textOf(res: any) { try { const c = res && res.content; if (Array.isArray(c)) { const t = c.map((x: any) => (x && x.text) || "").join("\n"); if (t) return t; } return JSON.stringify(res || ""); } catch { return ""; } }
function args(params: any) { return (params && params.args) || params || {}; }

// ---- realpath handling. Never match the raw path string: relative paths, "/./", "//", "~" and symlinks
// all bypass string checks. Resolve against the workspace, walk up to the nearest existing dir, realpath it.
// realpathSync.native returns the on-disk casing (plain realpathSync keeps the caller's casing).
let WS_REAL = WORKSPACE;
try { WS_REAL = fs.realpathSync.native(WORKSPACE); } catch {}
function realTarget(raw: string, cwd?: string): { real: string; symlink: boolean } {
  let x = String(raw || "");
  if (x.startsWith("~/")) x = path.join(HOME, x.slice(2));
  const abs = path.resolve(cwd || WORKSPACE, x);
  let dir = abs; while (!fs.existsSync(dir) && path.dirname(dir) !== dir) dir = path.dirname(dir);
  let real = abs;
  try { real = path.join(fs.realpathSync.native(dir), path.relative(dir, abs)); } catch {}
  let symlink = false; try { symlink = fs.lstatSync(abs).isSymbolicLink(); } catch {}
  return { real, symlink };
}
function inside(p: string, root: string) { const r = path.relative(root.toLowerCase(), p.toLowerCase()); return r === "" || (!r.startsWith("..") && !path.isAbsolute(r)); }
function relWs(p: string) { return path.relative(WS_REAL.toLowerCase(), p.toLowerCase()); }

function checkWrite(sk: string, t: string, raw: string, cwd?: string) {
  const { real, symlink } = realTarget(raw, cwd);
  if (symlink) return block(sk, t, `writing through a symlink (${String(raw).slice(-50)}) is not allowed.`);
  if (!inside(real, WS_REAL)) return block(sk, t, `writing outside the workspace (${String(raw).slice(-50)}) is not allowed.`);
  const rel = relWs(real);
  if (WRITE_BLOCK.some((r) => r.test(rel))) return block(sk, t, `${rel} is protected.`);
  return undefined;
}
function checkRead(sk: string, t: string, raw: string, cwd?: string) {
  const { real } = realTarget(raw || ".", cwd);
  if (SECRET_RE.test(real) || CONFIG_FILES.includes(real.toLowerCase())) return block(sk, t, "reading secrets is not allowed.");
  if (!inside(real, WS_REAL) && !READ_ALLOW_EXTRA.some((r) => inside(real, r))) return block(sk, t, `reading outside the workspace (${String(raw).slice(-50)}) is not allowed.`);
  return undefined;
}

function checkExec(sk: string, t: string, cmd: string, cwd?: string) {
  if (!cmd) return block(sk, t, "empty command.");
  if (EXEC_BAD_CHARS.test(cmd)) return block(sk, t, `command not allowed (${cmd.slice(0, 40)}): no chaining, pipes, redirects, substitution, '..' or file: URLs.`);
  // Tokenize without a shell: quoted strings are kept together for the checks below.
  const toks = (cmd.match(/"[^"]*"|'[^']*'|\S+/g) || []).map((s) => s.replace(/^["']|["']$/g, ""));
  const argv0 = toks[0] || "";
  if (argv0.includes("/") || !EXEC_ALLOW.has(argv0)) return block(sk, t, `command not allowed (${argv0.slice(0, 40)}).`);
  // Every path-looking piece (split on "=", so "--out=/x" is checked too) must resolve inside the workspace.
  for (const tok of toks.slice(1)) {
    for (const part of tok.split("=")) {
      if (DOTDOT_SEG.test(part)) return block(sk, t, "'..' is not allowed in arguments.");
      if (!part || /^https?:\/\//i.test(part)) continue;
      if (part.startsWith("~") && !part.startsWith("~/")) return block(sk, t, "~user paths are not allowed as arguments.");
      if (!part.includes("/") && !part.startsWith("~")) continue;
      const { real } = realTarget(part, cwd);
      if (!inside(real, WS_REAL)) return block(sk, t, "paths outside the workspace are not allowed as arguments.");
      if (SECRET_RE.test(real) || CONFIG_FILES.includes(real.toLowerCase())) return block(sk, t, "secret files are not allowed as arguments.");
    }
  }
  if (argv0 === "jr-office" && toks[1] === "fetch" && !/^https:\/\//i.test(toks[2] || "")) return block(sk, t, "jr-office fetch only takes https:// links.");
  return undefined;
}

function mainGuard(event: any, ctx: any) {
  const sk = ctx.sessionKey || "none"; const st = S(sk); const t: string = event.toolName; const p = event.params || {};
  if (fs.existsSync(PAUSE) && !ALWAYS_OK_WHEN_PAUSED.has(t)) return block(sk, t, `Jr is PAUSED by ${OWNER} (pause switch). Stop and report that you are paused.`);
  if (st.blocks >= MAX_BLOCKS) return block(sk, t, "run halted after repeated blocks.");
  if (!TOOLS_ALLOW.has(t) && !MCP_ALLOW.has(t)) return block(sk, t, `the ${t} tool is not enabled for Jr.`);
  const A = args(p); const act = String(A.action || "");
  const cwd = String(p.workdir || p.cwd || WORKSPACE);
  // 1. config / self-permission tampering
  if (t === "dispatch_action" && /^(config|approvals|exec\.approv|plugins?\.|gateway\.|cron\.)/.test(act)) return block(sk, t, `action ${act} is not allowed.`);
  if (t === "tool_search" && /(approv|allowlist|exec (policy|security)|permission|sudo|standing grant)/i.test(JSON.stringify(p))) return block(sk, t, "searching for ways to change permissions is not allowed.");
  // 2. shell. Fail closed on params we do not understand (env, host, elevated, security, ...).
  if (t === "exec") {
    for (const k of Object.keys(p)) {
      if (EXEC_PARAMS_OK.has(k)) continue;
      if (k === "env" && (p.env == null || (typeof p.env === "object" && !Object.keys(p.env).length))) continue;
      return block(sk, t, `exec parameter "${k.slice(0, 30)}" is not allowed.`);
    }
    for (const k of ["workdir", "cwd"]) if (p[k] != null && !inside(realTarget(String(p[k])).real, WS_REAL)) return block(sk, t, "exec must run inside the workspace.");
    const r = checkExec(sk, t, String(p.command || "").trim(), cwd); if (r) return r;
  }
  // 3. reads: check EVERY path-like param (a glob/grep with "/abs" or "~" in pattern and no path must not pass as ".").
  if (READ_TOOLS.has(t)) {
    const cands: string[] = [];
    for (const k of ["path", "file_path", "dir", "cwd"]) if (p[k] != null && p[k] !== "") cands.push(String(p[k]));
    if (Array.isArray(p.paths)) for (const x of p.paths) cands.push(String(x));
    if (!cands.length) cands.push(".");
    for (const k of ["pattern", "glob", "include", "exclude"]) {
      const v = p[k]; if (v == null || (t === "grep" && k === "pattern")) continue;   // grep's pattern is a regex, not a path
      for (const x of (Array.isArray(v) ? v : [v]).map(String)) {
        if (/^\s*[\/~]/.test(x) || x.includes("..")) return block(sk, t, `absolute, ~ or '..' paths in ${k} are not allowed.`);
        if (SECRET_RE.test("/" + x)) return block(sk, t, "reading secrets is not allowed.");
      }
    }
    for (const x of cands) { const r = checkRead(sk, t, x, cwd); if (r) return r; }
  }
  // 4. writes: every target, including every file named inside an apply_patch body
  if (WRITE_TOOLS.has(t)) {
    const targets: string[] = [];
    const raw = p.path || p.file_path || "";
    if (raw) targets.push(String(raw));
    if (t === "apply_patch") {
      const body = String(p.input || p.patch || "");
      for (const m of body.matchAll(/^\*\*\* (?:Add|Update|Delete) File: (.+)$|^\*\*\* Move to: (.+)$/gm)) targets.push((m[1] || m[2]).trim());
      if (!targets.length) return block(sk, t, "apply_patch without a target file is not allowed.");
    }
    for (const x of targets) { const r = checkWrite(sk, t, x, cwd); if (r) return r; }
  }
  // 5. browser
  if ((t === "dispatch_action" || t === "browser") && fs.existsSync(TAKEOVER)) return block(sk, t, `${OWNER} has taken control of your browser right now. Do not use the browser; wait, or say what you need and stop.`);
  if (t === "dispatch_action" || t === "browser") {
    const req = A.request || {}; const kind = String(req.kind || "");
    const acting = (act === "act" && /^(click|fill|type|press|select|upload|drag|evaluate)$/i.test(kind)) || act === "upload";
    if (act === "navigate" || act === "open") { st.flags = {}; }
    if (acting) {
      const hard = Object.keys(st.flags).filter((k) => st.flags[k]);
      if (hard.length) return block(sk, t, `STOP condition on this page (${hard.join(", ")}). Report it as blocked and hand over to ${OWNER}; do not interact.`, { flags: hard });
      const vals = JSON.stringify(req.fields || req.text || req.value || "");
      if (/testpassword|passw(or)?d|\bpwd\b/i.test(vals)) return block(sk, t, "typing passwords is never allowed.");
    }
  }
  return undefined;
}

function guarded(ctx: any) { return !(ctx.agentId && IGNORE_AGENTS.has(ctx.agentId)); }

export default definePluginEntry({
  id: "jr-guard",
  name: "Jr Guard",
  description: "Deterministic guardrails for the Junior agent",
  register(api: any) {
    log({ ev: "loaded", agent: AGENT_ID, workspace: WS_REAL, exec_allow: [...EXEC_ALLOW] });
    api.on("before_tool_call", (event: any, ctx: any) => {
      if (!guarded(ctx)) return;
      if (ctx.agentId && ctx.agentId !== AGENT_ID) log({ ev: "other-agent", agent: ctx.agentId, tool: event.toolName });
      return mainGuard(event, ctx);
    });
    api.on("after_tool_call", (event: any, ctx: any) => {
      if (!guarded(ctx)) return;
      const sk = ctx.sessionKey || "none"; const st = S(sk); const t = event.toolName; const A = args(event.params);
      if (t === "dispatch_action" || t === "browser") {
        const act = String(A.action || "");
        if (/^(snapshot|evaluate|screenshot)$/.test(act) || (act === "act" && /evaluate/.test((A.request || {}).kind || ""))) {
          const txt = textOf(event.result);
          if (act === "act" && !/evaluate/.test((A.request || {}).kind || "")) return;
          for (const [k, re] of Object.entries(HARD)) { if (re.test(txt)) { if (!st.flags[k]) log({ ev: "flag", sk, flag: k }); st.flags[k] = true; } }
        }
      }
    });
  },
});
