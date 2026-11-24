#!/usr/bin/env python3
"""Render the homepage Site Version & Changelog section and sync footer version badges.

Single source of truth: assets/data/changelog.json.
Edit that file when cutting a new site release, then run:

    python3 scripts/build_changelog.py
    python3 scripts/build_changelog.py --check   # CI mode: exit 1 if out of date

No third-party dependencies (Python 3.12 stdlib only).
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "assets" / "data" / "changelog.json"
INDEX_PAGE = ROOT / "index.html"

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
CHANGELOG_REGION_RE = re.compile(
    r"(<!--CHANGELOG:START-->)[\s\S]*?(<!--CHANGELOG:END-->)"
)
FOOTER_HOMEPAGE_ITEM_RE = re.compile(
    r'(<li><a href="/#resume">Michael P\. Goodman Resume</a></li>)(<li><a href="/#changelog">Site Changelog</a></li>)?'
)
FOOTER_LEGAL_RE = re.compile(
    r'<span>(?:<a class="sx-version" href="/#changelog" title="Site version and changelog">v[^<]+</a> &middot; )?(<a href="/sitemap\.xml">XML sitemap</a> &middot; <a href="/">michaelpgoodman\.com</a>)</span>'
)
WEBSITE_LD_VERSION_RE = re.compile(
    r'("@type": "WebSite",\s*\n\s*"@id": "https://michaelpgoodman\.com/#website",\s*\n(?:\s*"version": "[^"]+",\s*\n)?)'
)


def fmt_date(iso_date: str) -> str:
    parsed = dt.date.fromisoformat(iso_date)
    return f"{parsed.strftime('%b')} {parsed.day}, {parsed.year}"


def load_manifest() -> dict[str, Any]:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    version = data.get("version", "")
    if not SEMVER_RE.match(version):
        raise ValueError(f"Invalid manifest version: {version!r}")

    releases = data.get("releases")
    if not isinstance(releases, list) or not releases:
        raise ValueError("Manifest must contain a non-empty 'releases' list")

    if releases[0].get("version") != version:
        raise ValueError(
            f"Top-level version {version!r} does not match latest release {releases[0].get('version')!r}"
        )

    prev_date: dt.date | None = None
    for idx, release in enumerate(releases):
        rver = release.get("version", "")
        rdate_str = release.get("date", "")
        if not SEMVER_RE.match(rver):
            raise ValueError(f"Release #{idx + 1} has invalid version: {rver!r}")
        rdate = dt.date.fromisoformat(rdate_str)
        if prev_date is not None and rdate > prev_date:
            raise ValueError(
                f"Releases must be ordered newest-first: {rver} ({rdate_str}) is newer than previous entry ({prev_date.isoformat()})"
            )
        prev_date = rdate
        if not release.get("title") or not release.get("changes"):
            raise ValueError(f"Release {rver} must have a title and non-empty changes list")

    return data


def render_release(release: dict[str, Any], is_latest: bool) -> str:
    ver = html.escape(release["version"])
    iso_date = html.escape(release["date"])
    pretty_date = html.escape(fmt_date(release["date"]))
    title = html.escape(release["title"])

    entry_class = "cl-entry cl-entry--latest" if is_latest else "cl-entry"
    badge = '<span class="cl-latest-badge">Latest</span>' if is_latest else ""

    items_html: list[str] = []
    for change in release["changes"]:
        ctype = change["type"]
        ctype_slug = re.sub(r"[^a-z0-9]+", "-", ctype.lower()).strip("-") or "changed"
        text = html.escape(change["text"])
        link_html = ""
        if "link" in change and change["link"]:
            href = html.escape(change["link"]["href"], quote=True)
            label = html.escape(change["link"]["label"])
            link_html = f' <a class="cl-item-link" href="{href}">{label} &rarr;</a>'
        items_html.append(
            f'          <li><span class="cl-tag cl-tag--{ctype_slug}">{html.escape(ctype)}</span>'
            f"<span>{text}{link_html}</span></li>"
        )

    items_joined = "\n".join(items_html)
    return (
        f'      <li class="{entry_class}">\n'
        f'        <div class="cl-meta">\n'
        f'          <div class="cl-ver-row"><span class="cl-version">v{ver}</span>{badge}</div>\n'
        f'          <time class="cl-date" datetime="{iso_date}">{pretty_date}</time>\n'
        f"        </div>\n"
        f'        <div class="cl-card">\n'
        f"          <h3>{title}</h3>\n"
        f'          <ul class="cl-items">\n'
        f"{items_joined}\n"
        f"          </ul>\n"
        f"        </div>\n"
        f"      </li>"
    )


def render_changelog_section(data: dict[str, Any]) -> str:
    version = html.escape(data["version"])
    updated_iso = html.escape(data["updated"])
    updated_pretty = html.escape(fmt_date(data["updated"]))
    repo = html.escape(data["repo"].rstrip("/"), quote=True)
    releases = data["releases"]
    visible_count = int(data.get("visible_releases", 4))

    recent = releases[:visible_count]
    earlier = releases[visible_count:]

    recent_html = "\n".join(
        render_release(rel, is_latest=(idx == 0)) for idx, rel in enumerate(recent)
    )

    archive_html = ""
    if earlier:
        first_old = html.escape(earlier[0]["version"])
        last_old = html.escape(earlier[-1]["version"])
        earlier_items = "\n".join(
            render_release(rel, is_latest=False) for rel in earlier
        )
        archive_html = (
            '\n    <details class="changelog-archive">\n'
            f"      <summary>Show earlier releases (v{first_old} &ndash; v{last_old})</summary>\n"
            '      <ol class="changelog-list" aria-label="Earlier site releases">\n'
            f"{earlier_items}\n"
            "      </ol>\n"
            "    </details>"
        )

    release_word = "release" if len(releases) == 1 else "releases"
    return (
        '\n  <div class="section-inner">\n'
        '    <div class="section-label">05 / Site version &amp; changelog</div>\n'
        '    <div class="section-heading">\n'
        "      <h2>Versioned and maintained in the open.</h2>\n"
        "      <p>Every update to michaelpgoodman.com is tracked with a semantic version number and a chronological log of what changed, ordered newest first.</p>\n"
        "    </div>\n"
        '    <dl class="changelog-summary" aria-label="Current site release metadata">\n'
        "      <div>\n"
        "        <dt>Site version</dt>\n"
        f'        <dd><span class="cl-current-ver">v{version}</span><span class="cl-meta-sub">Current</span></dd>\n'
        "      </div>\n"
        "      <div>\n"
        "        <dt>Last updated</dt>\n"
        f'        <dd><time datetime="{updated_iso}">{updated_pretty}</time></dd>\n'
        "      </div>\n"
        "      <div>\n"
        "        <dt>History</dt>\n"
        f'        <dd>{len(releases)} {release_word} <span class="cl-meta-sub">newest first</span></dd>\n'
        "      </div>\n"
        "      <div>\n"
        "        <dt>Source</dt>\n"
        f'        <dd><a class="cl-repo-link" href="{repo}/commits/main" rel="me noopener">View commit log &rarr;</a></dd>\n'
        "      </div>\n"
        "    </dl>\n"
        '    <ol class="changelog-list" aria-label="Recent site changes in chronological order, newest first">\n'
        f"{recent_html}\n"
        "    </ol>"
        f"{archive_html}\n"
        "  </div>\n"
    )


def update_index_html(content: str, data: dict[str, Any]) -> str:
    if not CHANGELOG_REGION_RE.search(content):
        raise ValueError("CHANGELOG markers not found in index.html")
    rendered = render_changelog_section(data)
    updated = CHANGELOG_REGION_RE.sub(
        lambda m: f"{m.group(1)}{rendered}{m.group(2)}", content, count=1
    )

    version = data["version"]
    updated = WEBSITE_LD_VERSION_RE.sub(
        lambda m: (
            '"@type": "WebSite",\n'
            '      "@id": "https://michaelpgoodman.com/#website",\n'
            f'      "version": "{version}",\n'
        ),
        updated,
        count=1,
    )
    return updated


def update_footer_html(content: str, version: str) -> str:
    if '<footer class="sx-footer"' not in content:
        return content
    updated = FOOTER_HOMEPAGE_ITEM_RE.sub(
        r'\1<li><a href="/#changelog">Site Changelog</a></li>',
        content,
        count=1,
    )
    updated = FOOTER_LEGAL_RE.sub(
        rf'<span><a class="sx-version" href="/#changelog" title="Site version and changelog">v{version}</a> &middot; \1</span>',
        updated,
        count=1,
    )
    return updated


def sync(check: bool = False) -> int:
    data = load_manifest()
    version = data["version"]
    stale: list[str] = []

    for page in sorted(ROOT.rglob("*.html")):
        if any(part in (".git", "node_modules", "scripts") for part in page.relative_to(ROOT).parts):
            continue
        original = page.read_text(encoding="utf-8")
        updated = update_footer_html(original, version)
        if page == INDEX_PAGE:
            updated = update_index_html(updated, data)

        if updated != original:
            rel = page.relative_to(ROOT).as_posix()
            if check:
                stale.append(rel)
            else:
                page.write_text(updated, encoding="utf-8", newline="\n")
                print(f"updated {rel}")

    if check:
        if stale:
            print(f"changelog is out of date in {len(stale)} file(s):", file=sys.stderr)
            for item in stale:
                print(f"  - {item}", file=sys.stderr)
            print("Run: python3 scripts/build_changelog.py", file=sys.stderr)
            return 1
        print(f"changelog is up to date (v{version})")
        return 0

    print(f"synced changelog v{version}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify files are up to date without writing",
    )
    args = parser.parse_args()
    return sync(check=args.check)


if __name__ == "__main__":
    sys.exit(main())
