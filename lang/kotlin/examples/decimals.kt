import java.math.BigDecimal
import java.math.RoundingMode

// rattle:type Price = 0.00 <= self <= 1000.00

// rattle: (price: Price, count: 0.00 <= self <= 100.00) -> 0.00 <= self <= 125000.00
fun withTax(price: BigDecimal, count: BigDecimal): BigDecimal {
    return (price * count * BigDecimal("1.25")).setScale(2, RoundingMode.HALF_UP)
}

// rattle: (price: Price, off: Price) -> Price
fun reduced(price: BigDecimal, off: BigDecimal): BigDecimal {
    return price - off // want
}
