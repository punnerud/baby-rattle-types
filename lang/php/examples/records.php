<?php
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
function fa(Seat $seat): int {
    return intdiv($seat->price, $seat->count);
}
// baby: (seat: {price: int, count: int}) -> int
function fb(Seat $seat): int {
    return intdiv($seat->price, $seat->count); // want
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
function fc(Seat $seat): int { // want
    $seat->count = 0;
    return intdiv($seat->price, $seat->count);
}
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
function fd(Seat $seat): int {
    return fa($seat);
}
