"""Builds jon/jon.json for the Spark Lender Launch Dashboard (Jon's public list) from the
Lender Launch artifact page. Usage: python3 tools/jon_sync.py <path to artifact index.html>
Only open, unpaused items go out. This repo is public, so signing links only go out encrypted
(AES-GCM, key from the passcode kept in the private Lender Launch app). Jon's page unlocks them
with the passcode from Brandon's email link. Without the passcode or the library, links stay out."""
import json, re, sys, os, hashlib, base64
from datetime import datetime, timezone, timedelta
h = open(sys.argv[1], encoding="utf8").read()
S = json.loads(re.search(r'<script id="state" type="application/json">(.*?)</script>', h, re.S).group(1))
names = {s["id"]: s["name"] for s in S["stores"]}
code = S.get("jonCode") or ""
try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except Exception:
    AESGCM = None
ITER = 200000
salt = os.urandom(16)
key = hashlib.pbkdf2_hmac("sha256", code.encode(), salt, ITER, 32) if code and AESGCM else None
def enc(link):
    iv = os.urandom(12)
    return base64.b64encode(iv + AESGCM(key).encrypt(iv, link.encode(), None)).decode()
open_items = [j for j in S.get("jon", []) if not j.get("done") and not j.get("paused")]
plain = [{"lender": j["lender"], "doc": j["doc"], "stores": [names.get(x, x) for x in j["stores"]],
          "via": j.get("via", ""), "sent": j.get("sent", ""), "note": j.get("note", ""), "after": j.get("after", "")}
         for j in open_items]
links = [j.get("link", "") if str(j.get("link", "")).startswith("https://") else "" for j in open_items]
sig = hashlib.sha256(json.dumps([plain, links, code], sort_keys=True).encode()).hexdigest()
root = os.path.join(os.path.dirname(__file__), "..")
p = os.path.join(root, "jon", "jon.json")
old = json.load(open(p)) if os.path.exists(p) else {}
if old.get("sig") == sig:
    print("unchanged"); sys.exit(0)
items = []
for it, lk in zip(plain, links):
    if lk and key: it = dict(it, lk=enc(lk))
    items.append(it)
out = {"items": items, "sig": sig}
if key: out["kdf"] = {"salt": base64.b64encode(salt).decode(), "iter": ITER}
out["updated"] = datetime.now(timezone(timedelta(hours=-6))).strftime("%-m/%-d/%Y %-I:%M %p")
json.dump(out, open(p, "w"), indent=1)
print("updated", len(items), "items,", sum(1 for i in items if "lk" in i), "with locked signing links")
