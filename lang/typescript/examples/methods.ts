class Trip {
    seats: number = 1;
    used: number = 0;

    // baby: (this: {seats: 1 <= self <= 500, used: 0 <= self <= 500}, total: 0 <= self <= 1000) -> int
    each(total: number): number {
        return Math.trunc(total / this.seats);
    }

    // baby: (this: {seats: 0 <= self <= 500, used: 0 <= self <= 500}, total: 0 <= self <= 1000) -> int
    empty(total: number): number {
        return Math.trunc(total / this.seats);  // want
    }

    // baby: (this: {seats: 1 <= self <= 500, used: 0 <= self <= 500}) -> 0 <= self <= 500
    left(): number {
        return Math.max(this.seats - this.used, 0);
    }

    // baby: (this: {seats: 1 <= self <= 500, used: 0 <= self <= 500}) -> 0 <= self <= 100
    over(): number {
        return this.seats - 1;  // want
    }
}
