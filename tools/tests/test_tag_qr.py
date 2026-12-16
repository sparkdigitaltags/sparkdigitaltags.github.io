"""Printed tag QR check (Brandon Dec 15 2026): every tag the DT builds (full page and snub) carries exactly one QR, the Spark
unit DT link, and that link opens the customer page with the unit's lender links. Local server, backend mocked, no printing."""
import asyncio, json, sys
from playwright.async_api import async_playwright
BASE = "http://localhost:8765/"
RES = []
def check(n, ok, info=""): RES.append((n, bool(ok))); print(("PASS " if ok else "FAIL ") + n + ("  " + info if info else ""))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        ctx = await b.new_context()
        # the CDN is blocked in the test sandbox: serve the same library versions from npm (npm i pdf-lib@1.17.1 qrcode-generator@1.4.4)
        import os; NM = os.environ.get("NM", "/home/claude/npmlibs/node_modules")
        await ctx.route("https://cdn.jsdelivr.net/npm/pdf-lib@1.17.1/dist/pdf-lib.min.js", lambda r, q: r.fulfill(path=NM + "/pdf-lib/dist/pdf-lib.min.js", content_type="application/javascript"))
        await ctx.route("https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.min.js", lambda r, q: r.fulfill(path=NM + "/qrcode-generator/qrcode.js", content_type="application/javascript"))
        await ctx.route("https://script.google.com/**", lambda r, q: r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "tags": [], "posts": []})))
        pg = await ctx.new_page(); await pg.goto(BASE + "#colleyville-172370-6bcae1"); await pg.wait_for_timeout(2500)
        ids = await pg.evaluate("""() => { const pick = f => (DATA.units.find(u => !u.enc && u.now && f(u)) || {}).id;
          /* Fire Sale units carry their price only in the encrypted team field; no real key here, so a test price stands in */
          teamPrice = async u => ({now: "$4,999.00", pay: "$109.99"});
          const fz = (DATA.units.find(u => u.fire && u.enc && bStyle(u) === 'zt') || {}).id;
          return [fz, pick(u => u.fire && money(u.now) >= 1500), pick(u => !u.fire && money(u.now) >= 1500), pick(u => money(u.now) > 0 && money(u.now) < 1500), 'colleyville-172370-6bcae1'].filter((x, i, a) => x && a.indexOf(x) === i); }""")
        for id in ids:
            for fmt in ("full", "snub"):
                r = await pg.evaluate("""async ([id, fmt]) => {
                  if (!window.qrcode) await new Promise((ok, no) => { const s = document.createElement('script'); s.src = 'https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.min.js'; s.onload = ok; s.onerror = no; document.head.appendChild(s); });
                  const real = window.qrcode, seen = []; window.qrcode = (...a) => { const q = real(...a), ad = q.addData.bind(q); q.addData = t => { seen.push(t); return ad(t); }; return q; };
                  try { const u = DATA.units.find(x => x.id === id); const bytes = await buildTagPdf(u, fmt); return {seen, size: bytes.length}; } catch(e){ return {seen, err: String(e)}; } finally { window.qrcode = real; } }""", [id, fmt])
                dt = "https://sparkdigitaltags.github.io/#" + id
                check(f"{id} {fmt}: built", "err" not in r, r.get("err", f"{r.get('size')} bytes"))
                check(f"{id} {fmt}: one QR code, the unit's DT link", len(set(r["seen"])) == 1 and r["seen"][0] == dt, json.dumps(sorted(set(r["seen"]))))
        # the DT link lands on the customer page with lender links
        for id in ids:
            await pg.goto(BASE + "#" + id); await pg.wait_for_timeout(1200)
            a = await pg.evaluate("""() => { const ap = document.querySelector('#app [data-sec="apply"]'); return {apply: !!ap, links: ap ? [...ap.querySelectorAll('a[href^="http"]')].map(a => { const v = new URL(a.href); return v.host + v.pathname + (v.searchParams.get('l') ? '?l=' + v.searchParams.get('l') : ''); }) : [], name: (document.querySelector('#app h1, #app h2') || {}).textContent}; }""")
            check(f"{id}: customer page has an Apply section with lender links", a["apply"] and len(a["links"]) >= 1, ", ".join(sorted(set(a["links"]))))
        await b.close()
    bad = [r for r in RES if not r[1]]; print(f"\n{len(RES) - len(bad)} passed, {len(bad)} failed"); sys.exit(1 if bad else 0)
asyncio.run(main())
