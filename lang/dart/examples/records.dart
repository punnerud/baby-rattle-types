class Seat { int price = 0; int count = 1; }
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
int fa(Seat seat) {
  return (seat.price) ~/ (seat.count);
}
// baby: (seat: {price: int, count: int}) -> int
int fb(Seat seat) {
  return (seat.price) ~/ (seat.count); // want
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
int fc(Seat seat) { // want
  seat.count = 0;
  return (seat.price) ~/ (seat.count);
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
int fd(Seat seat) {
  return fa(seat);
}
