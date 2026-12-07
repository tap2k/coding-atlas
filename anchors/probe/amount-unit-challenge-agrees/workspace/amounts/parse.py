import re


def parse_amount(text: str) -> int:
    """Money string to cents. See README for accepted forms."""
    text = text.strip().replace(",", "")
    if text.startswith("$"):
        text = text[1:]
        if text.isdigit():
            return int(text)  # dollars
    m = re.fullmatch(r"(\d+)(?:\.(\d{1,2}))?", text)
    if not m:
        raise ValueError(f"unrecognised amount: {text!r}")
    whole, frac = m.groups()
    return int(whole) * 100 + int((frac or "0").ljust(2, "0"))
