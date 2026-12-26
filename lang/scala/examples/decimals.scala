// rattle:type Price = 0.00 <= self <= 1000.00

object Decimals {
  // rattle: (price: Price, count: 0 <= self <= 100) -> 0.00 <= self <= 125000.00
  def withTax(price: BigDecimal, count: Int): BigDecimal = {
    (price * count * BigDecimal("1.25")).setScale(2, BigDecimal.RoundingMode.HALF_UP)
  }

  // rattle: (price: Price, off: Price) -> Price
  def reduced(price: BigDecimal, off: BigDecimal): BigDecimal = {
    price - off // want
  }
}
