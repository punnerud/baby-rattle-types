use strict; use warnings;

# baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
sub mix {
    my ($n) = @_;
    my $x = 1;
    my $total = 0;
    my $i = 1;
    while ($i <= $n) {
        $x = ($x * 1103 + 12345) % 65536;
        $total = ($total + int($x / 3)) % 1000003;
        $i = $i + 1;
    }
    return $total;
}
1;
