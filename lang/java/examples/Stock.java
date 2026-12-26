final class Stock {
  // baby: (xs: [Money], i: int) -> int
  static int at(int[] xs, int i) {
    if (i < 0 || i >= xs.length) { return -1; }
    return xs[i];
  }

  // baby: (xs: [Money]) -> int
  static int best(int[] xs) {
    int most = 0;
    for (int i = 0; i < xs.length; i++) {
      if (xs[i] > most) { most = xs[i]; }
    }
    return most;
  }

  // baby: (xs: [Money]) -> int
  static int capped(int[] xs) {
    int sum = 0;
    int i = 0;
    while (i < xs.length) {
      if (sum <= 1000000) { sum += xs[i]; }
      i += 1;
    }
    return sum;
  }

  // baby: (xs: [Money]) -> int
  static int last(int[] xs) {
    return xs[xs.length - 1]; // want
  }

  // baby: (sum: Money, xs: [Money]) -> int
  static int mean(int sum, int[] xs) {
    return sum / xs.length; // want
  }
}
