# =============================================================================
# FILE PURPOSE:
# Demonstration of basic opcode tracing in TracePVM. It shows how arithmetic
# operations and local variable assignments emit line-by-line opcode names
# and line numbers to stderr without modifying application logic.
#
# 👋 MODIFIED / ADDED LINES:
#   Lines 8-28  (Dual run steps: standard python vs. TracePVM comparison)
#   Lines 38-42 (Target arithmetic function 'calculate')
#   Lines 45-65 (Demonstration entry point toggling sys.set_pvm_trace)
#
# DUAL RUN STEPS:
# -----------------------------------------------------------------------------
# 🔴 1. RUNNING WITH REGULAR/UNMODIFIED PYTHON (STANDARD CPYTHON):
# Command:
#   python3 examples/demo_basic_trace.py
# Expected Failure / Error Output:
#   Traceback (most recent call last):
#     File "examples/demo_basic_trace.py", line 42, in <module>
#       sys.set_pvm_trace(True)
#   AttributeError: module 'sys' has no attribute 'set_pvm_trace'
# Why it fails:
#   Standard CPython does not contain the in-PVM opcode dispatcher hooks
#   nor does it expose 'set_pvm_trace' on the 'sys' module.
#
# 🟢 2. RUNNING WITH UPGRADED RUNTIME (TRACEPVM):
# Command:
#   /usr/local/bin/trace-python examples/demo_basic_trace.py
# Expected Successful Output:
#   === TracePVM Basic Opcode Tracing Demo ===
#   [PVM-TRACE] [depth:1] calculate:51 | RESUME
#   [PVM-TRACE] [depth:1] calculate:52 | LOAD_FAST_BORROW
#   [PVM-TRACE] [depth:1] calculate:52 | LOAD_FAST_BORROW
#   [PVM-TRACE] [depth:1] calculate:52 | BINARY_OP
#   [PVM-TRACE] [depth:1] calculate:52 | STORE_FAST
#   [PVM-TRACE] [depth:1] calculate:53 | LOAD_FAST_BORROW
#   [PVM-TRACE] [depth:1] calculate:53 | RETURN_VALUE
#   Result: 77
#   Stats: {'events': 7, 'opcodes': 7, 'calls': 0, 'returns': 0}
# =============================================================================

import sys

def calculate(x, y):
    temp = x * y + 7
    return temp

def main():
    print("=== TracePVM Basic Opcode Tracing Demo ===")

    if not hasattr(sys, "set_pvm_trace"):
        print("ERROR: sys.set_pvm_trace is not available on this Python runtime.")
        print("Run this script with: /usr/local/bin/trace-python examples/demo_basic_trace.py")
        sys.set_pvm_trace(True)  # Intentional error trigger for standard python

    # Enable tracing
    sys.set_pvm_trace(True)

    # Execute computation
    result = calculate(10, 7)

    # Disable tracing
    sys.set_pvm_trace(False)

    print(f"Result: {result}")
    stats = sys.get_pvm_trace_stats()
    print(f"Stats: {stats}")

if __name__ == "__main__":
    main()
