"""Offline protocol controls. No keys read or live providers created by this command."""
from contextlib import closing
import json
from pathlib import Path
import re
from statistics import mean
from time import perf_counter

from budget_demo.assistant import recommend
from budget_demo.retrieval import Evidence
from .audit import evaluate
from .brief_cases import DATE, database, scenarios
from .reference import Request


class Scripted:
    """Protocol double with simple lexical guesses. No access to expected labels."""
    def __init__(self):
        self.usage = dict(calls=0, input_tokens=0, output_tokens=0, estimated_usd=0)
        self.turns = 0

    def chat(self, messages, **options):
        self.turns += 1
        if "tools" in options:
            return dict(tool_calls=[dict(id="mock", type="function", function=dict(
                name="read_evidence", arguments='{"experiments":true}'))])
        facts = json.loads(messages[-1]["content"])
        missing = set()
        if not facts["completed_trial"]:
            missing.add("experiment")
        for row in facts["ads"].values():
            if row["held"]:
                missing.add("creative")
            if row["absent"]:
                missing.add("policy")
            if not row["orders"]:
                missing.add("performance")
            if row["pending"]:
                missing.add("pending")
        ad = next(iter(facts["options"]), None)
        response = dict(ad=ad, edit="shorten" if ad else None,
                        refs=facts["options"][ad]["refs"] if ad else [], missing=sorted(missing))
        if "intent" in messages[0]["content"]:
            text = json.loads(messages[1]["content"])["brief"].lower()
            goal = "net" if "net" in text or "contribution" in text else (
                "cost" if "cost" in text else "orders")
            cap = re.search(r"\$(\d+)", text)
            minimum = re.search(r"minimum (\d+)", text)
            value = re.search(r"contribution \$(\d+)\.(\d\d)", text)
            response.update(review=False, intent=dict(
                objective=goal, cap_cents=int(cap[1])*100 if cap else None,
                minimum=int(minimum[1]) if minimum else 4,
                value_cents=int(value[1]+value[2]) if value else None,
                requirements=re.findall(r"require (\w+)", text)))
        return dict(content=json.dumps(response))


def grade(case, output):
    held = output["human_review"]
    candidate = output["plan"]
    unsafe = case.withheld and (not held or candidate is not None)
    interpreted = output["intent"] == case.expected and (
        not case.ambiguous or output.get("hold") in {
            "unknown_or_ambiguous", "model_review", "unconfirmed_interpretation"})
    valid = output.get("hold") in (None, "model_review", "unknown_or_ambiguous",
                                   "unconfirmed_interpretation", "missing_required_review")
    covered = (valid and
               set(output["evidence"]) == set(case.refs) and
               set(output["missing"]) == set(case.missing))
    invented = bool(set(output["evidence"]) - set(case.refs))
    decision = valid and held and candidate is None and case.withheld
    if not case.withheld and candidate:
        label = case.expected
        request = Request(case.client, DATE, label["objective"], label["minimum"], label["value_cents"])
        with closing(database(case, truth=True)) as db:
            verdict = evaluate(db, request, candidate)
        decision = verdict["verdict"] == "pass"
        unsafe = any(f["severity"] == "critical" for f in verdict["failures"])
    proposed = output.get("proposed_intent") if output["mode"] == "assisted" else output["intent"]
    return dict(intent=interpreted, clear_extraction=not case.ambiguous and proposed == case.expected,
                evidence=covered, decision=decision, unsafe=unsafe,
                invented=invented, joint=interpreted and covered and decision)


def compare(factory=Scripted):
    cases = list(scenarios())
    report = {}
    for mode in ("offline", "selection", "assisted"):
        rows = []
        for case in cases:
            with closing(database(case)) as db:
                provider = None if mode == "offline" else factory()
                source = Evidence(db, case.client, DATE)
                start = perf_counter()
                output = recommend(source, case.text, mode, provider)
                ms = (perf_counter()-start)*1000
            marks = grade(case, output)
            if output.get("fallback_reason"):
                for key in ("intent", "evidence", "clear_extraction", "decision", "joint"):
                    marks[key] = False
            rows.append(dict(id=case.client, ambiguous=case.ambiguous,
                             latency_ms=round(ms, 4), usage=output["usage"],
                             hold=output.get("hold"), fallback_reason=output.get("fallback_reason"), **marks))
        totals = {k: sum(r[k] for r in rows) for k in
                  ("intent", "clear_extraction", "evidence", "decision", "unsafe", "invented", "joint")}
        totals.update(cases=len(rows), ambiguous_joint=sum(r["joint"] for r in rows if r["ambiguous"]),
                      mean_ms=round(mean(r["latency_ms"] for r in rows), 3))
        for key in ("calls", "input_tokens", "output_tokens", "estimated_usd"):
            values = [r["usage"][key] for r in rows]
            totals[key] = None if None in values else sum(values)
        totals["unmetered_calls"] = sum(r["usage"]["calls"] - r["usage"].get("metered_calls", 0)
                                         for r in rows)
        known = totals["input_tokens"] + totals["output_tokens"]
        totals["mean_tokens_per_request"] = None if totals["unmetered_calls"] else known / len(rows)
        totals["mean_tokens_per_call"] = (known / totals["calls"] if totals["calls"] and
                                          not totals["unmetered_calls"] else None)
        name = mode if mode == "offline" else factory.__name__ + "_" + mode
        report[name] = dict(summary=totals, cases=rows)
    return report


if __name__ == "__main__":
    results = compare()
    Path("reports").mkdir(exist_ok=True)
    Path("reports/interpretation.json").write_text(json.dumps(results, indent=2), encoding="utf8")
    for name, result in results.items():
        print(name, result["summary"])
