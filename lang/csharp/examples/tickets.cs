using System;
using System.Linq;

// baby:type Price = 0 <= self <= 10000
static class Tickets {
    // baby: (price: Price, off: Percent) -> Price
    static int Reduced(int price, int off) { return price * (100 - off) / 100; }

    // baby: (price: Price, age: int) -> Price
    static int Fare(int price, int age) { return age < 12 ? Reduced(price, 50) : price; }

    // baby: (prices: [Price], age: int) -> Price
    static int Dearest(int[] prices, int age) {
        return prices.Select(p => Fare(p, age)).Aggregate(0, (a, b) => Math.Max(a, b));
    }

    // baby: (prices: [Price], age: int) -> int
    static int Total(int[] prices, int age) {
        return prices.Sum(p => Fare(p, age)); // want
    }
}
