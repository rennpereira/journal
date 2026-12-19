"""Unit tests for safe_calc.evaluate()."""

import time
import unittest

from safe_calc import GENERIC_ERROR, MAX_DEPTH, MAX_LENGTH, evaluate


class TestSafeCalc(unittest.TestCase):
    def assert_rejected(self, expr):
        with self.assertRaises(ValueError) as ctx:
            evaluate(expr)
        self.assertEqual(str(ctx.exception), GENERIC_ERROR)

    def test_valid_expressions(self):
        self.assertEqual(evaluate("1 + 2"), 3)
        self.assertEqual(evaluate("10 - 3"), 7)
        self.assertEqual(evaluate("4 * 2.5"), 10.0)
        self.assertEqual(evaluate("7 / 2"), 3.5)
        self.assertEqual(evaluate("7 // 2"), 3)
        self.assertEqual(evaluate("7 % 2"), 1)
        self.assertEqual(evaluate("2 ** 10"), 1024)
        self.assertEqual(evaluate("  +5  "), 5)

    def test_scientific_notation(self):
        self.assertEqual(evaluate("1e3"), 1000.0)
        self.assertEqual(evaluate("1E3"), 1000.0)
        self.assertEqual(evaluate("2.5e-2"), 0.025)
        self.assertEqual(evaluate("1e+2 + 5"), 105.0)
        self.assert_rejected("1e309")

    def test_precedence_and_parentheses(self):
        self.assertEqual(evaluate("2 + 3 * 4"), 14)
        self.assertEqual(evaluate("(2 + 3) * 4"), 20)
        self.assertEqual(evaluate("2 ** 3 ** 2"), 512)
        self.assertEqual(evaluate("(2 ** 3) ** 2"), 64)

    def test_unary_minus(self):
        self.assertEqual(evaluate("-5"), -5)
        self.assertEqual(evaluate("--5"), 5)
        self.assertEqual(evaluate("10 + -3"), 7)
        self.assertEqual(evaluate("-2 ** 2"), -4)
        self.assertEqual(evaluate("(-2) ** 2"), 4)

    def test_division_and_modulo_by_zero(self):
        self.assert_rejected("1 / 0")
        self.assert_rejected("1 // 0")
        self.assert_rejected("1 % 0")
        self.assert_rejected("1 / (2 - 2)")
        self.assert_rejected("0 ** -1")

    def test_ascii_allowlist_rejections(self):
        disallowed = [
            "1+2 # comment",
            "1_000+1",
            "0x10",
            "\u0661+\u0661",  # Arabic-Indic digits
            "\uff11+\uff12",  # Fullwidth digits
            "1+2\n",
            "1\t+\t2",
        ]
        for payload in disallowed:
            with self.subTest(payload=payload):
                self.assert_rejected(payload)

    def test_code_execution_and_disallowed_nodes(self):
        attacks = [
            "__import__('os').system('x')",
            "os.system('x')",
            "print(1)",
            "x+1",
            "'a'",
            "True",
            "1j",
            "[1, 2]",
            "{'a': 1}",
            "(1, 2)[0]",
            "lambda x: x",
            "e",
        ]
        for payload in attacks:
            with self.subTest(payload=payload):
                self.assert_rejected(payload)

    def test_huge_power_rejected_fast(self):
        start = time.perf_counter()
        self.assert_rejected("9**9**9")
        elapsed = time.perf_counter() - start
        self.assertLess(elapsed, 0.1)

        self.assert_rejected("2**10000")
        self.assert_rejected("0.1**-5000")

    def test_resource_limits(self):
        # Very long input
        self.assert_rejected("1+" * (MAX_LENGTH // 2) + "1")
        # Deeply nested parentheses
        deep_parens = "(" * (MAX_DEPTH + 1) + "1" + ")" * (MAX_DEPTH + 1)
        self.assert_rejected(deep_parens)
        # Deep AST without parentheses
        self.assert_rejected("-" * (MAX_DEPTH + 1) + "1")
        # Too many AST nodes
        self.assert_rejected("+".join(["1"] * 36))

    def test_edge_cases(self):
        self.assert_rejected("")
        self.assert_rejected("   ")
        self.assert_rejected("(-1) ** 0.5")
        self.assert_rejected(123)


if __name__ == "__main__":
    unittest.main()
