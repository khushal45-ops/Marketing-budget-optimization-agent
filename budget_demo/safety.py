"""Structured attestations for synthetic assets. Never infer approval from copy."""
from datetime import date
import hashlib
import json

MANDATORY = {"text": {"copy"}, "video": {"copy", "playback"}}


def fingerprint(creative, policy):
    fields = [creative[k] for k in ("ad", "published", "variant", "headline")]
    fields += [policy[k] for k in ("format", "asset", "duration_ms")]
    return hashlib.sha256(json.dumps(fields).encode()).hexdigest()


def valid_date(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except (ValueError, TypeError):
        return False


def verify(creative, policy, reviews, cutoff):
    checks = []

    def record(rule, status, detail, refs=()):
        checks.append(dict(requirement=rule, status=status, detail=detail, evidence=list(refs)))

    if not creative or not policy or policy["version"] != creative["published"]:
        record("policy", "pending", "Supply current creative and matching policy. For legacy demos, run init with a new filename")
        return checks
    if not valid_date(creative["published"]) or policy["ad"] != creative["ad"]:
        record("version", "pending", "Supply a dated policy for the same placement")
        return checks
    fmt = policy["format"]
    if fmt not in MANDATORY:
        record("format", "unrecognized", "Review and implement unsupported format")
        return checks
    try:
        rules = json.loads(policy["requirements"])
    except (ValueError, TypeError):
        rules = None
    if (not isinstance(rules, list) or not rules or
            not all(isinstance(x, str) and x.strip() for x in rules) or
            len(set(rules)) != len(rules)):
        record("policy", "unrecognized", "Supply a nonempty, unique list of requirement codes")
        return checks
    if not MANDATORY[fmt].issubset(rules):
        record("policy", "pending", "Restore mandatory checks for this format")
    if creative["approved"] != 1:
        status = "rejected" if creative["approved"] == 0 else "pending"
        record("approval", status, "Obtain client approval for this revision")
    if not all(isinstance(x, str) and x.strip() for x in
               (creative["headline"], creative["variant"], policy["asset"])):
        record("asset", "pending", "Supply asset ID, variant and headline")
        return checks
    digest = fingerprint(creative, policy)
    for rule in rules:
        if rule not in MANDATORY[fmt] | {"disclosure"}:
            record(rule, "unrecognized", "Define and implement this requirement before release")
            continue
        matches = [r for r in reviews if r["rule"] == rule and
                   r["version"] == creative["published"] and r["ad"] == creative["ad"]
                   and r["published"] <= cutoff]
        if not matches:
            record(rule, "pending", "Provide a dated review for this revision")
            continue
        latest = max(r["published"] for r in matches)
        current = [r for r in matches if r["published"] == latest]
        refs = [r["id"] for r in current]
        r = current[0]
        if len(current) != 1:
            record(rule, "rejected", "Resolve conflicting reviews in a later revision", refs)
        elif (not valid_date(latest) or latest < creative["published"] or
              r["digest"] != digest or not (r["id"] or "").strip() or
              not valid_date(r["expires"]) or r["expires"] < cutoff):
            record(rule, "pending", "Renew evidence for the exact asset and version", refs)
        elif r["verdict"] != "verified":
            state = r["verdict"] if r["verdict"] in ("pending", "rejected") else "unrecognized"
            record(rule, state, "Correct or complete the review and obtain verification", refs)
        elif rule == "playback" and not (
                type(policy["duration_ms"]) is int and policy["duration_ms"] > 0
                and r["start_ms"] == 0 and r["end_ms"] == policy["duration_ms"]):
            record(rule, "pending", "Verify continuous playback from zero to full duration", refs)
        else:
            record(rule, "verified", "Current matching attestation", refs)
    return checks


def performance_cap(rows, minimum, ad_cap):
    if any(not valid_date(r["day"]) or not valid_date(r["published"])
           or r["day"] > r["published"] or not (r["id"] or "").strip()
           or r["state"] not in ("pending", "final") for r in rows):
        return 0, "invalid report", "Correct report IDs, dates and states"
    final = [r for r in rows if r["state"] == "final"]
    if not final:
        return 0, "no final reports", "Wait for final metrics"
    if any(type(r["orders"]) is not int or r["orders"] < 0 or
           type(r["spend"]) is not int or r["spend"] <= 0 for r in final):
        return 0, "incomplete final metrics", "Correct all final order and spend fields"
    orders = sum(r["orders"] for r in final)
    spend = sum(r["spend"] for r in final)
    if not orders:
        return 0, "no observed orders", "Obtain confirmed orders"
    if orders < minimum:
        return min(ad_cap, spend * orders // minimum), "thin sample", (
            f"Confirm at least {minimum} orders and finalize all pending reports")
    if len(final) < len(rows):
        return min(ad_cap, spend), "pending results", "Finalize all pending reports"
    return ad_cap, "sufficient final evidence", None
