# =============================================================================
# FILE PURPOSE:
# Central entry point and architectural codebase map for Flavor #3: "TracePVM".
# It provides a comprehensive map of every source, script, test, and example file
# across the project, followed by an interactive quick-start demonstration of the
# PVM-level bytecode and call tracer.
#
# 👋 MODIFIED / ADDED LINES:
#   Lines 12-41 (Directory & Architecture Map)
#   Lines 45-99 (Quick-start demo exercising sys.set_pvm_trace & sys.get_pvm_trace_stats)
#
# How to run:
#   Using TracePVM runtime:  /usr/local/bin/trace-python src/main.py
#   Using standard python:    python3 src/main.py
# =============================================================================

"""
================================================================================
TRACEPVM: COMPLETE DIRECTORY & ARCHITECTURAL CODEBASE MAP
================================================================================

├── src/                                  # Core engine, patches, and C headers
│   ├── main.py                           # [This File] Codebase map & quick-start demo
│   ├── ceval_tracer.c                    # C implementation of PVM tracer & re-entrancy guards
│   ├── pycore_trace_pvm.h                # C header for internal structs, externs & sys hooks
│   └── trace_pvm_patch.py                # Automated patch engine for upstream CPython trees
│
├── scripts/                              # Build, packaging, and setup scripts
│   ├── build_trace_pvm.sh                # End-to-end configure, make -j, and install script
│   ├── install.sh                        # Unpacks SDK archive & establishes /usr/local/bin symlink
│   ├── package_sdk.sh                    # Packages /opt/trace-pvm into redistributable tar.gz
│   └── apply_patch.sh                    # Shell wrapper invoking the source tree patcher
│
├── tests/                                # Automated test suite for CI and validation
│   └── test_pvm_tracer.py                # Unit & integration tests for all sys tracer hooks
│
├── examples/                             # Practical runnable demonstrations
│   ├── demo_basic_trace.py               # Basic arithmetic & opcode inspection demo
│   ├── demo_call_hierarchy.py            # Deep recursion & frame call depth demo
│   └── demo_loop_capping.py              # Max event cap demo preventing stderr flooding
│
├── README.md                             # Comprehensive project documentation & architecture
├── COMPARISON.md                         # Line-by-line original vs. modified code comparison
└── .gitignore                            # Standard git exclusions (artifacts, tarballs, venv)
================================================================================
"""

import sys

def fibonacci(n):
    """Calculates n-th Fibonacci number recursively."""
    if n <= 0:
        return 0
    elif n == 1:
        return 1
    return fibonacci(n - 1) + fibonacci(n - 2)

def main():
    print("=" * 70)
    print(" TracePVM: In-PVM Bytecode & Call Tracer Quick-Start Demo")
    print("=" * 70)
    print(f"Python Executable : {sys.executable}")
    print(f"Python Version    : {sys.version}")

    # 👋 [MODIFIED / CUSTOM CODE START] - Check if running under TracePVM runtime
    has_trace_pvm = hasattr(sys, "set_pvm_trace")
    if not has_trace_pvm:
        print("\n[!] NOTICE: Running under standard CPython without PVM tracer hooks.")
        print("    sys.set_pvm_trace() is not available in standard Python.")
        print("    To run with full PVM tracing, execute with TracePVM:")
        print("    --> /usr/local/bin/trace-python src/main.py\n")
        val = fibonacci(6)
        print(f"Calculated fibonacci(6) = {val} (untraced)")
        return

    print("\n[+] TracePVM detected! sys hooks are available.")
    print(f"Initial trace status : {sys.get_pvm_trace()}")
    print(f"Initial trace stats  : {sys.get_pvm_trace_stats()}")

    print("\n[+] Enabling tracing with a cap of 35 events...")
    sys.set_pvm_trace_max(35)
    print(f"Trace max events set to: {sys.get_pvm_trace_max()}")
    print("--- BEGIN STDERR TRACE STREAM ---", flush=True)

    # Enable tracing
    sys.set_pvm_trace(True)

    # Run recursive calculation
    fib_res = fibonacci(4)

    # Disable tracing
    sys.set_pvm_trace(False)

    print("--- END STDERR TRACE STREAM ---", flush=True)
    print(f"\nResult: fibonacci(4) = {fib_res}")
    stats = sys.get_pvm_trace_stats()
    print("Final Trace Statistics:")
    for k, v in stats.items():
        print(f"  - {k:<10}: {v}")

    print("\n[✔] TracePVM demo completed successfully.")

if __name__ == "__main__":
    main()
