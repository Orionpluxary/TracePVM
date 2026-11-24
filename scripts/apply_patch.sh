# =============================================================================
# FILE PURPOSE:
# Shell script wrapper to apply the TracePVM patch to a target CPython directory.
# It invokes src/trace_pvm_patch.py with the provided directory path.
#
# 👋 MODIFIED / ADDED LINES:
#   Lines 13-16 (Resolves target directory and executes Python patch engine)
#
# How to run: bash scripts/apply_patch.sh [path-to-cpython-src]
# =============================================================================

#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
TARGET_DIR="${1:-${HOME}/pvm-tracer/cpython-src}"

echo "Applying TracePVM patches to target: ${TARGET_DIR}"
python3 "${ROOT_DIR}/src/trace_pvm_patch.py" "${TARGET_DIR}"
