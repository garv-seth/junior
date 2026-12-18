# jr-guard

An OpenClaw `before_tool_call` / `after_tool_call` plugin that enforces Junior's safety policy outside the model.
All settings come from the `guard` section of Junior's `config.json` (see `config.example.json`).

## Install

1. `./install.sh --install-guard` copies `jr-guard.ts` to `~/.openclaw/policies/jr-guard.ts` (an existing copy is backed up).
2. Add that path to OpenClaw's `plugins.load.paths` (TODO: document the exact `openclaw config` command for your version).
3. `openclaw plugins reload jr-guard`. **Editing the file or config.json does nothing until you reload.**
4. Check `~/.junior/guard.log`: the first line after a reload is `{"ev":"loaded", ...}` with your workspace and exec allowlist.

The plugin reads config from `$JUNIOR_CONFIG`, else `$JUNIOR_HOME/config.json`, else `~/.junior/config.json`. If the
OpenClaw gateway does not inherit your shell environment, use the default location.

## Adding a command for the agent

A new command needs THREE things, or it will be blocked or hang:

1. Its name in `guard.exec_allow` (config.json). The guard checks the bare command name (`argv[0]`), which must not
   contain a slash.
2. Its **real path** in OpenClaw's own exec allowlist. OpenClaw matches the resolved realpath, not a symlink, so allow
   `readlink -f ~/.junior/bin/<cmd>` (install.sh writes real wrapper files there for this reason).
3. `openclaw plugins reload jr-guard`.

Then add a row for it to the FAST PATHS table in `AGENTS.md`.

## The realpath requirement

Never compare raw path strings. `AGENTS.md` (relative), `./memory/../AGENTS.md`, `//Users/...`, `~/...` and a symlink
inside the workspace that points elsewhere all name files a string check would miss. The guard resolves every path
against the workspace, walks up to the nearest existing directory, takes its `realpath`, and only then checks it:

- writes (`write`, `edit`, every file named in an `apply_patch` body): must be inside the workspace, not protected
  (`AGENTS.md`, `playbooks/`, `.git/`, `memory/autonomy-rules.md`, `skills/`, `.openclaw/`, `.agent(s)/`, plus
  `guard.write_block_extra` regexes on the workspace-relative path), and not through a symlink;
- reads (`read`, `ls`, `glob`, `grep`, `find`): every path-like parameter (`path`, `file_path`, `dir`, `cwd`, `paths[]`)
  inside the workspace or `guard.read_allow_extra`; `pattern` / `glob` / `include` / `exclude` (except grep's regex
  `pattern`) may not be absolute, start with `~` or contain `..`; secrets are never readable
  (`.ssh`, keychains, OpenClaw credentials, `rclone.conf`, `app-token`, `*.pem`, `.env`, Junior's `config.json`, ...);
- exec arguments: every piece of an argument (split on `=`, so `--out=/x` counts) that contains `/` or starts with `~`
  must resolve inside the workspace (`http(s)://` links excepted); `~user` paths and `..` segments are refused.

**Case-insensitivity.** macOS APFS is case-insensitive by default, so `agents.md` opens `AGENTS.md`. The guard uses
`fs.realpathSync.native` (on-disk casing) and compares paths lowercased; every protected-path regex (including
`guard.write_block_extra`) is compiled with the `i` flag.

## Tests

    node --experimental-strip-types --no-warnings guard/tests/guard-test.mts

Runs the policy against a throwaway workspace (Node 22.6+, no OpenClaw needed).

## Policy

| Area | Rule |
|---|---|
| Agents | Every agent except `guard.ignore_agents` gets this policy (new or sub-agents are not silently unguarded) |
| Tools | `guard.tools_allow` + `guard.mcp_allow`; anything else is blocked |
| Shell | `argv[0]` in `guard.exec_allow`; no `; & \| \` $ < > ( ) { } \\` or newlines, no `..` segments, no `file:` URLs; `jr-office fetch` takes https only; exec params other than `guard.exec_params_allow` (default `command`, `workdir`, `cwd`, `timeout`) are blocked, including any non-empty `env` and host / elevated overrides; `workdir` must be inside the workspace. TODO verify OpenClaw's exec param names. The command wrappers run `python -I` so `PYTHON*` variables and the working directory cannot inject modules |
| Tampering | `dispatch_action` config / approvals / plugins / gateway / cron actions and permission searches are blocked |
| Browser | Off while the user holds take-control; after a CAPTCHA / login / OTP / payment / ID / injection page is seen, interacting is blocked until the next navigation; typing passwords is always blocked |
| Pause | With the PAUSE file present only reads are allowed |
| Circuit breaker | After `guard.max_blocks` (default 8) blocks a run is halted |

Block messages tell the model not to investigate or look for a workaround; suggesting how to change permissions sends
small models into loops.

Not in v0.1: the developer-agent sandbox and the job-application caps of the original private build. They will come
back as part of their packs.
