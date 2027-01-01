// baby: (base: 0 <= self <= 10000, off: 0 <= self <= 100) -> 0 <= self <= 10000
int fare(int base, int off) {
  return base * (100 - off) / 100;
}

// baby: (sold: 0 <= self <= 500, seats: 1 <= self <= 500) -> 0 <= self <= 100
int fill(int sold, int seats) {
  int p;
  if (sold >= seats) { return 100; }
  p = sold * 100 / seats;
  if (p > 100) { return 100; }
  return p;
}

// baby: (base: 0 <= self <= 10000, off: 0 <= self <= 100, seats: 1 <= self <= 20) -> 0 <= self <= 10000
int each(int base, int off, int seats) {
  return fare(base, off) / seats + 1;
}
