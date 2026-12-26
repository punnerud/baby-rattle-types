// baby: (name: text) -> text
fn label(name: String) -> String {
    format!("seat {}", name)
}
// baby: (total: 0 <= self <= 1000, n: int, kind: text) -> int
fn rate(total: i64, n: i64, kind: &str) -> i64 {
    if kind == "group" {
        return total / n; // want
    }
    total
}
