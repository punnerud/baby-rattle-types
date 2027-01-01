# baby: (price: 0 <= self <= 10000, off: 0 <= self <= 100) -> 0 <= self <= 10000
def discounted(price, off):
    return price * (100 - off) // 200


# baby: (net: 0 <= self <= 10000, vat: 0 <= self <= 25) -> 0 <= self <= 12500
def with_vat(net, vat):
    return net + net * vat // 100


# baby: (n: 0 <= self <= 250000) -> 0 <= self <= 250000
def clamp_total(n):
    if n > 250000:
        return 250000
    return n


# baby: (price: 0 <= self <= 10000, off: 0 <= self <= 100, vat: 0 <= self <= 25, qty: 1 <= self <= 20) -> 0 <= self <= 250000
def invoice(price, off, vat, qty):
    unit = with_vat(discounted(price, off), vat)
    return clamp_total(unit * qty)
