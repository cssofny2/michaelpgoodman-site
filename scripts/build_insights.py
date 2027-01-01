#!/usr/bin/env python3
"""Build /insights/ hub, cluster hubs and articles from structured JSON data.

Stdlib only, idempotent, following the existing site patterns:
  * chrome (header/footer) extracted from projects/sphere-virtual-lab/index.html,
    exactly like scripts/build_projects.py, then modified for Insights
    (header slot beside Blog, footer Insights link, ORCID in Connect,
    Fields Of Green footer link removed -- website-creator credit only);
  * article head cloned from the blog-post pattern (article OG/Twitter,
    article:published_time/modified_time/author/section/tag, hero preload);
  * Person node built fresh with the canonical jobTitle
    "Fractional CTO & AI Systems Architect" (the copied legacy node carries
    the old jobTitle and a Fields Of Green sameAs, so it is never copied).

Inputs (default: <root>/content/insights/):
  hubs.json          index hub + cluster hub definitions (see README)
  <anything>.json    one article per file (see README for the schema)

Outputs:
  insights/index.html
  insights/<cluster>/index.html            (only clusters defined in hubs.json
                                            AND with >=1 article present)
  insights/<cluster>/<slug>/index.html     (one per article JSON)
  sitemap.xml        insights <url> blocks appended/updated in place;
                     legacy blocks are preserved byte-for-byte
  blog/feed.xml      insights <item>s prepended/updated; legacy items preserved
  llms.txt           "## Insights" section owned by this generator;
                     "## Other official profiles" normalised (LinkedIn/GitHub/
                     ORCID/SPHERE)

Usage:
  python3 scripts/build_insights.py [--check] [--root DIR] [--content-dir DIR]

--check writes nothing and exits 1 if any output is missing or stale.
Article images are supplied separately at
  /assets/img/insights/<slug>/<filename>.webp
and must land in the same PR: check_site.py resolves sitemap image URLs and
<img src> against files on disk.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

SITE = "https://michaelpgoodman.com"
PERSON_ID = f"{SITE}/#person"
CANONICAL_TITLE = "Fractional CTO & AI Systems Architect"
LINKEDIN = "https://www.linkedin.com/in/michaelpgoodman-ny/"
GITHUB = "https://github.com/cssofny2"
ORCID = "https://orcid.org/0009-0008-3796-5857"
SPHERE = "https://spheredesci.org/"
PERSON_SAMEAS = ["https://www.linkedin.com/in/michaelpgoodman-ny/", "https://github.com/cssofny2", "https://x.com/MichaelPGoodma1", "https://www.youtube.com/@michaelpgoodman", "https://medium.com/@michael-p-goodman", "https://orcid.org/0009-0008-3796-5857", "https://www.crunchbase.com/person/michael-p-goodman", "https://www.facebook.com/profile.php?id=61594396594917"]
CSSNY_SAMEAS = ["https://www.linkedin.com/company/cssofny", "https://www.crunchbase.com/organization/computer-service-specialists-of-new-york-llc"]
SPHERE_SAMEAS = ["https://spheredesci.org/", "https://www.crunchbase.com/organization/sphere-research-llc", "https://www.facebook.com/SPHEREDesci", "https://x.com/spheredesci"]
DISCLOSURE = "AI-assisted draft, edited and fact-checked by Michael P. Goodman."
TAILWIND_FALLBACK = "/assets/tailwind.css?v=20261018d"
CHROME_FALLBACK = "/assets/chrome.css?v=20261019a"

CLUSTER_LABELS = {
    "fractional": "Fractional Leadership",
    "private-ai": "Private AI",
    "multi-agent-automation": "Multi-Agent Automation",
    "microsoft-365": "Microsoft 365",
    "infrastructure": "Infrastructure",
    "resilience": "Resilience & Recovery",
    "rochester-it": "Rochester IT",
    "technical-seo": "Technical SEO",
}

esc = html.escape
WARNINGS: list[str] = []


def warn(msg: str) -> None:
    WARNINGS.append(msg)


# --------------------------------------------------------------------------- #
# Validation helpers
# --------------------------------------------------------------------------- #
KEBAB = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def parse_dt(value: str, field: str, errors: list[str]) -> datetime | None:
    try:
        dt = datetime.fromisoformat(value)
    except (ValueError, TypeError):
        errors.append(f"{field}: not an ISO datetime: {value!r}")
        return None
    if dt.tzinfo is None:
        errors.append(f"{field}: datetime must carry a timezone offset: {value!r}")
        return None
    return dt


def check_len(value: str, lo: int, hi: int, field: str, errors: list[str]) -> None:
    if not lo <= len(value) <= hi:
        errors.append(f"{field}: {len(value)} chars, must be {lo}-{hi}: {value!r}")


def validate_image(img, slug: str, field: str, errors: list[str]) -> None:
    if not isinstance(img, dict):
        errors.append(f"{field}: must be an object {{src, alt, width, height}}")
        return
    src = img.get("src", "")
    pattern = rf"^/assets/img/insights/{re.escape(slug)}/[a-z0-9]+(?:-[a-z0-9]+)*\.webp$"
    if not re.match(pattern, src):
        errors.append(
            f"{field}.src: must match /assets/img/insights/{slug}/<kebab-name>.webp, got {src!r}"
        )
    if not (img.get("alt") or "").strip():
        errors.append(f"{field}.alt: required, descriptive, 8-16 words")
    for dim in ("width", "height"):
        if not isinstance(img.get(dim), int) or img[dim] <= 0:
            errors.append(f"{field}.{dim}: positive integer required")


def validate_cta(cta, field: str, errors: list[str], root: Path) -> None:
    if cta is None:
        return
    for key in ("heading", "text", "label", "href"):
        if not (cta.get(key) or "").strip():
            errors.append(f"{field}.{key}: required")
    href = cta.get("href", "")
    if href and not href.startswith("/"):
        errors.append(f"{field}.href: must be an internal path, got {href!r}")
    # /contact/#topic-<value> fragments must name a real contact-form topic,
    # or check_site.py (correctly) fails the fragment.
    m = re.match(r"^/contact/#topic-([\w-]+)$", href)
    if m:
        contact = root / "contact" / "index.html"
        if contact.exists():
            topics = set(re.findall(r'<option value="([\w-]+)"', contact.read_text(encoding="utf-8")))
            if topics and m.group(1) not in topics:
                errors.append(
                    f"{field}.href: contact topic {m.group(1)!r} not in contact form "
                    f"(known: {', '.join(sorted(topics))})"
                )


def validate_article(a: dict, name: str, root: Path) -> list[str]:
    errors: list[str] = []
    for key in ("slug", "cluster", "keyword", "title", "meta", "h1",
                "datePublished", "dateModified", "body_markdown", "hero", "cta"):
        if key not in a or a[key] in ("", None):
            errors.append(f"{name}: missing required field {key!r}")
    if errors:
        return errors
    if not KEBAB.match(a["slug"]):
        errors.append(f"{name}.slug: kebab-case required: {a['slug']!r}")
    if not KEBAB.match(a["cluster"]):
        errors.append(f"{name}.cluster: kebab-case required: {a['cluster']!r}")
    check_len(a["title"], 50, 60, f"{name}.title", errors)
    check_len(a["meta"], 140, 160, f"{name}.meta", errors)
    pub = parse_dt(a["datePublished"], f"{name}.datePublished", errors)
    mod = parse_dt(a["dateModified"], f"{name}.dateModified", errors)
    if pub and mod and mod < pub:
        errors.append(f"{name}: dateModified is before datePublished")
    validate_image(a["hero"], a["slug"], f"{name}.hero", errors)
    if a.get("diagram"):
        validate_image(a["diagram"], a["slug"], f"{name}.diagram", errors)
    else:
        warn(f"{name}: no diagram image (hero only)")
    validate_cta(a["cta"], f"{name}.cta", errors, root)
    for i, faq in enumerate(a.get("faq") or []):
        if not (faq.get("question") or "").strip() or not (faq.get("answer") or "").strip():
            errors.append(f"{name}.faq[{i}]: question and answer required")
    if "{{diagram}}" in a["body_markdown"] and not a.get("diagram"):
        errors.append(f"{name}: body uses {{{{diagram}}}} but no diagram image is defined")
    return errors


def validate_hub(h: dict, name: str, root: Path) -> list[str]:
    errors: list[str] = []
    for key in ("title", "meta", "h1", "keyword", "body_markdown"):
        if not (h.get(key) or "").strip():
            errors.append(f"{name}: missing required field {key!r}")
    if errors:
        return errors
    check_len(h["title"], 50, 60, f"{name}.title", errors)
    check_len(h["meta"], 140, 160, f"{name}.meta", errors)
    if h.get("dateModified"):
        parse_dt(h["dateModified"], f"{name}.dateModified", errors)
    if h.get("hero"):
        # Hub hero lives under the cluster slug (or "insights" for the index).
        validate_image(h["hero"], h.get("_image_slug", "insights"), f"{name}.hero", errors)
    validate_cta(h.get("cta"), f"{name}.cta", errors, root)
    return errors


# --------------------------------------------------------------------------- #
# Markdown subset renderer (H2-H4, p, ul/ol, table, blockquote, hr, code
# fence, links, strong/em/code, inline images). All raw HTML is escaped.
# --------------------------------------------------------------------------- #
def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "section"


def _inline(text: str) -> str:
    """Render inline markdown on already-escaped text."""
    code_spans: list[str] = []

    def stash_code(m: re.Match) -> str:
        code_spans.append(f"<code>{m.group(1)}</code>")
        return f"\x00{len(code_spans) - 1}\x00"

    text = re.sub(r"`([^`]+)`", stash_code, text)

    def image(m: re.Match) -> str:
        alt, src = m.group(1), m.group(2)
        return f'<img src="{src}" alt="{alt}" loading="lazy" decoding="async">'

    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", image, text)

    def link(m: re.Match) -> str:
        label, href = m.group(1), m.group(2)
        if not re.match(r"^(https?://|mailto:|/|#)", href):
            return label  # drop unsafe/unknown schemes, keep the words
        external = href.startswith(("http://", "https://")) and not href.startswith(SITE)
        attrs = ' target="_blank" rel="noopener"' if external else ""
        return f'<a href="{href}"{attrs}>{label}</a>'

    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\w)\*([^*\n]+)\*(?!\w)", r"<em>\1</em>", text)
    text = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"<em>\1</em>", text)
    for i, span in enumerate(code_spans):
        text = text.replace(f"\x00{i}\x00", span)
    return text


def inline_md(text: str) -> str:
    return _inline(esc(text))


def strip_md(text: str) -> str:
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"[*_`#>]", "", text).strip()


def word_count_md(text: str) -> int:
    plain = re.sub(r"```.*?```", " ", text, flags=re.S)
    plain = strip_md(plain)
    plain = re.sub(r"[|#>-]", " ", plain)
    return len([w for w in plain.split() if re.search(r"[A-Za-z0-9]", w)])


def render_markdown(md: str, diagram_html: str = "") -> str:
    lines = md.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    seen_ids: set[str] = set()
    i = 0

    def heading_id(text: str) -> str:
        base = slugify(strip_md(text))
        candidate, n = base, 2
        while candidate in seen_ids:
            candidate = f"{base}-{n}"
            n += 1
        seen_ids.add(candidate)
        return candidate

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped == "{{diagram}}":
            if diagram_html:
                out.append(diagram_html)
            i += 1
            continue
        if stripped.startswith("```"):
            buf = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1  # closing fence
            out.append(f"<pre><code>{esc(chr(10).join(buf))}</code></pre>")
            continue
        m = re.match(r"^(#{2,4})\s+(.*)$", stripped)
        if m:
            level = len(m.group(1))
            out.append(f'<h{level} id="{heading_id(m.group(2))}">{inline_md(m.group(2))}</h{level}>')
            i += 1
            continue
        if re.match(r"^(-{3,}|\*{3,})$", stripped):
            out.append("<hr>")
            i += 1
            continue
        # Table: header row + |---| separator row.
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(
            r"^\|?[\s:|-]+\|?$", lines[i + 1].strip()
        ) and "-" in lines[i + 1]:
            def cells(row: str) -> list[str]:
                return [c.strip() for c in row.strip().strip("|").split("|")]

            head = cells(stripped)
            i += 2
            body_rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                body_rows.append(cells(lines[i]))
                i += 1
            thead = "".join(
                f'<th scope="col" class="pb-3 pr-4 font-medium">{inline_md(c)}</th>' for c in head
            )
            tbody = ""
            for row in body_rows:
                tds = ""
                for j, c in enumerate(row):
                    if j == 0:
                        tds += f'<th scope="row" class="py-3 pr-4 text-left font-display text-white">{inline_md(c)}</th>'
                    else:
                        tds += f'<td class="py-3 pr-4">{inline_md(c)}</td>'
                tbody += f'<tr class="border-t border-line align-top">{tds}</tr>'
            out.append(
                '<div class="my-6 overflow-x-auto rounded-2xl border border-line bg-panel p-4 sm:p-6">'
                '<table class="w-full min-w-[640px] text-left text-base">'
                f"<thead><tr class=\"text-sm text-muted\">{thead}</tr></thead>"
                f"<tbody>{tbody}</tbody></table></div>"
            )
            continue
        # Lists (flat; indentation is flattened -- documented subset).
        if re.match(r"^([-*]|\d+[.)])\s+", stripped):
            ordered = bool(re.match(r"^\d+[.)]\s+", stripped))
            items = []
            while i < len(lines) and re.match(r"^\s*([-*]|\d+[.)])\s+", lines[i]):
                items.append(re.sub(r"^\s*([-*]|\d+[.)])\s+", "", lines[i]).strip())
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline_md(it)}</li>" for it in items) + f"</{tag}>")
            continue
        if stripped.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append(f"<blockquote><p>{inline_md(' '.join(buf))}</p></blockquote>")
            continue
        # Paragraph: consume until a blank line or another block starts.
        buf = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (not nxt or re.match(r"^(#{2,4})\s", nxt) or nxt.startswith("```")
                    or nxt == "{{diagram}}" or re.match(r"^([-*]|\d+[.)])\s+", nxt)
                    or nxt.startswith("|") or nxt.startswith(">")):
                break
            buf.append(nxt)
            i += 1
        out.append(f"<p>{inline_md(' '.join(buf))}</p>")
    return "\n".join(out)


def outbound_links_md(md: str) -> list[tuple[str, str]]:
    """(anchor text, url) for external links in body markdown, de-duplicated."""
    seen: dict[str, str] = {}
    for label, href in re.findall(r"(?<!!)\[([^\]]+)\]\((https?://[^)\s]+)\)", md):
        if not href.startswith(SITE) and href not in seen:
            seen[href] = strip_md(label)
    return [(label, href) for href, label in seen.items()]


# --------------------------------------------------------------------------- #
# Chrome + entity graph
# --------------------------------------------------------------------------- #
def _extract(pattern: str, text: str, what: str) -> str:
    m = re.search(pattern, text, re.S)
    if not m:
        sys.exit(f"build_insights: could not extract {what} from chrome source page")
    return m.group(0)


class Chrome:
    """Header/footer extracted like build_projects.py, Insights-adjusted.

    Chrome normalised sitewide 2026-12-17 (cross-link pass): Insights sits
    beside Blog in header/footer on every page; footer Connect lists the
    canonical profile set; Fields Of Green footer link removed everywhere
    (website-creator credit only).
    """

    def __init__(self, root: Path):
        source = root / "projects" / "sphere-virtual-lab" / "index.html"
        if not source.exists():
            sys.exit(f"build_insights: chrome source missing: {source}")
        text = source.read_text(encoding="utf-8")
        header = re.sub(r' aria-current="page"', "",
                        _extract(r'<header class="sx-header">.*?</header>', text, "header"))
        footer = _extract(r'<footer class="sx-footer".*?</footer>', text, "footer")

        # Chrome source is sitewide-normalised (2026-12-17 cross-link pass):
        # Insights already sits beside Blog in header/footer. Stay idempotent
        # for older sources that lack it.
        if '<a href="/insights/">Insights</a>' in header:
            header = header.replace('<a href="/insights/">Insights</a>',
                                    '<a href="/insights/" aria-current="page">Insights</a>', 1)
        elif '<a href="/blog/">Blog</a>' in header:
            header = header.replace(
                '<a href="/blog/">Blog</a>',
                '<a href="/insights/" aria-current="page">Insights</a><a href="/blog/">Blog</a>',
                1,
            )
        else:
            sys.exit("build_insights: header has no plain Blog link to slot Insights beside")
        if '<li><a href="/insights/">Insights</a></li>' not in footer and '<li><a href="/blog/">Blog</a></li>' in footer:
            footer = footer.replace(
                '<li><a href="/blog/">Blog</a></li>',
                '<li><a href="/blog/">Blog</a></li><li><a href="/insights/">Insights</a></li>',
                1,
            )
        footer = re.sub(
            r'<li><a href="https://fieldsofgreenrochester\.com/"[^>]*>Fields Of Green</a></li>',
            "", footer,
        )
        if "orcid.org" not in footer and f'href="{GITHUB}"' in footer:
            footer = re.sub(
                r'(<li><a href="https://github\.com/cssofny2"[^>]*>GitHub</a></li>)',
                r'\1<li><a href="' + ORCID + '" rel="me noopener">ORCID</a></li>',
                footer, count=1,
            )
        self.header, self.footer = header, footer
        m = re.search(r'href="(/assets/tailwind\.css\?v=[^"]+)"', text)
        self.tailwind = m.group(1) if m else TAILWIND_FALLBACK
        m = re.search(r'href="(/assets/chrome\.css\?v=[^"]+)"', text)
        self.chrome_css = m.group(1) if m else CHROME_FALLBACK


PERSON = {
    "@type": "Person",
    "@id": PERSON_ID,
    "name": "Michael P. Goodman",
    "givenName": "Michael",
    "familyName": "Goodman",
    "alternateName": "Michael Goodman",
    "image": f"{SITE}/assets/img/michael-p-goodman-headshot-800.webp",
    "url": f"{SITE}/about/",
    "mainEntityOfPage": f"{SITE}/about/",
    "jobTitle": CANONICAL_TITLE,
    "description": (
        "Michael P. Goodman is a Fractional CTO & AI Systems Architect based in "
        "Rochester, NY, specializing in IT infrastructure architecture, "
        "infrastructure automation, private AI systems and multi-agent automation."
    ),
    "address": {
        "@type": "PostalAddress",
        "addressLocality": "Rochester",
        "addressRegion": "NY",
        "addressCountry": "US",
    },
    "knowsAbout": [
        "IT infrastructure architecture",
        "Infrastructure automation",
        "Private AI systems",
        "Multi-agent automation",
        "Fractional CTO leadership",
        "Microsoft 365 administration",
        "Windows Server and Active Directory",
        "Linux and Ubuntu Server administration",
        "Virtualization",
        "Network engineering",
        "Local large language models",
        "Retrieval-augmented generation",
        "Python and PowerShell automation",
        "Disaster recovery",
        "Technical SEO",
    ],
    "hasCredential": [
        {"@type": "EducationalOccupationalCredential",
         "credentialCategory": "certification", "name": name}
        for name in ("MCSE+I", "ITIL Foundation", "CompTIA Network+", "CompTIA A+", "CCIM")
    ],
    # Computer Service Specialists of New York, LLC is ACTIVE; Mike is its
    # President, 2014-present (Mike correction 2026-12-17). SPHERE Research,
    # LLC is a separate founder affiliation. Fields Of Green is deliberately
    # absent everywhere: website-creator credit only, no affiliation claim.
    "worksFor": [
        {"@type": "Organization", "@id": f"{SITE}/#css-ny",
         "name": "Computer Service Specialists of New York, LLC"},
        {"@type": "Organization", "@id": f"{SITE}/#sphere",
         "name": "SPHERE Research, LLC"},
    ],
    "affiliation": [
        {"@type": "Organization", "@id": f"{SITE}/#css-ny",
         "name": "Computer Service Specialists of New York, LLC"},
        {"@type": "Organization", "@id": f"{SITE}/#sphere",
         "name": "SPHERE Research, LLC"},
    ],
    "sameAs": PERSON_SAMEAS,
}

ORGANIZATIONS = [
    {
        "@type": "Organization",
        "@id": f"{SITE}/#css-ny",
        "name": "Computer Service Specialists of New York, LLC",
        "description": (
            "Active technology services company in Rochester, NY. "
            "Michael P. Goodman is President (2014-present)."
        ),
        "address": {
            "@type": "PostalAddress",
            "addressLocality": "Rochester",
            "addressRegion": "NY",
            "addressCountry": "US",
        },
        "sameAs": CSSNY_SAMEAS,
        "employee": {"@id": PERSON_ID},
    },
    {
        "@type": "Organization",
        "@id": f"{SITE}/#sphere",
        "name": "SPHERE Research, LLC",
        "url": SPHERE,
        "description": "Open research organization founded by Michael P. Goodman.",
        "sameAs": SPHERE_SAMEAS,
        "founder": {"@id": PERSON_ID},
    },
]

PROFESSIONAL_SERVICE = {
    "@type": "ProfessionalService",
    "@id": f"{SITE}/#service",
    "name": f"Michael P. Goodman | {CANONICAL_TITLE}",
    "url": f"{SITE}/services/",
    "description": (
        "Fractional CTO and AI systems architecture: IT infrastructure, "
        "infrastructure automation, private AI and multi-agent systems, "
        "from Rochester, NY, serving clients remotely."
    ),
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

WEBSITE = {
    "@type": "WebSite",
    "@id": f"{SITE}/#website",
    "url": f"{SITE}/",
    "name": "Michael P. Goodman",
    "inLanguage": "en-US",
    "publisher": {"@id": PERSON_ID},
}


def breadcrumb_html(crumbs: list[tuple[str, str | None]]) -> str:
    parts = []
    for i, (name, href) in enumerate(crumbs):
        if i:
            parts.append('<li aria-hidden="true">/</li>')
        if href:
            parts.append(f'<li><a class="hover:text-accent" href="{esc(href)}">{esc(name)}</a></li>')
        else:
            parts.append(f'<li aria-current="page" class="text-slate-300">{esc(name)}</li>')
    return (
        '<nav aria-label="Breadcrumb" class="mx-auto max-w-6xl px-6 pt-8 text-sm text-muted">'
        f'<ol class="flex flex-wrap items-center gap-2">{"".join(parts)}</ol></nav>'
    )


def breadcrumb_node(url: str, crumbs: list[tuple[str, str | None]]) -> dict:
    return {
        "@type": "BreadcrumbList",
        "@id": f"{url}#breadcrumb",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name,
             "item": f"{SITE}{href}" if href else url}
            for i, (name, href) in enumerate(crumbs)
        ],
    }


def faq_node(url: str, faqs: list[dict]):
    # FAQPage schema intentionally not emitted (deprecated rich result).
    return None


def faq_html(faqs: list[dict]) -> str:
    items = "".join(
        '<details class="group rounded-xl border border-line bg-panel p-5">'
        f'<summary class="cursor-pointer list-none font-display text-lg font-bold text-white">{esc(f["question"])}</summary>'
        f'<p class="mt-3 leading-relaxed text-slate-300">{inline_md(f["answer"])}</p></details>'
        for f in faqs
    )
    return (
        '<h2 id="frequently-asked-questions">Frequently asked questions</h2>'
        f'<div class="space-y-4">{items}</div>'
    )


def author_box_html() -> str:
    return f"""<aside aria-label="About the author" data-author-box class="mt-14 rounded-2xl border border-line bg-panel p-6 sm:p-8">
    <div class="flex flex-col gap-6 sm:flex-row sm:items-start">
      <img src="/assets/img/michael-p-goodman-headshot-400.jpg" alt="Michael P. Goodman, {CANONICAL_TITLE}, Rochester, NY" width="400" height="400" class="h-36 w-36 rounded-xl border border-line object-cover" loading="lazy" decoding="async">
      <div>
        <p class="font-display text-xl font-bold text-white">About Michael P. Goodman</p>
        <p class="mt-3 text-slate-300">Michael P. Goodman is a {CANONICAL_TITLE} based in Rochester, NY, with 28+ years in IT, and President of Computer Service Specialists of New York, LLC (2014–present). He is separately founder of SPHERE Research, LLC. His specialties are infrastructure architecture and infrastructure automation, alongside private AI systems and multi-agent automation for organizations that cannot send sensitive data to public cloud APIs.</p>
        <p class="mt-3 text-sm text-slate-300"><a class="text-accent underline underline-offset-4" href="/about/">Full biography of Michael P. Goodman</a> · <a class="text-accent underline underline-offset-4" href="/services/">Services</a> · <a class="text-accent underline underline-offset-4" href="mailto:michael@michaelpgoodman.com">michael@michaelpgoodman.com</a></p>
        <p class="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-300"><a class="hover:text-accent" rel="me noopener" target="_blank" href="{LINKEDIN}">LinkedIn</a><a class="hover:text-accent" rel="me noopener" target="_blank" href="{GITHUB}">GitHub: github.com/cssofny2</a><a class="hover:text-accent" rel="me noopener" target="_blank" href="{ORCID}">ORCID</a></p>
      </div>
    </div>
  </aside>"""


def cta_html(cta: dict) -> str:
    secondary = ""
    if cta.get("secondary_label") and cta.get("secondary_href"):
        secondary = (
            f'<a href="{esc(cta["secondary_href"])}" class="rounded-lg border border-line px-8 py-3 '
            f'font-bold text-white transition-colors hover:border-accent hover:text-accent">'
            f'{esc(cta["secondary_label"])}</a>'
        )
    return f"""<section data-insights-cta class="border-t border-line bg-gradient-to-b from-panel to-ink">
  <div class="mx-auto max-w-4xl px-6 py-20 text-center">
    <h2 class="font-display text-3xl font-bold text-white sm:text-4xl">{esc(cta["heading"])}</h2>
    <p class="mx-auto mt-4 max-w-2xl text-lg text-slate-300">{esc(cta["text"])}</p>
    <div class="mt-8 flex flex-wrap items-center justify-center gap-4">
      <a href="{esc(cta["href"])}" class="rounded-lg bg-accent px-8 py-3 font-bold text-ink transition-colors hover:bg-amber-300">{esc(cta["label"])}</a>
      {secondary}
    </div>
  </div>
</section>"""


def figure_html(img: dict, *, hero: bool = False) -> str:
    # Hero is the LCP element: eager + fetchpriority, like the blog template.
    # Diagram/below-fold images are lazy (plan section 5: lazy below fold).
    loading = 'fetchpriority="high"' if hero else 'loading="lazy"'
    caption = ""
    if img.get("caption"):
        caption = (f'<figcaption class="mt-3 text-center text-sm text-muted">'
                   f'{esc(img["caption"])}</figcaption>')
    return (
        '<figure class="my-8">'
        f'<img src="{esc(img["src"])}" alt="{esc(img["alt"])}" width="{img["width"]}" '
        f'height="{img["height"]}" decoding="async" {loading} '
        f'class="w-full rounded-2xl border border-line">{caption}</figure>'
    )


def page_shell(chrome: Chrome, *, path: str, title: str, meta: str, og_title: str,
               og_type: str, og_image: str, og_image_alt: str,
               og_width: int, og_height: int, crumbs, graph: list,
               main_html: str, article_meta: str = "", preload_image: str = "") -> str:
    url = f"{SITE}{path}"
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph},
                    indent=2, ensure_ascii=False)
    preload = (f'\n  <link rel="preload" as="image" href="{esc(preload_image)}">'
               if preload_image else "")
    return f"""<!doctype html>
<html lang="en" class="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(meta)}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
  <meta name="author" content="Michael P. Goodman">
  <meta name="geo.region" content="US-NY">
  <meta name="geo.placename" content="Rochester">
  <link rel="canonical" href="{url}">
  <meta property="og:locale" content="en_US">
  <meta property="og:site_name" content="Michael P. Goodman">
  <meta property="og:title" content="{esc(og_title)}">
  <meta property="og:description" content="{esc(meta)}">
  <meta property="og:type" content="{og_type}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{esc(og_image)}">
  <meta property="og:image:width" content="{og_width}">
  <meta property="og:image:height" content="{og_height}">
  <meta property="og:image:alt" content="{esc(og_image_alt)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(og_title)}">
  <meta name="twitter:description" content="{esc(meta)}">
  <meta name="twitter:image" content="{esc(og_image)}">
  <meta name="twitter:image:alt" content="{esc(og_image_alt)}">{article_meta}{preload}
  <meta name="theme-color" content="#0b0d11">
  <link rel="preconnect" href="https://api.fontshare.com">
  <link rel="preconnect" href="https://cdn.fontshare.com" crossorigin>
  <link rel="preload" as="style" href="https://api.fontshare.com/v2/css?f[]=cabinet-grotesk@500,700&f[]=satoshi@400,500,700&display=swap" onload="this.onload=null;this.rel='stylesheet'">
  <noscript><link href="https://api.fontshare.com/v2/css?f[]=cabinet-grotesk@500,700&f[]=satoshi@400,500,700&display=swap" rel="stylesheet"></noscript>
  <link rel="stylesheet" href="{chrome.tailwind}">
  <link rel="stylesheet" href="{chrome.chrome_css}">
  <link rel="icon" type="image/svg+xml" href="/assets/img/favicon.svg?v=mpg-circle-1">
  <link rel="icon" type="image/x-icon" href="/assets/img/favicon.ico?v=mpg-circle-1">
  <link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32.png?v=mpg-circle-1">
  <link rel="apple-touch-icon" sizes="180x180" href="/assets/img/apple-touch-icon.png?v=mpg-circle-1">
  <link rel="manifest" href="/site.webmanifest">
  <link rel="alternate" type="application/rss+xml" title="Michael P. Goodman: AI Strategy and Infrastructure" href="{SITE}/blog/feed.xml">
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
{chrome.header}

{breadcrumb_html(crumbs)}
<main id="main">
{main_html}
</main>
{chrome.footer}
</body>
</html>
"""


# --------------------------------------------------------------------------- #
# Page renderers
# --------------------------------------------------------------------------- #
def article_path(a: dict) -> str:
    return f"/insights/{a['cluster']}/{a['slug']}/"


def cluster_label(cluster: str, hubs: dict) -> str:
    defined = (hubs.get("clusters") or {}).get(cluster) or {}
    labels = hubs.get("cluster_labels") or {}
    return defined.get("label") or labels.get(cluster) or CLUSTER_LABELS.get(
        cluster, cluster.replace("-", " ").title())


def human_date(dt: datetime) -> str:
    return dt.strftime("%B %-d, %Y")


def render_article(chrome: Chrome, a: dict, hubs: dict, hub_emitted: set[str]) -> str:
    path = article_path(a)
    url = f"{SITE}{path}"
    label = cluster_label(a["cluster"], hubs)
    section = a.get("section") or label
    pub = datetime.fromisoformat(a["datePublished"])
    mod = datetime.fromisoformat(a["dateModified"])
    hero, diagram = a["hero"], a.get("diagram")
    words = word_count_md(a["body_markdown"]) + sum(
        word_count_md(f["question"] + " " + f["answer"]) for f in a.get("faq") or [])
    minutes = max(1, round(words / 200))
    short = a.get("breadcrumb_label") or re.split(r"[|:]", a["title"])[0].strip()
    if a["cluster"] in hub_emitted:
        crumbs = [("Home", "/"), ("Insights", "/insights/"),
                  (label, f"/insights/{a['cluster']}/"), (short, None)]
        eyebrow_href = f"/insights/{a['cluster']}/"
    else:
        # No hub yet for this cluster: breadcrumb must not point at a 404.
        # Cluster is an eyebrow tag into the anchored Insights index section;
        # the URL keeps the cluster segment so nothing moves when the hub lands.
        crumbs = [("Home", "/"), ("Insights", "/insights/"), (short, None)]
        eyebrow_href = f"/insights/#{a['cluster']}"
    tags = a.get("tags") or []
    keywords = ", ".join([a["keyword"]] + [t for t in tags if t.lower() != a["keyword"].lower()])
    citations = [{"@type": "WebPage", "name": name, "url": href}
                 for name, href in outbound_links_md(a["body_markdown"])]
    images = [f"{SITE}{hero['src']}"] + ([f"{SITE}{diagram['src']}"] if diagram else [])
    graph = [
        WEBSITE,
        PERSON,
        *ORGANIZATIONS,
        {
            "@type": "BlogPosting",
            "@id": f"{url}#article",
            "headline": a.get("og_title") or a["h1"],
            "description": a["meta"],
            "inLanguage": "en-US",
            "datePublished": a["datePublished"],
            "dateModified": a["dateModified"],
            "author": {"@id": PERSON_ID},
            "publisher": {"@id": PERSON_ID},
            "mainEntityOfPage": {"@id": f"{url}#webpage"},
            "image": images,
            "articleSection": section,
            "keywords": keywords,
            "wordCount": words,
            **({"citation": citations} if citations else {}),
        },
        {
            "@type": "ImageObject",
            "@id": f"{url}#primaryimage",
            "url": f"{SITE}{hero['src']}",
            "width": hero["width"],
            "height": hero["height"],
            "caption": hero["alt"],
            "creator": {"@type": "Person", "@id": PERSON_ID, "name": "Michael P. Goodman"},
            "creditText": "Michael P. Goodman",
            "copyrightNotice": f"© {pub.year} Michael P. Goodman",
            "license": f"{SITE}/",
            "acquireLicensePage": f"{SITE}/contact/",
        },
        {
            "@type": "WebPage",
            "@id": f"{url}#webpage",
            "url": url,
            "name": a.get("og_title") or a["h1"],
            "description": a["meta"],
            "inLanguage": "en-US",
            "isPartOf": {"@id": f"{SITE}/#website"},
            "author": {"@id": PERSON_ID},
            "datePublished": a["datePublished"],
            "dateModified": a["dateModified"],
            "primaryImageOfPage": {"@id": f"{url}#primaryimage"},
            "breadcrumb": {"@id": f"{url}#breadcrumb"},
        },
        breadcrumb_node(url, crumbs),
    ]
    # Visible FAQ only; no FAQPage schema (deprecated rich result).
    graph.append(PROFESSIONAL_SERVICE)

    article_meta = (
        f'\n  <meta property="article:published_time" content="{esc(a["datePublished"])}">'
        f'\n  <meta property="article:modified_time" content="{esc(a["dateModified"])}">'
        f'\n  <meta property="article:author" content="{SITE}/about/">'
        f'\n  <meta property="article:section" content="{esc(section)}">'
        + "".join(f'\n  <meta property="article:tag" content="{esc(t)}">'
                  for t in ([a["keyword"]] + tags))
    )
    diagram_html = figure_html(diagram) if diagram else ""
    body_html = render_markdown(a["body_markdown"], diagram_html)
    if diagram and "{{diagram}}" not in a["body_markdown"]:
        body_html += "\n" + diagram_html
    if a.get("faq"):
        body_html += "\n" + faq_html(a["faq"])
    main_html = f"""<article class="mx-auto max-w-4xl px-6 pb-16 pt-10">
  <header>
    <p class="font-mono text-sm uppercase tracking-widest text-accent"><a class="hover:text-accent" href="{esc(eyebrow_href)}">{esc(label)}</a></p>
    <h1 class="mt-4 font-display text-4xl font-bold leading-tight text-white sm:text-5xl">{esc(a["h1"])}</h1>
    <p class="mt-5 text-sm text-muted">By <a class="text-slate-300 underline underline-offset-4 hover:text-accent" href="/about/">Michael P. Goodman</a> · {CANONICAL_TITLE} · President, Computer Service Specialists of New York, LLC · Published <time datetime="{pub.date().isoformat()}">{human_date(pub)}</time> · Updated <time datetime="{mod.date().isoformat()}">{human_date(mod)}</time> · {minutes} min read</p>
    <p class="mt-2 text-sm text-muted">{DISCLOSURE}</p>
  </header>
  {figure_html(hero, hero=True)}
  <div data-insights-body class="prose prose-invert prose-lg max-w-none prose-headings:font-display prose-headings:text-white prose-a:text-accent prose-strong:text-white">
{body_html}
  </div>
  {author_box_html()}
</article>
{cta_html(a["cta"])}"""
    return page_shell(
        chrome, path=path, title=a["title"], meta=a["meta"],
        og_title=a.get("og_title") or a["h1"], og_type="article",
        og_image=f"{SITE}{hero['src']}", og_image_alt=hero["alt"],
        og_width=hero["width"], og_height=hero["height"],
        crumbs=crumbs, graph=graph, main_html=main_html,
        article_meta=article_meta, preload_image=hero["src"],
    )


def article_card(a: dict, hubs: dict) -> str:
    pub = datetime.fromisoformat(a["datePublished"])
    return (
        f'<a class="rounded-2xl border border-line bg-panel p-6 transition-colors hover:border-accent" '
        f'href="{article_path(a)}">'
        f'<p class="font-mono text-sm uppercase tracking-widest text-accent">'
        f'{esc(cluster_label(a["cluster"], hubs))}</p>'
        f'<h3 class="mt-2 font-display text-xl font-bold text-white">{esc(a["h1"])}</h3>'
        f'<p class="mt-2 text-slate-300">{esc(a["meta"])}</p>'
        f'<p class="mt-3 text-sm text-muted"><time datetime="{pub.date().isoformat()}">'
        f'{human_date(pub)}</time></p></a>'
    )


def hub_graph(url: str, h: dict, crumbs, page_type: str = "CollectionPage") -> list:
    graph = [
        WEBSITE,
        PERSON,
        *ORGANIZATIONS,
        {
            "@type": page_type,
            "@id": f"{url}#webpage",
            "url": url,
            "name": h.get("og_title") or h["h1"],
            "description": h["meta"],
            "keywords": h["keyword"],
            "inLanguage": "en-US",
            "isPartOf": {"@id": f"{SITE}/#website"},
            "author": {"@id": PERSON_ID},
            "about": {"@id": PERSON_ID},
            **({"dateModified": h["dateModified"]} if h.get("dateModified") else {}),
            "breadcrumb": {"@id": f"{url}#breadcrumb"},
        },
        breadcrumb_node(url, crumbs),
    ]
    graph.append(PROFESSIONAL_SERVICE)
    return graph


def render_cluster_hub(chrome: Chrome, cluster: str, h: dict,
                       articles: list[dict], hubs: dict) -> str:
    path = f"/insights/{cluster}/"
    url = f"{SITE}{path}"
    label = cluster_label(cluster, hubs)
    crumbs = [("Home", "/"), ("Insights", "/insights/"), (label, None)]
    cards = "".join(article_card(a, hubs) for a in articles)
    money = ""
    if h.get("money_page"):
        mp = h["money_page"]
        money = (f'<p class="mt-6 text-lg text-slate-300">Working on this now? See '
                 f'<a class="text-accent underline underline-offset-4" href="{esc(mp["href"])}">'
                 f'{esc(mp["label"])}</a>.</p>')
    hero_html = figure_html(h["hero"], hero=True) if h.get("hero") else ""
    faq = faq_html(h["faq"]) if h.get("faq") else ""
    main_html = f"""<section class="mx-auto max-w-6xl px-6 pb-16 pt-10">
  <p class="font-mono text-sm uppercase tracking-widest text-accent">Insights</p>
  <h1 class="mt-4 font-display text-4xl font-bold leading-tight text-white sm:text-5xl">{esc(h["h1"])}</h1>
  <p class="mt-5 text-sm text-muted">By <a class="text-slate-300 underline underline-offset-4 hover:text-accent" href="/about/">Michael P. Goodman</a> · {CANONICAL_TITLE} · President, Computer Service Specialists of New York, LLC</p>
  {hero_html}
  <div data-insights-body class="prose prose-invert prose-lg max-w-none prose-headings:font-display prose-headings:text-white prose-a:text-accent prose-strong:text-white">
{render_markdown(h["body_markdown"])}
{faq}
  </div>
  {money}
  <h2 id="articles" class="mt-14 font-display text-3xl font-bold text-white">Articles: {esc(label)}</h2>
  <div class="mt-8 grid gap-6 lg:grid-cols-2">{cards}</div>
  {author_box_html()}
</section>
{cta_html(h["cta"]) if h.get("cta") else ""}"""
    hero = h.get("hero")
    return page_shell(
        chrome, path=path, title=h["title"], meta=h["meta"],
        og_title=h.get("og_title") or h["h1"], og_type="website",
        og_image=f"{SITE}{hero['src']}" if hero else f"{SITE}/assets/og/og-insights-{cluster}.webp",
        og_image_alt=hero["alt"] if hero else f"{h['h1']} — Michael P. Goodman",
        og_width=hero["width"] if hero else 1200,
        og_height=hero["height"] if hero else 630,
        crumbs=crumbs, graph=hub_graph(url, h, crumbs), main_html=main_html,
        preload_image=hero["src"] if hero else "",
    )


def render_index(chrome: Chrome, h: dict, articles: list[dict],
                 hubs: dict, hub_emitted: set[str]) -> str:
    path = "/insights/"
    url = f"{SITE}{path}"
    crumbs = [("Home", "/"), ("Insights", None)]
    latest = "".join(
        f'<li><a class="text-accent underline underline-offset-4" href="{article_path(a)}">'
        f'{esc(a["h1"])}</a> <span class="text-muted">({esc(cluster_label(a["cluster"], hubs))})</span></li>'
        for a in articles
    )
    clusters_present = []
    for a in articles:
        if a["cluster"] not in clusters_present:
            clusters_present.append(a["cluster"])
    # Stable order: hubs.json cluster order first, then any extras alphabetically.
    defined_order = list((hubs.get("clusters") or {}).keys())
    clusters_present.sort(key=lambda c: (defined_order.index(c) if c in defined_order else 99, c))
    sections = ""
    for cluster in clusters_present:
        label = cluster_label(cluster, hubs)
        members = [a for a in articles if a["cluster"] == cluster]
        cards = "".join(article_card(a, hubs) for a in members)
        hub_link = ""
        if cluster in hub_emitted:
            hub_link = (f'<p class="mt-3 text-lg text-slate-300">Start with the '
                        f'<a class="text-accent underline underline-offset-4" href="/insights/{cluster}/">'
                        f'{esc(label)} hub</a>.</p>')
        sections += f"""
  <section aria-labelledby="{cluster}">
    <h2 id="{cluster}" class="mt-14 font-display text-3xl font-bold text-white">{esc(label)}</h2>
    {hub_link}
    <div class="mt-8 grid gap-6 lg:grid-cols-2">{cards}</div>
  </section>"""
    hero_html = figure_html(h["hero"], hero=True) if h.get("hero") else ""
    faq = faq_html(h["faq"]) if h.get("faq") else ""
    main_html = f"""<section class="mx-auto max-w-6xl px-6 pb-16 pt-10">
  <p class="font-mono text-sm uppercase tracking-widest text-accent">Insights</p>
  <h1 class="mt-4 font-display text-4xl font-bold leading-tight text-white sm:text-5xl">{esc(h["h1"])}</h1>
  <p class="mt-5 text-sm text-muted">By <a class="text-slate-300 underline underline-offset-4 hover:text-accent" href="/about/">Michael P. Goodman</a> · {CANONICAL_TITLE} · President, Computer Service Specialists of New York, LLC</p>
  {hero_html}
  <div data-insights-body class="prose prose-invert prose-lg max-w-none prose-headings:font-display prose-headings:text-white prose-a:text-accent prose-strong:text-white">
{render_markdown(h["body_markdown"])}
{faq}
  </div>
  <h2 id="latest" class="mt-14 font-display text-3xl font-bold text-white">Latest insights</h2>
  <ul class="mt-6 space-y-3 text-lg text-slate-300">{latest}</ul>
  {sections}
  <p class="mt-14 text-lg text-slate-300">Older technical writing lives on the <a class="text-accent underline underline-offset-4" href="/blog/">blog</a>; services are listed under <a class="text-accent underline underline-offset-4" href="/services/">services</a>.</p>
  {author_box_html()}
</section>
{cta_html(h["cta"]) if h.get("cta") else ""}"""
    hero = h.get("hero")
    return page_shell(
        chrome, path=path, title=h["title"], meta=h["meta"],
        og_title=h.get("og_title") or h["h1"], og_type="website",
        og_image=f"{SITE}{hero['src']}" if hero else f"{SITE}/assets/og/og-insights.webp",
        og_image_alt=hero["alt"] if hero else f"{h['h1']} — Michael P. Goodman",
        og_width=hero["width"] if hero else 1200,
        og_height=hero["height"] if hero else 630,
        crumbs=crumbs, graph=hub_graph(url, h, crumbs), main_html=main_html,
        preload_image=hero["src"] if hero else "",
    )


# --------------------------------------------------------------------------- #
# sitemap.xml / blog/feed.xml / llms.txt surgery (legacy content preserved)
# --------------------------------------------------------------------------- #
def _xml_esc(text: str) -> str:
    return esc(text, quote=True)


def update_sitemap(existing: str, entries: list[dict]) -> str:
    """entries: [{url, lastmod, images:[absolute urls]}] for insights pages."""
    # Drop any previous insights blocks, keep every legacy block untouched.
    def drop(m: re.Match) -> str:
        block = m.group(0)
        loc = re.search(r"<loc>([^<]+)</loc>", block)
        if loc and loc.group(1).startswith(f"{SITE}/insights/"):
            return ""
        return block

    text = re.sub(r"\s*<url>.*?</url>", drop, existing, flags=re.S)
    blocks = ""
    for e in entries:
        blocks += "  <url>\n"
        blocks += f"    <loc>{_xml_esc(e['url'])}</loc>\n"
        blocks += f"    <lastmod>{e['lastmod']}</lastmod>\n"
        for img in e.get("images") or []:
            blocks += (f"    <image:image><image:loc>{_xml_esc(img)}</image:loc>"
                       f"</image:image>\n")
        blocks += "  </url>\n"
    if "</urlset>" not in text:
        sys.exit("build_insights: sitemap.xml has no </urlset>")
    return text.replace("</urlset>", blocks + "</urlset>", 1)


def update_feed(existing: str, articles: list[dict], root: Path) -> str:
    def drop(m: re.Match) -> str:
        block = m.group(0)
        link = re.search(r"<link>([^<]+)</link>", block)
        if link and link.group(1).startswith(f"{SITE}/insights/"):
            return ""
        return block

    text = re.sub(r"\s*<item>.*?</item>", drop, existing, flags=re.S)
    items = ""
    for a in articles:  # newest first, supplied sorted
        url = f"{SITE}{article_path(a)}"
        pub = datetime.fromisoformat(a["datePublished"]).astimezone(timezone.utc)
        hero_file = root / a["hero"]["src"].lstrip("/")
        enclosure = ""
        if hero_file.exists():
            enclosure = (f'\n      <enclosure url="{_xml_esc(SITE + a["hero"]["src"])}" '
                         f'type="image/webp" length="{hero_file.stat().st_size}"/>')
        else:
            warn(f"feed: hero image not on disk yet, enclosure omitted for {a['slug']}: "
                 f"{a['hero']['src']}")
        items += f"""    <item>
      <title>{_xml_esc(a["h1"])}</title>
      <link>{_xml_esc(url)}</link>
      <guid isPermaLink="true">{_xml_esc(url)}</guid>
      <pubDate>{format_datetime(pub)}</pubDate>
      <dc:creator>Michael P. Goodman</dc:creator>
      <category>{_xml_esc(a.get("section") or a["cluster"])}</category>
      <description>{_xml_esc(a["meta"])}</description>{enclosure}
    </item>
"""
    if articles:
        latest = max(datetime.fromisoformat(a["dateModified"]) for a in articles)
        stamp = format_datetime(latest.astimezone(timezone.utc))
        text, n = re.subn(r"<lastBuildDate>[^<]*</lastBuildDate>",
                          f"<lastBuildDate>{stamp}</lastBuildDate>", text, count=1)
        if not n:
            warn("feed: no <lastBuildDate> found to update")
    # Insert before the first remaining (legacy) item, else before </channel>.
    if "<item>" in text:
        text = text.replace("    <item>", items + "    <item>", 1)
    elif "</channel>" in text:
        text = text.replace("  </channel>", items + "  </channel>", 1)
    else:
        sys.exit("build_insights: blog/feed.xml has no <item> or </channel>")
    return text


# Canonical profile list lives in the hand-maintained "## Official profiles"
# section of llms.txt (2026-12-17 cross-link pass). The generator only
# removes the legacy duplicate "## Other official profiles" section.
PROFILES_SECTION = ""


def update_llms(existing: str, index_hub: dict, cluster_hubs: dict,
                articles: list[dict], hubs: dict) -> str:
    lines = ["## Insights",
             f"- [Insights]({SITE}/insights/): {index_hub['meta']}"]
    for cluster, h in cluster_hubs.items():
        lines.append(f"- [{h['h1']}]({SITE}/insights/{cluster}/): {h['meta']}")
    for a in articles:
        lines.append(f"- [{a['h1']}]({SITE}{article_path(a)}): {a['meta']}")
    section = "\n".join(lines) + "\n"

    text = existing
    # Replace a previous generator-owned Insights section, if present.
    text = re.sub(r"## Insights\n.*?(?=\n## |\Z)", "", text, flags=re.S)
    # Drop the legacy duplicate profiles section; canonical list is the
    # hand-maintained "## Official profiles" section.
    text = re.sub(r"## Other official profiles\n.*?(?=\n## |\Z)", "", text, flags=re.S)
    # Append Insights at the end.
    text = text.rstrip("\n") + "\n\n" + section
    # Normalise section spacing so regeneration is byte-idempotent.
    text = re.sub(r"\n{3,}(## Insights)", r"\n\n\1", text)
    return text.rstrip("\n") + "\n"


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def load_inputs(content_dir: Path, root: Path):
    if not content_dir.is_dir():
        sys.exit(f"build_insights: content dir not found: {content_dir}")
    hubs_file = content_dir / "hubs.json"
    if not hubs_file.exists():
        sys.exit(f"build_insights: missing {hubs_file}")
    hubs = json.loads(hubs_file.read_text(encoding="utf-8"))
    articles, errors = [], []
    for f in sorted(content_dir.glob("*.json")):
        if f.name == "hubs.json":
            continue
        try:
            a = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{f.name}: invalid JSON: {exc}")
            continue
        a["_source"] = f.name
        errors += validate_article(a, f.name, root)
        articles.append(a)
    if not articles:
        errors.append(f"no article JSON files in {content_dir}")
    seen = {}
    for a in articles:
        key = (a.get("cluster"), a.get("slug"))
        if key in seen:
            errors.append(f"duplicate article {key} in {a['_source']} and {seen[key]}")
        seen[key] = a.get("_source")
    index_hub = hubs.get("index") or {}
    index_hub["_image_slug"] = "insights"
    errors += validate_hub(index_hub, "hubs.json:index", root)
    for cluster, h in (hubs.get("clusters") or {}).items():
        h["_image_slug"] = cluster
        errors += validate_hub(h, f"hubs.json:clusters.{cluster}", root)
    if errors:
        print("build_insights: input validation failed:")
        for e in errors:
            print(f"- {e}")
        sys.exit(2)
    articles.sort(key=lambda a: (a["datePublished"], a["slug"]), reverse=True)
    return hubs, index_hub, articles


def build_outputs(root: Path, content_dir: Path) -> dict[str, str]:
    hubs, index_hub, articles = load_inputs(content_dir, root)
    chrome = Chrome(root)
    by_cluster: dict[str, list[dict]] = {}
    for a in articles:
        by_cluster.setdefault(a["cluster"], []).append(a)
    defined = hubs.get("clusters") or {}
    hub_emitted = {c for c in defined if by_cluster.get(c)}
    for c in defined:
        if c not in hub_emitted:
            warn(f"cluster hub /insights/{c}/ defined but no articles present; skipped")
    for c in by_cluster:
        if c not in defined:
            warn(f"cluster {c!r} has articles but no hub definition; "
                 f"breadcrumb uses /insights/#{c} eyebrow")

    outputs: dict[str, str] = {}
    outputs["insights/index.html"] = render_index(
        chrome, index_hub, articles, hubs, hub_emitted)
    cluster_hubs = {c: defined[c] for c in defined if c in hub_emitted}
    for cluster, h in cluster_hubs.items():
        outputs[f"insights/{cluster}/index.html"] = render_cluster_hub(
            chrome, cluster, h, by_cluster[cluster], hubs)
    for a in articles:
        outputs[f"insights/{a['cluster']}/{a['slug']}/index.html"] = render_article(
            chrome, a, hubs, hub_emitted)

    # Sitemap entries with honest lastmod = dateModified (hubs: max of hub
    # dateModified and member articles; index: max article dateModified).
    def lastmod(*values: str) -> str:
        return max(datetime.fromisoformat(v) for v in values if v).date().isoformat()

    entries = [{
        "url": f"{SITE}/insights/",
        "lastmod": lastmod(index_hub.get("dateModified", ""),
                           *[a["dateModified"] for a in articles]),
        "images": [f"{SITE}{index_hub['hero']['src']}"] if index_hub.get("hero") else [],
    }]
    for cluster, h in cluster_hubs.items():
        entries.append({
            "url": f"{SITE}/insights/{cluster}/",
            "lastmod": lastmod(h.get("dateModified", ""),
                               *[a["dateModified"] for a in by_cluster[cluster]]),
            "images": [f"{SITE}{h['hero']['src']}"] if h.get("hero") else [],
        })
    for a in sorted(articles, key=lambda x: article_path(x)):
        images = [f"{SITE}{a['hero']['src']}"]
        if a.get("diagram"):
            images.append(f"{SITE}{a['diagram']['src']}")
        entries.append({"url": f"{SITE}{article_path(a)}",
                        "lastmod": lastmod(a["dateModified"]), "images": images})

    for rel, updater in (
        ("sitemap.xml", lambda text: update_sitemap(text, entries)),
        ("blog/feed.xml", lambda text: update_feed(text, articles, root)),
        ("llms.txt", lambda text: update_llms(text, index_hub, cluster_hubs, articles, hubs)),
    ):
        source = root / rel
        if not source.exists():
            sys.exit(f"build_insights: required existing file missing: {source}")
        outputs[rel] = updater(source.read_text(encoding="utf-8"))
    return outputs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="write nothing; exit 1 if outputs are missing/stale")
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                    help="site root (default: parent of scripts/)")
    ap.add_argument("--content-dir", type=Path, default=None,
                    help="article/hub JSON dir (default: <root>/content/insights)")
    args = ap.parse_args()
    root = args.root.resolve()
    content_dir = (args.content_dir or root / "content" / "insights").resolve()

    outputs = build_outputs(root, content_dir)
    for w in WARNINGS:
        print(f"warning: {w}")

    if args.check:
        stale = []
        for rel, text in sorted(outputs.items()):
            target = root / rel
            if not target.exists():
                stale.append(f"{rel}: missing (run build_insights.py)")
            elif target.read_text(encoding="utf-8") != text:
                stale.append(f"{rel}: stale (run build_insights.py)")
        insights_dir = root / "insights"
        if insights_dir.is_dir():
            for page in sorted(insights_dir.rglob("index.html")):
                rel = page.relative_to(root).as_posix()
                if rel not in outputs and "noindex" not in page.read_text(encoding="utf-8"):
                    stale.append(f"{rel}: orphan insights page not generated from content data")
        if stale:
            print(f"build_insights --check failed ({len(stale)} issue(s)):")
            for s in stale:
                print(f"- {s}")
            return 1
        print(f"build_insights --check passed ({len(outputs)} outputs up to date).")
        return 0

    for rel, text in sorted(outputs.items()):
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8")
            print(f"wrote {rel}")
        else:
            print(f"unchanged {rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
