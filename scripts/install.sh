# =============================================================================
# FILE PURPOSE:
# System installation script for TracePVM. It extracts the packaged SDK tarball
# into /opt/trace-pvm and sets up the global executable symlink at
# /usr/local/bin/trace-python so any shell on the machine can use it immediately.
#
# 👋 MODIFIED / ADDED LINES:
#   Lines 15-28 (SDK tarball locator checking dist/ and local directories)
#   Lines 29-45 (Safe extraction to /opt/trace-pvm with permission handling)
#   Lines 46-51 (Global symlink creation at /usr/local/bin/trace-python)
#
# How to run: bash scripts/install.sh
# =============================================================================

#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd -P)"

# Check possible tarball locations
TARBALL=""
if [ -f "${ROOT_DIR}/dist/trace-pvm-sdk.tar.gz" ]; then
    TARBALL="${ROOT_DIR}/dist/trace-pvm-sdk.tar.gz"
elif [ -f "${ROOT_DIR}/trace-pvm-sdk.tar.gz" ]; then
    TARBALL="${ROOT_DIR}/trace-pvm-sdk.tar.gz"
elif [ -f "/root/pvm-tracer/trace-pvm-sdk.tar.gz" ]; then
    TARBALL="/root/pvm-tracer/trace-pvm-sdk.tar.gz"
elif [ -f "${HOME}/pvm-tracer/trace-pvm-sdk.tar.gz" ]; then
    TARBALL="${HOME}/pvm-tracer/trace-pvm-sdk.tar.gz"
fi

if [ -z "${TARBALL}" ]; then
    echo "[-] Error: trace-pvm-sdk.tar.gz not found!" >&2
    echo "    Run 'bash scripts/build_trace_pvm.sh' or place the tarball in dist/" >&2
    exit 1
fi

echo "=========================================================="
echo "Installing TracePVM Runtime into /opt/trace-pvm"
echo "=========================================================="

echo "[1/3] Extracting ${TARBALL} to /opt/..."
sudo mkdir -p /opt
sudo tar -xzf "${TARBALL}" -C /opt

echo "[2/3] Configuring global executable symlink..."
PYTHON_BIN="$(find /opt/trace-pvm/bin -maxdepth 1 -name 'python3.*' -executable ! -name '*-config' | sort -V | tail -n 1)"
if [ -z "${PYTHON_BIN}" ]; then
    PYTHON_BIN="/opt/trace-pvm/bin/python3"
fi
sudo ln -sf "${PYTHON_BIN}" /usr/local/bin/trace-python
sudo chmod +x /usr/local/bin/trace-python

echo "[3/3] Verifying TracePVM binary..."
/usr/local/bin/trace-python --version

echo "=========================================================="
echo "[✔] TracePVM successfully installed!"
echo "    Interpreter: /usr/local/bin/trace-python"
echo "=========================================================="
