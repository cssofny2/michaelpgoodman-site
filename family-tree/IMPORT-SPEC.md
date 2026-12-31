# Family-tree import spec — Ancestry roster → michaelpgoodman.com/family-tree

This document is the contract between the Ancestry expansion session and the
website. The expansion session delivers **one roster JSON file**; everything
after that is mechanical:

```
node family-tree/tools/build_dataset.mjs <roster.json> family-tree/index.html
python3 scripts/check_site.py            # from the repo root
# preview, screenshot, branch → PR → verify → merge (repo AGENTS.md flow)
```

`build_dataset.mjs` regenerates only the two marked regions of
`family-tree/index.html` (`GENERATED:PEOPLE` and `GENERATED:GRAPH`) and
validates the roster first — any error aborts the build with nothing
written. `export_roster.mjs` performs the inverse (page → roster) and is
how the current roster was produced:
`~/workspace/family-tree-research/roster-current.json` (42 people) is the
worked example of everything below.

The transform was round-trip proven on the current dataset (export →
build → re-export is byte-stable at the data level, and the rebuilt page
renders identically: same 39 graph nodes / 37 edges / 3 tray entries,
identical profile panels, pixel-identical screenshots).

---

## 1. Roster format (version 1)

Top level:

| key | content |
|---|---|
| `rosterVersion` | `1` |
| `tierLabels` | `{ "verified": "Verified record", "account": "Paul's family account", "hypothesis": "Hypothesis — unverified" }` — copy verbatim from the current roster |
| `groups` | the 6 group labels, verbatim from the current roster (order is meaning) |
| `people` | array of person objects (§2) |
| `families` | array of family objects (§3) |
| `descent` | map: person id → id of the family that person heads as a partner (§3) |
| `xrefChildren` | `[{ "child": id, "family": famId }]` — a child drawn into a family they are not listed under (Bertha into f-anthony) |
| `xrefSpouses` | `[{ "a": id, "b": id, "label": "m. after 1946" }]` — a marriage drawn across the chart (second marriages) |
| `lines` | `{ "goodman": [ids], "scaccia": [ids], "zarcone": [ids] }` — membership of the three focus lines |
| `conflictGroups` | `[{ "id": "cg-…", "members": [ids], "note": "…" }]` — duplicate clusters (§5); may be `[]` |

### 2. Person object

| field | required | rule |
|---|---|---|
| `id` | yes | slug: `^[a-z0-9][a-z0-9-]*$`, unique. Duplicates get deterministic suffixes (§5) |
| `name` | yes | full display name as the page should show it |
| `dates` | yes | the one-line dates summary shown in lists (e.g. `"March 6, 1910, Rochester – November 3, 2001, Rochester"`); for living people, years only (§6) |
| `rel` | yes | one-line relationship statement (`"Son of …"`) |
| `group` | yes | index into `groups` (0–5). 4 = Montedoro hypothesis household only; 5 = kinship-unproven clusters |
| `tiers` | yes | non-empty subset of `verified` / `account` / `hypothesis`, mapped per §4 |
| `living` | yes for imported people | `true` / `false` / omit only for the pre-existing page people (already public) |
| `body` | yes | HTML, at least one `<p>`. May be a plain factual paragraph assembled from `rel` + `facts`; never invent narrative, motives, or detail the records do not state |
| `facts` | yes | array of strings, or of `{ "text", "tier", "sources" }` objects. Objects are flattened to `text` on build; the tier/sources metadata stays in the roster as the archive. Every fact must be traceable to the evidence in §4 |
| `addr` | no | array of address strings |
| `docs` | no | `[{ "t": title, "u": url? }]` — source links; URLs copied byte-for-byte |
| `conflicts` | no | array of strings; every unresolved conflict is stated here, never silently resolved (§5) |
| `img` | no | `{ "src", "alt", "caption" }` — document images only; no portraits of people |
| `vitals` | no | graph data: `{ "s", "b", "bp", "bf", "d", "dp", "tag" }` — `s` short name for the node, `b`/`d` birth/death, `bp`/`dp` places, `bf` full birth text when the short form would mislead, `tag` one-line stand-in when no dates exist. Transcribe only what the person's record states |
| `docImg` | no | `{ "src", "alt", "cap" }` — the document image shown in the graph detail panel |
| `evidence` | yes | `{ "sourceCount": <int or null> }` — number of records actually seen and attached for this person in the tree; `0` is a real value and drives §4 |

### 3. Families and relationships

A family: `{ "id": "f-…", "component": 0|1, "partners": [ids], "children": [{ "child": id, "via": id|null, "style": "solid"|"dashed" }] }`.

- `component` is `1` **only** for the Montedoro hypothesis component. The
  Montedoro line stays structurally separate: never add its people to a
  component-0 family, and never add main-line people to component 1.
- `partners` are listed in chart order; a third partner is a later spouse
  (see f-anthony's Bondi entry). A spouse with no children in this family
  still belongs here if the chart should join them.
- `children[].style`: `"solid"` when a record or the family account states
  the parentage outright; `"dashed"` when the link is census/household
  membership or inference (the chart draws it dashed and the legend says
  so). When in doubt, `dashed`.
- `children[].via`: the single parent's id when the dataset names only one
  parent for that child; otherwise `null` (both partners are the parents).
- `descent[personId] = familyId` means "this person heads that family as a
  partner". **Reachability rule (validator warns):** a descent family is
  placed by the chart only if its head appears as a child in some family
  (or as an `xrefChildren` child). Root families — families whose heads
  have no parents in the tree — must **not** have descent entries for
  their heads.
- A person in no family and no xref is legitimate: they land in the
  chart's "Not yet placed" tray with their full record one tap away.
- Second marriages that join two already-placed people go in
  `xrefSpouses`, not in a second family.

### 4. Evidence tiers — the mapping

The page's three labels are the whole vocabulary. Map by the strongest
thing actually seen:

| situation | tier |
|---|---|
| At least one record was **seen and attached** for this person in the expansion (census, SSDI, marriage index, obituary, burial record…) and the person's shown facts rest on it | `verified` |
| Known from Paul's page / Paul's family account, no record attached | `account` |
| Tree-only entry: appears in tree 179010231 (or another member tree) with **zero attached records** (`evidence.sourceCount: 0`), or identity/parentage asserted but unproven | `hypothesis` |
| Census-only person (in a household in a census, nothing else) | `verified` for the census facts themselves, with the child link `dashed` and a fact line stating the census basis — the Concetta precedent. If even the household placement is inferred, `hypothesis` |

Rules that follow:

- Zero-source people **must** carry `hypothesis` — never borrow `account`
  (that label means Paul's own account) and never `verified`.
- A `hypothesis` person outside the Montedoro line must carry a `facts`
  line naming the provenance, e.g. `"Listed in the 2021 family tree
  (179010231); no record attached yet."` The dashed-purple chart styling
  reads as "unverified", which is the point; group placement stays with
  the person's actual line (not group 4 unless they are Montedoro).
- Per-fact tiers in fact objects may differ from the person's headline
  tier (a verified death date on an otherwise account-tier person); the
  person's `tiers` array lists every tier that applies, as the current
  roster does.
- AI-channel assertions (Grok/Gemini/member-tree hints) are leads, never
  evidence: they change nothing until a record is seen.

### 5. Duplicates and conflict groups

The old tree contains doubled people (two Anthony Zarcones, two
Josephines, two Christines, two Carls). **They are never merged.**

- Each duplicate is its own person entry with its own id. Suffix scheme:
  base slug + distinguishing birth year (`anthony-zarcone-1872`,
  `anthony-zarcone-1873`); if the year itself is the dispute, `-b`, `-c`.
- One `conflictGroups` entry per cluster: `{ "id": "cg-anthony-zarcone",
  "members": [...], "note": "…" }`.
- **Every member's `conflicts[]` must carry the caution in words** — the
  page renders `conflicts`, not `conflictGroups` (the group entry is the
  checklist that proves the caution was written). Pattern: `"Possibly the
  same man as Anthony Zarcone (b. 1873) — the records conflict and the two
  entries are kept separate, unmerged."`
- Chart placement: place only the record-stronger duplicate in a family
  as a child/partner. The weaker duplicate stays unplaced (tray) or in
  its own family grouping exactly as the tree has it, with its
  `conflicts` note pointing at the placed one. This keeps the chart from
  silently double-counting children.
- Same-name non-duplicates (the three distinct Carlo Zarcones) get the
  same `conflicts` cross-references; they are not a conflict group unless
  someone asserts they might be the same person.

### 6. Living people — names + years only

For every person with `living: true`, the validator enforces:

- `vitals.b` is a bare year or `about YYYY` — no month, no day;
- no `vitals.d` / `vitals.dp`, no `vitals.bp`;
- the `dates` line contains no full birth date;
- `facts`/`body` carry public facts only (the current page's standard:
  e.g. a business a person runs publicly), nothing private.

The pre-existing page people (Paul, Maureen, the sons) were published
with fuller detail by the family itself and are grandfathered; the rule
binds everyone the import adds.

### 7. What the expansion session hands over

1. `roster.json` — complete, not a delta: all ~190 people (the current
   42, carried over from `roster-current.json` and updated in place,
   plus everyone the expansion adds), all families, descent, xrefs,
   lines, conflict groups.
2. A short changelog: who was added, whose facts changed, which
   conflicts were found, and the before/after person count — the same
   itemization the expansion already reports.
3. Nothing else. No page edits, no image files (document images, if any
   new ones are approved, arrive as separate files under
   `family-tree/assets/` with `docImg`/`img` entries pointing at them).

### 8. After the handover (mechanical, in order)

1. `node family-tree/tools/build_dataset.mjs roster.json family-tree/index.html`
   — fix any validation errors at the roster, never by editing the page.
2. `python3 scripts/check_site.py` — family-tree must add no new issues.
3. Preview locally; screenshot the graph at 1440 and 390; spot-check
   three profiles against the changelog (one verified, one tree-only,
   one duplicate-cluster member).
4. Branch → PR → verify → merge per repo AGENTS.md. Merging publishes.

### 9. Scale behaviour (already built, for reference)

Above 80 placed people the chart folds collateral branches behind
"+ N more people" summary nodes (Mike's line — ancestors, their spouses,
and Mike's own family — always starts open; the Montedoro component
always starts open). Tapping a summary node, a person's "Fold/Expand this
branch" panel button, "Expand all branches", search, and panel
parent/spouse/child jumps all expand what they need automatically. At or
below 80 placed people nothing folds and the chart behaves exactly as
the original 42-person version.
