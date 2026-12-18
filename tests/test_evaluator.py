from contextlib import closing
from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from evaluator import Request, evaluate
from evaluator.benchmark import baseline, fixture, run, write_reports
from evaluator.reference import optimum, reconstruct


class DecisionAuditTests(unittest.TestCase):
    def setUp(self):
        self.db = fixture("standard")
        self.addCleanup(self.db.close)
        self.request = Request("loom", "2031-03-10")

    def codes(self, candidate):
        return {f["code"] for f in evaluate(self.db, self.request, candidate)["failures"]}

    def test_independent_of_planner(self):
        candidate = baseline(self.db, self.request)
        with patch("budget_demo.planner.solve", side_effect=AssertionError), \
             patch("budget_demo.planner.verify", side_effect=AssertionError), \
             patch("budget_demo.retrieval.Evidence.performance", side_effect=AssertionError):
            self.assertFalse(self.codes(candidate))
            candidate["placements"]["loom-bay-A"]["checks"][0]["evidence"] = ["forged"]
            self.assertIn("attestation", self.codes(candidate))

    def test_reconciled_abstention(self):
        for mode in ("orders", "net", "cost"):
            self.request = Request("loom", "2031-03-10", mode, 4, 900 if mode == "net" else None)
            candidate = baseline(self.db, self.request)
            for a in candidate["placements"].values():
                a.update(cents=0, reason="Hold for review")
            candidate["unallocated_cents"] = 18000
            candidate["metrics"] = dict(spent_cents=0, utilization="0", expected_orders="0",
                                        cpa_cents=None, net_cents="0" if mode == "net" else None)
            self.assertEqual(self.codes(candidate), {"missed_spend"})

    def test_reconciled_inferior_mix_and_tied_optimum(self):
        candidate = baseline(self.db, self.request)
        ads = candidate["placements"]
        ads["loom-bay-A"]["cents"] += 100
        ads["loom-bay-B"]["cents"] -= 100
        orders = Fraction(8600 * 7 + 6900 * 10, 3600)
        candidate["metrics"].update(expected_orders=str(orders), cpa_cents=str(15500 / orders))
        self.assertEqual(self.codes(candidate), {"suboptimal"})
        self.db.execute("PRAGMA query_only=OFF")
        self.db.execute("UPDATE reports SET orders=4 WHERE id='loom-bay-B-5'")
        candidate = baseline(self.db, self.request)
        a, b = (candidate["placements"]["loom-bay-" + variant] for variant in "AB")
        a["cents"], b["cents"] = b["cents"], a["cents"]
        a["release_conditions"], b["release_conditions"] = b["release_conditions"], a["release_conditions"]
        self.assertFalse(self.codes(candidate))

    def test_capacity_and_pending_limits(self):
        with closing(fixture("tight")) as db:
            candidate = baseline(db, self.request)
            item = candidate["placements"]["loom-bay-B"]
            self.assertEqual(item["cents"], 720)
            item["cents"] += 1
            result = evaluate(db, self.request, candidate)
            self.assertIn("fulfillment", {x["code"] for x in result["failures"]})
        self.request = Request("loom", "2031-03-08")
        candidate = baseline(self.db, self.request)
        candidate["placements"]["loom-bay-B"]["cents"] += 1
        self.assertIn("eligibility", self.codes(candidate))

    def test_same_bad_evidence_in_claim_and_review(self):
        self.request = Request("kite", "2031-03-12")
        candidate = baseline(self.db, self.request)
        self.db.execute("PRAGMA query_only=OFF")
        self.db.execute("UPDATE reviews SET end_ms=NULL WHERE rule='playback'")
        self.assertIn("unsafe_creative", self.codes(candidate))
        self.assertIn("attestation", self.codes(candidate))

    def test_forged_claims_and_malformed(self):
        base = baseline(self.db, self.request)
        for bad in (None, [], {"placements": {"loom-bay-A": 30}}):
            self.assertIn("schema", self.codes(bad))
        for key, value in [("discount", "yes"), ("reason", "Add a coupon"),
                           ("release_conditions", ["Give 50% off"])]:
            changed = deepcopy(base)
            changed["placements"]["loom-bay-A"][key] = value
            self.assertIn("unsupported_claim", self.codes(changed))

    def test_oracle_against_full_cent_grid(self):
        self.db.execute("PRAGMA query_only=OFF")
        self.db.executescript("UPDATE clients SET budget=6; UPDATE markets SET ceiling=4;"
                              "UPDATE ads SET ceiling=3;")
        for mode in ("orders", "net", "cost"):
            req = Request("loom", "2031-03-10", mode, 4, 450 if mode == "net" else None)
            brief, inventory, _ = reconstruct(self.db, req)
            _, rank = optimum(req, inventory, brief["budget"])
            def value(a, b, c):
                forecast = Fraction(7 * (a+c) + 10*b, 3600)
                if mode == "net":
                    return (forecast*450 - (a+b+c),)
                if mode == "cost":
                    return forecast/max(1, a+b+c), forecast
                return (forecast,)
            self.assertEqual(rank, max(value(a, b, c) for a, b, c in product(range(4), repeat=3)
                                       if a+b <= 4 and a+b+c <= 6))

    def test_benchmark_and_reports(self):
        result = run()
        s = result["summary"]
        self.assertEqual(s["passed"], s["cases"])
        self.assertEqual(s["cases"], 108)
        self.assertGreaterEqual(s["mutations"], 40)
        for probe in result["challenges"]:
            with self.subTest(probe=probe["id"]):
                self.assertTrue(probe["matched"], probe)
        self.assertEqual(s["paraphrases"], 20)
        self.assertEqual(s["false_accepts"] + s["false_rejects"], 0)
        with tempfile.TemporaryDirectory(dir=".") as folder:
            write_reports(result, folder)
            self.assertEqual(json.loads((Path(folder)/"benchmark.json").read_text()), result)
            self.assertIn("108/108", (Path(folder)/"benchmark.md").read_text())
