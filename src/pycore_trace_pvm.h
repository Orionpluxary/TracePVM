/* =============================================================================
 * FILE PURPOSE:
 * C internal header declaring structures, variables, and function prototypes
 * for TracePVM (Python Virtual Machine Bytecode & Call Tracer). It manages
 * the global trace toggle, event capping limits, execution counters,
 * re-entrancy protection flags, and ceval dispatch hooks.
 *
 * 👋 MODIFIED / ADDED LINES:
 *   Lines 19-31 (Architectural comparison between upstream CPython and TracePVM)
 *   Lines 32-55 (Custom internal PVM tracer state variables and hook prototypes)
 * ============================================================================= */

#ifndef Py_INTERNAL_TRACE_PVM_H
#define Py_INTERNAL_TRACE_PVM_H

#ifdef __cplusplus
extern "C" {
#endif

#include "pycore_interpframe.h"

/* -----------------------------------------------------------------------------
 * ARCHITECTURAL COMPARISON:
 * [ORIGINAL CPYTHON]:
 * Standard CPython has no internal PVM-level opt-in opcode logger exposed to sys.
 * Debugging relies on PEP 669 monitoring or sys.settrace which adds heavy
 * overhead and Python stack frame materialization.
 *
 * 👋 [MODIFIED TRACEPVM]:
 * Zero-cost atomic integer guards at PVM instruction fetch time with direct
 * C-level stderr emission, depth tracking, and opcode de-optimization names.
 * ----------------------------------------------------------------------------- */

/* 👋 [MODIFIED CODE: Global tracer state & function declarations] */
extern int _Py_pvm_trace_enabled;
extern long _Py_pvm_trace_max_lines;
extern long _Py_pvm_trace_events;
extern long _Py_pvm_trace_opcodes;
extern long _Py_pvm_trace_calls;
extern long _Py_pvm_trace_returns;

/* Lifecycle and tracing hooks */
void _Py_pvm_tracer_init_if_needed(void);
void _Py_pvm_trace_call(struct _PyInterpreterFrame *frame);
void _Py_pvm_trace_return(struct _PyInterpreterFrame *frame);
void _Py_pvm_trace_opcode(struct _PyInterpreterFrame *frame, _Py_CODEUNIT *instr, int opcode);

/* Runtime sys hooks */
int _Py_pvm_get_trace(void);
void _Py_pvm_set_trace(int enabled);
long _Py_pvm_get_trace_max(void);
void _Py_pvm_set_trace_max(long max_lines);
void _Py_pvm_get_trace_stats(long *events, long *opcodes, long *calls, long *returns);

#ifdef __cplusplus
}
#endif

#endif /* !Py_INTERNAL_TRACE_PVM_H */
