#!/bin/bash
# Junior installer (macOS, Apple silicon). Safe to re-run: it never overwrites your config, token, keys or AGENTS.md.
#
#   ./install.sh                     set up Junior for this user (venv, config, token, push keys, workspace, command wrappers)
#   ./install.sh --dry-run           print every step, change nothing
#   ./install.sh --install-service   also write + load the launchd agent so the app server starts at login
#   ./install.sh --install-guard     also copy guard/jr-guard.ts into ~/.openclaw/policies/ (backs up an existing copy)
#   ./install.sh --yes               non-interactive: owner name "You", and NO model download (pull it yourself)
#
# It never touches Tailscale Funnel, never publishes anything, and never downloads the model without asking.
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
JUNIOR_HOME="${JUNIOR_HOME:-$HOME/.junior}"
VENV="$REPO/.venv"
LABEL="local.junior.app"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
MODEL_DEFAULT="qwen4:35b-a3b"   # public Ollama tag; needs Ollama 0.40.22 or newer
OLLAMA_MIN="0.40.22"
PORT=18791
DRY=0; SERVICE=0; GUARD=0; YES=0; SKIP_ARCH=0
for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    --install-service) SERVICE=1 ;;
    --install-guard) GUARD=1 ;;
    --yes|-y) YES=1 ;;
    --skip-arch-check) SKIP_ARCH=1 ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "unknown option: $a (see --help)"; exit 2 ;;
  esac
done

say()  { printf '\033[1m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[33m!! \033[0m %s\n' "$*"; }
run()  { if [ "$DRY" = 1 ]; then printf '   [dry-run] %s\n' "$*"; else "$@"; fi; }
have() { command -v "$1" >/dev/null 2>&1; }
ask_yn() { # ask_yn "question" -> 0 for yes. Default No. --yes answers No (downloads are always opt-in).
  [ "$YES" = 1 ] && return 1
  [ "$DRY" = 1 ] && { printf '   [dry-run] would ask: %s [y/N]\n' "$1"; return 1; }
  read -r -p "$1 [y/N] " r; [[ "$r" =~ ^[Yy]$ ]]
}

# ---------------------------------------------------------------- 1. platform
say "Checking platform"
if [ "$(uname -s)" != "Darwin" ]; then echo "Junior is macOS-only (it uses launchd, afconvert, sips, osascript)."; exit 1; fi
if [ "$(uname -m)" != "arm64" ] && [ "$SKIP_ARCH" = 0 ]; then
  echo "Junior targets Apple silicon (arm64). Re-run with --skip-arch-check to try anyway."; exit 1; fi
echo "   macOS $(sw_vers -productVersion 2>/dev/null || echo '?') on $(uname -m)"

# ---------------------------------------------------------------- 2. prerequisites (checked and explained, never auto-installed)
say "Checking prerequisites"
PY="$(command -v python3 || true)"
# Prefer a supported Homebrew Python over the Xcode CLT one (/usr/bin/python3 is often an end-of-life 3.9).
for cand in /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if [ -x "$cand" ] && "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then PY="$cand"; break; fi
done
if [ -z "$PY" ]; then echo "python3 not found. Install Python 3.9+ (Xcode command line tools or Homebrew), then re-run."; exit 1; fi
if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then echo "Python 3.9+ is required ($("$PY" -V))."; exit 1; fi
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || warn "$("$PY" -V) works, but it is end-of-life; Python 3.10+ (e.g. brew install python) is recommended."
echo "   python: $("$PY" -V 2>&1) at $PY"
have brew && echo "   Homebrew: found (optional)" || echo "   Homebrew: not found (optional; makes installing the tools below easier: https://brew.sh)"
MISSING=0
if have ollama; then
  OV="$(ollama --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | tail -1)"
  echo "   Ollama: ${OV:-unknown}"
  if [ -n "$OV" ] && [ "$(printf '%s\n%s\n' "$OLLAMA_MIN" "$OV" | sort -V | head -1)" != "$OLLAMA_MIN" ]; then
    warn "Ollama $OV is too old for $MODEL_DEFAULT. Update to $OLLAMA_MIN or newer (Ollama menu > Check for updates, or brew upgrade ollama)."; MISSING=1
  fi
else warn "Ollama not found. Install it from https://ollama.com (or brew install ollama). It runs the local model."; MISSING=1; fi
if have openclaw; then echo "   OpenClaw: $(openclaw --version 2>/dev/null | head -1)"; else warn "OpenClaw CLI not found. Junior's agent runtime; it needs Node.js. See the OpenClaw docs (https://docs.openclaw.ai)."; MISSING=1; fi
if have tailscale; then echo "   Tailscale: found"; else warn "Tailscale not found. Install it from https://tailscale.com/download to reach Junior from your phone (tailnet only)."; MISSING=1; fi
have rclone && echo "   rclone: found (optional, Drive connector)" || echo "   rclone: not found (optional, only for the OneDrive / Google Drive connector)"
CHROME=""
for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "/Applications/Chromium.app/Contents/MacOS/Chromium"; do [ -x "$c" ] && CHROME="$c" && break; done
[ -n "$CHROME" ] && echo "   Chrome/Chromium: found (PDF/PNG export)" || echo "   Chrome/Chromium: not found (optional; PDF/PNG export and thumbnails stay off without it)"
[ "$MISSING" = 1 ] && warn "Some prerequisites are missing. Junior installs anyway; it will not run until they are present."

# ---------------------------------------------------------------- 3. venv + Python deps
say "Python environment ($VENV)"
[ "$DRY" = 1 ] && echo "   note: this step needs network access; pip downloads the packages in requirements.txt from PyPI (built with $("$PY" -V 2>&1))"
if [ ! -x "$VENV/bin/python" ]; then run "$PY" -m venv "$VENV"; fi
run "$VENV/bin/python" -m pip install --quiet --upgrade pip
run "$VENV/bin/python" -m pip install --quiet -r "$REPO/requirements.txt"

# ---------------------------------------------------------------- 4. JUNIOR_HOME, config.json
say "Junior home ($JUNIOR_HOME)"
run mkdir -p "$JUNIOR_HOME/bin" "$JUNIOR_HOME/logs" "$JUNIOR_HOME/workspace/memory"
run chmod 700 "$JUNIOR_HOME"
CONF="$JUNIOR_HOME/config.json"
if [ -f "$CONF" ]; then
  echo "   config.json exists, leaving it alone"
else
  OWNER="You"
  if [ "$YES" = 0 ] && [ "$DRY" = 0 ]; then read -r -p "   Your first name (shown in the app; Enter for 'You'): " OWNER; OWNER="${OWNER:-You}"; fi
  if [ "$DRY" = 1 ]; then echo "   [dry-run] would write $CONF from config.example.json (owner name prompt)"; else
    OWNER="$OWNER" JH="$JUNIOR_HOME" CHROME="$CHROME" "$PY" - "$REPO/config.example.json" "$CONF" <<'PYEOF'
import json, os, sys
c = json.load(open(sys.argv[1])); c.pop("_comment", None)
c["owner"]["name"] = os.environ["OWNER"].strip()[:40] or "You"
jh = os.environ["JH"]; c["paths"]["state_dir"] = jh; c["paths"]["workspace"] = os.path.join(jh, "workspace")
if os.environ.get("CHROME"): c["chrome"]["path"] = os.environ["CHROME"]
fd = os.open(sys.argv[2], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f: json.dump(c, f, indent=2); f.write("\n")
PYEOF
    echo "   wrote $CONF (edit it any time; it is never committed)"
  fi
fi

# ---------------------------------------------------------------- 5. app token (0600) and VAPID keys
say "Secrets"
TOKEN_FILE="$JUNIOR_HOME/app-token"
if [ -f "$TOKEN_FILE" ]; then echo "   app token exists"; else
  if [ "$DRY" = 1 ]; then echo "   [dry-run] would create $TOKEN_FILE (32 random bytes, mode 600)"; else
    ( umask 077; "$PY" -c 'import secrets; print(secrets.token_urlsafe(32))' > "$TOKEN_FILE" ); chmod 600 "$TOKEN_FILE"; echo "   created $TOKEN_FILE (mode 600)"; fi
fi
if [ -f "$JUNIOR_HOME/vapid_private.pem" ]; then echo "   push keys exist"; else
  if [ "$DRY" = 1 ]; then echo "   [dry-run] would generate a VAPID keypair for Web Push in $JUNIOR_HOME"; else
    ( umask 077; "$VENV/bin/python" - "$JUNIOR_HOME" <<'PYEOF'
import base64, os, sys
from py_vapid import Vapid01
from cryptography.hazmat.primitives import serialization
d = sys.argv[1]; v = Vapid01(); v.generate_keys()
v.save_key(os.path.join(d, "vapid_private.pem")); os.chmod(os.path.join(d, "vapid_private.pem"), 0o600)
raw = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
open(os.path.join(d, "vapid_pub_b64"), "w").write(base64.urlsafe_b64encode(raw).decode().rstrip("=") + "\n")
PYEOF
    ); echo "   generated VAPID keys (private key mode 600)"; fi
fi

# ---------------------------------------------------------------- 6. workspace AGENTS.md + command wrappers
say "Agent workspace"
WS="$JUNIOR_HOME/workspace"
if [ -f "$WS/AGENTS.md" ]; then echo "   $WS/AGENTS.md exists, leaving it alone"; else
  if [ "$DRY" = 1 ]; then echo "   [dry-run] would copy agent/AGENTS.template.md to $WS/AGENTS.md"; else
    NAME="$("$PY" -c 'import json,sys; print(json.load(open(sys.argv[1]))["owner"]["name"])' "$CONF" 2>/dev/null || echo You)"
    NAME="$NAME" "$PY" -c 'import os,sys; s=open(sys.argv[1]).read().replace("{{OWNER}}", os.environ["NAME"] if os.environ["NAME"]!="You" else "the user"); open(sys.argv[2],"w").write(s)' "$REPO/agent/AGENTS.template.md" "$WS/AGENTS.md"
    echo "   wrote $WS/AGENTS.md from the template: fill in your FAST PATHS"; fi
fi
for cmd in brief jr-ask jr-suggest jr-office jr-drive; do
  src="$REPO/app/$cmd"; [ "$cmd" = brief ] && src="$REPO/app/brief.py"
  if [ "$DRY" = 1 ]; then echo "   [dry-run] would write wrapper $JUNIOR_HOME/bin/$cmd"; continue; fi
  printf '#!/bin/sh\n# Junior command wrapper (generated by install.sh)\nexport JUNIOR_HOME="%s"\nexec "%s/bin/python" -I "%s" "$@"\n' "$JUNIOR_HOME" "$VENV" "$src" > "$JUNIOR_HOME/bin/$cmd"
  chmod 755 "$JUNIOR_HOME/bin/$cmd"
done
# python -I (isolated): PYTHON* env vars, user site-packages and the current directory cannot inject modules.
echo "   command wrappers in $JUNIOR_HOME/bin (these real paths are what OpenClaw's exec allowlist must list)"

# ---------------------------------------------------------------- 7. guard plugin
say "jr-guard plugin"
if [ "$GUARD" = 1 ]; then
  DEST="$HOME/.openclaw/policies/jr-guard.ts"
  run mkdir -p "$HOME/.openclaw/policies"
  [ -f "$DEST" ] && run cp "$DEST" "$DEST.bak-$(date +%Y%m%d%H%M%S)"
  run cp "$REPO/guard/jr-guard.ts" "$DEST"
  [ "$DRY" = 1 ] || echo "   copied to $DEST"
else
  echo "   not installed (re-run with --install-guard). See guard/README.md."
fi

# ---------------------------------------------------------------- 8. model (explicit opt-in)
say "Model"
if have ollama && ollama list 2>/dev/null | awk '{print $1}' | grep -qx "$MODEL_DEFAULT"; then
  echo "   $MODEL_DEFAULT already pulled"
elif have ollama; then
  if ask_yn "   Download the default model $MODEL_DEFAULT with ollama now? (large download, tens of GB)"; then run ollama pull "$MODEL_DEFAULT"
  else echo "   skipped. Later: ollama pull $MODEL_DEFAULT"; fi
else
  echo "   install Ollama first, then: ollama pull $MODEL_DEFAULT"
fi

# ---------------------------------------------------------------- 9. launchd service (explicit opt-in)
say "Background service"
if [ "$SERVICE" = 1 ]; then
  if [ "$DRY" = 1 ]; then echo "   [dry-run] would write $PLIST and load it with launchctl"; else
    mkdir -p "$HOME/Library/LaunchAgents"
    sed -e "s#{{LABEL}}#$LABEL#g" -e "s#{{VENV}}#$VENV#g" -e "s#{{REPO}}#$REPO#g" -e "s#{{JUNIOR_HOME}}#$JUNIOR_HOME#g" \
      "$REPO/launchd/junior.app.plist.template" > "$PLIST"
    plutil -lint "$PLIST" >/dev/null
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$PLIST"
    echo "   loaded $LABEL (logs: $JUNIOR_HOME/logs/app.log)"
  fi
else
  echo "   would write: $PLIST (runs $VENV/bin/python $REPO/app/server.py at login)"
  echo "   not written. Re-run with --install-service, or start it by hand:"
  echo "     JUNIOR_HOME=$JUNIOR_HOME $VENV/bin/python $REPO/app/server.py"
fi

if [ -f "$CONF" ]; then
  CPORT="$("$PY" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("server",{}).get("port",""))' "$CONF" 2>/dev/null || true)"
  [ -n "$CPORT" ] && PORT="$CPORT"
fi

# ---------------------------------------------------------------- 10. what is left for you
say "Next steps (manual, on purpose)"
cat <<EOF
   1. Create the agent in OpenClaw with the workspace above (check the flags with: openclaw agents add --help):
        openclaw agents add junior --workspace "$WS"
      and set its model to ollama/$MODEL_DEFAULT (OpenClaw's id for an Ollama model is ollama/<tag>).
   2. Allow Junior's commands in OpenClaw's exec allowlist BY REAL PATH (it matches realpath, not symlinks):
        $JUNIOR_HOME/bin/{brief,jr-ask,jr-suggest,jr-office,jr-drive}
      and put $JUNIOR_HOME/bin on the agent's PATH.
   3. Load the guard: add ~/.openclaw/policies/jr-guard.ts to OpenClaw's plugins.load.paths, then run
        openclaw plugins reload jr-guard
      (see guard/README.md; editing the file alone does nothing until you reload).
   4. Expose the app to your tailnet only (never use 'tailscale funnel'):
        tailscale serve --bg $PORT
EOF
if [ -f "$TOKEN_FILE" ] && have tailscale; then
  HOSTN="$(tailscale status --json 2>/dev/null | "$PY" -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))' 2>/dev/null || true)"
  [ -n "$HOSTN" ] && echo "   5. On your phone (on the tailnet), open once, then Add to Home Screen. Treat this link like a password:" \
    && echo "        https://$HOSTN/?t=$(cat "$TOKEN_FILE")"
else
  echo "   5. On your phone open https://<your-mac>.<tailnet>.ts.net/?t=<contents of $TOKEN_FILE> once, then Add to Home Screen."
fi
say "Done"; [ "$DRY" = 1 ] && echo "   (dry run: nothing was changed)"
exit 0
