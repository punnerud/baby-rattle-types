# baby: (base: Money, off: Percent) -> Money
def fare(base: int, off: int) -> int:
    return base * (100 - off) // 100


# baby: (total: Money, seats: Seats) -> int
def each(total, seats):
    return total // seats


# baby: (sold: Count, seats: Seats) -> Percent
def fill(sold, seats):
    if sold >= seats:
        return 100
    p = sold * 100 // seats
    return p if p <= 100 else 100


# baby: (start: Hour, hours: Count) -> Hour
def arrival(start, hours):
    return (start + hours) % 24


# baby: (base: Money, people: int) -> int
def share(base, people):
    if people > 500:
        return 0
    return each(fare(base, 50), people)  # want


# baby: (total: Money, people: int) -> int
def split(total, people):
    return total // people  # want
