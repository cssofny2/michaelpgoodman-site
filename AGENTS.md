# AGENTS.md

Canonical agent instructions for this repository (Antigravity/Gemini, Copilot,
Claude Code, Codex, Cursor and similar). `GEMINI.md`, `CLAUDE.md` and
`.github/copilot-instructions.md` are pointers to this file — if they ever
disagree with it, this file wins and the pointer is the bug. Humans: see
[README.md](README.md) for the site overview.

## What this repository is

The public personal/business website of Michael P. Goodman, served at
https://michaelpgoodman.com from the repository root by Cloudflare Workers
Static Assets (`wrangler.jsonc`). There is no deploy build command: **every
file not listed in `.assetsignore` is published**, and merging to `main`
deploys to production automatically.

## Owner gates (Mike, 2026-12-20; phone/identity/ElevateAI updated 2026-12-21) — non-negotiable

- **Canonical title, identical everywhere:** "Fractional CTO & AI Systems
  Architect". Infrastructure/automation are specialties, not alternate titles.
- **Public business phone: 585-748-0966.** Never publish Mike's private cell
  number anywhere — pages, schema, metadata, commits or PR text.
- **Identity (only these):** GitHub `cssofny2` (never `cssnewyork`), LinkedIn
  `https://www.linkedin.com/in/michaelpgoodman-ny/`, ORCID
  `0009-0008-3796-5857`.
- **Fields Of Green:** Mike's brother Scott Goodman owns it. Mike created its
  website; that is his only association.
  Never claim ownership, operation, employment or affiliation. Portfolio
  credit as website creator only.
- **SPHERE Research, LLC** is always the full legal name (never shorten the
  organization to "SPHERE" in formal copy). It is pre-results: $0 raised,
  no lab, no measurements, apparatus planned, not built. Never invent
  results, partners,
  testimonials, funding or statistics for it or for Mike.
- SPHERE geometry is frozen (2026-12-19): 4 in / 101.6 mm OD thin hollow
  copper sphere, 1.5875 mm (1/16 in) wall, breathing mode estimated ~20–21 kHz;
  the exact frequency is open pending modal survey. Do not revive the dropped
  >230 kHz criterion or 9.2 mm shell as current design.
- No Bashar, channeling or teleportation references in public copy.
- CSSNY (Computer Service Specialists of New York, LLC) is active; Mike is
  President 2014–present (never "former President" or "2014–2024"). B2B only,
  service-area only: no consumer repair, no customer-facing office address
  (never 115 Metro Park or a `streetAddress` for Mike/CSSNY), hours by
  appointment only.
- **ElevateAI Academy gate:** 1:1 coaching $175/hr; private half-day from
  $1,750, full-day from $3,500; planned mini-courses $49–$79, flagship
  $199–$299, live cohort $595–$895 are waitlist/inquiry only. No fake
  checkout, no certification, no guaranteed outcomes/savings/income.
- **No spend, purchases, outreach, message sends, filings or publication**
  beyond the approved branch → PR → verify → merge flow, without Mike's
  approval for that specific action. Paid runs only under a cap Mike sets for
  that job; state cap and projected cost before, actual cost after.
- Style: brisk, direct, fact-based. Short sentences. No fluff, no
  sugar-coating. Label speculation as speculation.

## Golden rules

1. **Never commit directly to `main`.** Branch, open a PR, verify, then merge.
   Merging publishes; treat it as the publication gate.
2. **Keep repository-only files private.** Any new file that is not part of
   the website (agent instructions, docs, scripts, configs) goes in
   `.assetsignore` in the same PR.
3. **Do not hand-edit generated output.** Homepage changelog/footer version
   come from `assets/data/changelog.json` via `scripts/build_changelog.py`;
   project pages via `scripts/build_projects.py`. Edit the source, rerun the
   generator, commit both. `--check` modes must pass.
4. **Never submit the site's forms**, in tests or otherwise. Intercept instead.
5. **No secrets.** No tokens, keys, passwords or personal data in files,
   commits or PR descriptions. Credentials live in the platform secret stores.
6. Do not edit `.github/workflows/` or repository settings unless the task
   explicitly assigns that scope.

## SEO rules

- No scaled/thin programmatic content. Every page must earn its place with
  substantive, accurate, non-duplicated content; when in doubt, improve an
  existing page instead of adding one.
- **No `FAQPage` schema.** FAQ content may exist as visible copy only.
- Canonical URL, sitemap entry, title/description and JSON-LD must agree on
  every page: exactly one `<h1>`, unique title and meta description,
  self-referencing canonical, parseable schema, URL present in `sitemap.xml`
  (and removed from it if the page goes away). `robots.txt` points to the
  sitemap; never add `noindex` or crawl blocks without explicit instruction.
- Identity facts (title, phone, organizations) must match the owner gates
  above in visible copy, schema, `llms.txt` and metadata alike.

## Checking your work

From the repository root:

```sh
python3 scripts/check_site.py
python3 scripts/build_changelog.py --check
python3 scripts/build_projects.py --check
```

Post-deployment audit (needs `scripts/audit-requirements.txt` installed):
`python3 audit_deployment.py`.

Verify build/checks **and the live rendered result** before claiming done:
after merge, confirm production returns 200 and the changed content is
actually rendered on https://michaelpgoodman.com (check mobile ~390 px and
desktop ~1440 px for visual changes; no horizontal scrolling). Built is not
proven. State what you verified and what you could not.

## Pull requests

- Short, descriptive, imperative commit messages.
- PR body: what changed, why, checks actually run with results, live
  verification after merge, and anything left undone. Never claim a check
  passed unless it was executed successfully.
