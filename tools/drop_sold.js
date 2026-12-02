/* Drop sold or transferred units from the DT (Brandon Dec 2 2026, from ISR Kayde's feedback).
   Give it the latest in stock report (CSV) from Jonah or the DMS. Any DT unit at a store in that report whose unit
   number is no longer listed is treated as gone (sold, transferred or returned) and is removed from the DT, its AGING,
   FIRE_AGE and CCX entries, its locked tag in t/, then the u/ link pages and Marketplace feeds are rebuilt.
   Only stores that appear in the report are checked, so a Texas only report never touches Florida.

   Usage:
     node tools/drop_sold.js <stock.csv>           dry run, lists what would drop
     node tools/drop_sold.js <stock.csv> --apply   removes them and rebuilds
   The CSV needs a unit column (header Unit, Unit ID, Unit #, Stock or Stock #) and a store column
   (header Store, Location, Loc or Branch). Store names must match the DT store names (Denton, Keller, ...). */
const fs = require("fs"), path = require("path"), { execSync } = require("child_process");
const root = path.join(__dirname, "..");
const [csvPath, flag] = process.argv.slice(2);
if (!csvPath) { console.log("Usage: node tools/drop_sold.js <stock.csv> [--apply]"); process.exit(1); }

const parseCSV = t => { const rows = []; let row = [], f = "", q = false;
  for (let i = 0; i < t.length; i++) { const c = t[i];
    if (q) { if (c === '"' && t[i + 1] === '"') { f += '"'; i++; } else if (c === '"') q = false; else f += c; }
    else if (c === '"') q = true; else if (c === ",") { row.push(f); f = ""; }
    else if (c === "\n" || c === "\r") { if (c === "\r" && t[i + 1] === "\n") i++; row.push(f); rows.push(row); row = []; f = ""; }
    else f += c; }
  if (f || row.length) { row.push(f); rows.push(row); } return rows.filter(r => r.some(x => x.trim())); };
const rows = parseCSV(fs.readFileSync(csvPath, "utf8"));
const head = rows[0].map(h => h.trim().toLowerCase());
const ui = head.findIndex(h => /^(unit|unit id|unit #|unit no|stock|stock #|stock no)$/.test(h));
const si = head.findIndex(h => /^(store|location|loc|branch)$/.test(h));
if (ui < 0 || si < 0) { console.log("Could not find the unit and store columns. Headers: " + rows[0].join(" | ")); process.exit(1); }
const norm = s => String(s || "").trim().toLowerCase();
const inStock = new Set(), stores = new Set();
for (const r of rows.slice(1)) { const st = norm(r[si]), un = String(r[ui] || "").trim().replace(/\.0$/, ""); if (st && un) { stores.add(st); inStock.add(st + "|" + un); } }

const ip = path.join(root, "index.html"); let s = fs.readFileSync(ip, "utf8");
const m = s.match(/const DATA = (\{.*?\});\n/s); const D = JSON.parse(m[1]);
const gone = D.units.filter(u => stores.has(norm(u.store)) && !inStock.has(norm(u.store) + "|" + String(u.unit)));
const byStore = {}; gone.forEach(u => (byStore[u.store] = byStore[u.store] || []).push(u));
console.log(`Report covers ${stores.size} stores, ${inStock.size} units. ${gone.length} DT units are not in it:`);
for (const [st, us] of Object.entries(byStore)) { console.log(`\n${st} (${us.length})`); us.forEach(u => console.log(`  ${u.unit}  ${u.brand} ${u.model}  SN ${u.serial}${u.fire ? "  Fire Sale" : ""}`)); }
if (flag !== "--apply") { console.log("\nDry run. Add --apply to remove them."); process.exit(0); }

const ids = new Set(gone.map(u => u.id));
D.units = D.units.filter(u => !ids.has(u.id));
s = s.slice(0, m.index) + "const DATA = " + JSON.stringify(D) + ";\n" + s.slice(m.index + m[0].length);
const esc = x => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
for (const id of ids) { s = s.replace(new RegExp(`"${esc(id)}":\\[[^\\]]*\\],?`, "g"), "").replace(new RegExp(`"${esc(id)}":\\d+,?`, "g"), ""); }
fs.writeFileSync(ip, s);
const tp = path.join(root, "t", "index.json");
if (fs.existsSync(tp)) { const T = JSON.parse(fs.readFileSync(tp, "utf8")); for (const id of ids) { delete T[id]; const f = path.join(root, "t", id + ".bin"); if (fs.existsSync(f)) fs.unlinkSync(f); } fs.writeFileSync(tp, JSON.stringify(T)); }
execSync("node tools/gen_links.js && node tools/meta_feed.js", { cwd: root, stdio: "inherit" });
console.log(`\nRemoved ${ids.size} units. Review with git diff, then commit and push to main.`);
