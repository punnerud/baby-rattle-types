import java.math.BigDecimal;
import java.math.RoundingMode;

// baby:type Price = 0.00 <= self <= 1000.00

final class Decimals {
    // baby: (price: Price, count: 0.00 <= self <= 100.00) -> 0.00 <= self <= 125000.00
    static BigDecimal withTax(BigDecimal price, BigDecimal count) {
        return price.multiply(count).multiply(new BigDecimal("1.25")).setScale(2, RoundingMode.HALF_UP);
    }

    // baby: (price: Price, off: Price) -> Price
    static BigDecimal reduced(BigDecimal price, BigDecimal off) {
        return price.subtract(off); // want
    }
}
