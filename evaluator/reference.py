"""Independent SQLite snapshot and exact small-menu oracle."""
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from itertools import permutations
import hashlib
import json
import sqlite3


@dataclass(frozen=True)
class Request:
    client: str
    as_of: str
    objective: str = "orders"
    minimum: int = 4
    value_cents: int | None = None

    def __post_init__(self):
        if (date.fromisoformat(self.as_of).isoformat() != self.as_of or
                self.objective not in {"orders", "cost", "net"} or
                type(self.minimum) is not int or self.minimum <= 0):
            raise ValueError("Invalid benchmark request")
        if self.objective == "net":
            if type(self.value_cents) is not int or self.value_cents <= 0:
                raise ValueError("Missing unit contribution")
        elif self.value_cents is not None:
            raise ValueError("Unexpected contribution")


def iso(day):
    try:
        return date.fromisoformat(day).isoformat() == day
    except (TypeError, ValueError):
        return False


def attest(c, p, reviews, day):
    """Return requirement, disposition and current review IDs."""
    if not c or not p:
        return [("policy", "pending", [])]
    if not iso(c["published"]):
        return [("version", "pending", [])]
    kind = p["format"]
    if kind not in ("text", "video"):
        return [("format", "unrecognized", [])]
    try:
        codes = json.loads(p["requirements"])
    except (ValueError, TypeError):
        codes = None
    if (type(codes) is not list or not codes or
            any(type(x) is not str or not x.strip() for x in codes) or len(set(codes)) != len(codes)):
        return [("policy", "unrecognized", [])]
    result: list[tuple[str, str, list[str]]] = []
    if "copy" not in codes or (kind == "video" and "playback" not in codes):
        result.append(("policy", "pending", []))
    if c["approved"] != 1:
        result.append(("approval", "pending" if c["approved"] is None else "rejected", []))
    if any(not isinstance(x, str) or not x.strip() for x in
           (c["variant"], c["headline"], p["asset"])):
        return result + [("asset", "pending", [])]
    duration = p["duration_ms"]
    raw = [c["ad"], c["published"], c["variant"], c["headline"], kind, p["asset"], duration]
    digest = hashlib.sha256(json.dumps(raw).encode("utf8")).hexdigest()
    for code in codes:
        if code not in ("copy", "disclosure") and not (kind == "video" and code == "playback"):
            result.append((code, "unrecognized", []))
            continue
        records = [r for r in reviews if r["rule"] == code and r["rank_no"] == 1]
        status = "pending"
        if len(records) > 1:
            status = "rejected"
        elif records:
            r = records[0]
            if (iso(r["expires"]) and iso(r["published"]) and r["id"].strip()
                    and c["published"] <= r["published"] <= day <= r["expires"]
                    and r["digest"] == digest):
                status = r["verdict"]
                if status not in ("verified", "pending", "rejected"):
                    status = "unrecognized"
                if code == "playback" and status == "verified":
                    if (type(duration) is not int or duration <= 0 or
                            (r["start_ms"], r["end_ms"]) != (0, duration)):
                        status = "pending"
        result.append((code, status, sorted(r["id"] for r in records)))
    return result


def reconstruct(db, request):
    cursor = db.cursor()
    cursor.row_factory = sqlite3.Row

    def rows(sql, *params):
        return [dict(r) for r in cursor.execute(sql, params)]

    def first(sql, *params):
        return next(iter(rows(sql, *params)), None)

    client, day = request.client, request.as_of
    brief = first("SELECT * FROM clients WHERE client=? AND available<=?", client, day)
    if not brief:
        raise ValueError("No brief at requested cutoff")
    tables = {x["name"] for x in rows("SELECT name FROM sqlite_master WHERE type='table'")}
    markets = {x["market"]: x["ceiling"] for x in rows(
        "SELECT * FROM markets WHERE client=?", client)}
    inventory = {}
    for item in rows("SELECT * FROM ads WHERE client=? ORDER BY ad", client):
        ad = item["ad"]
        c = first("SELECT * FROM creatives WHERE ad=? AND published<=? ORDER BY published DESC LIMIT 1",
                  ad, day)
        version = c and c["published"]
        policy = first("SELECT * FROM policies WHERE ad=? AND version=?", ad, version) if (
            "policies" in tables) else None
        reviews = rows("""
            SELECT *, dense_rank() OVER(PARTITION BY rule ORDER BY published DESC) rank_no
            FROM reviews WHERE ad=? AND version=? AND published<=?""",
                       ad, version, day) if "reviews" in tables else []
        checks = attest(c, policy, reviews, day)
        blocked = any(status != "verified" for _, status, _ in checks)
        capacity = first("SELECT max_orders FROM fulfillment WHERE ad=?", ad) if (
            "fulfillment" in tables) else None
        limit = dict(ad=ad, market=item["market"], market_cap=markets.get(item["market"]),
                     ad_cap=item["ceiling"], max_orders=capacity and capacity["max_orders"])
        snapshots = rows("""
            SELECT * FROM (SELECT *,row_number() OVER(PARTITION BY day ORDER BY published DESC) seq
              FROM reports WHERE ad=? AND day BETWEEN ? AND ? AND published<=?)
            WHERE seq=1 ORDER BY day""", ad, version, day, day)
        final = [r for r in snapshots if r["state"] == "final"]
        pending = [r["id"] for r in snapshots if r["state"] == "pending"]
        x = inventory[ad] = dict(creative=c, policy=policy, checks=checks, human_review=blocked,
                                 reports=[r["id"] for r in final], pending=pending, limits=limit,
                                 eligible_cents=0, rate=Fraction())
        if blocked or any(type(v) is not int or v <= 0 for v in
                          (limit["ad_cap"], limit["market_cap"])):
            continue
        cap = 0
        if any(not iso(r["day"]) or not iso(r["published"]) or r["day"] > r["published"]
               or not (r["id"] or "").strip() or r["state"] not in ("pending", "final")
               for r in snapshots):
            basis = "invalid report"
        elif not final:
            basis = "no final reports"
        elif any(type(r["orders"]) is not int or r["orders"] < 0 or
                 type(r["spend"]) is not int or r["spend"] <= 0 for r in final):
            basis = "incomplete final metrics"
        else:
            n = sum(r["orders"] for r in final)
            s = sum(r["spend"] for r in final)
            cap = limit["ad_cap"]
            if n < request.minimum:
                cap = min(cap, int(Fraction(n, request.minimum) * s))
                basis = "thin sample" if n else "no observed orders"
            elif pending:
                cap = min(cap, s)
                basis = "pending results"
            else:
                basis = "sufficient final evidence"
            if cap:
                x.update(orders=n, historical_cents=s, rate=Fraction(n, s))
                k = limit["max_orders"]
                if type(k) is int and k >= 0 and (
                        request.objective != "net" or n * request.value_cents > s):
                    x["eligible_cents"] = min(cap, k * s // n)
        x.update(performance_basis=basis, performance_cap_cents=cap)
    trials = {}
    for trial in rows("SELECT * FROM experiments WHERE published<=? ORDER BY published", day):
        if trial["control"] in inventory and trial["treatment"] in inventory:
            trials[trial["id"]] = trial
    return brief, inventory, [trials[k] for k in sorted(trials)]


def score(request, inventory, amounts):
    spend = sum(amounts.values())
    orders = sum((amounts[k] * x["rate"] for k, x in inventory.items()), Fraction())
    if request.objective == "net":
        return (orders * request.value_cents - spend,)
    if request.objective == "cost":
        return (orders / spend if spend else Fraction(), orders)
    return (orders,)


def optimum(request, inventory, budget):
    # Enumerate maximal allocations and every prefix, including abstention.
    # Nested ceilings and divisible cents guarantee an optimal ordering exists.
    active = [k for k, x in inventory.items() if x["eligible_cents"]]
    if len(active) > 8:
        raise ValueError("Reference enumeration limited to eight eligible ads")
    best = dict.fromkeys(inventory, 0)
    rank = score(request, inventory, best)
    for sequence in permutations(active):
        amounts = dict.fromkeys(inventory, 0)
        left: dict[str, int] = {}
        for k in sequence:
            item = inventory[k]
            market = item["limits"]["market"]
            room = left.setdefault(market, item["limits"]["market_cap"])
            amounts[k] = min(item["eligible_cents"], budget - sum(amounts.values()), room)
            left[market] -= amounts[k]
            candidate = score(request, inventory, amounts)
            if candidate > rank:
                best, rank = amounts.copy(), candidate
    return best, rank
