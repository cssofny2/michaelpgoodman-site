#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

npx --yes tailwindcss@3.4.17 \
  --input scripts/agent-atlas.input.css \
  --output assets/agent-atlas.css \
  --config scripts/tailwind.agent-atlas.config.cjs \
  --minify
