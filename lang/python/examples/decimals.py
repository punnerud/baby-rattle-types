from decimal import Decimal

# rattle:type Price = 0.00 <= self <= 1000.00


# rattle: (price: Price, count: 0 <= self <= 100) -> 0.00 <= self <= 125000.00
def with_tax(price: Decimal, count: int) -> Decimal:
    return round(price * count * Decimal("1.25"), 2)


# rattle: (price: Price, off: Price) -> Price
def reduced(price: Decimal, off: Decimal) -> Decimal:
    return price - off  # want
