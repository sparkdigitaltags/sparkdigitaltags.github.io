"""Tests for search matched Bounties on the signed in ISR store page (Brandon Dec 15 2026).
Local server (python3 -m http.server 8765 in the repo), backend mocked, phone sized screen. No real sign in and no real key:
the SPIFF list is injected as a test map (BSP), because the real FSU_SPIFF list only opens with a signed in team key.
Run: python3 tools/tests/test_bounty_search.py"""
import asyncio, json, sys
from playwright.async_api import async_playwright
BASE = "http://localhost:8765/"
RES = []
def check(name, ok, info=""):
    RES.append((name, bool(ok), info)); print(("PASS " if ok else "FAIL ") + name + ("  " + info if info else ""))
FLAGS = {}
async def handle(route, req):
    await route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "flags": FLAGS, "tags": [], "posts": []}))

SEARCH = """async t => { const q = document.getElementById('shq'); q.value = t; q.dispatchEvent(new Event('input')); await new Promise(r => setTimeout(r, 150));
  const bs = document.getElementById('bsrch'); const ids = [...bs.querySelectorAll('a')].map(a => a.getAttribute('href').slice(1));
  const U = ids.map(i => DATA.units.find(u => u.id === i));
  return {note: (bs.querySelector('.t3s') || {}).textContent || '', ids, models: U.map(u => snorm(u.model)), styles: U.map(bStyle), brands: U.map(u => u.brand),
    elig: U.every(u => bLive(u) && isOldestTX(u) && Number(BSP[u.id]) > 0), fire: U.every(u => u.fire),
    others: [...bs.parentElement.children].filter(c => c !== bs && !c.classList.contains('t3h')).every(c => getComputedStyle(c).display === 'none') && getComputedStyle(bs).display !== 'none',
    finder: document.querySelectorAll('#shr li a').length, text: bs.textContent}; }"""
FEED = "[...document.getElementById('bsrch').parentElement.children].filter(c => c.id !== 'bsrch').map(c => c.tagName + ':' + c.textContent.replace(/\\s+/g,' ') + ':' + getComputedStyle(c).display).join('|')"
# Test SPIFF map: every SPIFF eligible candidate gets 1, except the first two zero turns (left at 0 to prove non SPIFF units drop),
# plus one Fire Sale unit that is NOT the oldest of its model (given a SPIFF anyway, to prove the oldest rule holds).
INJECT = """() => { const live = DATA.units.filter(u => bLive(u) && isOldestTX(u)); const m = {}; live.forEach(u => m[u.id] = 1);
  const z = live.filter(u => bStyle(u) === 'zt').slice(0, 2); z.forEach(u => m[u.id] = 0);
  const notOld = DATA.units.find(u => bLive(u) && !isOldestTX(u) && bStyle(u) === 'zt'); if (notOld) m[notOld.id] = 1;
  BSP = m; BSP_P = Promise.resolve(m); return {zero: z.map(u => u.id), notOld: notOld && notOld.id}; }"""

async def page_for(p, store, mm2):
    global FLAGS; FLAGS = {"mm2": mm2, "tagtrack": True}
    b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    await ctx.route("https://script.google.com/**", handle)
    await ctx.add_init_script("localStorage.setItem('sparkcode','1234');localStorage.setItem('sparkpin:%s','1234');localStorage.setItem('sparkfirst','kayde');localStorage.setItem('sparkrole','isr');localStorage.setItem('sparkflags',JSON.stringify(%s));" % (store, json.dumps(FLAGS)))
    pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(BASE + "#store/" + store.lower().replace(" ", "")); await pg.wait_for_timeout(3000)
    return b, pg, errs

async def run(p, mm2, shots):
    tag = "mm2 on" if mm2 else "mm2 off"
    b, pg, errs = await page_for(p, "Keller", mm2)
    check(f"[{tag}] bounty box has search panel", await pg.evaluate("!!document.getElementById('bsrch')"))
    base = await pg.evaluate(FEED)
    pick = await pg.evaluate("""() => { const uniq = u => u.serial && DATA.units.filter(v => snN(v).endsWith(sn4(u).toLowerCase())).length === 1;
      const zt = DATA.units.find(u => bStyle(u) === 'zt' && uniq(u)); const saw = DATA.units.find(u => bStyle(u) === 'chainsaw' && uniq(u));
      return {zt: sn4(zt), saw: saw && sn4(saw)}; }""")
    # no team key in tests: the SPIFF list can't open, so nothing is recommended
    r = await pg.evaluate(SEARCH, pick["zt"])
    check(f"[{tag}] SPIFF list not open: no recommendations, says why", not r["ids"] and "SPIFF list" in r["note"], r["note"][:70])
    inj = await pg.evaluate(INJECT)
    r = await pg.evaluate(SEARCH, pick["zt"])
    check(f"[{tag}] zero turn search: only zero turns", r["ids"] and set(r["styles"]) == {"zt"}, f"{len(r['ids'])} rows")
    check(f"[{tag}] every row is a SPIFF eligible active Fire Sale unit", r["elig"] and r["fire"])
    check(f"[{tag}] units with no SPIFF are left out", not set(inj["zero"]) & set(r["ids"]), ",".join(inj["zero"]))
    check(f"[{tag}] Fire Sale unit that is not the oldest of its model is left out (even with a SPIFF)", inj["notOld"] not in r["ids"], str(inj["notOld"]))
    check(f"[{tag}] other brands allowed", len(set(r["brands"])) > 1, ", ".join(sorted(set(r["brands"]))[:5]))
    check(f"[{tag}] normal feed hidden while searching, finder results still show", r["others"] and r["finder"] >= 1)
    check(f"[{tag}] no SPIFF or dollar amounts shown", "$" not in r["text"])
    if shots:
        await pg.evaluate("document.getElementById('bsrch').parentElement.scrollIntoView({block:'start'})"); await pg.wait_for_timeout(200)
        await pg.screenshot(path=f"/home/claude/btest/{'mm2' if mm2 else 'legacy'}_zt.png")
    # exact model first: a candidate whose model has 2+ eligible units (test map), searched by its serial
    ex = await pg.evaluate("""() => { const E = DATA.units.filter(u => bLive(u) && isOldestTX(u) && BSP[u.id] > 0); const c = {}; E.forEach(u => c[snorm(u.model)] = 1);
      const u = DATA.units.find(u => u.serial && bStyle(u) && c[snorm(u.model)] && DATA.units.filter(v => snN(v).endsWith(sn4(u).toLowerCase())).length === 1 && E.some(v => bStyle(v) === bStyle(u) && snorm(v.model) !== snorm(u.model)));
      return u && {sn: sn4(u), model: snorm(u.model)}; }""")
    r = await pg.evaluate(SEARCH, ex["sn"]); same = [m == ex["model"] for m in r["models"]]; n = same.count(True)
    check(f"[{tag}] exact model ranks first, then same style", n >= 1 and all(same[:n]) and not any(same[n:]) and len(same) > n and len(set(r["styles"])) == 1, f"{n} same model, {len(same) - n} same style ({ex['model']})")
    # sold: drop the first match from the aging report
    gone = r["ids"][0]; await pg.evaluate("id => { delete AGING.d[id]; }", gone)
    r2 = await pg.evaluate(SEARCH, ex["sn"])
    check(f"[{tag}] unit off the aging report (sold) drops out", gone not in r2["ids"], gone)
    if pick["saw"]:
        r = await pg.evaluate(SEARCH, pick["saw"])
        check(f"[{tag}] chainsaw search: no mowers, no cut off saws", all(s == "chainsaw" for s in r["styles"]), f"{len(r['ids'])} rows")
    r = await pg.evaluate(SEARCH, "stihl")
    check(f"[{tag}] ambiguous search (stihl): asks to narrow, shows none", not r["ids"] and "more than one kind" in r["note"])
    r = await pg.evaluate(SEARCH, "qqqq9")
    check(f"[{tag}] no match: no recommendations, no fallback", not r["ids"] and "No unit matches" in r["note"])
    await pg.evaluate(SEARCH, "")
    vis = await pg.evaluate("(() => { const bs = document.getElementById('bsrch'); return getComputedStyle(bs).display === 'none' && [...bs.parentElement.children].filter(c => c !== bs).every(c => getComputedStyle(c).display !== 'none'); })()")
    check(f"[{tag}] clearing the search restores the normal feed", vis and await pg.evaluate(FEED) == base)
    check(f"[{tag}] no page errors", not errs, "; ".join(errs)[:200])
    await b.close()

async def colleyville_1236(p, mm2):
    tag = "mm2 on" if mm2 else "mm2 off"
    b, pg, errs = await page_for(p, "Colleyville", mm2)
    u = await pg.evaluate("DATA.units.filter(u => snN(u).endsWith('1236')).map(u => ({id: u.id, store: u.store, brand: u.brand, model: u.model, name: u.name, fire: !!u.fire, style: bStyle(u)}))")
    print("   serial ...1236:", json.dumps(u))
    check(f"[{tag}] Colleyville serial 1236 is one unit: STIHL RB 600 gas pressure washer", len(u) == 1 and u[0]["store"] == "Colleyville" and "PRESSURE WASHER" in u[0]["name"].upper() and u[0]["style"] == "washer", u[0]["name"] if u else "none")
    await pg.evaluate(INJECT)
    r = await pg.evaluate(SEARCH, "1236")
    check(f"[{tag}] 1236 search: no walk behind mower recommendations", "walk" not in r["styles"], f"{len(r['ids'])} rows, styles {sorted(set(r['styles']))}")
    check(f"[{tag}] 1236 search: only pressure washers, all SPIFF eligible Fire Sale", all(s == "washer" for s in r["styles"]) and r["elig"], f"{r['note'][:80]}")
    await pg.evaluate("document.getElementById('bsrch').parentElement.scrollIntoView({block:'start'})"); await pg.wait_for_timeout(200)
    await pg.screenshot(path=f"/home/claude/btest/colleyville_1236_{'mm2' if mm2 else 'legacy'}.png")
    check(f"[{tag}] Colleyville no page errors", not errs, "; ".join(errs)[:200])
    await b.close()

async def public(p):
    b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = await b.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.route("https://script.google.com/**", lambda r, q: r.fulfill(status=200, content_type="application/json", body='{"ok":true}'))
    await pg.goto(BASE + "#store/colleyville"); await pg.wait_for_timeout(2500)
    check("[public] signed out store page has no bounty search panel", not await pg.evaluate("!!document.getElementById('bsrch')"))
    await pg.goto(BASE + "#colleyville-172370-6bcae1"); await pg.wait_for_timeout(1500)
    check("[public] unit page loads with no errors", not errs, "; ".join(errs)[:200])
    await b.close()

async def main():
    async with async_playwright() as p:
        for mm2 in (True, False):
            await run(p, mm2, True); await colleyville_1236(p, mm2)
        await public(p)
    bad = [r for r in RES if not r[1]]; print(f"\n{len(RES) - len(bad)} passed, {len(bad)} failed")
    sys.exit(1 if bad else 0)
asyncio.run(main())
