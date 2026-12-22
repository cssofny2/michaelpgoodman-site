#!/usr/bin/env python3
"""Check static-site metadata, links, images, structured data, and XML.

Original legacy checks are preserved unchanged. Insights-scoped QA
(plan section 6) applies ONLY to pages under insights/ so legacy pages
(e.g. 86-char solutions title, 186-207 char service descriptions, old
Person jobTitle / Fields Of Green entity claims) do not fail the new bars;
those legacy defects are fix-first work tracked separately. The one
cross-page exception: an Insights page may not duplicate any existing
page's title, meta description or H1.
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit


ROOT = Path(__file__).resolve().parent.parent
SITE = "https://michaelpgoodman.com"
LOCAL_HOSTS = {"michaelpgoodman.com", "www.michaelpgoodman.com"}
class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.links: list[tuple[str, str, str]] = []
        self.images: list[tuple[str, bool]] = []
        self.blank_targets: list[tuple[str, str]] = []
        self.json_ld: list[tuple[str, str]] = []
        self.metas: list[tuple[str, str, str]] = []
        self.canonicals: list[str] = []
        self.topic_values: set[str] = set()
        self.noindex = False
        self._json_ld_depth = 0
        self._json_ld_text: list[str] = []
        self._in_topic_select = False
        # Insights QA extensions (additive; legacy fields above unchanged).
        self.title_text = ""
        self.headings: list[tuple[int, str]] = []
        self.anchors: list[dict] = []
        self.images_detail: list[dict] = []
        self.breadcrumb_visible: list[tuple[str, str | None]] = []
        self.main_text: list[str] = []
        self.body_text: list[str] = []
        self._stack: list[tuple[str, dict]] = []
        self._capture: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value or "" for key, value in attrs}
        self.ids.extend(value or "" for key, value in attrs if key.lower() == "id")
        if values.get("target", "").lower() == "_blank":
            self.blank_targets.append((tag, values.get("rel", "")))
        if "href" in values:
            self.links.append((values["href"], "href", tag))
        if "src" in values:
            self.links.append((values["src"], "src", tag))
        if "srcset" in values:
            for candidate in values["srcset"].split(","):
                url = candidate.strip().split()
                if url:
                    self.links.append((url[0], "srcset", tag))
        if tag == "img":
            self.images.append((values.get("alt", ""), "alt" in values))
        if tag == "meta":
            name = values.get("name", "").lower()
            prop = values.get("property", "").lower()
            content = values.get("content", "").strip()
            self.metas.append((name, prop, content))
            directives = {directive.strip() for directive in content.lower().replace(";", ",").split(",")}
            if name == "robots" and {"noindex", "none"} & directives:
                self.noindex = True
        if tag == "link" and "canonical" in values.get("rel", "").lower().split():
            self.canonicals.append(values.get("href", "").strip())
        if tag == "select" and values.get("name") == "topic":
            self._in_topic_select = True
        if tag == "option" and self._in_topic_select and values.get("value"):
            self.topic_values.add(values["value"])
        # Insights QA: context stack (main / article body / CTA / author box /
        # breadcrumb) inherited from ancestors.
        parent = self._stack[-1][1] if self._stack else {}
        flags = {
            "in_main": parent.get("in_main", False) or tag == "main",
            "in_body": parent.get("in_body", False) or "data-insights-body" in values,
            "in_cta": parent.get("in_cta", False) or "data-insights-cta" in values,
            "in_author": parent.get("in_author", False) or "data-author-box" in values,
            "in_breadcrumb": parent.get("in_breadcrumb", False)
            or (tag == "nav" and values.get("aria-label", "").lower() == "breadcrumb"),
            "in_script_style": parent.get("in_script_style", False) or tag in {"script", "style"},
        }
        if tag not in {"img", "meta", "link", "br", "hr", "input", "source", "area", "base", "col", "embed", "track", "wbr"}:
            self._stack.append((tag, flags))
        if tag == "img":
            self.images_detail.append({**values, **flags})
        if tag == "title":
            self._capture.append({"kind": "title", "text": []})
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._capture.append({"kind": "heading", "level": int(tag[1]), "text": []})
        if tag == "a":
            self._capture.append({"kind": "anchor", "href": values.get("href", ""),
                                  "text": [], **flags})
        if tag == "li" and flags["in_breadcrumb"] and values.get("aria-current") == "page":
            self._capture.append({"kind": "crumb_current", "text": []})
        if tag == "script" and values.get("type", "").lower() == "application/ld+json":
            self._json_ld_depth = 1
            self._json_ld_text = []
        elif self._json_ld_depth:
            self._json_ld_depth += 1

    def handle_endtag(self, tag: str) -> None:
        # Insights QA: close captures + context stack.
        for idx in range(len(self._capture) - 1, -1, -1):
            cap = self._capture[idx]
            closes = (
                (cap["kind"] == "title" and tag == "title")
                or (cap["kind"] == "heading" and tag == f"h{cap['level']}")
                or (cap["kind"] == "anchor" and tag == "a")
                or (cap["kind"] == "crumb_current" and tag == "li")
            )
            if closes:
                text = " ".join("".join(cap["text"]).split())
                if cap["kind"] == "title":
                    self.title_text = text
                elif cap["kind"] == "heading":
                    self.headings.append((cap["level"], text))
                elif cap["kind"] == "anchor":
                    self.anchors.append({**cap, "text": text})
                    if cap.get("in_breadcrumb"):
                        self.breadcrumb_visible.append((text, cap["href"]))
                elif cap["kind"] == "crumb_current":
                    self.breadcrumb_visible.append((text, None))
                del self._capture[idx]
                break
        for idx in range(len(self._stack) - 1, -1, -1):
            if self._stack[idx][0] == tag:
                del self._stack[idx:]
                break
        if tag == "select":
            self._in_topic_select = False
        if self._json_ld_depth:
            self._json_ld_depth -= 1
            if self._json_ld_depth == 0:
                self.json_ld.append(("".join(self._json_ld_text), self.getpos()[0]))

    def handle_data(self, data: str) -> None:
        if self._json_ld_depth:
            self._json_ld_text.append(data)
        for cap in self._capture:
            cap["text"].append(data)
        flags = self._stack[-1][1] if self._stack else {}
        if flags.get("in_main") and not flags.get("in_script_style"):
            self.main_text.append(data)
            if flags.get("in_body"):
                self.body_text.append(data)


def page_url(path: Path) -> str:
    rel = path.relative_to(ROOT).as_posix()
    if rel == "index.html":
        return SITE + "/"
    if rel.endswith("/index.html"):
        return SITE + "/" + rel[: -len("index.html")]
    return SITE + "/" + rel


def read_redirects() -> dict[str, str]:
    redirects: dict[str, str] = {}
    source = ROOT / "_redirects"
    if source.exists():
        for line in source.read_text(encoding="utf-8").splitlines():
            fields = line.split()
            if len(fields) >= 3 and not fields[0].startswith("#"):
                redirects[fields[0]] = fields[1]
    return redirects


REDIRECTS = read_redirects()


def resolve_redirect(path: str) -> str:
    seen: set[str] = set()
    while path in REDIRECTS and path not in seen:
        seen.add(path)
        target = urlsplit(REDIRECTS[path])
        path = target.path or "/"
    return path


def local_path(target: str, current_url: str) -> tuple[Path | None, str]:
    joined = urlsplit(urljoin(current_url, target))
    if joined.scheme not in {"http", "https"} or (joined.hostname or "").lower() not in LOCAL_HOSTS:
        return None, joined.fragment

    path = unquote(joined.path or "/")
    path = resolve_redirect(path)
    if not path.startswith("/"):
        path = "/" + path
    normalized = posixpath.normpath(path)
    if path.endswith("/") and not normalized.endswith("/"):
        normalized += "/"
    target_path = (ROOT / normalized.lstrip("/")).resolve()
    try:
        target_path.relative_to(ROOT.resolve())
    except ValueError:
        return None, joined.fragment

    candidates = [target_path]
    if target_path.is_dir() or path.endswith("/"):
        candidates.insert(0, target_path / "index.html")
    elif not target_path.suffix:
        candidates.insert(0, target_path / "index.html")
    for candidate in candidates:
        if candidate.is_file():
            return candidate, joined.fragment
    return None, joined.fragment


def check_page(path: Path, errors: list[str]) -> None:
    rel = path.relative_to(ROOT).as_posix()
    current_url = page_url(path)
    parser = PageParser()
    try:
        parser.feed(path.read_text(encoding="utf-8"))
        parser.close()
    except (OSError, UnicodeError) as exc:
        errors.append(f"{rel}: cannot read/parse HTML: {exc}")
        return

    raw = path.read_text(encoding="utf-8", errors="ignore")
    # 585-748-0966 is the public business phone (Mike, 2026-12-21).
    if "Agent Board" in raw and "Active Infrastructure" in raw and "filter-btn" not in raw.split("Active Infrastructure")[0][-200:]:
        errors.append(f"{rel}: Agent Board claimed active (retired Dec 17, 2026)")

    # 2026 Google SEO guidelines guards (2026-12-20): no FAQPage schema
    # chasing (rich result deprecated 2026-05-07), canonical title only,
    # Fields Of Green website-creator credit only, public phone only.
    if '"@type": "FAQPage"' in raw or '"@type":"FAQPage"' in raw:
        errors.append(f"{rel}: FAQPage schema present (deprecated rich result; keep visible FAQ as content only)")
    for title in re.findall(r'"jobTitle":\s*"([^"]+)"', raw):
        if title != "Fractional CTO & AI Systems Architect":
            errors.append(f"{rel}: non-canonical jobTitle {title!r}")
    if "#fieldsofgreen" in raw:
        errors.append(f"{rel}: Fields Of Green schema affiliation (website-creator credit only)")
    if re.search(r"Fields Of Green[^<]{0,160}owned by Michael", raw) or (
        rel.startswith("projects/fieldsofgreenrochester/")
        and ("Owner &amp; Founder" in raw or "Owner-built" in raw)
    ):
        errors.append(f"{rel}: Fields Of Green ownership/founder claim (website-creator credit only)")
    for phone in re.findall(r'"telephone":\s*"([^"]+)"', raw):
        if phone != "+1-585-748-0966":
            errors.append(f"{rel}: non-public telephone in schema {phone!r}")
    # Retired phone + editorial placeholders must never publish
    # (Mike, 2026-12-21: 585-748-0966 for everything). Pattern avoids
    # spelling the retired number out in this file.
    if re.search(r"868\D{0,2}9996", raw):
        errors.append(f"{rel}: retired phone number present (use 585-748-0966)")
    if "[link" + " to" in raw.lower():  # split so repo greps stay clean
        errors.append(f"{rel}: editorial link placeholder present (use a real link)")
    # Canon guards (2026-12-21): retired office address / schema street
    # address, retired GitHub handle, superseded SPHERE geometry. Historical
    # changelog entries are exempt; the Fields Of Green project page may
    # describe that business, never Mike/CSSNY.
    if "115 Metro Park" in raw:
        errors.append(f"{rel}: retired office address present (service-area only)")
    if '"streetAddress"' in raw and not rel.startswith("projects/fieldsofgreenrochester/"):
        errors.append(f"{rel}: streetAddress in schema (service-area only, no office address)")
    if not rel.startswith("changelog/"):
        if "cssnewyork" in raw.lower():
            errors.append(f"{rel}: retired GitHub handle present (use cssofny2)")
        if re.search(r"(?:>|&gt;)\s*230\s*kHz", raw) or "150 mm OFHC" in raw:
            errors.append(f"{rel}: superseded SPHERE geometry (frozen: 101.6 mm OD, 1.5875 mm wall, ~20-21 kHz)")
    if "<main" in raw and "Skip to main content" not in raw:
        errors.append(f"{rel}: missing skip link")

    duplicates = sorted({value for value in parser.ids if parser.ids.count(value) > 1})
    for value in duplicates:
        errors.append(f"{rel}: duplicate id {value!r}")

    if len(parser.canonicals) != 1 or urljoin(current_url, parser.canonicals[0]) != current_url:
        errors.append(f"{rel}: expected exactly one self-referencing canonical for {current_url}")

    if rel != "404.html":
        required = [
            ("description", "", "meta description"),
            ("", "og:title", "og:title"),
            ("", "og:description", "og:description"),
            ("", "og:image", "og:image"),
            ("twitter:card", "", "twitter:card"),
        ]
        for name, prop, label in required:
            if not any(n == name and p == prop and content for n, p, content in parser.metas):
                errors.append(f"{rel}: missing {label}")

    for image_index, (alt, present) in enumerate(parser.images, start=1):
        if not present:
            errors.append(f"{rel}: img #{image_index} is missing alt")

    for tag, rel_attr in parser.blank_targets:
        rel_values = rel_attr.lower().split()
        if "noopener" not in rel_values:
            errors.append(f"{rel}: target=_blank on <{tag}> lacks rel=noopener")

    for block, line in parser.json_ld:
        try:
            json.loads(block)
        except json.JSONDecodeError as exc:
            errors.append(f"{rel}:{line}: invalid JSON-LD: {exc.msg}")

    ids = set(parser.ids)
    for target, attribute, tag in parser.links:
        if not target or target.startswith("#"):
            fragment = unquote(urlsplit(target).fragment)
            if fragment and not valid_fragment(parser, path, fragment, ids):
                errors.append(f"{rel}: broken #{fragment} {attribute} on <{tag}>")
            continue
        resolved, fragment = local_path(target, current_url)
        if resolved is None and (urlsplit(urljoin(current_url, target)).hostname or "").lower() in LOCAL_HOSTS:
            errors.append(f"{rel}: broken internal {attribute} {target!r} on <{tag}>")
        elif resolved is not None and fragment and resolved.suffix.lower() in {".html", ".htm"}:
            dest_parser = PageParser()
            dest_parser.feed(resolved.read_text(encoding="utf-8"))
            if not valid_fragment(dest_parser, resolved, unquote(fragment), set(dest_parser.ids)):
                errors.append(f"{rel}: broken fragment #{fragment} in {target!r}")


def valid_fragment(parser: PageParser, path: Path, fragment: str, ids: set[str]) -> bool:
    if fragment in ids:
        return True
    return (
        path.resolve() == (ROOT / "contact" / "index.html").resolve()
        and fragment.startswith("topic-")
        and fragment.removeprefix("topic-") in parser.topic_values
    )


def check_sitemap(errors: list[str]) -> None:
    sitemap = ROOT / "sitemap.xml"
    try:
        root = ET.parse(sitemap).getroot()
    except (OSError, ET.ParseError) as exc:
        errors.append(f"sitemap.xml: invalid XML: {exc}")
        return

    listed: set[str] = set()
    for loc in root.iter():
        if loc.tag.rsplit("}", 1)[-1] != "loc":
            continue
        url = (loc.text or "").strip()
        if not url:
            errors.append("sitemap.xml: empty <loc> URL")
            continue
        resolved, _ = local_path(url, SITE + "/")
        if resolved is None:
            errors.append(f"sitemap.xml: URL does not resolve to a file: {url}")
        elif resolved.suffix.lower() in {".html", ".htm"}:
            listed.add(page_url(resolved))

    for path in ROOT.rglob("*.html"):
        if path.name == "404.html":
            continue
        parser = PageParser()
        parser.feed(path.read_text(encoding="utf-8"))
        if not parser.noindex and page_url(path) not in listed:
            errors.append(f"{path.relative_to(ROOT).as_posix()}: indexable page missing from sitemap.xml")


def check_xml(path: Path, errors: list[str]) -> None:
    try:
        ET.parse(path)
    except (OSError, ET.ParseError) as exc:
        errors.append(f"{path.relative_to(ROOT).as_posix()}: invalid XML: {exc}")


# --------------------------------------------------------------------------- #
# Insights-scoped QA (plan section 6) + entity checks.
# Applies only under insights/; legacy pages keep the original bars.
# --------------------------------------------------------------------------- #
CANONICAL_TITLE = "Fractional CTO & AI Systems Architect"
LINKEDIN = "https://www.linkedin.com/in/michaelpgoodman-ny/"
GITHUB = "https://github.com/cssofny2"
ORCID = "https://orcid.org/0009-0008-3796-5857"
CSSNY = "Computer Service Specialists of New York, LLC"
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
    "in", "is", "it", "its", "of", "on", "or", "that", "the", "this", "to",
    "was", "were", "will", "with", "you", "your",
}
BANNED_PATTERNS = [
    (re.compile(r"fieldsofgreenrochester\.com", re.I),
     "Fields Of Green domain present (website-creator credit only, no affiliation)"),
    (re.compile(r"#fieldsofgreen\b", re.I),
     "Fields Of Green schema entity present"),
    (re.compile(r"former\s+president", re.I),
     "'former President' claim (CSSNY is active, President 2014-present)"),
    (re.compile(r"2014\s*[-\u2013\u2014]\s*2024"),
     "'2014-2024' CSSNY tenure claim (President 2014-present)"),
    (re.compile(r"fields\s+of\s+green[^<]{0,120}\b(owner|founder|worksfor|employed)\b", re.I | re.S),
     "Fields Of Green ownership/employment claim"),
    (re.compile(r"\b(owner|founder)\b[^<]{0,120}fields\s+of\s+green", re.I | re.S),
     "Fields Of Green ownership/employment claim"),
]


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _significant(text: str) -> set[str]:
    return {w for w in _tokens(text) if w not in STOPWORDS and len(w) > 1}


def _meta_values(parser: PageParser, name: str = "", prop: str = "") -> list[str]:
    return [c for n, p, c in parser.metas if n == name and p == prop and c]


def _schema_nodes(parser: PageParser) -> list[dict]:
    nodes: list[dict] = []
    for block, _line in parser.json_ld:
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue  # legacy check already reports invalid JSON-LD
        graph = data.get("@graph") if isinstance(data, dict) else None
        if isinstance(graph, list):
            nodes.extend(n for n in graph if isinstance(n, dict))
        elif isinstance(data, dict):
            nodes.append(data)
    return nodes


def _node(nodes: list[dict], type_name: str) -> dict | None:
    return next((n for n in nodes if n.get("@type") == type_name), None)


def _is_internal(href: str) -> bool:
    return href.startswith("/") or href.startswith(SITE + "/") or href == SITE


def _norm_internal(href: str) -> str:
    path = urlsplit(urljoin(SITE + "/", href)).path
    return path if path.endswith("/") or "." in path.rsplit("/", 1)[-1] else path + "/"


def check_insights(registry: dict[str, PageParser], errors: list[str],
                   warnings: list[str]) -> None:
    # Noindex insights pages are unpublished drafts/stubs, not QA subjects.
    insights = {rel: p for rel, p in registry.items()
                if rel.startswith("insights/") and not p.noindex}
    if not insights:
        return
    articles = {rel: p for rel, p in insights.items() if len(rel.split("/")) == 4}
    hubs = {rel: p for rel, p in insights.items() if rel not in articles}

    # Duplicate title/meta/H1: flag only groups involving an Insights page.
    for label, key in (
        ("title", lambda p: p.title_text.strip().lower()),
        ("meta description", lambda p: (_meta_values(p, name="description") or [""])[0].strip().lower()),
        ("H1", lambda p: next((t.strip().lower() for lv, t in p.headings if lv == 1), "")),
    ):
        groups: dict[str, list[str]] = collections.defaultdict(list)
        for rel, parser in registry.items():
            value = key(parser)
            if value:
                groups[value].append(rel)
        for value, rels in groups.items():
            if len(rels) > 1 and any(r.startswith("insights/") for r in rels):
                errors.append(f"duplicate {label} across {', '.join(sorted(rels))}: {value[:80]!r}")

    for rel, parser in sorted(insights.items()):
        is_article = rel in articles
        url = page_url(ROOT / rel)
        raw = (ROOT / rel).read_text(encoding="utf-8")
        nodes = _schema_nodes(parser)
        body_words = _tokens(" ".join(parser.body_text))

        # Banned entity strings (Fields Of Green affiliation, stale CSSNY tenure).
        for pattern, label in BANNED_PATTERNS:
            if pattern.search(raw):
                errors.append(f"{rel}: banned string: {label}")

        # Title / meta bars.
        if not 50 <= len(parser.title_text) <= 60:
            errors.append(f"{rel}: title {len(parser.title_text)} chars, must be 50-60")
        metas = _meta_values(parser, name="description")
        if len(metas) != 1 or not 140 <= len(metas[0]) <= 160:
            got = len(metas[0]) if metas else 0
            errors.append(f"{rel}: meta description {got} chars (count {len(metas)}), must be one of 140-160")

        # Headings: one H1, H2 present, no skipped levels.
        h1s = [t for lv, t in parser.headings if lv == 1]
        if len(h1s) != 1:
            errors.append(f"{rel}: expected exactly one H1, found {len(h1s)}")
        if not any(lv == 2 for lv, _ in parser.headings):
            errors.append(f"{rel}: no H2 present")
        prev = 0
        for lv, text in parser.headings:
            if prev and lv > prev + 1:
                errors.append(f"{rel}: heading level skip H{prev} -> H{lv} at {text[:60]!r}")
            prev = lv

        # Keyword in H1 (all significant keyword tokens; exact-phrase would
        # fail legitimate H1s like "IT Consultant in Rochester, NY").
        posting = _node(nodes, "BlogPosting")
        webpage = _node(nodes, "WebPage") or _node(nodes, "CollectionPage")
        keyword = ""
        if posting and posting.get("keywords"):
            keyword = str(posting["keywords"]).split(",")[0].strip()
        elif webpage and webpage.get("keywords"):
            keyword = str(webpage["keywords"]).split(",")[0].strip()
        if not keyword:
            errors.append(f"{rel}: no keyword in BlogPosting/WebPage schema keywords")
        elif h1s and not _significant(keyword) <= _significant(h1s[0]):
            errors.append(f"{rel}: H1 does not contain target keyword {keyword!r}")
        if is_article and keyword:
            first100 = set(body_words[:100])
            if not _significant(keyword) <= first100:
                errors.append(f"{rel}: keyword {keyword!r} tokens missing from first 100 body words")

        # Word count: articles hard bar, hubs pillar warning only.
        if is_article and not 1500 <= len(body_words) <= 2000:
            errors.append(f"{rel}: article body {len(body_words)} words, must be 1500-2000")
        if not is_article and len(body_words) < 2500:
            warnings.append(f"{rel}: hub body {len(body_words)} words, pillar target 2500+ "
                            f"(expand before publish)")

        # Internal / outbound links in article body (+ CTA for internal).
        if is_article:
            internal = {_norm_internal(a["href"]) for a in parser.anchors
                        if (a.get("in_body") or a.get("in_cta")) and _is_internal(a["href"])}
            if not 5 <= len(internal) <= 8:
                errors.append(f"{rel}: {len(internal)} distinct internal links in body+CTA, "
                              f"must be 5-8: {sorted(internal)}")
            outbound = {a["href"] for a in parser.anchors
                        if a.get("in_body") and a["href"].startswith(("http://", "https://"))
                        and not _is_internal(a["href"])}
            if not 2 <= len(outbound) <= 5:
                errors.append(f"{rel}: {len(outbound)} distinct outbound links in body, must be 2-5")
            for a in parser.anchors:
                if a.get("in_body") and a["text"].strip().lower() in {
                        "", "click here", "here", "link", "read more"}:
                    errors.append(f"{rel}: non-descriptive body anchor {a['text']!r} -> {a['href']}")

        # Breadcrumb schema must match visible breadcrumb.
        crumb_node = _node(nodes, "BreadcrumbList")
        if not crumb_node:
            errors.append(f"{rel}: missing BreadcrumbList schema")
        else:
            schema_crumbs = [
                (item.get("name", ""), item.get("item", ""))
                for item in sorted(crumb_node.get("itemListElement", []),
                                   key=lambda i: i.get("position", 0))
            ]
            visible = [(name, urljoin(url, href) if href else url)
                       for name, href in parser.breadcrumb_visible]
            if schema_crumbs != visible:
                errors.append(f"{rel}: breadcrumb schema {schema_crumbs} != visible {visible}")

        # Entity graph: Person canonical title/profiles/affiliations.
        person = _node(nodes, "Person")
        if not person:
            errors.append(f"{rel}: missing Person schema")
        else:
            if person.get("jobTitle") != CANONICAL_TITLE:
                errors.append(f"{rel}: Person jobTitle {person.get('jobTitle')!r}, "
                              f"must be exactly {CANONICAL_TITLE!r}")
            same_as = person.get("sameAs") or []
            for required in (LINKEDIN, GITHUB, ORCID):
                if required not in same_as:
                    errors.append(f"{rel}: Person sameAs missing {required}")
            if any("fieldsofgreen" in str(s).lower() for s in same_as):
                errors.append(f"{rel}: Person sameAs contains Fields Of Green")
            works_for = json.dumps(person.get("worksFor") or "")
            if CSSNY not in works_for:
                errors.append(f"{rel}: Person worksFor missing {CSSNY!r} (active, President)")
            if "SPHERE Research, LLC" not in works_for:
                errors.append(f"{rel}: Person worksFor/affiliation missing SPHERE Research, LLC")
            knows = " ".join(person.get("knowsAbout") or []).lower()
            if "infrastructure" not in knows or "automation" not in knows:
                errors.append(f"{rel}: Person knowsAbout must include infrastructure + automation specialties")
        sphere = next((n for n in nodes if n.get("@type") == "Organization"
                       and n.get("name") == "SPHERE Research, LLC"), None)
        if not sphere or (sphere.get("founder") or {}).get("@id") != f"{SITE}/#person":
            errors.append(f"{rel}: SPHERE Research, LLC Organization node with founder->Person missing")
        if not _node(nodes, "WebSite"):
            errors.append(f"{rel}: missing WebSite schema")
        if not webpage:
            errors.append(f"{rel}: missing WebPage/CollectionPage schema")
        if not _node(nodes, "ProfessionalService"):
            errors.append(f"{rel}: missing ProfessionalService schema")
        if is_article:
            if not posting:
                errors.append(f"{rel}: missing BlogPosting schema")
            else:
                if (posting.get("author") or {}).get("@id") != f"{SITE}/#person":
                    errors.append(f"{rel}: BlogPosting author must reference #person")
                for field in ("headline", "datePublished", "dateModified",
                              "articleSection", "image", "mainEntityOfPage"):
                    if not posting.get(field):
                        errors.append(f"{rel}: BlogPosting missing {field}")
                for meta_prop, field in (("article:published_time", "datePublished"),
                                         ("article:modified_time", "dateModified")):
                    values = _meta_values(parser, prop=meta_prop)
                    if not values or values[0] != posting.get(field):
                        errors.append(f"{rel}: {meta_prop} does not match BlogPosting {field}")
            for prop in ("article:author", "article:section", "article:tag"):
                if not _meta_values(parser, prop=prop):
                    errors.append(f"{rel}: missing {prop}")
            if _meta_values(parser, prop="article:author") not in ([f"{SITE}/about/"],):
                errors.append(f"{rel}: article:author must be {SITE}/about/")
            if "AI-assisted draft, edited and fact-checked by Michael P. Goodman" not in raw:
                errors.append(f"{rel}: missing AI-assistance disclosure line")
            if not any(a["href"] == "/about/" and a["text"] == "Michael P. Goodman"
                       for a in parser.anchors if a.get("in_main")):
                errors.append(f"{rel}: missing byline Michael P. Goodman -> /about/")

        # OG / Twitter completeness.
        for prop in ("og:locale", "og:site_name", "og:title", "og:description",
                     "og:type", "og:url", "og:image", "og:image:width",
                     "og:image:height", "og:image:alt"):
            if not _meta_values(parser, prop=prop):
                errors.append(f"{rel}: missing {prop}")
        for name in ("twitter:card", "twitter:title", "twitter:description",
                     "twitter:image", "twitter:image:alt"):
            if not _meta_values(parser, name=name):
                errors.append(f"{rel}: missing {name}")
        if _meta_values(parser, prop="og:url") != [url]:
            errors.append(f"{rel}: og:url must equal canonical {url}")
        expected_type = "article" if is_article else "website"
        if _meta_values(parser, prop="og:type") != [expected_type]:
            errors.append(f"{rel}: og:type must be {expected_type}")
        if _meta_values(parser, name="twitter:card") != ["summary_large_image"]:
            errors.append(f"{rel}: twitter:card must be summary_large_image")

        # Images in main: alt + dimensions always; Insights images WebP with
        # kebab filename; hero eager/fetchpriority, below-fold lazy.
        main_images = [im for im in parser.images_detail if im.get("in_main")]
        for idx, im in enumerate(main_images):
            src = im.get("src", "")
            if not (im.get("alt") or "").strip():
                errors.append(f"{rel}: img {src!r} has empty alt")
            if not (im.get("width", "").isdigit() and im.get("height", "").isdigit()):
                errors.append(f"{rel}: img {src!r} missing width/height dimensions")
            if im.get("in_author"):
                continue
            if not re.match(r"^/assets/img/insights/[a-z0-9-]+/[a-z0-9]+(?:-[a-z0-9]+)*\.webp$", src):
                errors.append(f"{rel}: insights img src must be "
                              f"/assets/img/insights/<slug>/<kebab>.webp, got {src!r}")
            if idx == 0 and is_article:
                if im.get("loading") == "lazy":
                    warnings.append(f"{rel}: hero img is lazy-loaded (LCP); prefer fetchpriority=high")
            elif im.get("loading") != "lazy":
                errors.append(f"{rel}: below-fold img {src!r} must be loading=lazy")

    # Similarity vs cluster siblings (TF cosine, stopwords removed).
    def vector(parser: PageParser) -> collections.Counter:
        return collections.Counter(
            w for w in _tokens(" ".join(parser.body_text)) if w not in STOPWORDS)

    article_items = sorted(articles.items())
    for i, (rel_a, parser_a) in enumerate(article_items):
        vec_a = vector(parser_a)
        for rel_b, parser_b in article_items[i + 1:]:
            if rel_a.split("/")[1] != rel_b.split("/")[1]:
                continue
            vec_b = vector(parser_b)
            dot = sum(vec_a[w] * vec_b[w] for w in vec_a.keys() & vec_b.keys())
            norm = math.sqrt(sum(v * v for v in vec_a.values())) * \
                math.sqrt(sum(v * v for v in vec_b.values()))
            cosine = dot / norm if norm else 0.0
            if cosine > 0.65:
                errors.append(f"similarity {cosine:.2f} > 0.65 between siblings {rel_a} and {rel_b}")
            elif cosine > 0.55:
                warnings.append(f"similarity {cosine:.2f} between siblings {rel_a} and {rel_b}")

    # Hubs must link their articles; index must link everything.
    def main_internal(parser: PageParser) -> set[str]:
        return {_norm_internal(a["href"]) for a in parser.anchors
                if a.get("in_main") and _is_internal(a["href"])}

    if "insights/index.html" in insights:
        linked = main_internal(insights["insights/index.html"])
        for rel in sorted(set(articles) | set(hubs) - {"insights/index.html"}):
            path = "/" + rel[: -len("index.html")]
            if path not in linked:
                errors.append(f"insights/index.html: does not link {path}")
    for rel, parser in hubs.items():
        parts = rel.split("/")
        if len(parts) == 3:  # cluster hub
            linked = main_internal(parser)
            for arel in articles:
                if arel.split("/")[1] == parts[1]:
                    path = "/" + arel[: -len("index.html")]
                    if path not in linked:
                        errors.append(f"{rel}: cluster hub does not link article {path}")

    # Sitemap / feed / llms inclusion.
    sitemap = ROOT / "sitemap.xml"
    if sitemap.exists():
        try:
            root_el = ET.parse(sitemap).getroot()
            locs = [(el.text or "").strip() for el in root_el.iter()
                    if el.tag.rsplit("}", 1)[-1] == "loc"]
        except ET.ParseError:
            locs = []
        for rel, parser in sorted(insights.items()):
            url = page_url(ROOT / rel)
            if url not in locs:
                errors.append(f"sitemap.xml: insights page missing: {url}")
            if rel in articles:
                hero = next((im["src"] for im in parser.images_detail
                             if im.get("in_main") and not im.get("in_author")), "")
                if hero and f"{SITE}{hero}" not in locs:
                    errors.append(f"sitemap.xml: hero image missing for {url}: {SITE}{hero}")
    feed = ROOT / "blog" / "feed.xml"
    if feed.exists():
        try:
            feed_root = ET.parse(feed).getroot()
            feed_links = [(el.text or "").strip() for el in feed_root.iter()
                          if el.tag.rsplit("}", 1)[-1] == "link"]
        except ET.ParseError:
            feed_links = []
        for rel in sorted(articles):
            url = page_url(ROOT / rel)
            if url not in feed_links:
                errors.append(f"blog/feed.xml: insights article missing: {url}")
    llms = ROOT / "llms.txt"
    if not llms.exists():
        errors.append("llms.txt: missing")
    else:
        llms_text = llms.read_text(encoding="utf-8")
        for rel in sorted(insights):
            url = page_url(ROOT / rel)
            if url not in llms_text:
                errors.append(f"llms.txt: insights page missing: {url}")
        for required in (LINKEDIN, GITHUB, ORCID):
            if required not in llms_text:
                errors.append(f"llms.txt: official profile missing: {required}")
        if "fieldsofgreenrochester.com" in llms_text.lower():
            errors.append("llms.txt: Fields Of Green domain present (credit only)")


def check_elevateai(errors: list[str]) -> None:
    """ElevateAI price/waitlist gate (2026-12-21) on pricing + academy hub."""
    required = ("$175/hr", "$1,750", "$3,500", "$49\u2013$79", "$199\u2013$299",
                "$595\u2013$895", "waitlist", "no checkout", "no certification")
    for rel in ("pricing/index.html", "services/ai-training/index.html"):
        path = ROOT / rel
        if not path.exists():
            errors.append(f"{rel}: missing (ElevateAI gate)")
            continue
        raw = path.read_text(encoding="utf-8", errors="ignore")
        low = raw.lower()
        for needle in required:
            if needle.lower() not in low:
                errors.append(f"{rel}: ElevateAI gate text missing {needle!r}")
        for banned in ("add to cart", "buy now"):
            if banned in low:
                errors.append(f"{rel}: fake-checkout wording {banned!r} (waitlist/inquiry only)")


def check_resume_pdf(errors: list[str]) -> None:
    """Guard the resume PDF against stale claims (2026-12-20).

    The PDF is generated ASCII-only by scripts/build_resume_pdf.py, so its
    text and metadata can be checked as plain bytes here. The private-cell
    fragment check mirrors check_page; only the public number may appear.
    """
    rel = "assets/michael-p-goodman-resume.pdf"
    path = ROOT / rel
    if not path.exists():
        errors.append(f"{rel}: missing (run scripts/build_resume_pdf.py)")
        return
    raw = path.read_bytes().decode("latin-1", errors="ignore")
    if not raw.startswith("%PDF-"):
        errors.append(f"{rel}: not a PDF")
    # 585-748-0966 is the public business phone (Mike, 2026-12-21).
    for required in (
        "Fractional CTO & AI Systems Architect",
        "585-748-0966",
        "2014-present",
        "founder of SPHERE Research, LLC",
        "Retired Dec 17, 2026",
        "Website-creator credit only",
    ):
        if required not in raw:
            errors.append(f"{rel}: missing required text {required!r}")
    for forbidden in (
        "2014 to 2024",
        "Active Infrastructure",
        "Infrastructure, AI Systems & Automation Architect",
        ">230 kHz",
        "150 mm OFHC",
    ):
        if forbidden in raw:
            errors.append(f"{rel}: stale text present {forbidden!r}")
    # Byte-exact freshness vs the generator (CI has no workflows-edit
    # permission route for a separate --check step, so enforce it here).
    try:
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "build_resume_pdf", ROOT / "scripts" / "build_resume_pdf.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if path.read_bytes() != module.build_pdf():
            errors.append(f"{rel}: stale vs scripts/build_resume_pdf.py; regenerate it")
    except Exception as exc:  # generator missing/broken is itself a failure
        errors.append(f"{rel}: cannot verify against generator: {exc}")


def main() -> int:
    global ROOT, REDIRECTS
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=None,
                    help="site root (default: parent of scripts/)")
    args = ap.parse_args()
    if args.root is not None:
        ROOT = args.root.resolve()
        REDIRECTS = read_redirects()
    errors: list[str] = []
    warnings: list[str] = []
    registry: dict[str, PageParser] = {}
    for path in sorted(ROOT.rglob("*.html")):
        check_page(path, errors)
        parser = PageParser()
        try:
            parser.feed(path.read_text(encoding="utf-8"))
            parser.close()
        except (OSError, UnicodeError):
            continue
        registry[path.relative_to(ROOT).as_posix()] = parser
    check_insights(registry, errors, warnings)
    check_sitemap(errors)
    check_elevateai(errors)
    check_resume_pdf(errors)
    for relative in ("sitemap.xml", "blog/feed.xml"):
        check_xml(ROOT / relative, errors)

    for warning in warnings:
        print(f"warning: {warning}")
    if errors:
        print(f"Site checks failed ({len(errors)} issue(s)):")
        for error in errors:
            print(f"- {error}")
        return 1
    print("Site checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
