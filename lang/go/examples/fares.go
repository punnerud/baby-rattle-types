package examples

// baby: (base: Money, off: Percent) -> Money
func fare(base, off int) int {
	return base * (100 - off) / 100
}

// baby: (total: Money, seats: Seats) -> int
func each(total, seats int) int {
	return total / seats
}

// baby: (sold: Count, seats: Seats) -> Percent
func fill(sold, seats int) int {
	if sold >= seats {
		return 100
	}
	p := sold * 100 / seats
	if p <= 100 {
		return p
	}
	return 100
}

// baby: (start: Hour, hours: Count) -> Hour
func arrival(start int, hours int) int {
	return (start + hours) % 24
}

// baby: (base: Money, people: int) -> int
func share(base int, people int) int {
	if people > 500 {
		return 0
	}
	return each(fare(base, 50), people) // want
}

// baby: (total: Money, people: int) -> int
func split(total int, people int) int {
	return total / people // want
}
