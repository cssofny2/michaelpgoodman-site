#!/usr/bin/env bash
# Run all static-site checks locally (independent of GitHub Actions).
# Pass --deploy to publish directly to Cloudflare Workers Static Assets via Wrangler.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> Inlining homepage critical CSS"
node scripts/inline-critical-css.mjs

echo "==> Running static site integrity checks"
python3 scripts/check_site.py

echo "==> Verifying generated pages and Open Graph cards"
python3 scripts/build_changelog.py --check
python3 scripts/build_projects.py --check
python3 scripts/build_biography.py --check
python3 scripts/build_early_lessons.py --check
python3 scripts/generate_og_images.py --check

echo "==> All local CI checks passed."

if [[ "${1:-}" == "--deploy" ]]; then
  echo "==> Deploying directly to Cloudflare Workers Static Assets"
  npx --yes wrangler deploy
fi
