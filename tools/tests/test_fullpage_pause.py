"""Full page pause at LSM Burleson and LSM Renfro, plus the private snub to full page preview (Brandon Dec 15 2026).
Local server on the branch, backend mocked, a handful of units only (no whole catalog run). Nothing prints or uploads.
Writes the preview PDFs to /home/claude/fpreview/. Run: python3 tools/tests/test_fullpage_pause.py"""
import asyncio, json, sys, os, base64
from playwright.async_api import async_playwright
BASE = "http://localhost:8765/"; NM = os.environ.get("NM", "/home/claude/npmlibs/node_modules"); OUT = "/home/claude/fpreview"
RES = []
def check(n, ok, info=""): RES.append((n, bool(ok))); print(("PASS " if ok else "FAIL ") + n + ("  " + info if info else ""))
PDFSIZES = """async b64 => { const {PDFDocument} = PDFLib; const d = await PDFDocument.load(Uint8Array.from(atob(b64), c => c.charCodeAt(0))); return d.getPages().map(p => [Math.round(p.getWidth()), Math.round(p.getHeight())]); }"""
async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        ctx = await b.new_context()
        await ctx.route("https://cdn.jsdelivr.net/npm/pdf-lib@1.17.1/dist/pdf-lib.min.js", lambda r, q: r.fulfill(path=NM + "/pdf-lib/dist/pdf-lib.min.js", content_type="application/javascript"))
        await ctx.route("https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.min.js", lambda r, q: r.fulfill(path=NM + "/qrcode-generator/qrcode.js", content_type="application/javascript"))
        await ctx.route("https://script.google.com/**", lambda r, q: r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "tags": [], "posts": []})))
        await ctx.add_init_script("localStorage.setItem('sparkcode','1234');['Burleson','Renfro','Keller','Denton'].forEach(st => localStorage.setItem('sparkpin:' + st, '1234'));localStorage.setItem('sparkrole','isr');")
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(BASE); await pg.wait_for_timeout(2500)
        await pg.evaluate("async () => { await new Promise(ok => { const s = document.createElement('script'); s.src = 'https://cdn.jsdelivr.net/npm/pdf-lib@1.17.1/dist/pdf-lib.min.js'; s.onload = ok; document.head.appendChild(s); }); }")
        stores = await pg.evaluate("[...new Set(DATA.units.map(u => u.store))].sort()")
        print("   DT store keys:", ", ".join(stores))
        check("store keys Burleson and Renfro exist on the DT", "Burleson" in stores and "Renfro" in stores)
        check("only Burleson and Renfro are paused", await pg.evaluate("JSON.stringify(FULL_OFF_STORES)") == '["Burleson","Renfro"]')
        picks = await pg.evaluate("""() => { const f = (st, hi) => DATA.units.find(u => u.store === st && !u.enc && u.now && (hi ? money(u.now) >= 1500 : money(u.now) < 1500)) || DATA.units.find(u => u.store === st && !u.enc && u.now);
          return {Burleson: f('Burleson', true), Renfro: f('Renfro', false), Keller: f('Keller', true), Denton: f('Denton', true)}; }""")
        for st, u in picks.items(): print(f"   {st}: {u['id']} {u['brand']} {u['name'][:40]} {u['now']}")
        for st in ("Burleson", "Renfro"):
            uid = picks[st]["id"]
            r = await pg.evaluate("""async id => { const u = byId[id]; ls.set('sparkfmt:' + id, 'full'); const g = fmtGet(u);
              const toB = async x => { let s = ''; const a = new Uint8Array(x); for (let i = 0; i < a.length; i += 8192) s += String.fromCharCode(...a.subarray(i, i + 8192)); return btoa(s); };
              const real = buildTagPdf, calls = []; buildTagPdf = (x, f) => { calls.push(f || 'full'); return real(x, f); };
              let viaFull; try { viaFull = await fmtPdf(null, 'full', u); } finally { buildTagPdf = real; }
              const snub = await fmtPdf(await buildTagPdf(u, 'snub'), 'snub', null), prev = typeof snubAsFullPdf === 'function' ? await snubAsFullPdf(u) : null;
              return {g, calls, viaFull: await toB(viaFull), snub: await toB(snub), prev: prev ? await toB(prev) : null}; }""", uid)
            check(f"{st}: saved full page choice is overridden to Snub", r["g"] == "snub")
            vf = await pg.evaluate(PDFSIZES, r["viaFull"]); sn = await pg.evaluate(PDFSIZES, r["snub"]); pv = await pg.evaluate(PDFSIZES, r["prev"]) if r["prev"] else None
            check(f"{st}: a full page request builds the Snub tag instead", r["calls"] == ["snub"] and vf == sn, f"built {r['calls']}, pages {vf}")
            check(f"{st}: Snub still builds (letter sheet)", sn and all(s == [612, 792] for s in sn), f"{sn}")
            if pv is not None:
              check(f"{st}: preview is front and back on letter", pv == [[612, 792], [612, 792]], f"{pv}")
              open(f"{OUT}/Preview {st} unit {picks[st]['unit']} snub scaled to full page.pdf", "wb").write(base64.b64decode(r["prev"]))
            open(f"{OUT}/Current {st} unit {picks[st]['unit']} snub sheet.pdf", "wb").write(base64.b64decode(r["snub"]))
            await pg.goto(BASE + "#" + uid); await pg.wait_for_timeout(1500)
            btns = await pg.evaluate("[...document.querySelectorAll('#lfmt button')].map(b => b.dataset.f + ':' + b.textContent)")
            check(f"{st}: unit page offers Snub only, says full page is paused", btns == ["snub:Snub (4 up). Full page is paused at this store"], json.dumps(btns))
            ok = await pg.evaluate("id => { const u = byId[id]; TB[id] = {f: 1, s: u.store}; return [TB[id].f && !fullOff(u)]; }", uid)
            check(f"{st}: batch sheet would not treat a stored full page as full", ok == [False])
        for st in ("Keller", "Denton"):
            uid = picks[st]["id"]
            await pg.goto(BASE + "#" + uid); await pg.wait_for_timeout(1500)
            btns = await pg.evaluate("[...document.querySelectorAll('#lfmt button')].map(b => b.dataset.f)")
            r = await pg.evaluate("""async id => { const u = byId[id]; ls.set('sparkfmt:' + id, 'full'); const {PDFDocument} = PDFLib; const real = buildTagPdf, calls = []; buildTagPdf = (x, f) => { calls.push(f || 'full'); return real(x, f); };
              let d; try { d = await PDFDocument.load(await fmtPdf(null, 'full', u)); } finally { buildTagPdf = real; }
              return {g: fmtGet(u), calls, sizes: d.getPages().map(p => [Math.round(p.getWidth()), Math.round(p.getHeight())])}; }""", uid)
            check(f"{st} (not paused): Full page still offered and still builds full page", btns == ["full", "snub"] and r["g"] == "full" and r["calls"] == ["full"] and r["sizes"] == [[612, 792], [612, 792]], f"{btns} {r}")
        # QR on the preview: the snub builds one QR, the DT link
        has_prev = await pg.evaluate("typeof snubAsFullPdf === 'function'")
        q = None if not has_prev else await pg.evaluate("""async id => { const real = window.qrcode || null; if (!real) await new Promise(ok => { const s = document.createElement('script'); s.src = 'https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.min.js'; s.onload = ok; document.head.appendChild(s); });
          const R = window.qrcode, seen = []; window.qrcode = (...a) => { const q = R(...a), ad = q.addData.bind(q); q.addData = t => { seen.push(t); return ad(t); }; return q; };
          try { await snubAsFullPdf(byId[id]); } finally { window.qrcode = R; } return seen; }""", picks["Burleson"]["id"])
        if q is not None: check("preview carries one QR, the unit's DT link", len(set(q)) == 1 and q[0].endswith("#" + picks["Burleson"]["id"]), json.dumps(sorted(set(q))))
        check("no page errors", not errs, "; ".join(errs)[:200])
        await b.close()
    bad = [r for r in RES if not r[1]]; print(f"\n{len(RES) - len(bad)} passed, {len(bad)} failed"); sys.exit(1 if bad else 0)
asyncio.run(main())
