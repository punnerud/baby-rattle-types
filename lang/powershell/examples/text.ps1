# baby: (name: text) -> text
function label([string]$name) {
    return "seat " + $name
}
# baby: (total: 0 <= self <= 1000, n: int, kind: text) -> int
function rate([int]$total, [int]$n, [string]$kind) {
    if ($kind -ceq "group") {
        return [Math]::Truncate($total / $n) # want
    }
    return $total
}
