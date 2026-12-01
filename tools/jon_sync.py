"""Builds jon/jon.json for the Spark Lender Launch Dashboard (Jon's public list) from the
Lender Launch artifact page. Usage: python3 tools/jon_sync.py <path to artifact index.html>
Only open, unpaused items go out. Signing links never go out: this repo is public."""
import json, re, sys, os
from datetime import datetime, timezone, timedelta
h = open(sys.argv[1], encoding="utf8").read()
S = json.loads(re.search(r'<script id="state" type="application/json">(.*?)</script>', h, re.S).group(1))
names = {s["id"]: s["name"] for s in S["stores"]}
items = [{"lender": j["lender"], "doc": j["doc"], "stores": [names.get(x, x) for x in j["stores"]],
          "via": j.get("via", ""), "sent": j.get("sent", ""), "note": j.get("note", ""), "after": j.get("after", "")}
         for j in S.get("jon", []) if not j.get("done") and not j.get("paused")]
out = {"items": items}
root = os.path.join(os.path.dirname(__file__), "..")
p = os.path.join(root, "jon", "jon.json")
old = json.load(open(p)) if os.path.exists(p) else {}
if old.get("items") == items:
    print("unchanged"); sys.exit(0)
ct = datetime.now(timezone(timedelta(hours=-6)))
out["updated"] = ct.strftime("%-m/%-d/%Y %-I:%M %p")
json.dump(out, open(p, "w"), indent=1)
print("updated", len(items), "items")
