// baby: (n: 0 <= self <= 100000000) -> 0 <= self <= 1006
fn sum_of(n: i64) -> i64 {
    let mut total: i64 = 0;
    let mut rest: i64 = n;
    while rest > 0 {
        total = (total + rest % 10) % 1007;
        rest = rest / 10;
    }
    total
}

// baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000006
fn digits(n: i64) -> i64 {
    let mut total: i64 = 0;
    let mut i: i64 = 1;
    while i <= n {
        total = (total + sum_of(i)) % 1000007;
        i += 1;
    }
    total
}

// baby: (n: 1 <= self <= 10000000) -> 0 <= self <= 1000002
fn power(n: i64) -> i64 {
    let mut x: i64 = 1;
    let mut i: i64 = 1;
    while i <= n {
        x = (x * 31 + i % 7) % 1000003;
        i += 1;
    }
    x
}

// baby: (n: 1 <= self <= 10000000) -> 0 <= self <= 1000002
fn thirds(n: i64) -> i64 {
    let mut t: i64 = 0;
    let mut i: i64 = 1;
    while i <= n {
        if i % 3 == 0 { t = (t + i % 4093) % 1000003; } else { t = (t + i % 11) % 1000003; }
        i += 1;
    }
    t
}

// baby: (n: 1 <= self <= 10000000) -> 0 <= self <= 10000000
fn evens(n: i64) -> i64 {
    let mut many: i64 = 0;
    for i in 1..=n {
        if i % 6 == 1 && i % 35 > 4 { many += 1; }
    }
    many
}
