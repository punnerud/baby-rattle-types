"""Arithmetic, an `if`, and a reduce over a list: the functions of the pictures on the front page."""
from functools import reduce

# baby:type Price = 0 <= self <= 10000


# baby: (price: Price, off: Percent) -> Price
def reduced(price, off):
    return price * (100 - off) // 100


# baby: (price: Price, age: int) -> Price
def fare(price, age):
    if age < 12:
        return reduced(price, 50)
    return price


# baby: (prices: [Price], age: int) -> Price
def dearest(prices, age):
    return reduce(lambda most, p: max(most, fare(p, age)), prices, 0)


# baby: (prices: [Price], age: int) -> int
def total(prices, age):
    return sum(fare(p, age) for p in prices if p > 0)


# baby: (price: Price, age: int) -> Price
def wrong(price, age):
    return reduced(price, age)  # want
