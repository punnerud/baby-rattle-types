// baby: (xs: [Money], i: int) -> int
int at(List<int> xs, int i) {
  if (i < 0 || i >= xs.length) { return -1; }
  return xs[i];
}

// baby: (xs: [Money]) -> int
int best(List<int> xs) {
  int most = 0;
  for (int i = 0; i < xs.length; i++) {
    if (xs[i] > most) { most = xs[i]; }
  }
  return most;
}

// baby: (xs: [Money]) -> int
int capped(List<int> xs) {
  int sum = 0;
  int i = 0;
  while (i < xs.length) {
    if (sum <= 1000000) { sum += xs[i]; }
    i += 1;
  }
  return sum;
}

// baby: (xs: [Money]) -> int
int last(List<int> xs) {
  return xs[xs.length - 1]; // want
}

// baby: (sum: Money, xs: [Money]) -> int
int mean(int sum, List<int> xs) {
  return sum ~/ xs.length; // want
}
