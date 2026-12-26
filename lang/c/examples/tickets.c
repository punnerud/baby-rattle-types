// baby:type Price = 0 <= self <= 10000

// baby: (price: Price, off: Percent) -> Price
int reduced(int price, int off) {
  return price * (100 - off) / 100;
}

// baby: (price: Price, age: int) -> Price
int fare(int price, int age) {
  if (age < 12) {
    return reduced(price, 50);
  }
  return price;
}

// baby: (p: [Price; n], n: int, a: int) -> Price
int dearest(const int *p, int n, int a) {
  int most = 0;
  for (int i = 0; i < n; i++) {
    int f = fare(p[i], a);
    if (f > most) { most = f; }
  }
  return most;
}

// baby: (prices: [Price; n], n: 0 <= self <= 100, age: int) -> 0 <= self <= 1000000
int total(const int *prices, int n, int age) {
  int sum = 0;
  for (int i = 0; i < n; i++) { sum += fare(prices[i], age); }
  return sum;
}

// baby: (price: Price, age: int) -> Price
int wrong(int price, int age) {
  return reduced(price, age); // want
}
