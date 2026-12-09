/* NSDFW Hold Alarm (Brandon Dec 8 2026). Proof of concept.
   Holds and prequalify clicks that come from an NSDFW Facebook post go to Brandon ONLY, never the store.
   Each new hold pushes to Brandon's phone through the ntfy app and repeats every 5 minutes until he taps "Got it".

   Setup (Brandon does these, Claude never signs in or deploys):
   1. Go to https://script.google.com/home/start and click New project. Name it "NSDFW Alarm".
   2. Paste this whole file over the starter code. Save.
   3. Run setup() once. Approve the Google permission prompt (it asks to use a Sheet, send web requests and run on a timer).
      setup() makes a private Sheet named "NSDFW Holds" in your Drive, picks a secret ntfy topic, and starts the 5 minute timer.
      Open View > Logs (or Executions) to see the topic name it picked.
   4. Deploy > New deployment > type Web app > Execute as: Me > Who has access: Anyone > Deploy. Copy the Web app URL and paste it to Claude.
      Claude puts that URL in the DT as NSDFW_API. Until then, NSDFW holds still go to the store like any other hold.
   5. On your phone install ntfy (Android: https://play.google.com/store/apps/details?id=io.heckel.ntfy ,
      iPhone: https://apps.apple.com/us/app/ntfy/id1625396347 ), tap +, and subscribe to the topic from step 3.
      In the topic's settings set priority alerts to make sound and turn on "keep alerting" if offered.
   6. Run testAlarm(). Your phone should buzz with a TEST alert. Tap Got it to stop the repeats.

   Privacy: the push itself carries no customer name or phone. It links to a one time page (secret token) that shows the details.
   Nothing here is ever sent to the store, Spark email, or anyone but Brandon. */

const P = PropertiesService.getScriptProperties();
const REPEAT_MIN = 5;          // Brandon: every 5 minutes until acknowledged
const MAX_REPEATS = 96;        // safety stop after 8 hours of repeats

function setup(){
  if (!P.getProperty("TOPIC")) P.setProperty("TOPIC", "nsdfw-" + Utilities.getUuid().replace(/-/g, "").slice(0, 20));
  if (!P.getProperty("SHEET")) { const ss = SpreadsheetApp.create("NSDFW Holds"); ss.getSheets()[0].setName("Holds")
      .appendRow(["When", "Token", "Kind", "Page", "Store", "Unit", "Model", "Name", "Phone", "Email", "Contact by", "Acked", "Acked at", "Pushes"]);
    P.setProperty("SHEET", ss.getId()); }
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger("repeatAlarms").timeBased().everyMinutes(REPEAT_MIN).create();
  Logger.log("ntfy topic: " + P.getProperty("TOPIC") + "   Sheet: https://docs.google.com/spreadsheets/d/" + P.getProperty("SHEET"));
}

const sheet = () => SpreadsheetApp.openById(P.getProperty("SHEET")).getSheetByName("Holds");
const appUrl = () => ScriptApp.getService().getUrl();

// The DT posts here (form encoded) when a customer who came from an NSDFW post submits Hold this unit, or taps Prequalify.
function doPost(e){
  const q = Object.assign({}, (e && e.parameter) || {});
  try { if (e && e.postData && e.postData.contents) new URLSearchParams(e.postData.contents).forEach((v, k) => q[k] = v); } catch(err){
    String((e.postData || {}).contents || "").split("&").forEach(kv => { const [k, v] = kv.split("="); if (k) q[decodeURIComponent(k)] = decodeURIComponent((v || "").replace(/\+/g, " ")); }); }
  const kind = q.kind === "prequal" ? "Prequalify click" : "Hold";
  const tok = Utilities.getUuid().replace(/-/g, "");
  sheet().appendRow([new Date(), tok, kind + (q.test ? " (TEST)" : ""), q.src || "", q.store || "", q.unit || "", q.model || "",
    q.name || "", q.phone || "", q.email || "", q.pref || "", "", "", 0]);
  push_(tok);
  return ContentService.createTextOutput(JSON.stringify({ok: true})).setMimeType(ContentService.MimeType.JSON);
}

// Got it link and details page. GET ?ack=<token> marks it acknowledged; GET ?t=<token> shows the details.
function doGet(e){
  const q = (e && e.parameter) || {}, tok = q.ack || q.t || "";
  const sh = sheet(), v = sh.getDataRange().getValues(), i = v.findIndex(r => r[1] === tok);
  if (!tok || i < 1) return HtmlService.createHtmlOutput("<p style='font:18px system-ui'>Not found.</p>");
  if (q.ack && !v[i][11]) { sh.getRange(i + 1, 12, 1, 2).setValues([["yes", new Date()]]); }
  const r = sh.getRange(i + 1, 1, 1, 14).getValues()[0], esc = s => String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"}[c]));
  return HtmlService.createHtmlOutput(`<div style="font:18px system-ui;max-width:520px;margin:20px auto">
    <h2>${r[11] ? "Got it. Alarm stopped." : "NSDFW " + esc(r[2])}</h2>
    <p><b>${esc(r[7])}</b><br>${esc(r[8])}<br>${esc(r[9])}<br>Contact by: ${esc(r[10])}</p>
    <p>${esc(r[4])} unit ${esc(r[5])}<br>${esc(r[6])}<br>From Page code: ${esc(r[3])}</p>
    ${r[11] ? "" : `<p><a href="${appUrl()}?ack=${tok}" style="display:block;text-align:center;padding:14px;background:#1F7A3A;color:#fff;border-radius:10px;text-decoration:none;font-weight:800">Got it</a></p>`}</div>`)
    .setTitle("NSDFW hold");
}

function push_(tok){
  const sh = sheet(), v = sh.getDataRange().getValues(), i = v.findIndex(r => r[1] === tok); if (i < 1) return;
  const r = v[i], n = (Number(r[13]) || 0) + 1, url = appUrl();
  UrlFetchApp.fetch("https://ntfy.sh/" + P.getProperty("TOPIC"), {method: "post", muteHttpExceptions: true,
    payload: `${r[2]} from an NSDFW post. ${r[4]} unit ${r[5]}. Tap to see the customer. Alert ${n}.`,
    headers: {"Title": "NSDFW " + r[2], "Priority": "urgent", "Tags": "rotating_light",
      "Click": `${url}?t=${tok}`, "Actions": `view, Got it, ${url}?ack=${tok}, clear=true`}});
  sh.getRange(i + 1, 14).setValue(n);
}

// Runs every 5 minutes: re-pushes every hold Brandon has not acknowledged yet.
function repeatAlarms(){
  const v = sheet().getDataRange().getValues();
  v.slice(1).forEach(r => { if (r[1] && !r[11] && (Number(r[13]) || 0) < MAX_REPEATS) push_(r[1]); });
}

function testAlarm(){
  doPost({parameter: {kind: "hold", test: "1", src: "nsdfw_agif", store: "TEST", unit: "0000", model: "TEST unit",
    name: "TEST only", phone: "", email: "", pref: "text"}});
}
