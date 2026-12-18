// Regression tests for jr-guard. No OpenClaw needed: the plugin-sdk import is stubbed.
//   node --experimental-strip-types --no-warnings guard/tests/guard-test.mts      (Node 22.6+)
import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import { fileURLToPath } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url));
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "jrguard-"));
const home = path.join(tmp, "home"), jh = path.join(home, ".junior"), ws = path.join(jh, "workspace");
for (const d of [path.join(ws, "memory"), path.join(ws, ".git", "hooks"), path.join(ws, "skills"), path.join(home, ".ssh")]) fs.mkdirSync(d, { recursive: true });
fs.writeFileSync(path.join(ws, "AGENTS.md"), "x"); fs.writeFileSync(path.join(ws, "memory", "autonomy-rules.md"), "x");
fs.writeFileSync(path.join(jh, "config.json"), "{}"); fs.writeFileSync(path.join(home, ".ssh", "id"), "x");
process.env.HOME = home; process.env.JUNIOR_HOME = jh; delete process.env.JUNIOR_CONFIG;
const src = fs.readFileSync(path.join(here, "..", "jr-guard.ts"), "utf8")
  .replace(/^import \{ definePluginEntry \} from .*$/m, "const definePluginEntry = (x: any) => x;");
const mod = path.join(tmp, "guard.ts"); fs.writeFileSync(mod, src);
const G = (await import(mod)).default;
const h: any = {}; G.register({ on: (ev: string, f: any) => { h[ev] = f; } });
let n = 0;
const c = (tool: string, params: any) => { const r = h.before_tool_call({ toolName: tool, params }, { sessionKey: "s" + n++, agentId: "junior" }); return r ? "BLOCK " + r.blockReason : "ok"; };
const cases: [string, any, string][] = [
  // protected files: APFS is case-insensitive, so other casings must be blocked too
  ["write", { path: "agents.md" }, "BLOCK"], ["write", { path: "AGENTS.md" }, "BLOCK"],
  ["edit", { path: "MEMORY/autonomy-rules.md" }, "BLOCK"], ["write", { path: ".GIT/hooks/x" }, "BLOCK"],
  ["write", { path: "Skills/evil/SKILL.md" }, "BLOCK"], ["write", { path: "notes/a.md" }, "ok"],
  // reads: every path-like param is checked
  ["glob", { pattern: "~/.ssh/*" }, "BLOCK"], ["glob", { pattern: "/etc/*" }, "BLOCK"], ["glob", { pattern: "**/*.md" }, "ok"],
  ["grep", { pattern: "^/usr", path: "." }, "ok"], ["read", { path: "../config.json" }, "BLOCK"], ["read", { path: "../CONFIG.JSON" }, "BLOCK"],
  ["read", { path: "notes/a.md" }, "ok"],
  // exec: unknown params fail closed; every path-like argument piece is confined
  ["exec", { command: "jr-ask --title hi", env: { PYTHONPATH: "x" } }, "BLOCK"], ["exec", { command: "jr-ask --title hi", elevated: true }, "BLOCK"],
  ["exec", { command: "jr-ask --title hi", workdir: "/etc" }, "BLOCK"], ["exec", { command: 'jr-ask --title "Done..."' }, "ok"],
  ["exec", { command: "jr-office convert '../../x'" }, "BLOCK"], ["exec", { command: "jr-office convert --out=/etc/x" }, "BLOCK"],
  ["exec", { command: "jr-office convert docs/a.md" }, "ok"], ["exec", { command: "jr-office fetch https://example.com/a" }, "ok"],
  ["exec", { command: "jr-office convert ~root/x" }, "BLOCK"], ["exec", { command: "jr-ask --title hi" }, "ok"],
];
let bad = 0;
for (const [t, p, want] of cases) { const got = c(t, p); const ok = got.startsWith(want); if (!ok) bad++; console.log(ok ? "PASS" : "FAIL", t, JSON.stringify(p), "->", got.slice(0, 80)); }
fs.rmSync(tmp, { recursive: true, force: true });
console.log(bad ? `${bad} FAILED` : "all passed"); process.exit(bad ? 1 : 0);
