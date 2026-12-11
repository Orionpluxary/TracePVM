# =============================================================================
# FILE PURPOSE:
# SDK packaging script for TracePVM. It archives the compiled runtime from
# /opt/trace-pvm into a compressed tarball (dist/trace-pvm-sdk.tar.gz) suitable
# for offline installation or redistribution across machines.
#
# 👋 MODIFIED / ADDED LINES:
#   Lines 17-23 (Validates compiled /opt/trace-pvm tree and creates dist/ directory)
#   Lines 24-34 (Packages runtime tree into compressed SDK archive dist/trace-pvm-sdk.tar.gz)
#
# How to run: bash scripts/package_sdk.sh
# =============================================================================

#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
DIST_DIR="${ROOT_DIR}/dist"
OUTPUT_TARBALL="${DIST_DIR}/trace-pvm-sdk.tar.gz"

if [ ! -d "/opt/trace-pvm" ]; then
    echo "Error: /opt/trace-pvm does not exist. Run 'bash scripts/build_trace_pvm.sh' first." >&2
    exit 1
fi

mkdir -p "${DIST_DIR}"

echo "=========================================================="
echo "Packaging /opt/trace-pvm into SDK tarball..."
echo "=========================================================="

cd /opt
sudo tar -czf "${OUTPUT_TARBALL}" trace-pvm
sudo chmod 644 "${OUTPUT_TARBALL}"

echo "[✔] Packaged SDK tarball: ${OUTPUT_TARBALL}"
ls -lh "${OUTPUT_TARBALL}"
echo "=========================================================="
