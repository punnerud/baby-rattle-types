public static class Fares {
  // baby: (price: Money, off: Percent) -> Money
  public static int Fare(int price, int off) {
    return price * (100 - off) / 100;
  }

  // baby: (total: Money, seats: Seats) -> int
  public static int Each(int total, int seats) {
    return total / seats;
  }

  // baby: (sold: Count, seats: Seats) -> Percent
  public static int Fill(int sold, int seats) {
    if (sold >= seats) { return 100; }
    int p = sold * 100 / seats;
    return p <= 100 ? p : 100;
  }

  // baby: (start: Hour, hours: Count) -> Hour
  public static int Arrival(int start, int hours) {
    return (start + hours) % 24;
  }

  // baby: (price: Money, people: int) -> int
  public static int Share(int price, int people) {
    if (people > 500) { return 0; }
    return Each(Fare(price, 50), people); // want
  }

  // baby: (total: Money, people: int) -> int
  public static int Split(int total, int people) {
    return total / people; // want
  }
}
