# baby:type Price = 0 <= self <= 10000

# baby: (price: Price, off: Percent) -> Price
def reduced(price, off)
  price * (100 - off) / 100
end

# baby: (price: Price, age: int) -> Price
def fare(price, age)
  age < 12 ? reduced(price, 50) : price
end

# baby: (prices: [Price], age: int) -> Price
def dearest(prices, age)
  prices.map { |p| fare(p, age) }.reduce(0) { |a, b| a > b ? a : b }
end

# baby: (price: Price, age: int) -> Price
def wrong(price, age)
  reduced(price, age) # want
end
