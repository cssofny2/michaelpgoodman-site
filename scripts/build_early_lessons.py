#!/usr/bin/env python3
"""Build /about/early-entrepreneurial-lessons/index.html.

Article text is stored here verbatim (author-supplied first-person narrative).
Header and footer are copied from /about/index.html so navigation stays identical
site-wide; this page sits under About, so the About nav item keeps aria-current.
Idempotent. `--check` exits 1 if the committed page is stale.

Usage:
    python3 scripts/build_early_lessons.py
    python3 scripts/build_early_lessons.py --check
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://michaelpgoodman.com"
SLUG = "/about/early-entrepreneurial-lessons/"
URL = SITE + SLUG
PERSON = f"{SITE}/#person"
WEBSITE = f"{SITE}/#website"
PUBLISHED = "2026-10-20"
HEADSHOT_ALT = "Headshot of Michael P. Goodman in a dark suit jacket and white dress shirt against a gray background"

TITLE = "Early Entrepreneurial Lessons From Two Teen Businesses | Michael P. Goodman"
OG_TITLE = "My First Two Businesses Taught Me More Than College Ever Could | Michael P. Goodman"
HEADLINE = "My First Two Businesses Taught Me More Than College Ever Could"
DESC = (
    "Lessons from a failed Unix hosting venture at 15 and founding Infco Systems at 18: build the audience "
    "before the product, and other rules Michael P. Goodman still runs on."
)
LEDE = "Long before I was managing servers, building AI systems, or designing infrastructure, I was a teenager convinced that technology could become a business."

# (heading or None, [(css_class or None, text), ...])
SECTIONS = [
    (None, [
        (None, "My first entrepreneurial lesson arrived when I was fifteen years old."),
        (None, "My brother and I decided to start a company selling Unix shell accounts. At the time, it seemed like a great idea. I convinced him to invest in a server, and he spent thousands of dollars funding the project. I spent months learning everything I could, building the server, configuring services, and preparing the platform for customers."),
        (None, "We offered shell accounts for $15 and $20 per month."),
        (None, "We never acquired a single paying customer."),
        (None, "Not one."),
        (None, "Looking back, the reason was obvious. We focused entirely on the product and almost none of the marketing. We built the infrastructure, configured the technology, and prepared the service, but we had no meaningful strategy for reaching customers. We assumed that if we built something useful, people would somehow find it."),
        (None, "They didn't."),
        (None, "That experience taught me one of the most valuable business lessons of my life:"),
        ("pull", "\"It doesn't matter how good a product is if nobody knows it exists.\""),
        (None, "Technology, by itself, is rarely enough. A product must solve a problem, but it also needs a plan for visibility, distribution, and customer acquisition. I learned that lesson at fifteen, and it has influenced every business and technical project I've worked on since."),
    ]),
    ("The Silent Auction That Changed Everything", [
        (None, "A few years later, at eighteen, I started my first serious company: Infco Systems."),
        (None, "I incorporated the company as an S-Corporation and invited two close friends to join me."),
        (None, "At roughly the same time, another technology company in the area closed its doors. It left behind an enormous inventory of equipment: servers, monitors, networking hardware, hard drives, memory, desks, racks, and nearly everything a young IT company could need."),
        (None, "The assets were being sold through a single-entry silent auction."),
        (None, "You inspected the equipment, submitted one bid, and waited."),
        (None, "I had never participated in anything like it before."),
        (None, "After looking through the inventory, I submitted a bid of $11,500. I did not really know what I was doing, and I was almost certain I was not going to win."),
        (None, "I won."),
        (None, "What arrived next was both exciting and terrifying."),
        (None, "I suddenly owned what I estimated was more than $80,000 worth of technology equipment. What had been a business idea immediately became a real operation with physical assets, inventory, and responsibility."),
        (None, "Instead of needing to buy infrastructure piece by piece, I had an entire technology environment available from day one."),
    ]),
    ("Starting a Business During the Dot-Com Era", [
        (None, "Infco Systems officially launched in March 2000."),
        (None, "The timing was remarkable."),
        (None, "The technology industry was experiencing the height of the dot-com boom. Venture capital was abundant. Technology companies seemed unstoppable. The future felt unlimited."),
        (None, "That optimism did not last long."),
        (None, "The market began unraveling as the dot-com bubble burst, and the events of September 11 added another layer of economic uncertainty only months later."),
        (None, "For an eighteen-year-old business owner, it was a crash course in reality."),
        (None, "I was trying to run a technology company while attending Monroe Community College full time. My partners were not nearly as committed to the business as I was, and most of the responsibility eventually landed on my shoulders."),
        (None, "At the time, it felt overwhelming."),
        (None, "Today, I view it differently."),
        (None, "It was an education I could never have purchased in a classroom."),
    ]),
    ("What I Actually Learned", [
        (None, "Infco Systems taught me lessons that continue to influence how I approach business, technology, and leadership today."),
        (None, "I learned that partnerships only work when commitment levels are aligned."),
        (None, "I learned that ownership means accepting responsibility when nobody else is willing to."),
        (None, "I learned that there is a significant difference between having assets and having customers."),
        (None, "I learned that cash flow matters more than enthusiasm."),
        (None, "I learned that timing matters."),
        (None, "Most importantly, I learned that knowing technology and building a successful business are not the same thing."),
        (None, "A business requires sales, marketing, operations, customer relationships, financial discipline, and execution. Technical expertise is valuable, but it is only one component of a much larger system."),
    ]),
    ("The Best Degree I Never Finished", [
        (None, "Looking back, dropping out after my first semester at Monroe Community College was one of the best decisions I ever made."),
        (None, "College was not the problem."),
        (None, "I simply found myself learning at a much faster rate by building real businesses and solving real problems."),
        (None, "Starting Infco Systems at eighteen forced me to make decisions with real consequences. Every success mattered. Every mistake cost something. Every lesson was immediate and unforgettable."),
        (None, "Those experiences shaped the way I think today."),
        (None, "Nearly three decades later, whether I am evaluating infrastructure architecture, designing AI systems, troubleshooting complex failures, or developing initiatives like Project S.P.H.E.R.E., I still rely on lessons that originated from those early businesses."),
        (None, "The technology has changed dramatically."),
        (None, "The fundamentals of business have not."),
        ("creed", "Build something valuable."),
        ("creed", "Make sure people know about it."),
        ("creed", "Stay curious."),
        ("creed", "Take responsibility."),
        ("creed", "Keep learning."),
        ("creed", "Never waste a good failure."),
    ]),
]


def esc(s):
    return html.escape(s, quote=False)


def p(cls, text):
    return f'<p class="{cls}">{esc(text)}</p>' if cls else f"<p>{esc(text)}</p>"


def sections_html():
    out = []
    for i, (h, paras) in enumerate(SECTIONS):
        head = f"<h2>{esc(h)}</h2>\n        " if h else ""
        body = "\n        ".join(p(c, t) for c, t in paras)
        out.append(
            f'<section class="section"{"" if h else " id=\"story\""}>\n  <div class="section-inner">\n'
            f'    <div class="prose">\n        {head}{body}\n    </div>\n  </div>\n</section>'
        )
    return "\n\n".join(out)


def jsonld():
    person_addr = {"@type": "PostalAddress", "addressLocality": "Rochester", "addressRegion": "NY", "addressCountry": "US"}
    profiles = ["https://www.linkedin.com/in/michaelpgoodman-ny/", "https://github.com/cssofny2", "https://x.com/MichaelPGoodma1", "https://www.youtube.com/@michaelpgoodman", "https://medium.com/@michael-p-goodman", "https://orcid.org/0009-0008-3796-5857", "https://www.crunchbase.com/person/michael-p-goodman", "https://www.facebook.com/profile.php?id=61594396594917"]
    graph = [
        {
            "@type": "Article",
            "@id": f"{URL}#article",
            "headline": HEADLINE,
            "description": DESC,
            "author": {"@type": "Person", "@id": PERSON, "name": "Michael P. Goodman", "sameAs": profiles},
            "publisher": {"@id": PERSON},
            "datePublished": PUBLISHED,
            "dateModified": PUBLISHED,
            "inLanguage": "en-US",
            "image": f"{SITE}/assets/og/og-about-early-entrepreneurial-lessons.webp",
            "mainEntityOfPage": {"@id": f"{URL}#webpage"},
            "isPartOf": {"@id": f"{URL}#webpage"},
            "about": [{"@id": PERSON}, {"@id": f"{SITE}/#infco-systems"}],
            "keywords": "Michael P. Goodman, early entrepreneurial lessons, Infco Systems, first businesses, technology entrepreneur",
        },
        {
            "@type": "WebPage",
            "@id": f"{URL}#webpage",
            "url": URL,
            "name": TITLE,
            "description": DESC,
            "inLanguage": "en-US",
            "isPartOf": {"@id": WEBSITE},
            "breadcrumb": {"@id": f"{URL}#breadcrumb"},
        },
        {
            "@type": "BreadcrumbList",
            "@id": f"{URL}#breadcrumb",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
                {"@type": "ListItem", "position": 2, "name": "About", "item": f"{SITE}/about/"},
                {"@type": "ListItem", "position": 3, "name": "Early Entrepreneurial Lessons", "item": URL},
            ],
        },
        {
            "@type": "WebSite",
            "@id": WEBSITE,
            "url": f"{SITE}/",
            "name": "Michael P. Goodman",
            "alternateName": ["Michael P Goodman", "Michael Goodman"],
            "inLanguage": "en-US",
        },
        {
            "@type": "Person",
            "@id": PERSON,
            "name": "Michael P. Goodman",
            "alternateName": ["Michael P Goodman", "Michael Goodman"],
            "url": f"{SITE}/",
            "image": f"{SITE}/michael-p-goodman.jpg",
            "jobTitle": "Fractional CTO & AI Systems Architect",
            "address": person_addr,
            "sameAs": profiles,
        },
        {
            "@type": "Organization",
            "@id": f"{SITE}/#infco-systems",
            "name": "Infco Systems, Inc.",
            "foundingDate": "2000-03",
            "founder": {"@id": PERSON},
        },
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, indent=2, ensure_ascii=False)


STYLE = """<style>
.byline{margin:var(--space-4,16px) 0 0;color:var(--color-text-muted,#a0a6b2)}
.article-related{margin-top:var(--space-8,32px)}
.article-related .chips a{text-decoration:none}
</style>"""

BODY = """<main id="main">
<article>

<section class="page-hero">
  <div class="page-hero-inner page-hero-grid">
    <div class="page-hero-copy">
      <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> <span>/</span> <a href="/about/">About</a> <span>/</span> <span>Early entrepreneurial lessons</span></nav>
      <div class="eyebrow">Early entrepreneurial lessons</div>
      <h1>{{HEADLINE}}</h1>
      <p class="byline">By <a href="/biography/">Michael P. Goodman</a> &middot; Published <time datetime="{{PUBLISHED}}">{{PUBLISHED}}</time></p>
      <p class="lede">{{LEDE}}</p>
    </div>
    <div class="page-hero-portrait">
      <picture><source type="image/avif" srcset="/assets/img/michael-p-goodman-headshot-400.avif 400w, /assets/img/michael-p-goodman-headshot-800.avif 800w" sizes="(max-width: 860px) 200px, 320px"><source type="image/webp" srcset="/assets/img/michael-p-goodman-headshot-400.webp 400w, /assets/img/michael-p-goodman-headshot-800.webp 800w" sizes="(max-width: 860px) 200px, 320px"><img src="/assets/img/michael-p-goodman-headshot-400.jpg" alt="{{HEADSHOT_ALT}}" width="400" height="400" loading="eager" fetchpriority="high" decoding="async"></picture>
    </div>
  </div>
</section>

{{SECTIONS}}

<section class="section">
  <div class="section-inner">
    <nav class="article-related" aria-label="Related pages">
      <p class="section-footnote">Continue with Michael P. Goodman&rsquo;s story:</p>
      <div class="chips"><a href="/biography/"><span>Full biography</span></a><a href="/about/#career-timeline"><span>Career timeline</span></a><a href="/about/"><span>About</span></a><a href="/case-study/"><span>Project S.P.H.E.R.E. case study</span></a></div>
    </nav>
  </div>
</section>

</article>

<section class="contact">
  <div class="contact-inner">
    <h2>Work directly with Michael P. Goodman</h2>
    <p>Tell me what you are trying to build, fix or decide. The contact form routes your topic to the right conversation.</p>
    <div class="contact-links">
      <a class="button primary" href="/contact/">Start a conversation</a>
    </div>
  </div>
</section>

</main>"""


def chrome():
    about = (ROOT / "about" / "index.html").read_text(encoding="utf-8")
    header = re.search(r'<header class="sx-header">.*?</header>', about, re.S).group(0)
    footer = re.search(r'<footer class="sx-footer".*?</footer>', about, re.S).group(0)
    return header, footer


def render():
    header, footer = chrome()
    body = BODY.replace("{{SECTIONS}}", sections_html())
    for k, v in {
        "{{HEADLINE}}": esc(HEADLINE),
        "{{PUBLISHED}}": PUBLISHED,
        "{{LEDE}}": esc(LEDE),
        "{{HEADSHOT_ALT}}": HEADSHOT_ALT,
    }.items():
        body = body.replace(k, v)
    t, ot, d = (html.escape(x, quote=True) for x in (TITLE, OG_TITLE, DESC))
    card = f"{SITE}/assets/og/og-about-early-entrepreneurial-lessons.webp"
    card_alt = html.escape(f"{HEADLINE} — Michael P. Goodman", quote=True)
    head = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{t}</title>
  <meta name="description" content="{d}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
  <meta name="author" content="Michael P. Goodman">
  <link rel="canonical" href="{URL}">
  <meta property="og:locale" content="en_US">
  <meta property="og:site_name" content="Michael P. Goodman">
  <meta property="og:title" content="{ot}">
  <meta property="og:description" content="{d}">
  <meta property="og:type" content="article">
  <meta property="article:author" content="{SITE}/biography/">
  <meta property="article:published_time" content="{PUBLISHED}">
  <meta property="og:url" content="{URL}">
  <meta property="og:image" content="{card}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{card_alt}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{ot}">
  <meta name="twitter:description" content="{d}">
  <meta name="twitter:image" content="{card}">
  <meta name="twitter:image:alt" content="{card_alt}">
  <meta name="theme-color" content="#0b0d11">

  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="preload" as="style" href="https://api.fontshare.com/v2/css?f[]=cabinet-grotesk@500,700&f[]=satoshi@400,500,700&display=swap" onload="this.onload=null;this.rel='stylesheet'">
  <link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500&display=swap" onload="this.onload=null;this.rel='stylesheet'">
  <noscript><link href="https://api.fontshare.com/v2/css?f[]=cabinet-grotesk@500,700&f[]=satoshi@400,500,700&display=swap" rel="stylesheet"><link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet"></noscript>

  <link rel="stylesheet" href="/assets/site.css?v=20261019a">
  <link rel="stylesheet" href="/assets/chrome.css?v=20261019a">
  <script type="application/ld+json">
{jsonld()}
</script>
  <script>
    (function () {{
      var prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
      document.documentElement.setAttribute('data-theme', prefersDark ? 'dark' : 'light');
    }})();
  </script>
<link rel="icon" type="image/svg+xml" href="/assets/img/favicon.svg?v=mpg-circle-1"><link rel="icon" type="image/x-icon" href="/assets/img/favicon.ico?v=mpg-circle-1"><link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32.png?v=mpg-circle-1"><link rel="apple-touch-icon" sizes="180x180" href="/assets/img/apple-touch-icon.png?v=mpg-circle-1">
  {STYLE}
  <link rel="manifest" href="/site.webmanifest">
  <link rel="alternate" type="application/rss+xml" title="Michael P. Goodman: AI Strategy and Infrastructure" href="{SITE}/blog/feed.xml">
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
<body>
"""
    return head + '<a class="skip-link" href="#main">Skip to main content</a>\n' + header + "\n" + body + "\n" + footer + "\n</body></html>\n"


def main():
    out = ROOT / "about" / "early-entrepreneurial-lessons" / "index.html"
    page = render()
    if "--check" in sys.argv:
        if not out.exists() or out.read_text(encoding="utf-8") != page:
            print("early-entrepreneurial-lessons/index.html is out of date; run scripts/build_early_lessons.py")
            return 1
        print("early-entrepreneurial-lessons/index.html is up to date")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({len(page):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
