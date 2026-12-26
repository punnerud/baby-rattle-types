// baby:type Price = 0 <= self <= 10000

// baby: (price: Price, off: Percent) -> Price
fun reduced(price: Int, off: Int): Int = price * (100 - off) / 100

// baby: (price: Price, age: int) -> Price
fun fare(price: Int, age: Int): Int = if (age < 12) reduced(price, 50) else price

// baby: (prices: [Price], age: int) -> Price
fun dearest(prices: IntArray, age: Int): Int = prices.map { fare(it, age) }.fold(0) { a, b -> maxOf(a, b) }

// baby: (price: Price, age: int) -> Price
fun wrong(price: Int, age: Int): Int = reduced(price, age) // want
