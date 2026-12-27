// baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
pub fn mix(n: i64) i64 {
    var x: i64 = 1;
    var total: i64 = 0;
    var i: i64 = 1;
    while (i <= n) : (i += 1) {
        x = @mod(x * 1103 + 12345, 65536);
        total = @mod(total + @divTrunc(x, 3), 1000003);
    }
    return total;
}
