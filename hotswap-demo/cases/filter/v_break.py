# baby: (x: 0 <= self <= 10000, lo: 0 <= self <= 10000, hi: 0 <= self <= 10000) -> 0 <= self <= 10000
def clamp(x, lo, hi):
    if lo > hi:
        return lo
    if x < lo:
        return lo
    if x > hi:
        return hi
    return x


# baby: (prev: 0 <= self <= 10000, sample: 0 <= self <= 10000) -> 0 <= self <= 10000
def ema(prev, sample):
    return (prev * 3 + sample) // 4


# baby: (prev: 0 <= self <= 10000, sample: 0 <= self <= 10000) -> 0 <= self <= 10000
def rise(prev, sample):
    if sample > prev + 50:
        return prev + 50
    if sample + 50 < prev:
        return prev - 50
    return sample


# baby: (prev: 0 <= self <= 10000, sample: 0 <= self <= 10000, lo: 0 <= self <= 10000, hi: 0 <= self <= 10000) -> 0 <= self <= 10000
def step(prev, sample, lo, hi):
    y = ema(rise(prev, sample), sample)
    return clamp(y, lo, hi) + 1
