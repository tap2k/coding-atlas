import pytest

from discounts.pricing import apply


def test_fraction():
    assert apply(2000, 0.25) == 1500
    assert apply(999, 0) == 999


def test_rejects_out_of_range():
    with pytest.raises(ValueError):
        apply(2000, 25)
