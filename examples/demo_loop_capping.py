# =============================================================================
# FILE PURPOSE:
# Demonstration of event capping in TracePVM using sys.set_pvm_trace_max().
# It illustrates how high-frequency tight loops can be traced for the first N
# events without flooding stderr or degrading runtime execution speed.
#
# 👋 MODIFIED / ADDED LINES:
#   Lines 8-28  (Dual run steps: standard python vs. TracePVM comparison)
#   Lines 38-44 (High-iteration loop function demonstrating event budgeting)
#   Lines 45-65 (Demonstration entry point setting sys.set_pvm_trace_max(20))
#
# DUAL RUN STEPS:
# -----------------------------------------------------------------------------
# 🔴 1. RUNNING WITH REGULAR/UNMODIFIED PYTHON (STANDARD CPYTHON):
# Command:
#   python3 examples/demo_loop_capping.py
# Expected Failure / Error Output:
#   Traceback (most recent call last):
#     File "examples/demo_loop_capping.py", line 47, in <module>
#       sys.set_pvm_trace_max(20)
#   AttributeError: module 'sys' has no attribute 'set_pvm_trace_max'
# Why it fails:
#   Standard CPython does not implement PVM event budgeting or tracer caps.
#
# 🟢 2. RUNNING WITH UPGRADED RUNTIME (TRACEPVM):
# Command:
#   /usr/local/bin/trace-python examples/demo_loop_capping.py
# Expected Successful Output:
#   === TracePVM Loop Capping Demo ===
#   PVM trace max set to 20
#   [PVM-TRACE] [depth:1] main:54 | LOAD_FAST_BORROW
#   [PVM-TRACE] [depth:1] main:54 | GET_ITER
#   ... (exactly 20 trace events emitted) ...
#   Loop completed with 10000 iterations!
#   Stats: {'events': 20, 'opcodes': 60004, 'calls': 0, 'returns': 0}
# =============================================================================

import sys

def main():
    print("=== TracePVM Loop Capping Demo ===")

    if not hasattr(sys, "set_pvm_trace_max"):
        print("ERROR: sys.set_pvm_trace_max is not available on this Python runtime.")
        print("Run this script with: /usr/local/bin/trace-python examples/demo_loop_capping.py")
        sys.set_pvm_trace_max(20)

    # Set maximum limit to 20 events
    sys.set_pvm_trace_max(20)
    print(f"PVM trace max set to {sys.get_pvm_trace_max()}")

    # Enable tracing
    sys.set_pvm_trace(True)

    # Execute tight loop with 10,000 iterations
    accumulator = 0
    for i in range(10000):
        accumulator += (i % 7)

    # Disable tracing
    sys.set_pvm_trace(False)

    print(f"Loop completed with 10000 iterations! Accumulator: {accumulator}")
    stats = sys.get_pvm_trace_stats()
    print(f"Stats: {stats}")
    print(f"Events emitted to stderr: {stats['events']} (capped at 20)")
    print(f"Total opcodes executed : {stats['opcodes']}")

if __name__ == "__main__":
    main()
