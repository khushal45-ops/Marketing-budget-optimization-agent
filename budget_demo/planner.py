from collections import defaultdict
from fractions import Fraction

from optimization.solver import Option, solve
from .safety import performance_cap, verify

# Poisson count relative standard error 1/sqrt(n) <= 50% for n >= 4.
DEFAULT_MIN_ORDERS = 4


def plan(source, minimum=DEFAULT_MIN_ORDERS, objective="orders", value_cents=None):
    if type(minimum) is not int or minimum < 1:
        raise ValueError("Minimum orders must be a positive integer")
    if objective not in ("orders", "cost", "net"):
        raise ValueError("Unknown objective")
    if objective == "net" and (type(value_cents) is not int or value_cents <= 0):
        raise ValueError("Net value requires a positive --value-cents")
    if objective != "net" and value_cents is not None:
        raise ValueError("Use --value-cents only with --objective net")
    brief = source.brief()
    cutoff = source.params["cutoff"]
    creatives = {c["ad"]: c for c in source.creatives()}
    policies = {(p["ad"], p["version"]): p for p in source.policies()}
    reviews, reports = defaultdict(list), defaultdict(list)
    for row in source.reviews():
        reviews[row["ad"]].append(row)
    for row in source.performance():
        reports[row["ad"]].append(row)

    options, decisions = [], {}
    caps: dict[str, tuple[set[tuple[str, str]], int]] = {}
    for limit in source.limits():
        ad, market = limit["ad"], limit["market"]
        creative = creatives.get(ad)
        version = creative and creative["published"]
        policy = policies.get((ad, version))
        checks = verify(creative, policy, reviews[ad], cutoff)
        failures = [c for c in checks if c["status"] != "verified"]
        rows = [r for r in reports[ad] if version and r["day"] >= version]
        final = [r for r in rows if r["state"] == "final"]
        release = [c["detail"] for c in failures]
        entry = decisions[ad] = dict(
            cents=0, creative=creative, policy=policy, limits=limit, checks=checks,
            human_review=bool(failures), release_conditions=release, eligible_cents=0,
            reports=[r["id"] for r in final],
            pending=[r["id"] for r in rows if r["state"] == "pending"])
        if failures:
            entry["reason"] = "creative hold: " + ", ".join(
                f"{c['requirement']} {c['status']}" for c in failures)
            continue
        if any(type(limit[k]) is not int or limit[k] <= 0 for k in ("ad_cap", "market_cap")):
            entry["reason"] = "missing or invalid spending limit"
            release.append("Supply positive ad and market limits")
            continue
        cap, basis, condition = performance_cap(rows, minimum, limit["ad_cap"])
        entry.update(performance_cap_cents=cap, performance_basis=basis)
        if condition:
            release.append(condition)
        if not cap:
            entry["reason"] = basis
            continue
        spend = sum(r["spend"] for r in final)
        orders = sum(r["orders"] for r in final)
        entry.update(historical_cents=spend, orders=orders)
        rate = Fraction(orders, spend)
        capacity = limit["max_orders"]
        if type(capacity) is not int or capacity < 0:
            entry["reason"] = "missing or invalid fulfillment capacity"
            release.append("Supply verified order capacity or regenerate the demo database")
            continue
        if capacity // rate < cap:
            cap = capacity // rate
            release.append("Increase verified fulfillment capacity")
        if cap == 0:
            entry["reason"] = "no fulfillment capacity"
            continue
        score = rate * value_cents - 1 if objective == "net" else rate
        if score <= 0:
            entry["reason"] = "nonpositive expected margin"
            release.append("Demonstrate positive expected margin")
            continue
        key = (market, ad)
        entry["eligible_cents"] = cap
        options.append(Option({key: 1}, score, cap))
        caps.setdefault(market, (set(), limit["market_cap"]))[0].add(key)

    # With divisible spend and no minimum purchase, the best rate minimizes CPA.
    if objective == "cost" and options and brief["budget"]:
        best = max(o.value for o in options)
        for option in options:
            if option.value < best:
                option.units = 0

    amounts = solve(options, brief["budget"], list(caps.values()))
    totals: defaultdict[str, int] = defaultdict(int)
    for option, amount in zip(options, amounts, strict=True):
        market, ad = next(iter(option.costs))
        entry = decisions[ad]
        totals[market] += amount
        if (type(amount) is not int or not 0 <= amount <= option.units or
                totals[market] > entry["limits"]["market_cap"]):
            raise ArithmeticError("Unsafe placement or market allocation")
        entry.update(cents=amount, reason="funded" if amount else "budget or market cap")
        if not option.units:
            entry["reason"] = "higher cost per order"
            entry["release_conditions"].append("Match the lowest verified cost per order")
        elif amount < option.units:
            entry["release_conditions"].append("Free client budget or market capacity")
        elif amount == entry["limits"]["ad_cap"]:
            entry["release_conditions"].append("Authorize additional ad capacity")
    remaining = brief["budget"] - sum(amounts)
    if type(remaining) is not int or remaining < 0:
        raise ArithmeticError("Unsafe budget total")
    forecast = sum((Fraction(x["orders"] * x["cents"], x["historical_cents"])
                    for x in decisions.values() if x["cents"]), Fraction())
    spent = sum(amounts)
    metrics = dict(spent_cents=spent, expected_orders=str(forecast),
                   cpa_cents=str(spent / forecast) if forecast else None,
                   utilization=str(Fraction(spent, brief["budget"])) if brief["budget"] else None,
                   net_cents=str(forecast * value_cents - spent) if value_cents else None)
    return dict(metrics=metrics, brief=brief, as_of=cutoff, placements=decisions, minimum_orders=minimum,
                objective=objective, value_cents=value_cents, unallocated_cents=remaining,
                experiments=source.experiments())
