# discounts

`parse_discount(text) -> float` returns a discount as a **fraction of the price**. Accepted
forms:

| form | example | result |
|---|---|---|
| percent | `10%` | 0.1 |
| decimal percent | `12.5%` | 0.125 |
| with "off" | `25% off` | 0.25 |
| fraction | `0.3` | 0.3 |

Anything else raises `ValueError`. Prices are discounted with `discounts/pricing.py` (`apply`), which takes the fraction. `pytest` to test.
