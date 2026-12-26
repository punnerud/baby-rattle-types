object Maps {
  // baby: (prices: [text: Money], name: text) -> Money
  def price(prices: Map[String, Int], name: String): Int = {
    if (prices.contains(name)) prices(name) else prices.getOrElse("other", 0)
  }

  // baby: (prices: [text: Money], name: text) -> Money
  def sure(prices: Map[String, Int], name: String): Int = {
    prices(name) // want
  }
}
