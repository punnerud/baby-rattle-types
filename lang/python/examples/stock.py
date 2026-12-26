# baby: (xs: [Money], i: int) -> int
def at(xs, i):
    if i < 0 or i >= len(xs):
        return -1
    return xs[i]


# baby: (xs: [Money]) -> int
def best(xs):
    most = 0
    for x in xs:
        if x > most:
            most = x
    return most


# baby: (xs: [Money]) -> int
def capped(xs):
    total = 0
    for i in range(len(xs)):
        if total <= 1000000:
            total += xs[i]
    return total


# baby: (xs: [Money]) -> int
def last(xs):
    return xs[len(xs) - 1]  # want


# baby: (total: Money, xs: [Money]) -> int
def mean(total, xs):
    return total // len(xs)  # want
