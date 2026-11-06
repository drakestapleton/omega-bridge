#!/usr/bin/env python3
"""Host-only regression for the freestanding OM-2 diagnostic labels.

Evaluate the real check-name expressions and use Suite.check to print them.
No acceptance predicate, compiler, caller or emulator is executed here. This
tests reporting and command selection, not native ABI or hardware behavior.
"""

import ast
import contextlib
import inspect
import io
import os
import textwrap
import unittest
from unittest.mock import patch

from suite import Suite


PREFIXES = (
    "freestanding x86 OM-2 FIPS 180-4 digests, bad-arg and trap leave out untouched, four threads ",
    "freestanding x86 OM-2 fapic wrapper traps (SIGILL) on a nonzero status ",
    "freestanding x86 OM-2 copy-back-dropped mutant leaves the pre-call fill in every digest ",
)


class ModeLabelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = textwrap.dedent(inspect.getsource(Suite.freestanding_om2_x86))
        cls.labels = []
        for node in ast.walk(ast.parse(source)):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "self" and node.func.attr == "check"):
                label = node.args[0]
                if any(isinstance(part, ast.Constant) and isinstance(part.value, str)
                       and part.value.startswith("freestanding x86 OM-2 ")
                       for part in ast.walk(label)):
                    cls.labels.append(compile(ast.Expression(label), "<check-name>", "eval"))
        if len(cls.labels) != len(PREFIXES):
            raise AssertionError("expected all three freestanding OM-2 diagnostic expressions")

    def assert_labels(self, how, ok, expressions=None):
        runner = Suite.__new__(Suite)
        runner.how, runner.failed = how, []
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            for label in self.labels if expressions is None else expressions:
                runner.check(eval(label, {"self": runner}), ok)
        verdict = "PASS " if ok else "FAIL "
        self.assertEqual(output.getvalue().splitlines(),
                         [verdict + prefix + how for prefix in PREFIXES])
        self.assertEqual(runner.failed, [] if ok else [prefix + how for prefix in PREFIXES])

    def test_native_labels(self):
        for ok in (True, False):
            with self.subTest(ok=ok):
                self.assert_labels("NATIVE", ok)

    def test_emulated_labels_unchanged(self):
        for ok in (True, False):
            with self.subTest(ok=ok):
                self.assert_labels("EMULATED", ok)

    def test_each_old_label_mutant_is_detected(self):
        for i, prefix in enumerate(PREFIXES):
            with self.subTest(label=prefix):
                mutant = list(self.labels)
                mutant[i] = compile(repr(prefix + "EMULATED"), "<old-label-mutant>", "eval")
                with self.assertRaises(AssertionError):
                    self.assert_labels("NATIVE", True, mutant)

    def test_guest_selection(self):
        runner = Suite.__new__(Suite)
        runner.qemu, runner.sysroot = ["qemu-x86_64"], "/guest-root"
        with patch.dict(os.environ, {}, clear=True):
            runner.native = True
            self.assertEqual(runner.guest("caller", "trap"), ["caller", "trap"])
            runner.native = False
            self.assertEqual(runner.guest("caller", "trap"),
                             ["qemu-x86_64", "-L", "/guest-root", "caller", "trap"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
