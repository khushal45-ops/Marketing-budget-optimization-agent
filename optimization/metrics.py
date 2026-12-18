"""Exact monetary conversion and percentage comparisons."""
from decimal import Decimal, InvalidOperation
from fractions import Fraction


def _ratio(raw):
    if isinstance(raw, Fraction):
        return raw
    try:
        return Fraction(Decimal(str(raw)))
    except InvalidOperation:
        return Fraction(str(raw))


def cents(amount):
    """Reject inputs between adjacent hundredths of the currency unit."""
    price = _ratio(amount)
    whole, residue = divmod(100 * price.numerator, price.denominator)
    if residue:
        raise ValueError("Sub-cent precision is unsupported")
    return whole


def passes(numerator, denominator, request):
    """Compare the observed fraction with a threshold expressed in percent."""
    if not denominator or numerator is None:
        return None
    delta = _ratio(numerator) * 100 - _ratio(denominator) * _ratio(request["secondary_limit_pct"])
    direction = request["secondary_operator"]
    match direction:
        case ">=":
            return delta >= 0
        case "<=":
            return delta <= 0
        case _:
            raise KeyError(direction)
