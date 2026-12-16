/* STAGED, NOT INSTALLED (Brandon Dec 15 2026): "This is on the unit" log for printed tags.
   Add as a new file in the Apps Script project "Spark Tag Locations" (Extensions > Apps Script from the Sheet
   "Spark Tag Location PINs"). It does nothing until one line is added to the existing request router, AFTER the existing
   store PIN and personal code check that the "placed" action already uses:

       if (p.action === "onunit") return <your json reply helper>(onUnitLog_(p, <the signed in person that check returns>));

   That check's function names are not in the DT repo, so the line above is written by whoever opens Code.gs. Never call
   onUnitLog_ before the PIN and code check: it trusts "who".

   Each press appends one row to the tab "On Unit Log" (made on first use, team only, never published):
   server time (ISO, set here, not by the phone), store, unit, name, role, code, and the DT unit id if sent.
   Returns {ok:true, at:<server ISO time>, by:<first name>}. Nothing public reads this tab. */

function onUnitLog_(p, who){
  if (!who || !who.name) return {ok:false, error:"signin"};
  const store = String(p.store || "").slice(0, 40), unit = String(p.unit || "").replace(/[^0-9A-Za-z-]/g, "").slice(0, 20);
  if (!store || !unit) return {ok:false, error:"badunit"};
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = ss.getSheetByName("On Unit Log") || (function(){ const s = ss.insertSheet("On Unit Log"); s.appendRow(["Server time", "Store", "Unit", "Name", "Role", "Code", "Note"]); s.setFrozenRows(1); return s; })();
  const at = new Date();
  const lock = LockService.getScriptLock(); lock.waitLock(5000);
  try { sh.appendRow([at.toISOString(), store, unit, String(who.name), String(who.role || ""), String(who.code || ""), "This is on the unit"]); }
  finally { lock.releaseLock(); }
  return {ok:true, at:at.toISOString(), by:String(who.name).split(" ")[0]};
}
