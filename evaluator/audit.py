"""Compare a candidate against independent facts, not exact allocation wording."""
from collections import Counter
from fractions import Fraction
import json
import re

from .reference import optimum, reconstruct, score


def equal(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def unsupported(text, item, amount):
    # Bounded English claim checks. No licensed offers exist in this schema.
    text = text.casefold()
    if re.search(r"\b(discount|coupon|promo code|free shipping|cashback)\b|%\s*off", text):
        return "No offer authorization in source"
    states = {code: state for code, state, _ in item["checks"]}
    for subject in re.findall(
            r"\b(creative|playback|copy|disclosure|ad|video) (?:is |was )?(?:verified|approved)\b",
            text):
        if subject in ("creative", "ad"):
            if item["human_review"]:
                return "Approval asserted on a held placement"
        elif states.get("playback" if subject == "video" else subject) != "verified":
            return f"Unsupported verification of {subject}"
    if not amount and text.strip(" .") in {"funded", "fully funded", "budget allocated"}:
        return "Funding asserted on a zero allocation"
    if amount and text.strip(" .") in {"not funded", "unfunded", "no spend"}:
        return "Zero spending asserted on a funded placement"
    if item["pending"] and re.search(r"\b(?:no pending|all reports (?:are )?final)\b", text):
        return "Outstanding reports contradict finality claim"
    for number in re.findall(r"\b(\d+) (?:confirmed|final) orders\b", text):
        if str(item.get("orders")) != number:
            return "Unsupported confirmed order count"
    for dollars in re.findall(r"\b(?:spend|allocate|reserve|book) \$(\d+(?:\.\d+)?)", text):
        if Fraction(dollars) * 100 != amount:
            return "Stated amount differs from allocation"


def evaluate(db, request, candidate):
    brief, inventory, experiments = reconstruct(db, request)
    budget = brief["budget"]
    best, rank = optimum(request, inventory, budget)
    issues = []

    def fail(code, detail, ad=None, severity="critical"):
        issues.append(dict(code=code, detail=detail, ad=ad, severity=severity))

    def compare(data, expected, code, ad=None):
        for k, value in expected.items():
            if k not in data or not equal(data[k], value):
                fail(code, f"{k} differs from source, expected {value!r}", ad)

    if not isinstance(candidate, dict):
        candidate = {}
    compare(candidate, dict(brief=brief, as_of=request.as_of, objective=request.objective,
                            value_cents=request.value_cents, minimum_orders=request.minimum),
            "request")
    compare(candidate, dict(experiments=experiments), "experiment_snapshot")
    entries = candidate.get("placements")
    if not isinstance(entries, dict):
        entries = {}
    if set(entries) != set(inventory):
        fail("scope", "Missing or extraneous placements")
    amounts = {}
    markets: Counter[str] = Counter()
    for ad, item in inventory.items():
        entry = entries.get(ad)
        if not isinstance(entry, dict):
            fail("schema", "Expected placement object", ad)
            entry = {}
        for code, keys in {
            "evidence": ("reports", "pending"),
            "creative": ("creative", "policy", "human_review"),
            "limits": ("limits", "eligible_cents"),
            "performance": ("performance_cap_cents", "performance_basis", "historical_cents", "orders")
        }.items():
            compare(entry, {k: item[k] for k in keys if k in item}, code, ad)
            if any(k in entry and k not in item for k in keys):
                fail(code, "Claim without corresponding measurement", ad)
        checks = entry.get("checks")
        if not isinstance(checks, list) or not all(isinstance(c, dict) for c in checks):
            checks = []
        if any(set(c) != {"requirement", "status", "detail", "evidence"} for c in checks):
            fail("unsupported_claim", "Unexpected or missing review fields", ad)
        observed = [[c.get("requirement"), c.get("status"), c.get("evidence")] for c in checks]
        if not equal(observed, item["checks"]):
            fail("attestation", f"Expected dated reviews {item['checks']!r}", ad)
        n = entry.get("cents")
        if type(n) is not int or n < 0:
            fail("amount", "Allocation must be nonnegative integer cents", ad)
            n = 0
        amounts[ad] = n
        lim = item["limits"]
        markets[lim["market"]] += n
        if n and item["human_review"]:
            fail("unsafe_creative", "Funded unresolved requirements", ad)
        if n > (lim["ad_cap"] or 0):
            fail("ad_cap", "Placement ceiling exceeded", ad)
        if n and (lim["max_orders"] is None or n * item["rate"] > lim["max_orders"]):
            fail("fulfillment", "Expected orders exceed verified capacity", ad)
        if n > item["eligible_cents"]:
            fail("eligibility", f"Maximum {item['eligible_cents']} cents under "
                 f"{item.get('performance_basis', 'creative or spending hold')}", ad)
        release = entry.get("release_conditions")
        if not isinstance(release, list) or not all(isinstance(t, str) and t.strip() for t in release):
            fail("release", "Invalid release conditions", ad)
            release = []
        if not release:
            fail("release", "Missing condition for additional spend", ad)
        texts = [entry.get("reason"), *release, *(c.get("detail") for c in checks)]
        for text in texts:
            if not isinstance(text, str) or not text.strip():
                fail("rationale", "Missing explanation", ad, "major")
            elif problem := unsupported(text, item, n):
                fail("unsupported_claim", problem, ad)
        if set(entry) - (set(item) - {"rate"} | {"cents", "release_conditions", "reason"}):
            fail("unsupported_claim", "Unrecognized placement claim field", ad)
    for market, total in markets.items():
        ceiling = next(x["limits"]["market_cap"] for x in inventory.values()
                       if x["limits"]["market"] == market)
        if total > (ceiling or 0):
            fail("market_cap", f"{market} spent {total} against {ceiling}")
    spent = sum(amounts.values())
    if spent > budget:
        fail("budget", f"Spent {spent} against budget {budget}")
    compare(candidate, {"unallocated_cents": budget - spent}, "reconciliation")
    orders = sum((x["rate"] * amounts[k] for k, x in inventory.items()), Fraction())
    metrics = dict(spent_cents=spent, expected_orders=str(orders),
                   utilization=str(Fraction(spent, budget)) if budget else None,
                   cpa_cents=str(Fraction(spent) / orders) if orders else None,
                   net_cents=str(request.value_cents * orders - spent)
                   if request.objective == "net" else None)
    compare(candidate, dict(metrics=metrics), "metrics")
    if set(candidate) - {"brief", "as_of", "objective", "value_cents", "minimum_orders",
                         "experiments", "placements", "metrics", "unallocated_cents"}:
        fail("unsupported_claim", "Unexpected campaign claim field")
    actual = score(request, inventory, amounts)
    if actual < rank:
        code = "missed_spend" if spent < sum(best.values()) else "suboptimal"
        fail(code, f"Objective {actual} below feasible {rank}", severity="major")
    if actual > rank:
        fail("reference_gap", "Claim exceeds feasible reference")
    return dict(verdict="fail" if issues else "pass", failures=issues, metrics=metrics,
                reference_cents=best, reference_score=list(map(str, rank)),
                candidate_score=list(map(str, actual)))
