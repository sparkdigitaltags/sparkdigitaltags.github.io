"""Master unit list and daily tag exception list (Rebuild step 2, Brandon approved Dec 8 2026).

One row per DT unit, matched by store and unit number, with its status and every rulebook check from master/rules.json.
Writes master/units.json (the master list), master/exceptions.json and master/exceptions.csv (what to fix, by store).
Nothing here is private: it is built from the public DT data. Min sale prices and SPIFFs are never read.

Usage:
  python3 tools/master_list.py                  uses the DT data and AGING already in index.html
  python3 tools/master_list.py stock.csv        also marks units missing from that in stock report as sold or transferred
Run it after each morning's DT data sync, then commit master/."""
import re, json, csv, sys, os, datetime as dt
ROOT = os.path.join(os.path.dirname(__file__), "..")
s = open(os.path.join(ROOT, "index.html"), encoding="utf8").read()
D = json.loads(re.search(r"const DATA = (\{.*?\});\n", s, re.S).group(1))
i = s.find("AGING = {"); seg = s[i:i + 3_000_000]
asof = re.search(r'asof:"([^"]+)"', seg).group(1)
aging = {k: (int(a), d) for k, a, d in re.findall(r'"([a-z0-9-]+)":\[(\d+),"([0-9-]+)"', seg[:seg.find("}}") + 2])}
TX = json.loads(re.search(r"const TX_STORES = (\[.*?\]);", s).group(1))
R = json.load(open(os.path.join(ROOT, "master", "rules.json"), encoding="utf8"))
today = dt.date.today()
asof_d = dt.datetime.strptime(asof, "%b %d, %Y").date()
stock = None
if len(sys.argv) > 1:
    rows = list(csv.reader(open(sys.argv[1], encoding="utf8", errors="replace")))
    h = [x.strip().lower() for x in rows[0]]
    ui = next(i for i, x in enumerate(h) if re.match(r"^(unit|unit id|unit #|unit no|stock|stock #|stock no)$", x))
    si = next(i for i, x in enumerate(h) if re.match(r"^(store|location|loc|branch)$", x))
    stock = {(r[si].strip().lower(), r[ui].strip().removesuffix(".0")) for r in rows[1:] if len(r) > max(ui, si)}
    stock_stores = {a for a, _ in stock}
num = lambda v: float(re.sub(r"[^0-9.]", "", str(v or "")) or 0)
def mdy(v):
    m = re.match(r"^(\d+)/(\d+)/(\d{4})$", str(v or ""))
    return dt.date(int(m[3]), int(m[1]), int(m[2])) if m else None
units, exc = [], []
for u in D["units"]:
    price = num(u.get("now")); fails = []
    if not price or u.get("maphide"): fails.append(("price", "Price below MAP, hidden" if u.get("maphide") else "No price"))
    if stock is not None and u["store"].lower() in stock_stores:
        st = "in stock" if (u["store"].lower(), str(u["unit"])) in stock else "sold or transferred"
    elif u["store"] in TX:
        st = "in stock" if u["id"] in aging else "not on aging report"
    else:
        st = "no daily report yet"   # the daily aging report covers Texas only (same rule as agingOk in the app)
    if st in ("sold or transferred", "not on aging report"): fails.append(("stock", st.capitalize()))
    pe = mdy(u.get("promo_end"))
    if u.get("pay") and pe and pe < today: fails.append(("promo", f"Promo ended {u['promo_end']}"))
    if 0 < price < 1500 and u.get("pay") and not u.get("lease"): fails.append(("sheffield_min", "Sheffield payment under $1,500"))
    if not u.get("photo"): fails.append(("photo", "No photo"))
    if not str(u.get("warranty") or "").strip(): fails.append(("warranty", "No warranty line"))
    b = str(u.get("brand") or "").strip()
    mapst = "on file" if b in R["map_on_file"] else "guide only" if b in R["map_guide_only"] else "pending"
    warn = [] if mapst == "on file" else [("map", "MAP pending" if mapst == "pending" else "Exmark: CSP guide, no unit MAP")]
    if st == "no daily report yet": warn.append(("aging_fresh", "Store not on a daily aging report yet"))
    a = aging.get(u["id"])
    row = {"id": u["id"], "store": u["store"], "dba": u.get("dba", ""), "unit": u["unit"], "brand": b, "model": u.get("model", ""),
           "name": u.get("name", ""), "serial": u.get("serial", ""), "price": u.get("now", ""), "fire": bool(u.get("fire")),
           "age": a[0] if a else None, "received": a[1] if a else "", "status": st, "map": mapst, "photo": bool(u.get("photo")),
           "ok": not fails, "fails": [f[0] for f in fails], "warn": [w[0] for w in warn]}
    units.append(row)
    for f in fails: exc.append({**{k: row[k] for k in ("store", "unit", "brand", "model", "name", "price", "fire")}, "rule": f[0], "why": f[1], "block": True})
os.makedirs(os.path.join(ROOT, "master"), exist_ok=True)
meta = {"built": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "aging_asof": asof, "aging_days_old": (today - asof_d).days,
        "units": len(units), "ready": sum(r["ok"] for r in units), "blocked": sum(not r["ok"] for r in units),
        "by_rule": {r["id"]: sum(r["id"] in x["fails"] or r["id"] in x["warn"] for x in units) for r in R["rules"]}}
json.dump({"meta": meta, "units": units}, open(os.path.join(ROOT, "master", "units.json"), "w"), separators=(",", ":"))
json.dump({"meta": meta, "exceptions": exc}, open(os.path.join(ROOT, "master", "exceptions.json"), "w"), separators=(",", ":"))
with open(os.path.join(ROOT, "master", "exceptions.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["store", "unit", "brand", "model", "name", "price", "fire", "rule", "why", "block"]); w.writeheader()
    w.writerows(sorted(exc, key=lambda x: (x["store"], x["rule"], x["brand"])))
print(json.dumps(meta, indent=1))
