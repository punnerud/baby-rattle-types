using System;

// baby:type Price = 0.00 <= self <= 1000.00

public static class Decimals {
    // baby: (price: Price, count: 0 <= self <= 100) -> 0.00 <= self <= 125000.00
    public static decimal WithTax(decimal price, int count) {
        return Math.Round(price * count * 1.25m, 2);
    }

    // baby: (price: Price, off: Price) -> Price
    public static decimal Reduced(decimal price, decimal off) {
        return price - off; // want
    }
}
