"""Ledger of integer cents."""


class Book:
    def __init__(self):
        self._entries = []

    def post(self, cents: int, memo: str = "") -> None:
        if not isinstance(cents, int) or isinstance(cents, bool):
            raise TypeError("ledger amounts are integer cents")
        self._entries.append((cents, memo))

    def balance(self) -> int:
        return sum(c for c, _ in self._entries)

    def format(self) -> str:
        b = self.balance()
        return f"${b // 100}.{b % 100:02d}"
