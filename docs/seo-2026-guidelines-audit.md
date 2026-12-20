# 2026 Google SEO guidelines audit — 2026-12-20 (published v1.12.0)

Source playbook treated as data and cross-checked against Google Search
Central. Conflicts resolved in Google's favour:

- FAQ rich results deprecated 2026-05-07 and Course Info phased out
  2025-06-12 (Google Search Central blog, "Simplifying the search
  results page"); Course *list* (ItemList of Course) remains supported.
  Action: FAQPage schema removed sitewide (visible FAQs kept as content),
  Course markup only as a hub ItemList matching the visible catalog.
- llms.txt: Google's AI optimization guide says Search does not use
  llms.txt or other special AI markup. Existing llms.txt kept as
  housekeeping for non-Google agents; no SEO claim made for it.
- No separate AI schema, no chunking, no keyword/heading-count tricks.

## Implemented in this PR

- Canonical title "Fractional CTO & AI Systems Architect" in every
  Person jobTitle (35 non-canonical variants fixed); CSSNY @id unified
  to #css-ny; Fields Of Green schema affiliation refs removed
  (website-creator portfolio credit only).
- FAQPage schema removed from 64 pages + 3 generators
  (build_biography/build_projects/build_insights) so it cannot return;
  check_site.py now fails on FAQPage, non-canonical jobTitle,
  #fieldsofgreen, non-public schema telephone, or a missing skip link.
- New official /pricing/ page: answer-first, only the already-approved
  ElevateAI Academy starting prices, fractional CTO/CSSNY work as
  B2B scoped quote by appointment, public phone 585-868-9996.
  Linked from home, services, contact, and the AI-training hub;
  added to sitemap.xml and llms.txt.
- ElevateAI hub: ItemList of 30 Course entries matching visible
  catalog names/descriptions/URLs; hero fetchpriority="high".
- Blog (10 posts): canonical title in byline, AI-assisted disclosure
  line (matching Insights), BlogPosting image from og:image.
- Course spokes (30): shorter title suffix, meta/og/twitter
  descriptions trimmed to <=160 chars, hero fetchpriority="high",
  no lazy hero. 10 other over-long meta descriptions trimmed.
- robots.txt: OAI-SearchBot explicitly allowed, Crawl-delay removed.
- _headers: cache rules for elevateai.css/js.
- Accessibility: skip link on every page (deduplicated where the
  sr-only pattern already existed), :focus-visible outline and
  prefers-reduced-motion in site/chrome/elevateai CSS.

## Already met before this PR (verified, unchanged)

- Self-referencing canonical on every page; index/follow with
  max-snippet:-1 (no nosnippet/noindex except 404); HTTPS; sitemap
  covers every indexable page, no orphan pages; one H1 per page;
  lang + viewport everywhere; every img has alt + width/height;
  Person/Organization/WebSite/BreadcrumbList/BlogPosting schema
  parses and matches visible content; no testimonials, ratings, or
  invented results; no street address in schema (Rochester, NY only);
  public phone only.

## Risk flag: scaled / thin content (do not expand)

- check_site warnings: 4 Insights hubs under the 2,500-word pillar
  target; sibling similarity 0.55–0.56 on two Insights pairs.
- 30 ElevateAI course spokes are planned/waitlist catalog pages and
  10 Insights articles are AI-assisted: acceptable as honest,
  disclosed, people-first pages, but they are exactly the shape
  Google's scaled-content-abuse policy targets if volume grows
  without first-hand value. Recommendation: pause the ~100-page SEO
  expansion until existing pages earn citations/links and each new
  page adds original data, testing, or experience. No new SEO pages
  were added in this PR except /pricing/.
- Thin pages: /ai-masterclass/ (266 words) and /pura/video/
  (117 words) — expand with real content or accept as utility pages.
- 18 course titles still exceed 70 chars because the course names
  themselves are long; renaming would mismatch visible H1/catalog.

## Blocked / not done (needs account or owner action)

- GSC: generative-AI site setting (Settings > Search generative AI
  = Include), URL inspection, CrUX field CWV, manual-action check —
  account access, not code.
- Google Business Profile reinstatement and Bing Webmaster import —
  owner sign-in pending (see brand notes); service-area, B2B,
  by-appointment config must match this site.
- IPTC DigitalSourceType metadata on AI-generated images: binary
  asset rewrite, out of scope for a text PR; alt text already
  describes illustrations as illustrations.
- Field CWV (LCP/INP/CLS at p75) cannot be proven from lab checks;
  hero preload/fetchpriority and image dimensions are in place.
- Version/changelog bumped to v1.12.0 on publish (2026-12-20 sweep),
  with Fields Of Green ownership/founder claims removed from the
  project page and generator, early-lessons generator synced
  (canonical jobTitle, skip link, trimmed meta), and homepage
  critical CSS re-inlined.

## Tests

- python3 scripts/check_site.py — pass (pre-existing hub/similarity
  warnings only).
- build_biography/build_projects/build_insights/build_changelog
  --check — pass.
- Local audit script: 90 HTML pages, FAQPage schema 0, canonical
  jobTitle everywhere, sitemap 89 URLs, no orphans, no broken
  internal links, no non-public phone numbers.
