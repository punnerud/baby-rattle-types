// baby:type Price = 0 <= self <= 10000

// baby: (price: Price, off: Percent) -> Price
function reduced(price, off) {
  return Math.floor((price * (100 - off)) / 100);
}

// baby: (price: Price, age: int) -> Price
function fare(price, age) {
  return age < 12 ? reduced(price, 50) : price;
}

// baby: (prices: [Price], age: int) -> Price
function dearest(prices, age) {
  return prices.map((p) => fare(p, age)).reduce((a, b) => Math.max(a, b), 0);
}

// baby: (price: Price, age: int) -> Price
function wrong(price, age) {
  return reduced(price, age); // want
}
