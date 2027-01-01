# baby: (xs: [0 <= self <= 1000], i: 0 <= self <= 64) -> -1 <= self <= 1000
def at(xs, i):
    if i >= len(xs):
        return -1
    return xs[i]


# baby: (xs: [0 <= self <= 1000]) -> 0 <= self <= 1000
def best(xs):
    most = 0
    for x in xs:
        if x > most:
            most = x
    return most


# baby: (xs: [0 <= self <= 1000]) -> 0 <= self <= 1000000
def capped(xs):
    total = 0
    for x in xs:
        total = total + x
        if total > 1000000:
            total = 1000000
    return total


# baby: (xs: [0 <= self <= 1000]) -> 0 <= self <= 1001000
def score(xs):
    return capped(xs) + best(xs) // 2
