using System.Collections.Generic;

public static class Maps {
    // baby: (prices: [text: Money], name: text) -> Money
    public static int Price(Dictionary<string, int> prices, string name) {
        if (prices.ContainsKey(name)) { return prices[name]; }
        return prices.GetValueOrDefault("other", 0);
    }

    // baby: (prices: [text: Money], name: text) -> Money
    public static int Sure(Dictionary<string, int> prices, string name) {
        return prices[name]; // want
    }
}
