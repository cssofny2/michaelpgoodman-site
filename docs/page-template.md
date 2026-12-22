# Page Template (internal — do not publish as-is)

> **Canon header (2026-12-21) — applies to every page built from this template.**
> Title, identical everywhere: "Fractional CTO & AI Systems Architect".
> Public business phone: 585-748-0966 (never Mike's private cell).
> Identity: GitHub `cssofny2` (never `cssnewyork`), LinkedIn
> `michaelpgoodman-ny`, ORCID `0009-0008-3796-5857`.
> CSSNY is active, B2B only, service-area only, by appointment; Mike is
> President 2014–present. No office address, no `streetAddress` for Mike/CSSNY.
> Fields Of Green: brother Scott Goodman owns it; Mike created its website —
> website-creator portfolio credit only, no ownership/affiliation claim.
> SPHERE Research, LLC (full legal name): pre-results, no lab, $0 raised,
> apparatus planned not built; frozen geometry 101.6 mm OD thin hollow copper
> sphere, 1.5875 mm wall, ~20–21 kHz estimated breathing mode. Never revive
> >230 kHz / 150 mm / 9.2 mm as current design. No invented results, partners,
> testimonials, funding or statistics for SPHERE Research, LLC or Mike.
> No Bashar/channeling/teleportation in public copy. No `FAQPage` schema.

Use for a new hand-maintained page. Prefer improving an existing page over
adding a thin one; no scaled/thin programmatic content.

## Checklist before PR

- [ ] Exactly one `<h1>`; unique title and meta description.
- [ ] Self-referencing canonical; URL added to `sitemap.xml` and `llms.txt`.
- [ ] Parseable JSON-LD agreeing with visible copy (canonical `jobTitle`,
      telephone `+1-585-748-0966`, no `streetAddress`, no `FAQPage`).
- [ ] Open Graph + Twitter card meta; per-page OG image if generated.
- [ ] Skip link, alt text on every image, `rel="noopener"` on `target=_blank`.
- [ ] Header/footer navigation updated where needed; internal links resolve.
- [ ] Generated output not hand-edited (edit source, rerun generator).
- [ ] `python3 scripts/check_site.py` and generator `--check`s pass.
- [ ] After merge, verify live 200 + rendered content (mobile ~390 px,
      desktop ~1440 px, no horizontal scrolling).

## Outline

- H1: [Plain statement of what this page is]
- Meta title: [Page] | Michael P. Goodman
- Meta description: [One accurate sentence; no invented metrics]
- Sections: [substantive, non-duplicated content; label status honestly:
  live / prototype / planned / retired]
- Call to action: [contact page with correct topic fragment; phone
  585-748-0966]
