"""baby build FILE: the proved functions of a file, in any language, as machine code.

The tree that is compiled is the tree that was proved (lower.py), so what the proof says holds here too: no division by 0, no index outside a
list, no number that leaves its width. None of it is asked again while the program runs. On top of that every number gets its least and its
greatest value (an interval, with loops run until nothing grows), and those decide

    how wide a number is              the narrowest of 32, 64 and 128 bits that holds it, whatever the language would have used
    how a quotient and a rest are made    `a % m` where a < 2m is one subtraction; where nothing is negative, no sign is looked at

The result is C, which the system's own compiler makes into machine code, or Rattle (`--out x.rt`). What cannot be shown to fit 128 bits, and
what has no rule here (texts, records, maps, decimals, lists that grow), is `Cannot`, with its reason: nothing is guessed.

At the border, where code that nobody proved calls in, each function first asks whether its arguments are what its line says, and stops if not.
"""
import itertools
import math
import os
import re
import shutil
import subprocess
import sys
import functools
import tempfile
from dataclasses import fields, is_dataclass, replace
from pathlib import Path

from shared import refine
from shared import tree as T

from . import cores, lower
from .meaning import OPS

INF = 1 << 200
INF_RANGE = (-INF, INF)
TYPES = {"i32": (-2 ** 31, 2 ** 31 - 1), "i64": (-2 ** 63, 2 ** 63 - 1), "u64": (0, 2 ** 64 - 1), "i128": (-2 ** 127, 2 ** 127 - 1)}
LONGEST = lower.LONGEST
C_NAMES = {"i32": "int32_t", "i64": "int64_t", "u64": "uint64_t", "i128": "__int128", "bool": "bool", "i8": "int8_t", "i16": "int16_t", "u8": "uint8_t", "u16": "uint16_t", "u32": "uint32_t"}
UNSIGNED = {"i32": "u32", "i64": "u64", "u64": "u64", "i128": "u128"}
C_NAMES["u128"] = "unsigned __int128"
RATTLE_WORDS = set("as break const continue crate dyn else enum extern false fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait true type unsafe use where while async "
                   "await box final ghost macro override priv try typeof unsized virtual yield result requires ensures main bool i8 i16 i32 i64 i128 u8 u16 u32 u64 u128 usize isize str".split())
COMPARES = {"eq": "==", "ne": "!=", "lt": "<", "le": "<=", "gt": ">", "ge": ">="}
OPPOSITE = {"eq": "ne", "ne": "eq", "lt": "ge", "ge": "lt", "gt": "le", "le": "gt"}
TURNED = {"eq": "eq", "ne": "ne", "lt": "gt", "gt": "lt", "le": "ge", "ge": "le"}


class Cannot(Exception):
    def __init__(self, at, why):
        self.line, self.why = (at[0] if at else 0), why
        super().__init__(why)


# ---------------------------------------------------------------- intervals

def clamp(x):
    return max(-INF, min(INF, x))


def times(a, b):
    return 0 if not a or not b else clamp(a * b)


def quotient(a, b, down):
    """Of two ends; an end without a limit stays one."""
    if abs(a) >= INF:
        return a if b > 0 else -a
    if abs(b) >= INF:
        return -1 if down and a and (a < 0) != (b < 0) else 0
    q = abs(a) // abs(b)
    return a // b if down else q if (a < 0) == (b < 0) else -q


def span(*xs):
    return min(xs), max(xs)


def bits_of(*ends):
    return max(x.bit_length() if x >= 0 else (-x - 1).bit_length() for x in ends)


def ends(op, a, b, c, d):
    """The ends of `x op y` for x in a..b and y in c..d."""
    if op == "add":
        return clamp(a + c), clamp(b + d)
    if op == "sub":
        return clamp(a - d), clamp(b - c)
    if op == "mul":
        return span(times(a, c), times(a, d), times(b, c), times(b, d))
    if op in ("floordiv", "truncdiv"):
        by = [y for y in {c, d, *(y for y in (-1, 1) if c <= y <= d)} if y]      # a divisor of 0 is not there: that is proved
        if not by:
            return 0, 0
        some = [quotient(x, y, op == "floordiv") for x in (a, b, *([0] if a <= 0 <= b else [])) for y in by]
        return span(*some)
    if op == "floormod":
        lo, hi = (min(c, 0) + (c < 0) if c < 0 else 0), (d - 1 if d > 0 else 0)
        if a >= 0 and c > 0:
            return (a, b) if b < c else (0, min(b, hi))
        return lo, hi
    if op == "truncmod":
        most = max(abs(c), abs(d)) - 1
        if a >= 0 and c > 0 and b < c:
            return a, b
        return -min(most, -a) if a < 0 else 0, min(most, b) if b > 0 else 0
    if op == "bitand":
        if a >= 0 or c >= 0:
            return 0, min(b if a >= 0 else INF, d if c >= 0 else INF)
        return -(1 << bits_of(a, c)) if min(a, c) > -INF else -INF, max(b, d)
    if op in ("bitor", "bitxor"):
        if max(map(abs, (a, b, c, d))) >= INF:
            return -INF, INF
        k = bits_of(a, b, c, d)
        return -(1 << k) if min(a, c) < 0 else 0, (1 << k) - 1
    if op == "shl":
        return span(*(times(x, 1 << min(max(y, 0), 200)) for x in (a, b) for y in (c, d)))
    if op == "ashr":
        return span(*(x if abs(x) >= INF else x >> min(max(y, 0), 400) for x in (a, b) for y in (c, d)))
    raise KeyError(op)


def meets(r, conds):
    lo, hi = r
    for op, c in conds:
        if op in ("ge", "gt", "eq"):
            lo = max(lo, c + (op == "gt"))
        if op in ("le", "lt", "eq"):
            hi = min(hi, c - (op == "lt"))
    return lo, hi


def fit(at, *some):
    """The narrowest type that holds all of these."""
    lo, hi = min(r[0] for r in some), max(r[1] for r in some)
    for t, (a, b) in TYPES.items():
        if a <= lo and hi <= b:
            return t
    raise Cannot(at, "a number here may need more than 128 bits: say in the line how large the arguments may be")


def stored(t, at):
    """(the type that the outside sees, its range) of a parameter, an item or a result."""
    if t[0] == "bool":
        return "bool", (0, 1)
    if t[0] not in ("int", "must"):
        raise Cannot(at, f"{ {'text': 'a text', 'dec': 'a decimal', 'opt': 'a value that may be missing', 'map': 'a map', 'record': 'a record', 'any': 'any', 'list': 'a list of lists'}.get(t[0], t[0]) } is not compiled yet")
    bits, signed = t[-2:]
    if bits in (8, 16, 32, 64):
        name, r = f"{'i' if signed else 'u'}{bits}", lower.limits(("int", bits, signed))
    else:                                                      # numbers without a limit, and those that a double or a PICTURE holds
        name, r = "i64", TYPES["i64"] if bits is None or bits > 64 else lower.limits(("int", bits, signed))
    r = meets(r, t[2]) if t[0] == "must" else r
    if r[0] > r[1]:
        raise Cannot(at, "no number at all is of the type in its line")
    return name, r


# ---------------------------------------------------------------- the two languages that are written

class C:
    name, indent, rusty = "c", "    ", False
    true, false = "true", "false"

    def __init__(self):
        self.helpers, self.cores = set(), False                # `cores`: a loop was split over several

    def ident(self, s):
        return s + "_"                                         # no word of C, and no name of its library, ends so

    def type(self, t):
        return C_NAMES[t]

    def literal(self, v, t):
        if t == "i32":
            return str(v) if v >= 0 else f"({v})" if v > -2 ** 31 else "(-2147483647 - 1)"
        if t == "i64" or t == "i128" and TYPES["i64"][0] <= v <= TYPES["i64"][1]:
            s = f"INT64_C({v})" if v >= 0 else f"(-INT64_C({-v}))" if v > -2 ** 63 else "(-INT64_C(9223372036854775807) - 1)"
            return s if t == "i64" else f"((__int128){s})"
        if t == "u64":
            return f"UINT64_C({v})"
        top, low = abs(v) >> 64, abs(v) & 2 ** 64 - 1
        if top >> 62:
            raise Cannot(None, "a number of more than 126 bits stands in the code")
        s = f"(((__int128)UINT64_C({top}) << 64) | UINT64_C({low}))"
        return s if v >= 0 else f"(-{s})"

    def cast(self, code, t):
        return f"(({C_NAMES[t]}){code})"

    def choose(self, c, a, b):
        return f"({c} ? {a} : {b})"

    def shift(self, a, op, n, t):
        return f"(({C_NAMES[t]})(({C_NAMES[UNSIGNED[t]]}){a} << {n}))" if op == "shl" else f"({a} >> {n})"

    def helper(self, name, t):
        self.helpers.add((name, t))
        return f"baby_{name}_{t}"

    def item(self, xs, i):
        return f"{xs}[{i}]"

    def length(self, xs):
        return f"{xs}n"

    def lend(self, xs, changes, owned):
        return f"{xs}, {xs}n"

    def declare(self, x, t, zero):
        return f"{C_NAMES[t]} {x} = {zero};"

    def loop(self, k, end, x, gets, t, a, b, body, pad):
        n = C_NAMES[t]
        return [f"{pad}{{", f"{pad}    const {n} {end} = {b};", f"{pad}    for ({n} {k} = {a}; {k} < {end}; {k}++) {{", f"{pad}        {x} = {gets};", *("    " + s for s in body), f"{pad}    }}", f"{pad}}}"]

    def heads(self, c):
        return f"({c})"

    def stop(self, why):
        return f'baby_stop("{why}");'

    HELPERS = {
        "floordiv": "static inline {t} baby_floordiv_{n}({t} a, {t} b) {{ {t} q = a / b; return a % b != 0 && (a < 0) != (b < 0) ? q - 1 : q; }}",
        "floormod": "static inline {t} baby_floormod_{n}({t} a, {t} b) {{ {t} r = a % b; return r != 0 && (r < 0) != (b < 0) ? r + b : r; }}",
        "once": "static inline {t} baby_once_{n}({t} a, {t} m) {{ return a >= m ? a - m : a; }}  // a % m where a < 2 * m",
        "min": "static inline {t} baby_min_{n}({t} a, {t} b) {{ return a < b ? a : b; }}",
        "max": "static inline {t} baby_max_{n}({t} a, {t} b) {{ return a > b ? a : b; }}",
        "abs": "static inline {t} baby_abs_{n}({t} a) {{ return a < 0 ? -a : a; }}"}

    def helping(self):
        return [self.HELPERS[n].format(t=self.type(t), n=t) for n, t in sorted(self.helpers)] + ([cores.RUNTIME] if self.cores else [])


class Rattle(C):
    name, rusty = "rattle", True

    def ident(self, s):
        return s + "_" if s in RATTLE_WORDS else s

    def type(self, t):
        return t

    def literal(self, v, t):
        return f"{v}{t}" if v >= 0 else f"(-{-v}{t})" if v > TYPES[t][0] else f"(-{-v - 1}{t} - 1)"

    def cast(self, code, t):
        return f"({code} as {t})"

    def choose(self, c, a, b):
        return f"(if {c} {{ {a} }} else {{ {b} }})"

    def shift(self, a, op, n, t):
        return f"({a} {'<<' if op == 'shl' else '>>'} {n})"

    def item(self, xs, i):
        return f"{xs}[{i} as usize]"

    def length(self, xs):
        return f"({xs}.len() as i32)"

    def lend(self, xs, changes, owned):
        return ("&mut *" if changes else "&*") + xs

    def takes(self, x, t, s, changes):
        """A parameter: a list of `s`, or a `t`."""
        return f"{x}: &{'mut ' if changes else ''}[{s}]" if t == "list" else f"{x}: {t}"

    def declare(self, x, t, zero):
        return f"let mut {x}: {t} = {zero};"

    def loop(self, k, end, x, gets, t, a, b, body, pad):
        return [f"{pad}let {end}: {t} = {b};", f"{pad}let mut {k}: {t} = {a};", f"{pad}while {k} < {end} {{", f"{pad}    {x} = {gets};", f"{pad}    {k} = {k} + 1;", *body, f"{pad}}}"]

    def heads(self, c):
        return c

    def stop(self, why):
        return f'panic!("{why}");'

    HELPERS = {
        "floordiv": "fn baby_floordiv_{n}(a: {t}, b: {t}) -> {t} {{ let q: {t} = a / b; if a % b != 0 && (a < 0) != (b < 0) {{ q - 1 }} else {{ q }} }}",
        "floormod": "fn baby_floormod_{n}(a: {t}, b: {t}) -> {t} {{ let r: {t} = a % b; if r != 0 && (r < 0) != (b < 0) {{ r + b }} else {{ r }} }}",
        "once": "fn baby_once_{n}(a: {t}, m: {t}) -> {t} {{ if a >= m {{ a - m }} else {{ a }} }}  // a % m where a < 2 * m",
        "min": "fn baby_min_{n}(a: {t}, b: {t}) -> {t} {{ if a < b {{ a }} else {{ b }} }}",
        "max": "fn baby_max_{n}(a: {t}, b: {t}) -> {t} {{ if a > b {{ a }} else {{ b }} }}",
        "abs": "fn baby_abs_{n}(a: {t}) -> {t} {{ if a < 0 {{ -a }} else {{ a }} }}"}


class Rust(Rattle):
    name = "rust"


class Blood(Rattle):
    """Blood reads nearly the same words, and has no numbers of 128 bits."""
    name = "blood"

    def ident(self, s):
        return s + "_"

    def type(self, t):
        if t in ("i128", "u128"):
            raise Cannot(None, "Blood has no number of 128 bits, which this needs")
        return t

    def literal(self, v, t):
        return super().literal(v, self.type(t)).replace(f"{t} - 1)", f"{t} - 1{t})")

    def cast(self, code, t):
        return f"({code}).to_{self.type(t)}()"

    def shift(self, a, op, n, t):
        return f"({a} {'<<' if op == 'shl' else '>>'} {n if t == 'i32' else self.cast(n, t)})"      # the count comes as i32, and both sides are of one type

    def helper(self, name, t):
        return super().helper(name, self.type(t))

    def item(self, xs, i):
        return f"{xs}[({i}).to_u64()]"

    def length(self, xs):
        return f"({xs}.len()).to_i32()"

    def lend(self, xs, changes, owned):
        return ("mut " if changes else "") + xs

    def takes(self, x, t, s, changes):
        return f"{'mut ' if changes else ''}{x}: [{s}]" if t == "list" else f"{x}: {self.type(t)}"

    def declare(self, x, t, zero):
        return f"let {x}: {self.type(t)} = {zero};"

    def loop(self, *some):
        return [x.replace("let mut ", "let ", 1) for x in super().loop(*some)]

    def stop(self, why):
        return "assert false;"


WRITERS = {"c": C, "gcc": C, "clang": C, "rust": Rust, "blood": Blood, "rattle": Rattle}


# ---------------------------------------------------------------- one function

class V:
    """A value: how it is written, its type, and its least and greatest. `v` where it is one number that is known."""

    def __init__(self, code, t, r=(0, 1), literal=False):
        self.code, self.t, self.r, self.literal = code, t, r, literal


def bare(e):
    """What stands inside the marks that only the checker needs."""
    while isinstance(e, (refine.Known, T.Typed)):
        e = e.e
    return e


def inside(small, large):
    return large[0] <= small[0] and small[1] <= large[1]


class Function:
    """One function of the tree. Read twice: first for the range of every variable, then written with the types that hold them."""

    def __init__(self, program, unit, sig, style="plain", tree=None):
        self.program, self.w, self.unit, self.sig, self.tree = program, program.w, unit, sig, tree or unit.tree
        self.cores, self.splits, self.inside = program.cores and self.w.name == "c", [], False      # `inside`: of a loop that is split
        if self.cores:
            self.tree = replace(self.tree, body=cores.spelled(self.tree.body))
        self.wide, self.style = "wide" in style, style
        at = self.at = (unit.line, 0)
        self.names, self.taken, self.vars, self.made = {}, set(), {}, 0
        self.marks = set()                                     # the numbers that something is compared with: a loop often ends there
        self.named = {n.v + k for n in T.walk(self.tree.body) if isinstance(n, T.Const) and type(n.v) is int and abs(n.v) < 2 ** 63 for k in (-1, 0, 1)}      # and those that the code says
        self.items, self.changed = {}, set()
        env = {}
        self.params = []                                       # (name, type of the line, the type outside, its range)
        for q, t in sig.params:
            many = t[0] == "list"
            s, r = stored(t[1] if many else t, at)
            self.params.append((q, t, s, r))
            if many:
                self.items[q] = s, r
                env[q] = "list"
            else:
                env[q] = "bool" if s == "bool" else r
        self.first = env
        self.assigned = {t.id for n in T.walk(self.tree.body) if isinstance(n, (T.Assign, T.Aug, T.For)) for t in ([*n.targets] if isinstance(n, T.Assign) else [n.target]) if isinstance(t, T.Name)}
        for n in T.walk(self.tree.body):
            for x in [*n.targets] if isinstance(n, T.Assign) else [n.target] if isinstance(n, T.Aug) else ():
                if isinstance(x, T.Item) and isinstance(bare(x.seq), T.Name):
                    self.changed.add(bare(x.seq).id)
        for n in T.walk(self.tree.body):                       # a list that a function below changes is changed here
            if isinstance(n, T.Call):
                for (q, t), a in zip(program.sig(n).params, n.reads):
                    if t[0] == "list" and isinstance(bare(a), T.Name) and q in program.changes(n.fn):
                        self.changed.add(bare(a).id)
        self.returns, self.out_type = None, None
        if sig.result != lower.NONE:
            self.out_type, self.out = stored(sig.result, at)

    # ---- names
    def name(self, x):
        if x not in self.names:
            plain, k = re.sub(r"\W", "_", x), 1
            while (s := self.w.ident(plain if k == 1 else f"{plain}_{k}")) in self.taken:
                k += 1
            self.taken.add(s)
            self.names[x] = s
        return self.names[x]

    def new(self, stem):
        self.made += 1
        return self.name(f"{stem} {self.made}")

    def kind(self, x):
        """The type that a variable has all through the function."""
        if x in self.kept:
            return self.kept[x]
        r = self.vars.get(x)
        return "bool" if r == "bool" else fit(self.at, r) if r else "i32"

    # ---- values
    def number(self, v):
        return V(None, None, (v, v), True)

    def to(self, v, t):
        if v.literal:
            return self.w.literal(v.r[0], t)
        return v.code if v.t == t else self.w.cast(v.code, t)

    def of(self, code, t, r, at):
        """A value of the narrowest type for its range; what is one number is written as that number."""
        r = (max(r[0], TYPES[t][0]), min(r[1], TYPES[t][1])) if t in TYPES else r
        return V(code, t, r)

    def ex(self, e, env):
        at = getattr(e, "at", self.at)
        if isinstance(e, refine.Known):
            v = self.ex(e.e, env)
            return V(v.code, v.t, meets(v.r, e.conds), v.literal) if v.t != "bool" else v
        if isinstance(e, T.Typed):
            return self.ex(e.e, env)
        if isinstance(e, refine.Meets):                        # proved
            v = self.ex(e.e, env)
            return V(v.code, v.t, meets(v.r, e.conds), v.literal)
        if isinstance(e, T.Fits):                              # proved
            v = self.ex(e.e, env)
            lo, hi = lower.limits(("int", e.bits, e.signed))
            return V(v.code, v.t, (max(v.r[0], lo), min(v.r[1], hi)), v.literal)
        if isinstance(e, T.Const):
            if type(e.v) is bool:
                return V(self.w.true if e.v else self.w.false, "bool")
            if type(e.v) is int:
                return self.number(e.v)
            raise Cannot(at, "a text is not compiled yet" if type(e.v) is str else "a value that may be missing is not compiled yet")
        if isinstance(e, T.Name):
            r = env.get(e.id)
            if r is None or r == "list":
                raise Cannot(at, f"{e.id} is used in a way that is not compiled yet")
            if r == "bool":
                return V(self.name(e.id), "bool")
            t = self.kind(e.id) if self.writing else "i32"
            return V(self.name(e.id), t, r)
        if isinstance(e, T.Op):
            return self.op(e, env, at)
        if isinstance(e, T.Un) and e.op in ("neg", "pos", "inv"):
            if e.op == "neg":
                return self.op(T.Op("sub", T.Const(0, at=at), e.e, at=at), env, at)
            return self.ex(e.e, env) if e.op == "pos" else self.op(T.Op("sub", T.Const(-1, at=at), e.e, at=at), env, at)
        if isinstance(e, T.Wrap):
            return self.wrap(e, env, at)
        if isinstance(e, T.Choose):
            return self.choose(e, env, at)
        if isinstance(e, T.Item):
            xs = bare(e.seq)
            if not isinstance(xs, T.Name) or env.get(xs.id) != "list":
                raise Cannot(at, "an item of something that is no list of the parameters")
            i = self.ex(e.i, env)
            if isinstance(k := bare(e.i), T.Name) and type(env.get(k.id)) is tuple:      # it is there, which is proved: so much is known of it from here on
                env[k.id] = max(env[k.id][0], 0), min(env[k.id][1], LONGEST - 1)
            t, r = self.items[xs.id]
            code = self.w.item(self.name(xs.id), self.to(i, self.fit(at, (max(i.r[0], 0), min(i.r[1], LONGEST)), i.r)))
            if t == "bool":
                return V(code, "bool")
            wide = fit(at, r) if t not in TYPES else t
            return V(code if wide == t else self.w.cast(code, wide), wide, r)
        if isinstance(e, T.Prim):
            return self.prim(e, env, at)
        if isinstance(e, T.Call):
            return self.call(e, env, at)
        if isinstance(e, (T.Cmp, T.Logic)) or isinstance(e, T.Un) and e.op == "not":
            return V(self.cond(e, env)[0], "bool")
        raise Cannot(at, {"Make": "a list or text that is made here is not compiled yet", "Cut": "a part of a list is not compiled yet", "Reslice": "a part of a list is not compiled yet"}.get(type(e).__name__, f"{type(e).__name__} is not compiled yet"))

    def fit(self, at, *some):
        """While the ranges are still being looked for, one may be without end for a moment."""
        return fit(at, *some) if self.writing else "i32"

    def roomy(self, at, *some):
        """The type to reckon and to keep in: the narrowest, or no less than 64 bits."""
        return self.fit(at, *some, *([WIDE] if self.wide and min(r[0] for r in some) >= -2 ** 63 and max(r[1] for r in some) < 2 ** 63 else []))

    def op(self, e, env, at):
        a, b = self.ex(e.l, env), self.ex(e.r, env)
        if "bool" in (a.t, b.t) or e.op in ("truediv", "pow", "matmul"):
            raise Cannot(at, f"the operator {e.op} is not compiled here")
        if a.literal and b.literal and (e.op not in T.DIVISIONS or b.r[0]) and (e.op not in T.SHIFTS or 0 <= b.r[0] < 128):
            return self.number(OPS[e.op](a.r[0], b.r[0]))
        r = ends(e.op, *a.r, *b.r)
        t = self.fit(at, a.r, b.r, r) if e.op in T.DIVISIONS else self.roomy(at, a.r, b.r, r)
        if e.op in ("add", "sub", "mul", "bitand", "bitor", "bitxor"):
            sign = {"add": "+", "sub": "-", "mul": "*", "bitand": "&", "bitor": "|", "bitxor": "^"}[e.op]
            return V(f"({self.to(a, t)} {sign} {self.to(b, t)})", t, r)
        if e.op in ("shl", "ashr"):
            if self.writing and b.r[1] > 127:
                raise Cannot(at, "a shift by more than the number has bits")
            t = self.fit(at, a.r, r, (-(1 << min(b.r[1], 126)), 0))      # the count is less than the width
            return V(self.w.shift(self.to(a, t), e.op, self.to(b, "i32"), t), t, r)
        return self.divide(e.op, a, b, r, t, at)

    def divide(self, op, a, b, r, t, at):
        quotient_, (lo, hi), (c, d) = op.endswith("div"), a.r, b.r
        if lo >= 0 and c > 0:                                  # nothing is negative: all languages mean the same
            if hi < c:
                return self.number(0) if quotient_ else a
            if hi < 2 * c:
                if quotient_:
                    return V(self.w.choose(f"({self.to(a, t)} >= {self.to(b, t)})", self.w.literal(1, "i32"), self.w.literal(0, "i32")), "i32", (0, 1))
                return V(f"{self.w.helper('once', t)}({self.to(a, t)}, {self.to(b, t)})", t, r)
            u = UNSIGNED[t]
            sign = "/" if quotient_ else "%"
            x, y = (self.w.cast(self.to(v, t), u) if u != t else self.to(v, t) for v in (a, b))
            return V(f"({x} {sign} {y})" if u == t else self.w.cast(f"({x} {sign} {y})", t), t, r)
        if self.writing and lo == TYPES[t][0] and c <= -1 <= d and t != "u64":      # the least number by -1
            t = fit(at, (lo - 1, hi), b.r)
        if op.startswith("trunc"):
            return V(f"({self.to(a, t)} {'/' if quotient_ else '%'} {self.to(b, t)})", t, r)
        return V(f"{self.w.helper(op, t)}({self.to(a, t)}, {self.to(b, t)})", t, r)

    def wrap(self, e, env, at):
        v = self.ex(e.e, env)
        lo, hi = lower.limits(("int", e.bits, e.signed))
        if v.t == "bool":
            raise Cannot(at, "a truth value used as a number")
        if v.literal:
            x = (v.r[0] - lo) % (hi - lo + 1) + lo
            return self.number(x)
        if lo <= v.r[0] and v.r[1] <= hi:
            return v
        t = fit(at, (lo, hi))
        down = f"{'i' if e.signed else 'u'}{e.bits}"
        code = self.w.cast(self.w.cast(v.code, f"u{e.bits}"), down) if e.signed else self.w.cast(v.code, down)      # what is cut off is the same in both
        return V(code if down == t else self.w.cast(code, t), t, (lo, hi))

    def choose(self, e, env, at):
        code, yes, no = self.cond(e.c, env)
        if yes is None or no is None:                          # only one of them can be
            if yes is None and no is None:
                raise Cannot(at, "this is never reached")
            return self.ex(e.a, yes) if no is None else self.ex(e.b, no)
        a, b = self.ex(e.a, yes), self.ex(e.b, no)
        if "bool" in (a.t, b.t):
            if a.t != b.t:
                raise Cannot(at, "one of two kinds of value")
            return V(self.w.choose(code, a.code, b.code), "bool")
        r = min(a.r[0], b.r[0]), max(a.r[1], b.r[1])
        t = self.fit(at, r, *(x.r for x in (a, b)))
        return V(self.w.choose(code, self.to(a, t), self.to(b, t)), t, r)

    def prim(self, e, env, at):
        if e.op == "truth" and len(e.args) == 1:
            v = self.ex(e.args[0], env)
            return v if v.t == "bool" else V(f"({self.to(v, v.t or 'i32')} != 0)", "bool")
        if e.op == "len" and isinstance(xs := bare(e.args[0]), T.Name) and env.get(xs.id) == "list":
            return V(self.w.length(self.name(xs.id)), "i32", (0, LONGEST))      # taken for granted: lang/README.md
        if e.op == "abs":
            v = self.ex(e.args[0], env)
            lo, hi = v.r
            if lo >= 0:
                return v
            r = (0 if hi >= 0 else -hi), max(-lo, hi)
            t = self.fit(at, v.r, r, (-r[1], r[1]))
            return V(f"{self.w.helper('abs', t)}({self.to(v, t)})", t, r)
        if e.op in ("min", "max") and len(e.args) > 1:
            f, got = {"min": min, "max": max}[e.op], self.ex(e.args[0], env)
            for x in e.args[1:]:
                v = self.ex(x, env)
                r = f(got.r[0], v.r[0]), f(got.r[1], v.r[1])
                t = self.fit(at, got.r, v.r)
                got = V(f"{self.w.helper(e.op, t)}({self.to(got, t)}, {self.to(v, t)})", t, r)
            return got
        raise Cannot(at, f"{e.op} is not compiled here")

    def call(self, e, env, at, alone=False):
        g = self.program.compiled(e)
        if self.program.changes(e.fn) and not alone:
            raise Cannot(at, f"{self.program.shown(e.fn)} changes a list, and is called inside an expression: give what it returns a line of its own")
        args = []
        for (q, t, s, r), a in zip(g.params, e.reads):
            if t[0] == "list":
                xs = bare(a)
                if not isinstance(xs, T.Name) or env.get(xs.id) != "list":
                    raise Cannot(at, "a list that is made here and handed on is not compiled yet")
                if self.items[xs.id][0] != s:
                    raise Cannot(at, f"the items of {xs.id} are kept in another width than {q} has")
                args.append(self.w.lend(self.name(xs.id), q in self.program.changes(e.fn), xs.id in self.changed))
                continue
            v = self.ex(a, env)
            if s == "bool":
                args.append(v.code)
                continue
            if self.writing and not inside(v.r, r):
                raise Cannot(at, f"{q} of {self.program.shown(e.fn)} may be more than 64 bits hold: say in its line how large it may be")
            args.append(self.to(v, fit(at, r)))
        code = f"{self.program.internal(e.fn)}({', '.join(args)})"
        if g.out_type is None:
            return V(code, None)
        if g.out_type == "bool":
            return V(code, "bool")
        return V(code, fit(at, g.out), self.program.result(e.fn))

    # ---- conditions: (code, what holds if it does, what holds if not); None where that cannot be
    def cond(self, e, env):
        at = getattr(e, "at", self.at)
        inner = bare(e)
        if isinstance(inner, T.Prim) and inner.op == "truth":
            inner = bare(inner.args[0]) if self.is_bool(bare(inner.args[0]), env) else inner
        if isinstance(inner, T.Un) and inner.op == "not":
            code, yes, no = self.cond(inner.e, env)
            return f"(!{code})", no, yes
        if isinstance(inner, T.Logic):
            both = inner.op == "and_value"
            code, yes, no = self.cond(inner.items[0], env)
            for x in inner.items[1:]:
                start = yes if both else no
                if start is None:                              # the first ones decide
                    break
                more, y, n = self.cond(x, start)
                code = f"({code} {'&&' if both else '||'} {more})"
                yes, no = (y, join(no, n)) if both else (join(yes, y), n)
            return code, yes, no
        if isinstance(inner, T.Cmp):
            code, yes, no, left = None, env, None, inner.first
            for op, right in zip(inner.ops, inner.rest):
                more, y, n = self.compare(op, left, right, yes, at)
                code = more if code is None else f"({code} && {more})"
                yes, no, left = y, join(no, n), right
                if yes is None:
                    break
            return code, yes, no
        if isinstance(inner, T.Const) and type(inner.v) is bool:
            return (self.w.true, env, None) if inner.v else (self.w.false, None, env)
        v = self.ex(inner, env)
        if v.t != "bool":
            raise Cannot(at, "a number used as a condition")
        return v.code, env, dict(env)

    def is_bool(self, e, env):
        return isinstance(e, (T.Cmp, T.Logic)) or isinstance(e, T.Un) and e.op == "not" or isinstance(e, T.Const) and type(e.v) is bool

    def compare(self, op, l, r, env, at):
        if op not in COMPARES:
            raise Cannot(at, "this comparison is not compiled yet")
        a, b = self.ex(l, env), self.ex(r, env)
        if "bool" in (a.t, b.t):
            if a.t != b.t:
                raise Cannot(at, "a truth value against a number")
            return f"({a.code} {COMPARES[op]} {b.code})", env, dict(env)
        t = self.roomy(at, a.r, b.r)
        code = f"({self.to(a, t)} {COMPARES[op]} {self.to(b, t)})"
        yes, no = self.suppose(op, l, r, a, b, env), self.suppose(OPPOSITE[op], l, r, a, b, env)
        return (self.w.true if no is None else self.w.false if yes is None else code), yes, no

    def suppose(self, op, l, r, a, b, env):
        """What holds of both sides where `l op r` does; None where it cannot."""
        x, y = narrowed(op, a.r, b.r), narrowed(TURNED[op], b.r, a.r)
        if not self.writing:
            self.marks |= {m + k for m in (*a.r, *b.r) if abs(m) < 2 ** 63 for k in (-1, 0, 1)}
        if x is None or y is None:
            return None
        env = dict(env)
        for e, got in ((l, x), (r, y)):
            e = bare(e)
            if isinstance(e, T.Name) and type(env.get(e.id)) is tuple:
                old = env[e.id]
                env[e.id] = max(old[0], got[0]), min(old[1], got[1])
        return env

    def held(self, v, t, s, r, at, what):
        """A value where one of type t is kept: that it fits is proved, but for a language whose numbers have no end."""
        if self.writing and t[-2] is None and not inside(v.r, TYPES["i64"]):
            raise Cannot(at, f"{what} may need more than 64 bits: say in the line how large the arguments may be")
        return V(v.code, v.t, (max(v.r[0], r[0]), min(v.r[1], r[1])), v.literal)

    # ---- statements. `walk` gives what holds afterwards, None where nobody comes
    def walk(self, body, env, out, pad):
        for k, s in enumerate(body):
            if env is None:
                return None
            for later in body[k + 1:] if isinstance(s, (T.While, T.For)) else ():
                if not isinstance(later, After):
                    break
                self.before[id(later)] = env.get(later.targets[0].id)      # what it was when the loop began
            env = self.stmt(s, env, out, pad)
        return env

    def put(self, x, v, env):
        r = "bool" if v.t == "bool" else v.r
        old = self.vars.get(x)
        if "bool" in (old, r) and old not in (None, r):
            raise Cannot(self.at, f"{x} is a number and a truth value")
        self.vars[x] = r if old is None or r == "bool" else (min(old[0], r[0]), max(old[1], r[1]))
        return {**env, x: r}

    def stmt(self, s, env, out, pad):
        at = s.at
        if isinstance(s, T.Aug):
            s = T.Assign((s.target,), T.Op(s.op, s.target, s.e, at=at), at=at)
        if isinstance(s, After):                               # what this stands for is only right for a sum of what is not negative
            x, m = s.targets[0].id, s.e.r.v if isinstance(s.e.r, T.Const) else bare(s.e.r).v
            if self.writing and (type(env.get(x)) is not tuple or env[x][0] < 0 or env[x][1] >= 2 ** 63 or not inside(self.before.get(id(s)) or INF_RANGE, (0, m - 1))):
                raise Cannot(at, "the remainder cannot wait until after the loop")
        if isinstance(s, T.Assign):
            if len(s.targets) != 1:
                raise Cannot(at, "a store into several places")
            v = self.call(s.e, env, at, True) if isinstance(s.e, T.Call) else self.ex(s.e, env)
            x = s.targets[0]
            if isinstance(x, T.Name):
                self.steps[id(s)] = by = self.grows(s, env)
                if self.cores and (more := cores.added(s)):
                    self.adds[id(s)] = self.ex(more[2], dict(env)).r
                if self.writing and isinstance(s, Sum) and (not by or by[1] or by[0][0] < 0 or s.most is not None and by[0][1] > s.most):
                    raise Cannot(at, "the remainder cannot wait until after the loop")
                env = self.put(x.id, v, env)
                out.append(f"{pad}{self.name(x.id)} = {v.code if v.t == 'bool' else self.to(v, self.kind(x.id) if self.writing else 'i32')};")
                return env
            xs = bare(x.seq) if isinstance(x, T.Item) else None
            if not isinstance(xs, T.Name) or env.get(xs.id) != "list":
                raise Cannot(at, "a store into something that is no list of the parameters")
            i, (t, r) = self.ex(x.i, env), self.items[xs.id]
            v = v if t == "bool" else self.held(v, dict(self.sig.params)[xs.id][1], t, r, at, f"an item of {xs.id}")
            out.append(f"{pad}{self.w.item(self.name(xs.id), self.to(i, self.fit(at, i.r)))} = {v.code if t == 'bool' else self.to(v, t)};")
            return env
        if isinstance(s, T.Do):
            if isinstance(s.e, refine.Never):
                out.append(f"{pad}{self.w.stop('a place that was proved to be out of reach')}")
                return None
            if not isinstance(s.e, T.Call):
                raise Cannot(at, "a list that grows is not compiled yet" if isinstance(s.e, T.Method) else "this statement is not compiled yet")
            v = self.call(s.e, env, at, True)
            out.append(f"{pad}{v.code};" if v.t is None or not self.w.rusty else f"{pad}let _ = {v.code};")
            return env
        if isinstance(s, T.If):
            code, yes, no = self.cond(s.c, env)
            if yes is None or no is None:
                return self.walk(s.then, yes, out, pad) if no is None else self.walk(s.orelse, no, out, pad)
            a, b = [], []
            ea, eb = self.walk(s.then, yes, a, pad + "    "), self.walk(s.orelse, no, b, pad + "    ")
            out += [f"{pad}if {self.w.heads(code)} {{", *a, *([f"{pad}}} else {{", *b] if b else []), f"{pad}}}"]
            return join(ea, eb)
        if isinstance(s, T.While):
            return self.while_(s, env, out, pad)
        if isinstance(s, T.For):
            return self.for_(s, env, out, pad)
        if isinstance(s, T.Return):
            if self.out_type is None:
                out.append(f"{pad}return;")
                return None
            v = self.call(s.e, env, at, True) if isinstance(s.e, T.Call) else self.ex(s.e, env)
            if self.out_type == "bool":
                if v.t != "bool":
                    raise Cannot(at, "a number where a truth value is given back")
                out.append(f"{pad}return {v.code};")
                return None
            v = self.held(v, self.sig.result, self.out_type, self.out, at, "the result")
            self.returns = v.r if self.returns is None else (min(self.returns[0], v.r[0]), max(self.returns[1], v.r[1]))
            out.append(f"{pad}return {self.to(v, fit(at, self.out))};")
            return None
        if isinstance(s, T.Break):
            self.loops[-1][0].append(env)
            out.append(f"{pad}break;")
            return None
        if isinstance(s, T.Continue):
            self.loops[-1][1].append(env)
            out.append(f"{pad}continue;")
            return None
        if isinstance(s, T.Raise):
            raise Cannot(at, "an error that is thrown is not compiled yet")
        raise Cannot(at, "try and catch are not compiled yet" if isinstance(s, T.Try) else f"{type(s).__name__} is not compiled yet")

    # ---- loops: the ranges at the head, first widened until nothing grows, then drawn in as far as they still hold
    def turn(self, once, head):
        """One time through the loop from `head`: (what comes back to the head, what leaves by a break)."""
        self.loops.append(([], []))
        after = once(head)
        breaks, again = self.loops.pop()
        for x in again:
            after = join(after, x)
        out = None
        for x in breaks:
            out = join(out, x)
        return after, out

    def head(self, once, env):
        at, marks = env, ()
        for k in range(60):
            back, _ = self.turn(once, at)
            marks = marks or sorted(self.marks | self.named)   # of the first turn: later ones move with the ranges that are looked for
            new = join(at, limit(back, at))
            if new == at:
                break
            at = widen(at, new, marks if k < 30 else ()) if k > 1 else new
        else:
            raise Cannot(self.at, "a loop whose numbers were not understood")
        for _ in range(4):
            back, _ = self.turn(once, at)
            less = join(env, limit(back, env))
            if less == at or not all(within(less[x], at[x]) for x in less):
                break
            back, _ = self.turn(once, less)                    # does it hold for itself?
            if not all(within(v, less[x]) for x, v in join(env, limit(back, env)).items()):
                break
            at = less
        return at

    def grows(self, s, env):
        """By how much `x = x + e` moves x, and whether it goes round a width; None for any other store."""
        x, e, wraps = s.targets[0].id, s.e, None
        while isinstance(e, (T.Fits, T.Wrap, refine.Known, refine.Meets, T.Typed)):
            if isinstance(e, T.Wrap):
                wraps = lower.limits(("int", e.bits, e.signed))
            e = e.e
        by = self.moved(e, x, env)
        return by and (by, wraps)

    def moved(self, e, x, env):
        """The ends of `e - x` where e is x and something added to it, whichever way it takes; or None."""
        e = bare(e)
        if isinstance(e, T.Name) and e.id == x:
            return 0, 0
        if isinstance(e, T.Choose):
            a, b = self.moved(e.a, x, env), self.moved(e.b, x, env)
            return a and b and (min(a[0], b[0]), max(a[1], b[1]))
        while isinstance(e, T.Fits):                           # proved, so it changes nothing
            e = bare(e.e)
        if not isinstance(e, T.Op) or e.op not in ("add", "sub"):
            return None
        has = lambda y: any(isinstance(n, T.Name) and n.id == x for n in T.walk(y))
        l, r = (e.r, e.l) if e.op == "add" and has(e.r) else (e.l, e.r)
        if has(r) or (by := self.moved(l, x, env)) is None:
            return None
        lo, hi = self.ex(r, dict(env)).r
        return (clamp(by[0] + lo), clamp(by[1] + hi)) if e.op == "add" else (clamp(by[0] - hi), clamp(by[1] - lo))

    def added_up(self, body, env, at, turns):
        """A sum over so many turns is at most so many times what one turn adds, whatever the widening made of it."""
        if turns is None or turns >= INF:
            return at
        nested = {id(n) for s in T.walk(body) if isinstance(s, (T.While, T.For)) for n in T.walk(s.body)}
        stores = {}
        for n in T.walk(body):
            for x in [*n.targets] if isinstance(n, T.Assign) else [n.target] if isinstance(n, (T.Aug, T.For)) else ():
                if isinstance(x, T.Name):
                    stores.setdefault(x.id, []).append(n)
        out = dict(at)
        for x, some in stores.items():
            if type(at.get(x)) is not tuple or any(isinstance(n, T.For) or id(n) in nested for n in some):
                continue
            by = [self.steps.get(id(n)) if isinstance(n, T.Assign) else None for n in some]
            if None in by:
                continue
            lo = clamp(env[x][0] + turns * sum(min(0, r[0]) for r, _ in by))
            hi = clamp(env[x][1] + turns * sum(max(0, r[1]) for r, _ in by))
            if any(w and not inside((lo, hi), w) for _, w in by):
                continue
            out[x] = max(at[x][0], lo), min(at[x][1], hi)
        return out

    def turns_of(self, body, at):
        """How often a while can run at most: some number goes one way by at least 1 in every turn, and has two ends."""
        if any(isinstance(n, T.Continue) for n in T.walk(body)):
            return None
        some = []
        for s in body:
            if isinstance(s, T.Assign) and isinstance(s.targets[0], T.Name) and (got := self.steps.get(id(s))) and not got[1]:
                x, (lo, hi) = s.targets[0].id, got[0]
                if (lo >= 1 or hi <= -1) and type(at.get(x)) is tuple and sum(isinstance(n, (T.Assign, T.Aug)) and any(isinstance(t, T.Name) and t.id == x for t in ([*n.targets] if isinstance(n, T.Assign) else [n.target]))
                                                                              or isinstance(n, T.For) and n.target.id == x for n in T.walk(body)) == 1:
                    some.append((at[x][1] - at[x][0]) // (lo if lo >= 1 else -hi) + 1)
        return min(some, default=None)

    def while_(self, s, env, out, pad):
        if s.orelse:
            raise Cannot(s.at, "a loop with an else")

        def once(head, into=None):
            _, yes, _ = self.cond(s.c, dict(head))
            return self.walk(s.body, yes, [] if into is None else into, pad + "    ")
        here, self.writing = self.writing, False
        kept, self.vars = self.vars, dict(self.vars)
        at = self.head(once, env)
        self.turn(once, at)                                    # the steps as they are from this head
        turns = self.turns_of(s.body, at)
        at = self.added_up(s.body, env, at, turns)
        self.vars, self.writing = kept, here
        code, yes, no = self.cond(s.c, dict(at))
        split = self.counted(s, env, at) if yes is not None and no is not None else None
        inner, was = [], self.inside
        self.inside = was or split is not None
        _, broke = self.turn(lambda h: once(h, inner), at)
        self.inside = was
        if split:
            out += cores.write(self, split[0], s, inner, pad, *split[1:])
            return no
        if yes is None:
            return no
        forever = no is None
        out += [f"{pad}while {self.w.heads(self.w.true if forever else code)} {{", *inner, f"{pad}}}"]
        return join(no, broke)

    def counted(self, s, env, at):
        """(how it is split, where it counts from, to, by how much, what counts), if `while i <= e: ...; i = i + c` can be split over several cores."""
        if not self.cores or not self.writing or self.inside or (c := cores.until(s.c)) is None:
            return None
        i, op, end = c
        k = next((k for k, x in enumerate(s.body) if isinstance(x, T.Assign) and isinstance(x.targets[0], T.Name) and x.targets[0].id == i.id), None)
        if k is None or cores.named(s.body[k + 1:], i.id):     # it steps once in each turn, and nobody asks for it after that
            return None
        step = s.body[k]
        by = self.steps.get(id(step))
        if by is None or by[0][0] != by[0][1] or not 1 <= by[0][0] < 2 ** 31 or type(at.get(i.id)) is not tuple or any(isinstance(n, T.Call) for n in T.walk(end)):
            return None
        inside_ = {t.id for n in T.walk(s.body) if isinstance(n, (T.Assign, T.For)) for t in ([*n.targets] if isinstance(n, T.Assign) else [n.target]) if isinstance(t, T.Name)}
        if any(isinstance(n, T.Name) and n.id in inside_ for n in T.walk(end)):
            return None
        to = self.ex(end, dict(env))
        if not inside(to.r, (-cores.FAR, cores.FAR)) or not inside(env[i.id], (-cores.FAR, cores.FAR)) or by[1] and to.r[1] + by[0][1] > by[1][1]:
            return None
        got = cores.plan(self, s, env, at, max(0, (to.r[1] - env[i.id][0]) // by[0][0] + 1), i.id, step)
        return got and (got, f"(int64_t){self.name(i.id)}", f"(int64_t)({self.to(to, 'i64')}){' - 1' if op == 'lt' else ''}", by[0][0], i.id)

    def for_(self, s, env, out, pad):
        q = s.seq
        if s.orelse or not isinstance(s.target, T.Name) or not isinstance(q, T.Prim) or q.op != "range" or len(q.args) != 2:
            raise Cannot(s.at, "a loop over something else than numbers or a list of the parameters")
        x, a, b = s.target.id, self.ex(q.args[0], env), self.ex(q.args[1], env)
        if a.r[0] >= b.r[1]:                                   # no turn at all
            return env
        runs = a.r[0], b.r[1] - 1

        def once(head, into=None):
            return self.walk(s.body, self.put(x, V(None, None, runs), head), [] if into is None else into, pad + "    ")
        here, self.writing = self.writing, False
        kept, self.vars = self.vars, dict(self.vars)
        at = self.head(once, env)
        self.turn(once, at)
        at = self.added_up(s.body, env, at, b.r[1] - a.r[0] if b.r[1] < INF and a.r[0] > -INF else None)
        self.vars, self.writing = kept, here
        inner, t = [], self.fit(s.at, a.r, b.r)
        k, end = self.new("i"), self.new("end")
        far = -cores.FAR, cores.FAR
        split = cores.plan(self, s, env, at, b.r[1] - a.r[0], x) if self.cores and self.writing and not self.inside and inside(a.r, far) and inside(b.r, far) else None
        was, self.inside = self.inside, self.inside or split is not None
        _, broke = self.turn(lambda h: once(h, inner), at)
        self.inside = was
        t = fit(s.at, a.r, b.r, runs) if self.writing else t
        want = self.kind(x) if self.writing else t
        if split:
            out += cores.write(self, split, s, inner, pad, f"(int64_t){self.to(a, t)}", f"(int64_t){self.to(b, t)} - 1", 1, x, (t, k, k if want == t else self.w.cast(k, want)))
            return join(at, broke)
        out += self.w.loop(k, end, self.name(x), k if want == t else self.w.cast(k, want), t, self.to(a, t), self.to(b, t), inner, pad)
        return join(at, broke)

    # ---- all of it
    def compile(self):
        self.kept, self.steps, self.loops, self.before, self.adds, self.splits = {}, {}, [], {}, {}, []
        for q, t, s, r in self.params:
            if t[0] != "list":
                self.vars[q] = "bool" if s == "bool" else r
        self.writing = False
        if self.walk(self.tree.body, dict(self.first), [], "    ") is not None and self.out_type is not None:
            raise Cannot(self.at, "it may end without a result")
        outside = {q for q, *_ in self.params}                 # these come in as they are, and stay so if nothing is stored in them
        for x, r in self.vars.items():
            self.kept[x] = "bool" if r == "bool" else fit(self.at, r, *([WIDE] if self.wide and inside(r, TYPES["i64"]) and (x in self.assigned or x not in outside) else [])) if inside(r, TYPES["i128"]) else None
            if self.kept[x] is None:
                raise Cannot(self.at, f"nothing says how large {x} can grow, and a number here has at most 128 bits: say in the line how large the arguments may be")
        self.writing, self.returns, self.made = True, None, 0
        self.names, self.taken = {}, {self.program.internal(u) for u in self.program.units}      # a variable may be called as a function is
        for q, *_ in self.params:
            self.name(q)
        body = []
        self.walk(self.tree.body, dict(self.first), body, "    ")
        return body

    def kinds(self):
        """[(name, type)] of the parameters inside."""
        return [(self.name(q), "list" if t[0] == "list" else "bool" if s == "bool" else fit(self.at, r), s, q in self.changed) for q, t, s, r in self.params]

    def text(self):
        body, w = self.compile(), self.w
        lines, mine = [], {q for q, *_ in self.params}
        for q, t, s, r in self.params:                         # a parameter may grow into a wider type than it came in
            if t[0] != "list" and q in self.assigned:
                was = "bool" if s == "bool" else fit(self.at, r)
                lines.append("    " + (f"let {'' if w.name == 'blood' else 'mut '}{self.name(q)}: {self.kept[q]} = {self.name(q) if was == self.kept[q] else w.cast(self.name(q), self.kept[q])};" if w.rusty
                                       else f"{w.type(self.kept[q])} {self.name(q)} = {self.name(q)}in;"))
        for x in sorted(self.vars.keys() - mine):
            lines.append("    " + w.declare(self.name(x), self.kept[x], w.false if self.kept[x] == "bool" else w.literal(0, self.kept[x])))
        if known := self.table():
            self.splits = []
            if w.name == "blood":                              # it takes a list that never changes only outside the function
                return [known[0], self.signature() + " {", known[1], "}"]
            return [self.signature() + " {", *known, "}"]
        return [*self.splits, self.signature() + " {", *lines, *body, "}"]

    def table(self):
        """The function as one look into the list of all its answers, which the tree gave; None if there are too many, or if it is not worth it."""
        w, u = self.w, self.unit.name
        if "table" not in self.style or w.name == "rattle" or self.out_type is None or not self.params or any(t[0] == "list" or not inside(r, TYPES["i64"]) for _, t, _, r in self.params):
            return None
        sizes = [2 if s == "bool" else r[1] - r[0] + 1 for _, _, s, r in self.params]
        if math.prod(sizes) > TABLE or not any(isinstance(n, (T.While, T.For, T.If, T.Call)) for n in T.walk(self.tree.body)):
            return None
        if not any(isinstance(n, T.Call) and n.fn == u for x, v in self.program.units.items() if x != u for n in T.walk(v[0].tree.body)):
            return None                                        # one answer is all that is asked for
        if id(self.unit) not in TABLES:
            TABLES[id(self.unit)] = self.unit, answers(self.program, u, self.params)
        some = TABLES[id(self.unit)][1]
        if some is None:
            return None
        truth = self.out_type == "bool"
        t, back = ("bool", "bool") if truth else (fit(self.at, (min(some), max(some))), fit(self.at, self.out))
        at, step = [], math.prod(sizes)
        for (q, _, s, r), size in zip(self.params, sizes):
            step //= size
            x = self.name(q) + ("in" if not w.rusty and q in self.assigned else "")
            x = w.cast(x, "i64")
            at.append(f"({x} - {w.literal(0 if s == 'bool' else r[0], 'i64')}) * {w.literal(step, 'i64')}")
        items = ", ".join((w.true if v else w.false) if truth else w.literal(v, t) for v in some)
        if w.name == "blood":
            name = "ANSWERS_" + self.program.internal(u).upper().rstrip("_")
            got = f"{name}[({' + '.join(at)}).to_u64()]"
            return [f"const {name}: [{t}; {len(some)}] = [{items}];", f"    {got if t == back else w.cast(got, back)}"]
        if w.rusty:
            return [f"    static ANSWERS: [{t}; {len(some)}] = [{items}];", f"    {'' if t == back else '('}ANSWERS[({' + '.join(at)}) as usize]{'' if t == back else f' as {back})'}"]
        return [f"    static const {w.type(t)} answers[] = {{{items}}};", f"    return ({w.type(back)})answers[{' + '.join(at)}];"]

    def signature(self):
        w, out = self.w, []
        back = None if self.out_type is None else "bool" if self.out_type == "bool" else fit(self.at, self.out)
        for (n, t, s, changes), (q, *_) in zip(self.kinds(), self.params):
            if w.rusty:
                out.append(w.takes(n, t, s, changes))
            else:
                out.append(f"{'' if changes else 'const '}{w.type(s)} *{n}, int32_t {n}n" if t == "list" else f"{w.type(t)} {n}{'in' if q in self.assigned else ''}")
        name = self.program.internal(self.unit.name)
        if w.rusty:
            return f"fn {name}({', '.join(out)})" + (f" -> {back}" if back else "")
        return f"static {w.type(back) if back else 'void'} {name}({', '.join(out) or 'void'})"


def narrowed(op, a, b):
    """What is left of the range a where `a op b` holds, or None."""
    lo, hi = a
    if op in ("lt", "le"):
        hi = min(hi, b[1] - (op == "lt"))
    elif op in ("gt", "ge"):
        lo = max(lo, b[0] + (op == "gt"))
    elif op == "eq":
        lo, hi = max(lo, b[0]), min(hi, b[1])
    elif b[0] == b[1]:
        lo, hi = lo + (lo == b[0]), hi - (hi == b[0])
    return (lo, hi) if lo <= hi else None


def one(a, b):
    return a if a == b or type(a) is not tuple else (min(a[0], b[0]), max(a[1], b[1]))


def join(a, b):
    if a is None or b is None:
        return b if a is None else a
    out = {}
    for x in a.keys() & b.keys():
        if type(a[x]) is not type(b[x]):
            continue
        out[x] = one(a[x], b[x])
    return out


def limit(env, names):
    """Only the names that the head of the loop knows."""
    return None if env is None else {x: v for x, v in env.items() if x in names}


def widen(old, new, marks):
    """An end that moved goes on to the next number that the code itself names, and else to nowhere."""
    out = {}
    for x, v in new.items():
        was = old.get(x)
        if type(v) is tuple and type(was) is tuple:
            v = (was[0] if v[0] >= was[0] else max((m for m in marks if m <= v[0]), default=-INF), was[1] if v[1] <= was[1] else min((m for m in marks if m >= v[1]), default=INF))
        out[x] = v
    return out


def within(a, b):
    return a == b or type(a) is tuple and type(b) is tuple and inside(a, b)


# ---------------------------------------------------------------- a file

# ---------------------------------------------------------------- other ways to write the same tree
# as narrow as the ranges allow; 64 bits, so that nothing is widened inside a loop; the remainder of a sum once, after the loop; a function of few arguments as all its answers
STYLES = ("plain", "wide", "late", "late wide", "table", "late table")
TABLE = 1024                                                   # the most answers that are written out
TABLES = {}                                                    # {id of a unit: (the unit, its answers)}, for the same functions are written many times
WIDE = (-2 ** 31 - 1, 2 ** 31)


def answers(program, u, params):
    """What the tree gives for every argument there can be, in order; None if it fails or takes too long for one that the line allows."""
    from . import meaning
    trees, out, left = {x: v[0].tree for x, v in program.units.items()}, [], 50_000      # steps: about a second
    for xs in itertools.product(*((False, True) if s == "bool" else range(r[0], r[1] + 1) for _, _, s, r in params)):
        if any(t[0] == "must" and not all(meaning.CMP[op](x, c) for op, c in t[2]) for x, (_, t, _, _) in zip(xs, params)):
            out.append(0)                                      # nobody may ask for it
            continue
        run = meaning.Run(trees, min(20_000, left))
        try:
            out.append(run.call(u, list(xs)))
        except (meaning.Fault, OverflowError, RecursionError):
            return None
        left -= min(20_000, left) - run.steps
    return out


class After(T.Assign):
    """`x = x % m` behind a loop that left it out: right only if x came into the loop below m, and grew."""


class Sum(T.Assign):
    """`x = x + e` that had a remainder. What is added may not be negative."""


def peel(e):
    while isinstance(e, (T.Fits, T.Typed, refine.Known, refine.Meets)):
        e = e.e
    return e


def same(a, b):
    """Whether two expressions are the same but for their places and what is known of them."""
    a, b = peel(a), peel(b)
    if type(a) is not type(b):
        return False
    if isinstance(a, (tuple, list)):
        return len(a) == len(b) and all(map(same, a, b))
    if is_dataclass(a):
        return all(same(getattr(a, f.name), getattr(b, f.name)) for f in fields(a) if f.name not in ("at", "data"))
    return a == b


def remainder(e):
    """(operator, a, m) if e is `a % m` by a number m of the code, also where it is written as a choice by the sign of a."""
    e = peel(e)
    if isinstance(e, T.Choose):
        x, y, c = peel(e.a), peel(e.b), peel(e.c)
        if not (isinstance(x, T.Op) and isinstance(y, T.Op) and (x.op, y.op) == ("floormod", "truncmod") and same(x.l, y.l) and same(x.r, y.r)
                and isinstance(c, T.Logic) and c.op == "and_value" and len(c.items) == 2
                and all(isinstance(i, T.Cmp) and i.ops == (op,) and same(i.first, z) and isinstance(o := peel(i.rest[0]), T.Const) and o.v == 0 for i, op, z in zip(map(peel, c.items), ("ge", "gt"), (x.l, x.r)))):
            return None
        e = x
    if not isinstance(e, T.Op) or e.op not in ("floormod", "truncmod") or not isinstance(m := peel(e.r), T.Const) or type(m.v) is not int or m.v < 2:
        return None
    return e.op, peel(e.l), m


def late(tree, k):
    """The tree with the k-th `x = (x + e) % m` of a loop as `x = x + e`, and `x = x % m` behind the loop; None if there are not so many.
    Nothing else in the loop may look at x or set it. That the sum fits, and that nothing is negative, is asked when it is written."""
    count, done = [0], [False]

    def sum_of(loop, s):
        """(x, the sum, the operator, m, the most that the sum could be before it went round), or None"""
        if not isinstance(s, T.Assign) or len(s.targets) != 1 or not isinstance(s.targets[0], T.Name):
            return None
        x, got, room = s.targets[0].id, remainder(s.e), None
        total = got and got[1]
        while isinstance(total, T.Wrap):                       # a sum that could go round: asked when it is written
            hi = lower.limits(("int", total.bits, total.signed))[1]
            room, total = hi if room is None else min(hi, room), peel(total.e)
        if not isinstance(total, T.Op) or total.op != "add":
            return None
        me = lambda y: isinstance(y, T.Name) and y.id == x
        uses = lambda y: sum(me(n) for n in T.walk(y))
        l, r = total.l, total.r
        if me(peel(r)):
            l, r = r, l
        if not me(peel(l)) or uses(r) or uses(loop) != 1 + uses(s.e):
            return None
        return s.targets[0], replace(total, l=peel(l), r=r), got[0], got[2], room      # what was known of x inside the loop is no longer so

    def inside_(loop, body):
        out = []
        for s in body:
            if not done[0] and not isinstance(s, After) and (got := sum_of(loop, s)):
                if count[0] == k:
                    done[0] = got
                    s = Sum(s.targets, got[1], at=s.at)
                    object.__setattr__(s, "most", None if got[4] is None else got[4] - got[3].v + 1)
                count[0] += 1
            elif not done[0] and isinstance(s, T.If):
                s = replace(s, then=inside_(loop, s.then), orelse=inside_(loop, s.orelse))
            out.append(s)
        return type(body)(out)

    def through(body):
        out = []
        for s in body:
            if done[0]:
                out.append(s)
            elif isinstance(s, (T.While, T.For)):
                new = replace(s, body=through(s.body))         # the inner loops first
                if done[0]:
                    out.append(new)
                    continue
                new = replace(s, body=inside_(s, s.body))
                out.append(new)
                if done[0]:
                    x, _, op, m, _ = done[0]
                    out.append(After((x,), T.Op(op, x, m, at=s.at), at=s.at))
            elif isinstance(s, T.If):
                out.append(replace(s, then=through(s.then), orelse=through(s.orelse)))
            else:
                out.append(s)
        return type(body)(out)
    body = through(tree.body)
    return replace(tree, body=body) if done[0] else None


class Program:
    """The functions of one file that can be compiled, and why the others cannot. `units`: {unit: (cover.Unit, its line, Function of check.py)}."""

    def __init__(self, stem, units, writer, style=None, cores=False):
        self.stem, self.units, self.w = re.sub(r"\W", "_", stem), units, writer
        self.cores = cores                                     # may a loop be split over several cores of the machine
        self.style = style or {}                               # {function: one of STYLES}: the same tree, written in another way
        self.done, self.why, self.busy, self.results = {}, {}, set(), {}
        self.lists = {}
        self.order = []
        for u in units:
            try:
                self.need(u, None)
            except Cannot as e:
                self.why.setdefault(u, e)

    def shown(self, u):
        return u.split("@")[0]

    def sig(self, e):
        if e.fn not in self.units:
            raise Cannot(e.at, f"it calls {self.shown(e.fn)}, which is not proved, or is only taken at its word")
        return self.units[e.fn][1]

    def changes(self, u):
        """The lists among its parameters that a function, or one that it calls, stores into."""
        if u not in self.lists:
            self.lists[u] = set()
            tree, sig = self.units[u][0].tree, self.units[u][1]
            while True:
                got = {bare(t.seq).id for n in T.walk(tree.body) if isinstance(n, (T.Assign, T.Aug)) for t in ([*n.targets] if isinstance(n, T.Assign) else [n.target]) if isinstance(t, T.Item) and isinstance(bare(t.seq), T.Name)}
                for n in T.walk(tree.body):
                    if isinstance(n, T.Call) and n.fn in self.units:
                        below = self.changes(n.fn)
                        got |= {bare(a).id for (q, _), a in zip(self.units[n.fn][1].params, n.reads) if q in below and isinstance(bare(a), T.Name)}
                if got == self.lists[u]:
                    break
                self.lists[u] = got
        return self.lists[u]

    def need(self, u, at):
        if u in self.why:
            raise Cannot(at or (self.why[u].line, 0), self.why[u].why if at is None else f"it calls {self.shown(u)}, which is not compiled: {self.why[u].why}")
        if u in self.done:
            return self.done[u]
        unit, sig, _ = self.units[u]
        style, tree = self.style.get(self.shown(u), "plain"), None
        if "late" in style and u not in self.busy:
            tree = self.later(u, unit, sig, style)
        f = Function(self, unit, sig, style, tree)
        self.done[u] = f
        self.busy.add(u)
        try:
            f.lines = f.text()
            self.order.append(u)
        except Cannot as e:
            del self.done[u]
            self.why[u] = e
            raise
        finally:
            self.busy.discard(u)
        self.results[u] = f.returns if f.returns else (0, 1)
        return f

    def later(self, u, unit, sig, style):
        """The tree with every remainder after its loop for which that is known to fit 64 bits; None if there is no such."""
        tree, k = unit.tree, 0
        while (new := late(tree, k)) is not None:
            f = Function(self, unit, sig, style, new)
            self.done[u] = f                                   # it may call itself
            self.busy.add(u)
            try:
                f.lines = f.text()
                tree = new                                     # and this loop has no such remainder any more: the next is the k-th
            except Cannot:
                k += 1
            finally:
                self.busy.discard(u)
                del self.done[u]
        return None if tree is unit.tree else tree

    def closure(self, u):
        """The function and all that it calls, as they are written."""
        todo, seen = [u], []
        while todo:
            v = todo.pop()
            if v not in seen:
                seen.append(v)
                todo += [n.fn for n in T.walk(self.units[v][0].tree.body) if isinstance(n, T.Call)]
        return "\n".join("\n".join(self.done[v].lines) for v in self.units if v in seen)

    def compiled(self, e):
        self.sig(e)
        return self.need(e.fn, e.at)

    def result(self, u):
        f = self.done[u]
        r = self.results.get(u)
        return f.out if r is None else (max(r[0], f.out[0]), min(r[1], f.out[1]))

    def internal(self, u):
        s = re.sub(r"\W", "_", self.shown(u))
        same = [x for x in self.units if re.sub(r"\W", "_", self.shown(x)) == s]
        return self.w.ident(s if len(same) == 1 else f"{s}_{same.index(u) + 1}")

    def split(self, u):
        """Whether a loop of it, or of what it calls, is split over several cores."""
        todo, seen = [u], set()
        while todo:
            v = todo.pop()
            if v in seen:
                continue
            seen.add(v)
            if v in self.done and self.done[v].splits:
                return True
            todo += [n.fn for n in T.walk(self.units[v][0].tree.body) if isinstance(n, T.Call)]
        return False

    def outer(self, u):
        return f"{self.stem}_{self.internal(u).rstrip('_')}"

    def order_of(self):
        """The compiled ones whose whole way down is compiled too, as they stand in the file."""
        good = set(self.done)
        while bad := {u for u in good if any(isinstance(n, T.Call) and n.fn not in good for n in T.walk(self.units[u][0].tree.body))}:
            for u in bad:
                self.why[u] = Cannot((self.units[u][0].line, 0), "it calls a function that is not compiled")
            good -= bad
        return [u for u in self.units if u in good]


def tests(f):
    """[(a condition in C or Rattle that must hold of a parameter, what to say)]; `{x}` is the parameter, `{i}` an item of it."""
    out = []
    for q, t, s, r in f.params:
        inner = t[1] if t[0] == "list" else t
        x = "{x}[i]" if t[0] == "list" else "{x}"
        if inner[0] == "must":
            lo, hi = lower.limits(("int", int(s[1:]), s[0] == "i")) if s != "bool" else (0, 1)
            for op, c in inner[2]:
                if lo <= c <= hi:
                    out.append((q, t[0] == "list", f"{x} {COMPARES[op]} ", c, f"{q}{' has an item that' if t[0] == 'list' else ''} is not {refine.shown(inner[2])}"))
        elif s == "i64" and r != TYPES["i64"]:
            for op, c in (("ge", r[0]), ("le", r[1])):
                out.append((q, t[0] == "list", f"{x} {COMPARES[op]} ", c, f"{q} is larger than the numbers of the language"))
    return out


def to_c(program, source, version="", parts=None):
    """(the .c file, the .h file) of all that is compiled. `parts`: {unit: "rust" or "blood"}, whose work is done by what to_part writes."""
    parts = parts or {}                                        # Rust's core from rust-lang.org names what unwinds a panic; here a panic ends the program, so nobody calls it
    w, names = program.w, program.order_of()
    bodies, protos, outer, heads, rows = [], [], [], [], []
    for u in names:
        f = program.done[u]
        bodies += ["", *f.lines]
        protos.append(f.signature() + ";")
        args, call, checks, reads = [], [], [], []
        for (n, t, s, changes), (q, kind, _, r) in zip(f.kinds(), f.params):
            if t == "list":
                args.append(f"{'' if changes else 'const '}{w.type(s)} *{n}, int64_t {n}n")
                call.append(f"{n}, (int32_t){n}n")
                checks.append(f'    if ({n}n < 0 || {n}n > {LONGEST}) baby_stop("{program.shown(u)}: {q} is longer than a list may be");')
                size = f.sig.sizes.get(q)
                if size is not None:
                    least = str(size) if type(size) is int else f.name(size)
                    checks.append(f'    if ({n}n < {least}) baby_stop("{program.shown(u)}: {q} has fewer items than its line says");')
            else:
                args.append(f"{w.type(s)} {n}")
                call.append(f"({w.type(t)}){n}")
        asked = tests(f)
        for q, many, left, c, why in asked:
            t = next(s for a, _, s, _ in f.params if a == q)
            lit = w.literal(c, "u64" if t == "u64" else "i64" if t in ("i64", "u32") else "i32")
            test = f'if (!({left.format(x=f.name(q))}{lit})) baby_stop("{program.shown(u)}: {why}");'
            checks.append(f"    for (int64_t i = 0; i < {f.name(q)}n; i++) {test}" if many else f"    {test}")
        back = None if f.out_type is None else f.out_type
        head = f"{w.type(back) if back else 'void'} {program.outer(u)}({', '.join(args) or 'void'})"
        heads += ["", f"// {program.shown(u)}: {f.sig.line}", f"BABY_API {head};"]
        inner = f"{program.internal(u)}({', '.join(call)})"
        if u in parts:                                         # the types of the outside, which are the same in both
            inner = f"{part_name(program, u)}({', '.join(f'{n}, {n}n' if t == 'list' else n for n, t, *_ in f.kinds())})"
            if parts[u] == "blood":                        # it gives 0 back if one of its own checks fails: that may never pass for an answer
                after = '    if (blood_last_trap_code()) baby_stop("a check failed in what was proved, which is a mistake of baby");'
            protos.append(f"extern {w.type(back) if back else 'void'} {part_name(program, u)}({', '.join(args) or 'void'});")
        outer += ["", f"BABY_API {head} {{", *checks, *([f"    {f'return ({w.type(back)})' if back else ''}{inner};"] if parts.get(u) != "blood" else [f"    {f'{w.type(back)} got = ' if back else ''}{inner};", after, *(["    return got;"] if back else [])]), "}"]
        rows.append((u, f))
    guard = f"BABY_{program.stem.upper()}_H"
    top = f"// Written by `baby build` from {source}{version}. Every function here was proved first; do not change it by hand."
    api = ["#ifndef BABY_API", "#ifdef _WIN32", "#define BABY_API __declspec(dllexport)", "#else", '#define BABY_API __attribute__((visibility("default")))', "#endif", "#endif"]
    h = [top, f"#ifndef {guard}", f"#define {guard}", "#include <stdbool.h>", "#include <stdint.h>", *api, "#ifdef __cplusplus", 'extern "C" {', "#endif", *heads, "", "#ifdef __cplusplus", "}", "#endif", "#endif", ""]
    c = [top, "#include <stdbool.h>", "#include <stdint.h>", "#include <stdio.h>", "#include <stdlib.h>", "#include <string.h>", *api, 'static const char baby_made[] __attribute__((used)) = "made by baby build";', "",
         'static _Noreturn void baby_stop(const char *why) { fflush(stdout); fprintf(stderr, "baby: %s\\n", why); exit(3); }', "", *w.helping(), *(["extern int32_t blood_last_trap_code(void);"] if "blood" in parts.values() else []), *(["#if defined(__ELF__) || defined(__APPLE__)", "__attribute__((weak)) void rust_eh_personality(void) {}", "#endif"] if "rust" in parts.values() else []), *protos, *bodies, *outer, "", *main_c(program, rows), ""]
    return "\n".join(c), "\n".join(h)


def part_name(program, u):
    return f"baby_part_{re.sub(r'[^A-Za-z0-9_]', '_', program.shown(u))}_{list(program.units).index(u)}"


def to_part(program, chosen):
    """The units `chosen` as Rust or Blood that a program in C calls. What they are given was looked at there."""
    if program.w.name == "blood":
        return blood_part(program, chosen)
    if program.w.name == "c":
        return c_part(program, chosen)
    out = ["#![no_std]", "extern \"C\" { fn abort() -> !; }", "#[panic_handler]", "fn baby_end(_: &core::panic::PanicInfo) -> ! { unsafe { abort() } }", *program.w.helping()]
    for u in program.order_of():
        out += ["", *(re.sub(r"^( *)while true \{$", r"\1loop {", x) for x in program.done[u].lines)]
    for u in chosen:
        f, args, call = program.done[u], [], []
        for k, (_, t, s, changes) in enumerate(f.kinds()):
            if t == "list":
                args.append(f"p{k}: *{'mut' if changes else 'const'} {s}, n{k}: i64")
                call.append(f"if n{k} == 0 {{ &{'mut ' if changes else ''}[] }} else {{ unsafe {{ core::slice::from_raw_parts{'_mut' if changes else ''}(p{k}, n{k} as usize) }} }}")
            else:
                args.append(f"p{k}: {s}")
                call.append(f"p{k}" + ("" if t == s else f" as {t}"))
        back = f.out_type
        inner = f"{program.internal(u)}({', '.join(call)})"
        out += ["", "#[no_mangle]", f"pub extern \"C\" fn {part_name(program, u)}({', '.join(args)})" + (f" -> {back}" if back else "") + f" {{ {inner}{'' if back == 'bool' else f' as {back}' if back else ';'} }}"]
    return "\n".join(out) + "\n"


def c_part(program, chosen):
    """For the other C compiler."""
    w, names, out = program.w, program.order_of(), []
    for u in chosen:
        f = program.done[u]
        args = [f"{'' if changes else 'const '}{w.type(s)} *{n}, int64_t {n}n" if t == "list" else f"{w.type(s)} {n}" for n, t, s, changes in f.kinds()]
        call = [f"{n}, (int32_t){n}n" if t == "list" else f"({w.type(t)}){n}" for n, t, *_ in f.kinds()]
        back = w.type(f.out_type) if f.out_type else "void"
        out += ["", f"{back} {part_name(program, u)}({', '.join(args) or 'void'}) {{ {f'return ({back})' if f.out_type else ''}{program.internal(u)}({', '.join(call)}); }}"]
    return "\n".join(["#include <stdbool.h>", "#include <stdint.h>", "#include <stdio.h>", "#include <stdlib.h>",
                      'static _Noreturn void baby_stop(const char *why) { fflush(stdout); fprintf(stderr, "baby: %s\\n", why); exit(3); }',
                      *w.helping(), *(program.done[u].signature() + ";" for u in names), *(x for u in names for x in ["", *program.done[u].lines]), *out]) + "\n"


def blood_part(program, chosen):
    w, out = program.w, ["namespace baby", *program.w.helping()]
    for u in program.order_of():
        out += ["", *(re.sub(r"^( *)while true \{$", r"\1loop {", x) for x in program.done[u].lines)]
    for u in chosen:
        f, args, call = program.done[u], [], []
        for k, (_, t, s, changes) in enumerate(f.kinds()):
            args.append(f"{'mut ' if changes else ''}p{k}: [{s}]" if t == "list" else f"p{k}: {s}")
            call.append(("mut " if changes else "") + f"p{k}" if t == "list" or t == s else w.cast(f"p{k}", t))
        got = None if f.out_type is None else "bool" if f.out_type == "bool" else fit(f.at, f.out)
        inner = f"{program.internal(u)}({', '.join(call)})"
        out += ["", f'@export("{part_name(program, u)}")', f"pub fn {part_name(program, u)}({', '.join(args)})" + (f" -> {f.out_type}" if f.out_type else "") + " {", f"    {inner if got == f.out_type else w.cast(inner, f.out_type)}" + ("" if got else ";"), "}"]
    return "\n".join(out) + "\n"


def main_c(program, rows):
    """A program that runs one of the functions with what stands behind its name; only with -DBABY_MAIN."""
    w = program.w
    out = ["#ifdef BABY_MAIN", "#include <errno.h>",
           'static long long whole(const char *s) { char *e; errno = 0; long long v = strtoll(s, &e, 10); if (errno || *e || e == s) { fprintf(stderr, "baby: %s is no whole number of 64 bits\\n", s); exit(2); } return v; }',
           'static unsigned long long natural(const char *s) { char *e; errno = 0; unsigned long long v = strtoull(s, &e, 10); if (errno || *e || e == s || *s == \'-\') { fprintf(stderr, "baby: %s is no whole number from 0 on\\n", s); exit(2); } return v; }',
           'static bool truth(const char *s) { if (!strcmp(s, "true")) return true; if (!strcmp(s, "false")) return false; fprintf(stderr, "baby: %s is not true or false\\n", s); exit(2); }',
           "int main(int n, char **a) {", "    (void)whole; (void)natural; (void)truth;"]
    for u, f in rows:
        name, args = program.shown(u), []
        out.append(f'    if (n == {len(f.params) + 2} && !strcmp(a[1], "{name}")) {{')
        for k, (q, t, s, r) in enumerate(f.params, 2):
            ct = w.type(s)
            read = "truth({})" if s == "bool" else "natural({})" if s == "u64" else "whole({})"
            if t[0] == "list":
                out += [f"        int64_t m{k} = 0; {ct} *l{k} = malloc((strlen(a[{k}]) + 1) * sizeof *l{k});",
                        f'        for (char *p = strtok(a[{k}], ","); p; p = strtok(NULL, ",")) l{k}[m{k}++] = {f"({ct})" + read.format("p")};']
                args.append(f"l{k}, m{k}")
            else:
                if s not in ("bool", "i64", "u64"):
                    lo, hi = lower.limits(("int", int(s[1:]), s[0] == "i"))
                    out.append(f'        if (whole(a[{k}]) < {w.literal(lo, "i64")} || whole(a[{k}]) > {w.literal(hi, "i64")}) baby_stop("{name}: {q} does not fit {ct}");')
                args.append(f"({ct}){read.format(f'a[{k}]')}")
        call = f"{program.outer(u)}({', '.join(args)})"
        if f.out_type is None:
            out.append(f"        {call};")
        elif f.out_type == "bool":
            out.append(f'        puts({call} ? "true" : "false");')
        else:
            out.append(f'        printf({chr(34)}%{"llu" if f.out_type == "u64" else "lld"}\\n{chr(34)}, ({"unsigned " if f.out_type == "u64" else ""}long long){call});')
        for k, (q, t, s, r) in enumerate(f.params, 2):         # what it did to a list is what it is for
            if t[0] == "list" and q in f.changed:
                out.append(f'        for (int64_t i = 0; i < m{k}; i++) printf(i ? ",%lld" : "%lld", (long long)l{k}[i]);')
                out.append('        puts("");')
        out += ["        return 0;", "    }"]
    usage = "; ".join(f"{program.shown(u)} {' '.join(q + ('=1,2,3' if t[0] == 'list' else '') for q, t, _, _ in f.params)}".strip() for u, f in rows)
    return [*out, f'    fprintf(stderr, "a function and its arguments: {usage}\\n");', "    return 2;", "}", "#endif"]


def main_rattle(program, names):
    """The same program as main_c, in Rattle: it runs the function that is named, and asks first whether what it gets is what the line says."""
    w = program.w
    out = ["", "fn baby_stop(why: &str) -> ! { eprintln!(\"baby: {}\", why); std::process::exit(3) }",
           'fn baby_whole(s: &str) -> i64 { match s.parse::<i64>() { Ok(v) => v, Err(_) => { eprintln!("baby: {} is no whole number of 64 bits", s); std::process::exit(2) } } }',
           'fn baby_natural(s: &str) -> u64 { match s.parse::<u64>() { Ok(v) => v, Err(_) => { eprintln!("baby: {} is no whole number from 0 on", s); std::process::exit(2) } } }',
           'fn baby_truth(s: &str) -> bool { if s == "true" { true } else if s == "false" { false } else { eprintln!("baby: {} is not true or false", s); std::process::exit(2) } }',
           "", "fn main() {", "    let a: Vec<String> = std::env::args().collect();", '    let name: &str = if a.len() > 1 { a[1].as_str() } else { "" };']
    for u in names:
        f, call, checks, after = program.done[u], [], [], []
        shown, tested = program.shown(u), tests(f)
        out.append(f'    if a.len() == {len(f.params) + 2} && name == "{shown}" {{')
        for k, ((n, t, s, changes), (q, kind, _, r)) in enumerate(zip(f.kinds(), f.params), 2):
            wide = "bool" if s == "bool" else "u64" if s == "u64" else "i64"
            read = {"bool": "baby_truth", "u64": "baby_natural", "i64": "baby_whole"}[wide]
            lo, hi = lower.limits(("int", int(s[1:]), s[0] == "i")) if s != "bool" else (0, 1)
            asks = [f'if !({left.format(x="v").replace("v[i]", "v")}{w.literal(c, wide)}) {{ baby_stop("{shown}: {why}"); }}' for p, _, left, c, why in tested if p == q] if s != "bool" else []
            if wide == "i64" and s != "i64":
                asks.insert(0, f'if v < {w.literal(lo, "i64")} || v > {w.literal(hi, "i64")} {{ baby_stop("{shown}: {q} does not fit {s}"); }}')
            if t == "list":
                call.append(f"&{'mut ' if changes else ''}p{k}")
                checks += [f"        let mut p{k}: Vec<{s}> = Vec::new();", f"        for part in a[{k}].split(',') {{", "            if part.is_empty() { continue; }",
                           f"            let v: {wide} = {read}(part);", *("            " + x for x in asks), f"            p{k}.push(v as {s});" if s != wide else f"            p{k}.push(v);", "        }"]
                if (size := f.sig.sizes.get(q)) is not None:
                    least = f"{size}i64" if type(size) is int else f"(p{[p[0] for p in f.params].index(size) + 2} as i64)"
                    after.append(f'        if (p{k}.len() as i64) < {least} {{ baby_stop("{shown}: {q} has fewer items than its line says"); }}')
            else:
                call.append(f"p{k}")
                checks += [f"        let v: {wide} = {read}(a[{k}].as_str());", *("        " + x for x in asks), f"        let p{k}: {t} = v" + (f" as {t};" if t != wide else ";")]
        inner = f"{program.internal(u)}({', '.join(call)})"
        out += [*checks, *after, f"        {inner};" if f.out_type is None else f'        println!("{{}}", {inner});']
        for k, (q, t, s, r) in enumerate(f.params, 2):
            if t[0] == "list" and q in f.changed:
                out += [f"        let said: Vec<String> = p{k}.iter().map(|x| x.to_string()).collect();", '        println!("{}", said.join(","));']
        out += ["        return;", "    }"]
    usage = "; ".join(f"{program.shown(u)} {' '.join(q + ('=1,2,3' if t[0] == 'list' else '') for q, t, _, _ in program.done[u].params)}".strip() for u in names)
    return [*out, f'    eprintln!("a function and its arguments: {usage}");', "    std::process::exit(2);", "}"]


def rattle_compiler():
    """Rattle's own compiler: the original on Linux, its port rattle-mpe on a Mac."""
    for name in (os.environ.get("RATTLE"), "rattle-mac" if sys.platform == "darwin" else None, "rattle"):
        if name and (p := shutil.which(name)):
            return p
    raise Cannot(None, "Rattle's compiler is not here. On a Mac: brew install punnerud/rattle/rattle-macos. On Linux: build https://github.com/punnerud/rattle and put `rattle` on the PATH, or say where it is in RATTLE")


def make_rattle(text, out):
    """A program, built by Rattle's compiler."""
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "baby.rt"
        src.write_text(text, encoding="utf-8")
        r = subprocess.run([rattle_compiler(), str(src), "-o", str(out)], capture_output=True, text=True)
    if r.returncode:
        raise Cannot(None, f"Rattle did not take what baby wrote: {(r.stderr or r.stdout)[-600:]}")


def main_blood(program, names):
    """The same program as main_c, in Blood."""
    w = program.w
    out = ["", "fn baby_say(code: u8, why: str) needs { std.sys.Stdio, std.sys.Process } {", '    try { std.sys.Stdio.write_err_bytes("$why\\n")? } catch { std.sys.IoError { .. } => {} };', "    std.sys.Process.exit(code)", "}"]
    for t, f, why in (("i64", "whole", "is no whole number of 64 bits"), ("u64", "natural", "is no whole number from 0 on"), ("bool", "truth", "is not true or false")):
        zero = "false" if t == "bool" else f"0{t}"
        out += [f"fn baby_{f}(s: str) -> {t} needs {{ std.sys.Stdio, std.sys.Process }} {{", f"    try {{ std.num.parse_{t}(s)? }} catch {{", f'        _ => {{ baby_say(2, "baby: $s {why}"); {zero} }}', "    }", "}"]
    out += ["", "pub fn main() needs { std.sys.Env, std.sys.Stdio, std.sys.Process } fails { std.sys.IoError } {", "    let a = std.os.args();"]
    for u in names:
        f, call, checks, after = program.done[u], [], [], []
        shown, tested = program.shown(u), tests(f)
        out.append(f'    if a.len() == {len(f.params) + 1} && a[0] == "{shown}" {{')
        for k, ((n, t, s, changes), (q, kind, _, r)) in enumerate(zip(f.kinds(), f.params), 1):
            wide = "bool" if s == "bool" else "u64" if s == "u64" else "i64"
            read = {"bool": "baby_truth", "u64": "baby_natural", "i64": "baby_whole"}[wide]
            lo, hi = lower.limits(("int", int(s[1:]), s[0] == "i")) if s != "bool" else (0, 1)
            asks = [f'if !({left.format(x="v").replace("v[i]", "v")}{w.literal(c, wide)}) {{ baby_say(3, "baby: {shown}: {why}"); }}' for p, _, left, c, why in tested if p == q] if s != "bool" else []
            if wide == "i64" and s != "i64":
                asks.insert(0, f'if v < {w.literal(lo, "i64")} || v > {w.literal(hi, "i64")} {{ baby_say(3, "baby: {shown}: {q} does not fit {s}"); }}')
            if t == "list":
                call.append(f"{'mut ' if changes else ''}p{k}")
                checks += [f"        let p{k}: Vec<{s}> = [];", f'        for part in a[{k}].split(",") {{', "            if part.len() > 0 {", f"                let v: {wide} = {read}(part);", *("                " + x for x in asks),
                           f"                p{k}.push({f'v.to_{s}()' if s != wide else 'v'});", "            }", "        }"]
                if (size := f.sig.sizes.get(q)) is not None:
                    least = f"{size}u64" if type(size) is int else f"v{(j := [p[0] for p in f.params].index(size)) + 1}" + ("" if f.params[j][2] == "u64" else ".to_u64()")
                    after.append(f'        if p{k}.len() < {least} {{ baby_say(3, "baby: {shown}: {q} has fewer items than its line says"); }}')
            else:
                call.append(f"p{k}")
                checks += [f"        let v{k}: {wide} = {read}(a[{k}]);", *("        " + re.sub(r"\bv\b", f"v{k}", x) for x in asks), f"        let p{k}: {w.type(t)} = v{k}" + (f".to_{t}();" if t != wide else ";")]
        inner = f"{program.internal(u)}({', '.join(call)})"
        out += [*checks, *after, *([f"        {inner};"] if f.out_type is None else [f"        let got = {inner};", '        std.sys.Stdio.write_out("${got}\\n")?;'])]
        for k, (q, t, s, r) in enumerate(f.params, 1):
            if t[0] == "list" and q in f.changed:
                out += ['        let said = "";', '        let comma = "";', f"        for x in p{k} {{", '            said = "$said$comma$x";', '            comma = ",";', "        }", '        std.sys.Stdio.write_out("$said\\n")?;']
        out += ["        return;", "    }"]
    usage = "; ".join(f"{program.shown(u)} {' '.join(q + ('=1,2,3' if t[0] == 'list' else '') for q, t, _, _ in program.done[u].params)}".strip() for u in names)
    return [*out, f'    baby_say(2, "a function and its arguments: {usage}");', "}"]


def to_blood(program, source):
    w, bodies = program.w, []
    names = program.order_of()
    for u in names:
        bodies += ["", f"// {program.shown(u)}: {program.done[u].sig.line}", *(re.sub(r"^( *)while true \{$", r"\1loop {", x) for x in program.done[u].lines)]
    return "\n".join(["namespace baby", f"// Written by `baby build` from {source}. Every function here was proved first.", *w.helping(), *bodies, *main_blood(program, names)]) + "\n"


def rust_compiler():
    if p := shutil.which(os.environ.get("RUSTC") or "rustc"):
        return p
    raise Cannot(None, "Rust's compiler is not here: https://rustup.rs, or say where rustc is in RUSTC")


def make_rust(text, out):
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "baby.rs"
        src.write_text(text, encoding="utf-8")
        r = subprocess.run([rust_compiler(), "-C", "opt-level=3", "-C", "panic=abort", "-A", "warnings", "-o", str(out), str(src)], capture_output=True, text=True, cwd=d)
    if r.returncode:
        raise Cannot(None, f"Rust did not take what baby wrote: {r.stderr[-600:]}")


def blood_compiler():
    if p := shutil.which(os.environ.get("BLOOD") or "blood"):
        return p
    raise Cannot(None, "Blood's compiler is not here: put `blood` on the PATH, or say where it is in BLOOD")


def make_blood(text, out):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "p").mkdir()
        (Path(d) / "p" / "package.blood").write_text('Package {\n    name: "baby"\n    version: "0.1.0"\n    entry: "baby.main"\n}\n')
        (Path(d) / "p" / "main.blood").write_text(text, encoding="utf-8")
        r = subprocess.run([blood_compiler(), "build", "-o", str(out), "--release", "--opt", "3", "--lto", "thin"], cwd=Path(d) / "p", capture_output=True, text=True, env={**os.environ, "HOME": d, "TMPDIR": d})
    if r.returncode:
        raise Cannot(None, f"Blood did not take what baby wrote: {(r.stderr or r.stdout)[-900:]}")


def to_rattle(program, source, calls=None):
    """The same functions as Rattle, with a main that prints the `calls`: [(function, [arguments])], or one that takes them when it starts."""
    w, bodies = program.w, []
    names = program.order_of()
    for u in names:
        bodies += ["", f"// {program.shown(u)}: {program.done[u].sig.line}", *(re.sub(r"^( *)while true \{$", r"\1loop {", x) for x in program.done[u].lines)]
    out = [*(["#![dialect(Rust)]"] if w.name == "rattle" else []), f"// Written by `baby build` from {source}. Every function here was proved first{', and Rattle checks each operation once more as it runs' if w.name == 'rattle' else ''}.", *w.helping(), *bodies]
    lines = []
    if calls is None:
        return "\n".join([*out, *main_rattle(program, names)]) + "\n"
    for f, args in calls:
        u = next(u for u in names if program.shown(u) == f)
        g, given = program.done[u], []
        for k, ((n, t, s, changes), v) in enumerate(zip(g.kinds(), args)):
            if t == "list":
                lines.append(f"    let {'mut ' if changes else ''}l{len(lines)}: [{s}; {len(v)}] = [{', '.join(w.literal(x, s) if s != 'bool' else str(x).lower() for x in v)}];")
                given.append(f"&{'mut ' if changes else ''}l{len(lines) - 1}")
            else:
                given.append(str(v).lower() if t == "bool" else w.literal(v, t))
        lines.append(f'    println!("{{}}", {program.internal(u)}({", ".join(given)}));')
    if calls:
        out += ["", "fn main() {", *lines, "}"]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- from a file to a program

def units_of(path, judge, kept=None):
    """({unit: ...} of the proved functions, [(line, function, why it is not there)]). `path`: a file, or a list of files in any of the languages."""
    if isinstance(path, (list, tuple)):
        if len(path) == 1:
            return units_of(path[0], judge, kept)
        units, refused, seen = {}, [], {}
        for p in path:
            more, not_there = units_of(p, judge, kept)
            for u in more:
                name = u.split("@")[0]
                if name in seen:
                    raise Cannot(None, f"{name} is in {seen[name]} and in {p}: one program cannot have both, so give one of them another name")
                seen[name] = p
            units |= more
            refused += [(line, name, f"{why} ({p})") for line, name, why in not_there]
        return units, refused
    from . import check, translate
    with open(path, "rb") as h:
        data = h.read()
    p = check.language_of(path, data)
    if p is None:
        raise Cannot(None, f"{path} is not built: its language is not known from its name")
    f, good, why = translate.proved(path, p, data, judge, kept=kept)
    trees = {u.name: u for u in f.checked.units if u.tree is not None}
    units, refused = {}, []
    names = [g.name for g in f.functions if g.sig]
    for g in f.functions:
        if g.sig and names.count(g.name) > 1:
            refused.append((g.line, g.name, "there is more than one function of this name in the file"))
        elif g.name in good:
            u = f.checked.unit(f, g)
            units[u] = trees[u], g.sig, g
        elif g.sig:
            refused.append((g.line, g.name, f"it is not proved: {why.get(g.name, 'it is only taken at its word' if g.trust or g.weak else 'check the file first')}"))
    return units, refused


def build(path, judge, to="c", kept=None, cores=False):
    """(Program, [(line, function, why it is not there)])."""
    units, refused = units_of(path, judge, kept)
    program = Program(Path(path if isinstance(path, str) else path[0]).stem, units, WRITERS[to](), cores=cores)
    program.order_of()
    refused += [(e.line or units[u][0].line, program.shown(u), e.why) for u, e in program.why.items()]
    return program, sorted(set(refused))


def compiler():
    import os
    for name in (os.environ.get("CC"), "cc", "clang", "gcc"):
        if name and (p := shutil.which(name)):
            return p
    raise Cannot(None, "no C compiler is found (cc, clang or gcc): install one, or write the C with --out NAME.c")


FLAGS = ["-O3", "-std=gnu11", "-fno-finite-loops", "-fno-math-errno", "-w"]


def other_compiler(way):
    """GCC beside Clang, or Clang beside GCC: a second C compiler that is not the one that `cc` is."""
    names = [os.environ.get(way.upper()), *(f"{way}-{n}" for n in range(24, 9, -1)), way]
    here = family(compiler())
    for name in names:
        if name and (p := shutil.which(name)) and family(p) == way:
            if here == way:
                raise Cannot(None, f"{way} is not here beside the first: cc is {way} already")
            return p
    raise Cannot(None, f"{way} is not here: install it, or say where it is in {way.upper()}")


@functools.lru_cache(maxsize=None)
def family(path):
    """On a Mac gcc is often Clang by another name, so it is asked."""
    try:
        said = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=30).stdout.lower()
    except (OSError, subprocess.TimeoutExpired):
        return "none"
    return "clang" if "clang" in said else "gcc" if "gcc" in said or "free software foundation" in said else "other"


@functools.lru_cache(maxsize=None)
def alone(path):
    """GCC on Windows leaves some of its own code in a DLL that other machines, and Python here, do not find: it is put into the program."""
    if sys.platform != "win32":
        return ()
    try:
        said = subprocess.run([path, "-dumpmachine"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ()
    return ("-static",) if "mingw" in said or "windows-gnu" in said else ()


def make(text, out, how="program", *beside, cc=None):
    """Machine code from the C: a program, a library or an object file. `beside`: archives to link in."""
    cc = cc or compiler()
    if "pthread.h" in text and sys.platform != "win32":
        beside = (*beside, "-pthread")
    if how != "object":
        beside = (*beside, *alone(cc))
    more = {"program": ["-DBABY_MAIN"], "library": ["-shared", *([] if sys.platform == "win32" else ["-fPIC", "-fvisibility=hidden"])], "object": ["-c", *([] if sys.platform == "win32" else ["-fPIC"])]}[how]
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "baby.c"
        src.write_text(text, encoding="utf-8")
        r = subprocess.run([cc, *FLAGS, *more, "-o", str(out), str(src), *beside], capture_output=True, text=True)
        if r.returncode and "finite-loops" in r.stderr:        # an older compiler, which takes no loop to be finite by itself
            r = subprocess.run([cc, *(x for x in FLAGS if "finite" not in x), *more, "-o", str(out), str(src), *beside], capture_output=True, text=True)
    if r.returncode:
        raise Cannot(None, f"{cc} did not take the C that baby wrote, which is a mistake of baby: {r.stderr[-600:]}")


def make_mixed(said, out):
    """One program of several compilers. `said`: {"c": the C, and "rust" or "blood": what it calls}."""
    with tempfile.TemporaryDirectory() as d:
        libs = []
        for way, part in said.items():
            if way == "c":
                continue
            lib, here = Path(d) / f"lib{way}part.a", Path(d) / way
            here.mkdir()
            if way in ("gcc", "clang"):
                make(part, here / "part.o", "object", cc=other_compiler(way))
                libs.append(str(here / "part.o"))
                continue
            if way == "rust":
                (here / "part.rs").write_text(part, encoding="utf-8")
                r = subprocess.run([rust_compiler(), "--crate-type", "staticlib", "-C", "opt-level=3", "-C", "panic=abort", "-A", "warnings", "-o", str(lib), str(here / "part.rs")], capture_output=True, text=True, cwd=d)
            else:
                names = ", ".join(f'"{x}"' for x in re.findall(r'^@export\("(\w+)"\)', part, re.M))
                (here / "package.blood").write_text(f'Package {{\n    name: "baby"\n    version: "0.1.0"\n    ffi: Ffi {{ symbols: [{names}] }}\n}}\n')
                (here / "part.blood").write_text(part, encoding="utf-8")
                r = subprocess.run([blood_compiler(), "build", ".", "-o", str(lib), "--release", "--opt", "3", "--lto", "thin", "--emit", "staticlib"], cwd=here, capture_output=True, text=True, env={**os.environ, "HOME": d, "TMPDIR": d})
            if r.returncode:
                raise Cannot(None, f"{way.title()} did not take what baby wrote: {(r.stderr or r.stdout)[-600:]}")
            libs.append(str(lib))
        threads = ["-pthread"] if sys.platform != "win32" and any("pthread.h" in x for x in said.values()) else []
        make(said["c"], out, "program", *libs, *threads, *(["-lpthread", "-ldl", "-lm"] if "blood" in said and sys.platform.startswith("linux") else []))
