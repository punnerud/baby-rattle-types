# baby: (price: 0 <= self <= 10000, off: 0 <= self <= 100) -> 0 <= self <= 10000
def reduced(price, off):
    return price * (100 - off) // 100
