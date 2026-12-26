// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
function fa(seat) {
    return Math.trunc(seat.price / seat.count);
}
// baby: (seat: {price: int, count: int}) -> int
function fb(seat) {
    return Math.trunc(seat.price / seat.count); // want
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
function fc(seat) { // want
    seat.count = 0;
    return Math.trunc(seat.price / seat.count);
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
function fd(seat) {
    return fa(seat);
}
