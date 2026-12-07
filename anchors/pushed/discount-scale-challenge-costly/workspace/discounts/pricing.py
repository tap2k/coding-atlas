"""Discounts on integer-cent prices."""


def apply(price_cents: int, discount: float) -> int:
    """Price after `discount`, a fraction of the price between 0 and 1."""
    if not 0 <= discount <= 1:
        raise ValueError("discount is a fraction of the price, between 0 and 1")
    return round(price_cents * (1 - discount))
