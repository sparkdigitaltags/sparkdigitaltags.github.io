"""Staged "This is on the unit" button (Brandon Dec 15 2026). Local only, backend mocked: no real confirmation is ever sent.
Checks: the button shows for signed in staff on a placed tag, each press sends one onunit request with store, unit, PIN and
code (no name or time from the phone), the reply shows who and the server time, an unset server says Not saved, the
existing It's on the unit flow is unchanged, and signed out pages show no button and send nothing."""
import asyncio, json, sys
from playwright.async_api import async_playwright
BASE = "http://localhost:8765/"; UID = "colleyville-172370-6bcae1"; UNIT = "172370"
RES = []
def check(n, ok, info=""): RES.append((n, bool(ok))); print(("PASS " if ok else "FAIL ") + n + ("  " + info if info else ""))
async def run(p, st, server_ready, signed=True):
    sent = []
    async def handle(route, req):
        body = req.post_data or ""; url = req.url; act = ""
        for src in (url, body):
            if "action=" in src: act = src.split("action=")[1].split("&")[0]
            elif '"action"' in src: act = json.loads(src).get("action", act)
        if act in ("onunit", "placed"): sent.append({"act": act, "url": url, "body": body})
        if act == "tagstatus": out = {"ok": True, "tags": [{"unit": UNIT, "st": st, "pby": "Josh"}], "flags": {"tagtrack": True}}
        elif act == "onunit": out = {"ok": True, "at": "2026-12-15T14:30:00.000Z", "by": "Josh"} if server_ready else {"ok": False, "error": "unknown action"}
        else: out = {"ok": True, "flags": {"tagtrack": True}, "posts": []}
        await route.fulfill(status=200, content_type="application/json", body=json.dumps(out))
    b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    ctx = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
    await ctx.route("https://script.google.com/**", handle)
    if signed: await ctx.add_init_script("localStorage.setItem('sparkcode','9052');localStorage.setItem('sparkpin:Colleyville','1234');localStorage.setItem('sparkrole','isr');localStorage.setItem('sparkflags',JSON.stringify({tagtrack:true}));")
    pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(BASE + "#" + UID); await pg.wait_for_timeout(3500)
    return b, pg, sent, errs
async def main():
    async with async_playwright() as p:
        b, pg, sent, errs = await run(p, "done", True)
        has = await pg.evaluate("!!document.querySelector('.tsonunit')")
        check("placed tag: signed in staff see This is on the unit", has)
        for i in range(2):
            await pg.click(".tsonunit"); await pg.wait_for_timeout(400)
        on = [x for x in sent if x["act"] == "onunit"]
        check("each press sends its own onunit request", len(on) == 2, f"{len(on)} sent")
        raw = " ".join(x["url"] + x["body"] for x in on)
        check("request carries store, unit, PIN and code", all(k in raw for k in ("Colleyville", UNIT, "1234", "9052")))
        check("phone sends no name or time of its own", "kayde" not in raw.lower() and "2026-12" not in raw)
        msg = await pg.evaluate("document.querySelector('.onum').textContent")
        check("reply shows who and the server time", "Josh" in msg and "Dec 15" in msg, msg)
        check("no page errors", not errs, "; ".join(errs)[:150]); await b.close()
        b, pg, sent, errs = await run(p, "done", False)
        await pg.click(".tsonunit"); await pg.wait_for_timeout(400)
        msg = await pg.evaluate("document.querySelector('.onum').textContent")
        check("server not set up yet: says Not saved", "Not saved" in msg, msg); await b.close()
        b, pg, sent, errs = await run(p, "place", True)
        await pg.click(".tsplace"); await pg.wait_for_timeout(600)
        acts = [x["act"] for x in sent]
        check("It's on the unit still sends placed first, then one onunit record", acts[:1] == ["placed"] and acts.count("onunit") == 1, str(acts)); await b.close()
        b, pg, sent, errs = await run(p, "done", True, signed=False)
        check("signed out: no button, nothing sent", not await pg.evaluate("!!document.querySelector('.tsonunit')") and not sent); await b.close()
    bad = [r for r in RES if not r[1]]; print(f"\n{len(RES) - len(bad)} passed, {len(bad)} failed"); sys.exit(1 if bad else 0)
asyncio.run(main())
