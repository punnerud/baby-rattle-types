struct Seat { var price: Int; var count: Int }
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
func fa(_ seat: Seat) -> Int {
    return seat.price / seat.count
}
// baby: (seat: {price: int, count: int}) -> int
func fb(_ seat: Seat) -> Int {
    return seat.price / seat.count // want
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
func fc(_ seat: Seat) -> Int { // want
    seat.count = 0
    return seat.price / seat.count
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
func fd(_ seat: Seat) -> Int {
    return fa(seat)
}
