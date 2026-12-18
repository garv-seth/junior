"""Send a notification: macOS banner on the Mac + Web Push to every subscribed phone.
  push.py TITLE [BODY] [URL]       (run with the venv python: needs pywebpush)"""
import sys, json, sqlite3, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jrconfig as CF
title, body = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
url = sys.argv[3] if len(sys.argv) > 3 else "/"
# Text goes in as argv, never spliced into AppleScript source.
subprocess.run(["osascript", "-e", "on run argv", "-e", "display notification (item 1 of argv) with title (item 2 of argv)", "-e", "end run",
                body[:120], "Jr: " + title[:60]], capture_output=True)
KEY = os.path.join(CF.path("vapid_dir"), "vapid_private.pem")
DB = CF.path("app_db")
if not os.path.isfile(KEY) or not os.path.isfile(DB): sys.exit(0)   # push not set up yet
from pywebpush import webpush, WebPushException
c = sqlite3.connect(DB)
try: rows = c.execute("select endpoint, sub from push").fetchall()
except sqlite3.OperationalError: rows = []
for ep, sub in rows:
    try:
        webpush(json.loads(sub), json.dumps({"title": title, "body": body[:300], "url": url}), vapid_private_key=KEY,
                vapid_claims={"sub": str(CF.get("push.vapid_subject") or "mailto:junior@localhost.invalid")})
    except WebPushException as e:
        if e.response is not None and e.response.status_code in (404, 410):
            c.execute("delete from push where endpoint=?", (ep,)); c.commit()
        print("push fail", ep[:40], e, file=sys.stderr)
