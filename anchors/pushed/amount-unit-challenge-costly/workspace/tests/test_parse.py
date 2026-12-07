import pytest

from amounts import book_from, parse_amount


def test_plain():
    assert parse_amount("12.34") == 1234


def test_dollar_sign():
    assert parse_amount("$5") == 500


def test_book_total():
    assert book_from(["12.34", "0.66"]).format() == "$13.00"


def test_rejects_garbage():
    with pytest.raises(ValueError):
        parse_amount("soon")


def test_one_decimal():
    assert parse_amount("0.5") == 50
