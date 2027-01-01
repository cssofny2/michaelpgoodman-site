#!/usr/bin/env python3
"""Build /biography/index.html, the canonical long-form biography of Michael P. Goodman.

* Figures that repeat across the site (years of experience, review date) come from
  scripts/site-constants.json, so they change in one edit.
* The header and footer are copied verbatim from /about/index.html so navigation stays
  identical on every page. Re-run this script after any site-wide nav/footer change.
* JSON-LD is built from Python dicts (always valid JSON) and the FAQ text is shared
  between the visible HTML and the FAQPage schema.
* Idempotent. `--check` exits 1 if the committed page is out of date.

Usage:
    python3 scripts/build_biography.py
    python3 scripts/build_biography.py --check
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
C = json.loads((ROOT / "scripts" / "site-constants.json").read_text(encoding="utf-8"))
SITE = C["site_url"]
URL = f"{SITE}/biography/"
PERSON = f"{SITE}/#person"
WEBSITE = f"{SITE}/#website"
HEADSHOT_ALT = "Headshot of Michael P. Goodman in a dark suit jacket and white dress shirt"

TITLE = "Michael P. Goodman Biography | Fractional CTO & AI Systems Architect"
DESC = (
    f"Biography of Michael P. Goodman, a Fractional CTO & AI Systems Architect in Rochester, NY with {C['years_it']} "
    "years in IT infrastructure and automation."
)
SCHEMA_DESC = DESC + " Career, companies, and research."

# --------------------------------------------------------------------------- #
# Roles table (dates exactly as published on this site; a dash means none published)
# --------------------------------------------------------------------------- #
ROLES = [
    ("Jr. Systems Administrator", "MMI Technologies", "—", "1998–1999"),
    ("President &amp; CEO", "Infco Systems, Inc.", "—", "2000–2002"),
    ("Onsite IT Specialist", "Computer Outlet Company", "Cicero, NY", "2002–2003"),
    ("IT Manager", "Michelson Realty Company", "St. Louis, MO", "2004–2005"),
    ("President", "Computer Service Specialists of Missouri", "Missouri", "2008–2012"),
    ("President", "Computer Service Specialists of New York, LLC", "Rochester, NY", "2014–present"),
    ("Commercial real estate acquisitions", "Michelson Realty Company", "St. Louis, MO", "—"),
    ("Systems Administrator", "John Henry Foster Company", "St. Louis, MO", "—"),
    ("VP of Operations", "Technology Service Solutions (TSS Missouri)", "Creve Coeur, MO", "—"),
    ("Principal Owner", "BizBackup Worldwide Services", "St. Louis, MO", "—"),
    ("Founder &amp; Principal Architect", "Project S.P.H.E.R.E. (SPHERE Research, LLC)", "—", "Current"),
    ("Website Creator", "Fields Of Green website and Property Quote Engine (portfolio credit only)", "Rochester, NY", "—"),
]

FAQ = [
    (
        "Who is Michael P. Goodman?",
        f"Michael P. Goodman is a Fractional CTO & AI Systems Architect based in Rochester, New York, specializing in IT "
        f"infrastructure and automation, with {C['years_it']} years of IT infrastructure experience and "
        f"{C['years_business']} years of technology business ownership.",
    ),
    (
        "Where is Michael P. Goodman based?",
        "He is based in Rochester, New York. He works remote-first with clients nationwide and works with "
        "local and regional organizations in New York State.",
    ),
    (
        "What does Michael P. Goodman do today?",
        "He designs sovereign IT and AI architecture: secure local LLM deployments, private enterprise RAG, "
        "IT infrastructure automation and Fractional CTO advisory for organizations that cannot send data to "
        "public AI APIs.",
    ),
    (
        "What certifications does Michael P. Goodman hold?",
        "MCSE+I, ITIL Foundation, CompTIA Network+, CompTIA A+ and CCIM. MCSE+I and ITIL are legacy "
        "credentials, and CCIM is a commercial real estate designation.",
    ),
    (
        "Which companies has Michael P. Goodman led?",
        "He is President of Computer Service Specialists of New York, LLC (2014–present). Earlier, he was president of Computer "
        "Service Specialists of Missouri (2008–2012) and president and CEO of Infco Systems, Inc. (2000–2002). "
        "He founded Project S.P.H.E.R.E. (SPHERE Research, LLC). He created the Fields Of Green website and its Property Quote Engine as a website-creator portfolio credit.",
    ),
    (
        "Is Project S.P.H.E.R.E. institutionally endorsed research?",
        "No. Project S.P.H.E.R.E. is exploratory, open and reproducible research at the proposal stage. It is "
        "not institutionally endorsed, and nothing published about it is a scientific result.",
    ),
]

STYLE = """<style>
.bio-facts{display:grid;grid-template-columns:minmax(150px,220px) 1fr;gap:var(--space-3,12px) var(--space-6,24px);margin:var(--space-6,24px) 0 0;max-width:900px}
.bio-facts dt{font-weight:700}
.bio-facts dd{margin:0}
@media(max-width:620px){.bio-facts{grid-template-columns:1fr}.bio-facts dd{margin-bottom:var(--space-3,12px)}}
.bio-toc{margin-top:var(--space-6,24px)}
.bio-toc .chips a{text-decoration:none}
.role-table-wrap{overflow-x:auto;margin-top:var(--space-6,24px)}
.role-table{border-collapse:collapse;width:100%;min-width:640px;font-size:var(--text-sm,.9375rem)}
.role-table caption{text-align:left;padding-bottom:var(--space-3,12px);color:var(--color-text-faint,#8a93a3)}
.role-table th,.role-table td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--color-border,#2a3140);vertical-align:top}
.bio-subhead{margin-top:var(--space-8,32px)}
</style>"""


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def roles_table() -> str:
    rows = "\n".join(
        f"<tr><th scope=\"row\">{r}</th><td>{o}</td><td>{l}</td><td>{y}</td></tr>" for r, o, l, y in ROLES
    )
    return (
        '<div class="role-table-wrap"><table class="role-table">\n'
        "<caption>Roles held by Michael P. Goodman. A dash means this site does not publish a location or dates for that role.</caption>\n"
        "<thead><tr><th scope=\"col\">Role</th><th scope=\"col\">Organization</th><th scope=\"col\">Location</th><th scope=\"col\">Years</th></tr></thead>\n"
        f"<tbody>\n{rows}\n</tbody></table></div>"
    )


def faq_html() -> str:
    return "\n".join(f"<h3>{esc(q)}</h3>\n<p>{esc(a)}</p>" for q, a in FAQ)


# --------------------------------------------------------------------------- #
# JSON-LD
# --------------------------------------------------------------------------- #
def jsonld() -> str:
    def org(name, city=None, region=None, alt=None):
        o = {"@type": "Organization", "name": name}
        if alt:
            o["alternateName"] = alt
        if city:
            o["address"] = {
                "@type": "PostalAddress",
                "addressLocality": city,
                "addressRegion": region,
                "addressCountry": "US",
            }
        return o

    cred = lambda n: {"@type": "EducationalOccupationalCredential", "credentialCategory": "certification", "name": n}
    graph = [
        {
            "@type": "ProfilePage",
            "@id": f"{URL}#webpage",
            "url": URL,
            "name": "Michael P. Goodman Biography",
            "description": SCHEMA_DESC,
            "inLanguage": "en-US",
            "datePublished": C["last_reviewed"] + "T12:00:00-04:00",
            "dateModified": C["last_reviewed"] + "T12:00:00-04:00",
            "isPartOf": {"@id": WEBSITE},
            "about": {"@id": PERSON},
            "mainEntity": {"@id": PERSON},
            "breadcrumb": {"@id": f"{URL}#breadcrumb"},
            "primaryImageOfPage": {"@id": f"{URL}#primaryimage"},
        },
        {
            "@type": "ImageObject",
            "@id": f"{URL}#primaryimage",
            "url": f"{SITE}/michael-p-goodman.jpg",
            "contentUrl": f"{SITE}/michael-p-goodman.jpg",
            "width": 1254,
            "height": 1254,
            "caption": HEADSHOT_ALT,
            "creator": {"@type": "Person", "@id": PERSON, "name": "Michael P. Goodman"},
            "creditText": "Michael P. Goodman",
            "copyrightNotice": "© 2026 Michael P. Goodman",
            "license": f"{SITE}/",
            "acquireLicensePage": f"{SITE}/contact/",
        },
        {
            "@type": "BreadcrumbList",
            "@id": f"{URL}#breadcrumb",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
                {"@type": "ListItem", "position": 2, "name": "Biography", "item": URL},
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
            "givenName": "Michael",
            "additionalName": "P.",
            "familyName": "Goodman",
            "url": f"{SITE}/",
            "mainEntityOfPage": f"{SITE}/about/",
            "image": f"{SITE}/assets/img/michael-p-goodman-headshot-800.webp",
            "jobTitle": "Fractional CTO & AI Systems Architect",
            "identifier": {"@type": "PropertyValue", "propertyID": "ORCID", "value": "0009-0008-3796-5857"},
            "description": (
                "Michael P. Goodman is a Fractional CTO & AI Systems Architect based in Rochester, New York, specializing in "
                "IT infrastructure, automation, private AI systems, and sovereign AI architecture. He is President of "
                "Computer Service Specialists of New York, LLC (2014–present) and founder of SPHERE Research, LLC (Project S.P.H.E.R.E.)."
            ),
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "Rochester",
                "addressRegion": "NY",
                "addressCountry": "US",
            },
            "knowsAbout": [
                "IT infrastructure architecture",
                "Automation",
                "IT infrastructure",
                "Managed IT services",
                "Fractional CTO and AI transformation advisory",
                "Sovereign AI architecture",
                "Secure local LLM deployment",
                "Private enterprise retrieval-augmented generation (RAG)",
                "IT infrastructure automation",
                "Windows Server and Active Directory administration",
                "Enterprise networking",
                "Server virtualization and bare-metal disaster recovery",
                "Ollama and local GPU inference",
                "Qdrant vector databases and LlamaIndex",
                "PowerShell and Python automation",
                "Linux and Ubuntu Server administration",
                "Technical SEO and web development",
            ],
            "sameAs": ["https://www.linkedin.com/in/michaelpgoodman-ny/", "https://github.com/cssofny2", "https://x.com/MichaelPGoodma1", "https://www.youtube.com/@michaelpgoodman", "https://medium.com/@michael-p-goodman", "https://orcid.org/0009-0008-3796-5857", "https://www.crunchbase.com/person/michael-p-goodman", "https://www.facebook.com/profile.php?id=61594396594917"],
            "hasCredential": [
                cred("Microsoft Certified Systems Engineer + Internet (MCSE+I)"),
                cred("ITIL Foundation"),
                cred("CompTIA Network+"),
                cred("CompTIA A+"),
                cred("Certified Commercial Investment Member (CCIM)"),
            ],
            "alumniOf": [
                org("MMI Technologies"),
                org("Infco Systems, Inc."),
                org("Computer Outlet Company", "Cicero", "NY"),
                org("Michelson Realty Company", "St. Louis", "MO"),
                org("Computer Service Specialists of Missouri"),
                org("John Henry Foster Company", "St. Louis", "MO"),
                org("Technology Service Solutions", "Creve Coeur", "MO", alt="TSS Missouri"),
                org("BizBackup Worldwide Services", "St. Louis", "MO"),
            ],
            "worksFor": [
                {"@id": f"{SITE}/#css-ny", "sameAs": ["https://www.linkedin.com/company/cssofny", "https://www.crunchbase.com/organization/computer-service-specialists-of-new-york-llc"]},
                {"@id": f"{SITE}/#sphere", "sameAs": ["https://spheredesci.org/", "https://www.crunchbase.com/organization/sphere-research-llc", "https://www.facebook.com/SPHEREDesci", "https://x.com/spheredesci"]},
            ],
        },
        {
            "@type": "Organization",
            "@id": f"{SITE}/#css-ny",
            "name": "Computer Service Specialists of New York, LLC",
            "founder": {"@id": PERSON},
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "Rochester",
                "addressRegion": "NY",
                "addressCountry": "US",
            },
            "description": "Active Rochester, NY technology services company. Michael P. Goodman is its President (2014–present).",
            "sameAs": ["https://www.linkedin.com/company/cssofny", "https://www.crunchbase.com/organization/computer-service-specialists-of-new-york-llc"],
        },
        {
            "@type": "ResearchOrganization",
            "@id": f"{SITE}/#sphere",
            "name": "SPHERE Research, LLC",
            "alternateName": "Project S.P.H.E.R.E.",
            "url": "https://spheredesci.org/",
            "sameAs": ["https://spheredesci.org/", "https://www.crunchbase.com/organization/sphere-research-llc", "https://www.facebook.com/SPHEREDesci", "https://x.com/spheredesci"],
            "founder": {"@id": PERSON},
        },
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, indent=2, ensure_ascii=False)


# --------------------------------------------------------------------------- #
# Shared chrome (copied from /about/ so it can never drift)
# --------------------------------------------------------------------------- #
def chrome():
    about = (ROOT / "about" / "index.html").read_text(encoding="utf-8")
    header = re.search(r'<header class="sx-header">.*?</header>', about, re.S).group(0)
    footer = re.search(r'<footer class="sx-footer".*?</footer>', about, re.S).group(0)
    header = header.replace(' aria-current="page"', "")  # Biography has no primary-nav item
    return header, footer


BODY = """<main id="main">
<article>

<section class="page-hero">
  <div class="page-hero-inner page-hero-grid">
    <div class="page-hero-copy">
      <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> <span>/</span> <span>Biography</span></nav>
      <div class="eyebrow">Biography &middot; Last reviewed {{LAST_REVIEWED}}</div>
      <h1>Michael P. Goodman</h1>
      <p class="role-line">Fractional CTO &amp; AI Systems Architect &middot; Rochester, NY</p>
      <p class="lede">The biography, career history, companies, projects and research of Michael P. Goodman: {{YEARS_IT}} years in IT infrastructure, {{YEARS_BUSINESS}} years of technology business ownership, and a current focus on private, sovereign AI systems.</p>
      <div class="actions">
        <a class="button primary" href="/contact/">Start a conversation</a>
        <a class="button secondary" href="#career">Jump to career history &darr;</a>
      </div>
    </div>
    <div class="page-hero-portrait">
      <picture><source type="image/avif" srcset="/assets/img/michael-p-goodman-headshot-400.avif 400w, /assets/img/michael-p-goodman-headshot-800.avif 800w" sizes="(max-width: 860px) 200px, 320px"><source type="image/webp" srcset="/assets/img/michael-p-goodman-headshot-400.webp 400w, /assets/img/michael-p-goodman-headshot-800.webp 800w" sizes="(max-width: 860px) 200px, 320px"><img src="/assets/img/michael-p-goodman-headshot-400.jpg" alt="Headshot of Michael P. Goodman, Fractional CTO & AI Systems Architect in Rochester, NY, in a dark suit jacket and white dress shirt" width="400" height="400" loading="eager" fetchpriority="high" decoding="async"></picture>
    </div>
  </div>
</section>

<section id="summary" class="section">
  <div class="section-inner">
    <div class="section-label">01 / In brief</div>
    <div class="split">
      <div class="split-aside">
        <h2>Michael P. Goodman in brief</h2>
        <p class="split-note">Fractional CTO &amp; AI Systems Architect specializing in IT infrastructure, automation, and private AI systems.</p>
      </div>
      <div class="prose">
        <p>Michael P. Goodman is a Fractional CTO &amp; AI Systems Architect based in Rochester, New York, specializing in IT infrastructure and automation. He works remote-first with clients nationwide and with local and regional organizations in New York State. His career combines {{YEARS_IT}} years of hands-on server, Windows, Linux and network engineering, {{YEARS_BUSINESS}} years of owning and running technology businesses, and {{YEARS_WEB}} years of web development, technical SEO and digital marketing.</p>
        <p>His practice centers on sovereign IT and AI architecture: private, on-premises AI in which no client data, prompts or logs touch a public AI API. He designs secure local LLM deployments and private enterprise retrieval-augmented generation (RAG), automates IT infrastructure with read-only-first, human-approved change control, and advises organizations as a Fractional CTO. The work is aimed at law firms, healthcare organizations and financial institutions that want modern AI without handing privileged, protected or nonpublic data to a third party.</p>
        <p>Michael P. Goodman is President of Computer Service Specialists of New York, LLC (2014–present). Earlier, he was president of Computer Service Specialists of Missouri from 2008 to 2012, and president and CEO of Infco Systems, Inc. from 2000 to 2002. He is the founder and principal architect of Project S.P.H.E.R.E. (SPHERE Research, LLC), an open research initiative.</p>
      </div>
    </div>

    <div class="metrics">
      <div><strong>{{YEARS_IT}} yrs</strong><span>IT, server and Windows&ndash;Linux infrastructure</span></div>
      <div><strong>{{YEARS_BUSINESS}} yrs</strong><span>Technology business ownership</span></div>
      <div><strong>{{YEARS_WEB}} yrs</strong><span>Web, technical SEO &amp; digital marketing</span></div>
      <div><strong>5</strong><span>Credentials: MCSE+I, ITIL, Network+, A+, CCIM</span></div>
    </div>

    <dl class="bio-facts">
      <dt>Full name</dt><dd>Michael P. Goodman</dd>
      <dt>Based in</dt><dd>Rochester, New York, USA (remote-first, serving clients nationwide)</dd>
      <dt>Professional title</dt><dd>Fractional CTO &amp; AI Systems Architect</dd>
      <dt>Specialties</dt><dd>IT infrastructure; automation</dd>
      <dt>Practice areas</dt><dd>Sovereign IT &amp; AI architecture, secure local LLM deployment, private enterprise RAG, IT infrastructure automation, Fractional CTO advisory, infrastructure diagnosis and recovery</dd>
      <dt>Founded</dt><dd>Project S.P.H.E.R.E. (SPHERE Research, LLC)</dd>
      <dt>Website-creator credit</dt><dd>Fields Of Green website and Property Quote Engine (portfolio credit only)</dd>
      <dt>Leadership</dt><dd>President, Computer Service Specialists of New York, LLC (2014&ndash;present); President, Computer Service Specialists of Missouri (2008&ndash;2012); President &amp; CEO, Infco Systems, Inc. (2000&ndash;2002)</dd>
      <dt>Credentials</dt><dd>MCSE+I (legacy), ITIL Foundation (legacy), CompTIA Network+, CompTIA A+, CCIM</dd>
      <dt>Official website</dt><dd><a href="/">michaelpgoodman.com</a></dd>
    </dl>

    <nav class="bio-toc" aria-label="On this page">
      <div class="chips"><a href="#career"><span>Career history</span></a><a href="#companies"><span>Companies</span></a><a href="#expertise"><span>Expertise</span></a><a href="#projects"><span>Projects</span></a><a href="#research"><span>Research</span></a><a href="#credentials"><span>Certifications</span></a><a href="#method"><span>How he works</span></a><a href="#faq"><span>FAQ</span></a></div>
    </nav>
  </div>
</section>

<section id="career" class="section">
  <div class="section-inner">
    <div class="section-label">02 / Career history</div>
    <div class="section-heading">
      <h2>Career history of Michael P. Goodman</h2>
      <p>From junior systems administrator in 1998 to owner-operator of technology companies in Missouri and New York, and now to private AI infrastructure.</p>
    </div>

    <h3 class="bio-subhead">Early ventures, 1997 and 2000</h3>
    <ol class="timeline">
      <li>
        <div class="tl-era">1997</div>
        <div class="tl-body">
          <h3><a href="/about/early-entrepreneurial-lessons/">First entrepreneurial venture selling Unix shell accounts</a></h3>
          <p>A teenage hosting venture with his brother that never won a paying customer. Read <a href="/about/early-entrepreneurial-lessons/">Michael P. Goodman&rsquo;s early entrepreneurial lessons</a>.</p>
        </div>
      </li>
      <li>
        <div class="tl-era">2000</div>
        <div class="tl-body">
          <h3><a href="/about/early-entrepreneurial-lessons/">Founded Infco Systems, Inc.</a></h3>
          <p>Launched in March 2000 during the dot-com boom. Read <a href="/about/early-entrepreneurial-lessons/">how Michael P. Goodman started in business</a>.</p>
        </div>
      </li>
    </ol>

    <h3 class="bio-subhead">Early career and first executive role, 1998&ndash;2005</h3>
    <p>Michael P. Goodman began his IT career in 1998 as a junior systems administrator at MMI Technologies. From 2000 to 2002 he was president and CEO of Infco Systems, Inc. He then worked as an onsite IT specialist at Computer Outlet Company in Cicero, New York (2002&ndash;2003) and as IT manager at Michelson Realty Company in St. Louis, Missouri (2004&ndash;2005). His record at Michelson also includes commercial real estate acquisitions work, and he holds the CCIM designation. He has served as a systems administrator at John Henry Foster Company in St. Louis as well.</p>
    <p>The technical ground covered in these roles is server hardware, storage and RAID, Windows Server, Active Directory, Group Policy and virtual servers: the layers that every later project depended on.</p>

    <h3 class="bio-subhead">Missouri technology businesses, 2008&ndash;2012 and earlier</h3>
    <p>From 2008 to 2012 he was president of Computer Service Specialists of Missouri. His Missouri record also includes serving as vice president of operations at Technology Service Solutions in Creve Coeur, owning BizBackup Worldwide Services in St. Louis, and leading CSS Technologies and M &amp; J Goodman Enterprises. This site does not publish dates for those roles. Together they added responsibility for service operations, consulting, backup and business continuity, and the daily running of a technology company.</p>

    <h3 class="bio-subhead">Computer Service Specialists of New York, LLC, 2014&ndash;present</h3>
    <p>In Rochester, Michael P. Goodman is President of Computer Service Specialists of New York, LLC (2014–present). The company delivers Managed IT Services, server and network installation, business IT support, data recovery and technology advisory, and it grew to include websites, domains and DNS, email systems, technical SEO and digital marketing for small businesses. As President he carries both the engineering and the ownership responsibilities of the business.</p>

    <h3 class="bio-subhead">Sovereign AI and open research, present</h3>
    <p>His current work applies the same infrastructure discipline to private AI. He consults through michaelpgoodman.com on sovereign IT and AI architecture and founded and architects Project S.P.H.E.R.E. (SPHERE Research, LLC). The through-line is practical: understand the whole system, from hardware to application to business consequence, before changing any part of it.</p>

    {{ROLES_TABLE}}
  </div>
</section>

<section id="companies" class="section">
  <div class="section-inner">
    <div class="section-label">03 / Companies and ventures</div>
    <div class="section-heading">
      <h2>Companies and ventures led by Michael P. Goodman</h2>
      <p>Michael P. Goodman has led or owned technology businesses for more than {{YEARS_BUSINESS}} years. These are the organizations in his record.</p>
    </div>

    <h3>Computer Service Specialists of New York (CSSNY)</h3>
    <p>An active Rochester, New York technology services company where he is President (2014–present). It provides Managed IT Services, server and network installation, business IT support, data recovery and technology advisory to businesses in the Rochester market.</p>

    <h3>Computer Service Specialists of Missouri</h3>
    <p>A Missouri technology services company. Michael P. Goodman was its president from 2008 to 2012.</p>

    <h3>Infco Systems, Inc.</h3>
    <p>He served as president and CEO of Infco Systems, Inc. from 2000 to 2002, the earliest dated executive role in his record. Read <a href="/about/early-entrepreneurial-lessons/">the story of Infco Systems</a> and <a href="/about/early-entrepreneurial-lessons/">my first businesses</a>.</p>

    <h3>Technology Service Solutions (TSS Missouri)</h3>
    <p>A Creve Coeur, Missouri company, also referred to as TSS Missouri, where he was vice president of operations.</p>

    <h3>BizBackup Worldwide Services</h3>
    <p>A St. Louis company where he was principal owner. The work centered on backup and business continuity, covering many of the same tasks that managed services later made routine.</p>

    <h3>CSS Technologies and M &amp; J Goodman Enterprises</h3>
    <p>Two earlier ventures: CSS Technologies, focused on infrastructure and consulting work, and M &amp; J Goodman Enterprises, focused on business operations and management.</p>

    <h3>SPHERE Research, LLC (Project S.P.H.E.R.E.)</h3>
    <p>The entity behind Project S.P.H.E.R.E., an open-research DeSci metrology initiative at <a href="https://spheredesci.org/" rel="me noopener">spheredesci.org</a>. Michael P. Goodman is its founder and principal architect.</p>
  </div>
</section>

<section id="expertise" class="section">
  <div class="section-inner">
    <div class="section-label">04 / Technical expertise</div>
    <div class="section-heading">
      <h2>What Michael P. Goodman builds and fixes</h2>
      <p>Servers, networks, virtualization and AI are treated as one connected system, not separate fields.</p>
    </div>

    <h3>Windows Server, Active Directory and networking</h3>
    <p>Group Policy audits, Active Directory hygiene and identity lifecycle, DNS and DHCP, TCP/IP, routing and switching, and packet-level diagnostics. Knowing the hardware, operating system, network and application at a working level makes it possible to find a fault at the layer where it lives, which is often not the layer where it appears.</p>

    <h3>Virtualization, storage and bare-metal recovery</h3>
    <p>Server virtualization, RAID and storage design, backup verification, bare-metal recovery and disaster recovery planning. His article on <a href="/blog/vmware-alternatives-hyper-v-vs-proxmox/">moving off VMware with Hyper-V or Proxmox</a> lays out a migration sequence that keeps rollback available.</p>

    <h3>Sovereign AI: local LLMs and private RAG</h3>
    <p>Private AI on infrastructure the client controls. That means GPU sizing, Ubuntu GPU nodes, Ollama-based local inference, network isolation, role-based access control, audit logging, backup and recovery, and runbooks, with LlamaIndex, Qdrant and FastAPI providing source-cited answers inside the data boundary. See the guides to <a href="/blog/secure-local-llm-deployment/">secure local LLM deployment</a> and <a href="/blog/private-rag-regulated-industries/">private RAG for regulated industries</a>, or the <a href="/services/">services overview</a>.</p>

    <h3>Automation and Fractional CTO advisory</h3>
    <p>PowerShell, Python, REST APIs and local AI applied to Windows Server health, patching and backup verification, Active Directory hygiene, helpdesk triage and co-managed IT escalation. The rules are fixed: read-only first, human approval before every production change, least-privilege service accounts, audit trails and tested rollback. The same judgment is offered as a Fractional CTO; the article on <a href="/blog/ai-transformation-advisor-vs-fractional-cto/">choosing an AI transformation advisor or a Fractional CTO</a> explains the difference, and the <a href="/services/it-infrastructure-automation/">IT infrastructure automation</a> page details the work.</p>
  </div>
</section>

<section id="projects" class="section">
  <div class="section-inner">
    <div class="section-label">05 / Projects</div>
    <div class="section-heading">
      <h2>Selected projects by Michael P. Goodman</h2>
      <p>Each project page documents the architecture, the technology and what the work demonstrates. See the <a href="/projects/">full project portfolio</a>.</p>
    </div>

    <h3><a href="/projects/sphere/">Project S.P.H.E.R.E.</a></h3>
    <p>An open, reproducible metrology research initiative with documented protocols and budgets. It is exploratory and at the proposal stage.</p>

    <h3><a href="/projects/sphere-virtual-lab/">SPHERE Virtual Lab</a></h3>
    <p>A browser-based 3D simulator of the measurement laboratory that Project S.P.H.E.R.E. proposes, live at <a href="https://lab.spheredesci.org/" rel="me noopener">lab.spheredesci.org</a>. It is an educational simulation, and its release notes update automatically from the <a href="https://github.com/cssofny2/sphere-control-room-v2" rel="noopener">source repository</a> on GitHub.</p>

    <h3><a href="/case-study/">Sovereign local AI reference build</a></h3>
    <p>A private retrieval pipeline using React, FastAPI, LlamaIndex, Qdrant and Ollama on Ubuntu GPU nodes, with no public AI API in the data path. It is an internal reference build, not a client engagement.</p>

    <h3><a href="/projects/fieldsofgreenrochester/">Fields Of Green Website and Property Quote Engine</a></h3>
    <p>Website created by Michael P. Goodman (portfolio credit only). A custom FastAPI and SQLite application that turns an address into a server-calculated quote. It geocodes with the US Census Bureau geocoder and shows &ldquo;Not available&rdquo; instead of inventing data.</p>

    <h3><a href="/projects/openbci/">OpenBCI data pipeline</a></h3>
    <p>Exploratory research and development pairing OpenBCI hardware with Python and a ChromaDB vector store to capture, organize and search EEG data on hardware he controls.</p>

    <h3>AI migration and Enterprise Microsoft 365</h3>
    <p>Two documented approaches: <a href="/projects/ai-migration/">moving workloads from public AI APIs to private local infrastructure</a>, and <a href="/projects/enterprise-m365/">identity and Microsoft 365 modernization</a> that cleans the directory first. These are a service pattern and a capability profile, not published client engagements.</p>
  </div>
</section>

<section id="research" class="section">
  <div class="section-inner">
    <div class="section-label">06 / Research work</div>
    <div class="split">
      <div class="split-aside">
        <h2>Research work: open, reproducible and clearly bounded</h2>
        <p class="split-note">Exploratory research is presented as exploratory.</p>
      </div>
      <div class="prose">
        <p>Michael P. Goodman founded Project S.P.H.E.R.E. as an open-research DeSci metrology initiative. It follows one rule: every claim must be reproducible by someone else. Protocols and budgets are documented in public, the Virtual Lab lets reviewers rehearse the measurement procedure before any hardware exists, and the source code and change history are open.</p>
        <p>Project S.P.H.E.R.E. is exploratory and at the proposal stage. It is not institutionally endorsed, and nothing on this site is a scientific result or a validation of the underlying hypothesis. The Virtual Lab does not connect to or read any physical equipment, so its modeled results are not evidence for or against that hypothesis.</p>
        <p>His second research thread is brain-computer interface data engineering. The OpenBCI pipeline is an exploratory engineering project that builds the plumbing first: acquisition, cleaning, windowing, embedding and search. It is not a medical device and makes no diagnostic or therapeutic claims.</p>
        <p>The research also feeds his client work. The private AI stack behind Project S.P.H.E.R.E. tooling is documented in the <a href="/case-study/">reference architecture case study</a>, and the same patterns are adapted for regulated organizations.</p>
      </div>
    </div>
  </div>
</section>

<section id="credentials" class="section">
  <div class="section-inner">
    <div class="section-label">07 / Certifications</div>
    <div class="split">
      <div class="split-aside">
        <h2>Certifications and credentials</h2>
        <p class="split-note">Five verified credentials, with legacy ones labeled as legacy.</p>
      </div>
      <div class="prose">
        <ul>
          <li><strong>MCSE+I</strong> (Microsoft Certified Systems Engineer + Internet): a legacy credential from the Windows NT era.</li>
          <li><strong>ITIL Foundation</strong>: a legacy IT service management credential.</li>
          <li><strong>CompTIA Network+</strong>: networking fundamentals.</li>
          <li><strong>CompTIA A+</strong>: hardware and systems support fundamentals.</li>
          <li><strong>CCIM</strong> (Certified Commercial Investment Member): a commercial real estate designation.</li>
        </ul>
        <p>The legacy credentials show where the foundation was laid. His current-technology work is demonstrated by the project record above, not by certificates.</p>
      </div>
    </div>
  </div>
</section>

<section id="method" class="section">
  <div class="section-inner">
    <div class="section-label">08 / How he works</div>
    <div class="section-heading">
      <h2>How Michael P. Goodman works</h2>
      <p>Clients work directly with Michael, not a rotating junior team.</p>
    </div>
    <ol>
      <li><strong>Discover.</strong> Inventory systems, data flows and constraints in read-only mode.</li>
      <li><strong>Diagnose.</strong> Audit and measure before changing anything: packet captures, Group Policy audits, log review.</li>
      <li><strong>Architect.</strong> Design the data boundary, access model and rollback path.</li>
      <li><strong>Build.</strong> Implement in stages, with a documented way back at each one.</li>
      <li><strong>Harden &amp; Transfer.</strong> Lock down, document and hand over to the client&rsquo;s team.</li>
    </ol>
    <p>Local AI removes third-party cloud API exposure and can simplify a compliance posture for HIPAA, GLBA and attorney-client privilege. It is not legal advice and not a certification.</p>
  </div>
</section>

<section id="field" class="section">
  <div class="section-inner">
    <div class="section-label">09 / In the field</div>
    <div class="section-heading">
      <h2>The hands-on side of the work</h2>
    </div>
    <div class="field-grid field-grid-two">
      <figure>
        <picture><source type="image/webp" srcset="/assets/img/photos/michael-p-goodman-installing-wall-mount-network-rack-400.webp 400w, /assets/img/photos/michael-p-goodman-installing-wall-mount-network-rack-800.webp 800w, /assets/img/photos/michael-p-goodman-installing-wall-mount-network-rack-1200.webp 1200w" sizes="(min-width: 861px) 33vw, (min-width: 561px) 50vw, 100vw"><img src="/assets/img/photos/michael-p-goodman-installing-wall-mount-network-rack-800.jpg" srcset="/assets/img/photos/michael-p-goodman-installing-wall-mount-network-rack-400.jpg 400w, /assets/img/photos/michael-p-goodman-installing-wall-mount-network-rack-800.jpg 800w, /assets/img/photos/michael-p-goodman-installing-wall-mount-network-rack-1200.jpg 1200w" sizes="(min-width: 861px) 33vw, (min-width: 561px) 50vw, 100vw" alt="Michael P. Goodman mounting a network rack with a managed switch during an on-site IT install" width="800" height="1067" loading="lazy" decoding="async" style="height:auto"></picture>
        <figcaption>Michael P. Goodman mounting a wall-mount network rack with a managed switch and structured Ethernet cabling.</figcaption>
      </figure>
      <figure>
        <picture><source type="image/webp" srcset="/assets/img/photos/michael-p-goodman-pointing-at-computer-service-specialists-sign-400.webp 400w, /assets/img/photos/michael-p-goodman-pointing-at-computer-service-specialists-sign-800.webp 800w, /assets/img/photos/michael-p-goodman-pointing-at-computer-service-specialists-sign-1200.webp 1200w" sizes="(min-width: 861px) 33vw, (min-width: 561px) 50vw, 100vw"><img src="/assets/img/photos/michael-p-goodman-pointing-at-computer-service-specialists-sign-800.jpg" srcset="/assets/img/photos/michael-p-goodman-pointing-at-computer-service-specialists-sign-400.jpg 400w, /assets/img/photos/michael-p-goodman-pointing-at-computer-service-specialists-sign-800.jpg 800w, /assets/img/photos/michael-p-goodman-pointing-at-computer-service-specialists-sign-1200.jpg 1200w" sizes="(min-width: 861px) 33vw, (min-width: 561px) 50vw, 100vw" alt="Michael P. Goodman pointing at the Computer Service Specialists sign on a brick building in snow" width="800" height="600" loading="lazy" decoding="async" style="height:auto"></picture>
        <figcaption>Michael P. Goodman at the Computer Service Specialists company sign. More images are in the <a href="/photos/">photo gallery</a>.</figcaption>
      </figure>
    </div>
  </div>
</section>

<section id="profiles" class="section">
  <div class="section-inner">
    <div class="section-label">10 / Official profiles</div>
    <div class="section-heading">
      <h2>Official profiles of Michael P. Goodman</h2>
      <p>This page is the canonical biography of Michael P. Goodman, a Fractional CTO &amp; AI Systems Architect in Rochester, New York and founder of SPHERE Research, LLC (Project S.P.H.E.R.E.). These are his official profiles.</p>
    </div>
    <nav class="social-links" aria-label="Official profiles"><a href="https://www.linkedin.com/in/michaelpgoodman-ny/" rel="me noopener">LinkedIn</a><a href="https://github.com/cssofny2" rel="me noopener">GitHub</a><a href="https://orcid.org/0009-0008-3796-5857" rel="me noopener">ORCID</a><a href="https://x.com/MichaelPGoodma1" rel="me noopener">X</a><a href="https://www.facebook.com/profile.php?id=61594396594917" rel="me noopener">Facebook</a><a href="https://www.youtube.com/@michaelpgoodman" rel="me noopener">YouTube</a><a href="https://medium.com/@michael-p-goodman" rel="me noopener">Medium</a><a href="https://www.crunchbase.com/person/michael-p-goodman" rel="me noopener">Crunchbase</a><a href="https://spheredesci.org/" rel="noopener">SPHERE Research, LLC (Project S.P.H.E.R.E.)</a><a href="https://lab.spheredesci.org/" rel="noopener">SPHERE Virtual Lab</a></nav>
    <p class="section-footnote">Related pages: <a href="/about/">About</a>, <a href="/services/">Services</a>, <a href="/case-study/">Case Study</a>, <a href="/blog/">Blog</a>, <a href="/media-kit/">Media Kit</a>.</p>
  </div>
</section>

<section id="faq" class="section">
  <div class="section-inner">
    <div class="section-label">11 / FAQ</div>
    <div class="section-heading">
      <h2>Frequently asked questions about Michael P. Goodman</h2>
    </div>
{{FAQ_HTML}}
  </div>
</section>

</article>

<section class="contact">
  <div class="contact-inner">
    <div class="section-label">12 / Contact</div>
    <h2>Work directly with Michael P. Goodman</h2>
    <p>Tell me what you are trying to build, fix or decide. The contact form routes your topic to the right conversation.</p>
    <div class="contact-links">
      <a class="button primary" href="/contact/">Start a conversation</a>
      <a class="button secondary" href="/contact/#topic-fractional-cto">Ask about a Fractional CTO</a>
    </div>
  </div>
</section>

</main>"""


def render() -> str:
    header, footer = chrome()
    body = BODY
    body = body.replace("{{ROLES_TABLE}}", roles_table()).replace("{{FAQ_HTML}}", faq_html())
    repl = {
        "{{YEARS_IT}}": C["years_it"],
        "{{YEARS_BUSINESS}}": C["years_business"],
        "{{YEARS_WEB}}": C["years_web"],
        "{{LAST_REVIEWED}}": C["last_reviewed"],
        "{{HEADSHOT_ALT}}": HEADSHOT_ALT,
    }
    for k, v in repl.items():
        body = body.replace(k, v)
    d = html.escape(DESC, quote=True)
    t = html.escape(TITLE, quote=True)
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
  <meta property="og:title" content="{t}">
  <meta property="og:description" content="{d}">
  <meta property="og:type" content="profile">
  <meta property="profile:first_name" content="Michael">
  <meta property="profile:last_name" content="Goodman">
  <meta property="og:url" content="{URL}">
  <meta property="og:image" content="{SITE}/assets/og/og-biography.webp">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="Michael P. Goodman Biography">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{t}">
  <meta name="twitter:description" content="{d}">
  <meta name="twitter:image" content="{SITE}/assets/og/og-biography.webp">
  <meta name="twitter:image:alt" content="Michael P. Goodman Biography">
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
<a class="skip-link" href="#main">Skip to main content</a>
"""
    return head + header + "\n" + body + "\n" + footer + "\n</body></html>\n"


def main() -> int:
    out = ROOT / "biography" / "index.html"
    page = render()
    if "--check" in sys.argv:
        if not out.exists() or out.read_text(encoding="utf-8") != page:
            print("biography/index.html is out of date; run scripts/build_biography.py")
            return 1
        print("biography/index.html is up to date")
        return 0
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({len(page):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
