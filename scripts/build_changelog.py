#!/usr/bin/env python3
"""Sync footer version badges and the WebSite JSON-LD version from the changelog manifest.

The full changelog section was removed from the homepage on 2026-12-05; the manifest
in assets/data/changelog.json remains the source of truth, and the version badge
links to the GitHub commit log instead of the removed #changelog anchor.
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
FOOTER_HOMEPAGE_ITEM_RE = re.compile(
    r'(<li><a href="/#resume">Michael P\. Goodman Resume</a></li>)(<li><a href="/#changelog">Site Changelog</a></li>)?'
)
FOOTER_LEGAL_RE = re.compile(
    r'<span>(?:<a class="sx-version" href="(?:/#changelog|https://github\.com/cssofny2/michaelpgoodman-site/commits/main)" title="Site version and (?:changelog|commit log)">v[^<]+</a> &middot; )?(<a href="/sitemap\.xml">XML sitemap</a> &middot; <a href="/">michaelpgoodman\.com</a>)</span>'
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


def update_index_html(content: str, data: dict[str, Any]) -> str:
    # Changelog section was removed from the homepage; only sync the
    # WebSite JSON-LD version. No CHANGELOG markers are required.
    version = data["version"]
    updated = WEBSITE_LD_VERSION_RE.sub(
        lambda m: (
            '"@type": "WebSite",\n'
            '      "@id": "https://michaelpgoodman.com/#website",\n'
            f'      "version": "{version}",\n'
        ),
        content,
        count=1,
    )
    return updated


def update_footer_html(content: str, version: str) -> str:
    if '<footer class="sx-footer"' not in content:
        return content
    updated = FOOTER_HOMEPAGE_ITEM_RE.sub(
        r'\1',
        content,
        count=1,
    )
    updated = FOOTER_LEGAL_RE.sub(
        rf'<span><a class="sx-version" href="https://github.com/cssofny2/michaelpgoodman-site/commits/main" title="Site version and commit log">v{version}</a> &middot; \1</span>',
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
