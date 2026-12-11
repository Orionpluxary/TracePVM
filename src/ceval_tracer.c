/* =============================================================================
 * FILE PURPOSE:
 * Core C implementation of TracePVM for CPython's Python Virtual Machine.
 * It provides the opt-in opcode logger, call/return depth tracker, re-entrancy
 * recursion guards, active exception shielding, and runtime statistics.
 *
 * 👋 MODIFIED / ADDED LINES:
 *   Lines 19-46 (Side-by-side original vs. modified CPython macro comparison)
 *   Lines 47-105 (Trace state init, toggle functions, and env variable parsing)
 *   Lines 106-215 (In-PVM opcode hook _Py_pvm_trace_opcode and exception shield)
 *   Lines 216-296 (Call/return transitions, stats aggregator, and sys module hooks)
 * ============================================================================= */

#include "Python.h"
#include "pycore_trace_pvm.h"
#include "pycore_opcode_metadata.h"
#include "pycore_pyerrors.h"
#include <stdio.h>
#include <stdlib.h>

/* -----------------------------------------------------------------------------
 * SIDE-BY-SIDE ORIGINAL VS. MODIFIED CODE COMPARISON:
 *
 * [ORIGINAL CPYTHON PRE_DISPATCH_GOTO in Python/ceval_macros.h]:
 *   #ifdef Py_DEBUG
 *   #define PRE_DISPATCH_GOTO() if (frame->lltrace >= 5) { \
 *       lltrace_instruction(frame, stack_pointer, next_instr, opcode, oparg); }
 *   #else
 *   #define PRE_DISPATCH_GOTO() ((void)0)
 *   #endif
 *
 * 👋 [MODIFIED TRACEPVM PRE_DISPATCH_GOTO]:
 *   #ifdef Py_DEBUG
 *   #define PRE_DISPATCH_GOTO() do { \
 *       _Py_pvm_trace_opcode(frame, next_instr, opcode); \
 *       if (frame->lltrace >= 5) { \
 *           lltrace_instruction(frame, stack_pointer, next_instr, opcode, oparg); \
 *       } \
 *   } while (0)
 *   #else
 *   #define PRE_DISPATCH_GOTO() _Py_pvm_trace_opcode(frame, next_instr, opcode)
 *   #endif
 *
 * [ORIGINAL CPYTHON DTRACE HOOKS in Python/ceval_macros.h]:
 *   #define DTRACE_FUNCTION_ENTRY() ((void)0)
 *   #define DTRACE_FUNCTION_RETURN() ((void)0)
 *
 * 👋 [MODIFIED TRACEPVM DTRACE HOOKS]:
 *   #define DTRACE_FUNCTION_ENTRY() _Py_pvm_trace_call(frame)
 *   #define DTRACE_FUNCTION_RETURN() _Py_pvm_trace_return(frame)
 * ----------------------------------------------------------------------------- */

/* 👋 [MODIFIED CODE: Global trace control and statistics variables] */
int _Py_pvm_trace_enabled = 0;
long _Py_pvm_trace_max_lines = 0;
long _Py_pvm_trace_events = 0;
long _Py_pvm_trace_opcodes = 0;
long _Py_pvm_trace_calls = 0;
long _Py_pvm_trace_returns = 0;
static int _Py_pvm_tracing_active = 0;
static int _Py_pvm_initialized = 0;

/* Initialize trace state from environment variables (PVM_TRACE and PVM_TRACE_MAX) */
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
    if (env_max != NULL && *env_max != '\0') {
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

/* Helper: Resolve function qualified name safely without executing Python bytecode */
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

/* Helper: Resolve current source line number from frame instruction pointer */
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

/* Helper: Calculate current frame call depth */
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

/* Hook: Function call entry */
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
        fprintf(stderr, "[PVM-TRACE] [depth:%d] >>> CALL %s (line %d)\n", depth, name, lineno);
        fflush(stderr);
    }

    PyErr_SetRaisedException(exc);
    _Py_pvm_tracing_active = 0;
}

/* Hook: Function return exit */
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
        fprintf(stderr, "[PVM-TRACE] [depth:%d] <<< RETURN %s (line %d)\n", depth, name, lineno);
        fflush(stderr);
    }

    PyErr_SetRaisedException(exc);
    _Py_pvm_tracing_active = 0;
}

/* Hook: Opcode execution */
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
        fprintf(stderr, "[PVM-TRACE] [depth:%d] %s:%d | %s\n", depth, name, lineno, opname);
        fflush(stderr);
    }

    PyErr_SetRaisedException(exc);
    _Py_pvm_tracing_active = 0;
}
