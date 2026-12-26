# baby: (xs: [Money], i: int) -> int
function Get-At([int[]]$xs, [int]$i) {
    if ($i -lt 0 -or $i -ge $xs.Length) { return -1 }
    return $xs[$i]
}

# baby: (xs: [Money]) -> int
function Get-Best([int[]]$xs) {
    $most = 0
    foreach ($x in $xs) {
        if ($x -gt $most) { $most = $x }
    }
    return $most
}

# baby: (xs: [Money]) -> int
function Get-Capped([int[]]$xs) {
    $sum = 0
    for ($i = 0; $i -lt $xs.Length; $i++) {
        if ($sum -le 1000000) { $sum += $xs[$i] }
    }
    return $sum
}

# baby: (xs: [Money]) -> int
function Get-Last([int[]]$xs) {
    return $xs[$xs.Length - 1] # want
}

# baby: (sum: Money, xs: [Money]) -> int
function Get-Mean([int]$sum, [int[]]$xs) {
    return [math]::Truncate($sum / $xs.Length) # want
}
