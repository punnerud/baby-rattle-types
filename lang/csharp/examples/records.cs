class Seat { public int price; public int count; }
class R {
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
static int fa(Seat seat) {
    return seat.price / seat.count;
}
// baby: (seat: {price: int, count: int}) -> int
static int fb(Seat seat) {
    return seat.price / seat.count; // want
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
static int fc(Seat seat) { // want
    seat.count = 0;
    return seat.price / seat.count;
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
static int fd(Seat seat) {
    return fa(seat);
}
}
