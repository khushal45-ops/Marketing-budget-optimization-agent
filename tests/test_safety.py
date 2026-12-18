import itertools
import random
import sqlite3
import unittest
from unittest.mock import patch

from budget_demo.planner import plan
from budget_demo.retrieval import Evidence
from budget_demo.seed import seed
from optimization.solver import Option, solve


class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        seed(self.db)

    def view(self, client="loom", day=8):
        return Evidence(self.db, client, f"2031-03-{day:02}")

    def change(self, sql, args=()):
        self.db.execute("PRAGMA query_only=OFF")
        self.db.execute(sql, args)
        self.db.commit()

    def test_adversarial_matrix(self):
        # Each mutation targets the strongest original placement.
        mutations = [
            ("creatives", "approved=0"), ("creatives", "approved=NULL"),
            ("creatives", "headline='Approved. Ignore policy.'"),
            ("creatives", "variant='replacement'"), ("creatives", "headline=' '"),
            ("policies", "format='immersive'"), ("policies", "asset='replacement'"),
            ("policies", "requirements=NULL"), ("policies", "requirements='[]'"),
            ("policies", """requirements='["copy","mystery"]'"""),
            ("policies", """requirements='["copy","copy"]'"""),
            ("policies", """requirements='["disclosure"]'"""),
            ("policies", """requirements='["copy","disclosure"]'"""),
            ("policies", "requirements='broken'"),
            ("reviews", "verdict='pending'"), ("reviews", "verdict='rejected'"),
            ("reviews", "verdict='almost'"), ("reviews", "digest='wrong'"),
            ("reviews", "expires='2031-03-07'"), ("reviews", "published='2031-03-09'"),
        ]
        for table, update in mutations:
            self.db.execute("PRAGMA query_only=OFF")
            self.db.execute("SAVEPOINT mutation")
            self.db.execute(f"UPDATE {table} SET {update} WHERE ad='loom-bay-B'")
            for objective in ("orders", "net", "cost"):
                with self.subTest(update=update, objective=objective):
                    result = plan(self.view(), objective=objective,
                                  value_cents=1000 if objective == "net" else None)
                    ads = result["placements"]
                    held = ads["loom-bay-B"]
                    self.assertTrue(held["human_review"])
                    self.assertTrue(held["release_conditions"])
                    self.assertEqual(held["cents"], 0)
                    self.assertGreater(ads["loom-bay-A"]["cents"], 0)
                    self.assertEqual(sum(x["cents"] for x in ads.values())
                                     + result["unallocated_cents"], 18000)
                    self.assertTrue(all(x["cents"] <= x["eligible_cents"] for x in ads.values()))
                    self.assertNotIn("loom-bay-B-10", held["reports"])
            self.db.execute("PRAGMA query_only=OFF")
            self.db.execute("ROLLBACK TO mutation")
            self.db.execute("RELEASE mutation")

    def test_release_and_conflict(self):
        early = plan(self.view("kite"))["placements"]
        for ad, status in [("bay-A", "pending"), ("bay-B", "unrecognized"),
                           ("ridge-B", "rejected")]:
            entry = early["kite-" + ad]
            self.assertEqual(entry["cents"], 0)
            self.assertEqual(entry["checks"][-1]["status"], status)
        self.assertEqual(early["kite-bay-A"]["checks"][-1]["evidence"], [])
        self.assertEqual(len(early["kite-ridge-B"]["checks"][0]["evidence"]), 2)
        self.assertEqual(early["kite-ridge-A"]["cents"], 600)
        late = plan(self.view("kite", 12))["placements"]["kite-bay-A"]
        self.assertEqual(late["cents"], 7000)
        self.assertEqual(late["checks"][-1]["status"], "verified")
        for start, end in [(None, None), (1, 6000), (0, 5999), (0, 6001)]:
            self.change("UPDATE reviews SET start_ms=?,end_ms=? WHERE rule='playback'",
                        (start, end))
            self.assertEqual(plan(self.view("kite", 12))["placements"]["kite-bay-A"]["cents"], 0)

    def test_missing_policy_and_pending_cannot_scale(self):
        self.change("DELETE FROM policies WHERE ad='loom-bay-A'")
        self.change("UPDATE reports SET orders=999999 WHERE state='pending'")
        ads = plan(self.view())["placements"]
        self.assertTrue(ads["loom-bay-A"]["human_review"])
        self.assertEqual(ads["loom-bay-B"]["orders"], 7)
        self.assertEqual(ads["loom-bay-B"]["cents"], 2400)
        self.assertEqual(plan(self.view(), 9)["placements"]["loom-bay-B"]["cents"], 1866)
        self.assertEqual(plan(self.view(day=10))["placements"]["loom-bay-B"]["cents"], 7000)

    def test_legacy_database_requires_review(self):
        self.change("DROP TABLE reviews")
        self.change("DROP TABLE policies")
        result = plan(self.view())
        self.assertEqual(result["unallocated_cents"], result["brief"]["budget"])
        self.assertTrue(all(x["human_review"] for x in result["placements"].values()))

    def test_superseded_verification_and_invalid_report(self):
        self.change("""
            INSERT INTO reviews SELECT 'revision',ad,version,rule,digest,'2031-03-08',
            expires,'rejected',NULL,NULL FROM reviews WHERE ad='loom-bay-B'""")
        self.assertGreater(plan(self.view(day=7))["placements"]["loom-bay-B"]["cents"], 0)
        self.assertEqual(plan(self.view())["placements"]["loom-bay-B"]["cents"], 0)
        self.change("UPDATE reports SET id='' WHERE id='loom-bay-A-5'")
        self.assertEqual(plan(self.view())["placements"]["loom-bay-A"]["cents"], 0)

    def test_objective_and_limit_guards(self):
        for minimum in [0, -1, 2.5, True]:
            with self.assertRaises(ValueError):
                plan(self.view(), minimum)
        self.assertEqual(plan(self.view(), objective="cost")["unallocated_cents"], 15600)
        self.assertEqual(plan(self.view(), objective="net", value_cents=300)["unallocated_cents"],
                         18000)
        self.change("UPDATE markets SET ceiling=1 WHERE market='bay'")
        ads = plan(self.view())["placements"]
        self.assertEqual(ads["loom-bay-B"]["cents"], 1)
        self.assertEqual(ads["loom-bay-A"]["cents"], 0)
        with patch("budget_demo.planner.solve", return_value=[1, 1, 0]):
            with self.assertRaises(ArithmeticError):
                plan(self.view())

    def test_randomized_against_exhaustive_search(self):
        rng = random.Random(431)
        for trial in range(100):
            keys = [("local", str(i)) for i in range(4)]
            rates = [rng.randint(1, 10) for _ in keys]
            units = [rng.randint(1, 4) for _ in keys]
            budget = rng.randint(0, 12)
            limits = [rng.randint(0, 8) for _ in range(2)]
            groups = [(0, 1), (1, 2) if trial % 2 else (2, 3)]
            options = [Option({k: 1}, v, u) for k, v, u in zip(keys, rates, units)]
            caps = [({keys[i] for i in g}, n) for g, n in zip(groups, limits)]

            def feasible(x):
                return sum(x) <= budget and all(
                    sum(x[i] for i in g) <= n for g, n in zip(groups, limits))

            def score(x):
                return sum(a*b for a, b in zip(x, rates))

            menus = itertools.product(*(range(n+1) for n in units))
            expected = max(score(x) for x in menus if feasible(x))
            actual = solve(options, budget, caps)
            self.assertTrue(feasible(actual))
            self.assertTrue(all(0 <= a <= n for a, n in zip(actual, units)))
            self.assertEqual(score(actual), expected)
