data class Seat(var price: Int, var count: Int)
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
fun fa(seat: Seat): Int {
    return seat.price / seat.count
}
// baby: (seat: {price: int, count: int}) -> int
fun fb(seat: Seat): Int {
    return seat.price / seat.count // want
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
fun fc(seat: Seat): Int { // want
    seat.count = 0
    return seat.price / seat.count
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
fun fd(seat: Seat): Int {
    return fa(seat)
}
