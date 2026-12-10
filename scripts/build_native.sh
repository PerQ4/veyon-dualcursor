#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../rust/veyon-core"
if [[ -z "${VIRTUAL_ENV:-}" ]]; then
  echo "Activate the Python virtualenv first." >&2
  exit 1
fi
maturin develop --release
echo "Rust core installed into $VIRTUAL_ENV."
