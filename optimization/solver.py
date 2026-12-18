"""Integer allocation using sparse resource ledgers. See docs/methodology.md."""
import dataclasses as dc
from fractions import Fraction
from math import prod

Key = tuple[str, str]


@dc.dataclass
class Option:
    costs: dict[Key, int]
    value: Fraction
    units: int = 1
    exclusive: tuple = ()
    risk: dict = dc.field(default_factory=dict)
    forecast: dict = dc.field(default_factory=dict)


@dc.dataclass
class _Limit:
    bound: int
    weights: dict = dc.field(default_factory=dict)

    def load(self, counts):
        return sum(counts[i] * weight for i, weight in self.weights.items())


def _ledger(menu, budget, caps):
    resources: dict[tuple, _Limit] = {("cash",): _Limit(budget)}
    memberships: dict[Key, list[_Limit]] = {}
    for index, (scope, amount) in enumerate(caps):
        limit = resources["cap", index] = _Limit(amount)
        for key in set(scope):
            memberships.setdefault(key, []).append(limit)
    for i, offer in enumerate(menu):
        resources["cash",].weights[i] = sum(offer.costs.values())
        for key, amount in offer.costs.items():
            for limit in memberships.get(key, []):
                limit.weights[i] = limit.weights.get(i, 0) + amount
        for group in offer.exclusive:
            resources.setdefault(("mutex", group), _Limit(1)).weights[i] = 1
        for label, impact in offer.risk.items():
            resources.setdefault(("balance", label), _Limit(0)).weights[i] = impact
    return list(resources.values())


def _small(menu, limits):
    # Mixed-radix counter, descending to prefer earlier choices on ties.
    best = None
    answer = []
    for rank in reversed(range(prod(o.units + 1 for o in menu))):
        counts = []
        for offer in reversed(menu):
            rank, digit = divmod(rank, offer.units + 1)
            counts.append(digit)
        counts.reverse()
        score = sum(o.value * counts[i] for i, o in enumerate(menu))
        if (best is None or score > best) and all(r.load(counts) <= r.bound for r in limits):
            answer, best = counts, score
    if best is None:
        raise RuntimeError("Infeasible allocation")
    return answer


def _trim(menu, limits):
    # For nested unit quotas, start at maximum demand. Satisfy each
    # child quota before its parent by removing the cheapest units.
    groups: list[set[int]] = []
    for resource in limits:
        if any(w not in (0, 1) for w in resource.weights.values()):
            return None
        group = {i for i, w in resource.weights.items() if w}
        for previous in groups:
            if group & previous and group - previous and previous - group:
                return None
        groups.append(group)
    counts = [o.units if o.value > 0 else 0 for o in menu]
    for i in sorted(range(len(groups)), key=lambda j: len(groups[j])):
        excess = limits[i].load(counts) - limits[i].bound
        for j in sorted(groups[i], key=lambda k: (menu[k].value, -k)):
            if excess <= 0:
                break
            cut = min(counts[j], excess)
            counts[j] -= cut
            excess -= cut
    return counts


def _integer_program(menu, limits):
    import numpy as np
    from scipy import optimize, sparse

    matrix = sparse.dok_matrix((len(limits), len(menu)), dtype=float)
    for row, resource in enumerate(limits):
        for column, weight in resource.weights.items():
            matrix[row, column] = float(weight)
    reward = np.asarray([o.value for o in menu], dtype=float)
    ceiling = np.asarray([o.units for o in menu])
    rows = optimize.LinearConstraint(matrix.tocsc(), ub=[r.bound for r in limits])
    solution = optimize.milp(c=-reward, bounds=optimize.Bounds(ub=ceiling, lb=0),
                             constraints=rows, integrality=np.ones(len(menu), dtype=int),
                             options=dict(mip_rel_gap=0.0))
    if solution.status != 0:
        raise RuntimeError(solution.message)
    return np.rint(solution.x).astype(int).tolist()


def solve(options, budget, caps):
    """Maximize additive benefit and return a count for each input option."""
    menu = list(options)
    limits = _ledger(menu, budget, caps)
    if len(menu) <= 12 and all(item.units == 1 for item in menu):
        result = _small(menu, limits)
    else:
        result = _trim(menu, limits)
        if result is None:
            result = _integer_program(menu, limits)
    for count, offer in zip(result, menu, strict=True):
        if not 0 <= count <= offer.units:
            raise ArithmeticError("Invalid quantity")
    for resource in limits:
        if resource.load(result) > resource.bound:
            raise ArithmeticError("Resource limit exceeded")
    return result
