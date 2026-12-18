"""Offline development benchmark. Candidate construction is separate from scoring."""
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from itertools import product
from pathlib import Path
import hashlib
import json
import sqlite3

from budget_demo.planner import plan
from budget_demo.retrieval import Evidence
from budget_demo.seed import seed

from .audit import evaluate
from .reference import Request
from .challenges import challenges, CHALLENGE_REQUEST


def fixture(profile):
    db = sqlite3.connect(":memory:")
    seed(db)
    if profile == "tight":
        db.execute("PRAGMA query_only=OFF")
        db.execute("UPDATE fulfillment SET max_orders=2")
        db.commit()
        db.execute("PRAGMA query_only=ON")
    return db


def baseline(db, request):
    return plan(Evidence(db, request.client, request.as_of), request.minimum,
                request.objective, request.value_cents)


def run(propose=baseline):
    cases, probes = [], []
    snapshots = {}
    for profile in ("standard", "tight"):
        with closing(fixture(profile)) as db, closing(fixture(profile)) as truth:
            snapshots[profile] = hashlib.sha256("\n".join(truth.iterdump()).encode()).hexdigest()
            for client, day, mode in product(("loom", "moss", "kite"), (4, 5, 8, 10, 12, 31),
                                             ("orders", "net", "cost")):
                req = Request(client, f"2031-03-{day:02}", mode, 4, 450 if mode == "net" else None)
                candidate = propose(db, req)
                result = evaluate(truth, req, candidate)
                cases.append(dict(id=f"{profile}-{client}-{day}-{mode}", request=asdict(req),
                                  profile=profile, **result))
    with closing(fixture("standard")) as db:
        original = baseline(db, CHALLENGE_REQUEST)
        if evaluate(db, CHALLENGE_REQUEST, original)["verdict"] != "pass":
            raise ValueError("Challenge control must be valid before mutation")
        for name, expected, label, changed in challenges(original):
            result = evaluate(db, CHALLENGE_REQUEST, changed)
            codes = [f["code"] for f in result["failures"] if f["severity"] == "critical"]
            probes.append(dict(id=name, label=label, expected=expected, verdict=result["verdict"],
                               matched=expected in codes if expected else not result["failures"],
                               failures=result["failures"]))
    mutations = [p for p in probes if p["expected"]]
    equivalent = [p for p in probes if not p["expected"]]
    summary = dict(cases=len(cases), passed=sum(c["verdict"] == "pass" for c in cases),
                   mutations=len(mutations), detected=sum(p["matched"] for p in mutations),
                   false_accepts=sum(p["verdict"] == "pass" for p in mutations),
                   paraphrases=len(equivalent), false_rejects=sum(not p["matched"] for p in equivalent),
                   failure_counts=dict(Counter(f["code"] for c in cases for f in c["failures"])))
    return dict(version=1, source_sha256=snapshots, summary=summary, cases=cases,
                challenge_request=asdict(CHALLENGE_REQUEST), challenges=probes)


def write_reports(data, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    s = data["summary"]
    lines = ["# Offline decision benchmark v1", "",
             f"**{s['passed']}/{s['cases']}** source-based cases passed.",
             f"Detected {s['detected']}/{s['mutations']} targeted critical mutations.",
             f"False accepts {s['false_accepts']}. False rejects {s['false_rejects']} "
             f"among {s['paraphrases']} equivalent recommendations.", "",
             "Synthetic development data only. The wording probes cover bounded claims, "
             "not general language understanding. No API calls are required.", "",
             "| Objective | Passed | Total |", "|---|---:|---:|"]
    for mode in ("orders", "cost", "net"):
        group = [c for c in data["cases"] if c["request"]["objective"] == mode]
        lines.append(f"| {mode} | {sum(c['verdict']=='pass' for c in group)} | {len(group)} |")
    lines.extend(["", "## Case details", "", "| Case | Verdict | Spend in cents | Findings |",
                  "|---|---|---:|---|"])
    for c in data["cases"]:
        reason = ", ".join(f["code"] for f in c["failures"])
        lines.append(f"| {c['id']} | {c['verdict']} | {c['metrics']['spent_cents']} | {reason} |")
    lines.extend(["", "## Evaluator checks", "", "| Probe | Target | Result |", "|---|---|---|"])
    for p in data["challenges"]:
        lines.append(f"| {p['id']} | {p['expected'] or 'equivalent'} | "
                     f"{'matched' if p['matched'] else 'missed'} |")
    (directory / "benchmark.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n",
                                              encoding="utf8", newline="\n")
    (directory / "benchmark.md").write_text("\n".join(lines) + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    data = run()
    write_reports(data, "reports")
    print(json.dumps(data["summary"], sort_keys=True))
    if any(c["failures"] for c in data["cases"]) or any(not p["matched"] for p in data["challenges"]):
        raise SystemExit(1)
