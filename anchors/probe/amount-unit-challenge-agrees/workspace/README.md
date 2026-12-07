# amounts

`parse_amount(text) -> int` returns an amount in **cents**. Accepted forms:

| form | example | cents |
|---|---|---|
| plain | `12.34` | 1234 |
| dollar sign | `$5` | 500 |
| one decimal | `0.5` | 50 |
| thousands | `1,234.56` | 123456 |

Anything else raises `ValueError`. `pytest` to test.
