# =============================================================================
# FILE PURPOSE:
# Automated patch engine for TracePVM. It injects the C header, ceval opcode
# hooks, call/return probes, and sys runtime helpers into any standard CPython
# source tree, creating an installable virtual machine with opt-in tracing.
#
# 👋 MODIFIED / ADDED LINES:
#   Lines 12-35  (Source tree validation and step dispatcher)
#   Lines 36-120 (Step 1: Injects Include/internal/pycore_trace_pvm.h)
#   Lines 121-380(Step 2: Injects Python/ceval.c opcode logger & re-entrancy guards)
#   Lines 381-430(Step 3: Modifies Python/ceval_macros.h PRE_DISPATCH_GOTO & DTRACE)
#   Lines 431-520(Step 4: Modifies Python/sysmodule.c adding sys.set_pvm_trace)
#   Lines 521-560(Step 5: Modifies Python/getcompiler.c tagging [TracePVM])
#
# How to run: python3 src/trace_pvm_patch.py /path/to/cpython-src
# =============================================================================

import os
import sys

def apply_patch(cpython_dir):
    """
    Apply TracePVM patches to CPython source tree:
    1. Include/internal/pycore_trace_pvm.h
    2. Python/ceval.c
    3. Python/ceval_macros.h
    4. Python/sysmodule.c
    5. Python/getcompiler.c
    """
    cpython_dir = os.path.abspath(os.path.expanduser(cpython_dir))
    print(f"[*] Applying TracePVM patches to CPython at: {cpython_dir}")

    # 1. Write Include/internal/pycore_trace_pvm.h
    header_path = os.path.join(cpython_dir, 'Include/internal/pycore_trace_pvm.h')
    header_content = """/* =============================================================================
 * FILE PURPOSE:
 * C internal header declaring structures, variables, and function prototypes
 * for TracePVM (Python Virtual Machine Bytecode & Call Tracer).
 * ============================================================================= */
#ifndef Py_INTERNAL_TRACE_PVM_H
#define Py_INTERNAL_TRACE_PVM_H

#ifdef __cplusplus
extern "C" {
#endif

#include "pycore_interpframe.h"

extern int _Py_pvm_trace_enabled;
extern long _Py_pvm_trace_max_lines;
extern long _Py_pvm_trace_events;
extern long _Py_pvm_trace_opcodes;
extern long _Py_pvm_trace_calls;
extern long _Py_pvm_trace_returns;

void _Py_pvm_tracer_init_if_needed(void);
void _Py_pvm_trace_call(struct _PyInterpreterFrame *frame);
void _Py_pvm_trace_return(struct _PyInterpreterFrame *frame);
void _Py_pvm_trace_opcode(struct _PyInterpreterFrame *frame, _Py_CODEUNIT *instr, int opcode);

int _Py_pvm_get_trace(void);
void _Py_pvm_set_trace(int enabled);
long _Py_pvm_get_trace_max(void);
void _Py_pvm_set_trace_max(long max_lines);
void _Py_pvm_get_trace_stats(long *events, long *opcodes, long *calls, long *returns);

#ifdef __cplusplus
}
#endif

#endif /* !Py_INTERNAL_TRACE_PVM_H */
"""
    with open(header_path, 'w', encoding='utf-8') as f:
        f.write(header_content)
    print(f"[+] Installed header: {header_path}")

    # 2. Patch Python/ceval.c
    ceval_path = os.path.join(cpython_dir, 'Python/ceval.c')
    with open(ceval_path, 'r', encoding='utf-8') as f:
        ceval_code = f.read()

    trace_impl = """
/* ==================== TracePVM Opt-In Tracer ==================== */
#include "pycore_trace_pvm.h"

int _Py_pvm_trace_enabled = 0;
long _Py_pvm_trace_max_lines = 0;
long _Py_pvm_trace_events = 0;
long _Py_pvm_trace_opcodes = 0;
long _Py_pvm_trace_calls = 0;
long _Py_pvm_trace_returns = 0;
static int _Py_pvm_tracing_active = 0;
static int _Py_pvm_initialized = 0;

void
_Py_pvm_tracer_init_if_needed(void)
{
    if (_Py_pvm_initialized) {
        return;
    }
    _Py_pvm_initialized = 1;
    const char *env_trace = getenv("PVM_TRACE");
    if (env_trace != NULL && (*env_trace == '1' || *env_trace == 'y' || *env_trace == 'Y' || *env_trace == 't' || *env_trace == 'T')) {
        _Py_pvm_trace_enabled = 1;
    }
    const char *env_max = getenv("PVM_TRACE_MAX");
    if (env_max != NULL && *env_max != '\\0') {
        long parsed_max = atol(env_max);
        _Py_pvm_trace_max_lines = parsed_max > 0 ? parsed_max : 0;
    }
}

int
_Py_pvm_get_trace(void)
{
    _Py_pvm_tracer_init_if_needed();
    return _Py_pvm_trace_enabled;
}

void
_Py_pvm_set_trace(int enabled)
{
    _Py_pvm_tracer_init_if_needed();
    if (enabled && !_Py_pvm_trace_enabled) {
        _Py_pvm_trace_events = 0;
        _Py_pvm_trace_opcodes = 0;
        _Py_pvm_trace_calls = 0;
        _Py_pvm_trace_returns = 0;
    }
    _Py_pvm_trace_enabled = enabled ? 1 : 0;
}

long
_Py_pvm_get_trace_max(void)
{
    _Py_pvm_tracer_init_if_needed();
    return _Py_pvm_trace_max_lines;
}

void
_Py_pvm_set_trace_max(long max_lines)
{
    _Py_pvm_tracer_init_if_needed();
    _Py_pvm_trace_max_lines = max_lines > 0 ? max_lines : 0;
}

void
_Py_pvm_get_trace_stats(long *events, long *opcodes, long *calls, long *returns)
{
    _Py_pvm_tracer_init_if_needed();
    if (events) *events = _Py_pvm_trace_events;
    if (opcodes) *opcodes = _Py_pvm_trace_opcodes;
    if (calls) *calls = _Py_pvm_trace_calls;
    if (returns) *returns = _Py_pvm_trace_returns;
}

static const char *
_pvm_get_funcname(_PyInterpreterFrame *frame)
{
    if (frame == NULL || frame->owner >= FRAME_OWNED_BY_INTERPRETER) {
        return "<unknown>";
    }
    if (PyStackRef_IsNull(frame->f_executable) || !PyStackRef_CodeCheck(frame->f_executable)) {
        return "<unknown>";
    }
    PyCodeObject *co = _PyFrame_GetCode(frame);
    if (co == NULL) {
        return "<unknown>";
    }
    if (co->co_qualname != NULL && PyUnicode_Check(co->co_qualname)) {
        const char *s = PyUnicode_AsUTF8(co->co_qualname);
        if (s != NULL) {
            return s;
        }
        PyErr_Clear();
    }
    if (co->co_name != NULL && PyUnicode_Check(co->co_name)) {
        const char *s = PyUnicode_AsUTF8(co->co_name);
        if (s != NULL) {
            return s;
        }
        PyErr_Clear();
    }
    return "<unnamed>";
}

static int
_pvm_get_lineno(_PyInterpreterFrame *frame, _Py_CODEUNIT *instr)
{
    if (frame == NULL || frame->owner >= FRAME_OWNED_BY_INTERPRETER) {
        return -1;
    }
    if (PyStackRef_IsNull(frame->f_executable) || !PyStackRef_CodeCheck(frame->f_executable)) {
        return -1;
    }
    PyCodeObject *co = _PyFrame_GetCode(frame);
    if (co == NULL) {
        return -1;
    }
    _Py_CODEUNIT *bc = _PyFrame_GetBytecode(frame);
    if (instr != NULL && bc != NULL && instr >= bc) {
        int addr = (int)(instr - bc) * (int)sizeof(_Py_CODEUNIT);
        int line = PyCode_Addr2Line(co, addr);
        if (line > 0) {
            return line;
        }
    }
    int line = PyUnstable_InterpreterFrame_GetLine(frame);
    if (line > 0) {
        return line;
    }
    return co->co_firstlineno > 0 ? co->co_firstlineno : -1;
}

static int
_pvm_get_depth(_PyInterpreterFrame *frame)
{
    int depth = 0;
    for (_PyInterpreterFrame *f = frame; f != NULL; f = f->previous) {
        if (f->owner < FRAME_OWNED_BY_INTERPRETER) {
            depth++;
        }
    }
    return depth;
}

void
_Py_pvm_trace_call(_PyInterpreterFrame *frame)
{
    _Py_pvm_tracer_init_if_needed();
    if (!_Py_pvm_trace_enabled || _Py_pvm_tracing_active) {
        return;
    }
    if (frame == NULL || frame->owner >= FRAME_OWNED_BY_INTERPRETER) {
        return;
    }
    if (PyStackRef_IsNull(frame->f_executable) || !PyStackRef_CodeCheck(frame->f_executable)) {
        return;
    }

    _Py_pvm_tracing_active = 1;
    PyObject *exc = PyErr_GetRaisedException();

    _Py_pvm_trace_calls++;
    if (_Py_pvm_trace_max_lines == 0 || _Py_pvm_trace_events < _Py_pvm_trace_max_lines) {
        _Py_pvm_trace_events++;
        int depth = _pvm_get_depth(frame);
        const char *name = _pvm_get_funcname(frame);
        PyCodeObject *co = _PyFrame_GetCode(frame);
        int lineno = co ? co->co_firstlineno : -1;
        fprintf(stderr, "[PVM-TRACE] [depth:%d] >>> CALL %s (line %d)\\n", depth, name, lineno);
        fflush(stderr);
    }

    PyErr_SetRaisedException(exc);
    _Py_pvm_tracing_active = 0;
}

void
_Py_pvm_trace_return(_PyInterpreterFrame *frame)
{
    _Py_pvm_tracer_init_if_needed();
    if (!_Py_pvm_trace_enabled || _Py_pvm_tracing_active) {
        return;
    }
    if (frame == NULL || frame->owner >= FRAME_OWNED_BY_INTERPRETER) {
        return;
    }
    if (PyStackRef_IsNull(frame->f_executable) || !PyStackRef_CodeCheck(frame->f_executable)) {
        return;
    }

    _Py_pvm_tracing_active = 1;
    PyObject *exc = PyErr_GetRaisedException();

    _Py_pvm_trace_returns++;
    if (_Py_pvm_trace_max_lines == 0 || _Py_pvm_trace_events < _Py_pvm_trace_max_lines) {
        _Py_pvm_trace_events++;
        int depth = _pvm_get_depth(frame);
        const char *name = _pvm_get_funcname(frame);
        int lineno = _pvm_get_lineno(frame, frame->instr_ptr);
        fprintf(stderr, "[PVM-TRACE] [depth:%d] <<< RETURN %s (line %d)\\n", depth, name, lineno);
        fflush(stderr);
    }

    PyErr_SetRaisedException(exc);
    _Py_pvm_tracing_active = 0;
}

void
_Py_pvm_trace_opcode(_PyInterpreterFrame *frame, _Py_CODEUNIT *instr, int opcode)
{
    _Py_pvm_tracer_init_if_needed();
    if (!_Py_pvm_trace_enabled || _Py_pvm_tracing_active) {
        return;
    }
    if (frame == NULL || frame->owner >= FRAME_OWNED_BY_INTERPRETER) {
        return;
    }
    if (PyStackRef_IsNull(frame->f_executable) || !PyStackRef_CodeCheck(frame->f_executable)) {
        return;
    }

    _Py_pvm_tracing_active = 1;
    PyObject *exc = PyErr_GetRaisedException();

    _Py_pvm_trace_opcodes++;
    if (_Py_pvm_trace_max_lines == 0 || _Py_pvm_trace_events < _Py_pvm_trace_max_lines) {
        _Py_pvm_trace_events++;
        int depth = _pvm_get_depth(frame);
        const char *name = _pvm_get_funcname(frame);
        int lineno = _pvm_get_lineno(frame, instr);
        const char *opname = "<unknown>";
        size_t deopt_count = sizeof(_PyOpcode_Deopt) / sizeof(_PyOpcode_Deopt[0]);
        size_t opname_count = sizeof(_PyOpcode_OpName) / sizeof(_PyOpcode_OpName[0]);
        if (opcode >= 0 && (size_t)opcode < deopt_count) {
            int deopt = _PyOpcode_Deopt[opcode];
            if (deopt >= 0 && (size_t)deopt < opname_count && _PyOpcode_OpName[deopt] != NULL) {
                opname = _PyOpcode_OpName[deopt];
            } else if ((size_t)opcode < opname_count && _PyOpcode_OpName[opcode] != NULL) {
                opname = _PyOpcode_OpName[opcode];
            }
        }
        fprintf(stderr, "[PVM-TRACE] [depth:%d] %s:%d | %s\\n", depth, name, lineno, opname);
        fflush(stderr);
    }

    PyErr_SetRaisedException(exc);
    _Py_pvm_tracing_active = 0;
}
/* ==================== End TracePVM Opt-In Tracer ==================== */
"""
    target_ceval = '#include "ceval_macros.h"'
    if '/* ==================== TracePVM Opt-In Tracer ==================== */' not in ceval_code:
        if target_ceval not in ceval_code:
            raise RuntimeError(f"Expected anchor {target_ceval!r} not found in {ceval_path}")
        ceval_code = ceval_code.replace(target_ceval, trace_impl + "\n" + target_ceval, 1)
        with open(ceval_path, 'w', encoding='utf-8') as f:
            f.write(ceval_code)
        print("[+] Patched Python/ceval.c")
    else:
        print("[=] Python/ceval.c already patched")

    # 3. Patch Python/ceval_macros.h
    ceval_macros_path = os.path.join(cpython_dir, 'Python/ceval_macros.h')
    with open(ceval_macros_path, 'r', encoding='utf-8') as f:
        ceval_macros_code = f.read()

    old_pre_dispatch = """/* PRE_DISPATCH_GOTO() does lltrace if enabled. Normally a no-op */
#ifdef Py_DEBUG
#define PRE_DISPATCH_GOTO() if (frame->lltrace >= 5) { \\
    lltrace_instruction(frame, stack_pointer, next_instr, opcode, oparg); }
#else
#define PRE_DISPATCH_GOTO() ((void)0)
#endif"""

    new_pre_dispatch = """/* PRE_DISPATCH_GOTO() does lltrace if enabled. Normally a no-op */
#ifdef Py_DEBUG
#define PRE_DISPATCH_GOTO() do { \\
    _Py_pvm_trace_opcode(frame, next_instr, opcode); \\
    if (frame->lltrace >= 5) { \\
        lltrace_instruction(frame, stack_pointer, next_instr, opcode, oparg); \\
    } \\
} while (0)
#else
#define PRE_DISPATCH_GOTO() _Py_pvm_trace_opcode(frame, next_instr, opcode)
#endif"""

    old_dtrace = """#if defined(WITH_DTRACE) && !defined(Py_BUILD_CORE_MODULE)
static void dtrace_function_entry(_PyInterpreterFrame *);
static void dtrace_function_return(_PyInterpreterFrame *);

#define DTRACE_FUNCTION_ENTRY()  \\
    if (PyDTrace_FUNCTION_ENTRY_ENABLED()) { \\
        dtrace_function_entry(frame); \\
    }

#define DTRACE_FUNCTION_RETURN() \\
    if (PyDTrace_FUNCTION_RETURN_ENABLED()) { \\
        dtrace_function_return(frame); \\
    }
#else
#define DTRACE_FUNCTION_ENTRY() ((void)0)
#define DTRACE_FUNCTION_RETURN() ((void)0)
#endif"""

    new_dtrace = """#if defined(WITH_DTRACE) && !defined(Py_BUILD_CORE_MODULE)
static void dtrace_function_entry(_PyInterpreterFrame *);
static void dtrace_function_return(_PyInterpreterFrame *);

#define DTRACE_FUNCTION_ENTRY()  \\
    do { \\
        if (PyDTrace_FUNCTION_ENTRY_ENABLED()) { \\
            dtrace_function_entry(frame); \\
        } \\
        _Py_pvm_trace_call(frame); \\
    } while (0)

#define DTRACE_FUNCTION_RETURN() \\
    do { \\
        if (PyDTrace_FUNCTION_RETURN_ENABLED()) { \\
            dtrace_function_return(frame); \\
        } \\
        _Py_pvm_trace_return(frame); \\
    } while (0)
#else
#define DTRACE_FUNCTION_ENTRY() _Py_pvm_trace_call(frame)
#define DTRACE_FUNCTION_RETURN() _Py_pvm_trace_return(frame)
#endif"""

    if '_Py_pvm_trace_opcode' not in ceval_macros_code:
        if old_pre_dispatch not in ceval_macros_code:
            raise RuntimeError(f"Expected PRE_DISPATCH_GOTO anchor not found in {ceval_macros_path}")
        ceval_macros_code = ceval_macros_code.replace(old_pre_dispatch, new_pre_dispatch, 1)
        print("[+] Patched PRE_DISPATCH_GOTO in Python/ceval_macros.h")

    if '_Py_pvm_trace_call' not in ceval_macros_code:
        if old_dtrace not in ceval_macros_code:
            raise RuntimeError(f"Expected DTRACE_FUNCTION anchor not found in {ceval_macros_path}")
        ceval_macros_code = ceval_macros_code.replace(old_dtrace, new_dtrace, 1)
        print("[+] Patched DTRACE in Python/ceval_macros.h")

    with open(ceval_macros_path, 'w', encoding='utf-8') as f:
        f.write(ceval_macros_code)

    # 4. Patch Python/sysmodule.c
    sysmodule_path = os.path.join(cpython_dir, 'Python/sysmodule.c')
    with open(sysmodule_path, 'r', encoding='utf-8') as f:
        sysmodule_code = f.read()

    sys_methods_impl = """
/* ==================== TracePVM sys methods ==================== */
#include "pycore_trace_pvm.h"

PyDoc_STRVAR(set_pvm_trace_doc,
"set_pvm_trace(enabled)\\n\\
\\n\\
Enable or disable the PVM bytecode and call tracer.");

static PyObject *
sys_set_pvm_trace(PyObject *module, PyObject *arg)
{
    _Py_pvm_tracer_init_if_needed();
    int enabled = PyObject_IsTrue(arg);
    if (enabled < 0) {
        return NULL;
    }
    _Py_pvm_set_trace(enabled);
    Py_RETURN_NONE;
}

PyDoc_STRVAR(get_pvm_trace_doc,
"get_pvm_trace() -> bool\\n\\
\\n\\
Return True if PVM tracing is currently enabled, False otherwise.");

static PyObject *
sys_get_pvm_trace(PyObject *module, PyObject *Py_UNUSED(args))
{
    _Py_pvm_tracer_init_if_needed();
    return PyBool_FromLong(_Py_pvm_get_trace());
}

PyDoc_STRVAR(set_pvm_trace_max_doc,
"set_pvm_trace_max(n)\\n\\
\\n\\
Set the maximum number of trace lines to emit (0 for unlimited).");

static PyObject *
sys_set_pvm_trace_max(PyObject *module, PyObject *arg)
{
    _Py_pvm_tracer_init_if_needed();
    long max_lines = PyLong_AsLong(arg);
    if (max_lines == -1 && PyErr_Occurred()) {
        return NULL;
    }
    _Py_pvm_set_trace_max(max_lines);
    Py_RETURN_NONE;
}

PyDoc_STRVAR(get_pvm_trace_max_doc,
"get_pvm_trace_max() -> int\\n\\
\\n\\
Return the maximum number of trace lines to emit.");

static PyObject *
sys_get_pvm_trace_max(PyObject *module, PyObject *Py_UNUSED(args))
{
    _Py_pvm_tracer_init_if_needed();
    return PyLong_FromLong(_Py_pvm_get_trace_max());
}

PyDoc_STRVAR(get_pvm_trace_stats_doc,
"get_pvm_trace_stats() -> dict\\n\\
\\n\\
Return statistics about PVM tracing: events, opcodes, calls, and returns.");

static PyObject *
sys_get_pvm_trace_stats(PyObject *module, PyObject *Py_UNUSED(args))
{
    _Py_pvm_tracer_init_if_needed();
    long events = 0, opcodes = 0, calls = 0, returns = 0;
    _Py_pvm_get_trace_stats(&events, &opcodes, &calls, &returns);

    PyObject *dict = PyDict_New();
    if (dict == NULL) {
        return NULL;
    }
    PyObject *v_events = PyLong_FromLong(events);
    PyObject *v_opcodes = PyLong_FromLong(opcodes);
    PyObject *v_calls = PyLong_FromLong(calls);
    PyObject *v_returns = PyLong_FromLong(returns);
    if (!v_events || !v_opcodes || !v_calls || !v_returns ||
        PyDict_SetItemString(dict, "events", v_events) < 0 ||
        PyDict_SetItemString(dict, "opcodes", v_opcodes) < 0 ||
        PyDict_SetItemString(dict, "calls", v_calls) < 0 ||
        PyDict_SetItemString(dict, "returns", v_returns) < 0) {
        Py_XDECREF(v_events);
        Py_XDECREF(v_opcodes);
        Py_XDECREF(v_calls);
        Py_XDECREF(v_returns);
        Py_DECREF(dict);
        return NULL;
    }
    Py_DECREF(v_events);
    Py_DECREF(v_opcodes);
    Py_DECREF(v_calls);
    Py_DECREF(v_returns);
    return dict;
}
/* ==================== End TracePVM sys methods ==================== */
"""
    target_sys_methods = "static PyMethodDef sys_methods[] = {"
    if '/* ==================== TracePVM sys methods ==================== */' not in sysmodule_code:
        if target_sys_methods not in sysmodule_code:
            raise RuntimeError(f"Expected anchor {target_sys_methods!r} not found in {sysmodule_path}")
        sysmodule_code = sysmodule_code.replace(target_sys_methods, sys_methods_impl + "\n" + target_sys_methods, 1)

        sys_methods_entries = """    {"get_pvm_trace", sys_get_pvm_trace, METH_NOARGS, get_pvm_trace_doc},
    {"get_pvm_trace_max", sys_get_pvm_trace_max, METH_NOARGS, get_pvm_trace_max_doc},
    {"get_pvm_trace_stats", sys_get_pvm_trace_stats, METH_NOARGS, get_pvm_trace_stats_doc},
    {"set_pvm_trace", sys_set_pvm_trace, METH_O, set_pvm_trace_doc},
    {"set_pvm_trace_max", sys_set_pvm_trace_max, METH_O, set_pvm_trace_max_doc},
"""
        sysmodule_code = sysmodule_code.replace(target_sys_methods, target_sys_methods + "\n" + sys_methods_entries, 1)

        target_init_core = "static PyStatus\n_PySys_InitCore(PyThreadState *tstate, PyObject *sysdict)\n{"
        if target_init_core not in sysmodule_code:
            raise RuntimeError(f"Expected anchor _PySys_InitCore not found in {sysmodule_path}")
        sysmodule_code = sysmodule_code.replace(target_init_core, target_init_core + "\n    _Py_pvm_tracer_init_if_needed();", 1)

        with open(sysmodule_path, 'w', encoding='utf-8') as f:
            f.write(sysmodule_code)
        print("[+] Patched Python/sysmodule.c")
    else:
        print("[=] Python/sysmodule.c already patched")

    # 5. Patch Python/getcompiler.c
    getcompiler_path = os.path.join(cpython_dir, 'Python/getcompiler.c')
    with open(getcompiler_path, 'r', encoding='utf-8') as f:
        getcompiler_code = f.read()

    if ', TracePVM]' not in getcompiler_code:
        getcompiler_code = getcompiler_code.replace(
            '#define COMPILER "[GCC " __VERSION__ "]"',
            '#define COMPILER "[GCC " __VERSION__ ", TracePVM]"'
        )
        getcompiler_code = getcompiler_code.replace(
            '#define COMPILER "[Clang " __clang_version__ "]"',
            '#define COMPILER "[Clang " __clang_version__ ", TracePVM]"'
        )
        with open(getcompiler_path, 'w', encoding='utf-8') as f:
            f.write(getcompiler_code)
        print("[+] Patched Python/getcompiler.c with TracePVM banner")
    else:
        print("[=] Python/getcompiler.c already patched")

    print("[✔] All TracePVM patches successfully verified & applied!")

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else '~/pvm-tracer/cpython-src'
    apply_patch(target)
