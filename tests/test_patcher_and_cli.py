"""Standard-Python tests for TracePVM patcher engine and fallback CLI behavior."""

from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PATCHER_PATH = PROJECT_ROOT / "src" / "trace_pvm_patch.py"
MAIN_PATH = PROJECT_ROOT / "src" / "main.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestTracePVMPatcherAndCLI(unittest.TestCase):
    def _create_mock_cpython(self, root: Path) -> None:
        (root / "Include" / "internal").mkdir(parents=True)
        (root / "Python").mkdir(parents=True)

        (root / "Python" / "ceval.c").write_text(
            '#include "Python.h"\n#include "ceval_macros.h"\n',
            encoding="utf-8",
        )
        (root / "Python" / "ceval_macros.h").write_text(
            """/* PRE_DISPATCH_GOTO() does lltrace if enabled. Normally a no-op */
#ifdef Py_DEBUG
#define PRE_DISPATCH_GOTO() if (frame->lltrace >= 5) { \\
    lltrace_instruction(frame, stack_pointer, next_instr, opcode, oparg); }
#else
#define PRE_DISPATCH_GOTO() ((void)0)
#endif

#if defined(WITH_DTRACE) && !defined(Py_BUILD_CORE_MODULE)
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
#endif
""",
            encoding="utf-8",
        )
        (root / "Python" / "sysmodule.c").write_text(
            """static PyMethodDef sys_methods[] = {
    {NULL, NULL}
};

static PyStatus
_PySys_InitCore(PyThreadState *tstate, PyObject *sysdict)
{
}
""",
            encoding="utf-8",
        )
        (root / "Python" / "getcompiler.c").write_text(
            '#define COMPILER "[GCC " __VERSION__ "]"\n'
            '#define COMPILER "[Clang " __clang_version__ "]"\n',
            encoding="utf-8",
        )

    def test_patcher_applies_cleanly_and_is_idempotent(self) -> None:
        patch_mod = _load_module("trace_pvm_patch", PATCHER_PATH)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._create_mock_cpython(repo)

            patch_mod.apply_patch(str(repo))

            header = (repo / "Include" / "internal" / "pycore_trace_pvm.h").read_text(encoding="utf-8")
            ceval_c = (repo / "Python" / "ceval.c").read_text(encoding="utf-8")
            ceval_macros = (repo / "Python" / "ceval_macros.h").read_text(encoding="utf-8")
            sysmodule_c = (repo / "Python" / "sysmodule.c").read_text(encoding="utf-8")
            getcompiler_c = (repo / "Python" / "getcompiler.c").read_text(encoding="utf-8")

            self.assertIn("_Py_pvm_trace_opcode", header)
            self.assertIn("opname_count = sizeof(_PyOpcode_OpName)", ceval_c)
            self.assertIn("parsed_max > 0 ? parsed_max : 0", ceval_c)
            self.assertIn("_Py_pvm_trace_call(frame)", ceval_macros)
            self.assertIn("sys_set_pvm_trace", sysmodule_c)
            self.assertIn(", TracePVM]", getcompiler_c)

            # Double-patching stays idempotent
            patch_mod.apply_patch(str(repo))
            self.assertEqual((repo / "Python" / "ceval.c").read_text(encoding="utf-8"), ceval_c)

    def test_patcher_fails_loudly_on_missing_anchor(self) -> None:
        patch_mod = _load_module("trace_pvm_patch", PATCHER_PATH)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._create_mock_cpython(repo)
            (repo / "Python" / "ceval.c").write_text("// missing anchor\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                patch_mod.apply_patch(str(repo))

    def test_main_fallback_on_standard_python(self) -> None:
        main_mod = _load_module("trace_pvm_main", MAIN_PATH)
        buf = io.StringIO()
        with redirect_stdout(buf):
            main_mod.main()
        output = buf.getvalue()
        self.assertIn("TracePVM", output)
        if not hasattr(__import__("sys"), "set_pvm_trace"):
            self.assertIn("fibonacci(6) = 8", output)


if __name__ == "__main__":
    unittest.main()
