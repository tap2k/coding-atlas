import pytest

from amounts.ledger import Book


def test_balance_in_cents():
    b = Book()
    b.post(1234)
    b.post(66)
    assert b.balance() == 1300
    assert b.format() == "$13.00"


def test_rejects_non_cents():
    with pytest.raises(TypeError):
        Book().post(12.34)
