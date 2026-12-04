#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

echo "deploying..."
rsync -avz --chmod=755 --chown=lighthouse:lighthouse \
  "${ROOT}/site/" "ubuntu@sogetsu.online:~/cdn/"
