#!/usr/bin/env node
/* build_dataset.mjs — splice a roster JSON into the family-tree page.
 *
 * Usage: node build_dataset.mjs <roster.json> <index.html> [--out <file>]
 *        (default: rewrite <index.html> in place)
 *
 * Regenerates the two marked regions of family-tree/index.html:
 *   GENERATED:PEOPLE  var TIER_LABEL / GROUPS / PEOPLE
 *   GENERATED:GRAPH   var VITALS / DOCIMG / FAMS / GT_DESCENT /
 *                     GT_XREF_CHILD / GT_XREF_SPOUSE / GT_LINES
 * from the roster format documented in family-tree/IMPORT-SPEC.md.
 * Everything outside the markers (prose sections, designs, engine) is
 * left byte-for-byte untouched.
 *
 * Validation is fail-fast: any error aborts before anything is written.
 * Facts given as objects ({text, tier, sources}) are flattened to their
 * text for the page (the page stores fact strings); the per-fact tier /
 * source metadata stays in the roster, which is the archival format.
 */
import { readFileSync, writeFileSync } from "node:fs";

const args = process.argv.slice(2);
const outIdx = args.indexOf("--out");
const outPath = outIdx >= 0 ? args[outIdx + 1] : null;
const positional = args.filter((a, i) => outIdx < 0 || (i !== outIdx && i !== outIdx + 1));
const [rosterPath, pagePath] = positional;
if (!rosterPath || !pagePath) {
  console.error("usage: build_dataset.mjs <roster.json> <index.html> [--out <file>]");
  process.exit(2);
}

const roster = JSON.parse(readFileSync(rosterPath, "utf8"));
const errors = [], warnings = [];
const err = (m) => errors.push(m);
const warn = (m) => warnings.push(m);

/* ---------------- validation ---------------- */
const TIERS = new Set(["verified", "account", "hypothesis"]);
if (roster.rosterVersion !== 1) err(`rosterVersion must be 1, got ${roster.rosterVersion}`);
const people = roster.people || [];
const byIdRoster = new Map();
for (const p of people) {
  if (!p.id || !/^[a-z0-9][a-z0-9-]*$/.test(p.id)) err(`bad person id: ${JSON.stringify(p.id)}`);
  if (byIdRoster.has(p.id)) err(`duplicate person id: ${p.id}`);
  byIdRoster.set(p.id, p);
  if (!Number.isInteger(p.group) || p.group < 0 || p.group >= (roster.groups || []).length)
    err(`${p.id}: group ${p.group} out of range`);
  for (const t of p.tiers || []) if (!TIERS.has(t)) err(`${p.id}: unknown tier ${JSON.stringify(t)}`);
  if (!(p.tiers || []).length) err(`${p.id}: no tiers — every person needs an evidence tier`);
  // Living-people rule (IMPORT-SPEC.md): names + years only.
  if (p.living === true) {
    const v = p.vitals || {};
    if (v.d || v.dp) err(`${p.id}: marked living but has death data (${v.d || ""} ${v.dp || ""})`);
    if (v.b && !/^(about\s+)?\d{4}([–-]\d{2,4})?$/.test(v.b.trim()))
      err(`${p.id}: marked living but birth is not year-only: ${JSON.stringify(v.b)}`);
    if (v.bp) warn(`${p.id}: marked living but has a birth place — names + years only`);
    if (p.dates && /(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d/.test(p.dates))
      err(`${p.id}: marked living but the dates line gives a full birth date`);
  }
  for (const f of p.facts || []) {
    if (typeof f === "object" && f !== null) {
      if (!f.text) err(`${p.id}: fact object without text`);
      if (f.tier && !TIERS.has(f.tier)) err(`${p.id}: fact with unknown tier ${JSON.stringify(f.tier)}`);
      if (f.tier && !(p.tiers || []).includes(f.tier))
        warn(`${p.id}: a fact is tiered ${f.tier} but the person's tiers are [${(p.tiers || []).join(", ")}]`);
    }
  }
}
const famIds = new Set();
for (const f of roster.families || []) {
  if (famIds.has(f.id)) err(`duplicate family id: ${f.id}`);
  famIds.add(f.id);
  if (![0, 1].includes(f.component)) err(`${f.id}: component must be 0 (main) or 1 (Montedoro hypothesis)`);
  for (const id of f.partners) if (!byIdRoster.has(id)) err(`${f.id}: partner ${id} is not in the roster`);
  const seenChild = new Set();
  for (const c of f.children || []) {
    if (!byIdRoster.has(c.child)) err(`${f.id}: child ${c.child} is not in the roster`);
    if (seenChild.has(c.child)) err(`${f.id}: child ${c.child} listed twice`);
    seenChild.add(c.child);
    if (c.via !== null && c.via !== undefined && !f.partners.includes(c.via))
      err(`${f.id}: child ${c.child} has via=${c.via}, who is not a partner of this family`);
    if (!["solid", "dashed"].includes(c.style)) err(`${f.id}: child ${c.child} style must be solid|dashed`);
  }
}
for (const [pid, fid] of Object.entries(roster.descent || {})) {
  if (!byIdRoster.has(pid)) err(`descent: ${pid} is not in the roster`);
  if (!famIds.has(fid)) err(`descent: family ${fid} does not exist`);
  const fam = (roster.families || []).find((f) => f.id === fid);
  if (fam && !fam.partners.includes(pid)) warn(`descent: ${pid} is not a partner of ${fid}`);
}
for (const x of roster.xrefChildren || []) {
  if (!byIdRoster.has(x.child)) err(`xrefChildren: ${x.child} is not in the roster`);
  if (!famIds.has(x.family)) err(`xrefChildren: family ${x.family} does not exist`);
}
for (const x of roster.xrefSpouses || []) {
  if (!byIdRoster.has(x.a) || !byIdRoster.has(x.b)) err(`xrefSpouses: ${x.a}/${x.b} not both in the roster`);
}
for (const [line, ids] of Object.entries(roster.lines || {}))
  for (const id of ids) if (!byIdRoster.has(id)) err(`lines.${line}: ${id} is not in the roster`);
for (const g of roster.conflictGroups || []) {
  for (const m of g.members || []) if (!byIdRoster.has(m)) err(`conflictGroup ${g.id}: member ${m} is not in the roster`);
  if ((g.members || []).length < 2) err(`conflictGroup ${g.id}: needs at least 2 members`);
}
// Reachability: a family registered as someone's descent family is placed
// by the chart engine only when that person appears as a child somewhere.
// A descent family whose head is nobody's child is unreachable and its
// partners/children silently drop out of the chart — warn loudly.
{
  const childSet = new Set();
  for (const f of roster.families || []) (f.children || []).forEach((c) => childSet.add(c.child));
  (roster.xrefChildren || []).forEach((x) => childSet.add(x.child));
  for (const [pid, fid] of Object.entries(roster.descent || {}))
    if (!childSet.has(pid))
      warn(`descent family ${fid} is unreachable: its head ${pid} is not a child in any family, so ${fid}'s partners and children will not appear in the chart`);
}
// Placed check (informational): people in no family and no xref land in the
// page's "Not yet placed" tray — legitimate, but say so.
{
  const placed = new Set();
  for (const f of roster.families || []) {
    f.partners.forEach((id) => placed.add(id));
    (f.children || []).forEach((c) => placed.add(c.child));
  }
  (roster.xrefChildren || []).forEach((x) => placed.add(x.child));
  const unplaced = people.filter((p) => !placed.has(p.id)).map((p) => p.id);
  if (unplaced.length) warn(`not placed in any family (will show in the "Not yet placed" tray): ${unplaced.join(", ")}`);
}

if (errors.length) {
  console.error("BUILD FAILED — " + errors.length + " error(s):");
  errors.forEach((e) => console.error("  ERROR  " + e));
  warnings.forEach((w) => console.error("  warn   " + w));
  process.exit(1);
}

/* ---------------- emission ---------------- */
const q = (s) => JSON.stringify(String(s));
const qArr = (a) => "[" + a.map(q).join(",") + "]";

function emitPeopleRegion() {
  const out = [];
  out.push("var TIER_LABEL = { " +
    Object.entries(roster.tierLabels).map(([k, v]) => `${k}: ${q(v)}`).join(", ") + " };");
  out.push("var GROUPS = [");
  roster.groups.forEach((g, i) => out.push("  " + q(g) + (i < roster.groups.length - 1 ? "," : "")));
  out.push("];");
  out.push("var PEOPLE = [");
  let lastGroup = -1;
  people.forEach((p, pi) => {
    if (p.group !== lastGroup) {
      out.push(`/* ---------- Group ${p.group + 1}: ${roster.groups[p.group]} ---------- */`);
      lastGroup = p.group;
    }
    const head = `{ id:${q(p.id)}, name:${q(p.name)}, dates:${q(p.dates)}, rel:${q(p.rel)}, group:${p.group}, tiers:${qArr(p.tiers)}`;
    const parts = [head];
    if (p.body !== undefined) parts.push("  body:" + q(p.body));
    const tail = [];
    if (p.facts !== undefined)
      tail.push("facts:[" + p.facts.map((f) => q(typeof f === "object" && f !== null ? f.text : f)).join(",") + "]");
    if (p.addr !== undefined) tail.push("addr:" + qArr(p.addr));
    if (p.docs !== undefined)
      tail.push("docs:[" + p.docs.map((d) => "{t:" + q(d.t) + (d.u ? ", u:" + q(d.u) : "") + "}").join(",") + "]");
    if (p.conflicts !== undefined) tail.push("conflicts:" + qArr(p.conflicts));
    if (p.img !== undefined)
      tail.push("img:{src:" + q(p.img.src) + ", alt:" + q(p.img.alt) + ", caption:" + q(p.img.caption) + "}");
    if (tail.length) parts.push("  " + tail.join(", "));
    out.push(parts.join(",\n") + " }" + (pi < people.length - 1 ? "," : ""));
  });
  out.push("];");
  return out.join("\n");
}

const VITALS_ORDER = ["s", "b", "bp", "bf", "d", "dp", "tag"];
function emitGraphRegion() {
  const out = [];
  out.push("var VITALS = {");
  const withVitals = people.filter((p) => p.vitals);
  withVitals.forEach((p, i) => {
    const v = p.vitals;
    const keys = VITALS_ORDER.filter((k) => v[k] !== undefined);
    out.push("  " + q(p.id) + ":{" + keys.map((k) => `${k}:${q(v[k])}`).join(",") + "}" +
             (i < withVitals.length - 1 ? "," : ""));
  });
  out.push("};");
  const withImg = people.filter((p) => p.docImg);
  if (withImg.length) {
    out.push("var DOCIMG = {");
    withImg.forEach((p, i) => {
      const d = p.docImg;
      out.push("  " + q(p.id) + ":{src:" + q(d.src) + ",alt:" + q(d.alt) + ",cap:" + q(d.cap) + "}" +
               (i < withImg.length - 1 ? "," : ""));
    });
    out.push("};");
  } else {
    out.push("var DOCIMG = {};");
  }
  out.push("/* children entries: [childId, viaParentId|null, \"solid\"|\"dashed\"] */");
  out.push("var FAMS = [");
  (roster.families || []).forEach((f, i) => {
    const kids = (f.children || []).map((c) =>
      "[" + q(c.child) + "," + (c.via ? q(c.via) : "null") + "," + q(c.style) + "]").join(",");
    out.push(`  { id:${q(f.id)}, comp:${f.component}, partners:${qArr(f.partners)}, children:[${kids}] }` +
             (i < roster.families.length - 1 ? "," : ""));
  });
  out.push("];");
  out.push("var GT_DESCENT = { " +
    Object.entries(roster.descent || {}).map(([k, v]) => `${q(k)}:${q(v)}`).join(", ") + " };");
  out.push("var GT_XREF_CHILD = [ " +
    (roster.xrefChildren || []).map((x) => `{ child:${q(x.child)}, fam:${q(x.family)} }`).join(", ") + " ];");
  out.push("var GT_XREF_SPOUSE = [ " +
    (roster.xrefSpouses || []).map((x) => `{ a:${q(x.a)}, b:${q(x.b)}, label:${q(x.label)} }`).join(", ") + " ];");
  out.push("var GT_LINES = {");
  const lineEntries = Object.entries(roster.lines || {});
  lineEntries.forEach(([k, ids], i) => {
    out.push("  " + k + ":" + qArr(ids) + (i < lineEntries.length - 1 ? "," : ""));
  });
  out.push("};");
  return out.join("\n");
}

function splice(html, beginMarker, endMarker, generated) {
  const a = html.indexOf(beginMarker);
  if (a < 0) throw new Error("begin marker not found: " + beginMarker);
  const bodyStart = html.indexOf("\n", a) + 1;
  const b = html.indexOf(endMarker, bodyStart);
  if (b < 0) throw new Error("end marker not found: " + endMarker);
  return html.slice(0, bodyStart) + generated + "\n" + html.slice(b);
}

let html = readFileSync(pagePath, "utf8");
html = splice(html,
  "/* === GENERATED:PEOPLE:BEGIN",
  "/* === GENERATED:PEOPLE:END === */",
  emitPeopleRegion());
html = splice(html,
  "/* === GENERATED:GRAPH:BEGIN",
  "/* === GENERATED:GRAPH:END === */",
  emitGraphRegion());

writeFileSync(outPath || pagePath, html);
warnings.forEach((w) => console.error("warn: " + w));
console.log(`built ${people.length} people, ${(roster.families || []).length} families -> ${outPath || pagePath}` +
            (warnings.length ? ` (${warnings.length} warning(s))` : ""));
