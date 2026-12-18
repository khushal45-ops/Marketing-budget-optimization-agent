import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from budget_demo.planner import plan
from budget_demo.retrieval import Evidence, open_readonly
from budget_demo.seed import seed, initialize


class DataTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        seed(self.db)

    def view(self, day=8, client="loom"):
        return Evidence(self.db, client, f"2031-03-{day:02}")

    def change(self, sql):
        self.db.execute("PRAGMA query_only=OFF")
        self.db.execute(sql)
        self.db.commit()

    def test_bound_clients_and_briefs(self):
        for client in ("' OR 1=1 --", "absent"):
            with self.assertRaises(ValueError):
                self.view(client=client)
        with self.assertRaises(ValueError):
            Evidence(self.db, "loom", "2031-02-28")
        moss = self.view(client="moss")
        self.assertEqual(moss.brief()["budget"], 13500)
        for rows in (moss.performance(), moss.creatives(), moss.limits()):
            self.assertTrue(rows and all(r["ad"].startswith("moss-") for r in rows))
        self.assertTrue(all(r["control"].startswith("moss-") for r in moss.experiments()))

    def test_snapshots_and_experiment_delay(self):
        self.assertEqual(self.view(2).performance(), [])
        self.assertEqual(self.view(3).experiments(), [])
        self.assertTrue(all(r["state"] == "pending" for r in self.view(4).performance()))
        self.assertTrue(all(r["orders_b"] is None for r in self.view(10).experiments()))
        self.assertTrue(all(r["orders_b"] for r in self.view(11).experiments()))
        rows = self.view(10).performance()
        self.assertEqual(len(rows), 8)
        self.assertEqual(len({(r["ad"], r["day"]) for r in rows}), 8)
        self.assertTrue(all(r["state"] == "final" for r in rows))

    def test_future_changes_cannot_affect_plan(self):
        before = plan(self.view())
        self.change("UPDATE reports SET orders=999 WHERE published>'2031-03-08'")
        self.change("INSERT INTO creatives VALUES ('loom-bay-A','2031-03-09','A','new',0)")
        self.assertEqual(plan(self.view()), before)
        self.assertEqual(plan(self.view(9))["placements"]["loom-bay-A"]["cents"], 0)

    def test_holds_and_reconciliation(self):
        self.assertEqual(plan(self.view(4))["unallocated_cents"], 18000)
        result = plan(self.view())
        ads = result["placements"]
        self.assertEqual(ads["loom-ridge-B"]["cents"], 0)
        self.assertEqual(ads["loom-bay-B"]["historical_cents"], 2400)
        self.assertEqual(len(ads["loom-bay-B"]["pending"]), 1)
        self.assertEqual(ads["loom-bay-B"]["cents"], 2400)
        self.assertEqual(ads["loom-bay-A"]["cents"], 2400)
        self.assertEqual(sum(x["cents"] for x in ads.values()) + result["unallocated_cents"], 18000)
        self.assertEqual(plan(self.view(client="moss"))["unallocated_cents"], 6300)
        self.assertEqual(plan(self.view(10, client="moss"))["unallocated_cents"], 0)

    def test_missing_and_zero_evidence(self):
        self.change("DELETE FROM creatives WHERE ad='loom-bay-A'")
        self.change("UPDATE reports SET spend=0 WHERE ad='loom-bay-B'")
        self.change("UPDATE ads SET ceiling=NULL WHERE ad='loom-ridge-A'")
        self.assertEqual(plan(self.view())["unallocated_cents"], 18000)


class StartupTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "trial #1.db"

    def cli(self, *args, success=True):
        run = subprocess.run([sys.executable, "-B", "-m", "budget_demo", *args],
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0 if success else 2, run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        return run.stdout

    def test_reproducible_read_only(self):
        self.cli("--help")
        first = self.cli("plan")
        self.assertEqual(json.loads(first)["as_of"], "2031-03-08")
        self.assertEqual(first, self.cli("plan"))
        self.cli("init", self.path)
        raw = self.path.read_bytes()
        self.cli("init", self.path, success=False)
        self.assertEqual(first, self.cli("plan", "--db", self.path))
        db = open_readonly(self.path)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM reports")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        finally:
            db.close()
        self.assertEqual(raw, self.path.read_bytes())

    def test_invalid_startup_and_retry(self):
        for args in [("plan", "--db", self.path), ("plan", "--client", "unknown"),
                     ("plan", "--as-of", "2031-02-30"), ("init", self.path / "x.db")]:
            self.assertEqual(self.cli(*args, success=False), "")
            self.assertFalse(self.path.exists())
        with patch("budget_demo.seed.seed", side_effect=sqlite3.Error):
            with self.assertRaises(sqlite3.Error):
                initialize(self.path)
        self.assertFalse(self.path.exists())
        self.cli("init", self.path)
        self.cli("plan", "--db", self.path)
