#import <Foundation/Foundation.h>

// baby: (base: Money, off: Percent) -> Money
int fare(int base, int off) {
  return base * (100 - off) / 100;
}

// baby: (total: Money, seats: Seats) -> int
int each(int total, int seats) {
  return total / seats;
}

// baby: (sold: Count, seats: Seats) -> Percent
int fill(int sold, int seats) {
  if (sold >= seats) { return 100; }
  int p = sold * 100 / seats;
  return p <= 100 ? p : 100;
}

// baby: (start: Hour, hours: Count) -> Hour
int arrival(int start, int hours) {
  return (start + hours) % 24;
}

// baby: (base: Money, people: int) -> int
int share(int base, int people) {
  if (people > 500) { return 0; }
  return each(fare(base, 50), people); // want
}

// baby: (total: Money, people: int) -> int
int split(int total, int people) {
  return total / people; // want
}
