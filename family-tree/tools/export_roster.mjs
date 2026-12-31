#!/usr/bin/env node
/* export_roster.mjs — export the family-tree page's embedded dataset to roster JSON.
 *
 * Usage: node export_roster.mjs <family-tree/index.html> <roster.json>
 *
 * The page keeps its dataset in two JS regions of family-tree/index.html:
 *   A) var TIER_LABEL / GROUPS / PEOPLE        (person records)
 *   B) var VITALS / DOCIMG / FAMS / GT_DESCENT / GT_XREF_CHILD /
 *      GT_XREF_SPOUSE / GT_LINES               (graph structures)
 * This tool evaluates exactly those two regions in a VM sandbox (no DOM,
 * no page code runs) and writes the roster format documented in
 * family-tree/IMPORT-SPEC.md. build_dataset.mjs performs the inverse.
 */
import { readFileSync, writeFileSync } from "node:fs";
import vm from "node:vm";

const [pagePath, outPath] = process.argv.slice(2);
if (!pagePath || !outPath) {
  console.error("usage: export_roster.mjs <index.html> <roster.json>");
  process.exit(2);
}
const html = readFileSync(pagePath, "utf8");

function sliceBetween(startAnchor, endAnchor) {
  const a = html.indexOf(startAnchor);
  if (a < 0) throw new Error("start anchor not found: " + startAnchor);
  const b = html.indexOf(endAnchor, a + startAnchor.length);
  if (b < 0) throw new Error("end anchor not found: " + endAnchor);
  return html.slice(a, b);
}

const chunkA = sliceBetween("var TIER_LABEL", "/* ---------- Tree at a glance");
const chunkB = sliceBetween("var VITALS", "var GT_FAMBYID");

const ctx = {};
vm.createContext(ctx);
vm.runInContext(chunkA + "\n" + chunkB, ctx, { filename: "page-dataset.js" });

const { TIER_LABEL, GROUPS, PEOPLE, VITALS, DOCIMG, FAMS, GT_DESCENT,
        GT_XREF_CHILD, GT_XREF_SPOUSE, GT_LINES } = ctx;

const people = PEOPLE.map((p) => {
  const r = {
    id: p.id, name: p.name, dates: p.dates, rel: p.rel,
    group: p.group, tiers: p.tiers.slice(),
  };
  if (p.body !== undefined) r.body = p.body;
  if (p.facts !== undefined) r.facts = p.facts.slice();
  if (p.addr !== undefined) r.addr = p.addr.slice();
  if (p.docs !== undefined) r.docs = p.docs.map((d) => ({ ...d }));
  if (p.conflicts !== undefined) r.conflicts = p.conflicts.slice();
  if (p.img !== undefined) r.img = { ...p.img };
  if (VITALS[p.id]) r.vitals = { ...VITALS[p.id] };
  if (DOCIMG[p.id]) r.docImg = { ...DOCIMG[p.id] };
  // Person-level evidence roll-up. The page stores only the tier list;
  // per-fact source counts are not recoverable from it, so they export
  // as null (unknown). A handover roster (IMPORT-SPEC.md) fills them in.
  r.evidence = { sourceCount: null };
  return r;
});

// Orphan check: VITALS/DOCIMG keys with no matching person are a data bug.
const ids = new Set(PEOPLE.map((p) => p.id));
const orphans = [...Object.keys(VITALS), ...Object.keys(DOCIMG)].filter((k) => !ids.has(k));
if (orphans.length) throw new Error("VITALS/DOCIMG entries with no person: " + orphans.join(", "));

const roster = {
  rosterVersion: 1,
  tierLabels: TIER_LABEL,
  groups: GROUPS.slice(),
  people,
  families: FAMS.map((f) => ({
    id: f.id,
    component: f.comp,
    partners: f.partners.slice(),
    children: f.children.map((c) => ({ child: c[0], via: c[1], style: c[2] })),
  })),
  descent: { ...GT_DESCENT },
  xrefChildren: GT_XREF_CHILD.map((x) => ({ child: x.child, family: x.fam })),
  xrefSpouses: GT_XREF_SPOUSE.map((x) => ({ a: x.a, b: x.b, label: x.label })),
  lines: Object.fromEntries(Object.entries(GT_LINES).map(([k, v]) => [k, v.slice()])),
  conflictGroups: [],
};

writeFileSync(outPath, JSON.stringify(roster, null, 2) + "\n");
console.log(`exported ${people.length} people, ${roster.families.length} families -> ${outPath}`);
