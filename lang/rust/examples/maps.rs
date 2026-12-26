use std::collections::HashMap;

// baby: (prices: [text: Money], name: text) -> Money
fn price(prices: &HashMap<String, i64>, name: &str) -> i64 {
    if prices.contains_key(name) { return prices[name]; }
    0
}

// baby: (prices: [text: Money], name: text) -> Money
fn sure(prices: &HashMap<String, i64>, name: &str) -> i64 {
    prices[name] // want
}
