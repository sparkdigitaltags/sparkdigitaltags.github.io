"""Builds sll-justin/fin.json, the encrypted Finance tab data for Justin's Lender Status app.
Usage: python3 tools/fin_sync.py <path to Lender Launch artifact index.html> <path to finance json>
The finance json is {"d": doors, "l": lenders, "m": makers} as built for the Finance Sales Dashboard.
This repo is public, so the payload is encrypted (AES-GCM, PBKDF2 key) with justinFinCode, a 20 character
code kept in the private Lender Launch app. It is separate from the 4 digit lender status code on purpose:
a 4 digit code can be guessed offline, a 20 character code cannot. Nothing is written without the code."""
import json, re, sys, os, hashlib, base64
from datetime import datetime, timezone, timedelta
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
h = open(sys.argv[1], encoding="utf8").read()
S = json.loads(re.search(r'<script id="state" type="application/json">(.*?)</script>', h, re.S).group(1))
data = json.load(open(sys.argv[2], encoding="utf8"))
data["asof"] = data.get("asof") or "DMS reports uploaded 12/4/2026"
ITER = 310000
for folder, ck in [("sll-justin", "justinFinCode"), ("sll-josh", "joshFinCode")]:
    code = S.get(ck) or ""
    if len(code) < 16:
        print(folder, "skipped:", ck, "missing or too short"); continue
    p = os.path.join(os.path.dirname(__file__), "..", folder, "fin.json")
    salt = os.urandom(16); iv = os.urandom(12)
    key = hashlib.pbkdf2_hmac("sha256", code.encode(), salt, ITER, 32)
    blob = base64.b64encode(iv + AESGCM(key).encrypt(iv, json.dumps(data, separators=(",", ":")).encode(), None)).decode()
    out = {"kdf": {"salt": base64.b64encode(salt).decode(), "iter": ITER}, "data": blob,
           "updated": datetime.now(timezone(timedelta(hours=-6))).strftime("%-m/%-d/%Y %-I:%M %p")}
    json.dump(out, open(p, "w"), indent=1)
    print(folder + "/fin.json updated")
