"""Original synthetic inventory for the public candidate."""
from fractions import Fraction
from unittest import TestCase

from optimization.metrics import cents, passes
from optimization.solver import Option, solve


class InventoryTests(TestCase):
    def test_shared_sponsors(self):
        slots = [("radio", name) for name in ("jazz", "news", "drama", "folk")]
        offers = [Option({slot: 1}, reward, 6)
                  for slot, reward in zip(slots, [9, 12, 8, 2])]
        limits = [(slots[:2], 4), (slots[1:3], 4)]
        self.assertEqual(solve(offers, 10, limits), [4, 0, 4, 2])

    def test_two_market_bundle_and_remainder(self):
        east, west = ("print", "east"), ("print", "west")
        offers = [Option({east: 12, west: 9}, 63, 3), Option({east: 1}, 2, 80)]
        self.assertEqual(solve(offers, 55, [([west], 12)]), [1, 34])

    def test_sponsorship_and_service_balance(self):
        slot = ("podcast", "intro")
        offers = [Option({slot: 6}, 13, risk={"support": 3}),
                  Option({slot: 5}, 2, risk={"support": -3}, exclusive=("day",)),
                  Option({slot: 4}, 9, exclusive=("day",))]
        self.assertEqual(solve(offers, 15, []), [1, 1, 0])
        self.assertEqual(solve(offers, 10, []), [0, 0, 1])

    def test_nested_ties_and_abstention(self):
        keys = [("search", x) for x in "XYZ"]
        offers = [Option({k: 1}, Fraction(2, 9), 25) for k in keys]
        self.assertEqual(solve(offers, 40, [(keys[:2], 28)]), [25, 3, 12])
        self.assertEqual(solve([], 0, []), [])
        self.assertEqual(solve([Option({keys[0]: 1}, -1)], 5, []), [0])

    def test_decimal_boundary(self):
        self.assertEqual(cents(Fraction(19, 20)), 95)
        rule = dict(secondary_operator="<=", secondary_limit_pct="12.5")
        self.assertTrue(passes(7, 56, rule))
        self.assertFalse(passes(7, 55, rule))
