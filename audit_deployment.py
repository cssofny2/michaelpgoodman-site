import os
import sys
from typing import List, Tuple
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

PRODUCTION_URL = "https://michaelpgoodman.com"

# The workflow exports AUDIT_TARGET (a preview URL on deployment_status, or the
# manual input). Fall back to production when run by hand.
def audit_base_url(value: str) -> str:
    """Accept only this site's production and Cloudflare Pages deployment URLs."""
    parsed = urlparse(value.strip())
    hostname = (parsed.hostname or "").lower()
    allowed_hosts = {
        "michaelpgoodman.com",
        "www.michaelpgoodman.com",
        "michaelpgoodman-site.pages.dev",
    }

    try:
        has_port = parsed.port is not None
    except ValueError:
        has_port = True

    if (
        parsed.scheme != "https"
        or (
            hostname not in allowed_hosts
            and not hostname.endswith(".michaelpgoodman-site.pages.dev")
        )
        or parsed.username is not None
        or parsed.password is not None
        or has_port
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "AUDIT_TARGET must be an HTTPS URL on michaelpgoodman.com, "
            "www.michaelpgoodman.com, or a michaelpgoodman-site.pages.dev deployment."
        )

    return value.strip().rstrip("/")


BASE_URL = audit_base_url(os.environ.get("AUDIT_TARGET", "") or PRODUCTION_URL)
IS_PRODUCTION = urlparse(BASE_URL).hostname in {
    "michaelpgoodman.com",
    "www.michaelpgoodman.com",
}

# Redirect rules mirrored from /_redirects: (source path, expected target path).
REDIRECT_TESTS: List[Tuple[str, str]] = [
    ("/projects/sphere-desci-ai-infrastructure", "/case-study/"),
    ("/projects/sphere-desci-ai-infrastructure/", "/case-study/"),
    ("/ai-masterclasss/", "/ai-masterclass/"),
    ("/puravr", "/pura/"),
    ("/puravr/", "/pura/"),
    ("/pura-vr", "/pura/"),
    ("/pura-vr/", "/pura/"),
    ("/agentatlas", "/agent-atlas/"),
    ("/agentatlas/", "/agent-atlas/"),
    ("/ai-agents", "/agent-atlas/"),
    ("/ai-agents/", "/agent-atlas/"),
]

# The www -> apex redirect lives at the Cloudflare zone level, so it only
# applies to the production domain (not *.pages.dev preview URLs).
ABSOLUTE_REDIRECT_TESTS: List[Tuple[str, str]] = (
    [("https://www.michaelpgoodman.com/", "https://michaelpgoodman.com/")]
    if IS_PRODUCTION
    else []
)

TARGET_PAGES = [
    "/",
    "/pura/",
    "/pura/about/",
    "/agent-atlas/",
    "/projects/",
    "/about/",
    "/services/",
    "/blog/",
    "/blog/ai-agent-comparison-and-custom-agent-builder/",
    "/blog/ai-transformation-advisor-vs-fractional-cto/",
    "/ai-masterclass/",
]

# header -> acceptable values (substring match, case-insensitive).
# X-Frame-Options is SAMEORIGIN in /_headers (paired with CSP frame-ancestors 'self').
EXPECTED_HEADERS = {
    "x-content-type-options": ["nosniff"],
    "x-frame-options": ["sameorigin", "deny"],
    "referrer-policy": ["strict-origin-when-cross-origin"],
}


def _same_url(a: str, b: str) -> bool:
    return a.rstrip("/") == b.rstrip("/")


def test_redirects(tests: List[Tuple[str, str]]) -> bool:
    """Validates 301/302/307/308 redirect rules and their target URLs."""
    print("\n--- 1. TESTING REDIRECTS & CANONICAL MAPPINGS ---")
    all_passed = True

    for source, expected_target in tests:
        try:
            response = requests.get(source, allow_redirects=False, timeout=10)
            status = response.status_code

            if status in (301, 302, 307, 308):
                location = urljoin(source, response.headers.get("Location", ""))
                if _same_url(location, expected_target):
                    print(f"  [PASS] {status} {source} --> {location}")
                else:
                    print(f"  [FAIL] {source}\n         Expected: {expected_target}\n         Got:      {location}")
                    all_passed = False
            else:
                print(f"  [FAIL] {source} returned HTTP {status} (Expected 301/302 Redirect)")
                all_passed = False
        except requests.RequestException as e:
            print(f"  [ERROR] Failed to query {source}: {e}")
            all_passed = False

    return all_passed


def test_headers(url: str, response: requests.Response) -> bool:
    """Checks for essential security headers and reports Cloudflare cache status."""
    passed = True
    for header, allowed in EXPECTED_HEADERS.items():
        val = response.headers.get(header)
        if not val or not any(a in val.lower() for a in allowed):
            print(f"    [FAIL Header] Missing or invalid {header}: '{val}' (Expected one of: {allowed})")
            passed = False

    cf_cache = response.headers.get("cf-cache-status", "N/A")
    print(f"    [INFO] Cloudflare Cache Status: {cf_cache}")
    return passed


def audit_og_assets(url: str, html_content: str) -> bool:
    """Parses HTML, verifies OG tags, and queries the target OG image asset."""
    soup = BeautifulSoup(html_content, "html.parser")
    passed = True

    required_tags = {
        "og:title": soup.find("meta", property="og:title"),
        "og:description": soup.find("meta", property="og:description"),
        "og:image": soup.find("meta", property="og:image"),
        "og:url": soup.find("meta", property="og:url"),
        "twitter:card": soup.find("meta", attrs={"name": "twitter:card"}),
    }

    for tag_name, element in required_tags.items():
        if not element or not element.get("content"):
            print(f"    [FAIL OG] Missing required meta tag: <meta property='{tag_name}'>")
            passed = False

    og_image_tag = required_tags.get("og:image")
    if og_image_tag and og_image_tag.get("content"):
        img_url = og_image_tag["content"]
        full_img_url = urljoin(url, img_url)

        # og:image URLs are absolute production URLs. On a preview deployment the
        # asset may not be live on production yet, so test it on the audited host.
        if not IS_PRODUCTION:
            parsed = urlparse(full_img_url)
            if parsed.netloc == urlparse(PRODUCTION_URL).netloc:
                full_img_url = urljoin(BASE_URL + "/", parsed.path.lstrip("/"))

        try:
            img_res = requests.head(full_img_url, allow_redirects=True, timeout=10)
            if img_res.status_code == 200:
                cache_control = img_res.headers.get("Cache-Control", "")
                if "immutable" in cache_control or "max-age" in cache_control:
                    print(f"    [PASS OG Image] {full_img_url} (HTTP 200, Caching: {cache_control})")
                else:
                    print(f"    [WARN OG Image] {full_img_url} returned 200 but lacks Cache-Control max-age/immutable.")
            else:
                print(f"    [FAIL OG Image] Asset {full_img_url} returned HTTP {img_res.status_code}")
                passed = False
        except requests.RequestException as e:
            print(f"    [ERROR OG Image] Unable to fetch {full_img_url}: {e}")
            passed = False

    return passed


def run_post_deployment_audit():
    """Executes full post-deployment test suite."""
    print("=========================================================================")
    print(f" STARTING POST-DEPLOYMENT AUDIT FOR: {BASE_URL}")
    print("=========================================================================")

    redirect_cases = [(urljoin(BASE_URL + "/", s.lstrip("/")), urljoin(BASE_URL + "/", t.lstrip("/")))
                      for s, t in REDIRECT_TESTS] + ABSOLUTE_REDIRECT_TESTS
    redirects_ok = test_redirects(redirect_cases)

    print("\n--- 2. TESTING LIVE PAGES, HEADERS, & OPEN GRAPH ASSETS ---")
    pages_ok = True

    for relative_path in TARGET_PAGES:
        target_url = urljoin(BASE_URL + "/", relative_path.lstrip("/"))
        print(f"\nAuditing Page: {target_url}")

        try:
            res = requests.get(target_url, timeout=10)
            if res.status_code == 200:
                headers_ok = test_headers(target_url, res)
                og_ok = audit_og_assets(target_url, res.text)

                if not (headers_ok and og_ok):
                    pages_ok = False
            else:
                print(f"  [FAIL Page] Page returned HTTP {res.status_code}")
                pages_ok = False

        except requests.RequestException as e:
            print(f"  [ERROR Page] Request failed for {target_url}: {e}")
            pages_ok = False

    print("\n=========================================================================")
    if redirects_ok and pages_ok:
        print(" SUCCESS: ALL POST-DEPLOYMENT AUDIT CHECKS PASSED.")
        print("=========================================================================")
        sys.exit(0)
    else:
        print(" FAILURE: ONE OR MORE POST-DEPLOYMENT AUDIT CHECKS FAILED.")
        print("=========================================================================")
        sys.exit(1)


if __name__ == "__main__":
    run_post_deployment_audit()
