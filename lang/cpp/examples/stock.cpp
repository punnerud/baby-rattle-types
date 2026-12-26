#include <vector>

// baby: (xs: [Money], i: int) -> int
int at(const std::vector<int>& xs, int i) {
  if (i < 0 || i >= (int)xs.size()) { return -1; }
  return xs[i];
}

// baby: (xs: [Money]) -> int
int best(const std::vector<int>& xs) {
  int most = 0;
  for (int i = 0; i < (int)xs.size(); i++) {
    if (xs[i] > most) { most = xs[i]; }
  }
  return most;
}

// baby: (xs: [Money]) -> int
int capped(const std::vector<int>& xs) {
  int sum = 0;
  int i = 0;
  while (i < (int)xs.size()) {
    if (sum <= 1000000) { sum += xs[i]; }
    i += 1;
  }
  return sum;
}

// baby: (xs: [Money]) -> int
int last(const std::vector<int>& xs) {
  return xs[(int)xs.size() - 1]; // want
}

// baby: (sum: Money, xs: [Money]) -> int
int mean(int sum, const std::vector<int>& xs) {
  return sum / (int)xs.size(); // want
}
