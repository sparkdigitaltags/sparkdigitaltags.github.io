"""Builds the data file for each leadership Spark Lender Status app (no Claude sign in):
sll-justin/justin.json (Justin Houston, justinCode) and sll-azure/azure.json (Azure Sessums, azureCode), sll-trey/trey.json (Trey Spillers, treyCode),
from the Lender Launch artifact page. Usage: python3 tools/justin_sync.py <path to artifact index.html>
This repo is public, so the whole payload goes out encrypted (AES-GCM, key from justinCode kept in
the private Lender Launch app). Each page unlocks it with the code from his link or passcode.
Sentences holding merchant or account numbers (9 or more digits) are left out of the notes.
Without the code or the crypto library, nothing is written."""
import json, re, sys, os, hashlib, base64
from datetime import datetime, timezone, timedelta
h = open(sys.argv[1], encoding="utf8").read()
S = json.loads(re.search(r'<script id="state" type="application/json">(.*?)</script>', h, re.S).group(1))
try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except Exception:
    AESGCM = None
if not AESGCM:
    print("skipped: no cryptography library"); sys.exit(1)
LENDERS = ["Sheffield","Synchrony","Terrace","Koalafi","Acima","Snap","Octane","DCF","Western","Clicklease","CFS"]
def clean(note):
    parts = re.split(r'(?<=[.!?])\s+', (note or "").strip())
    keep = [p for p in parts if p and not re.search(r'\d{9,}', p)]
    return " ".join(keep)
stores = []
for s in S["stores"]:
    stores.append({"id": s["id"], "name": s["name"], "parent": s.get("parent", ""),
                   "lenders": {l: [v[0], clean(v[1] if len(v) > 1 else "")] for l, v in s.get("lenders", {}).items() if l in LENDERS}})
data = {"stores": stores, "asof": S.get("updated", "")}
root = os.path.join(os.path.dirname(__file__), "..")
VIEWERS = [("sll-justin", "justin.json", "justinCode"), ("sll-azure", "azure.json", "azureCode"), ("sll-trey", "trey.json", "treyCode"), ("sll-josh", "josh.json", "joshCode")]
for folder, fname, ck in VIEWERS:
    code = S.get(ck) or ""
    if not code:
        print(folder, "skipped: no", ck); continue
    sig = hashlib.sha256(json.dumps([data, code], sort_keys=True).encode()).hexdigest()
    p = os.path.join(root, folder, fname)
    old = json.load(open(p)) if os.path.exists(p) else {}
    if old.get("sig") == sig:
        print(folder, "unchanged"); continue
    ITER = 200000
    salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac("sha256", code.encode(), salt, ITER, 32)
    iv = os.urandom(12)
    blob = base64.b64encode(iv + AESGCM(key).encrypt(iv, json.dumps(data).encode(), None)).decode()
    out = {"kdf": {"salt": base64.b64encode(salt).decode(), "iter": ITER}, "data": blob, "sig": sig,
           "updated": datetime.now(timezone(timedelta(hours=-6))).strftime("%-m/%-d/%Y %-I:%M %p")}
    json.dump(out, open(p, "w"), indent=1)
    print(folder, "updated", len(stores), "stores")
