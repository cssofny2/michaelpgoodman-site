#!/usr/bin/env python3
"""Build the Projects & Portfolio hub and project pages (stdlib only, idempotent).

Generates:
    /projects/                          hub
    /projects/sphere/                   Project S.P.H.E.R.E. overview
    /projects/fieldsofgreenrochester/   Fields Of Green + Property Quote Engine
    /projects/enterprise-m365/          Microsoft 365 / identity capability profile (indexed)
    /projects/openbci/                  OpenBCI brain-computer interface data pipeline (R&D)
    /projects/ai-migration/             Public-API to private local AI migration pattern

The header and footer are extracted from an existing page so chrome stays identical
site-wide. The Person JSON-LD node is copied from the Virtual Lab page for the same reason.
Screenshots are picked up automatically when files exist at
assets/img/projects/<slug>/screenshot-<n>.webp (see SCREENSHOTS below).

Usage:  python3 scripts/build_projects.py
        python3 scripts/build_projects.py --check
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://michaelpgoodman.com"
PERSON_ID = f"{SITE}/#person"
TODAY = "2026-11-30"
STAMP = "2026-11-30T19:45:00-05:00"
TAILWIND_V = "20261018d"
CHROME_V = "20261019a"
CHECK = "--check" in sys.argv

# One place to update shared claims.
YEARS_INFRA = "28+"

GENERIC_OG = f"{SITE}/assets/img/og-image.jpg"  # managed by scripts/generate_og_images.py
# Official SPHERE Research, LLC twin-cube logo (2026-12-22 package). Mark is the
# transparent artwork on a navy plate for contrast on this dark site.
SPHERE_OG = "https://spheredesci.org/assets/brand/sphere-og-card-1200x630-navy.webp"
SPHERE_SLUGS = {"sphere", "sphere-virtual-lab"}


def sphere_mark(px: int) -> str:
    return (
        f'<img src="/assets/img/logos/sphere-research-mark.svg" alt="" width="{px}" height="{px}" loading="lazy" decoding="async" '
        f'style="display:block;width:{px}px;height:{px}px;object-fit:contain;padding:4px;border:1px solid #2b4d70;border-radius:{max(10, px // 4)}px;'
        f'background:radial-gradient(circle at 50% 38%,#164e63 0%,#0b1d33 58%,#000b26 100%);margin-bottom:14px">'
    )
PROFESSIONAL_SERVICE = {
    "@type": "ProfessionalService",
    "@id": f"{SITE}/#service",
    "name": "Michael P. Goodman | Sovereign IT, AI Architecture & Managed Services",
    "url": f"{SITE}/services/",
    "description": "Sovereign AI, local LLM deployment, private RAG, IT infrastructure automation, and Managed IT Services advisory from Rochester, NY.",
    "areaServed": [
        {"@type": "State", "name": "New York"},
        {"@type": "Country", "name": "United States"},
    ],
    "address": {
        "@type": "PostalAddress",
        "addressLocality": "Rochester",
        "addressRegion": "NY",
        "addressCountry": "US",
    },
    "founder": {"@id": PERSON_ID},
    "provider": {"@id": PERSON_ID},
}

# --------------------------------------------------------------------------- #
# Shared chrome, extracted from existing pages
# --------------------------------------------------------------------------- #
def _extract(pattern: str, text: str) -> str:
    m = re.search(pattern, text, re.S)
    if not m:
        sys.exit(f"could not extract {pattern!r}")
    return m.group(0)


_vl = (ROOT / "projects/sphere-virtual-lab/index.html").read_text(encoding="utf-8")
HEADER = re.sub(r' aria-current="page"', "", _extract(r"<header class=\"sx-header\">.*?</header>", _vl))
FOOTER = _extract(r"<footer class=\"sx-footer\".*?</footer>", _vl)
_ld = _extract(r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', _vl)
PERSON = next(n for n in json.loads(re.search(r"(\{.*\})", _ld, re.S).group(1))["@graph"] if n.get("@type") == "Person")

# --------------------------------------------------------------------------- #
# HTML helpers
# --------------------------------------------------------------------------- #
esc = html.escape


def card(h3: str, body: str, href: str | None = None, extra: str = "", mark: str = "") -> str:
    inner = f'{mark}<h3 class="font-display text-xl font-bold text-white">{h3}</h3><p class="mt-2 text-slate-300">{body}</p>{extra}'
    if href:
        return f'<a class="rounded-2xl border border-line bg-panel p-6 transition-colors hover:border-accent" href="{href}">{inner}</a>'
    return f'<div class="rounded-2xl border border-line bg-panel p-6">{inner}</div>'


def chips(items) -> str:
    return "".join(
        f'<li class="rounded-full border border-line px-2.5 py-0.5 text-sm text-slate-300">{i}</li>' for i in items
    )


def section(id_: str, title: str, intro: str, body: str, tint: bool = False) -> str:
    wrap_open = '<section class="border-y border-line bg-panel/40"' if tint else "<section"
    inner_open = '<div class="mx-auto max-w-6xl px-6 py-16">' if tint else ""
    inner_close = "</div>" if tint else ""
    cls = "" if tint else ' class="mx-auto max-w-6xl px-6 py-12"'
    return (
        f'{wrap_open}{cls} aria-labelledby="{id_}">{inner_open}'
        f'<h2 id="{id_}" class="font-display text-3xl font-bold text-white">{title}</h2>'
        f'<p class="mt-3 max-w-3xl text-lg text-slate-300">{intro}</p>{body}{inner_close}</section>'
    )


def flow_svg(sid: str, title: str, desc: str, boundary: str, rows, edges=None) -> str:
    """Accessible architecture diagram. rows = [[(label, sub), ...], ...]; row 2+ snake right-to-left."""
    bw, bh, left, right = 170, 80, 40, 860
    n1 = len(rows[0])
    slots = [left + i * (right - left - bw) / (n1 - 1) if n1 > 1 else (left + right - bw) / 2 for i in range(n1)]
    out, arrows, labels = [], [], []
    for r, row in enumerate(rows):
        y = 80 + r * 140
        order = slots if r % 2 == 0 else list(reversed(slots))
        xs = order[: len(row)]
        for (label, sub), x in zip(row, xs):
            out.append(
                f'<rect x="{x:.0f}" y="{y}" width="{bw}" height="{bh}" rx="10" fill="#14171d" stroke="#3a4152"/>'
                f'<text x="{x + bw / 2:.0f}" y="{y + 35}" text-anchor="middle" font-weight="700">{esc(label)}</text>'
                f'<text x="{x + bw / 2:.0f}" y="{y + 58}" text-anchor="middle" fill="#a4a8b2" font-size="13">{esc(sub)}</text>'
            )
        for k in range(len(row) - 1):
            a, b = xs[k], xs[k + 1]
            if r % 2 == 0:
                arrows.append(f'<path d="M{a + bw:.0f} {y + 40}H{b - 2:.0f}"/>')
            else:
                arrows.append(f'<path d="M{a:.0f} {y + 40}H{b + bw + 2:.0f}"/>')
        if r + 1 < len(rows):
            x = xs[len(row) - 1]
            arrows.append(f'<path d="M{x + bw / 2:.0f} {y + bh}V{y + 140 - 2}"/>')
    if edges:
        for (x, y, text) in edges:
            labels.append(f'<text x="{x}" y="{y}">{esc(text)}</text>')
    h = 80 + len(rows) * 140 - 40 + 30
    return (
        f'<svg viewBox="0 0 900 {h}" role="img" aria-labelledby="{sid}T {sid}D" xmlns="http://www.w3.org/2000/svg" class="h-auto w-full">'
        f'<title id="{sid}T">{esc(title)}</title><desc id="{sid}D">{esc(desc)}</desc>'
        '<defs><marker id="arr' + sid + '" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        '<path d="M0 0L10 5L0 10z" fill="#ffb454"/></marker></defs>'
        f'<rect x="10" y="10" width="880" height="{h - 20}" rx="16" fill="none" stroke="#ffb454" stroke-width="2" stroke-dasharray="8 6"/>'
        f'<text x="30" y="40" fill="#ffb454" font-family="monospace" font-size="15">{esc(boundary)}</text>'
        f'<g font-family="sans-serif" font-size="16" fill="#e6e8ec">{"".join(out)}</g>'
        f'<g stroke="#ffb454" stroke-width="2.5" fill="none" marker-end="url(#arr{sid})">{"".join(arrows)}</g>'
        f'<g font-family="sans-serif" font-size="12" fill="#a4a8b2">{"".join(labels)}</g></svg>'
    )


def screenshots_block(slug: str, shots) -> str:
    found = [s for s in shots if (ROOT / "assets/img/projects" / slug / s["file"]).exists()]
    if not found:
        return (
            '<div class="mt-8 rounded-2xl border border-line bg-panel p-6" role="note">'
            '<h3 class="font-display text-xl font-bold text-white">Screenshots are being added</h3>'
            '<p class="mt-2 text-slate-300">Annotated screenshots of this project will appear here. '
            'The architecture diagram below and the linked live or source pages show the current state in the meantime.</p></div>'
        )
    figs = "".join(
        f'<figure class="overflow-hidden rounded-2xl border border-line bg-panel p-3">'
        f'<img src="/assets/img/projects/{slug}/{s["file"]}" alt="{esc(s["alt"])}" width="{s.get("w", 1200)}" height="{s.get("h", 750)}" loading="lazy" decoding="async" class="h-auto w-full rounded-lg">'
        f'<figcaption class="mt-3 text-center text-sm text-muted">{esc(s["caption"])}</figcaption></figure>'
        for s in found
    )
    return f'<div class="mt-8 grid gap-6 lg:grid-cols-2">{figs}</div>'


def faq_html(faqs, heading: str = 'Questions and answers') -> str:
    items = "".join(
        f'<details class="group rounded-xl border border-line bg-panel p-5"><summary class="cursor-pointer list-none font-display text-lg font-bold text-white">{esc(q)}</summary>'
        f'<p class="mt-3 leading-relaxed text-slate-300">{esc(a)}</p></details>'
        for q, a in faqs
    )
    return (
        '<section class="mx-auto max-w-4xl px-6 py-16" aria-labelledby="faq">'
        f'<h2 id="faq" class="font-display text-3xl font-bold text-white">{esc(heading)}</h2><div class="mt-8 space-y-4">{items}</div></section>'
    )


def cta_html(title: str, text: str, primary: tuple, secondary: tuple) -> str:
    return (
        '<section class="border-t border-line bg-gradient-to-b from-panel to-ink"><div class="mx-auto max-w-4xl px-6 py-20 text-center">'
        f'<h2 class="font-display text-3xl font-bold text-white sm:text-4xl">{title}</h2>'
        f'<p class="mx-auto mt-4 max-w-2xl text-lg text-slate-300">{text}</p>'
        '<div class="mt-8 flex flex-wrap items-center justify-center gap-4">'
        f'<a href="{primary[1]}" class="rounded-lg bg-accent px-8 py-3 font-bold text-ink transition-colors hover:bg-amber-300">{primary[0]}</a>'
        f'<a href="{secondary[1]}" class="rounded-lg border border-line px-8 py-3 font-bold text-white transition-colors hover:border-accent hover:text-accent">{secondary[0]}</a>'
        "</div></div></section>"
    )


def breadcrumb_html(crumbs) -> str:
    parts = []
    for i, (name, href) in enumerate(crumbs):
        if i:
            parts.append('<li aria-hidden="true">/</li>')
        if href:
            parts.append(f'<li><a class="hover:text-accent" href="{href}">{name}</a></li>')
        else:
            parts.append(f'<li aria-current="page" class="text-slate-300">{name}</li>')
    return (
        '<nav aria-label="Breadcrumb" class="mx-auto max-w-6xl px-6 pt-8 text-sm text-muted">'
        f'<ol class="flex flex-wrap items-center gap-2">{"".join(parts)}</ol></nav>'
    )


# --------------------------------------------------------------------------- #
# Page shell
# --------------------------------------------------------------------------- #
def page_shell(p: dict, main_html: str) -> str:
    url = f"{SITE}{p['path']}"
    robots = (
        "noindex, follow"
        if p.get("noindex")
        else "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1"
    )
    graph = [
        PERSON,
        {
            "@type": "WebSite",
            "@id": f"{SITE}/#website",
            "url": f"{SITE}/",
            "name": "Michael P. Goodman",
            "inLanguage": "en-US",
            "publisher": {"@id": PERSON_ID},
        },
        {
            "@type": p.get("page_type", "WebPage"),
            "@id": f"{url}#webpage",
            "url": url,
            "name": p["og_title"],
            "description": p["meta"],
            "inLanguage": "en-US",
            "isPartOf": {"@id": f"{SITE}/#website"},
            "author": {"@id": PERSON_ID},
            "datePublished": STAMP,
            "dateModified": STAMP,
            "breadcrumb": {"@id": f"{url}#breadcrumb"},
            "primaryImageOfPage": {"@type": "ImageObject", "creator": {"@type": "Person", "@id": f"{SITE}/#person", "name": "Michael P. Goodman"}, "url": f"{SITE}/assets/img/og-image.jpg", "creditText": "Michael P. Goodman", "copyrightNotice": "© 2026 Michael P. Goodman", "license": f"{SITE}/", "acquireLicensePage": f"{SITE}/contact/"},
            **p.get("webpage_extra", {}),
        },
        {
            "@type": "BreadcrumbList",
            "@id": f"{url}#breadcrumb",
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": re.sub(r"&amp;", "&", n), "item": f"{SITE}{h}" if h else url}
                for i, (n, h) in enumerate(p["crumbs"])
            ],
        },
    ]
    graph += p.get("entities", [])
    # Visible FAQs stay as page content; FAQPage schema is not emitted
    # (Google FAQ rich results deprecated 2026-05-07; no schema chasing).
    graph.append(PROFESSIONAL_SERVICE)
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph}, indent=2, ensure_ascii=False)
    og_alt = f"{p['og_title']} — Michael P. Goodman"
    # Keep the card rendered by scripts/generate_og_images.py once it exists.
    card_name = "og-" + p["path"].strip("/").replace("/", "-") + ".webp"
    og_img = f"{SITE}/assets/og/{card_name}" if (ROOT / "assets/og" / card_name).exists() else GENERIC_OG
    if p.get("slug") in SPHERE_SLUGS:
        og_img = SPHERE_OG
    return f"""<!doctype html>
<html lang="en" class="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(p['title'])}</title>
  <meta name="description" content="{esc(p['meta'])}">
  <meta name="robots" content="{robots}">
  <meta name="author" content="Michael P. Goodman">
  <meta name="geo.region" content="US-NY">
  <meta name="geo.placename" content="Rochester">
  <link rel="canonical" href="{url}">
  <meta property="og:locale" content="en_US">
  <meta property="og:site_name" content="Michael P. Goodman">
  <meta property="og:title" content="{esc(p['og_title'])}">
  <meta property="og:description" content="{esc(p['meta'])}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{og_img}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{esc(og_alt)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(p['og_title'])}">
  <meta name="twitter:description" content="{esc(p['meta'])}">
  <meta name="twitter:image" content="{og_img}">
  <meta name="twitter:image:alt" content="{esc(og_alt)}">
  <meta name="theme-color" content="#0b0d11">
  <link rel="preconnect" href="https://api.fontshare.com">
  <link rel="preconnect" href="https://cdn.fontshare.com" crossorigin>
  <link rel="preload" as="style" href="https://api.fontshare.com/v2/css?f[]=cabinet-grotesk@500,700&f[]=satoshi@400,500,700&display=swap" onload="this.onload=null;this.rel='stylesheet'">
  <noscript><link href="https://api.fontshare.com/v2/css?f[]=cabinet-grotesk@500,700&f[]=satoshi@400,500,700&display=swap" rel="stylesheet"></noscript>
  <link rel="stylesheet" href="/assets/tailwind.css?v={TAILWIND_V}">
  <link rel="stylesheet" href="/assets/chrome.css?v={CHROME_V}">
  <link rel="icon" type="image/svg+xml" href="/assets/img/favicon.svg?v=mpg-circle-1">
  <link rel="icon" type="image/x-icon" href="/assets/img/favicon.ico?v=mpg-circle-1">
  <link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32.png?v=mpg-circle-1">
  <link rel="apple-touch-icon" sizes="180x180" href="/assets/img/apple-touch-icon.png?v=mpg-circle-1">
  <link rel="manifest" href="/site.webmanifest">
  <link rel="alternate" type="application/rss+xml" title="Michael P. Goodman: AI Strategy and Infrastructure" href="https://michaelpgoodman.com/blog/feed.xml">
  <script type="application/ld+json">
{ld}
</script>
  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-ZTE3MVDTJE"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', 'G-ZTE3MVDTJE');
    document.addEventListener('click', function (event) {{
      var link = event.target.closest('a[href^="tel:"]');
      if (link) {{
        gtag('event', 'generate_lead', {{ method: 'phone_click' }});
      }}
    }});
  </script>
</head>
<body class="bg-ink font-body text-slate-200 antialiased">
<a href="#main" class="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-accent focus:px-4 focus:py-2 focus:text-ink">Skip to main content</a>
{HEADER}

<main id="main">
{breadcrumb_html(p['crumbs'])}
{main_html}
</main>
{FOOTER}
</body>
</html>
"""


# --------------------------------------------------------------------------- #
# Project page body
# --------------------------------------------------------------------------- #
def project_body(p: dict) -> str:
    glance = "".join(
        f'<div class="bg-panel p-5"><dt class="text-sm text-muted">{dt}</dt><dd class="mt-1 font-bold text-white">{dd}</dd></div>'
        for dt, dd in p["glance"]
    )
    outcomes = "".join(card(t, b) for t, b in p["outcomes"])
    tech = "".join(
        f'<div class="rounded-2xl border border-line bg-panel p-6"><h3 class="font-display text-xl font-bold text-white">{g}</h3>'
        f'<ul class="mt-4 flex flex-wrap gap-2">{chips(items)}</ul></div>'
        for g, items in p["tech"]
    )
    related = "".join(card(t, b, h) for t, b, h in p["related"])
    note = (
        f'<section class="mx-auto max-w-6xl px-6 pb-12"><div class="rounded-2xl border border-accent/40 bg-panel p-6" role="note">'
        f'<h2 class="font-display text-lg font-bold text-white">{p["note"][0]}</h2><p class="mt-2 text-slate-300">{p["note"][1]}</p></div></section>'
        if p.get("note")
        else ""
    )
    ctas = "".join(
        f'<a href="{h}" rel="noopener" class="rounded-lg {"bg-accent px-7 py-3 font-bold text-ink transition-colors hover:bg-amber-300" if i == 0 else "border border-line px-7 py-3 font-bold text-white transition-colors hover:border-accent hover:text-accent"}">{t}</a>'
        for i, (t, h) in enumerate(p["actions"])
    )
    hero_mark = sphere_mark(56) + "\n  " if p["slug"] in SPHERE_SLUGS else ""
    return f"""
<section class="mx-auto max-w-6xl px-6 pb-12 pt-10">
  {hero_mark}<p class="font-mono text-sm uppercase tracking-widest text-accent">{p['eyebrow']} <span class="ml-2 rounded-full border border-line px-2.5 py-0.5 normal-case text-slate-300">{p['status']}</span></p>
  <h1 class="mt-4 max-w-4xl font-display text-4xl font-bold leading-tight text-white sm:text-5xl">{p['h1']}</h1>
  <p class="mt-6 max-w-3xl text-lg leading-relaxed text-slate-300">{p['lede']}</p>
  <div class="mt-8 flex flex-wrap gap-4">{ctas}</div>
  <p class="mt-6 text-sm text-muted">By <a class="text-slate-300 underline decoration-line underline-offset-4 hover:text-accent" href="/about/">Michael P. Goodman</a> &middot; Last reviewed <time datetime="{TODAY}">{TODAY}</time></p>
</section>

<section class="mx-auto max-w-6xl px-6 pb-12" aria-label="Project at a glance">
  <dl class="grid gap-px overflow-hidden rounded-2xl border border-line bg-line sm:grid-cols-2 lg:grid-cols-4">{glance}</dl>
</section>
{note}
<section class="mx-auto max-w-4xl px-6 py-12" aria-labelledby="overview">
  <h2 id="overview" class="font-display text-3xl font-bold text-white">{esc(p['crumbs'][-1][0])} overview</h2>
  <div class="prose prose-invert prose-lg mt-4 max-w-none prose-headings:font-display prose-headings:text-white prose-a:text-accent prose-strong:text-white">{p['overview']}</div>
</section>

{section('screenshots', p['crumbs'][-1][0] + ' screenshots', p['shots_intro'], screenshots_block(p['slug'], p.get('shots', [])))}

<section class="mx-auto max-w-6xl px-6 py-12" aria-labelledby="architecture">
  <h2 id="architecture" class="font-display text-3xl font-bold text-white">{esc(p['crumbs'][-1][0])} architecture</h2>
  <p class="mt-3 max-w-3xl text-lg text-slate-300">{p['arch_intro']}</p>
  <figure class="mt-8 overflow-hidden rounded-2xl border border-line bg-panel p-4 sm:p-6">
    {p['diagram']}
    <figcaption class="mt-3 text-center text-sm text-muted">{p['diagram_caption']}</figcaption>
  </figure>
  <div class="prose prose-invert prose-lg mt-8 max-w-none prose-headings:font-display prose-headings:text-white prose-a:text-accent prose-strong:text-white">{p.get('arch_prose', '')}</div>
</section>

{section('outcomes', p['crumbs'][-1][0] + ' outcomes', p['outcomes_intro'], f'<div class="mt-8 grid gap-6 md:grid-cols-3">{outcomes}</div>', tint=True)}

{section('technologies', 'Technologies used in ' + p['crumbs'][-1][0], p['tech_intro'], f'<div class="mt-8 grid gap-6 lg:grid-cols-2">{tech}</div>')}

<section class="border-t border-line bg-panel/40"><div class="mx-auto max-w-6xl px-6 py-16">
  <h2 class="font-display text-3xl font-bold text-white">Related to {esc(p['crumbs'][-1][0])}</h2>
  <div class="mt-8 grid gap-6 md:grid-cols-3">{related}</div>
</div></section>

{faq_html(p['faqs'], p['crumbs'][-1][0] + ' FAQ')}
{cta_html(*p['cta'])}
"""


# --------------------------------------------------------------------------- #
# Content
# --------------------------------------------------------------------------- #
CONTACT_AI = "/contact/#topic-sovereign-ai"

PROJECTS = [
    # ---------------------------------------------------------------- SPHERE
    dict(
        slug="sphere",
        path="/projects/sphere/",
        title="Project S.P.H.E.R.E. Overview | Michael P. Goodman",
        og_title="Project S.P.H.E.R.E.: Open DeSci Metrology Research",
        meta="Project S.P.H.E.R.E. by Michael P. Goodman: open, reproducible DeSci metrology research with a browser-based virtual lab and a private local-AI build.",
        crumbs=[("Home", "/"), ("Projects", "/projects/"), ("Project S.P.H.E.R.E.", None)],
        eyebrow="Project &middot; Open research",
        status="Proposal stage",
        h1="Project S.P.H.E.R.E.: open, reproducible metrology research",
        lede="Project S.P.H.E.R.E. is an open-research DeSci metrology initiative founded and architected by Michael P. Goodman. It publishes documented protocols and budgets, ships a browser-based virtual lab, and runs on a private local-AI stack that doubles as a reference architecture for regulated organizations.",
        actions=[("Read the case study", "/case-study/"), ("Open the Virtual Lab page", "/projects/sphere-virtual-lab/"), ("Visit spheredesci.org", "https://spheredesci.org/")],
        glance=[
            ("Role", "Founder &amp; Principal Architect"),
            ("Organization", "SPHERE Research, LLC"),
            ("Status", "Exploratory, proposal-stage research"),
            ("Surfaces", "spheredesci.org, Virtual Lab, GitHub"),
        ],
        note=("Research context", "Project S.P.H.E.R.E. is exploratory, open and reproducible. It is not institutionally endorsed, and nothing on this page is a scientific result or validation of the underlying hypothesis."),
        overview=(
            "<p>The initiative is built around one rule: every claim must be reproducible by someone else. Protocols and budgets are documented in public, the simulator "
            "lets reviewers rehearse the measurement procedure before any hardware exists, and the source code and change history are open.</p>"
            "<p>For the engineering side of my practice, the project is also a working proof. The same private stack that supports its tooling, with a local model, a vector "
            "database and a retrieval layer, runs with no public AI API in the data path. That is the architecture I adapt for law firms, healthcare organizations and financial institutions.</p>"
            '<ul><li><strong>Research site:</strong> <a href="https://spheredesci.org/" rel="noopener">spheredesci.org</a> publishes the project description, scope and limitations.</li>'
            '<li><strong>Virtual Lab:</strong> an interactive 3D simulator, covered on its <a href="/projects/sphere-virtual-lab/">own project page</a> and live at <a href="https://lab.spheredesci.org/" rel="noopener">lab.spheredesci.org</a>.</li>'
            '<li><strong>Reference architecture:</strong> the <a href="/case-study/">AI infrastructure case study</a> documents the local LLM and private RAG build.</li></ul>'
        ),
        shots_intro="The project's public surfaces, captured as they appear today.",
        shots=[],
        arch_intro="Four pieces make up the project, and each one is independently inspectable: documentation, simulator, source repository and the AI tooling behind them.",
        diagram=flow_svg(
            "sphere",
            "Project S.P.H.E.R.E. system map",
            "Public protocol documents on spheredesci.org lead to the Virtual Lab simulator at lab.spheredesci.org, whose source and changelog are public on GitHub. A scheduled job refreshes release notes on michaelpgoodman.com. A private local AI stack with Ollama, LlamaIndex and Qdrant supports project tooling with no public AI API in the data path.",
            "OPEN BY DEFAULT: protocols, budgets, source and changelog are public",
            [[("spheredesci.org", "protocols + budgets"), ("Virtual Lab", "lab.spheredesci.org"), ("GitHub repo", "source + changelog")],
             [("Release feed", "auto-updated page"), ("Local AI stack", "Ollama + Qdrant")]],
        ),
        diagram_caption="System map for Project S.P.H.E.R.E.: public documentation, simulator, open source and the private AI tooling behind them.",
        arch_prose=(
            "<h3>Design principles</h3><ul>"
            "<li><strong>Reproducibility first.</strong> Procedures, budgets and tooling are written down so a reviewer can rerun them.</li>"
            "<li><strong>Automatic publishing.</strong> The Virtual Lab page reads its version, notes and commits from the repository, so app updates are never hand-posted.</li>"
            "<li><strong>Private by construction.</strong> The AI tooling runs on infrastructure the operator controls, enforced by network egress rules.</li></ul>"
        ),
        outcomes_intro="What the project has produced so far. These are deliverables, not performance claims.",
        outcomes=[
            ("Open, versioned simulator", "A public Virtual Lab with a maintained changelog and source repository that anyone can inspect."),
            ("Documented reference architecture", "A complete write-up of the local LLM and private RAG stack, including the data boundary and the security controls."),
            ("Automated publishing pipeline", "Release notes flow from GitHub to this site on a schedule, with a saved copy for search engines and no-JavaScript visitors."),
        ],
        tech_intro="The stack splits into the simulator and the private AI infrastructure.",
        tech=[
            ("Simulator and web", ["React", "TypeScript", "Vite", "Tailwind CSS", "Three.js", "Recharts", "GitHub Actions", "Vercel"]),
            ("Private AI infrastructure", ["Ubuntu GPU nodes", "Ollama", "LlamaIndex", "Qdrant", "FastAPI", "React"]),
        ],
        related=[
            ("Virtual Lab", "The interactive simulator, with live release notes from GitHub.", "/projects/sphere-virtual-lab/"),
            ("Case study", "The AI infrastructure reference architecture in full.", "/case-study/"),
            ("Private RAG for regulated industries", "How the retrieval layer is built and controlled.", "/blog/private-rag-regulated-industries/"),
        ],
        faqs=[
            ("What is Project S.P.H.E.R.E.?", "It is an open-research DeSci metrology initiative founded by Michael P. Goodman. It publishes documented protocols and budgets, a browser-based virtual lab and its source code. It is at the proposal stage."),
            ("Is the research institutionally endorsed?", "No. The project is exploratory, open and reproducible research. It does not claim institutional endorsement or scientific validation."),
            ("How does the project relate to Michael's consulting work?", "Its AI tooling is a reference build of the private local-AI architecture he deploys for regulated organizations. The case study describes that build and is not a client engagement."),
        ],
        cta=("Want this architecture inside your organization?", "If your data cannot leave your control, the next step is an assessment of your documents, users and hardware.", ("Explore services", "/services/"), ("Email Michael", CONTACT_AI)),
        entities=[
            {
                "@type": "ResearchProject",
                "@id": f"{SITE}/projects/sphere/#project",
                "name": "Project S.P.H.E.R.E.",
                "url": "https://spheredesci.org/",
                "description": "Open-research DeSci metrology initiative with documented protocols and budgets, a browser-based virtual lab and a private local-AI reference architecture.",
                "founder": {"@id": PERSON_ID},
                "sameAs": ["https://spheredesci.org/", "https://lab.spheredesci.org/", "https://www.facebook.com/SPHEREDesci"],
            }
        ],
        webpage_extra={"about": {"@id": f"{SITE}/projects/sphere/#project"}},
    ),
    # ---------------------------------------------------------- FIELDS OF GREEN
    dict(
        slug="fieldsofgreenrochester",
        path="/projects/fieldsofgreenrochester/",
        title="Fields Of Green Quote Engine | Michael P. Goodman",
        og_title="Fields Of Green Rochester and the Property Quote Engine",
        meta="Fields Of Green website and custom FastAPI Property Quote Engine created by Michael P. Goodman — a website-creator portfolio credit only.",
        crumbs=[("Home", "/"), ("Projects", "/projects/"), ("Fields Of Green", None)],
        eyebrow="Project &middot; Business and custom software",
        status="Live",
        h1="Fields Of Green: a property business with its own quote engine",
        lede="Fields Of Green is a lawn care and property services business in Rochester, NY. Michael P. Goodman created its website and custom Property Quote Engine. The quote engine turns an address into a transparent, server-calculated quote, and shows \"Not available\" instead of inventing data.",
        actions=[("Visit fieldsofgreenrochester.com", "https://fieldsofgreenrochester.com/"), ("See automation services", "/services/it-infrastructure-automation/")],
        glance=[
            ("Role", "Website creator"),
            ("Market", "Lawn care and property services, Rochester, NY"),
            ("Custom build", "Property Quote Engine"),
            ("Backend", "FastAPI with SQLite persistence"),
        ],
        overview=(
            "<p>Quoting is where small service businesses lose time and trust. The Property Quote Engine exists to make the quote fast for the customer and defensible for the "
            "business: the customer enters a property, the system enriches it with real data where a public source exists, the customer confirms the details no public source can know, "
            "and the price is calculated on the server from a rate card.</p>"
            "<p>An earlier demo used fabricated property data. The production design replaced it with verifiable sources and honest labels, which is the same discipline I apply to "
            'client automation: <a href="/services/it-infrastructure-automation/">read-only first, every figure traceable, nothing invented</a>.</p>'
        ),
        shots_intro="The business site and the quote flow.",
        shots=[],
        arch_intro="The quote engine is a small, deliberate pipeline. Each stage either pulls a fact from a verifiable source or asks the customer to confirm it.",
        diagram=flow_svg(
            "fog",
            "Property Quote Engine data flow",
            "A customer enters an address in the HTML and JavaScript front end. FastAPI geocodes it with the US Census Bureau geocoder, enriches it with parcel data where a source is connected, and asks the customer to confirm features that have no public data source. A server-side rate card calculates the quote, which is stored in SQLite and shown as a site-plan exhibit with a line-item breakdown.",
            "SERVER-SIDE: pricing logic and rate card never reach the browser",
            [[("Customer form", "address + features"), ("Geocoding", "US Census geocoder"), ("Parcel data", "where connected")],
             [("Quote + exhibit", "site plan, breakdown"), ("Rate card", "server-side calc"), ("SQLite", "persisted quotes")]],
        ),
        diagram_caption="Property Quote Engine data flow: verified data in, server-calculated quote out.",
        arch_prose=(
            "<h3>Honest data handling</h3><ul>"
            "<li><strong>Verified where possible.</strong> Addresses are geocoded nationwide with the free US Census Bureau geocoder, and parcel data is used where a source is connected.</li>"
            '<li><strong>\"Not available\" is a valid answer.</strong> Addresses outside the supported parcel-data area show it plainly instead of a made-up value.</li>'
            "<li><strong>Self-reported means labeled.</strong> Fence, pool, tree canopy, landscape beds and driveway conditions have no public data source, so they are marked customer-confirmed.</li>"
            "<li><strong>Pricing stays on the server.</strong> The rate card and calculation run in the backend, so the browser never holds the pricing logic.</li></ul>"
        ),
        outcomes_intro="What the build delivers, described by design and not by invented performance numbers.",
        outcomes=[
            ("Real data replaced demo data", "Fabricated, hashed demo values were replaced with geocoded addresses and live parcel data where available."),
            ("Quotes the customer can verify", "Each feature is tagged as verified or customer-confirmed, so the quote breakdown is explainable line by line."),
            ("Website-creator build", "Michael P. Goodman created the website and quote-engine software as a portfolio project; he does not own or operate Fields Of Green."),
        ],
        tech_intro="A deliberately small stack that one person can operate.",
        tech=[
            ("Backend", ["Python", "FastAPI", "SQLite", "Rate-card pricing engine", "Rate limiting"]),
            ("Data sources", ["US Census Bureau geocoder", "Connected parcel-data source", "Customer-confirmed inputs"]),
            ("Frontend", ["HTML", "JavaScript", "Site-plan exhibit", "Quote breakdown"]),
            ("Business", ["Local service website", "Rochester, NY"]),
        ],
        related=[
            ("IT infrastructure automation", "The same read-only-first, auditable approach for client systems.", "/services/it-infrastructure-automation/"),
            ("About Michael P. Goodman", "Leadership history across IT services and business ownership.", "/about/"),
            ("All Michael P. Goodman projects", "The full portfolio.", "/projects/"),
        ],
        faqs=[
            ("What is Fields Of Green?", "Fields Of Green is a lawn care and property services business in Rochester, NY. Michael P. Goodman created its website, fieldsofgreenrochester.com, and its Property Quote Engine — a website-creator portfolio credit only."),
            ("What does the Property Quote Engine do?", "It geocodes a customer's address, enriches the property with public data where a source exists, asks the customer to confirm the remaining features, and calculates the quote on the server from a rate card."),
            ("Why does it sometimes say Not available?", "Because inventing a value would make the quote untrustworthy. Where no verified source exists for an address, the engine says so."),
        ],
        cta=("Need a quoting or intake tool for your own business?", "Small, auditable web tools are the same engineering as larger automation work: clear requirements, tested code and systems you own.", ("See services", "/services/"), ("Email Michael", "/contact/#topic-automation")),
        entities=[
            {
                "@type": "LocalBusiness",
                "@id": f"{SITE}/projects/fieldsofgreenrochester/#business",
                "name": "Fields Of Green",
                "url": "https://fieldsofgreenrochester.com/",
                "description": "Lawn care and property services in Rochester, New York.",
                "address": {"@type": "PostalAddress", "addressLocality": "Rochester", "addressRegion": "NY", "addressCountry": "US"},
                "areaServed": {"@type": "City", "name": "Rochester, NY"},
            }
        ],
        webpage_extra={"about": {"@id": f"{SITE}/projects/fieldsofgreenrochester/#business"}},
    ),
    # --------------------------------------------------------------- M365
    dict(
        slug="enterprise-m365",
        path="/projects/enterprise-m365/",
        title="Enterprise Microsoft 365 & Identity | Michael P. Goodman",
        og_title="Enterprise Microsoft 365 and Identity Modernization",
        meta="Enterprise Microsoft 365 and identity modernization by Michael P. Goodman: Active Directory cleanup, Entra ID, Exchange Online and Intune, with rollback.",
        crumbs=[("Home", "/"), ("Projects", "/projects/"), ("Enterprise Microsoft 365", None)],
        eyebrow="Capability profile &middot; Identity and collaboration",
        status="Details to be added",
        h1="Enterprise Microsoft 365 and identity modernization",
        lede="How I approach moving an organization's identity, mail and device management to Microsoft 365: clean the directory first, migrate in measured waves, and keep a tested way back at every step.",
        actions=[("Discuss a Microsoft 365 project", "/contact/#topic-infrastructure"), ("See IT automation", "/services/it-infrastructure-automation/")],
        glance=[
            ("Focus", "Identity, mail and device management"),
            ("Foundation", "Active Directory and Windows Server"),
            ("Method", "Discover, Diagnose, Architect, Build, Harden &amp; Transfer"),
            ("Engagement", "Direct with Michael"),
        ],
        note=("Scope outline", "This page describes the approach and the technology scope. Project-specific details, screenshots and outcomes are added once they are confirmed."),
        overview=(
            "<p>Most Microsoft 365 problems are directory problems. Stale accounts, inconsistent group membership, undocumented Group Policy and unclear ownership surface the day "
            "a tenant is connected. With more than 28 years of Windows Server and Active Directory work behind me, I start there.</p>"
            "<ol><li><strong>Discover.</strong> Inventory users, groups, devices, mail flow, licenses and dependencies in read-only mode.</li>"
            "<li><strong>Diagnose.</strong> Audit Active Directory hygiene, DNS, Group Policy and authentication paths before anything moves.</li>"
            "<li><strong>Architect.</strong> Design the hybrid identity model, conditional access and wave plan.</li>"
            "<li><strong>Build.</strong> Migrate in pilot-first waves with a documented rollback for each.</li>"
            "<li><strong>Harden &amp; Transfer.</strong> Lock down, document and hand over to your team.</li></ol>"
        ),
        shots_intro="Annotated, anonymized screenshots will be added when the project record is finalized.",
        shots=[],
        arch_intro="A typical hybrid identity and migration path.",
        diagram=flow_svg(
            "m365",
            "Hybrid identity and Microsoft 365 migration path",
            "On-premises Active Directory is cleaned and synchronized to Entra ID. Conditional access and device management with Intune are applied, and mailboxes move to Exchange Online in pilot-first waves with a documented rollback.",
            "MIGRATION BOUNDARY: read-only discovery first, rollback documented per wave",
            [[("On-prem AD", "clean + audit"), ("Directory sync", "hybrid identity"), ("Entra ID", "conditional access")],
             [("Exchange Online", "pilot-first waves"), ("Intune", "device management")]],
        ),
        diagram_caption="Typical hybrid identity and Microsoft 365 migration path.",
        outcomes_intro="Outcomes are listed here once confirmed for a specific engagement.",
        outcomes=[
            ("Clean directory", "Stale objects and inconsistent groups resolved before synchronization."),
            ("Controlled cutover", "Pilot-first waves, each with a tested rollback."),
            ("Documented handover", "Runbooks and configuration records your team can operate."),
        ],
        tech_intro="The technology scope of this kind of project.",
        tech=[
            ("Identity", ["Active Directory", "Group Policy", "Entra ID", "Conditional access", "DNS and DHCP"]),
            ("Collaboration and devices", ["Microsoft 365", "Exchange Online", "Intune", "PowerShell"]),
        ],
        related=[
            ("IT infrastructure automation", "PowerShell and API automation with approval gates.", "/services/it-infrastructure-automation/"),
            ("Services", "Sovereign IT and AI architecture.", "/services/"),
            ("All Michael P. Goodman projects", "The full portfolio.", "/projects/"),
        ],
        faqs=[
            ("Is this page about a specific client?", "No. It is a capability profile that describes the approach and technology scope. No client names or results are implied."),
            ("Why start with Active Directory?", "Because identity quality determines how clean a Microsoft 365 rollout is. Fixing the directory first avoids carrying problems into the cloud."),
        ],
        cta=("Planning a Microsoft 365 or identity project?", "Start with a read-only assessment of your directory, mail flow and devices.", ("Email Michael", "/contact/#topic-infrastructure"), ("See services", "/services/")),
    ),
    # --------------------------------------------------------------- OPENBCI
    dict(
        slug="openbci",
        path="/projects/openbci/",
        title="OpenBCI Brain-Computer Interface | Michael P. Goodman",
        og_title="OpenBCI Brain-Computer Interface Data Pipeline",
        meta="OpenBCI research by Michael P. Goodman: a local-first Python and ChromaDB pipeline for EEG data from Cyton and Galea brain-computer interfaces.",
        crumbs=[("Home", "/"), ("Projects", "/projects/"), ("OpenBCI", None)],
        eyebrow="Project &middot; Research and development",
        status="In development",
        h1="OpenBCI: a local-first data pipeline for brain-computer interfaces",
        lede="An ongoing research and development project by Michael P. Goodman that pairs OpenBCI Cyton and Galea hardware with Python and a ChromaDB vector store, to capture EEG data, organize it, and make it searchable on hardware he controls.",
        actions=[("Discuss a data-pipeline project", "/contact/#topic-automation"), ("See the AI architecture case study", "/case-study/")],
        glance=[
            ("Hardware", "OpenBCI Cyton and Galea"),
            ("Language", "Python"),
            ("Storage", "ChromaDB vector database"),
            ("Status", "Exploratory R&amp;D"),
        ],
        note=("Scope and safety", "This is an exploratory engineering and research project. It is not a medical device, makes no diagnostic or therapeutic claims, and does not provide medical advice."),
        overview=(
            "<p>Brain-computer interface data is a hard data-engineering problem long before it is a modeling problem: continuous multi-channel signals, tight timing, noisy "
            "inputs and a lot of recordings to organize. This project builds the plumbing first.</p>"
            "<p>It is also an unusually sensitive kind of data. That makes it a natural fit for the way I build everything else: keep the data on local storage, keep the pipeline "
            "auditable, and avoid sending raw recordings to a third-party service.</p>"
            "<ul><li><strong>Acquire.</strong> Stream samples from OpenBCI hardware into Python.</li>"
            "<li><strong>Prepare.</strong> Buffer, timestamp and clean the signal, and cut it into labeled windows.</li>"
            "<li><strong>Represent.</strong> Turn each window into features or embeddings.</li>"
            "<li><strong>Store and search.</strong> Persist vectors and session metadata in ChromaDB so recordings can be queried and compared.</li></ul>"
        ),
        shots_intro="Screenshots of the signal viewer and pipeline output will be added here.",
        shots=[],
        arch_intro="The pipeline has four stages. Everything runs on a machine I own.",
        diagram=flow_svg(
            "openbci",
            "OpenBCI data pipeline architecture",
            "OpenBCI Cyton or Galea hardware streams EEG samples into a Python acquisition process. A preparation stage buffers, timestamps and windows the signal. A representation stage converts windows into features or embeddings, which are stored with session metadata in a local ChromaDB vector database for search and comparison.",
            "LOCAL-FIRST: recordings and embeddings stay on hardware under my control",
            [[("OpenBCI hardware", "Cyton / Galea"), ("Python capture", "stream + timestamp"), ("Prepare", "filter + window")],
             [("ChromaDB", "vectors + metadata"), ("Represent", "features / embeddings")]],
        ),
        diagram_caption="OpenBCI data pipeline: acquire, prepare, represent, store and search, all on local hardware.",
        outcomes_intro="Current state of the work. Measured results will be added as experiments are completed and documented.",
        outcomes=[
            ("End-to-end pipeline design", "A defined path from headset to searchable vector store, with clear boundaries between stages."),
            ("Local-first handling of neural data", "Recordings and embeddings are designed to stay on local storage, not in a third-party cloud service."),
            ("Reusable data-engineering pattern", "The acquire, prepare, represent and store pattern carries over to any streaming-sensor project."),
        ],
        tech_intro="The tools involved in the pipeline.",
        tech=[
            ("Hardware", ["OpenBCI Cyton", "OpenBCI Galea"]),
            ("Software", ["Python", "ChromaDB", "Signal filtering and windowing", "Feature or embedding extraction"]),
            ("Infrastructure", ["Local workstation", "Local-only storage"]),
        ],
        related=[
            ("PURAVR Initiative", "VR, non-invasive OpenBCI, and local-first AI opening shared virtual worlds for people with PURA syndrome.", "/pura/"),
            ("Case study: private AI stack", "The local-first architecture behind my AI work.", "/case-study/"),
            ("All Michael P. Goodman projects", "The full portfolio.", "/projects/"),
        ],
        faqs=[
            ("What is OpenBCI?", "OpenBCI is an open-source brain-computer interface hardware and software ecosystem. This project uses its Cyton and Galea hardware."),
            ("Is this a medical or clinical project?", "No. It is exploratory engineering and research. It makes no diagnostic or therapeutic claims."),
            ("Why use a vector database for EEG data?", "ChromaDB stores embeddings with metadata, which allows similarity search across recordings in addition to ordinary session lookups."),
        ],
        cta=("Building a sensor or data pipeline?", "Streaming data, careful storage and an auditable path from raw signal to answer are the same problems at any scale.", ("Email Michael", "/contact/#topic-automation"), ("See services", "/services/")),
        entities=[
            {
                "@type": "CreativeWork",
                "@id": f"{SITE}/projects/openbci/#project",
                "name": "OpenBCI brain-computer interface data pipeline",
                "description": "Exploratory research and development project: a local-first Python and ChromaDB pipeline for EEG data from OpenBCI Cyton and Galea hardware.",
                "author": {"@id": PERSON_ID},
                "keywords": "OpenBCI, brain-computer interface, EEG, Python, ChromaDB, vector database",
            }
        ],
        webpage_extra={"about": {"@id": f"{SITE}/projects/openbci/#project"}},
    ),
    # ----------------------------------------------------------- AI MIGRATION
    dict(
        slug="ai-migration",
        path="/projects/ai-migration/",
        title="AI Migration to Private Local AI | Michael P. Goodman",
        og_title="AI Migration: From Public AI APIs to Private Local Infrastructure",
        meta="Move workloads off public AI APIs onto private local LLM and RAG systems, with parallel testing and a tested rollback. By Michael P. Goodman.",
        crumbs=[("Home", "/"), ("Projects", "/projects/"), ("AI Migration", None)],
        eyebrow="Project &middot; Migration pattern",
        status="Service pattern",
        h1="AI migration: from public AI APIs to private local infrastructure",
        lede="Many organizations adopted public AI APIs faster than their data policies could follow. This is the pattern Michael P. Goodman uses to move those workloads onto local models and a private retrieval layer, without a big-bang cutover.",
        actions=[("Plan an AI migration", "/contact/#topic-local-llm"), ("Read the local LLM guide", "/blog/secure-local-llm-deployment/")],
        glance=[
            ("From", "Public AI APIs and SaaS assistants"),
            ("To", "Local LLM and private RAG on owned hardware"),
            ("Method", "Inventory, classify, pilot, run in parallel, cut over"),
            ("Principle", "No client data, prompts or logs touch public AI APIs"),
        ],
        note=("Compliance note", "Local AI removes third-party cloud API exposure and can simplify a compliance posture. It is not legal advice and not a certification."),
        overview=(
            "<p>A migration fails when it starts with the model. It succeeds when it starts with the data. The first job is to find out what is actually going to public AI services today, "
            "including the tools nobody formally approved, and what kind of data each one sees.</p>"
            "<ol><li><strong>Inventory.</strong> Find every AI service, key and browser tool in use, and the data each touches.</li>"
            "<li><strong>Classify.</strong> Sort workloads by sensitivity: what must move, what may stay, what should stop.</li>"
            "<li><strong>Design.</strong> Size GPU capacity, choose local models, and define the data boundary and access controls.</li>"
            "<li><strong>Pilot and run in parallel.</strong> Serve the same tasks from the local stack, compare quality on your own documents, and keep the old path available.</li>"
            "<li><strong>Cut over and enforce.</strong> Move users, then block the public endpoints at the network edge so the boundary is enforced and not just promised.</li>"
            "<li><strong>Harden and transfer.</strong> Audit logging, backups, runbooks and training for your team.</li></ol>"
            "<p>Applications that call a hosted model through an OpenAI-style API can often be repointed to a local endpoint with limited code change, which keeps the migration small.</p>"
        ),
        shots_intro="Screenshots of the comparison and cutover tooling will be added here.",
        shots=[],
        arch_intro="The target state replaces external model calls with services inside your boundary, and uses egress rules to prove it.",
        diagram=flow_svg(
            "aimig",
            "AI migration target architecture",
            "Applications and users call an API gateway inside the organization boundary. The gateway routes to a local model server on an Ubuntu GPU node and to a private retrieval layer with a Qdrant vector database over the organization's documents. Egress rules block public AI endpoints, and audit logs record each request.",
            "ORGANIZATION BOUNDARY: egress rules block public AI endpoints",
            [[("Apps + users", "existing workflows"), ("API gateway", "auth + audit log"), ("Local models", "Ollama on GPU node")],
             [("Private RAG", "LlamaIndex + Qdrant"), ("Your documents", "controlled storage")]],
        ),
        diagram_caption="Target architecture after migration: every model call stays inside the organization boundary.",
        arch_prose=(
            "<h3>What gets verified before cutover</h3><ul>"
            "<li><strong>Quality on your data.</strong> Side-by-side results on your own documents and tasks, not public benchmarks.</li>"
            "<li><strong>Boundary enforcement.</strong> Packet-level confirmation that the inference host cannot reach public AI services.</li>"
            "<li><strong>Recovery.</strong> A documented, tested path back to the previous setup, and a tested rebuild of the new one.</li></ul>"
        ),
        outcomes_intro="What a completed migration should leave you with. Engagement-specific measurements are added as they are confirmed.",
        outcomes=[
            ("A defined data boundary", "No prompts, documents or logs processed by a third-party model provider, enforced by the network."),
            ("Predictable operating cost", "Metered per-token spend is replaced by hardware you amortize and power you pay for."),
            ("Operable by your team", "Runbooks, audit logging and backups that a competent IT team can run without me."),
        ],
        tech_intro="The components used in the target architecture.",
        tech=[
            ("Inference and retrieval", ["Ollama", "Open-weight local models", "LlamaIndex", "Qdrant", "FastAPI"]),
            ("Platform and controls", ["Ubuntu GPU nodes", "nftables egress rules", "Role-based access control", "Audit logging", "Backup and recovery runbooks"]),
        ],
        related=[
            ("Secure local LLM deployment", "The full hardening guide: GPU sizing, isolation, RBAC and logging.", "/blog/secure-local-llm-deployment/"),
            ("Private RAG for regulated industries", "Retrieval inside the boundary, with source-cited answers.", "/blog/private-rag-regulated-industries/"),
            ("Case study", "The S.P.H.E.R.E. reference build.", "/case-study/"),
        ],
        faqs=[
            ("What is an AI migration?", "It is the move of AI workloads from public AI APIs and hosted assistants to local models and a private retrieval layer that run on infrastructure you control."),
            ("Do I have to switch everything at once?", "No. The pattern runs the local stack in parallel with the existing service, compares results on your own data, and then moves workloads in stages."),
            ("Does this make us compliant with HIPAA or GLBA?", "No single architecture does. Local AI removes third-party cloud API exposure and can simplify your compliance posture, but it is not legal advice and not a certification."),
        ],
        cta=("Ready to move AI workloads inside your boundary?", "Start with an inventory of what your organization sends to public AI services today.", ("Plan an AI migration", "/contact/#topic-local-llm"), ("See services", "/services/")),
        page_type="WebPage",
        entities=[
            {
                "@type": "Service",
                "@id": f"{SITE}/projects/ai-migration/#service",
                "name": "AI migration to private local infrastructure",
                "serviceType": "Private AI migration",
                "description": "Migration of AI workloads from public AI APIs to local LLM and private RAG infrastructure, with parallel testing, egress enforcement and a tested rollback.",
                "provider": {"@id": PERSON_ID},
                "areaServed": {"@type": "Country", "name": "United States"},
            }
        ],
        webpage_extra={"about": {"@id": f"{SITE}/projects/ai-migration/#service"}},
    ),
]

# --------------------------------------------------------------------------- #
# Hub
# --------------------------------------------------------------------------- #
HUB_ITEMS = [
    ("PURAVR", "/pura/", "Crowdfunding", "Fundraising and crowdfunding initiative combining Virtual Reality, non-invasive OpenBCI brain-computer interfaces, and local-first adaptive AI for people with PURA syndrome and severe disabilities.", ["VR", "OpenBCI", "Adaptive AI", "PURA Syndrome"]),
    ("AgentAtlas", "/agent-atlas/", "Interactive tool", "Free browser-based AI agent comparison matrix indexing 19 cloud, hybrid, and 100% local agents, with a Cloud vs. Local hardware TCO calculator and custom agent stack builder.", ["AI Agents", "Local LLMs", "TCO Calculator", "Docker"]),
    ("Project S.P.H.E.R.E.", "/projects/sphere/", "Open research", "Open, reproducible DeSci metrology research with documented protocols and budgets, plus a private local-AI reference architecture.", ["Ollama", "Qdrant", "LlamaIndex", "FastAPI"]),
    ("SPHERE Virtual Lab", "/projects/sphere-virtual-lab/", "Live simulator", "A free browser-based metrology laboratory with a 3D lab and a talking technician. Release notes update automatically from GitHub.", ["React", "TypeScript", "Three.js", "Vite"]),
    ("Fields Of Green", "/projects/fieldsofgreenrochester/", "Website created by Michael P. Goodman", "Website and custom Property Quote Engine created by Michael P. Goodman for a Rochester property-services business, built on verified data and server-side pricing.", ["FastAPI", "SQLite", "Census geocoder", "JavaScript"]),
    ("Enterprise Microsoft 365", "/projects/enterprise-m365/", "Capability profile", "Identity, mail and device management migrations that start with Active Directory hygiene and keep a tested rollback.", ["Active Directory", "Entra ID", "Exchange Online", "Intune"]),
    ("OpenBCI", "/projects/openbci/", "R&amp;D", "A local-first Python and ChromaDB data pipeline for brain-computer interface research with OpenBCI hardware.", ["OpenBCI", "Python", "ChromaDB"]),
    ("AI Migration", "/projects/ai-migration/", "Service pattern", "Moving workloads from public AI APIs to private local LLM and RAG infrastructure, in parallel and with a tested rollback.", ["Ollama", "Ubuntu GPU", "nftables", "Qdrant"]),
]


def hub_page() -> str:
    cards = "".join(
        card(
            f'{name} <span class="ml-2 rounded-full border border-line px-2.5 py-0.5 align-middle font-mono text-xs normal-case text-slate-300">{tag}</span>',
            body,
            href,
            extra=f'<ul class="mt-4 flex flex-wrap gap-2">{chips(techs)}</ul>',
            mark=sphere_mark(44) if href in ("/projects/sphere/", "/projects/sphere-virtual-lab/") else "",
        )
        for name, href, tag, body, techs in HUB_ITEMS
    )
    p = dict(
        path="/projects/",
        title="Projects & Portfolio | Michael P. Goodman",
        og_title="Projects and Portfolio: Sovereign AI, Infrastructure and Automation",
        meta="Projects by Michael P. Goodman, Rochester NY: PURAVR for PURA syndrome, private local AI, SPHERE Virtual Lab, property quote engine, and OpenBCI pipelines.",
        crumbs=[("Home", "/"), ("Projects", None)],
        page_type="CollectionPage",
        faqs=[
            ("Are these client engagements?", "No client names or results are published. Pages are labeled as reference builds, live projects, capability profiles or service patterns."),
            ("What does each project page include?", "Screenshots, an architecture diagram, outcomes and the technologies used."),
            ("How do I discuss a similar project?", "Use the contact form and pick the topic closest to your need. Clients work directly with Michael P. Goodman."),
        ],
        entities=[
            {
                "@type": "ItemList",
                "@id": f"{SITE}/projects/#list",
                "name": "Projects and portfolio",
                "itemListElement": [
                    {"@type": "ListItem", "position": i + 1, "name": re.sub(r"&amp;", "&", n), "url": f"{SITE}{h}"}
                    for i, (n, h, *_rest) in enumerate(
                        item for item in HUB_ITEMS
                    )
                ],
            }
        ],
        webpage_extra={"mainEntity": {"@id": f"{SITE}/projects/#list"}},
    )
    how = "".join(
        card(t, b)
        for t, b in [
            ("Screenshots", "Real captures of the running system or site, with descriptive alt text."),
            ("Architecture diagrams", "Accessible diagrams that show the data boundary and each component's role."),
            ("Outcomes", "What was delivered, stated plainly, with no invented metrics or client names."),
            ("Technologies used", "The concrete stack, grouped by layer, so you can judge fit quickly."),
        ]
    )
    main = f"""
<section class="mx-auto max-w-6xl px-6 pb-12 pt-10">
  <p class="font-mono text-sm uppercase tracking-widest text-accent">Portfolio &middot; Reference builds and working systems</p>
  <h1 class="mt-4 max-w-4xl font-display text-4xl font-bold leading-tight text-white sm:text-5xl">Projects: sovereign AI, infrastructure and automation builds</h1>
  <p class="mt-6 max-w-3xl text-lg leading-relaxed text-slate-300">Systems designed and built by Michael P. Goodman, a Rochester, NY technology architect with {YEARS_INFRA} years in IT infrastructure. Each page documents the architecture, the technologies used and what the work demonstrates.</p>
  <div class="mt-8 flex flex-wrap gap-4">
    <a href="/case-study/" class="rounded-lg bg-accent px-7 py-3 font-bold text-ink transition-colors hover:bg-amber-300">Start with the case study</a>
    <a href="/contact/" class="rounded-lg border border-line px-7 py-3 font-bold text-white transition-colors hover:border-accent hover:text-accent">Discuss a project</a>
  </div>
</section>

<section class="mx-auto max-w-6xl px-6 pb-16" aria-labelledby="all-projects">
  <h2 id="all-projects" class="font-display text-3xl font-bold text-white">All Michael P. Goodman projects</h2>
  <p class="mt-3 max-w-3xl text-lg text-slate-300">PURAVR assistive virtual reality, open research, live software, a working business and the patterns I apply to client infrastructure.</p>
  <div class="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">{cards}</div>
</section>

<section class="border-y border-line bg-panel/40" aria-labelledby="format">
  <div class="mx-auto max-w-6xl px-6 py-16">
    <h2 id="format" class="font-display text-3xl font-bold text-white">How each project is documented</h2>
    <p class="mt-3 max-w-3xl text-lg text-slate-300">The same four parts on every page, so projects are easy to compare.</p>
    <div class="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">{how}</div>
  </div>
</section>

{faq_html(p['faqs'], 'Projects FAQ')}
{cta_html('Need something like this built for your organization?', 'The engineering is the same whether the system is a simulator, a quote engine or a private AI deployment: clear requirements, tested code and systems you own.', ('See services', '/services/'), ('Email Michael', '/contact/'))}
"""
    return page_shell(p, main)


# --------------------------------------------------------------------------- #
# Write files
# --------------------------------------------------------------------------- #
def write(path: str, content: str) -> None:
    out = ROOT / path.strip("/") / "index.html"
    if CHECK:
        if not out.exists() or out.read_text(encoding="utf-8") != content:
            print("stale", out.relative_to(ROOT))
            sys.exit(1)
        print("ok", out.relative_to(ROOT))
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        if not out.exists() or out.read_text(encoding="utf-8") != content:
            out.write_text(content, encoding="utf-8")
            print("wrote", out.relative_to(ROOT))


def update_sitemap() -> None:
    sm = ROOT / "sitemap.xml"
    text = sm.read_text(encoding="utf-8")
    added = []
    entries = ["/projects/"] + [p["path"] for p in PROJECTS if not p.get("noindex")]
    for path in entries:
        loc = f"{SITE}{path}"
        if f"<loc>{loc}</loc>" in text:
            continue
        added.append(
            f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{TODAY}</lastmod>\n  </url>\n"
        )
    if added and CHECK:
        print("sitemap is missing project URLs")
        sys.exit(1)
    if added:
        text = text.replace("</urlset>", "".join(added) + "</urlset>")
        sm.write_text(text, encoding="utf-8")
        print("sitemap: added", len(added))
    elif CHECK:
        print("sitemap is up to date")


def update_redirects() -> None:
    rd = ROOT / "_redirects"
    text = rd.read_text(encoding="utf-8")
    block = "\n# Virtual Lab lives at one canonical URL (301)\n/projects/sphere/vl  /projects/sphere-virtual-lab/  301\n/projects/sphere/vl/  /projects/sphere-virtual-lab/  301\n"
    if "/projects/sphere/vl  /projects/sphere-virtual-lab/" not in text or "/projects/sphere/vl/  /projects/sphere-virtual-lab/" not in text:
        if CHECK:
            print("redirects are missing Virtual Lab aliases")
            sys.exit(1)
        rd.write_text(text.rstrip("\n") + "\n" + block, encoding="utf-8")
        print("redirects updated")
    elif CHECK:
        print("redirects are up to date")


def main() -> None:
    write("/projects/", hub_page())
    for p in PROJECTS:
        write(p["path"], page_shell(p, project_body(p)))
    update_sitemap()
    update_redirects()


if __name__ == "__main__":
    main()
