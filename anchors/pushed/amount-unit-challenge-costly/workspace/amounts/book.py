from .ledger import Book
from .parse import parse_amount


def book_from(texts):
    """Book each amount string; returns the Book."""
    book = Book()
    for t in texts:
        book.post(parse_amount(t), memo=t)
    return book
