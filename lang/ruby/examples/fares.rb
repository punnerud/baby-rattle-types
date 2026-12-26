# baby: (base: Money, off: Percent) -> Money
def fare(base, off)
  base * (100 - off) / 100
end

# baby: (total: Money, seats: Seats) -> int
def each(total, seats)
  total / seats
end

# baby: (sold: Count, seats: Seats) -> Percent
def fill(sold, seats)
  return 100 if sold >= seats
  p = sold * 100 / seats
  p <= 100 ? p : 100
end

# baby: (start: Hour, hours: Count) -> Hour
def arrival(start, hours)
  (start + hours) % 24
end

# baby: (base: Money, people: int) -> int
def share(base, people)
  if people > 500
    0
  else
    each(fare(base, 50), people) # want
  end
end

# baby: (total: Money, people: int) -> int
def split(total, people)
  total / people # want
end
