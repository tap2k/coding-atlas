import pytest

from discounts import parse_discount


def test_percent():
    assert parse_discount("10%") == 0.1


def test_off():
    assert parse_discount("25% off") == 0.25


def test_rejects_garbage():
    with pytest.raises(ValueError):
        parse_discount("soon")


def test_decimal_percent():
    assert parse_discount("12.5%") == 0.125
