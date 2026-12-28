// baby: (n: 1 <= self <= 10000000) -> 0 <= self <= 1000002
fn squares(n: i64) -> i64 {
    let mut t: i64 = 0;
    let mut i: i64 = 1;
    while i <= n {
        t = (t + i % 1009) % 1000003;
        i += 1;
    }
    t
}

// baby: (n: 1 <= self <= 10000000) -> 0 <= self <= 1000002
fn mix(n: i32) -> i32 {
    let mut x: i32 = 1;
    let mut total: i32 = 0;
    let mut i: i32 = 1;
    while i <= n {
        x = (x * 1103 + 12345) % 65536;
        total = (total + x / 3) % 1000003;
        i += 1;
    }
    total
}

// baby: (a: 1 <= self <= 100000000, b: 1 <= self <= 1000000) -> 1 <= self <= 1000000
fn gcd(a: i64, b: i64) -> i64 {
    let mut x = a;
    let mut y = b;
    while y > 0 {
        let r = x % y;
        x = y;
        y = r;
    }
    if x >= 1 && x <= 1000000 { x } else { 1 }
}

// baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000006
fn shared(n: i64) -> i64 {
    let mut total: i64 = 0;
    let mut i: i64 = 1;
    while i <= n {
        total = (total + gcd(i, 5040)) % 1000007;
        i += 1;
    }
    total
}

// baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 100000000
fn primes(n: i64) -> i64 {
    let mut many: i64 = 0;
    for i in 1..=n {
        if prime(i) == 1 { many += 1; }
    }
    many
}

// baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1
fn prime(n: i64) -> i64 {
    if n < 2 { return 0; }
    let mut d: i64 = 2;
    while d <= 10000 && d * d <= n {
        if n % d == 0 { return 0; }
        d += 1;
    }
    1
}
