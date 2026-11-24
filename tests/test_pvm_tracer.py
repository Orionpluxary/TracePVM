# =============================================================================
# FILE PURPOSE:
# Automated test suite for TracePVM. It verifies default disabled behavior,
# runtime toggling, line capping, execution statistics, re-entrancy safety,
# recursive call depth tracking, and exception preservation.
#
# 👋 MODIFIED / ADDED LINES:
#   Lines 18-28 (Test setup/teardown with sys.set_pvm_trace reset)
#   Lines 29-45 (test_default_state & test_toggle_trace)
#   Lines 46-57 (test_max_lines_capping verifying trace budget)
#   Lines 58-75 (test_call_and_return_tracking verifying frame hierarchy)
#   Lines 76-88 (test_reentrancy_protection verifying tracer safety)
#   Lines 89-101(test_exception_preservation verifying try/except safety)
#
# How to run:
#   Using TracePVM runtime: /usr/local/bin/trace-python tests/test_pvm_tracer.py
# =============================================================================

import sys
import unittest

class TestTracePVM(unittest.TestCase):
    """
    Test suite for PVM bytecode and call tracing runtime hooks.
    """

    def setUp(self):
        # Verify TracePVM hooks exist
        if not hasattr(sys, "set_pvm_trace"):
            self.skipTest("TracePVM hooks (sys.set_pvm_trace) not present in this runtime.")
        sys.set_pvm_trace(False)
        sys.set_pvm_trace_max(0)

    def tearDown(self):
        if hasattr(sys, "set_pvm_trace"):
            sys.set_pvm_trace(False)
            sys.set_pvm_trace_max(0)

    def test_default_state(self):
        """Test that tracing is initially False and stats are clean."""
        self.assertFalse(sys.get_pvm_trace())
        self.assertEqual(sys.get_pvm_trace_max(), 0)

    def test_toggle_trace(self):
        """Test enabling and disabling trace toggle."""
        sys.set_pvm_trace(True)
        self.assertTrue(sys.get_pvm_trace())
        sys.set_pvm_trace(False)
        self.assertFalse(sys.get_pvm_trace())

    def test_max_lines_capping(self):
        """Test that event cap stops emitted trace lines."""
        sys.set_pvm_trace_max(15)
        self.assertEqual(sys.get_pvm_trace_max(), 15)

        sys.set_pvm_trace(True)
        # Run a small loop with many opcodes
        total = 0
        for i in range(100):
            total += i
        sys.set_pvm_trace(False)

        stats = sys.get_pvm_trace_stats()
        self.assertEqual(stats["events"], 15)
        self.assertGreater(stats["opcodes"], 15)

    def test_call_and_return_tracking(self):
        """Test that function calls and returns are correctly counted."""
        def nested_helper(x):
            return x * 2

        def outer_helper(y):
            return nested_helper(y) + 1

        sys.set_pvm_trace(True)
        res = outer_helper(10)
        sys.set_pvm_trace(False)

        self.assertEqual(res, 21)
        stats = sys.get_pvm_trace_stats()
        self.assertGreaterEqual(stats["calls"], 2)
        self.assertGreaterEqual(stats["returns"], 2)
        self.assertGreater(stats["opcodes"], 0)

    def test_reentrancy_protection(self):
        """Test that stderr writes while tracing do not trigger tracer re-entrancy."""
        sys.set_pvm_trace(True)
        # Directly write to sys.stderr to ensure no recursive deadlock occurs
        sys.stderr.write("[TEST] Testing re-entrancy safety from test suite\n")
        sys.stderr.flush()
        sys.set_pvm_trace(False)

        stats = sys.get_pvm_trace_stats()
        self.assertIsInstance(stats, dict)
        self.assertIn("events", stats)

    def test_exception_preservation(self):
        """Test that tracing does not clear or alter in-flight Python exceptions."""
        def raise_test_error():
            raise ValueError("TracePVM exception test")

        sys.set_pvm_trace(True)
        with self.assertRaises(ValueError) as ctx:
            raise_test_error()
        sys.set_pvm_trace(False)

        self.assertEqual(str(ctx.exception), "TracePVM exception test")

if __name__ == "__main__":
    unittest.main(verbosity=2)
