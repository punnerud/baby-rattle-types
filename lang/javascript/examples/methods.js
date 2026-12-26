class Trip {
    // baby: (this: {seats: 1 <= self <= 500, used: 0 <= self <= 500}, total: 0 <= self <= 1000) -> int
    each(total) {
        return Math.trunc(total / this.seats);
    }

    // baby: (this: {seats: 0 <= self <= 500, used: 0 <= self <= 500}, total: 0 <= self <= 1000) -> int
    empty(total) {
        return Math.trunc(total / this.seats);  // want
    }

    // baby: (this: {seats: 1 <= self <= 500, used: 0 <= self <= 500}) -> 0 <= self <= 500
    left() {
        return Math.max(this.seats - this.used, 0);
    }

    // baby: (this: {seats: 1 <= self <= 500, used: 0 <= self <= 500}) -> 0 <= self <= 100
    over() {
        return this.seats - 1;  // want
    }
}
