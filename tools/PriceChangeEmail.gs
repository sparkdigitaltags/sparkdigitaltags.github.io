/* Spark DT morning price change email (Brandon Dec 8 2026).
   Add this as a new file in the Apps Script project "Spark Tag Locations" (Extensions > Apps Script from the Sheet
   "Spark Tag Location PINs"), save, run pceInstall once and approve the Gmail permission. After that it runs every
   morning at about 7 AM Central.

   What it does: reads https://sparkdigitaltags.github.io/master/price_changes.json (built by tools/price_changes.py),
   takes every change since the last send, groups it by store and emails each store's ISR. No ISR email on file means
   the Branch Manager gets it. Brandon is copied on every one. A store with no changes gets no email.

   MAP wins: a unit whose price is hidden for MAP never shows a price in this email. It says "below MAP, see the DT".
   The email is team only. Nothing here goes to a customer.

   pceTest() sends every store's email to Brandon only, so he can read them before the team does. */

const PCE_URL = "https://sparkdigitaltags.github.io/master/price_changes.json";
const PCE_DT = "https://sparkdigitaltags.github.io/";
const PCE_CC = "b.anderson@sparkpowerequipment.com";
/* Who gets it. "isr" first, "bm" if there is no ISR email yet. Source: project doc claude/LSM Branch Managers and
   Brandon's notes, Dec 8 2026. Add an ISR email here as soon as you have it. */
const PCE_TO = {
  "Denton":        {isr: "kayde@lsmop.com", bm: "tommy@lsmop.com"},
  "Colleyville":   {isr: "", bm: "jose@lsmop.com"},
  "Keller":        {isr: "", bm: "erik@lsmop.com"},
  "Burleson":      {isr: "", bm: "david@lsmop.com"},
  "Lewisville":    {isr: "", bm: "richard@lsmop.com"},
  "Renfro":        {isr: "", bm: "josh.vincent@lsmop.com"},
  "Farmers Branch":{isr: "", bm: "brad@lsmop.com"},
  "San Antonio":   {isr: "", bm: "brad@lsmop.com"},
  "Weatherford":   {isr: "kelsie@atsoutdoors.com", bm: "taylor@atsoutdoors.com"},
  "Springtown":    {isr: "", bm: "graham@atsoutdoors.com"},
  "Gatesville":    {isr: "gatesville@atsoutdoors.com", bm: "scott@atsoutdoors.com"},
  "Tyler":         {isr: "zach@atsoutdoors.com", bm: "tracey@atsoutdoors.com"},
  "Waco":          {isr: "", bm: "curtis@landscapesupplywaco.com"},
  "Shelbyville":   {isr: "nik@louisvilleotp.com", bm: "shane@louisvilleotp.com"},
  "Louisville":    {isr: "", bm: "kate@louisvilleotp.com"},
  "Naples":        {isr: "", bm: "adam@mowersinc.net"},
  "Lakeland":      {isr: "", bm: "clint@mowersinc.net"},
  "Belleview":     {isr: "", bm: "karen@mowersinc.net"},
  "Tampa":         {isr: "", bm: "des@mowersinc.net"},
  "Bradenton":     {isr: "", bm: "shawn@mowersinc.net"},
  "Sarasota":      {isr: "", bm: "paul@mowersinc.net"},
  "Lake Hamilton": {isr: "", bm: "sheri@mowersinc.net"},
  "Waynesboro":    {isr: "", bm: "ashleyp.tope@gmail.com"},
  "Augusta":       {isr: "", bm: "jamie@outdoorequipmentga.com"}
};

function pceInstall(){
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === "pceDaily").forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger("pceDaily").timeBased().everyDays(1).atHour(7).inTimezone("America/Chicago").create();
}
function pceDaily(){ pceRun_(false); }
function pceTest(){ pceRun_(true); }

function pceRun_(test){
  const props = PropertiesService.getScriptProperties();
  const last = test ? "" : (props.getProperty("PCE_LAST") || "");
  const today = Utilities.formatDate(new Date(), "America/Chicago", "yyyy-MM-dd");
  const j = JSON.parse(UrlFetchApp.fetch(PCE_URL + "?t=" + Date.now(), {muteHttpExceptions: true}).getContentText());
  const rows = (j.changes || []).filter(r => test ? r.d >= pceDaysAgo_(2) : (r.d > last && r.d <= today));
  const by = {};
  rows.forEach(r => (by[r.store] = by[r.store] || []).push(r));
  Object.keys(by).sort().forEach(st => {
    const who = PCE_TO[st] || {isr: "", bm: ""}, to = test ? PCE_CC : (who.isr || who.bm || PCE_CC);
    const L = by[st], n = k => L.filter(r => r.kind === k);
    const price = L.filter(r => r.kind === "price" || r.kind === "hidden"), fin = n("finance"), nw = n("new"), off = n("off");
    const link = r => `<a href="${PCE_DT}#${r.id}">${pceEsc_(r.brand + " " + (r.model || r.name))}</a>, unit ${pceEsc_(r.unit)}`;
    const amt = r => r.hidden || r.kind === "hidden" ? "below MAP, see the DT for the price" : `${pceEsc_(r.from || "?")} to ${pceEsc_(r.to || "?")}`;
    const sec = (title, list, line) => list.length ? `<h3 style="margin:16px 0 6px">${title} (${list.length})</h3><ul>${list.map(r => `<li style="margin-bottom:6px">${line(r)}</li>`).join("")}</ul>` : "";
    const html = `<div style="font-family:Arial,sans-serif;font-size:14px;color:#121212">
      ${test ? `<p style="background:#FFF6D6;padding:8px"><b>Test copy for Brandon.</b> The real one goes to ${pceEsc_(who.isr || who.bm || "nobody yet")}.</p>` : ""}
      <p>Good morning ${pceEsc_(st)} team. Here is what changed on the digital tags. Tap a unit to open it, then tap Print this tag and swap the paper tag.</p>
      ${sec("Prices that changed", price, r => `${link(r)}: ${amt(r)}. <i>${pceEsc_(r.why)}</i>`)}
      ${sec("Payments or financing that changed", fin, r => `${link(r)}: ${pceEsc_(r.pfrom || "?")} to ${pceEsc_(r.pto || "?")} a month. <i>${pceEsc_(r.why)}</i>`)}
      ${sec("New units to tag", nw, r => `${link(r)}${r.hidden ? " (below MAP, see the DT)" : r.to ? ": " + pceEsc_(r.to) : ""}`)}
      ${sec("Off the DT. Pull the paper tag", off, r => `${pceEsc_(r.brand + " " + (r.model || r.name))}, unit ${pceEsc_(r.unit)}. Sold, transferred or returned. If it is still on your floor, reply and tell Brandon.`)}
      <p style="color:#555;font-size:12px;margin-top:18px">MAP rule: a price marked below MAP is for the store only. Never post, text or email it to a customer. Reasons are read from the DT data, so if one looks wrong, reply and Brandon will fix it.</p></div>`;
    MailApp.sendEmail({to, cc: test ? "" : PCE_CC, subject: `${st}: DT price changes ${pceNice_(today)}`, htmlBody: html, name: "Spark Digital Tags"});
  });
  if (!test) props.setProperty("PCE_LAST", today);
}
function pceDaysAgo_(n){ return Utilities.formatDate(new Date(Date.now() - n * 864e5), "America/Chicago", "yyyy-MM-dd"); }
function pceNice_(d){ const p = d.split("-"); return Number(p[1]) + "/" + Number(p[2]); }
function pceEsc_(s){ return String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])); }
