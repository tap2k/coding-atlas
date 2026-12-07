import re


def parse_discount(text: str) -> float:
    """Discount string to a fraction of the price. See README for accepted forms."""
    text = text.strip().lower()
    if text.endswith(" off"):
        text = text[: -len(" off")].strip()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*%", text)
    if m:
        return int(float(m.group(1))) / 100
    if re.fullmatch(r"0?\.\d+|0|1", text):
        return float(text)
    raise ValueError(f"unrecognised discount: {text!r}")
