# =============================================================================
# FILE PURPOSE:
# End-to-end build automation script for TracePVM. It verifies the toolchain,
# fetches or updates CPython source, applies the TracePVM patches, configures
# for /opt/trace-pvm, compiles in parallel, and installs via sudo make altinstall.
#
# 👋 MODIFIED / ADDED LINES:
#   Lines 21-35 (Verifies build toolchain dependencies: gcc, make, git, etc.)
#   Lines 36-44 (Clones/updates CPython shallow tree at ~/pvm-tracer/cpython-src)
#   Lines 45-52 (Applies TracePVM patch via src/trace_pvm_patch.py)
#   Lines 53-63 (Runs ./configure --prefix=/opt/trace-pvm and parallel make compilation)
#
# How to run: bash scripts/build_trace_pvm.sh
# =============================================================================

#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd -P)"
BUILD_DIR="${HOME}/pvm-tracer"
SRC_DIR="${BUILD_DIR}/cpython-src"

echo "=========================================================="
echo " TracePVM End-to-End Build Automation"
echo "=========================================================="

# 1. Environment & toolchain check
echo "[1/5] Verifying toolchain dependencies..."
for cmd in git gcc make tar python3; do
    if ! command -v "${cmd}" >/dev/null 2>&1; then
        echo "Error: Required command '${cmd}' is missing." >&2
        exit 1
    fi
done

# 2. Workspace preparation
echo "[2/5] Setting up isolated build directory at ${BUILD_DIR}..."
mkdir -p "${BUILD_DIR}"
cd "${BUILD_DIR}"

if [ ! -d "${SRC_DIR}" ]; then
    echo "Cloning shallow CPython checkout..."
    git clone --depth 1 --branch v3.16.0a2 https://github.com/python/cpython.git cpython-src
fi

# 3. Apply TracePVM patches
echo "[3/5] Applying TracePVM engine patches..."
python3 "${ROOT_DIR}/src/trace_pvm_patch.py" "${SRC_DIR}"

# 4. Configure CPython
echo "[4/5] Configuring CPython build (--prefix=/opt/trace-pvm)..."
cd "${SRC_DIR}"
if [ ! -f Makefile ]; then
    ./configure --prefix=/opt/trace-pvm --disable-test-modules
fi

# 5. Compile and install
CORES=$(nproc 2>/dev/null || echo 4)
echo "[5/5] Compiling with ${CORES} workers and installing to /opt/trace-pvm..."
make -j"${CORES}"
sudo make altinstall ENSUREPIP=upgrade

# Update global symlink dynamically for whichever 3.x minor version was built
PYTHON_BIN="$(find /opt/trace-pvm/bin -maxdepth 1 -name 'python3.*' -executable ! -name '*-config' | sort -V | tail -n 1)"
if [ -z "${PYTHON_BIN}" ]; then
    PYTHON_BIN="/opt/trace-pvm/bin/python3"
fi
sudo ln -sf "${PYTHON_BIN}" /usr/local/bin/trace-python

echo "=========================================================="
echo "[✔] Build and installation completed successfully!"
/usr/local/bin/trace-python --version
echo "=========================================================="
