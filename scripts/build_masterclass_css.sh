#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

npx --yes tailwindcss@3.4.17 \
  --input scripts/masterclass.input.css \
  --output assets/masterclass.css \
  --config scripts/tailwind.masterclass.config.cjs \
  --minify
