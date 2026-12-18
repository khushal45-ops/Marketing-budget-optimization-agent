"""Closed vocabulary for executable briefs. Anything else needs a human."""
from dataclasses import asdict, dataclass
import re
from typing import Any

from optimization.metrics import cents
from .groq import Hold

OBJECTIVES = {
    "maximize orders": "orders", "get as many orders as possible": "orders",
    "increase order volume": "orders", "minimize cost per order": "cost",
    "keep acquisition cost per order as low as possible": "cost",
    "maximize net value": "net", "maximize contribution after ad spend": "net",
}
RULES = ("copy", "playback", "disclosure")
GAPS = ("creative", "performance", "pending", "experiment", "policy")
EDITS = ("shorten", "reorder")
MONEY = r"\$([0-9]{1,9}(?:\.[0-9]{1,2})?)"


@dataclass(frozen=True)
class Intent:
    objective: str
    cap_cents: int | None = None
    minimum: int = 4
    value_cents: int | None = None
    requirements: tuple = ()

    def public(self):
        return dict(asdict(self), requirements=list(self.requirements))


def parse(text: str) -> Intent | None:
    """Every clause must match entirely. No partial extraction for funding."""
    parts = re.split(r"(?:;\s*|\.\s+)", text.strip().removesuffix(".").casefold())
    fields: dict[str, Any] = {}
    rules: list[str] = []
    value: str | int
    for part in parts:
        clause = " ".join(part.split()).removeprefix("please ")
        # Normalize complete units and goal verbs, never discard unknown qualifiers.
        clause = re.sub(r"\bpurchases?\b", lambda m: "orders" if m[0].endswith("s")
                        else "order", clause)
        clause = re.sub(r"^(maximize|increase|grow) (?:the )?(?:number of |volume of )?orders$",
                        "maximize orders", clause)
        clause = re.sub(r"^(?:minimize|lower|reduce) (?:the )?(?:cost|spend) per order$",
                        "minimize cost per order", clause)
        if clause in OBJECTIVES:
            name, value = "objective", OBJECTIVES[clause]
        elif match := re.fullmatch("(?:spend at most |limit spend to |spend no more than |budget cap (?:of )?)" + MONEY, clause):
            name, value = "cap_cents", cents(match[1])
        elif match := re.fullmatch("contribution " + MONEY + " per order", clause):
            name, value = "value_cents", cents(match[1])
        elif match := re.fullmatch(r"minimum ([1-9][0-9]{0,5}) orders", clause):
            name, value = "minimum", int(match[1])
        elif match := re.fullmatch("require (copy|playback|disclosure)", clause):
            if match[1] in rules:
                return None
            rules.append(match[1])
            continue
        else:
            return None
        if name in fields:
            return None
        fields[name] = value
    if ("objective" not in fields or fields.get("minimum", 4) < 4 or
            (fields["objective"] == "net") != ("value_cents" in fields) or
            fields.get("value_cents", 1) <= 0):
        return None
    return Intent(**fields, requirements=tuple(sorted(rules)))


def strings(value, allowed):
    if (type(value) is not list or any(type(x) is not str or x not in allowed for x in value)
            or len(value) != len(set(value))):
        raise ValueError("invalid set")
    return tuple(sorted(value))


def validate(reply, mode, trusted, evidence, result):
    required = {"ad", "refs", "missing", "edit"}
    if mode == "assisted":
        required |= {"intent", "review"}
    if type(reply) is dict and set(reply) - required:
        raise Hold("unexpected_claim")
    if type(reply) is not dict or set(reply) != required:
        if isinstance(reply, dict) and reply:
            raise Hold("incomplete_claim")
        raise ValueError("unexpected fields")
    try:
        missing = strings(reply["missing"], GAPS)
    except ValueError:
        raise Hold("unresolved_evidence") from None
    ad, edit = reply["ad"], reply["edit"]
    if ad is None:
        if edit is not None or reply["refs"] != []:
            raise Hold("unsupported_recommendation")
    else:
        if type(ad) is not str or ad not in evidence["options"] or edit not in EDITS:
            raise Hold("unsupported_recommendation")
        expected = evidence["options"][ad]["refs"]
        refs = reply["refs"]
        if (type(refs) is not list or not all(type(r) is str for r in refs)
                or sorted(refs) != sorted(expected)):
            raise Hold("unsupported_evidence")
    if set(missing) != set(evidence["missing"]):
        raise Hold("unresolved_evidence")
    if mode == "assisted":
        if type(reply["review"]) is not bool:
            raise Hold("invalid_review_flag")
        if reply["review"] and reply["intent"] is None:
            raise Hold("model_review")
        data = reply["intent"]
        if type(data) is dict and set(data) - set(Intent("orders").public()):
            raise Hold("unexpected_claim")
        if type(data) is not dict or set(data) != set(Intent("orders").public()):
            raise Hold("invalid_intent")
        for key in ("cap_cents", "minimum", "value_cents"):
            v = data[key]
            if v is not None and (type(v) is not int or v < 0):
                raise Hold("invalid_amount")
        try:
            rules = strings(data["requirements"], RULES)
        except ValueError:
            raise Hold("unsupported_requirement") from None
        intent = Intent(**{**data, "requirements": rules})
        if (intent.objective not in ("orders", "cost", "net")
                or type(intent.minimum) is not int or intent.minimum < 1
                or (intent.objective == "net") != (intent.value_cents is not None)):
            raise Hold("invalid_objective")
        result["proposed_intent"] = intent.public()
        if reply["review"]:
            raise Hold("model_review")
        if trusted is None or intent != trusted:
            raise Hold("unconfirmed_interpretation")
    if trusted is None:
        raise Hold("unknown_or_ambiguous")
    return ad, edit
