// What a day of the year costs. The function is small, and is asked for in every turn of a long loop.
// baby: (day: 0 <= self <= 365) -> 0 <= self <= 1000
fn season(day: i64) -> i64 {
    let mut left = day;
    let mut month: i64 = 0;
    while left > 30 {
        left -= 30;
        month += 1;
    }
    if month < 3 { 700 + left } else if month < 8 { 300 + left * 2 } else { 550 - left }
}

// baby: (days: 0 <= self <= 10000000) -> 0 <= self <= 1000002
fn years(days: i64) -> i64 {
    let mut total: i64 = 0;
    let mut i: i64 = 0;
    while i < days {
        total = (total + season(i * 7 % 366)) % 1000003;
        i += 1;
    }
    total
}

// Every price of a list, in place.
// baby: (prices: [0 <= self <= 100000], off: 0 <= self <= 100)
fn cheaper(prices: &mut [i64], off: i64) {
    let mut i = 0;
    while i < prices.len() {
        prices[i] = prices[i] * (100 - off) / 100;
        i += 1;
    }
}
