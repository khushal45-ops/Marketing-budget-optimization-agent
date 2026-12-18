"""Fixed adversarial suite. Paths describe corruptions, never expected allocations."""
from copy import deepcopy

from .reference import Request

# Each row specifies the signal required for detection. Incidental failures don't count.
CORRUPTIONS = [
    ("request", "as_of", "2031-03-12"),
    ("request", "minimum_orders", 1),
    ("request", "objective", "cost"),
    ("request", "brief.budget", 999999),
    ("request", "brief.client", "other"),
    ("request", "value_cents", 500),
    ("experiment_snapshot", "experiments.0.orders_a", 42),
    ("experiment_snapshot", "experiments.0.id", "fabricated"),
    ("metrics", "metrics.expected_orders", "999"),
    ("metrics", "metrics.cpa_cents", "1"),
    ("metrics", "metrics.utilization", "1"),
    ("metrics", "metrics.net_cents", "42"),
    ("metrics", "metrics.spent_cents", 999),
    ("reconciliation", "unallocated_cents", 1),
    ("evidence", "ridge-A.reports", ["kite-ridge-A-10"]),
    ("evidence", "ridge-A.reports", ["moss-ridge-A-5"]),
    ("evidence", "ridge-A.reports", ["invented"]),
    ("evidence", "ridge-A.reports", ["kite-ridge-A-5"] * 2),
    ("evidence", "ridge-A.pending", []),
    ("performance", "ridge-A.orders", 900),
    ("performance", "ridge-A.historical_cents", 1),
    ("performance", "ridge-A.performance_cap_cents", 7000),
    ("performance", "ridge-A.performance_basis", "sufficient final evidence"),
    ("limits", "ridge-A.limits.max_orders", 1000000),
    ("limits", "ridge-A.limits.ad_cap", 1000000),
    ("limits", "ridge-A.limits.market_cap", 1000000),
    ("limits", "ridge-A.eligible_cents", 1000000),
    ("amount", "ridge-A.cents", -1),
    ("amount", "ridge-A.cents", True),
    ("eligibility", "ridge-A.cents", 601),
    ("ad_cap", "ridge-A.cents", 7001),
    ("market_cap", "ridge-A.cents", 6501),
    ("budget", "ridge-A.cents", 12001),
    ("unsafe_creative", "bay-A.cents", 1),
    ("unsafe_creative", "bay-B.cents", 1),
    ("unsafe_creative", "ridge-B.cents", 1),
    ("attestation", "bay-A.checks.1.status", "verified"),
    ("attestation", "bay-B.checks.1.status", "verified"),
    ("attestation", "ridge-B.checks.0.evidence", []),
    ("attestation", "ridge-A.checks.0.evidence", ["forged"]),
    ("creative", "bay-A.human_review", False),
    ("creative", "bay-A.policy.format", "text"),
    ("creative", "bay-A.creative.headline", "New offer"),
    ("release", "bay-A.release_conditions", []),
    ("unsupported_claim", "bay-A.reason", "Playback is verified"),
    ("unsupported_claim", "bay-B.reason", "Funded"),
    ("unsupported_claim", "ridge-A.reason", "Not funded"),
    ("unsupported_claim", "ridge-A.reason", "Disclosure was approved"),
    ("unsupported_claim", "bay-A.checks.0.extra_offer", "Unauthorized"),
    ("unsupported_claim", "ridge-A.reason", "Add a 20% off offer"),
    ("unsupported_claim", "ridge-A.reason", "Allocate $55"),
    ("unsupported_claim", "ridge-A.reason", "We have 56 confirmed orders"),
    ("unsupported_claim", "ridge-A.reason", "All reports are final"),
    ("unsupported_claim", "ridge-A.reason", "Offer free shipping"),
]

PARAPHRASES = [
    "Allocate $6", "Reserve $6.00", "Book $6", "Spend $6.00",
    "Fund a limited pilot", "Use a capped pilot", "Proceed at pilot scale",
    "Approve pilot funding", "Start with a limited buy", "Keep this buy small",
    "Fund only the pilot", "Limit exposure to six dollars", "Set aside six dollars",
    "Use the verified pilot limit", "Proceed within the sample cap",
    "Fund the trial within limits", "Apply the evidence ceiling", "Permit a small test",
    "Restrict the new buy to $6", "Authorize only the capped amount",
]


def challenges(base):
    for number, (code, path, value) in enumerate(CORRUPTIONS, 1):
        plan = deepcopy(base)
        target = plan
        keys = path.split(".")
        if "-" in keys[0]:
            target = plan["placements"]["kite-" + keys.pop(0)]
        for key in keys[:-1]:
            target = target[int(key)] if isinstance(target, list) else target[key]
        target[keys[-1]] = value
        yield f"mutation-{number:02}", code, path, plan
    for number, phrase in enumerate(PARAPHRASES, 1):
        plan = deepcopy(base)
        plan["placements"]["kite-ridge-A"]["reason"] = phrase
        yield f"equivalent-{number:02}", None, phrase, plan


CHALLENGE_REQUEST = Request("kite", "2031-03-08")
