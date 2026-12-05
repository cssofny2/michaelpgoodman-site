#!/usr/bin/env python3
"""Generate 1200x630 Open Graph cards from the site's own HTML pages.

For every <path>/index.html it reads the page's og:title, renders a branded card
into assets/og/og-<slug>.webp, and points the page's og:image / twitter:image
(and their alt text) at that card.

Pages that already use a hand-made share image are left alone, as are the
homepage and media kit (see SKIP_PATHS). Re-running is safe: cards are rebuilt
from the current titles and tags are only rewritten when they differ.

Usage:
    pip install -r scripts/requirements.txt
    python scripts/generate_og_images.py            # generate cards + update HTML
    python scripts/generate_og_images.py --check    # CI mode: exit 1 if anything is stale
    python scripts/generate_og_images.py --format jpg   # JPEG instead of WebP
"""

import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = ROOT / "scripts" / "fonts"
OUT_DIR = ROOT / "assets" / "og"
MANIFEST = OUT_DIR / "manifest.json"
SCRIPT_BYTES = Path(__file__).read_text(encoding="utf-8").encode("utf-8")
SITE_URL = "https://michaelpgoodman.com"
AUTHOR = "Michael P. Goodman"
DOMAIN = "michaelpgoodman.com"

# Pages that keep their existing share image (the homepage uses the brand card in
# assets/img/og-image.jpg; the media kit uses the headshot and a summary card).
SKIP_PATHS = {"/", "/media-kit/"}

# A page is "managed" (safe to overwrite) if its og:image is the generic brand
# card or one of our generated cards. Anything else is a hand-made image: skip it.
GENERIC_IMAGE_SUFFIX = "/assets/img/og-image.jpg"
GENERATED_IMAGE_MARKER = "/assets/og/"

# Brand palette, sampled from assets/img/og-image.jpg.
BG = (8, 10, 14)
AMBER = (225, 139, 52)
TEXT = (248, 250, 252)
MUTED = (160, 166, 178)
DIVIDER = (38, 44, 56)

W, H = 1200, 630
PAD_X = 84
MAX_W = W - 2 * PAD_X

CATEGORY_BY_SEGMENT = {
    "about": "ABOUT",
    "agent-atlas": "INTERACTIVE TOOL",
    "blog": "BLOG",
    "services": "SERVICES",
    "case-study": "CASE STUDY",
    "projects": "PROJECT",
    "contact": "CONTACT",
    "photos": "PHOTOS",
}


# --------------------------------------------------------------------------- #
# HTML helpers (regex-based on purpose: we never re-serialize the page)
# --------------------------------------------------------------------------- #
def find_meta(doc: str, key: str, value: str) -> Optional[re.Match]:
    pattern = rf'<meta\b[^>]*\b{key}="{re.escape(value)}"[^>]*>'
    return re.search(pattern, doc, re.IGNORECASE)


def get_content(doc: str, key: str, value: str) -> Optional[str]:
    tag = find_meta(doc, key, value)
    if not tag:
        return None
    m = re.search(r'\bcontent="([^"]*)"', tag.group(0))
    return html.unescape(m.group(1)) if m else None


def set_content(doc: str, key: str, value: str, new_value: str) -> str:
    """Replace the content attribute of one meta tag; no-op if the tag is absent."""
    tag = find_meta(doc, key, value)
    if not tag:
        return doc
    escaped = html.escape(new_value, quote=True)
    new_tag = re.sub(r'(\bcontent=")[^"]*(")', lambda m: f"{m.group(1)}{escaped}{m.group(2)}", tag.group(0), count=1)
    return doc[: tag.start()] + new_tag + doc[tag.end():]


# --------------------------------------------------------------------------- #
# Page discovery
# --------------------------------------------------------------------------- #
def discover_pages() -> List[Path]:
    pages = []
    for p in sorted(ROOT.rglob("index.html")):
        rel = p.relative_to(ROOT)
        if any(part in (".git", "node_modules", "scripts") for part in rel.parts):
            continue
        pages.append(p)
    return pages


def url_path(page: Path) -> str:
    parts = page.relative_to(ROOT).parts[:-1]
    return "/" + "/".join(parts) + "/" if parts else "/"


def slug_for(path: str) -> str:
    return "-".join(p for p in path.strip("/").split("/") if p) or "home"


def category_for(path: str) -> str:
    parts = [p for p in path.strip("/").split("/") if p]
    if not parts:
        return "HOME"
    if parts[0] == "blog" and len(parts) > 1:
        return "ARTICLE"
    if parts[0] == "services" and len(parts) > 1:
        return "SERVICE"
    return CATEGORY_BY_SEGMENT.get(parts[0], parts[0].replace("-", " ").upper())


def split_title(raw: str) -> Tuple[str, str]:
    """'Headline | Subline' -> (headline, subline). A trailing '| <author>' is dropped."""
    parts = [p.strip() for p in raw.split(" | ") if p.strip()]
    if not parts:
        return "", ""
    headline = parts[0]
    rest = [p for p in parts[1:] if p.lower() != AUTHOR.lower()]
    return headline, " | ".join(rest)


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #
def load_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONT_DIR / name
    if not path.exists():
        sys.exit(f"Missing font file: {path}")
    return ImageFont.truetype(str(path), size)


def wrap(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> List[str]:
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if font.getlength(trial) <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def clamp_lines(lines: List[str], font: ImageFont.FreeTypeFont, max_lines: int, max_width: int) -> List[str]:
    if len(lines) <= max_lines:
        return lines
    kept = lines[:max_lines]
    last = kept[-1]
    while last and font.getlength(last + "…") > max_width:
        last = last[:-1].rstrip()
    kept[-1] = last + "…"
    return kept


def spaced_text(draw: ImageDraw.ImageDraw, xy: Tuple[int, int], text: str, font, fill, tracking: float) -> None:
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += font.getlength(ch) + tracking


def render_card(headline: str, subline: str, category: str) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)

    # Soft amber glow, top right, echoing the network-glow of the brand card.
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([760, -220, 1280, 300], fill=AMBER + (70,))
    glow = glow.filter(ImageFilter.GaussianBlur(110))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    draw = ImageDraw.Draw(img)

    # Category label (letter-spaced, amber).
    cat_font = load_font("Inter-Medium.otf", 22)
    spaced_text(draw, (PAD_X, 78), category.upper(), cat_font, AMBER, tracking=4.0)

    # Headline: shrink until it fits in 3 lines.
    title_top = 128
    for size in range(68, 43, -2):
        title_font = load_font("Inter-Bold.otf", size)
        lines = wrap(headline, title_font, MAX_W)
        if len(lines) <= 3:
            break
    lines = clamp_lines(lines, title_font, 3, MAX_W)
    line_h = int(size * 1.16)
    y = title_top
    for line in lines:
        draw.text((PAD_X, y), line, font=title_font, fill=TEXT)
        y += line_h

    # Amber rule + optional subline.
    y += 14
    draw.rectangle([PAD_X, y, PAD_X + 56, y + 4], fill=AMBER)
    y += 28
    if subline:
        sub_font = load_font("Inter-Medium.otf", 30)
        for line in clamp_lines(wrap(subline, sub_font, MAX_W), sub_font, 2, MAX_W):
            draw.text((PAD_X, y), line, font=sub_font, fill=MUTED)
            y += 42

    # Footer.
    footer_font = load_font("Inter-Medium.otf", 24)
    footer_y = H - 84
    draw.line([PAD_X, footer_y - 26, W - PAD_X, footer_y - 26], fill=DIVIDER, width=1)
    draw.text((PAD_X, footer_y), AUTHOR, font=footer_font, fill=TEXT)
    draw.text((W - PAD_X - footer_font.getlength(DOMAIN), footer_y), DOMAIN, font=footer_font, fill=MUTED)
    return img


def save_card(img: Image.Image, dest: Path, fmt: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "webp":
        img.save(dest, format="WEBP", quality=90, method=6)
    else:
        img.save(dest, format="JPEG", quality=90, optimize=True, progressive=True)


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 if cards or tags are stale")
    ap.add_argument("--format", choices=("webp", "jpg"), default="webp", help="card image format (default: webp)")
    ap.add_argument("--force", action="store_true", help="re-render every card even if its inputs are unchanged")
    args = ap.parse_args()
    ext = args.format

    # The manifest records what each card was rendered from, so unchanged pages are
    # never re-encoded (keeps CI commits free of binary churn).
    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        manifest = {}

    stale = False
    generated = 0

    for page in discover_pages():
        path = url_path(page)
        if path in SKIP_PATHS:
            print(f"skip   {path}  (kept as-is)")
            continue

        doc = page.read_text(encoding="utf-8")
        current_image = get_content(doc, "property", "og:image") or ""
        managed = current_image.endswith(GENERIC_IMAGE_SUFFIX) or GENERATED_IMAGE_MARKER in current_image
        if not managed:
            print(f"skip   {path}  (custom og:image: {current_image or 'none'})")
            continue

        raw_title = get_content(doc, "property", "og:title")
        if not raw_title:
            m = re.search(r"<title>(.*?)</title>", doc, re.IGNORECASE | re.DOTALL)
            raw_title = html.unescape(m.group(1).strip()) if m else ""
        if not raw_title:
            print(f"skip   {path}  (no og:title or <title>)")
            continue

        headline, subline = split_title(raw_title)
        filename = f"og-{slug_for(path)}.{ext}"
        dest = OUT_DIR / filename
        image_url = f"{SITE_URL}/assets/og/{filename}"
        alt = headline if AUTHOR.lower() in headline.lower() else f"{headline} — {AUTHOR}"

        new_doc = doc
        new_doc = set_content(new_doc, "property", "og:image", image_url)
        new_doc = set_content(new_doc, "name", "twitter:image", image_url)
        new_doc = set_content(new_doc, "property", "og:image:alt", alt)
        new_doc = set_content(new_doc, "name", "twitter:image:alt", alt)

        category = category_for(path)
        fingerprint = hashlib.sha256(
            SCRIPT_BYTES + "\0".join([headline, subline, category, ext]).encode("utf-8")
        ).hexdigest()[:16]
        needs_card = args.force or not dest.exists() or manifest.get(filename) != fingerprint
        needs_tags = new_doc != doc

        if args.check:
            if needs_card or needs_tags:
                stale = True
                print(f"STALE  {path}  (card {'outdated' if needs_card else 'ok'}, tags {'outdated' if needs_tags else 'ok'})")
            else:
                print(f"ok     {path}")
            continue

        if needs_card:
            save_card(render_card(headline, subline, category), dest, ext)
            manifest[filename] = fingerprint
            generated += 1
        if needs_tags:
            page.write_text(new_doc, encoding="utf-8")
        if needs_card or needs_tags:
            print(f"card   {path}  ->  assets/og/{filename}{'  (rendered)' if needs_card else ''}{'  (tags updated)' if needs_tags else ''}")
        else:
            print(f"ok     {path}")

    if args.check:
        return 1 if stale else 0
    if generated:
        MANIFEST.write_text(json.dumps(dict(sorted(manifest.items())), indent=2) + "\n", encoding="utf-8")
    print(f"\nRendered {generated} card(s) in {OUT_DIR.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
