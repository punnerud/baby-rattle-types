import java.util.Arrays;

// baby:type Price = 0 <= self <= 10000
class Tickets {
    // baby: (price: Price, off: Percent) -> Price
    static int reduced(int price, int off) {
        return price * (100 - off) / 100;
    }

    // baby: (price: Price, age: int) -> Price
    static int fare(int price, int age) {
        if (age < 12) {
            return reduced(price, 50);
        }
        return price;
    }

    // baby: (prices: [Price], age: int) -> Price
    static int dearest(int[] prices, int age) {
        return Arrays.stream(prices)
            .map(p -> fare(p, age))
            .reduce(0, (a, b) -> Math.max(a, b));
    }

    // baby: (price: Price, age: int) -> Price
    static int wrong(int price, int age) {
        return reduced(price, age); // want
    }
}
