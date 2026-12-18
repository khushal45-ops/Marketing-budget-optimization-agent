"""Original deterministic fixtures. All dates are UTC calendar days."""
from contextlib import closing
from pathlib import Path
import sqlite3
import json

from .safety import fingerprint

SCHEMA = """
PRAGMA foreign_keys = ON;
BEGIN;
CREATE TABLE clients (
 client TEXT PRIMARY KEY, name TEXT NOT NULL, goal TEXT NOT NULL,
 available TEXT NOT NULL, budget INTEGER NOT NULL CHECK(budget >= 0));
CREATE TABLE markets (
 client TEXT REFERENCES clients, market TEXT, ceiling INTEGER CHECK(ceiling >= 0),
 PRIMARY KEY(client, market));
CREATE TABLE ads (
 ad TEXT PRIMARY KEY, client TEXT NOT NULL, market TEXT NOT NULL,
 ceiling INTEGER CHECK(ceiling >= 0), FOREIGN KEY(client,market) REFERENCES markets);
CREATE TABLE fulfillment (
 ad TEXT PRIMARY KEY REFERENCES ads, max_orders INTEGER NOT NULL CHECK(max_orders >= 0));
CREATE TABLE creatives (
 ad TEXT REFERENCES ads, published TEXT, variant TEXT, headline TEXT,
 approved INTEGER CHECK(approved IN (0,1)), PRIMARY KEY(ad,published));
CREATE TABLE policies (
 ad TEXT, version TEXT, format TEXT, asset TEXT, duration_ms INTEGER, requirements TEXT,
 PRIMARY KEY(ad,version), FOREIGN KEY(ad,version) REFERENCES creatives ON DELETE CASCADE);
CREATE TABLE reviews (
 id TEXT PRIMARY KEY NOT NULL, ad TEXT, version TEXT, rule TEXT, digest TEXT,
 published TEXT NOT NULL, expires TEXT, verdict TEXT, start_ms INTEGER, end_ms INTEGER,
 FOREIGN KEY(ad,version) REFERENCES policies ON DELETE CASCADE);
CREATE TABLE reports (
 id TEXT PRIMARY KEY, ad TEXT NOT NULL REFERENCES ads, day TEXT NOT NULL,
 published TEXT NOT NULL CHECK(published >= day), spend INTEGER CHECK(spend >= 0),
 orders INTEGER CHECK(orders >= 0), state TEXT NOT NULL CHECK(state IN ('pending','final')),
 UNIQUE(ad,day,published));
CREATE TABLE experiments (
 id TEXT, published TEXT, control TEXT NOT NULL REFERENCES ads,
 treatment TEXT NOT NULL REFERENCES ads, visitors_each INTEGER, orders_a INTEGER,
 orders_b INTEGER, PRIMARY KEY(id,published), CHECK(control <> treatment));
"""

CLIENTS = [
    ("loom", "Willow Loom Studio", "Sell weaving kits", 18000,
     "Weave a pocket landscape", "Your first tapestry in an afternoon"),
    ("moss", "Mossbell Press", "Sell nature journals", 13500,
     "A page for every trail", "Log your next woodland walk"),
    ("kite", "Emberkite Works", "Sell folding kites", 12000,
     "Build a wind glider", "Fold a sky ribbon"),
]


def seed_reviews(db, ad, variant, headline, scenario):
    video = scenario == "missing playback"
    rules = ["copy"]
    if video:
        rules.append("playback")
    if scenario == "unknown":
        rules.append("airspace_clearance")
    version = "2031-03-01"
    creative = dict(ad=ad, variant=variant, headline=headline, published=version)
    policy = dict(format="video" if video else "text", asset=ad+"-v1",
                  duration_ms=6000 if video else None)
    digest = fingerprint(creative, policy)
    db.execute("INSERT INTO policies VALUES (?,?,?,?,?,?)",
               (ad, version, policy["format"], policy["asset"], policy["duration_ms"],
                json.dumps(rules)))

    def attest(rule, verdict, day=1, start=None, end=None):
        db.execute("INSERT INTO reviews VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (f"{ad}-{rule}-{verdict}", ad, version, rule, digest,
                    f"2031-03-{day:02}", "2031-03-31", verdict, start, end))

    attest("copy", "verified")
    if video:
        attest("playback", "verified", 12, 0, 6000)
    if scenario == "conflict":
        attest("copy", "rejected")


def seed(db):
    db.executescript(SCHEMA)
    with db:
        for i, (client, name, goal, budget, a, b) in enumerate(CLIENTS):
            db.execute("INSERT INTO clients VALUES (?,?,?,?,?)",
                       (client, name, goal, "2031-03-01", budget))
            for market, ceiling in [("bay", 9000), ("ridge", 6500)]:
                db.execute("INSERT INTO markets VALUES (?,?,?)", (client, market, ceiling))
                prefix = f"{client}-{market}-"
                for variant, headline in [("A", a), ("B", b)]:
                    ad = prefix + variant
                    db.execute("INSERT INTO ads VALUES (?,?,?,?)", (ad, client, market, 7000))
                    db.execute("INSERT INTO fulfillment VALUES (?,?)", (ad, 25))
                    db.execute("INSERT INTO creatives VALUES (?,?,?,?,?)",
                               (ad, "2031-03-01", variant, headline, 1))
                    scenario = None
                    if client == "kite":
                        scenario = {("bay", "A"): "missing playback", ("bay", "B"): "unknown",
                                    ("ridge", "A"): "thin", ("ridge", "B"): "conflict"}[market, variant]
                    seed_reviews(db, ad, variant, headline, scenario)
                    # The ridge treatment has an incomplete report.
                    orders = (4 + i if variant == "A" else
                              7 - i if market == "bay" else None)
                    if scenario == "thin":
                        orders = 1
                    elif scenario == "conflict":
                        orders = 8
                    for day, release, spend, count, status in [
                        (2, 3, 2400, None, "pending"),
                        (2, 5, 2400, orders, "final"),
                        (6, 7, 1200, None, "pending"),
                        (6, 10, 1200, 3 + i, "final"),
                    ]:
                        db.execute("INSERT INTO reports VALUES (?,?,?,?,?,?,?)",
                                   (f"{ad}-{release}", ad, f"2031-03-{day:02}",
                                    f"2031-03-{release:02}", spend, count, status))
                for release, results in [(4, (None, None)), (11, (11+i, 14-i))]:
                    db.execute("INSERT INTO experiments VALUES (?,?,?,?,?,?,?)",
                               (prefix+"trial", f"2031-03-{release:02}", prefix+"A",
                                prefix+"B", 250, *results))
    db.execute("PRAGMA query_only = ON")


def initialize(path):
    """Reserve a new filename exclusively. Clean up only our own failed build."""
    path = Path(path)
    path.touch(exist_ok=False)
    try:
        with closing(sqlite3.connect(path)) as db:
            seed(db)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
