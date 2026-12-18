import unittest

from optimization.metrics import cents, passes


class ArithmeticTests(unittest.TestCase):
    def test_exact_cents(self):
        self.assertEqual(cents("12.34"), 1234)
        with self.assertRaises(ValueError):
            cents("0.001")

    def test_missing_measurements(self):
        self.assertIsNone(passes(1, 0, {}))
        self.assertIsNone(passes(None, 5, {}))

    def test_threshold_direction_and_precision(self):
        policy = dict(secondary_limit_pct="33.33", secondary_operator="<=")
        self.assertFalse(passes(1, 3, policy))
        policy["secondary_operator"] = ">="
        self.assertTrue(passes(1, 3, policy))
        self.assertTrue(passes(3333, 10000, policy))
