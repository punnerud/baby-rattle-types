"""Exact decimals: `0.00 <= self <= 100.00` in a line, for the types that a language counts exactly in (decimal, BigDecimal, Decimal).

12.50 is 1250 hundredths, so the proof is one of whole numbers, and nothing in the checker is new. A type is ("dec", name, conditions,
how many decimals), and the tree holds the value times 10 ** that. + - * and comparisons are exact. Where a language keeps a limited
number of digits, it is a problem if a result may have more. Rounding is said in the code, or it is refused. A `/` is refused: it rounds
by itself. double and float are no such types, for 0.1 is not in them.
"""
import re
from fractions import Fraction

from shared import refine
from shared import tree as T

from .syntax import Refused, short, text

TYPE = {"python": "Decimal", "csharp": "decimal", "java": "BigDecimal", "kotlin": "BigDecimal", "scala": "BigDecimal", "ruby": "BigDecimal", "powershell": "decimal", "sql": "numeric", "plpgsql": "numeric", "cobol": "a PICTURE with V"}
DIGITS = {"python": 94, "csharp": 96, "powershell": 96, "scala": 113}       # a signed number of so many bits is always exact: 28, 28, 28 and 34 digits
NUM = r"([+-]?\d+(?:\.\d+)?)"
MADE = {"python": rf"(?:decimal\.)?Decimal\(\s*(?:\"{NUM}\"|'{NUM}'|([+-]?\d+))\s*\)", "csharp": r"(\d+(?:\.\d+)?)[mM]", "java": rf"new\s+(?:java\.math\.)?BigDecimal\(\s*\"{NUM}\"\s*\)",
        "kotlin": rf"(?:java\.math\.)?BigDecimal\(\s*\"{NUM}\"\s*\)", "scala": rf"BigDecimal\(\s*(?:\"{NUM}\"|([+-]?\d+))\s*\)", "ruby": rf"BigDecimal\(\s*(?:\"{NUM}\"|'{NUM}')\s*\)", "powershell": r"(\d+(?:\.\d+)?)[dD]", "sql": r"(\d+\.\d+)"}
NAMED = {f"BigDecimal.{w}": v for w, v in (("ZERO", "0"), ("ONE", "1"), ("TEN", "10"))}
METHODS = {"java": {"add": "+", "subtract": "-", "multiply": "*"}, "kotlin": {"add": "+", "subtract": "-", "multiply": "*", "plus": "+", "minus": "-", "times": "*"}}
ROUNDS = {"python": {"round": "even"}, "csharp": {"Math.Round": "even", "decimal.Round": "even", "Math.Floor": "floor", "Math.Truncate": "down", "decimal.Truncate": "down", "decimal.Floor": "floor"},
          "powershell": {"math.round": "even", "math.floor": "floor", "math.truncate": "down"},
          **dict.fromkeys(("sql", "plpgsql"), {"round": "up", "trunc": "down", "floor": "floor"}), "cobol": {"integer": "floor", "integer-part": "down"}}
OWN = {"ruby": {"round": "up", "floor": "floor", "truncate": "down"}}        # x.round(2)
MODES = {"HALF_UP": "up", "HALF_EVEN": "even", "DOWN": "down", "FLOOR": "floor", "AwayFromZero": "up", "ToEven": "even", "ToZero": "down", "ToNegativeInfinity": "floor"}
MOST = 12                                                      # decimals


class Again(Exception):
    """A variable turned out to need more decimals than it was read with: read the function once more."""


class Scaled(int):
    """A constant of a condition: a whole number of hundredths, that is written as a person wrote it."""

    def __new__(cls, v, scale):
        x = int.__new__(cls, v)
        x.scale = scale
        return x

    def __str__(self):
        return shown(int(self), self.scale)

    __repr__ = __str__

    def __format__(self, spec):
        return str(self)


def shown(v, scale):
    s = f"{abs(v):0{scale + 1}d}"
    return ("-" if v < 0 else "") + (f"{s[:-scale]}.{s[-scale:]}" if scale else s)


def scaled(s):
    """(whole number, decimals) of a number that is written out."""
    a, _, b = s.partition(".")
    return int(a + b), len(b)


def parse(s, constant=lambda name: None):
    """The conditions of `0.00 <= self <= 100.00`, or None if no decimal stands there."""
    found = re.findall(r"(?<![\w.])\d+\.\d+(?![\w.])", s)
    if not found:
        return None
    scale = max(len(x.split(".")[1]) for x in found)
    if scale > MOST:
        raise refine.NotUnderstood(f"more than {MOST} decimals")
    if re.search(r"[*+(]", s) or re.search(r"[A-Za-z_]\w*", re.sub(r"\b(self|and)\b", "", s)):
        raise refine.NotUnderstood("only numbers that are written out stand beside a decimal")
    whole = re.sub(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])", lambda m: str(scaled(m[0])[0] * 10 ** (scale - scaled(m[0])[1])), s)
    return tuple((op, Scaled(c, scale)) for op, c in refine.parse(whole))


def of(name, conds):
    """The type of a condition that decimals() has read, or None."""
    return ("dec", name, conds, conds[0][1].scale) if conds and isinstance(conds[0][1], Scaled) else None


def plain(scale):
    return "dec", None, (), scale


# ---------------------------------------------------------------- the source

def expression(s, n):
    """A decimal that is written out."""
    p = s.p.name
    if p not in MADE or not n.is_named:
        return None
    t = text(n).strip()
    if p in ("java", "kotlin") and t in NAMED:
        t = NAMED[t]
    elif p == "powershell" and (m := re.fullmatch(r"\[decimal\]\s*(\d+\.\d+)", t, re.I)):
        if len(m[1]) > 15 or Fraction(float(m[1])) != Fraction(m[1]):      # the number is a double first, and [decimal]0.1 is not 0.1
            raise Refused(n, f"{short(n)} is a double first, and not just {m[1]}: take it as a parameter, or count in the smallest unit")
        t = m[1]
    elif m := re.fullmatch(MADE[p], t):
        t = next(g for g in m.groups() if g is not None)
    else:
        return None
    v, scale = scaled(t.lstrip("+"))
    if scale > MOST:
        raise Refused(n, f"{short(n)}: more than {MOST} decimals")
    return "dec", v, scale, n


# ---------------------------------------------------------------- the tree

def is_dec(low, e, env):
    """Is it a decimal? Asked before anything is lowered, so that all else goes its usual way."""
    k = e[0]
    if low.p.name not in TYPE:
        return False
    if k == "dec":
        return True
    if k == "var":
        return env.get(e[1], ("",))[0] == "dec"
    if k == "bin":
        return e[1] in ("+", "-", "*", "/") and (is_dec(low, e[2], env) or is_dec(low, e[3], env))
    if k == "un":
        return e[1] == "-" and is_dec(low, e[2], env)
    if k == "if":
        return is_dec(low, e[2], env) or is_dec(low, e[3], env)
    if k == "index":
        t = env.get(e[1][1], ("",)) if e[1][0] == "var" else ("",)
        return t[0] == "list" and t[1][0] == "dec"
    if k == "method":
        if e[1][0] == "var" and e[1][1] in low.sig.records and not e[3]:
            return dict(low.sig.records[e[1][1]]).get(e[2], ("",))[0] == "dec"
        if is_dec(low, e[1], env):
            return True
        name = path(e)
        return name is not None and is_dec(low, ("call", name, e[3], e[-1]), env)
    if k == "call":
        if e[1] in ROUNDS.get(low.p.name, ()) or low.p.known.get(e[1]) in ("min", "max", "abs"):
            return any(is_dec(low, a, env) for a in e[2])
        if e[1] in low.p.known:
            return False
        try:
            return low.resolve(e[1], e[-1])[1].result[0] == "dec"
        except Refused:
            return False
    return False


def path(e):
    if e[0] == "var":
        return e[1]
    if e[0] == "method" and not (e[1][0] == "method" and e[1][3]):
        a = path(e[1])
        return a and f"{a}.{e[2]}"
    return None


def raised(low, tree, frm, to, n):
    """The same number with more decimals."""
    if frm == to:
        return tree
    if isinstance(tree, T.Const):
        return T.Const(tree.v * 10 ** (to - frm), at=low.at(n))
    return T.Op("mul", tree, T.Const(10 ** (to - frm), at=low.at(n)), at=low.at(n))


def value(low, e, env):
    """(tree, decimals) of a decimal, or of a whole number beside one."""
    tree, t = low.ex(e, env)
    if t[0] == "dec":
        return tree, t[3]
    if t[0] in ("int", "must", "lit") and low.p.name not in ("java", "kotlin"):
        return tree, 0
    raise Refused(e[-1], f"{short(e[-1])} is {t[0] if t[0] != 'opt' else 'perhaps missing'}, and a decimal is needed")


def exact(low, tree, scale, n):
    if scale > MOST:
        raise Refused(n, f"{short(n)} has {scale} decimals: round it")
    bits = DIGITS.get(low.p.name)
    return (tree if bits is None or isinstance(tree, T.Const) and abs(tree.v) >> (bits - 1) == 0 else T.Fits(bits, True, tree, at=low.at(n))), plain(scale)


def made(low, e, env):
    return T.Const(e[1], at=low.at(e[-1])), plain(e[2])


BACK = {"==": "eq", "!=": "ne", "<": "lt", "<=": "le", ">": "gt", ">=": "ge"}


def binary(low, e, env):
    """`a + b` and `a < b` where one of them is a decimal; None if none is."""
    _, op, l, r, n = e
    if low.p.name not in TYPE:
        return None
    if op in BACK and l[0] == "method" and l[2] == "compareTo" and len(l[3]) == 1 and is_dec(low, l[1], env):
        if r[:2] != ("int", 0):
            raise Refused(n, f"{short(n)}: hold compareTo against 0")
        l, r = l[1], l[3][0]
    elif not is_dec(low, l, env) and not is_dec(low, r, env):
        return None
    elif op in ("==", "!=") and low.p.name in ("java", "kotlin"):
        raise Refused(n, f"{short(n)}: 2.0 and 2.00 are not equal here: write a.compareTo(b) {op} 0")
    elif op in BACK and low.p.name == "java":
        raise Refused(n, f"{short(n)}: write a.compareTo(b) {op} 0")
    return arithmetic(low, op, l, r, env, n)


def arithmetic(low, op, l, r, env, n):
    at = low.at(n)
    (a, s), (b, t) = value(low, l, env), value(low, r, env)
    if op == "*":
        return exact(low, T.Op("mul", a, b, at=at), s + t, n)
    if op == "/" and low.p.name == "cobol":                    # it is rounded where it is stored (stored, below)
        return ("ratio", a, s, b, t, calls(low, ("bin", op, l, r, n))), ("float",)
    if op in ("+", "-", *BACK):
        w = max(s, t)
        a, b = raised(low, a, s, w, n), raised(low, b, t, w, n)
        if op in BACK:
            return T.Cmp(a, (BACK[op],), (b,), at=at), ("bool",)
        return exact(low, T.Op("add" if op == "+" else "sub", a, b, at=at), w, n)
    raise Refused(n, f"{short(n)}: {op} rounds a decimal by itself" + (": write a.divide(b, 2, RoundingMode.HALF_UP)" if low.p.name in ("java", "kotlin") else ". Divide whole numbers, such as cents"))


def ratio(low, a, b, how, twice, n):
    """a / b rounded to a whole number. b is above 0, or 0, which is the usual obligation of a division."""
    at = low.at(n)
    if twice:
        raise Refused(n, f"{short(n)}: a call inside: give its result a name first")
    positive = low.between(a)[0] is not None and low.between(a)[0] >= 0
    if not isinstance(b, T.Const) and positive and (low.between(b)[0] or 0) >= 0 and low.between(b)[0] is not None and low.between(a)[1] is not None:
        (_, top), least_ = low.between(a), max(1, low.between(b)[0])      # b is not 0, for that is shown at the division itself
        inner = divided(low, a, b, how, n)
        return refine.Known(inner, "a quotient", (("ge", 0), ("le", (2 * top + least_) // (2 * least_) if how in ("up", "even") else top // least_)), at=at)
    return divided(low, a, b, how, n)


def divided(low, a, b, how, n):
    at = low.at(n)
    c, op, minus = (lambda v: T.Const(v, at=at)), (lambda o, x, y: T.Op(o, x, y, at=at)), (lambda x: T.Un("neg", x, at=at))
    positive = low.between(a)[0] is not None and low.between(a)[0] >= 0
    if not isinstance(b, T.Const) and not (positive and (low.between(b)[0] or 0) >= 0 and low.between(b)[0] is not None):
        raise Refused(n, f"{short(n)}: a division is read where the types say that neither side is below 0")
    signed = lambda f: f(a) if positive else T.Choose(T.Cmp(a, ("ge",), (c(0),), at=at), f(a), minus(f(minus(a))), at=at)
    if how == "floor":
        return op("floordiv", a, b)
    if how == "down":
        return signed(lambda x: op("floordiv", x, b))
    twob = c(2 * b.v) if isinstance(b, T.Const) else op("mul", b, c(2))
    half = lambda x: op("add", op("mul", x, c(2)), b)
    if how == "up":
        return signed(lambda x: op("floordiv", half(x), twob))
    q = op("floordiv", half(a), twob)
    tie = T.Logic("and_value", (T.Cmp(op("floormod", half(a), twob), ("eq",), (c(0),), at=at), T.Cmp(op("floormod", q, c(2)), ("eq",), (c(1),), at=at)), at=at)
    return T.Choose(tie, op("sub", q, c(1)), q, at=at)


def calls(low, e):
    """Is a function of the project called in it? What is known of decimals here changes nothing, and may be asked twice."""
    if not isinstance(e, tuple):
        return False
    if e[:1] == ("method",) and path(e) is None and e[2] in KNOWN or e[:1] == ("call",) and e[1] in ROUNDS.get(low.p.name, ()):
        return any(calls(low, x) for x in e[1:])
    if e[:1] == ("method",) and path(e) in ROUNDS.get(low.p.name, ()):
        return any(calls(low, x) for x in e[3])
    if e[:1] == ("method",) and e[1][0] == "var" and e[2] in KNOWN:
        return any(calls(low, x) for x in e[3])
    if e[:1] in (("bin",), ("un",), ("if",), ("and",), ("or",)):
        return any(calls(low, x) for x in e[1:])
    return low.has_call(e)


KNOWN = {"add", "subtract", "multiply", "plus", "minus", "times", "negate", "min", "max", "setScale", "divide", "compareTo", "round", "floor", "truncate"}


def rounded(low, x, places, how, env, n):
    if places[0] != "int" or not 0 <= places[1] <= MOST:
        raise Refused(n, f"{short(n)}: the number of decimals has to stand there")
    tree, s = value(low, x, env)
    if places[1] >= s:
        return raised(low, tree, s, places[1], n), plain(places[1])
    return ratio(low, tree, T.Const(10 ** (s - places[1]), at=low.at(n)), how, calls(low, x), n), plain(places[1])


def mode(e, n):
    name = path(e)
    if name is None or not re.search(r"(?:RoundingMode|MidpointRounding)\.\w+$", name) or name.split(".")[-1] not in MODES:
        raise Refused(n, f"{short(n)}: this way of rounding")
    return MODES[name.split(".")[-1]]


def method(low, e, env):
    """x.add(y), x.setScale(2, RoundingMode.HALF_UP), x.round(2); None if it is nothing of the kind."""
    _, x, name, args, n = e
    p = low.p.name
    if p not in TYPE or not is_dec(low, x, env) or x[0] == "var" and x[1] in low.sig.records:
        return None
    if name in METHODS.get(p, ()) and len(args) == 1:
        return arithmetic(low, METHODS[p][name], x, args[0], env, n)
    if name == "negate" and not args and p in METHODS:
        tree, s = value(low, x, env)
        return T.Un("neg", tree, at=low.at(n)), plain(s)
    if name in ("min", "max") and len(args) == 1 and p in ("java", "kotlin", "scala"):
        return least(low, name, x, args[0], env, n)
    if name == "setScale" and len(args) == 2 and p in ("java", "kotlin", "scala"):
        return rounded(low, x, args[0], mode(args[1], n), env, n)
    if name == "divide" and len(args) == 3 and p in METHODS and args[1][0] == "int" and 0 <= args[1][1] <= MOST:
        (a, s), (b, t) = value(low, x, env), value(low, args[0], env)
        w = max(0, s - t - args[1][1])
        a, b = raised(low, a, 0, args[1][1] + t - s + w, n), raised(low, b, 0, w, n)
        return ratio(low, a, b, mode(args[2], n), calls(low, x) or calls(low, args[0]), n), plain(args[1][1])
    if name in OWN.get(p, ()) and len(args) == 1:
        return rounded(low, x, args[0], OWN[p][name], env, n)
    if name in ("equals", "Equals"):
        raise Refused(n, f"{short(n)}: 2.0 does not equal 2.00 here: write a.compareTo(b) == 0")
    raise Refused(n, f"{short(n)}: the checker does not know .{name} of a decimal")


def stored(low, it, how, tree, t, n):
    """COBOL: a number on its way into the PICTURE `it`. What has no room behind the point is cut off, or rounded; before it, nothing may be lost."""
    c = lambda v: T.Const(v, at=low.at(n))
    if isinstance(tree, tuple):
        if tree[0] == "quotient":
            _, a, b, _, _, twice = tree
            s = t_ = 0
        else:
            _, a, s, b, t_, twice = tree
        more = it.scale + t_ - s                               # a / 10**s / (b / 10**t_), in units of the PICTURE
        a, b = raised(low, a, 0, max(0, more), n), raised(low, b, 0, max(0, -more), n)
        known = lambda x: low.between(x)[0] is not None and low.between(x)[0] >= 0
        if isinstance(b, T.Const) and b.v > 0 or known(a) and known(b):
            tree = ratio(low, a, b, how, twice, n)
        elif how == "down":
            tree, _ = low.divide("trunc", a, b, ("int", None, True), n, twice)
        else:
            raise Refused(n, f"{short(n)}: ROUNDED is read where neither side of the division can be below 0")
    elif t[0] == "dec" or t[0] in ("int", "must", "lit"):
        s = t[3] if t[0] == "dec" else 0
        tree = raised(low, tree, s, it.scale, n) if s <= it.scale else ratio(low, tree, c(10 ** (s - it.scale)), how, False, n)
    else:
        raise Refused(n, f"{short(n)}: a number is needed")
    lo, hi = low.between(tree)
    kind = it.type()
    if None in (lo, hi) or lo < it.low or hi > it.high:
        same = kind[2] if it.scale else (("ge", it.low), ("le", it.high))
        tree = refine.Meets(tree, it.shown, same, at=low.at(n))
    return tree, kind


def least(low, how, x, y, env, n):
    (a, s), (b, t) = value(low, x, env), value(low, y, env)
    w = max(s, t)
    return T.Prim(how, (raised(low, a, s, w, n), raised(low, b, t, w, n)), at=low.at(n)), plain(w)


def call(low, name, args, env, n):
    p = low.p.name
    if p not in TYPE or not any(is_dec(low, a, env) for a in args):
        return None
    if (how := ROUNDS.get(p, {}).get(name)) and 1 <= len(args) <= 3:
        if len(args) == 1 and p == "python":
            raise Refused(n, f"{short(n)} gives an int: write round(x, 0)")
        if how != "even" and len(args) > 1 and not (p in ("sql", "plpgsql") and name != "floor" and len(args) == 2):
            raise Refused(n, short(n))
        if len(args) == 3:
            how = mode(args[2], n)
        return rounded(low, args[0], args[1] if len(args) > 1 else ("int", 0, n), how, env, n)
    how = low.p.known.get(name)
    if how in ("min", "max") and len(args) == 2:
        return least(low, how, *args, env, n)
    if how == "abs" and len(args) == 1:
        tree, s = value(low, args[0], env)
        return T.Prim("abs", (tree,), at=low.at(n)), plain(s)
    return None if name not in low.p.known else refuse(n)


def refuse(n):
    raise Refused(n, f"{short(n)}: the checker does not know what it does with a decimal")


def store(low, x, tree, t, n):
    """A value for the variable x, with as many decimals as x has at any place. (tree, type)"""
    s = t[3] if t[0] == "dec" else 0
    if s > low.scales.get(x, -1):
        low.scales[x] = s
        raise Again
    return raised(low, tree, s, low.scales[x], n), plain(low.scales[x])


def give(low, tree, t, want, what, n):
    s = t[3] if t[0] == "dec" else 0
    if s > want[3]:
        raise Refused(n, f"{short(n)} has {s} decimals, and {what} has {want[3]}: round it")
    tree = raised(low, tree, s, want[3], n)
    return refine.Meets(tree, want[1], want[2], at=low.at(n)) if want[2] and t[:3] != want[:3] else tree
