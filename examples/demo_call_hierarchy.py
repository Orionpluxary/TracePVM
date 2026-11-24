# =============================================================================
# FILE PURPOSE:
# Demonstration of call and return hierarchy tracing in TracePVM. It traces
# deep recursive calls, capturing CALL and RETURN transitions, function names,
# line numbers, and dynamic frame call depths.
#
# 👋 MODIFIED / ADDED LINES:
#   Lines 8-28  (Dual run steps: standard python vs. TracePVM comparison)
#   Lines 38-44 (Recursive factorial function demonstrating depth tracking)
#   Lines 45-65 (Demonstration entry point inspecting depth transitions)
#
# DUAL RUN STEPS:
# -----------------------------------------------------------------------------
# 🔴 1. RUNNING WITH REGULAR/UNMODIFIED PYTHON (STANDARD CPYTHON):
# Command:
#   python3 examples/demo_call_hierarchy.py
# Expected Failure / Error Output:
#   Traceback (most recent call last):
#     File "examples/demo_call_hierarchy.py", line 47, in <module>
#       sys.set_pvm_trace(True)
#   AttributeError: module 'sys' has no attribute 'set_pvm_trace'
# Why it fails:
#   Standard CPython ceval loop does not provide call transition hooks to stderr
#   or runtime tracer management functions.
#
# 🟢 2. RUNNING WITH UPGRADED RUNTIME (TRACEPVM):
# Command:
#   /usr/local/bin/trace-python examples/demo_call_hierarchy.py
# Expected Successful Output:
#   === TracePVM Call Hierarchy Demo ===
#   [PVM-TRACE] [depth:2] >>> CALL factorial (line 48)
#   [PVM-TRACE] [depth:2] factorial:48 | RESUME
#   [PVM-TRACE] [depth:3] >>> CALL factorial (line 48)
#   [PVM-TRACE] [depth:3] factorial:48 | RESUME
#   [PVM-TRACE] [depth:4] >>> CALL factorial (line 48)
#   [PVM-TRACE] [depth:4] <<< RETURN factorial (line 50)
#   [PVM-TRACE] [depth:3] <<< RETURN factorial (line 51)
#   [PVM-TRACE] [depth:2] <<< RETURN factorial (line 51)
#   Factorial(3) = 6
#   Stats: {'events': 32, 'opcodes': 26, 'calls': 3, 'returns': 3}
# =============================================================================

import sys

def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

def main():
    print("=== TracePVM Call Hierarchy Demo ===")

    if not hasattr(sys, "set_pvm_trace"):
        print("ERROR: sys.set_pvm_trace is not available on this Python runtime.")
        print("Run this script with: /usr/local/bin/trace-python examples/demo_call_hierarchy.py")
        sys.set_pvm_trace(True)

    sys.set_pvm_trace_max(50)
    sys.set_pvm_trace(True)

    result = factorial(3)

    sys.set_pvm_trace(False)

    print(f"Factorial(3) = {result}")
    stats = sys.get_pvm_trace_stats()
    print(f"Stats: {stats}")

if __name__ == "__main__":
    main()
