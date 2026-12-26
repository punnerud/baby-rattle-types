<?php
// baby: (xs: [Money], i: int) -> int
function at(array $xs, int $i): int {
    if ($i < 0 || $i >= count($xs)) { return -1; }
    return $xs[$i];
}

// baby: (xs: [Money]) -> int
function best(array $xs): int {
    $most = 0;
    foreach ($xs as $x) {
        if ($x > $most) { $most = $x; }
    }
    return $most;
}

// baby: (xs: [Money]) -> int
function capped(array $xs): int {
    $sum = 0;
    for ($i = 0; $i < count($xs); $i++) {
        if ($sum <= 1000000) { $sum += $xs[$i]; }
    }
    return $sum;
}

// baby: (xs: [Money]) -> int
function last(array $xs): int {
    return $xs[count($xs) - 1]; // want
}

// baby: (sum: Money, xs: [Money]) -> int
function mean(int $sum, array $xs): int {
    return intdiv($sum, count($xs)); // want
}
