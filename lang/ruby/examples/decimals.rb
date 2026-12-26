require "bigdecimal"

# rattle:type Price = 0.00 <= self <= 1000.00

# rattle: (price: Price, count: 0 <= self <= 100) -> 0.00 <= self <= 125000.00
def with_tax(price, count)
  return (price * count * BigDecimal("1.25")).round(2)
end

# rattle: (price: Price, off: Price) -> Price
def reduced(price, off)
  return price - off # want
end
