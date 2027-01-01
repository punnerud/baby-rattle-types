# baby: (a: 0 <= self <= 255, b: 0 <= self <= 255) -> 0 <= self <= 255
def addmod(a, b):
    s = a + b
    if s >= 255:
        return s - 255
    return s


# baby: (s1: 0 <= self <= 255, byte: 0 <= self <= 255) -> 0 <= self <= 255
def step1(s1, byte):
    return addmod(s1, byte)


# baby: (s2: 0 <= self <= 255, s1: 0 <= self <= 255) -> 0 <= self <= 255
def step2(s2, s1):
    return addmod(s2, s1)


# baby: (xs: [0 <= self <= 255]) -> 0 <= self <= 65535
def fletcher(xs):
    s1 = 0
    s2 = 0
    for x in xs:
        s1 = step1(s1, x)
        s2 = step2(s2, s1)
    return s2 * 256 + s1 + 1
