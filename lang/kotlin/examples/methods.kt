class Trip(val seats: Int, val used: Int) {
    // baby: (this: {seats: 1 <= self <= 500, used: 0 <= self <= 500}, total: 0 <= self <= 1000) -> int
    fun each(total: Int): Int {
        return total / this.seats
    }

    // baby: (this: {seats: 0 <= self <= 500, used: 0 <= self <= 500}, total: 0 <= self <= 1000) -> int
    fun empty(total: Int): Int {
        return total / this.seats  // want
    }

    // baby: (this: {seats: 1 <= self <= 500, used: 0 <= self <= 500}) -> 0 <= self <= 500
    fun left(): Int {
        return maxOf(this.seats - this.used, 0)
    }

    // baby: (this: {seats: 1 <= self <= 500, used: 0 <= self <= 500}) -> 0 <= self <= 100
    fun over(): Int {
        return this.seats - 1  // want
    }
}
