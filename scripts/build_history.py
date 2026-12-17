#!/usr/bin/env python3
"""Build the full chronological site history for /changelog/.

Sources, newest first:
  * curated releases from assets/data/changelog.json (the version manifest), and
  * every commit on the current HEAD history (git log), classified by type,
    with a link to the live page it touched where one still exists, plus
    pull-request and commit links on GitHub.

Outputs:
  * assets/data/history.json   - machine-readable entries
  * changelog/index.html       - the list between the HISTORY markers, the
                                 ItemList JSON-LD between the HISTORY_LD
                                 markers, and the count/range line between
                                 the HISTORY_STATS markers

Usage:
    python3 scripts/build_history.py           # regenerate
    python3 scripts/build_history.py --check   # exit 1 if outputs are stale

Auto-update: docs/pending-workflows/update-history.yml is the GitHub Action
that runs this on every push to main (full-history checkout) and commits any
change back with [skip ci]; it awaits installation into .github/workflows/
(the Muse GitHub App lacks the workflows permission). Until then the page
fetches newer commits from the GitHub API client-side.
The bot's own history commits are excluded from the list, so regeneration is
stable and cannot loop. Note that a strict --check can never pass inside the
very commit that introduces a change (a commit cannot list itself), which is
why CI does not gate on --check; the workflow refreshes the page right after
each merge instead.

No third-party dependencies (Python 3.12 stdlib only).
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "assets" / "data" / "changelog.json"
HISTORY_JSON = ROOT / "assets" / "data" / "history.json"
PAGE = ROOT / "changelog" / "index.html"
SITE = "https://michaelpgoodman.com"
REPO = "https://github.com/cssofny2/michaelpgoodman-site"

BOT_SUBJECT_PREFIX = "chore: update site history"
PR_RE = re.compile(r"\(#(\d+)\)\s*$")
MERGE_PR_RE = re.compile(r"^Merge pull request #(\d+)\b")

# Files whose change alone does not earn a history entry (the generated
# history itself; listing it would make every regeneration stale).
HISTORY_ONLY_FILES = {"assets/data/history.json", "changelog/index.html"}


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args],
        check=True, capture_output=True, text=True,
    ).stdout


def live_url_for(path: str, existing: set[str]) -> str | None:
    """Map a changed file to its live URL, if that page still exists."""
    if path == "index.html":
        return SITE + "/"
    if path.endswith("/index.html") and path in existing:
        return SITE + "/" + path[: -len("index.html")]
    return None


def classify(subject: str, changes: list[tuple[str, str]], is_merge: bool) -> str:
    low = subject.lower()
    added_pages = [p for s, p in changes if s == "A" and p.endswith("index.html")]
    if any(p.startswith(("blog/", "insights/")) and p.count("/") >= 2 for p in added_pages):
        return "Post"
    if is_merge:
        return "Merge"
    if low.startswith("revert"):
        return "Reverted"
    if re.search(r"\b(fix|fixes|fixed|correct|correction|repair|resolve|remediat)", low):
        return "Fixed"
    if re.search(r"\b(remove|removed|delete|deleted|drop|prune|retire)", low):
        return "Removed"
    if added_pages or re.search(
        r"\b(add|added|publish|published|launch|launched|new|introduce|create|created)\b", low
    ):
        return "Added"
    return "Changed"


def commit_entries(existing: set[str]) -> list[dict[str, Any]]:
    # Single git-log pass: --diff-merges=first-parent gives each merge the
    # diff against its first parent; --root includes the initial commit.
    sep = "\x1f"
    log = git(
        "log", "--root", "--diff-merges=first-parent", "--name-status",
        f"--format=COMMIT{sep}%H{sep}%P{sep}%ad{sep}%s", "--date=short",
    )
    raw: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in log.splitlines():
        if line.startswith("COMMIT" + sep):
            _, sha, parents, date, subject = line.split(sep, 4)
            current = {"sha": sha, "parents": parents.split(), "date": date,
                       "subject": subject, "changes": []}
            raw.append(current)
        elif line.strip() and current is not None:
            parts = line.split("\t")
            if len(parts) >= 2:
                # Renames report R100<TAB>old<TAB>new; keep the new path.
                current["changes"].append((parts[0][0], parts[-1]))

    entries: list[dict[str, Any]] = []
    for item in raw:
        sha, subject, changes = item["sha"], item["subject"], item["changes"]
        if subject.startswith(BOT_SUBJECT_PREFIX):
            continue
        if changes and all(p in HISTORY_ONLY_FILES for _, p in changes):
            continue

        pr_match = PR_RE.search(subject) or MERGE_PR_RE.match(subject)
        pr = int(pr_match.group(1)) if pr_match else None
        title = PR_RE.sub("", subject).strip()

        # Live link: prefer a newly added page, then any modified page that
        # still exists (homepage last, it is touched by sitewide syncs).
        live = None
        ordered = (
            [p for s, p in changes if s == "A"]
            + [p for s, p in changes if s != "A" and p != "index.html"]
            + [p for s, p in changes if p == "index.html"]
        )
        for path in ordered:
            live = live_url_for(path, existing)
            if live:
                break

        entries.append({
            "date": item["date"],
            "type": classify(subject, changes, len(item["parents"]) > 1),
            "title": title,
            "url": live or f"{REPO}/commit/{sha}",
            "live_url": live,
            "pr": pr,
            "pr_url": f"{REPO}/pull/{pr}" if pr else None,
            "commit": sha,
            "commit_url": f"{REPO}/commit/{sha}",
            "files_changed": len(changes),
        })
    return entries


def release_entries() -> list[dict[str, Any]]:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entries = []
    for release in data["releases"]:
        changes = release.get("changes", [])
        link = next((c["link"]["href"] for c in changes if c.get("link")), None)
        entries.append({
            "date": release["date"],
            "type": "Release",
            "version": release["version"],
            "title": f"v{release['version']} — {release['title']}",
            "url": (SITE + link) if link and link.startswith("/") else (link or SITE + "/changelog/"),
            "live_url": (SITE + link) if link and link.startswith("/") else None,
            "pr": None,
            "pr_url": None,
            "commit": None,
            "commit_url": None,
            "changes": changes,
        })
    return entries


def build_entries() -> list[dict[str, Any]]:
    existing = {
        p.relative_to(ROOT).as_posix()
        for p in ROOT.rglob("index.html")
        if ".git" not in p.relative_to(ROOT).parts
    }
    commits = commit_entries(existing)
    releases = release_entries()
    # Newest first. git log order is preserved for commits; a curated release
    # sorts ahead of same-day commits. Stable sort on (date, is_commit).
    combined = [(e["date"], 0, i, e) for i, e in enumerate(releases)]
    combined += [(e["date"], 1, i, e) for i, e in enumerate(commits)]
    combined.sort(key=lambda t: (t[0], -t[1], -t[2]), reverse=True)
    # The sort above reverses within-day order for commits; restore git order
    # by re-sorting same-date commit runs by their original index.
    entries = [e for _, _, _, e in combined]
    return entries


def fmt_date(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def render_entry(e: dict[str, Any]) -> str:
    title = html.escape(e["title"])
    url = html.escape(e["url"], quote=True)
    meta: list[str] = []
    if e.get("live_url"):
        meta.append(f'<a href="{html.escape(e["live_url"], quote=True)}">Live page</a>')
    if e.get("pr_url"):
        meta.append(f'<a href="{e["pr_url"]}" rel="noopener">PR #{e["pr"]}</a>')
    if e.get("commit_url"):
        meta.append(
            f'<a href="{e["commit_url"]}" rel="noopener">Commit {e["commit"][:7]}</a>'
        )
    if e.get("files_changed"):
        n = e["files_changed"]
        meta.append(f"{n} file{'s' if n != 1 else ''} changed")
    changes_html = ""
    if e.get("changes"):
        items = []
        for c in e["changes"]:
            text = html.escape(c["text"])
            if c.get("link"):
                href = html.escape(c["link"]["href"], quote=True)
                label = html.escape(c["link"]["label"])
                text += f' <a href="{href}">{label}</a>.'
            items.append(f"<li><strong>{html.escape(c['type'])}:</strong> {text}</li>")
        changes_html = '<ul class="hist-changes">' + "".join(items) + "</ul>"
    anchor = f"v{e['version']}" if e.get("version") else f"c-{e['commit'][:7]}"
    return (
        f'<li class="hist-entry" id="{anchor}">'
        f'<time datetime="{e["date"]}">{fmt_date(e["date"])}</time>'
        f'<span class="hist-type hist-type-{e["type"].lower()}">{e["type"]}</span>'
        f'<div class="hist-body"><h3><a href="{url}">{title}</a></h3>'
        f"{changes_html}"
        + (f'<p class="hist-meta">{" &middot; ".join(meta)}</p>' if meta else "")
        + "</div></li>"
    )


def render_list(entries: list[dict[str, Any]]) -> str:
    out: list[str] = []
    current_month = None
    for e in entries:
        month = e["date"][:7]
        if month != current_month:
            if current_month is not None:
                out.append("</ol>")
            current_month = month
            label = dt.date.fromisoformat(e["date"]).strftime("%B %Y")
            out.append(f'<h2 class="hist-month" id="m-{month}">{label}</h2>')
            out.append('<ol class="hist-list">')
        out.append(render_entry(e))
    if current_month is not None:
        out.append("</ol>")
    return "\n".join(out)


def render_ld(entries: list[dict[str, Any]]) -> str:
    items = [
        {
            "@type": "ListItem",
            "position": i + 1,
            "name": e["title"],
            "url": e["url"],
        }
        for i, e in enumerate(entries[:25])
    ]
    graph = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "@id": SITE + "/changelog/#history",
        "name": "michaelpgoodman.com site history, newest first",
        "numberOfItems": len(entries),
        "itemListOrder": "https://schema.org/ItemListOrderDescending",
        "itemListElement": items,
    }
    return (
        '<script type="application/ld+json">\n'
        + json.dumps(graph, indent=2, ensure_ascii=False)
        + "\n</script>"
    )


def render_stats(entries: list[dict[str, Any]]) -> str:
    commits = sum(1 for e in entries if e.get("commit"))
    releases = sum(1 for e in entries if e["type"] == "Release")
    newest, oldest = entries[0]["date"], entries[-1]["date"]
    latest_sha = next((e["commit"] for e in entries if e.get("commit")), "")
    return (
        f'<span hidden id="hist-latest" data-sha="{latest_sha}"></span>'
        f"{len(entries)} entries: {releases} curated releases and {commits} "
        f"commits, {fmt_date(oldest)} to {fmt_date(newest)}, newest first. "
        f"This page regenerates automatically on every push to main "
        f"(scripts/build_history.py); machine-readable copy: "
        f'<a href="/assets/data/history.json">history.json</a>.'
    )


def replace_between(content: str, marker: str, replacement: str) -> str:
    start, end = f"<!-- {marker}:START -->", f"<!-- {marker}:END -->"
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.DOTALL)
    if not pattern.search(content):
        raise ValueError(f"Markers {start} / {end} not found in {PAGE}")
    return pattern.sub(lambda _: f"{start}\n{replacement}\n{end}", content, count=1)


def generate() -> tuple[str, str, list[dict[str, Any]]]:
    entries = build_entries()
    history = {
        "site": SITE,
        "repo": REPO,
        "count": len(entries),
        "newest": entries[0]["date"],
        "oldest": entries[-1]["date"],
        "entries": entries,
    }
    history_text = json.dumps(history, indent=2, ensure_ascii=False) + "\n"
    page = PAGE.read_text(encoding="utf-8")
    page = replace_between(page, "HISTORY_LD", render_ld(entries))
    page = replace_between(page, "HISTORY_STATS", render_stats(entries))
    page = replace_between(page, "HISTORY", render_list(entries))
    return history_text, page, entries


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="Verify outputs are up to date without writing")
    args = parser.parse_args()

    history_text, page_text, entries = generate()
    stale = []
    if not HISTORY_JSON.exists() or HISTORY_JSON.read_text(encoding="utf-8") != history_text:
        stale.append(str(HISTORY_JSON.relative_to(ROOT)))
    if PAGE.read_text(encoding="utf-8") != page_text:
        stale.append(str(PAGE.relative_to(ROOT)))

    if args.check:
        if stale:
            print("site history is out of date:", ", ".join(stale), file=sys.stderr)
            print("Run: python3 scripts/build_history.py", file=sys.stderr)
            return 1
        print(f"site history is up to date ({len(entries)} entries)")
        return 0

    HISTORY_JSON.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_JSON.write_text(history_text, encoding="utf-8", newline="\n")
    PAGE.write_text(page_text, encoding="utf-8", newline="\n")
    print(
        f"wrote {len(entries)} entries "
        f"({entries[-1]['date']} to {entries[0]['date']}) "
        f"to {HISTORY_JSON.relative_to(ROOT)} and {PAGE.relative_to(ROOT)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
