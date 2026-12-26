use strict; use warnings;

# baby: (base: Money, off: Percent) -> Money
sub fare {
    my ($base, $off) = @_;
    return int($base * (100 - $off) / 100);
}

# baby: (total: Money, seats: Seats) -> int
sub each_seat {
    my ($total, $seats) = @_;
    return int($total / $seats);
}

# baby: (sold: Count, seats: Seats) -> Percent
sub fill {
    my ($sold, $seats) = @_;
    if ($sold >= $seats) { return 100; }
    my $p = int($sold * 100 / $seats);
    return $p <= 100 ? $p : 100;
}

# baby: (start: Hour, hours: Count) -> Hour
sub arrival {
    my ($start, $hours) = @_;
    return ($start + $hours) % 24;
}

# baby: (base: Money, people: int) -> int
sub share {
    my ($base, $people) = @_;
    if ($people > 500) { return 0; }
    return each_seat(fare($base, 50), $people); # want
}

# baby: (total: Money, people: int) -> int
sub split_it {
    my ($total, $people) = @_;
    return int($total / $people); # want
}
1;
