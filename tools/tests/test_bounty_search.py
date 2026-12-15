"""Tests for search matched Bounties on the signed in ISR store page (Dec 15 2026). Local server, backend mocked."""
import asyncio, json, sys
from playwright.async_api import async_playwright
BASE = "http://localhost:8765/"
RES = []
def check(name, ok, info=""):
    RES.append((name, bool(ok), info)); print(("PASS " if ok else "FAIL ") + name + ("  " + info if info else ""))
async def handle(route, req):
    await route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "flags": FLAGS, "tags": [], "posts": []}))
FLAGS = {}
async def run(mm2, p, shots):
    global FLAGS; FLAGS = {"mm2": mm2, "tagtrack": True}
    b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    await ctx.route("https://script.google.com/**", handle)
    await ctx.add_init_script("localStorage.setItem('sparkcode','1234');localStorage.setItem('sparkpin:Keller','1234');localStorage.setItem('sparkfirst','kayde');localStorage.setItem('sparkrole','isr');localStorage.setItem('sparkflags',JSON.stringify(%s));" % json.dumps(FLAGS))
    pg = await ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(BASE + "#store/keller"); await pg.wait_for_timeout(3000)
    tag = "mm2 on" if mm2 else "mm2 off"
    has = await pg.evaluate("!!document.getElementById('bsrch')")
    check(f"[{tag}] bounty box has search panel", has)
    base_html = await pg.evaluate("[...document.getElementById('bsrch').parentElement.children].filter(c => c.id !== 'bsrch').map(c => c.tagName + ':' + c.textContent.replace(/\\s+/g,' ') + ':' + getComputedStyle(c).display).join('|')")
    async def search(t):
        await pg.fill("#shq", t); await pg.wait_for_timeout(250)
        return await pg.evaluate("""() => { const bs = document.getElementById('bsrch'); const ids = [...bs.querySelectorAll('a')].map(a => a.getAttribute('href').slice(1));
          const U = ids.map(i => DATA.units.find(u => u.id === i));
          return {hidden: bs.hidden, note: (bs.querySelector('.t3s')||{}).textContent || '', ids, models: U.map(u => snorm(u.model)), styles: U.map(bStyle), brands: U.map(u => u.brand),
            live: U.every(bLive), others: [...bs.parentElement.children].filter(c => c !== bs && !c.classList.contains('t3h')).every(c => getComputedStyle(c).display === 'none') && getComputedStyle(bs).display !== 'none',
            finder: document.querySelectorAll('#shr li a').length}; }""")
    # pick anchors from live data within this box's pool
    pick = await pg.evaluate("""(mm2) => { const pool = DATA.units.filter(u => bLive(u) && (!mm2 || isOldestTX(u)));
      const byModel = {}; pool.forEach(u => (byModel[snorm(u.model)] = byModel[snorm(u.model)] || []).push(u));
      const zt = pool.filter(u => bStyle(u) === 'zt' && u.serial); const brands = new Set(zt.map(u => u.brand));
      const anyZt = DATA.units.find(u => bStyle(u) === 'zt' && u.serial && DATA.units.filter(v => snN(v).endsWith(sn4(u).toLowerCase())).length === 1);
      const saw = DATA.units.find(u => bStyle(u) === 'chainsaw' && u.serial && DATA.units.filter(v => snN(v).endsWith(sn4(u).toLowerCase())).length === 1);
      const uniq = u => u.serial && DATA.units.filter(v => snN(v).endsWith(sn4(u).toLowerCase())).length === 1;
      const pool2 = DATA.units.filter(bLive), cnt = {}; pool2.forEach(u => cnt[snorm(u.model)] = (cnt[snorm(u.model)] || 0) + 1);
      /* anchor: a unit whose model has another live unit and whose style has other models too, so ranking is really tested */
      const dupU = DATA.units.find(u => uniq(u) && bStyle(u) && cnt[snorm(u.model)] >= 2 && pool.some(v => snorm(v.model) === snorm(u.model)) && pool.some(v => bStyle(v) === bStyle(u) && snorm(v.model) !== snorm(u.model)));
      return {zt: anyZt && sn4(anyZt), ztId: anyZt && anyZt.id, ztBrands: brands.size, saw: saw && sn4(saw), dup: dupU && sn4(dupU), dupModel: dupU && snorm(dupU.model)}; }""", mm2)
    print("   picks", pick)
    # 1 exact model first
    if pick["dup"]:
        r = await search(pick["dup"])
        same = [m == pick["dupModel"] for m in r["models"]]
        first_block = same[:same.count(True)]
        n = same.count(True)
        check(f"[{tag}] exact model ranks first, then same style", n >= 1 and all(same[:n]) and not any(same[n:]) and len(same) > n, f"{n} same model then {len(same) - n} same style ({pick['dupModel']})")
        check(f"[{tag}] exact model search: only same model or same style", len(set(r["styles"])) <= 1 or all(s == r["styles"][0] for s in r["styles"]), str(set(r["styles"])))
    # 2 cross brand zero turn
    r = await search(pick["zt"])
    check(f"[{tag}] zero turn search shows only zero turns", r["ids"] and set(r["styles"]) == {"zt"}, f"{len(r['ids'])} rows, styles {set(r['styles'])}")
    check(f"[{tag}] other brands allowed", len(set(r["brands"])) > 1 or pick["ztBrands"] <= 1, f"brands {sorted(set(r['brands']))[:6]}")
    check(f"[{tag}] every row active (Fire Sale, on aging report)", r["live"])
    check(f"[{tag}] normal feed hidden while searching", r["others"] and not r["hidden"])
    check(f"[{tag}] finder results still show", r["finder"] >= 1)
    if shots: await pg.evaluate("document.getElementById('bsrch').parentElement.scrollIntoView({block:'start'})"); await pg.wait_for_timeout(200); await pg.screenshot(path=f"/home/claude/btest/{'mm2' if mm2 else 'legacy'}_zt.png", full_page=False)
    # 3 active vs sold: remove first match from the aging report and search again
    if r["ids"]:
        gone = r["ids"][0]
        await pg.evaluate("id => { delete AGING.d[id]; }", gone)
        r2 = await search(pick["zt"] + " "); r2 = await search(pick["zt"])
        check(f"[{tag}] unit off the aging report (sold) drops out", gone not in r2["ids"], gone)
    # 4 unrelated style
    if pick["saw"]:
        r = await search(pick["saw"])
        check(f"[{tag}] chainsaw search shows no mowers or cut off saws", all(s == "chainsaw" for s in r["styles"]), f"{len(r['ids'])} rows {set(r['styles'])}")
    # 5 ambiguous
    r = await search("stihl")
    check(f"[{tag}] ambiguous search (stihl) asks to narrow, shows none", not r["ids"] and "more than one kind" in r["note"], r["note"][:60])
    if shots: await pg.evaluate("document.getElementById('bsrch').parentElement.scrollIntoView({block:'start'})"); await pg.wait_for_timeout(200); await pg.screenshot(path=f"/home/claude/btest/{'mm2' if mm2 else 'legacy'}_ambig.png")
    # 6 no match
    r = await search("qqqq9")
    check(f"[{tag}] no match: no bounties, no fallback", not r["ids"] and "No unit matches" in r["note"], r["note"][:60])
    # 7 clear restores
    await pg.fill("#shq", ""); await pg.wait_for_timeout(250)
    after = await pg.evaluate("[...document.getElementById('bsrch').parentElement.children].filter(c => c.id !== 'bsrch').map(c => c.tagName + ':' + c.textContent.replace(/\\s+/g,' ') + ':' + getComputedStyle(c).display).join('|')")
    vis = await pg.evaluate("(() => { const bs = document.getElementById('bsrch'); return getComputedStyle(bs).display === 'none' && [...bs.parentElement.children].filter(c => c !== bs).every(c => getComputedStyle(c).display !== 'none'); })()")
    if not vis or after.replace(' hidden=""','').replace(' style=""','') != base_html.replace(' hidden=""','').replace(' style=""',''):
        import difflib; print("   vis", vis); print("\n".join(list(difflib.unified_diff(base_html.replace('><','>\n<').split('\n'), after.replace('><','>\n<').split('\n'), lineterm=''))[:20]))
    check(f"[{tag}] clearing the search restores the normal feed", vis and after.replace(' hidden=""','').replace(' style=""','') == base_html.replace(' hidden=""','').replace(' style=""',''))
    # 8 no dollar amounts in the bounty panel
    await search(pick["zt"]); txt = await pg.evaluate("document.getElementById('bsrch').textContent")
    check(f"[{tag}] no bounty or dollar amounts in panel", "$" not in txt)
    check(f"[{tag}] no page errors", not errs, "; ".join(errs)[:200])
    await b.close()
async def public(p):
    b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = await b.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.route("https://script.google.com/**", lambda r, q: r.fulfill(status=200, content_type="application/json", body='{"ok":true}'))
    await pg.goto(BASE + "#store/keller"); await pg.wait_for_timeout(2500)
    r = await pg.evaluate("({bs: !!document.getElementById('bsrch'), find: !!document.getElementById('shq')})")
    check("[public] signed out store page has no bounty search panel", not r["bs"], json.dumps(r))
    await pg.goto(BASE + "#keller-109215-6bf40a"); await pg.wait_for_timeout(1500)
    check("[public] unit page loads with no errors", not errs, "; ".join(errs)[:200])
    await b.close()
async def main():
    async with async_playwright() as p:
        await run(True, p, True); await run(False, p, True); await public(p)
    bad = [r for r in RES if not r[1]]; print(f"\n{len(RES) - len(bad)} passed, {len(bad)} failed")
    json.dump(RES, open("/home/claude/btest/results.json", "w"), indent=1); sys.exit(1 if bad else 0)
asyncio.run(main())
