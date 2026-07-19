#!/usr/bin/env python3
"""Daily email digest -- Hermes cron pre-run collector.

Collects. Never judges. Never calls the gbrain CLI (see gbrain#1269:
search/query can print results then hang forever on PGLite).
stdout is injected into the cron prompt as '## Script Output'.

gws `messages get` returns RAW Gmail API JSON (payload.headers[] +
base64url-encoded body parts) -- this script parses that shape.
Inspect any method's params with: gws schema gmail.users.messages.list
"""
import base64
import datetime
import json
import subprocess
import sys
from pathlib import Path

# ---- config ---------------------------------------------------------------
ALLOWLIST = {
    "alice@example.com",
    # Cleared senders only -- these get FULL message content into the agent
    # prompt. Everyone else goes to REVIEW as metadata (sender + subject).
}
NOISE_PREFIXES = ("noreply@", "no-reply@", "notifications@",
                  "mailer-daemon@", "bounce@")
STATE = Path.home() / ".hermes" / "scripts" / "state" / "email_seen.json"
MAX_BODY = 1500        # chars of body passed through per message
GWS = "gws"            # gateway PATH differs from your shell's -- if the cron
                       # run prints COLLECTOR_ERROR: not found, set the full
                       # path here (`which gws`)

# ---- helpers ----------------------------------------------------------------
def gws_json(args):
    r = subprocess.run([GWS, *args], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        # degrade gracefully: the agent sees the error line and replies [SILENT]
        print(f"COLLECTOR_ERROR: gws {' '.join(args)}: {r.stderr.strip()[:200]}")
        sys.exit(0)
    return json.loads(r.stdout)

def header(msg, name):
    """Pull one header from the raw Gmail API message shape."""
    hs = msg.get("payload", {}).get("headers", [])
    return next((h["value"] for h in hs if h["name"].lower() == name.lower()), "")

def body_text(msg):
    """Decode the first text/plain part (base64url). Falls back to snippet."""
    payload = msg.get("payload", {})
    parts = payload.get("parts") or [payload]
    for p in parts:
        data = p.get("body", {}).get("data")
        if p.get("mimeType", "").startswith("text/plain") and data:
            return base64.urlsafe_b64decode(data + "===").decode("utf-8", "replace")
    return msg.get("snippet", "")

def deep_link(msg_id):
    # Generated in code, never by the LLM -- gbrain's email doctrine: models
    # guess URL parameters wrong. Adjust /u/0/ if the account isn't your
    # browser's first Google profile.
    return f"https://mail.google.com/mail/u/0/#inbox/{msg_id}"

def sender_addr(from_header):
    return from_header.split("<")[-1].rstrip(">").strip().lower()

# ---- collect ----------------------------------------------------------------
today = datetime.date.today()
seen = set(json.loads(STATE.read_text())) if STATE.exists() else set()

listing = gws_json(["gmail", "users", "messages", "list", "--params",
                    json.dumps({"userId": "me", "maxResults": 50,
                                "q": f"after:{today:%Y/%m/%d}"})])
msgs = [m for m in listing.get("messages", []) if m["id"] not in seen]

new, review, dropped = [], [], 0
for m in msgs:
    full = gws_json(["gmail", "users", "messages", "get", "--params",
                     json.dumps({"userId": "me", "id": m["id"], "format": "full"})])
    from_hdr = header(full, "From")
    frm = sender_addr(from_hdr)
    entry = {
        "id": m["id"], "from": from_hdr, "subject": header(full, "Subject"),
        "date": header(full, "Date"), "link": deep_link(m["id"]),
    }
    if any(p in frm for p in NOISE_PREFIXES):
        dropped += 1
    elif frm in ALLOWLIST:
        entry["body"] = body_text(full)[:MAX_BODY]
        new.append(entry)
    else:
        review.append(entry)          # metadata only -- body never reaches the agent
    seen.add(m["id"])

STATE.parent.mkdir(parents=True, exist_ok=True)
STATE.write_text(json.dumps(sorted(seen)[-2000:]))

# ---- emit -------------------------------------------------------------------
if not new and not review:
    print("NO_NEW_MAIL")
    sys.exit(0)

print(f"DATE: {today}")
print(f"\n=== NEW MESSAGES ({len(new)}) — allowlisted, full content ===")
for e in new:
    print(f"\n--- message ---\nFROM: {e['from']}\nSUBJECT: {e['subject']}"
          f"\nDATE: {e['date']}\nLINK: {e['link']}\nBODY:\n{e['body']}")
print(f"\n=== REVIEW ({len(review)}) — unknown senders, metadata only ===")
for e in review:
    print(f"- {e['from']} — \"{e['subject']}\" — {e['link']}")
print(f"\n(noise dropped: {dropped})")
