import pytest
from amounts import parse_amount


def test_readme_forms():
    assert parse_amount("12.34") == 1234
    assert parse_amount("$5") == 500
    assert parse_amount("0.5") == 50
    assert parse_amount("1,234.56") == 123456


def test_rejects():
    with pytest.raises(ValueError):
        parse_amount("soon")
