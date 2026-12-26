struct Seat { int price; int count; };
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
int fa(struct Seat *seat) {
    return seat->price / seat->count;
}
// baby: (seat: {price: int, count: int}) -> int
int fb(struct Seat *seat) {
    return seat->price / seat->count; // want
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
int fc(struct Seat *seat) { // want
    seat->count = 0;
    return seat->price / seat->count;
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
int fd(struct Seat *seat) {
    return fa(seat);
}
