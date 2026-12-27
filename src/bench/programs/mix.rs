// baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
fn mix(n: i32) -> i32 {
    let mut x: i32 = 1;
    let mut total: i32 = 0;
    let mut i: i32 = 1;
    while i <= n {
        x = (x * 1103 + 12345) % 65536;
        total = (total + x / 3) % 1000003;
        i = i + 1;
    }
    total
}
