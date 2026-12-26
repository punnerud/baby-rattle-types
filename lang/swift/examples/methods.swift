struct Trip {
    let seats: Int
    let used: Int

    // baby: (self: {seats: 1 <= self <= 500, used: 0 <= self <= 500}, total: 0 <= self <= 1000) -> int
    func each(total: Int) -> Int {
        return total / self.seats
    }

    // baby: (self: {seats: 0 <= self <= 500, used: 0 <= self <= 500}, total: 0 <= self <= 1000) -> int
    func empty(total: Int) -> Int {
        return total / self.seats  // want
    }

    // baby: (self: {seats: 1 <= self <= 500, used: 0 <= self <= 500}) -> 0 <= self <= 500
    func left() -> Int {
        return max(self.seats - self.used, 0)
    }

    // baby: (self: {seats: 1 <= self <= 500, used: 0 <= self <= 500}) -> 0 <= self <= 100
    func over() -> Int {
        return self.seats - 1  // want
    }
}
