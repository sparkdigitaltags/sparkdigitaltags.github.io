"""Price change log for the DTs (Brandon Dec 8 2026).

Compares the DT data in index.html with index.html at the commit the log was last built from (the "base" field in
master/price_changes.json, so no big snapshot file is kept) and adds one row per change to
master/price_changes.json. The DT reads that file to show signed in team members "Price changed: old to new. Why: ...",
the Tags to print list shows the same reason, and the morning email (Apps Script, PriceChangeEmail.gs) sends it to each
store's ISR.

What counts as a change: price, monthly payment, rate, term, promo end date, Fire Sale on or off, MAP hidden or shown,
a new unit, or a unit taken off the DT. Units whose price is hidden for MAP keep their price only in the encrypted team
field (enc). Those come through as kind "hidden" with the old and new encrypted values; the DT (after a team sign in)
and the morning email decrypt both and show the row only when the two prices really differ.
Nothing private is written here: no cost, no Min Sale Price, no SPIFF.

The reason ("why") is worked out from what changed, in this order: Fire Sale on or off, matches a manufacturer ad
(adprice), financing only, price moved to or from below MAP, otherwise the aging report price. It is the best read of the
data, not a note typed by a person.

Usage: python3 tools/price_changes.py            (run after every DT data sync, then commit master/)
       python3 tools/price_changes.py --seed REF [--to REF2] [--day YYYY-MM-DD]  (backfill: compare git REF with REF2 or today)
Rows older than 21 days drop off."""
import re, json, os, sys, subprocess, datetime as dt
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
LOG = os.path.join(ROOT, "master", "price_changes.json")
KEEP_DAYS = 21
FIELDS = ["now", "pay", "apr", "term", "promo_end", "fire", "maphide", "enc", "brand", "model", "name", "store", "unit"]

def units_from(html):
    D = json.loads(re.search(r"const DATA = (\{.*?\});\n", html, re.S).group(1))
    out = {}
    for u in D["units"]:
        r = {k: u.get(k) for k in FIELDS}
        r["fire"] = bool(r["fire"]); r["maphide"] = bool(r["maphide"])
        ap = u.get("adprice")
        r["ad"] = (ap or {}).get("price") if isinstance(ap, dict) else None
        out[u["id"]] = r
    return out

def money(v):
    s = re.sub(r"[^0-9.]", "", str(v or ""))
    return float(s) if s else 0.0

def why(a, b):
    """a = old record, b = new record. Returns (kind, reason) or (None, None).
    The encrypted team price (enc) is never compared here: it gets a fresh random IV every sync, so it differs even when
    the price did not change. MAP hidden price moves are handled in diff() as "hidden" rows that the DT and the email
    decrypt and keep only when the two prices really differ."""
    if not a.get("fire") and b.get("fire"): return "price", "Added to this week's Fire Sale list. Price is the Fire Sale list price."
    if a.get("fire") and not b.get("fire"): return "price", "Came off the Fire Sale list. Back to the regular price."
    if not a.get("maphide") and b.get("maphide"): return "price", "New price is below MAP. Price is hidden online. Show it in store only."
    if a.get("maphide") and not b.get("maphide"): return "price", "Price is at or above MAP now, so it shows online again."
    if b.get("ad") and b.get("ad") != a.get("ad"): return "price", "Now matches the manufacturer's ad price."
    if a.get("now") != b.get("now"): return "price", "Aging report price updated."
    fin = [k for k in ("apr", "term", "promo_end") if a.get(k) != b.get(k)]
    if fin:
        bits = []
        if a.get("apr") != b.get("apr") or a.get("term") != b.get("term"): bits.append(f"promo now {b.get('apr')}% for {b.get('term')} months")
        if a.get("promo_end") != b.get("promo_end"): bits.append(f"promo ends {b.get('promo_end') or 'not set'}")
        return "finance", "Financing updated: " + ", ".join(bits) + "."
    if a.get("pay") != b.get("pay"): return "finance", "Monthly payment updated (lender terms or fee). Price did not change."
    return None, None

def diff(old, new, day):
    rows = []
    for k, b in new.items():
        a = old.get(k)
        base = {"d": day, "id": k, "store": b["store"], "unit": str(b["unit"]), "brand": b["brand"], "model": b["model"], "name": b["name"]}
        if a is None:
            rows.append({**base, "kind": "new", "why": "New unit on the DT. Print its tag.", "to": b["now"], "pto": b["pay"], "hidden": b["maphide"], "encTo": b["enc"] if b["maphide"] else None})
            continue
        kind, reason = why(a, b)
        if not kind and a["maphide"] and b["maphide"] and a.get("enc") != b.get("enc"):
            kind, reason = "hidden", "Aging report price updated (MAP hidden unit)."
        if not kind: continue
        r = {**base, "kind": kind, "why": reason, "from": a["now"], "to": b["now"], "pfrom": a["pay"], "pto": b["pay"],
             "hidden": b["maphide"], "wasHidden": a["maphide"]}
        if a["maphide"] or b["maphide"]: r["encFrom"], r["encTo"] = a["enc"], b["enc"]
        if not a["maphide"] and not b["maphide"] and money(a["now"]) and money(b["now"]):
            r["delta"] = round(money(b["now"]) - money(a["now"]), 2)
        rows.append(r)
    for k, a in old.items():
        if k not in new:
            rows.append({"d": day, "id": k, "store": a["store"], "unit": str(a["unit"]), "brand": a["brand"], "model": a["model"], "name": a["name"],
                         "kind": "off", "why": "Off the DT (sold, transferred or returned). Pull the paper tag."})
    return rows

def main():
    arg = lambda f: sys.argv[sys.argv.index(f) + 1] if f in sys.argv else None
    show = lambda ref: subprocess.check_output(["git", "-C", ROOT, "show", f"{ref}:index.html"]).decode("utf8")
    html = show(arg("--to")) if arg("--to") else open(os.path.join(ROOT, "index.html"), encoding="utf8").read()
    new = units_from(html)
    today = arg("--day") or dt.date.today().isoformat()
    if "--seed" in sys.argv:
        old = units_from(show(arg("--seed")))
    log = json.load(open(LOG, encoding="utf8")) if os.path.exists(LOG) else {"changes": []}
    if "--seed" not in sys.argv:
        old = units_from(show(log["base"])) if log.get("base") else None
    added = diff(old, new, today) if old is not None else []
    cut = (dt.date.fromisoformat(today) - dt.timedelta(days=KEEP_DAYS)).isoformat()
    keep = [r for r in log["changes"] if r["d"] >= cut and not (r["d"] == today and r["id"] in {x["id"] for x in added})]
    base = arg("--to") or subprocess.check_output(["git", "-C", ROOT, "log", "-1", "--format=%H", "--", "index.html"]).decode().strip()
    log = {"asof": dt.datetime.now().strftime("%b %d, %Y %I:%M %p"), "base": base, "note": "Built by tools/price_changes.py. Reasons are the best read of what changed in the DT data.", "changes": keep + added}
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    json.dump(log, open(LOG, "w", encoding="utf8"), separators=(",", ":"))
    by = {}
    for r in added: by[r["kind"]] = by.get(r["kind"], 0) + 1
    print(f"{len(added)} new rows {by}; log holds {len(log['changes'])}")

if __name__ == "__main__":
    main()
