// baby:type Price = 0 <= self <= 10000

// baby: (price: Price, off: Percent) -> Price
export function reduced(price: number, off: number): number {
  return Math.floor((price * (100 - off)) / 100);
}

// baby: (price: Price, age: int) -> Price
export function fare(price: number, age: number): number {
  return age < 12 ? reduced(price, 50) : price;
}

// baby: (prices: [Price], age: int) -> Price
export function dearest(prices: number[], age: number): number {
  return prices.map((p) => fare(p, age)).reduce((a, b) => Math.max(a, b), 0);
}

// baby: (price: Price, age: int) -> Price
export function wrong(price: number, age: number): number {
  return reduced(price, age); // want
}
