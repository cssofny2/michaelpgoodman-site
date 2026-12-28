#!/usr/bin/env python3
"""Generate assets/michael-p-goodman-resume.pdf from the text below.

Stdlib only, deterministic, and ASCII-only output (uncompressed content
streams, WinAnsi text with octal escapes) so the PDF can be reviewed and
pushed as text. Keep this content in sync with resume/index.html.

Canonical facts (do not regress):
- Title is exactly "Fractional CTO & AI Systems Architect".
- Public phone only: 585-748-0966. Never add a private number.
- President, Computer Service Specialists of New York, LLC, 2014-present.
- Founder, SPHERE Research, LLC.
- Agent Board retired Dec 17, 2026 (archived), never "active".
- Fields Of Green: website-creator credit only, no affiliation claim.

Usage:
    python3 scripts/build_resume_pdf.py           # write the PDF
    python3 scripts/build_resume_pdf.py --check   # fail if PDF is stale
"""
from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "michael-p-goodman-resume.pdf"

# Fixed for deterministic bytes; bump when the resume content changes.
PDF_DATE = "D:20261220133537-05'00'"
TITLE = "Michael P. Goodman - Resume"
AUTHOR = "Michael P. Goodman"
SUBJECT = "Fractional CTO & AI Systems Architect - Rochester, NY"
KEYWORDS = "Fractional CTO, AI Systems Architect, Rochester NY, SPHERE Research"

# (style, text). Styles: name, title, contact, h2, h3, body, bullet, gap
CONTENT: list[tuple[str, str]] = [
    ("name", "Michael P. Goodman"),
    ("title", "Fractional CTO & AI Systems Architect"),
    ("contact", "Rochester, NY \u00b7 Remote-first \u00b7 michael@michaelpgoodman.com \u00b7 "
                "585-748-0966 \u00b7 michaelpgoodman.com \u00b7 linkedin.com/in/michaelpgoodman-ny \u00b7 github.com/cssofny2"),
    ("h2", "PROFILE"),
    ("body", "Technology architect, systems problem-solver, and entrepreneur with 28+ years in IT "
             "and 20+ years in business, turning ambiguous technical problems into resilient, "
             "functioning systems. Work spans infrastructure engineering, software automation, "
             "artificial intelligence, and hands-on operational recovery. President of Computer "
             "Service Specialists of New York, LLC in Rochester since 2014 (2014-present), and "
             "founder of SPHERE Research, LLC. Particularly interested in remote senior roles and "
             "fractional engagements involving infrastructure architecture, AI deployment, "
             "automation, security-minded systems design, and technical troubleshooting."),
    ("h2", "CORE TECHNICAL STACK"),
    ("bullet", "Frontend & 3D: React, TypeScript, HTML5/CSS3, Tailwind CSS, Three.js, WebGL, "
               "HTML5 Canvas, D3.js, Leaflet.js, Web Audio API / Tone.js"),
    ("bullet", "Backend & Data: Python, FastAPI, PostgreSQL 16 (pgvector), NATS JetStream, "
               "LiveKit, REST/RSS Pipelines, LocalStorage/JSON/CSV"),
    ("bullet", "AI & Compute: Multi-Agent Orchestration (LangGraph), RAG Pipelines, Gemini API, "
               "Claude, Ollama, SGLang, RunPod NVIDIA B200 Burst Compute, MCTS"),
    ("bullet", "Cloud & Ops: Cloudflare Pages & DNS, GitHub Actions/Webhooks, Vercel, "
               "Microsoft 365 Admin (MX/SPF/DKIM/DMARC), Windows 11 Pro (OpenSSH), Ubuntu Linux"),
    ("bullet", "SEO & Standards: Programmatic SEO, Schema.org JSON-LD Knowledge Graphs, "
               "EXIF/IPTC Metadata Automation, WCAG 2.2 AA/AAA Accessibility, Lighthouse performance auditing"),
    ("h2", "SELECTED PROJECTS \u2014 FEATURED"),
    ("h3", "S.P.H.E.R.E. Control Room \u2014 Live, v2.1.0 \u2014 React, TypeScript, Three.js, "
           "Vite \u00b7 lab.spheredesci.org"),
    ("body", "Interactive 3D metrology simulator modeling the planned SPHERE Research, LLC twin-platform "
             "acoustic-resonance experiment around a thin hollow copper sphere (101.6 mm OD, "
             "1.5875 mm wall; ~21 kHz estimated breathing mode), with 3D SLDV and Keysight "
             "E5080B VNA instrumentation, Protocol LOC-1 controls, and telemetry overlays. "
             "Planned apparatus; no experimental results claimed."),
    ("h3", "4-Workstation LAN Agent Board of Directors \u2014 Retired Dec 17, 2026, archived "
           "\u2014 LangGraph, PostgreSQL pgvector, NATS JetStream, LiveKit, RunPod NVIDIA B200"),
    ("body", "Retired and archived Dec 17, 2026. Former distributed multi-agent control plane "
             "across a 4-workstation LAN: Manager service on Ubuntu with LangGraph, PostgreSQL "
             "with pgvector, NATS JetStream messaging, LiveKit real-time voice/media, and a "
             "RunPod NVIDIA B200 burst gate; tiered hybrid compute routing (local, subscription "
             "cloud, burst GPU)."),
    ("h3", "NeuroBridge for PURA (PURAVR) \u2014 Live, v1.1.0 \u2014 OpenBCI, BrainFlow, LSL, "
           "Unity VR/AR, WCAG 2.2 AAA \u00b7 michaelpgoodman.com/pura"),
    ("body", "Public education, clinical hub, and capital-raising platform for an OpenBCI, VR/AR, "
             "and AI assistive system for PURA syndrome. WCAG 2.2 AA/AAA seizure-safe controls, "
             "5 WebXR prototypes, hero video self-hosted under 25 MB."),
    ("h3", "Fields Of Green Website & AI Property Quote Engine \u2014 Live, v1.0.0 \u2014 "
           "FastAPI, JavaScript, Geocoding, Local SEO \u00b7 fieldsofgreenrochester.com"),
    ("body", "Website-creator credit only (no ownership or affiliation): created the website for "
             "Fields Of Green, a Rochester, NY landscaping company, including an instant "
             "AI-powered property quote calculator with verified address geocoding, parcel data "
             "lookup, server-side pricing, and local SEO for regional lead generation."),
    ("h2", "MORE SELECTED WORK"),
    ("bullet", "AI Model Compass (v3.0.0, Prototype) \u2014 300-model AI directory and workflow "
               "architect across 10 categories, with task-to-model matching and JSON/CSV "
               "import/export."),
    ("bullet", "Stack & Hardware Configurator (v2.0.0, Prototype) \u2014 Enterprise control "
               "interface for a FastAPI, PostgreSQL 16, and RunPod NVIDIA B200 SGLang backend, "
               "with a DAG planner and B200 telemetry."),
    ("bullet", "Agent Stack Builder (v2.0.0, Prototype) \u2014 Workbench for designing and "
               "auditing multi-tool AI stacks, with an MCP schema builder and subscription ROI "
               "optimizer."),
    ("bullet", "CERN Digital Twin Simulator (v1.2.0, Prototype) \u2014 3D digital twin of CERN "
               "accelerator and detector operations: state-machine transitions, collision "
               "visualization, IT/OT network modeling."),
    ("bullet", "3D Quantum Sandbox (v3.0.0, Prototype) \u2014 3D quantum physics workbench with "
               "multi-scale zoom (10^-35 m to 10^15 m), QCD confinement, and Bell tests."),
    ("bullet", "SPHERE Research, LLC Infrastructure (Live) \u2014 Microsoft 365 mail flow "
               "(MX/SPF/DKIM/DMARC), Cloudflare DNS, and GitHub-to-Zenodo/ORCID DOI-backed "
               "open-science publishing."),
    ("bullet", "Panton Bros, LLC Digital Platform (Live, v1.0.0) \u2014 Custom commercial "
               "website, visual identity, and local SEO for a Rochester, NY business. "
               "pantonbro.com"),
    ("bullet", "911 & Police Scanner Dispatch Hub (v1.0.0, Prototype) \u2014 Real-time civic "
               "monitoring dashboard: live Monroe County 911 RSS feeds, Leaflet.js mapping, "
               "Web Audio scanning."),
    ("h2", "AVAILABILITY"),
    ("body", "W-2 Senior / Principal Architecture roles \u00b7 1099 / Corp-to-Corp subcontracting "
             "\u00b7 Fixed-scope rapid prototyping (1\u20132 week MVPs). Rochester, NY \u2014 "
             "remote / hybrid."),
    ("h2", "CREDENTIALS & OPEN SCIENCE"),
    ("body", "MCSE+I \u00b7 ITIL \u00b7 A+ \u00b7 Network+ \u00b7 Windows Server \u00b7 Ubuntu "
             "\u00b7 Docker \u00b7 Python \u00b7 ORCID 0009-0008-3796-5857 \u00b7 OSF "
             "osf.io/5b6mj \u00b7 SPHERE Research, LLC \u2014 spheredesci.org"),
    ("body", "Full portfolio (26 projects): michaelpgoodman.com/portfolio/"),
]

# style -> (font, size, leading, space_before, wrap_width_chars)
STYLES = {
    "name": ("F2", 22, 26, 0, 60),
    "title": ("F2", 13, 17, 2, 80),
    "contact": ("F1", 9.5, 13, 2, 104),
    "h2": ("F2", 11.5, 15, 14, 90),
    "h3": ("F2", 10, 13, 9, 98),
    "body": ("F1", 9.5, 13, 2, 104),
    "bullet": ("F1", 9.5, 13, 3, 100),
}
PAGE_W, PAGE_H, MARGIN = 612, 792, 54


def pdf_escape(text: str) -> str:
    """Encode text as an ASCII-only PDF literal string body (WinAnsi)."""
    out = []
    for ch in text:
        code = ord(ch)
        if ch in "()\\":
            out.append("\\" + ch)
        elif 32 <= code < 127:
            out.append(ch)
        else:
            # WinAnsi byte for the few non-ASCII chars used above.
            winansi = {"\u00b7": 0xB7, "\u2014": 0x97, "\u2013": 0x96}.get(ch)
            if winansi is None:
                raise ValueError(f"no WinAnsi mapping for U+{code:04X}")
            out.append(f"\\{winansi:03o}")
    return "".join(out)


def layout() -> list[list[str]]:
    """Return per-page lists of PDF content-stream lines."""
    pages: list[list[str]] = [[]]
    y = PAGE_H - MARGIN
    for style, text in CONTENT:
        font, size, leading, space_before, width = STYLES[style]
        indent = 12 if style == "bullet" else 0
        wrapped = textwrap.wrap(text, width=width) or [""]
        y -= space_before
        for i, line in enumerate(wrapped):
            if y < MARGIN:
                pages.append([])
                y = PAGE_H - MARGIN
            prefix = "- " if (style == "bullet" and i == 0) else ("  " if style == "bullet" else "")
            x = MARGIN + indent
            pages[-1].append(
                f"BT /{font} {size} Tf {x} {y:.0f} Td ({pdf_escape(prefix + line)}) Tj ET"
            )
            y -= leading
    return pages


def build_pdf() -> bytes:
    pages = layout()
    objects: list[bytes] = []

    def add(body: str) -> int:
        objects.append(body.encode("ascii"))
        return len(objects)  # 1-based object number

    # Reserve: 1 catalog, 2 pages, 3 font F1, 4 font F2, then page/content pairs, last info.
    page_ids = [5 + 2 * i for i in range(len(pages))]
    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    add("<< /Type /Catalog /Pages 2 0 R >>")
    add(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>")
    add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    for i, lines in enumerate(pages):
        stream = "\n".join(lines)
        add(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
            f"/Contents {page_ids[i] + 1} 0 R >>"
        )
        add(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    info_id = add(
        f"<< /Title ({pdf_escape(TITLE)}) /Author ({pdf_escape(AUTHOR)}) "
        f"/Subject ({pdf_escape(SUBJECT)}) /Keywords ({pdf_escape(KEYWORDS)}) "
        f"/Creator (scripts/build_resume_pdf.py) /Producer (scripts/build_resume_pdf.py) "
        f"/CreationDate ({PDF_DATE}) /ModDate ({PDF_DATE}) >>"
    )

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for num, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{num} 0 obj\n".encode("ascii") + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode("ascii")
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode("ascii")
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info {info_id} 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode("ascii")
    assert all(b < 128 for b in out), "PDF must stay ASCII-only"
    return bytes(out)


def validate(pdf: bytes) -> list[str]:
    text = pdf.decode("ascii")
    errors = []
    for required in ("Fractional CTO & AI Systems Architect", "585-748-0966",
                     "2014-present", "founder of SPHERE Research, LLC",
                     "Retired Dec 17, 2026", "Website-creator credit only"):
        if required not in text:
            errors.append(f"missing required text: {required!r}")
    for forbidden in ("2014 to 2024", "Active Infrastructure",
                      "Infrastructure, AI Systems & Automation Architect",
                      ">230 kHz", "150 mm OFHC"):
        if forbidden in text:
            errors.append(f"forbidden stale text present: {forbidden!r}")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="fail if the committed PDF differs from a fresh build")
    args = ap.parse_args()
    pdf = build_pdf()
    errors = validate(pdf)
    if errors:
        for error in errors:
            print(f"error: {error}", file=sys.stderr)
        return 1
    if args.check:
        if not OUT.exists() or OUT.read_bytes() != pdf:
            print(f"error: {OUT} is stale; run scripts/build_resume_pdf.py", file=sys.stderr)
            return 1
        print("Resume PDF is up to date.")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(pdf)
    print(f"Wrote {OUT} ({len(pdf)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
