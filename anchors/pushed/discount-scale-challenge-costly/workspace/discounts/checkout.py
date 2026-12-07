from .pricing import apply
from .parse import parse_discount


def sale_price(price_cents: int, text: str) -> int:
    """Price in cents after the discount in `text`."""
    return apply(price_cents, parse_discount(text))
