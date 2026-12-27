"""The cleanest way to write a function, found as a route optimizer finds a route.

The cost is what is made small: imports, functions, lines, characters (translate.COSTS). Two things must hold for a way to count at all:

    read back, it is the same function     what is written is parsed as the new language, and its normal form (`same`) is that of the
                                           plain translation. The rewrites here and the normal form are two pieces of code
    it is still proved                     as code of the new language, by the same prover as everything else

The search is an iterated local search: go down by the best single rewrite until none helps, shake (a few rewrites at random, some
undone), go down again, and keep what is better. The cost of a rewrite is seen from the one function that it changes; the dear part,
the proof, is asked for only when a way would beat the best so far. `--rounds N` and `--time 60s` let it shake for longer.
"""
import random
import re
import time

SWAP = {">": "<", ">=": "<="}
FLIP = {"<": ">=", "<=": ">", ">": "<=", ">=": "<", "==": "!=", "!=": "=="}


def tagged(x):
    return isinstance(x, tuple) and bool(x) and isinstance(x[0], str)


def each_part(x, f):
    """x with f done to the parts that are expressions, statements or lists of them. The node at the end is left alone."""
    if isinstance(x, list):
        return [f(p) for p in x]
    if tagged(x):
        return (x[0], *(f(p) if isinstance(p, (tuple, list)) else p for p in x[1:-1]), x[-1])
    return tuple(f(p) if isinstance(p, (tuple, list)) else p for p in x)


def reads(x, name):
    """How often a name is read."""
    if tagged(x):
        if x[0] == "var":
            return int(x[1] == name)
        if x[0] == "set" and x[1][0] == "var":
            return reads(x[2], name)
        return sum(reads(p, name) for p in x[1:-1] if isinstance(p, (tuple, list)))
    return sum(reads(p, name) for p in x if isinstance(p, (tuple, list)))


def sets(x, name):
    if tagged(x):
        here = x[0] in ("set", "aug") and x[1][:2] == ("var", name) or x[0] in ("range", "each") and x[1] == name
        return here + sum(sets(p, name) for p in x[1:-1] if isinstance(p, list))
    return sum(sets(p, name) for p in x if isinstance(p, (tuple, list)))


def names(x, out=None):
    out = [] if out is None else out
    if tagged(x) and x[0] == "var":
        out.append(x[1])
    for p in (x[1:-1] if tagged(x) else x):
        if isinstance(p, (tuple, list)):
            names(p, out)
    return out


def put(x, name, e):
    """x with e in the place of a name."""
    if tagged(x) and x[0] == "var":
        return e if x[1] == name else x
    return each_part(x, lambda p: put(p, name, e))


def ends(body):
    return bool(body) and (body[-1][0] in ("return", "break", "continue", "stop") or body[-1][0] == "if" and ends(body[-1][2]) and ends(body[-1][3]))


def has(body, tag):
    return any(s[0] == tag or any(isinstance(p, list) and has(p, tag) for p in s[1:-1]) for s in body)


def loops_own(body, tag):
    """A `continue` or `break` of this loop, and not of one inside it."""
    return any(s[0] == tag or s[0] == "if" and (loops_own(s[2], tag) or loops_own(s[3], tag)) for s in body)


def plain(body):
    """Nothing but its own names is changed: then a value may be computed a line later."""
    return not any(s[0] in ("do", "push", "try", "stop") or s[0] in ("set", "aug") and s[1][0] != "var" or any(isinstance(p, list) and not plain(p) for p in s[1:-1]) for s in body)


# ---------------------------------------------------------------- the normal form: what two ways to write one function have in common

def same(body, p, params):
    """The function without its lines, its names for locals, and the choices of this file."""
    body, free = strip(body, p), plain(body)
    for _ in range(60):
        after = tidy(body, free)
        if after == body:
            break
        body = after
    return renamed(body, set(params))


def strip(x, p):
    if isinstance(x, list):
        return [strip(s, p) for s in x]
    if not tagged(x):
        return tuple(strip(s, p) if isinstance(s, (tuple, list)) else s for s in x)
    x = (*(strip(s, p) if isinstance(s, (tuple, list)) else s for s in x[:-1]), None)
    if x[0] == "call" and (how := p.known.get(x[1])):
        return "how", how, tuple(sorted(x[2], key=repr)) if how in ("min", "max") else x[2], None
    if x[0] == "method" and (how := p.methods.get(x[2])) == "len":
        return "how", how, (x[1],), None
    if x[0] == "aug":
        return "set", x[1], ("bin", x[2], x[1], x[3], None), None, None
    if x[0] == "set":
        return "set", x[1], x[2], None, None                   # the type that is written there is proved, not compared
    return x


def value(e):
    """The normal form of an expression whose parts have theirs."""
    if e[0] == "bin" and e[1] in SWAP:
        return value(("bin", SWAP[e[1]], e[3], e[2], None))
    if e[0] == "un" and e[1] == "-" and e[2][0] == "int":
        return "int", -e[2][1], None
    if e[0] == "un" and e[1] == "!":
        return no(e[2])
    if e[0] == "if":
        _, c, a, b, _ = e
        if turned(c):
            c, a, b = no(c), b, a
        if a == b:
            return a
        if a[0] == b[0] == "bool":
            return c if a[1] else no(c)
        if c[0] == "bin" and c[1] == "<" and {repr(c[2]), repr(c[3])} == {repr(a), repr(b)}:
            return "how", "min" if c[2] == a else "max", tuple(sorted((a, b), key=repr)), None
        for k, x, y in ((c, a, b), (no(c), b, a)):             # p and x < y ? x : y   is   p ? min(x, y) : y
            if k[0] == "and":
                for p, q in ((k[1], k[2]), (k[2], k[1])):
                    if (least := value(("if", q, x, y, None)))[0] == "how" and least[1] in ("min", "max"):
                        return value(("if", p, least, y, None))
        for x, w, here in ((a, b, c), (b, a, no(c))):          # c ? (d ? v : w) : w   is   c and d ? v : w
            if x[0] == "if" and w in x[2:4]:
                d, v = (x[1], x[2]) if x[3] == w else (no(x[1]), x[3])
                return value(("if", ("and", here, d, None), v, w, None))
        return "if", c, a, b, None
    if e[0] == "how" and e[1] in ("min", "max"):
        return (*e[:2], tuple(sorted(e[2], key=repr)), None)
    return e


def turned(c):
    """Of a condition and its opposite, one is the normal form."""
    key = lambda x: (len(repr(x)), repr(x))
    return key(no(c)) < key(c)


def no(c):
    if c[0] == "un" and c[1] == "!":
        return c[2]
    if c[0] == "bin" and c[1] in FLIP:
        return value(("bin", FLIP[c[1]], c[2], c[3], None))
    if c[0] in ("and", "or"):
        return {"and": "or", "or": "and"}[c[0]], no(c[1]), no(c[2]), None
    if c[0] == "bool":
        return "bool", not c[1], None
    return "un", "!", c, None


def tidy(x, free):
    if tagged(x) and not isinstance(x, list):
        return value(each_part(x, lambda p: tidy(p, free)))
    if not isinstance(x, list):
        return each_part(x, lambda p: tidy(p, free))
    out = []
    for i, s in enumerate(x):
        s, rest = each_part(s, lambda p: tidy(p, free)), x[i + 1:]
        if s[0] == "range":
            _, k, low, high, inside, body, _ = s
            k = "var", k, None
            s = "while", ("bin", "<=" if inside else "<", k, high, None), body, [("set", k, ("bin", "+", k, ("int", 1, None), None), None, None)], None
            out.append(("set", k, low, None, None))
        elif s[0] == "each":
            _, item, xs, body, _ = s
            k = "var", f"place of {item}", None
            if not sets(body, item):
                s = ("while", ("bin", "<", k, ("how", "len", (xs,), None), None), put(body, item, ("index", xs, k, None)), [("set", k, ("bin", "+", k, ("int", 1, None), None), None, None)], None)
                out.append(("set", k, ("int", 0, None), None, None))
        elif s[0] == "while" and s[3] and not loops_own(s[2], "continue"):
            s = "while", s[1], [*s[2], *s[3]], [], None
        elif s[0] == "if":
            _, c, a, b, _ = s
            if turned(c):
                c, a, b = no(c), b, a
            if rest and (ends(a) or ends(b)):                  # what comes after belongs to the branch that goes on
                a, b, rest = a if ends(a) else [*a, *rest], b if ends(b) else [*b, *rest], []
            for one, other, here in ((a, b, c), (b, a, no(c))):      # if c: if d: ...   is   if c and d: ...
                if not other and len(one) == 1 and one[0][0] == "if" and [] in one[0][2:4]:
                    d, v = (one[0][1], one[0][2]) if not one[0][3] else (no(one[0][1]), one[0][3])
                    c, a, b = value(("and", here, d, None)), v, []
                    if turned(c):
                        c, a, b = no(c), b, a
                    break
            s = "if", c, a, b, None
            if len(a) == len(b) == 1 and a[0][0] == b[0][0] == "return" and a[0][1] and b[0][1]:
                s = "return", value(("if", c, a[0][1], b[0][1], None)), None
            elif free and {len(a), len(b)} <= {0, 1} and (one := (a or b) and (a or b)[0]) and one[0] == "set" and one[1][0] == "var" and (not a or a[0][:2] == one[:2]) and (not b or b[0][:2] == one[:2]):
                s = "set", one[1], value(("if", c, a[0][2] if a else one[1], b[0][2] if b else one[1], None)), None, None
            out.append(s)
            if not rest and x[i + 1:]:
                break
            continue
        out.append(s)
        if s[0] in ("return", "break", "continue", "stop"):
            break
    if free:
        i = 0
        while i + 1 < len(out):
            a, b = out[i], out[i + 1]
            if a[0] == "set" and b[0] == "set" and a[1] == b[1] and reads(b[2], a[1][1]) == 1:       # x = e, x = f(x)
                out[i:i + 2] = [("set", a[1], value(put(b[2], a[1][1], a[2])), None, None)]
            elif a[0] == "set" and b[0] == "return" and b[1] == a[1]:
                out[i:i + 2] = [("return", a[2], None)]
            else:
                i += 1
    return out


def renamed(body, params):
    seen = {}

    def go(x):
        if tagged(x) and x[0] == "var" and x[1] not in params:
            return "var", seen.setdefault(x[1], f"local {len(seen)}"), None
        x = each_part(x, go)
        return value(x) if tagged(x) and x[0] == "how" else x
    return go(body)                                            # a local is set before it is read, so the order in min(a, b) names nothing


# ---------------------------------------------------------------- the rewrites: each gives other ways to write the statements from i on

class Around:
    """What a rewrite may want to know of the whole function."""

    def __init__(self, body, p, to, params):
        self.body, self.p, self.to, self.free = body, p, to, plain(body)
        self.taken = {*names(body), *params}
        self.by = {how: k for k, how in p.known.items() if how in ("min", "max")}

    def least(self, how, a, b, n):
        return ("call", self.by[how], (a, b), n) if how in self.by else None


def as_value(b, i, w):
    """if c: x = a else: x = b, and two returns, as one value."""
    s = b[i]
    if w.to in ("go", "scratch") or s[0] != "if" or len(s[2]) != 1:
        return
    a, n = s[2][0], s[-1]
    nested = lambda *es: any(holds_if(e) for e in es)
    if len(s[3]) == 1:
        c = s[3][0]
        if a[0] == c[0] == "set" and a[1][0] == "var" and a[1][:2] == c[1][:2] and not nested(s[1], a[2], c[2]):
            yield 1, [("set", a[1], ("if", s[1], a[2], c[2], n), None, n)]
        if a[0] == c[0] == "return" and a[1] and c[1] and not nested(s[1], a[1], c[1]):
            yield 1, [("return", ("if", s[1], a[1], c[1], n), n)]
    if not s[3] and i + 1 < len(b) and a[0] == b[i + 1][0] == "return" and a[1] and b[i + 1][1] and not nested(s[1], a[1], b[i + 1][1]):
        yield 2, [("return", ("if", s[1], a[1], b[i + 1][1], n), n)]


def holds_if(e):
    return tagged(e) and (e[0] == "if" or any(holds_if(p) for p in e[1:-1] if isinstance(p, tuple))) or isinstance(e, tuple) and not tagged(e) and any(map(holds_if, e))


def as_items(b, i, w):
    """for i in 0 ..< len(xs), where i is used only in xs[i]: a loop over the items."""
    from .translate import for_each
    s = b[i]
    if s[0] == "range":
        got = for_each([(*s[:5], s[5], s[6])], {**w.p.known, **w.p.methods}, w.taken)
        if got[0][0] == "each":
            yield 1, got


def as_range(b, i, w):
    """i = low; while i < high: ...; i += 1"""
    if i + 1 >= len(b) or b[i][0] != "set" or b[i][1][0] != "var" or b[i + 1][0] != "while":
        return
    (_, x, low, _, _), (_, c, body, step, n) = b[i], b[i + 1]
    k, whole = x[1], [*body, *step]
    if c[0] == "un" and c[1] == "!" and c[2][0] == "bin" and c[2][1] in FLIP:
        c = ("bin", FLIP[c[2][1]], *c[2][2:])
    if c[0] != "bin" or not whole:
        return
    op, left, high = c[1], c[2], c[3]
    if op in SWAP:
        op, left, high = SWAP[op], high, left
    last = whole[-1]
    up = last[0] == "aug" and last[1][:2] == x[:2] and last[2] == "+" and last[3][:2] == ("int", 1) or last[0] == "set" and last[1][:2] == x[:2] and last[2][0] == "bin" and last[2][1] == "+" and (
        last[2][2][:2] == x[:2] and last[2][3][:2] == ("int", 1) or last[2][3][:2] == x[:2] and last[2][2][:2] == ("int", 1))
    inner = whole[:-1]
    if op not in ("<", "<=") or left[:2] != x[:2] or not up or step and body and loops_own(body, "continue") or not step and loops_own(inner, "continue") or sets(inner, k) or reads(high, k):
        return
    if any(sets(whole, v) for v in names(high)) or reads(w.body, k) != reads(b[i + 1], k) or sets(w.body, k) != 2 or not w.free and any(q[0] in ("call",) for q in walk(high)):
        return
    if op == "<=" and high[0] == "bin" and high[1] == "-" and high[3][:2] == ("int", 1):
        op, high = "<", high[2]
    yield 2, [("range", k, low, high, op == "<=", inner, n)]


def walk(e):
    if tagged(e):
        yield e
    for p in (e[1:-1] if tagged(e) else e):
        if isinstance(p, (tuple, list)):
            yield from walk(p)


def no_else(b, i, w):
    """if c: return a else: ...    the else is not needed"""
    s = b[i]
    if s[0] == "if" and s[3] and ends(s[2]):
        yield 1, [("if", s[1], s[2], [], s[-1]), *s[3]]


def other_way(b, i, w):
    """if not c: A else: B"""
    s = b[i]
    if s[0] == "if" and s[1][0] == "un" and s[1][1] == "!":
        c = s[1][2]
        if s[3]:
            yield 1, [("if", c, s[3], s[2], s[-1])]
        if c[0] == "bin" and c[1] in FLIP:
            yield 1, [("if", ("bin", FLIP[c[1]], *c[2:]), s[2], s[3], s[-1])]
    if s[0] == "while" and s[1][0] == "un" and s[1][1] == "!" and s[1][2][0] == "bin" and s[1][2][1] in FLIP and w.to != "scratch":
        yield 1, [("while", ("bin", FLIP[s[1][2][1]], *s[1][2][2:]), *s[2:])]


def both_at_once(b, i, w):
    """if a: if b: ..."""
    s = b[i]
    if s[0] == "if" and not s[3] and len(s[2]) == 1 and s[2][0][0] == "if" and not s[2][0][3]:
        yield 1, [("if", ("and", s[1], s[2][0][1], s[-1]), s[2][0][2], [], s[-1])]


def as_least(b, i, w):
    """x = a if a < b else b, and: if b < x: x = b"""
    s = b[i]
    c = x = y = None
    if s[0] in ("set", "return") and (e := s[2] if s[0] == "set" else s[1]) and e[0] == "if":
        _, c, x, y, n = e
        first = x, y
        made = lambda v: [(*s[:2], v, *s[3:])] if s[0] == "set" else [("return", v, s[-1])]
    elif s[0] == "if" and not s[3] and len(s[2]) == 1 and s[2][0][0] == "set" and s[2][0][1][0] == "var":
        c, x, y, n = s[1], s[2][0][2], s[2][0][1], s[-1]
        first = y, x
        made = lambda v: [("set", s[2][0][1], v, None, s[-1])]
    if c is None or c[0] != "bin" or c[1] not in ("<", "<=", ">", ">="):
        return
    bare = lambda e: repr(strip(e, w.p))
    l, r = (c[2], c[3]) if c[1] in ("<", "<=") else (c[3], c[2])
    how = "min" if (bare(l), bare(r)) == (bare(x), bare(y)) else "max" if (bare(l), bare(r)) == (bare(y), bare(x)) else None
    if how and (v := w.least(how, *first, n)) and w.to != "scratch":
        yield 1, made(v)


def itself(b, i, w):
    """return True if c else False"""
    s = b[i]
    e = s[2] if s[0] == "set" else s[1] if s[0] == "return" else None
    if e and e[0] == "if" and e[2][0] == e[3][0] == "bool" and e[2][1] != e[3][1]:
        v = e[1] if e[2][1] else ("un", "!", e[1], e[-1])
        yield 1, [(*s[:2], v, *s[3:])] if s[0] == "set" else [("return", v, s[-1])]


def straight(b, i, w):
    """x = e; return x"""
    if not w.free or i + 1 >= len(b) or b[i][0] != "set" or b[i][1][0] != "var":
        return
    a, s = b[i], b[i + 1]
    if s[0] == "return" and s[1] and s[1][:2] == a[1][:2]:
        yield 2, [("return", a[2], a[-1])]
    if s[0] == "set" and s[1][:2] == a[1][:2] and reads(s[2], a[1][1]) == 1:
        yield 2, [("set", a[1], put(s[2], a[1][1], a[2]), a[3], a[-1])]


def in_place(b, i, w):
    """x = x + e"""
    s = b[i]
    if s[0] == "set" and s[2][0] == "bin" and s[2][1] in ("+", "-", "*") and s[2][2][:-1] == s[1][:-1] and s[1][0] == "var" and (w.to != "scratch" or s[2][1] == "+"):
        yield 1, [("aug", s[1], s[2][1], s[2][3], s[-1])]


REWRITES = (as_value, as_items, as_range, no_else, other_way, both_at_once, as_least, itself, straight, in_place)


def ways(body, w):
    """Every body that is one rewrite away."""
    def block(b, back):
        for i in range(len(b)):
            for r in REWRITES:
                for used, made in r(b, i, w):
                    yield back([*b[:i], *made, *b[i + used:]])
            for at, part in enumerate(b[i]):
                if isinstance(part, list):
                    yield from block(part, lambda new, i=i, at=at: back([*b[:i], (*b[i][:at], new, *b[i][at + 1:]), *b[i + 1:]]))
    yield from block(body, lambda new: new)


# ---------------------------------------------------------------- the search

class Search:
    """bodies: {function: its statements}. price(name, body) -> cost, or None where it cannot be written; right(bodies) -> does all of it hold?"""

    def __init__(self, bodies, around, price, right, rounds=8, seconds=None):
        self.bodies, self.around, self.price, self.right = dict(bodies), around, price, right
        self.rounds, self.until = rounds, time.monotonic() + seconds if seconds else None
        self.start = dict(bodies)
        self.seen, self.tried, self.asked, self.turns, self.chance = {}, 0, 0, 0, random.Random(1)

    def cost(self, name, body):
        key = name, repr(strip(body, self.around(name, body).p))
        if key not in self.seen:
            self.tried += 1
            self.seen[key] = self.price(name, body)
        return self.seen[key]

    def over(self):
        return self.until is not None and time.monotonic() > self.until

    def near(self, name, body):
        out = []
        for new in ways(body, self.around(name, body)):
            c = self.cost(name, new)
            if c is not None:
                out.append((c, len(out), new))
        return sorted(out, key=lambda x: x[:2])

    def holds(self, name, body):
        self.asked += 1
        return self.right({**self.bodies, name: body}, name)

    def down(self, name, body, sure):
        """By the best rewrite, until none is cheaper. `sure`: each step has to hold, so that one that does not is passed over."""
        while not self.over():
            now = self.cost(name, body)
            for c, _, new in self.near(name, body):
                if c >= now:
                    return body
                if not sure or self.holds(name, new):
                    body = new
                    break
            else:
                return body
        return body

    def run(self):
        for name in self.bodies:
            self.bodies[name] = self.down(name, self.bodies[name], True)
        plain_, best = dict(self.bodies), {name: self.cost(name, b) for name, b in self.bodies.items()}
        failed, open_ = set(), [n for n in self.bodies if self.near(n, self.start[n])]        # one that nothing can change is done
        while open_ and not self.over() and (self.until is not None or self.turns < self.rounds):
            self.turns += 1
            for name in open_:
                body = self.chance.choice((plain_[name], self.bodies[name], self.start[name]))
                for _ in range(self.chance.randint(1, 4)):
                    if near := self.near(name, body):
                        body = self.chance.choice(near)[2]
                body = self.down(name, body, False)
                c = self.cost(name, body)
                key = name, repr(strip(body, self.around(name, body).p))
                if c is not None and c < best[name] and key not in failed:
                    if self.holds(name, body):
                        self.bodies[name], best[name] = body, c
                    else:
                        failed.add(key)
        return self.bodies
