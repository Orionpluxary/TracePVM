# TracePVM

Opt-in in-PVM bytecode opcode and call/return tracer for CPython controlled via `sys` hooks and `PVM_TRACE` environment variables.

---

## Why It Exists

Inspecting exact CPython bytecode execution from Python code has three common gaps:
1. **`print()` debugging** requires modifying user source code.
2. **`sys.settrace()` / `pdb`** invokes Python-level trace callbacks per line/call rather than recording C-level specialized opcodes (exact overhead vs. `sys.settrace()` has not been microbenchmarked in this repo).
3. **Bytecode specialization** (e.g., `LOAD_FAST` becoming `LOAD_FAST_BORROW`) and generator resumptions are invisible without C-level instrumentation inside the evaluation loop.

`TracePVM` embeds a C tracing hook in CPython's opcode dispatch (`PRE_DISPATCH_GOTO()`) and DTrace call/return hooks, keeping user source unmodified and preserving active exceptions.

---

## Quick Start

```bash
# 1. Clone this repository
git clone https://github.com/Orionpluxary/TracePVM.git
cd TracePVM

# 2. Option A: Install pre-built WSL/Linux SDK tarball into /opt/trace-pvm -> /usr/local/bin/trace-python
bash scripts/install.sh

#    Option B: Clone pinned CPython (v3.16.0a2), patch, compile, and install from source
bash scripts/build_trace_pvm.sh
```

Commands verified in this session against `/usr/local/bin/trace-python`:

```bash
# Check runtime banner
trace-python -c "import sys; print(sys.version)"

# Trace the first 10 bytecode events via env vars without editing code
PVM_TRACE=1 PVM_TRACE_MAX=10 trace-python -c "x = 1 + 2; print('sum=', x)"

# Run basic opcode/call demo (contrast with standard python3)
trace-python examples/demo_basic_trace.py
python3 examples/demo_basic_trace.py

# Run runtime test suite and offline CPython patcher unit tests
trace-python tests/test_pvm_tracer.py
python3 -m unittest tests/test_patcher_and_cli.py -v
```

---

## Example Output

Observed in WSL Ubuntu against `/usr/local/bin/trace-python` (`3.16.0a2+dev`):

```text
$ trace-python -c "import sys; print(sys.version)"
3.16.0a2+dev (heads/main-dirty:a46c65c, Nov 23 2026, 18:36:58) [GCC 15.2.0, TracePVM]

$ PVM_TRACE=1 PVM_TRACE_MAX=10 trace-python -c "x = 1 + 2; print('sum=', x)"
[PVM-TRACE] [depth:1] >>> CALL <module> (line 1)
[PVM-TRACE] [depth:1] <module>:1 | RESUME
[PVM-TRACE] [depth:1] <module>:1 | LOAD_CONST
[PVM-TRACE] [depth:1] <module>:1 | STORE_NAME
[PVM-TRACE] [depth:1] <module>:8 | LOAD_CONST
[PVM-TRACE] [depth:1] <module>:8 | LOAD_CONST
[PVM-TRACE] [depth:1] <module>:8 | BUILD_LIST
[PVM-TRACE] [depth:1] <module>:8 | STORE_NAME
[PVM-TRACE] [depth:1] <module>:10 | LOAD_NAME
[PVM-TRACE] [depth:1] <module>:10 | PUSH_NULL
sum= 3

$ trace-python examples/demo_basic_trace.py
[PVM-TRACE] [depth:2] main:57 | POP_TOP
[PVM-TRACE] [depth:2] main:60 | LOAD_GLOBAL
...
[PVM-TRACE] [depth:3] >>> CALL calculate (line 44)
[PVM-TRACE] [depth:3] calculate:44 | RESUME
[PVM-TRACE] [depth:3] calculate:45 | LOAD_FAST_BORROW_LOAD_FAST_BORROW
...
[PVM-TRACE] [depth:3] <<< RETURN calculate (line 46)
...
=== TracePVM Basic Opcode Tracing Demo ===
Result: 77
Stats: {'events': 21, 'opcodes': 19, 'calls': 1, 'returns': 1}

$ python3 examples/demo_basic_trace.py
=== TracePVM Basic Opcode Tracing Demo ===
ERROR: sys.set_pvm_trace is not available on this Python runtime.
Run this script with: /usr/local/bin/trace-python examples/demo_basic_trace.py
...
AttributeError: module 'sys' has no attribute 'set_pvm_trace'

$ trace-python tests/test_pvm_tracer.py
...
----------------------------------------------------------------------
Ran 6 tests in 0.003s

OK

$ python3 -m unittest tests/test_patcher_and_cli.py -v
test_main_fallback_on_standard_python ... ok
test_patcher_applies_cleanly_and_is_idempotent ... ok
test_patcher_fails_loudly_on_missing_anchor ... ok
----------------------------------------------------------------------
Ran 3 tests in 0.317s

OK
```

---

## How It Works

* `Python/ceval_macros.h` invokes `_Py_pvm_trace_opcode()` in `PRE_DISPATCH_GOTO()` and hooks DTrace entry/return sites (`DTRACE_FUNCTION_ENTRY` / `DTRACE_FUNCTION_RETURN`).
* `src/ceval_tracer.c` / `src/pycore_trace_pvm.h` resolve specialized opcodes back to base opcode names (`_PyOpcode_Deopt`), resolve source lines via `PyCode_Addr2Line()`, guard re-entrancy (`_Py_pvm_tracing_active`), preserve active exceptions (`PyErr_GetRaisedException()` / `PyErr_SetRaisedException()`), and emit to `stderr` via `fprintf`/`fflush`.
* `Python/sysmodule.c` exposes `sys.set_pvm_trace(bool)`, `sys.get_pvm_trace()`, `sys.set_pvm_trace_max(n)`, `sys.get_pvm_trace_max()`, and `sys.get_pvm_trace_stats()`, plus `PVM_TRACE` / `PVM_TRACE_MAX` startup parsing.

```mermaid
flowchart TD
    A["Bytecode Instruction Dispatch"] --> B{"_Py_pvm_trace_enabled == 1?"}
    B -- "No (Flag disabled)" --> C["DISPATCH_GOTO"]
    B -- Yes --> D{"_Py_pvm_tracing_active == 1?"}
    D -- "Yes (Re-entrancy guard)" --> C
    D -- No --> E["Save exception + resolve opcode/line"]
    E --> F["fprintf(stderr) & fflush(stderr)"]
    F --> G["Restore exception + clear guard"]
    G --> C
```

---

## Limitations

* **Global C state (not thread-isolated):** `_Py_pvm_trace_enabled` and stats counters are global C variables rather than per-`PyThreadState`, so concurrent threads share trace state without locking.
* **I/O cost when enabled:** Tracing emits synchronous `fprintf(stderr, ...)` + `fflush(stderr)` per instruction/event; use `PVM_TRACE_MAX` or `sys.set_pvm_trace_max(n)` to cap output. No automated microbenchmark harness is included.
* **CPython internal API coupling:** Targets CPython `v3.16.0a2` internals (`_PyFrame_GetCode`, `_PyOpcode_Deopt`, `DTRACE_FUNCTION_ENTRY`). Runtime tests above ran against the pre-built WSL `/opt/trace-pvm` binary (`3.16.0a2+dev`); `src/trace_pvm_patch.py` also patched a clean `v3.16.0a2` checkout without errors.
* **Custom binary required:** Unpatched Python raises `AttributeError` when calling `sys.set_pvm_trace`.

---

## License

Dual-licensed (see [`LICENSE`](LICENSE)): CPython C/header modifications follow the Python Software Foundation License Version 2 (`PSFL-2.0`); original scripts, tests, and examples are licensed under the MIT License.

---

## Credits

* **Upstream CPython:** Built on [python/cpython (`v3.16.0a2`)](https://github.com/python/cpython/tree/v3.16.0a2), licensed under the [Python Software Foundation License Version 2 (`PSFL-2.0`)](https://github.com/python/cpython/blob/v3.16.0a2/LICENSE).
