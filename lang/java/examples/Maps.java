import java.util.Map;

final class Maps {
    // baby: (prices: [text: Money], name: text) -> Money
    static int price(Map<String, Integer> prices, String name) {
        if (prices.containsKey(name)) { return prices.get(name); }
        return prices.getOrDefault("other", 0);
    }

    // baby: (prices: [text: Money], name: text) -> Money
    static int sure(Map<String, Integer> prices, String name) {
        return prices.get(name); // want
    }
}
