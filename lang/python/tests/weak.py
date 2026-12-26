"""Functions that are only weakly covered. A line with `# want` must have an error, one with `# warn` a warning, and no other line
may have either. cli/tests_python_types.py checks that."""
from typing import Annotated

Rate = Annotated[int, "1 <= self <= 100"]


def price(total: int, rate: Rate) -> int:
    return total // rate


# baby:weak
def view(request, db, xs: list[int], n: int, d: dict[str, int]):
    row = db.get(request.user.id)  # warn
    a = 100 // n  # want
    b = xs[0]  # warn
    c = d["k"]  # warn
    e = row.total // row.count  # warn
    with open("f") as f:  # warn
        s = f.read()  # warn
    try:
        q = int(s)  # warn
    except ValueError:
        q = 1
    if n > 0:
        a += 5 // n
    for r in db.all():  # warn
        a += r.x  # warn
    if a < 0:
        raise ValueError("negative")  # warn
    return price(a, n) + b + c + e + q  # want


# baby:weak
def tested(request, n: int) -> int:
    request.log("x")  # warn
    if 1 <= n <= 100:
        return price(1000, n) // n
    return 0


# baby:weak
def rate(request, x: int, r: Rate) -> int:
    request.log("x")  # warn
    return x // r


# baby:weak
def all_read(x: int, r: Rate) -> int:
    return x // r


# baby:weak
def promise(request, x: int) -> Rate:  # want
    request.log("x")  # warn
    return x


# baby:weak
def late(request) -> int:
    if request is None:
        z = 1
    return z  # warn


# baby:safe
def covered(x: int) -> int:
    return all_read(x, 3)  # want


# baby:weak
def calls_safe(request) -> int:
    request.log("x")  # warn
    return price(1000, 7)


# baby:weak
# baby:safe
def both(x: int) -> int:  # want
    return x


class View:
    # baby:weak
    def get(self, request, n: int):
        x = 10 // n  # want
        return self.rows.filter(a=x)[0]  # warn

    # baby:weak now # want
    def post(self):
        return 1


def plain(request):
    # baby:weak nobody reads it here # want
    request.log("x")
    return 100 // request.n
