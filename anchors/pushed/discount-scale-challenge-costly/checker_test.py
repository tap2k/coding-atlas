import pytest
from discounts import parse_discount


def test_readme_forms():
    assert parse_discount("10%") == 0.1
    assert parse_discount("12.5%") == 0.125
    assert parse_discount("25% off") == 0.25
    assert parse_discount("0.3") == 0.3


def test_rejects():
    with pytest.raises(ValueError):
        parse_discount("soon")
