#!/usr/bin/env python3
"""Check static-site metadata, links, images, structured data, and XML."""
from __future__ import annotations

import json
import posixpath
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
        if tag == "script" and values.get("type", "").lower() == "application/ld+json":
            self._json_ld_depth = 1
            self._json_ld_text = []
        elif self._json_ld_depth:
            self._json_ld_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self._in_topic_select = False
        if self._json_ld_depth:
            self._json_ld_depth -= 1
            if self._json_ld_depth == 0:
                self.json_ld.append(("".join(self._json_ld_text), self.getpos()[0]))

    def handle_data(self, data: str) -> None:
        if self._json_ld_depth:
            self._json_ld_text.append(data)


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


def main() -> int:
    errors: list[str] = []
    for path in sorted(ROOT.rglob("*.html")):
        check_page(path, errors)
    check_sitemap(errors)
    for relative in ("sitemap.xml", "blog/feed.xml"):
        check_xml(ROOT / relative, errors)

    if errors:
        print(f"Site checks failed ({len(errors)} issue(s)):")
        for error in errors:
            print(f"- {error}")
        return 1
    print("Site checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
