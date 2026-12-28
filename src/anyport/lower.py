"""The small tree of syntax.py and the `baby:` line of a function -> a checking tree (shared/tree.py), for every language.

    baby: (total: int, seats: Seats, xs: [int; n], off: Percent?) -> int

The line is the type. `int` is as wide as the language's own declaration says, or as its ordinary integer; `[T]` a list; `[T; n]` one
with at least n items (n a number or another parameter); `T?` may be missing. Everything else is a type of `rattle.types`.

Every operation gets the obligation that it has in the language (profiles.py): a divisor that is not 0, an index that exists, a result that
the language's numbers can hold, a value that meets the condition of its type. What is not known is refused with its place.
"""
import re

from shared import refine
from shared import tree as T
from shared.types import Ty

from . import decimals, declared, folds, maps, rust
from .syntax import FITS_IN, Field, Refused, place, short, text, walk

BOOL, TEXT, FLOAT, NONE, LIT, ANY = ("bool",), ("text",), ("float",), ("none",), ("lit",), ("any",)
PLAIN = ("int", "must", "lit", "bool", "text", "dec")            # what no call can change
OWN_EQUAL = ("php", "powershell", "sql", "mysql", "sqlite", "plpgsql", "cobol", "fortran", "scratch", "matlab")      # "1" == "01", 'a' = 'A', "a " = "a"
MEASURED = ("java", "csharp", "kotlin", "scala", "dart", "python", "javascript", "typescript", "go", "ruby", "lua", "cpp")      # the length of a text; not in R, where it is 1
KEEPS = ("java", "kotlin", "go", "javascript", "typescript", "dart", "python", "ruby", "lua", "swift")      # to keep a value or hand it on runs no code of its own there: no copying, converting or destroying
SAME = ("java", "kotlin", "go", "javascript", "typescript", "dart", "lua")      # x == null asks no method of x
SCRIPT = ("javascript", "typescript")
BARE_FIELDS = ("java", "csharp", "cpp", "kotlin", "swift", "scala", "dart")      # `seats` alone may be this.seats
BARE = ("ruby", "scala", "pascal", "perl")                       # x.name is a call of name there
JOINS = ("javascript", "typescript", "java", "csharp", "kotlin", "scala")      # "a" + 1 is a text there
KINDS = {"int": "int", "must": "int", "lit": "int", "bool": "bool", "text": "text", "float": "float", "none": "none", "list": "list", "map": "map", "dec": "int", "any": "any"}
WIDTHS = {f"{c}{b}": ("int", b, c == "i") for c in "iu" for b in (8, 16, 32, 64)}
LONGEST = 2 ** 31 - 1              # taken for granted, and written down in languages/README.md: no list has more items
BACK = {"==": "eq", "!=": "ne", "<": "lt", "<=": "le", ">": "gt", ">=": "ge"}


class BadLine(Exception):
    """A `baby:` line that is not understood. An error for the person who wrote it, never skipped."""


def limits(t):
    bits, signed = t[-2:]
    return (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if signed else (0, (1 << bits) - 1)


def whole(t):
    return t[0] in ("int", "must", "lit")


def base(t):
    return ("int", *t[3:]) if t[0] == "must" else t


def ty(t):
    if t[0] == "opt":
        x = ty(t[1])
        return Ty(x.kind, True, x.items, x.item)
    if t[0] == "map":
        return Ty("map", item=ty(t[2]))
    return Ty("list", item=ty(t[1])) if t[0] == "list" else Ty(KINDS[t[0]])


def say(t):
    return {"int": lambda: "int", "lit": lambda: "int", "must": lambda: t[1], "list": lambda: f"[{say(t[1])}]", "opt": lambda: f"{say(t[1])}?",
            "map": lambda: f"[{t[1]}: {say(t[2])}]", "dec": lambda: t[1] or f"decimal({t[3]})"}.get(t[0], lambda: t[0])()


def parts(s):
    """Split at the commas that stand outside [ ] and { }."""
    out, depth, last = [], 0, 0
    for i, c in enumerate(s):
        depth += c in "[{(" and 1 or c in "]})" and -1 or 0
        if c == "," and depth == 0:
            out.append(s[last:i])
            last = i + 1
    return [*out, s[last:]]


class Signature:
    """One `baby:` line. params: [(name, type)]; sizes: {list parameter: the number or parameter that it has at least as many items as}."""

    def __init__(self, line, types, default):
        self.line, self.sizes, self.trusted = line, {}, False
        m = re.fullmatch(r"\((.*?)\)\s*(?:->\s*(.+?))?", line.strip())
        if not m:
            raise BadLine(f"`baby: {line}` is not understood: baby: (name: type, ...) -> type")
        self.params = []
        given = re.sub(r"^\s*(self|this)\s*(,|$)", "", m[1])     # the object itself needs no type and gets none
        self.records, self.shape_of = {}, ()                  # {parameter: its fields}, and the parameters as the function takes them
        for part in parts(given) if given.strip() else []:
            p = re.fullmatch(r"\s*([A-Za-z_]\w*)\s*:\s*(.+?)\s*", part)
            if not p or p[1] in dict(self.params):
                raise BadLine(f"`{part.strip()}` is not understood: name: type")
            self.params.append((p[1], self.type(p[2], types, default, p[1])))
        self.result = self.type(m[2], types, default) if m[2] else NONE
        for x, n in self.sizes.items():
            if type(n) is str and not whole(dict(self.params).get(n, NONE)):
                raise BadLine(f"[...; {n}]: {n} is no whole number among the parameters")

    def type(self, s, types, default, who=None):
        s = s.strip()
        if s.startswith("{") and s.endswith("}"):
            if who is None:
                raise BadLine(f"`{s}`: a record is only for a parameter")
            fields = []
            for part in parts(s[1:-1]):
                m = re.fullmatch(r"\s*([A-Za-z_]\w*)\s*:\s*(.+?)\s*", part)
                if not m or "__" in m[1] or m[1] in dict(fields):
                    raise BadLine(f"`{part.strip()}` is not understood: field: type")
                t = self.type(m[2], types, default)
                if t[0] not in ("int", "must", "bool", "text", "dec", "any"):
                    raise BadLine(f"`{part.strip()}`: a field is a whole number, a bool, a text or any")
                fields.append((m[1], t))
            return "record", tuple(fields)
        if m := re.fullmatch(r"\[\s*(text|int)\s*:\s*(.+?)\s*\]", s):
            if who is None:
                raise BadLine(f"`{s}`: a map is only for a parameter")
            t = self.type(m[2], types, default)
            if t[0] not in ("int", "must", "bool", "text"):
                raise BadLine(f"`{s}`: a map of {say(t)} is not read")
            return "map", m[1], t
        if s.endswith("?"):
            t = self.type(s[:-1], types, default)
            if t == ANY:
                raise BadLine(f"`{s}`: any may be missing already")
            return "opt", t
        if m := re.fullmatch(r"\[\s*(.+?)\s*(?:;\s*(\w+)\s*)?\]", s):
            if m[2]:
                if who is None:
                    raise BadLine(f"`{s}`: a number of items is only for a parameter")
                self.sizes[who] = int(m[2]) if m[2].isdigit() else m[2]
            t = self.type(m[1], types, default)
            if t[0] in ("opt", "none", "list", "any"):
                raise BadLine(f"`{s}`: a list of {say(t)} is not read")
            return "list", t
        if s in ("bool", "text", "none", "any"):
            return s,
        if s == "int":
            return default
        if s in WIDTHS:
            return WIDTHS[s]
        if m := re.fullmatch(r"decimal\((\d\d?)\)", s):
            if int(m[1]) > decimals.MOST:
                raise BadLine(f"`{s}`: more than {decimals.MOST} decimals")
            return decimals.plain(int(m[1]))
        if s in types:
            if isinstance(types[s], str):
                raise BadLine(types[s])
            if got := decimals.of(s, types[s]):
                return got
            return "must", s, types[s], *default[1:]
        if re.search(r"\bself\b", s):                        # the condition written where the type goes
            try:
                if got := decimals.parse(s):
                    return decimals.of(s, got)
                conds = refine.parse(s, lambda n: types.get(n) if type(types.get(n)) is int else None)
            except refine.NotUnderstood as e:
                raise BadLine(f"the condition `{s}` is not understood: {e}") from None
            return "must", s, conds, *default[1:]
        raise BadLine(f"the type `{s}` is not known: int, bool, text, any, [T], T?, a condition on self, or a type of baby:type or rattle.types")

    receiver = None                                            # the name of the object, if the line describes its fields

    def flatten(self, fold):
        """A record parameter becomes one parameter for each field, once the function's own header has been compared with the line."""
        self.shape_of = tuple(self.params)
        out = []
        for p, t in self.params:
            if t[0] != "record":
                out.append((p, t))
                continue
            self.records[p] = tuple((fold(f), x) for f, x in t[1])
            out += [(f"{p}__{f}", x) for f, x in self.records[p]]
        if len(dict(out)) != len(out):
            raise BadLine("two parameters of one name, when the records are written out field by field")
        self.params = out

    def native(self, name, t):
        """The width that the language's own declaration gives a parameter."""
        def put(x):
            return ("must", *x[1:3], *t[1:]) if x[0] == "must" else t if x[0] == "int" else (x[0], put(x[1])) if x[0] in ("list", "opt") else (*x[:2], put(x[2])) if x[0] == "map" else x
        self.params = [(p, put(x) if p == name else x) for p, x in self.params]

    def face(self):
        """What a caller depends on."""
        return repr((self.params, self.result, sorted(self.sizes.items()), getattr(self, "shape", None), *([sorted(self.records.items())] if self.records else [])))


class Claims:
    plain = True                                               # every value is of a type that is known here

    def __init__(self, sig):
        self.params = {p: (ty(t), (("declared", f"{p}: {say(t)}"),)) for p, t in sig.params}

    def member(self, *_):
        return None


def sets(body):
    """Every place that gives a variable a value, also those inside loops and branches."""
    for s in body:
        if s[0] in ("set", "aug") and s[1][0] == "var":
            yield s[1][1], s[-1]
        for x in s[1:-1]:
            if isinstance(x, list):
                yield from sets(x)


def bound(body, name):
    """Is this name taken by a loop?"""
    return any(s[0] in ("range", "each") and s[1] == name or any(bound(x, name) for x in s[1:-1] if isinstance(x, list)) for s in body)


def assigned(body, only=None):
    """The names that these statements set."""
    out = set()
    for s in body:
        k = s[0]
        if k in ("set", "aug") and s[1][0] == "var":
            out.add(s[1][1])
        for x in s[1:-1]:
            if isinstance(x, list):
                out |= assigned(x)
        if k in ("range", "each"):
            out.add(s[1])
    return out


def pushed(body):
    """The names of the lists that grow in these statements."""
    out = set()
    for s in body:
        if s[0] == "push" and s[1][0] == "var":
            out.add(s[1][1])
        for x in s[1:-1]:
            if isinstance(x, list):
                out |= pushed(x)
    return out


class Lower:
    def __init__(self, profile, sig, name, node, resolve, result=None):
        """resolve(name, node) -> (unit, Signature) of a function that has a `baby:` line, or raises Refused."""
        self.p, self.sig, self.fn, self.node, self.resolve, self.out = profile, sig, name, node, resolve, result
        self.declared, self.steps, self.calls, self.refused = dict(sig.params), [], {}, []
        self.heads, self.moved = [], []                        # of the loops around: the types at the head, and what they change
        self.inferred = {}                                     # {variable: its type in Rust, where only its use says it} (rust.py)
        self.fetched = set()                                   # the fields of the object that it reads
        self.stored = set()                                    # the fields of the object that it sets
        self.loose = set()                                     # parameters that may be undefined in TypeScript (check.py)
        self.scales, self.between = {}, between                # {variable: how many decimals it has} (decimals.py)
        if profile.name not in KEEPS and any(t == ANY for t in (sig.result, *(t for _, t in sig.params), *(t for r in sig.records.values() for _, t in r))):
            raise Refused(node, f"any: in {profile.title} a value may run code of its own when it is copied, converted or let go")
        self.kinds = {}                                        # {variable: what its declaration says} (declared.py)

    def of_record(self, e):
        return e[:1] == ("method",) and e[1][0] == "var" and e[1][1] in self.sig.records and reads_field(e, self.p) and (self.p.name not in BARE or e[2] in dict(self.sig.records[e[1][1]]))

    def has_call(self, e):
        """Is a function of the project called in it? What the tables know changes nothing and may be asked twice."""
        if not isinstance(e, tuple):
            return False
        if self.of_record(e):
            return False                                       # a field of a record is read
        if e[:1] == ("call",) and e[1] not in self.p.known or e[:1] == ("method",) and e[2] not in self.p.methods:
            return True
        return any(self.has_call(x) for x in e)

    def harmless(self, e, env, body, seen=frozenset()):
        """Is this argument surely a number, a text or a truth value? A covered function reaches nothing but its arguments, so with only
        such ones it changes nothing of the caller's."""
        if not isinstance(e, tuple) or not e:
            return False
        if e[0] in ("int", "bool", "text", "dec"):
            return True
        if e[0] == "var":
            if e[1] in env:
                return env[e[1]][0] in PLAIN
            if e[1] in seen:
                return True
            given = [s for s in every(body) if s[0] in ("set", "aug", "range", "each") and (s[1] == e[1] or s[1][:2] == ("var", e[1]))]
            return bool(given) and all(s[0] == "set" and self.harmless(s[2], env, body, seen | {e[1]}) for s in given)
        if e[0] == "index":
            return e[1][0] == "var" and env.get(e[1][1], ("?",))[0] == "list" and env[e[1][1]][1][0] in PLAIN and self.harmless(e[2], env, body, seen)
        if e[0] in ("bin", "un"):
            return all(self.harmless(x, env, body, seen) for x in e[2:-1])
        if e[0] in ("and", "or", "if"):
            return all(self.harmless(x, env, body, seen) for x in e[1:-1])
        return e[0] == "call" and all(self.harmless(x, env, body, seen) for x in e[2])

    def reaches(self, e, env, body):
        """Is a function called here that may change a list of this one?"""
        if not isinstance(e, tuple):
            return False
        if e[:1] == ("call",) and e[1] not in self.p.known and all(self.harmless(x, env, body) for x in e[2]):
            return any(self.reaches(x, env, body) for x in e[2])
        if self.of_record(e):
            return False
        if e[:1] == ("method",) and e[1][:1] == ("list",) and e[2] in ("max", "min") and not e[3]:      # [a, b].max of Ruby
            return any(self.reaches(x, env, body) for x in e[1][1])
        if e[:1] == ("call",) and e[1] not in self.p.known or e[:1] == ("method",) and e[2] not in self.p.methods:
            return True
        return any(self.reaches(x, env, body) for x in e)

    def at(self, n):
        l, c = place(n)
        return l, c + 1, n.end_point[0] + 1, n.end_point[1] + 1

    def function(self, body):
        """T.Function, or None with the reasons in self.refused."""
        before = list(self.refused)
        try:
            if self.sig.receiver:
                body = self.own_fields(body)
            body = folds.expand(self, body)
            if self.p.name in ("rust", "blood"):
                self.inferred = rust.Types(self, body).variables()
        except Refused as e:
            self.refused.append((e.at, e.why))
            return None
        while True:
            try:
                return self.once(body)
            except decimals.Again:                             # each time a variable has more decimals than before, and MOST is the end
                self.refused, self.steps, self.calls = list(before), [], {}
                if max(self.scales.values()) > decimals.MOST:
                    self.refused.append((self.at(self.node)[:2], f"{max(self.scales, key=self.scales.get)} gets more and more decimals: round it"))
                    return None

    def own_fields(self, body):
        """The fields of the object, as the line names them: `this.seats`, and `seats` alone where the language lets it mean that. Each is a
        variable of its own from here on, and what is put in it has to be what the line says."""
        r, fields = self.sig.receiver, dict(self.sig.records[self.sig.receiver])
        here = (self.at(self.node)[0], 0)
        taken = {p for p, _ in self.sig.shape_of} | set(self.kinds)
        bare = {f for f in fields if f not in taken} if self.p.name in BARE_FIELDS else set()
        looped = {s[1] for s in every(body) if s[0] in ("range", "each")}
        for f in sorted(bare & looped):
            self.refused.append((here, f"{f} is set, and it is a field of {r} in the line"))
        stored = set()

        def go(e, target=False):
            if isinstance(e, list):
                return [go(x) for x in e]
            if not isinstance(e, tuple) or not e:
                return e
            f = e[2] if e[0] == "method" and e[1][:2] == ("var", r) and self.of_record(e) else e[1] if e[0] == "var" and e[1] in bare else None
            if f in fields:
                if target:
                    stored.add(f)
                else:
                    self.fetched.add(f)
                return "var", f"{r}__{f}", e[-1]
            if e[0] == "var" and str(e[1]).startswith(f"{r}__"):
                raise Refused(e[-1], f"the name {e[1]}")
            if e[0] in ("set", "aug") and len(e) == 5:
                return (e[0], go(e[1], True), *(go(x) for x in e[2:-1]), e[-1])
            return type(e)([*(go(x) for x in e[:-1]), e[-1]]) if not isinstance(e, Field) else e
        body = go(body)
        if stored and len(self.sig.records) > 1:
            self.refused.append((here, f"{min(stored)} is set, and another record of the line may be the same object"))
        self.stored = stored
        return body

    def once(self, body):
        given = []
        here = self.at(self.node)
        for p, t in self.sig.params:
            inner = t[1] if t[0] == "opt" else t
            if inner[0] in ("must", "dec") and t[0] != "opt":
                given += [(op, T.Name(p, "local", at=here), T.Const(c, at=here), refine.claim(inner[1], inner[2], p)) for op, c in inner[2]]
        for p, n in self.sig.sizes.items():
            size = T.Const(n, at=here) if type(n) is int else T.Name(n, "local", at=here)
            given.append(("ge", T.Prim("len", (T.Name(p, "local", at=here),), at=here), size, ("declared", f"{p} has at least {n} items")))
        env = dict(self.sig.params)
        for r in sorted(self.sig.records):
            if r in assigned(body) or r != self.sig.receiver and any(x.startswith(f"{r}__") for x in assigned(body)) or bound(body, r):
                self.refused.append(((here[0], 0), f"the record {r} is set anew: its fields are what the line says only as long as it is not"))
        if self.p.last_value and self.sig.result != NONE and self.out is None:
            body = self.last(body)
        try:
            tree, env = self.block(body, env)
        except RecursionError:
            tree, env = (), None
            self.refused.append(((here[0], 0), "it is nested too deeply"))
        if env is not None and self.sig.result != NONE:
            if self.out is not None:
                try:
                    tree = (*tree, T.Return(self.result(env, self.node), at=here))
                except Refused as e:
                    self.refused.append((e.at, e.why))
            elif self.p.name in SCRIPT and self.sig.result[0] == "opt":
                self.refused.append(((here[0], 0), "it may end without a result, which is undefined and not null: write `return null`"))
            elif self.sig.result[0] != "opt":
                self.refused.append(((here[0], 0), f"it may end without a result, and its line says {say(self.sig.result)}"))
        if self.refused:
            return None
        params = tuple((p, None if t[0] == "opt" else KINDS[t[0]], "plain") for p, t in self.sig.params)
        return T.Function(self.fn, params, tree, False, frozenset(), {}, at=here, claims=Claims(self.sig), given=tuple(given))

    def last(self, body):
        """Where the last expression is the result: that expression as a `return`."""
        if not body:
            return body
        *front, s = body
        if s[0] == "do":
            return [*front, ("return", s[1], s[-1])]
        if s[0] == "if" and s[3]:
            return [*front, ("if", s[1], self.last(s[2]), self.last(s[3]), s[-1])]
        if s[0] == "try":
            return [*front, ("try", *(self.last(x) for x in s[1:-1]), s[-1])]
        return body

    # ---- statements
    def block(self, body, env):
        out = []
        for s in body:
            if env is None:                                    # nothing runs here
                break
            try:
                tree, env = getattr(self, "s_" + s[0])(s, dict(env))
                out += tree
            except Refused as e:
                self.refused.append((e.at, e.why))
                if s[0] in ("return", "stop", "break", "continue"):
                    env = None
        return tuple(out), env

    def s_set(self, s, env):
        _, target, e, kind, n = s
        if s[1][0] not in ("var", "index"):
            raise Refused(s[-1], f"a store into {short(target[-1])}" + (f". Name the field in the line, as in `{target[1][1]}: {{{target[2]}: int}}`" if target[0] == "method" and target[1][0] == "var" and target[1][1] in ("this", "self") else ""))
        if target[0] == "index":
            seq, i, elem = self.place_of(target, env)
            return [T.Assign((T.Item(seq, i, at=self.at(target[-1])),), self.give(e, env, elem, "the item"), at=self.at(n))], env
        x = target[1]
        if x in self.declared:
            t = self.declared[x]
            if t[0] in ("list", "map"):
                raise Refused(n, f"{x} is a {t[0]} parameter and gets another {t[0]}")
            tree = self.give(e, env, t, x)
        elif x == self.out:
            t = self.sig.result
            tree = self.give(e, env, t, "the result")
        else:
            tree, t = self.ex(e, env)
            if t == FLOAT or t == NONE:
                raise Refused(n, f"{x} is {say(t)}: only whole numbers, bools, texts and lists are read")
            if t[0] == "map":
                raise Refused(n, f"{x} would be another name for the same map")
            if t[0] == "list" and e[0] in ("var", "if"):
                raise Refused(n, f"{x} would be another name for the same list")
            if kind == ("exact",) and t[0] != "dec" and not whole(t):
                raise Refused(n, f"{x} is a decimal and gets {say(t)}")
            if t[0] == "dec" or x in self.scales or whole(t) and (kind == ("exact",) or declared.is_exact(self.p, self.kinds.get(x))):
                if not (t[0] == "dec" or whole(t)):
                    raise Refused(n, f"{x} is a decimal and gets {say(t)}")
                declared.exact(self.p, x, self.kinds.get(x), n)
                if kind and kind[0] == "int":
                    raise Refused(n, f"{x} is a whole number and gets a decimal: round it")
                if self.p.name == "cobol":                     # a PICTURE says how many decimals, and what fits
                    env[x] = t
                else:
                    tree, env[x] = decimals.store(self, x, tree, t, n)
                return [T.Assign((T.Name(x, "local", at=self.at(target[-1])),), tree, at=self.at(n))], env
            kind = declared.fits(x, self.kinds[x], t, n, LIT, whole) if x in self.kinds else kind
            if kind and t[0] in ("lit", "int", "must"):
                if t[0] == "lit" and not limits(kind)[0] <= self.constant(e, limits(kind)[0]) <= limits(kind)[1] or t[0] != "lit" and not self.wide(t, kind):
                    raise Refused(n, f"{x} is narrower than what it gets")
                t = kind if t[0] != "must" else (*t[:3], *kind[1:])
            elif t == LIT and self.p.name == "blood" and x not in self.inferred:
                raise Refused(n, f"nothing says which whole number {text(target[-1])} is: `let {text(target[-1])}: i64`")
            elif t == LIT:                                     # r := 'a' + 1 is a rune in Go
                t = ("int", 32, True) if self.p.name == "go" and any(c.type == "rune_literal" for c in walk(e[-1])) else self.inferred.get(x, self.p.int) if not self.p.infers or self.p.name in ("rust", "blood") else ("int", None, True)
            old = env.get(x)
            if old and whole(old) and whole(t) and old[-2] is not None and not kind:
                if t[-2] is not None and not self.wide(t, old):
                    raise Refused(n, f"{x} is narrower than what it gets")
                t = (*t[:-2], *old[-2:])
        env[x] = t if x not in self.declared else self.narrow(t, e, env)
        return [T.Assign((T.Name(x, "local", at=self.at(target[-1])),), tree, at=self.at(n))], env

    def constant(self, e, other):
        return e[1] if e[0] == "int" else other

    def narrow(self, t, e, env):
        """A parameter that may be missing and gets a value is not missing afterwards."""
        return t[1] if t[0] == "opt" and e[0] not in ("none", "var", "if", "call") else t

    def s_aug(self, s, env):
        _, target, op, e, n = s
        return self.s_set(("set", target, ("bin", op, target, e, n), None, n), env)

    def s_push(self, s, env):
        _, xs, item, n = s
        seq, t = self.ex(xs, env)
        if xs[0] != "var" or t[0] != "list":
            raise Refused(n, short(n))
        if self.sig.sizes.get(xs[1]):
            raise Refused(n, f"{xs[1]} has a fixed place")
        other = next((q for q, s_ in self.sig.params if s_[0] == "list" and q != xs[1]), None)
        if xs[1] in dict(self.sig.params) and other and self.p.name not in ("go", "swift", "php", "rust", "zig"):
            raise Refused(n, f"{xs[1]} and {other} may be the same list, and then both get longer")
        return [T.Do(T.Method(seq, "append", (self.give(item, env, t[1], "the item"),), at=self.at(n)), at=self.at(n))], env

    def s_if(self, s, env):
        _, c, then, other, n = s
        tree, yes, no = self.cond(c, env)
        a, ea = self.block(then, yes)
        b, eb = self.block(other, no)
        return [T.If(tree, a, b, at=self.at(n))], self.join(ea, eb)

    lost = frozenset()

    def s_try(self, s, env):
        """Nobody knows how far the body came when it is caught, so a handler knows nothing of what the body sets."""
        _, body, *handlers, n = s
        inner, after = self.block(body, env)
        known = {x: t for x, t in env.items() if x not in assigned(body) and x not in pushed(body)}
        out = []
        self.lost, before = self.lost | (env.keys() - known.keys()), self.lost
        for h in handlers:
            tree, e = self.block(h, known)
            out.append(((), None, tree))
            after = self.join(after, e)
        self.lost = before
        return [T.Try(inner, tuple(out), (), (), at=self.at(n))], after

    def s_caught(self, s, env):
        _, names, n = s
        for x in names:
            if x in env or x in self.declared or x in self.sig.records:
                raise Refused(n, f"{x} is a name of this function already")
        return [], env

    def join(self, a, b):
        if a is None or b is None:
            return b if a is None else a
        return {x: t for x in a.keys() & b.keys() if (t := both(a[x], b[x])) is not None}

    def around(self, body, env):
        """The types that hold at the head of a loop, however often it has run."""
        env = dict(env)
        for x in assigned(body) & env.keys():
            env[x] = self.declared.get(x, self.sig.result if x == self.out else ("int", *env[x][-2:]) if env[x][0] == "must" else env[x])
        self.heads.append(env)
        self.moved.append(assigned(body))
        return env

    def s_while(self, s, env):
        _, c, body, step, n = s
        env = self.around([*body, *step], env)
        tree, yes, no = self.cond(c, env)
        self.steps.append(step)
        inner, after = self.block(body, yes)
        self.steps.pop()
        if step and after is not None:
            more, after = self.block(step, after)
            inner += more
        self.same(env, after, n)
        self.heads.pop(), self.moved.pop()
        out = no
        if c[:2] == ("bool", True):
            out = env if any(x[0] == "break" for x in flat(body)) else None
        elif any(x[0] == "break" for x in flat(body)):
            out = env
        return [T.While(tree, inner, (), at=self.at(n))], out

    def same(self, env, after, n):
        """Each variable has to be again what the head of the loop takes it for, also where a break or continue leaves."""
        for x in env if after is not None else ():
            if x in after and after[x] != env[x] and x in self.moved[-1] and not (whole(env[x]) and whole(after[x])) and not (env[x][0] == after[x][0] == "dec") and both(env[x], after[x]) != env[x]:
                raise Refused(n, f"{x} changes its type in the loop: it is {say(env[x])} before, and {say(after[x])} here")
            if x not in after or whole(env[x]) and env[x][0] == "must" and after[x] != env[x] and x not in self.declared:
                raise Refused(n, f"{x} changes its type in the loop")

    def s_range(self, s, env):
        _, x, low, high, inside, body, n = s
        if x in assigned(body):
            raise Refused(n, f"{x} is changed inside its own loop")
        a, ta = self.ex(low, env)
        b, tb = self.ex(high, env)
        if not whole(ta) or not whole(tb):
            raise Refused(n, "a loop over something else than whole numbers")
        if inside:
            b = T.Op("add", b, T.Const(1, at=self.at(n)), at=self.at(n))
        t = self.widen(ta, tb, n)
        if k := declared.fits(x, self.kinds.get(x), t, n, LIT, whole):
            if t != LIT and not self.wide(t, k):
                raise Refused(n, f"{x} is narrower than what it runs over")
            t = k
        env = self.around(body, env)
        self.steps.append([])
        inner, after = self.block(body, {**env, x: self.p.int if t == LIT else base(t)})
        self.steps.pop()
        self.same(env, after, n)
        self.heads.pop(), self.moved.pop()
        env = {k: t for k, t in env.items() if k != x}
        return [T.For(T.Name(x, "local", at=self.at(n)), T.Prim("range", (a, b), at=self.at(n)), inner, (), at=self.at(n))], env

    def s_each(self, s, env):
        _, x, e, body, n = s
        seq, t = self.ex(e, env)
        if t[0] != "list" or x in assigned(body):
            raise Refused(n, f"the loop {short(n)}")
        if e[0] == "var" and any(y[0] in ("push", "do") or self.reaches(y, {**env, x: t[1]}, body) for y in every(body)):
            raise Refused(n, "the list may change while the loop runs over it")
        if (k := declared.fits(x, self.kinds.get(x), t[1], n, LIT, whole)) and whole(t[1]) and tuple(k[-2:]) != tuple(t[1][-2:]):
            raise Refused(n, f"{x} is declared as another type than the items of the list")
        env = self.around(body, env)
        self.steps.append([])
        inner, after = self.block(body, {**env, x: t[1]})
        self.steps.pop()
        self.same(env, after, n)
        self.heads.pop(), self.moved.pop()
        env = {k: t for k, t in env.items() if k != x}
        at = self.at(n)
        if e[0] == "var" and isinstance(seq, T.Name):          # by its places: a counter in the loop is held against the length
            i = T.Name(f"{x} at", "local", at=at)
            size = refine.Known(T.Prim("len", (seq,), at=at), "a length", (("ge", 0), ("le", LONGEST)), at=at)
            first = T.Assign((T.Name(x, "local", at=at),), T.Item(seq, i, at=at), at=at)
            return [T.For(i, T.Prim("range", (T.Const(0, at=at), size), at=at), type(inner)([first, *inner]), (), at=at)], env
        return [T.For(T.Name(x, "local", at=at), seq, inner, (), at=at)], env

    def result(self, env, n):
        if self.out is None:
            raise Refused(n, "it returns without a value")
        if self.out not in env:
            raise Refused(n, "the result may not be set here")
        return self.read(self.out, env[self.out], n)

    def s_return(self, s, env):
        _, e, n = s
        want = self.sig.result
        if want == NONE:
            if e is not None and e[0] != "none":
                raise Refused(n, "it gives a value, and its line has no `->`")
            return [T.Return(T.Const(None, at=self.at(n)), at=self.at(n))], None
        if e is None:
            if want[0] == "opt" and self.p.name in SCRIPT:
                raise Refused(n, "it gives undefined here, which is not null: write `return null`")
            return [T.Return(T.Const(None, at=self.at(n)) if want[0] == "opt" else self.result(env, n), at=self.at(n))], None
        return [T.Return(self.give(e, env, want, "the result"), at=self.at(n))], None

    def s_break(self, s, env):
        if self.heads:
            self.same(self.heads[-1], env, s[-1])
        return [T.Break(at=self.at(s[-1]))], None

    def s_continue(self, s, env):
        step = self.steps[-1] if self.steps else []
        more, after = self.block(step, env)
        if self.heads:
            self.same(self.heads[-1], after, s[-1])
        return [*more, T.Continue(at=self.at(s[-1]))], None

    def s_stop(self, s, env):
        return [T.Raise((), at=self.at(s[-1]))], None

    def s_do(self, s, env):
        _, e, n = s
        if e[0] != "call":
            raise Refused(n, short(n))
        return [T.Do(self.ex(e, env)[0], at=self.at(n))], env

    # ---- conditions: (tree, the types if it holds, the types if not)
    def cond(self, e, env):
        n, at = e[-1], self.at(e[-1])
        if e[0] in ("and", "or"):
            a, y1, n1 = self.cond(e[1], env)
            b, y2, n2 = self.cond(e[2], y1 if e[0] == "and" else n1)
            tree = T.Logic("and_value" if e[0] == "and" else "or_value", (a, b), at=at)
            return (tree, y2, self.join(n1, n2)) if e[0] == "and" else (tree, self.join(y1, y2), n2)
        if e[0] == "un" and e[1] == "!":
            a, yes, no = self.cond(e[2], env)
            return T.Un("not", a, at=at), no, yes
        if e[0] == "bin" and e[1] in ("==", "!=") and ("none" in (e[2][0], e[3][0])):
            x = e[3] if e[2][0] == "none" else e[2]
            t = env.get(x[1]) if x[0] == "var" else None
            if t is None and self.of_record(x):                # this.owner == null
                x = ("var", f"{x[1][1]}__{x[2]}", x[-1])
                t = env.get(x[1])
            if t == ANY:                                       # nothing is known of it before or after
                if self.p.name not in SAME and not (self.p.name == "python" and any(c.type in ("is", "is not") for c in e[-1].children)):
                    raise Refused(e[-1], f"{short(e[-1])}: a class may have its own way to answer this" + (": write `is None`" if self.p.name == "python" else ""))
                return T.Cmp(T.Name(x[1], "local", at=at), ("same" if e[1] == "==" else "notsame",), (T.Const(None, at=at),), at=at), dict(env), dict(env)
            if t is None and (tree := maps.against_nothing(self, e, env)) is not None:
                return tree, dict(env), dict(env)
            if t is None or t[0] != "opt":
                raise Refused(n, f"{short(n)}: it is never missing")
            sign = {c.type for c in n.children}
            if self.p.name == "php" and sign & {"==", "!=", "<>"}:
                raise Refused(n, f"{short(n)}: in PHP this holds for 0 and \"\" too: write === or !==")
            if sign & {"===", "!=="} and (x[1] in self.loose or self.p.name == "javascript" and (x[1] in self.declared)):
                raise Refused(n, f"{short(n)}: it may be undefined, which is not null: write == null or != null")
            tree = T.Cmp(T.Name(x[1], "local", at=at), ("same" if e[1] == "==" else "notsame",), (T.Const(None, at=at),), at=at)
            there, gone = {**env, x[1]: t[1]}, dict(env)
            return (tree, gone, there) if e[1] == "==" else (tree, there, gone)
        tree, t = self.ex(e, env)
        if t != BOOL:
            raise Refused(n, f"{short(n)} is used as a condition and is {say(t)}: write the comparison")
        if not isinstance(tree, (T.Cmp, T.Logic, T.Un)):
            tree = T.Prim("truth", (tree,), at=at)
        return tree, dict(env), dict(env)

    # ---- expressions: (tree, type)
    def read(self, x, t, n):
        return self.known(T.Name(x, "local", at=self.at(n)), t, n)

    def known(self, e, t, n):
        if t[0] == "dec":
            return refine.Known(e, t[1], t[2], at=self.at(n)) if t[2] else e
        if t[0] == "must":
            return refine.Known(e, t[1], t[2], at=self.at(n))
        if t[0] == "int" and t[1] is not None:
            lo, hi = limits(t)
            return refine.Known(e, f"a {t[1]}-bit number", (("ge", lo), ("le", hi)), at=self.at(n))
        return e

    def ex(self, e, env):
        return getattr(self, "e_" + e[0])(e, env)

    def e_int(self, e, env):
        return T.Const(e[1], at=self.at(e[-1])), self.literal(e)

    def literal(self, e):
        """The type of a number that is written out: LIT where it takes the one that it is put in."""
        if self.p.name in ("java", "csharp") and hasattr(e[-1], "type") and e[-1].type == "character_literal":
            return ("int", 16, False)
        if self.p.name in FITS_IN or self.p.int[1] != 32:
            return LIT
        said = re.fullmatch(r"-?\s*(0[xX][0-9a-fA-F_']+|[0-9_']+)([uUlL]*)", text(e[-1]).strip()) if hasattr(e[-1], "start_byte") else None
        ends = said[2].lower() if said and self.p.name != "r" else ""              # R's 5L is its usual whole number
        low, high = limits(self.p.int)
        if ends:
            t = ("int", 64 if "l" in ends or abs(e[1]) >> 32 else 32, "u" not in ends)
        elif low <= e[1] <= high:
            return LIT
        elif said and said[1][:2] in ("0x", "0X") and self.p.name not in ("kotlin", "powershell"):
            raise Refused(e[-1], f"the number {said[0]}: in {self.p.title} it does not fit an int, and may be negative or unsigned. Write it with a suffix, or in decimal")
        else:
            t = ("int", 64, True)
        if not limits(t)[0] <= e[1] <= limits(t)[1]:
            raise Refused(e[-1], f"the number {e[1]} does not fit")
        return t

    def e_dec(self, e, env):
        return decimals.made(self, e, env)

    def e_bool(self, e, env):
        return T.Const(e[1], at=self.at(e[-1])), BOOL

    def e_text(self, e, env):
        """What a text says is known where it is written plainly. With an escape, or a letter that takes more than one
        place, it is some text: `"a"` and `'a'` are the same one, and "\\n" is no two letters."""
        at = self.at(e[-1])
        m = re.fullmatch(r"([\"'`])((?:(?!\1)[ -\[\]-~])*)\1", e[1]) if type(e[1]) is str else None
        if m and "$" not in m[2] and "#{" not in m[2]:
            return T.Const(m[2], at=at), TEXT
        return T.Make("text", (T.Const("", at=at),), at=at), TEXT

    def e_format(self, e, env):
        parts = []
        for x in e[1]:
            v, t = self.ex(x, env)
            self.no_character(t, e[-1])
            if not (whole(t) or t in (BOOL, TEXT)):            # an object's own way of being written may fail
                raise Refused(e[-1], f"{short(e[-1])}: {say(t)} put into a text")
            parts.append(v)
        return T.Make("text", tuple(parts), at=self.at(e[-1])), TEXT

    def no_character(self, t, n):
        """'a' in a text is an a, and as a number it is 97: the shared tree does not tell them apart, and a translation would write 97."""
        if self.p.name in ("java", "csharp") and whole(t) and t[-2:] == (16, False):
            raise Refused(n, f"{short(n)}: a character put into a text")

    def e_none(self, e, env):
        return T.Const(None, at=self.at(e[-1])), NONE

    def e_var(self, e, env):
        if e[1] not in env:
            if e[1] in self.p.known:
                return self.e_call(("call", e[1], (), e[-1]), env)
            if e[1] in self.lost:
                raise Refused(e[-1], f"{e[1]} is set in the try, and nobody knows how far that came")
            raise Refused(e[-1], f"{e[1]} is not set here on every path, or it is no name of this function")
        return self.read(e[1], env[e[1]], e[-1]), env[e[1]]

    def e_list(self, e, env):
        n, got = e[-1], [self.ex(x, env) for x in e[1]]
        ts = {base(t) for _, t in got}
        t = next(iter(ts - {LIT}), self.p.int)
        if ts - {LIT, t} or t[0] in ("list", "none", "float", "opt", "map"):
            raise Refused(n, f"the list {short(n)}")
        return T.Make("list", tuple(x for x, _ in got), at=self.at(n)), ("list", t)

    def e_if(self, e, env):
        c, yes, no = self.cond(e[1], env)
        (a, s), (b, t) = self.ex(e[2], yes), self.ex(e[3], no)
        if whole(s) and whole(t):
            r = self.widen(s, t, e[-1])
            if self.p.name in ("java", "csharp"):              # c ? 'a' : 'b' is a character, and c ? 'a' : 0 is one too
                if LIT in (s, t) and s != t and (s if t == LIT else t)[-2] < 32:
                    raise Refused(e[-1], f"{short(e[-1])}: how wide this is depends on the number that stands there: use an if")
                r = base(s) if base(s) == base(t) else r
        elif "dec" in (s[0], t[0]):
            (a, i), (b, j) = decimals.value(self, e[2], yes), decimals.value(self, e[3], no)
            a, b, r = decimals.raised(self, a, i, max(i, j), e[-1]), decimals.raised(self, b, j, max(i, j), e[-1]), decimals.plain(max(i, j))
        elif s == t and s[0] not in ("list", "map"):
            r = s
        else:
            raise Refused(e[-1], f"{short(e[-1])} is of two types")
        return T.Choose(c, a, b, at=self.at(e[-1])), r

    def e_maybe(self, e, env):
        return maps.maybe(self, e, env)

    def e_sure(self, e, env):
        return maps.sure(self, e, env)

    def e_inside(self, e, env):
        return maps.inside(self, e, env)

    def e_and(self, e, env):
        return self.cond(e, env)[0], BOOL

    e_or = e_and

    def e_store(self, e, env):
        """COBOL: a number on its way into a PICTURE. Decimals are cut off, and nothing else may be lost."""
        _, it, how, x, n = e
        shown, low, high, bits = it.shown, it.low, it.high, it.bits
        tree, t = self.ex(x, env)
        if it.scale or how == "up" or t[0] == "dec" or isinstance(tree, tuple) and tree[0] == "ratio":
            return decimals.stored(self, it, how, tree, t, n)
        if t == FLOAT and tree[0] == "quotient":
            tree, t = self.divide("trunc", *tree[1:])
        if not whole(t):
            raise Refused(n, f"{short(n)} is {say(t)}, and a whole number is needed")
        lo, hi = between(tree)
        if None not in (lo, hi) and low <= lo and hi <= high:
            return tree, ("int", bits, True)
        return refine.Meets(tree, shown, (("ge", low), ("le", high)), at=self.at(n)), ("int", bits, True)

    def e_un(self, e, env):
        if e[1] == "!":
            return self.cond(e, env)[0], BOOL
        if e[1] == "-" and decimals.is_dec(self, e[2], env):
            a, s = decimals.value(self, e[2], env)
            return T.Un("neg", a, at=self.at(e[-1])), decimals.plain(s)
        a, t = self.number(e[2], env)
        if e[1] == "-":
            if self.p.name == "csharp" and t[0] in ("int", "must") and not t[-1]:
                raise Refused(e[-1], f"{short(e[-1])}: minus an unsigned number is a long there: convert it first")
            if t == LIT and self.p.name == "blood":
                raise Refused(e[-1], f"{short(e[-1])}: nothing says which whole number this is: say the type, as in `5i64`")
            return self.fit(T.Un("neg", a, at=self.at(e[-1])), self.promote(t), e[-1])
        raise Refused(e[-1], short(e[-1]))

    def number(self, e, env):
        a, t = self.ex(e, env)
        if not whole(t):
            if t[0] == "opt":
                raise Refused(e[-1], f"{short(e[-1])} may be missing: test it first")
            raise Refused(e[-1], f"{short(e[-1])} is {say(t)}, and a whole number is needed")
        return a, t

    def promote(self, t):
        t = base(t)
        return ("int", self.p.promote, True) if t != LIT and t[1] is not None and self.p.promote > t[1] else t

    def wide(self, a, b):
        """Does every number of type a fit in b?"""
        if a[-2] is None or b[-2] is None:
            return True
        (l1, h1), (l2, h2) = limits(a), limits(b)
        return l2 <= l1 and h1 <= h2

    def widen(self, a, b, n):
        a, b = self.promote(a), self.promote(b)
        if a == LIT or b == LIT:
            return b if a == LIT else a
        if a[1] is None or b[1] is None:
            return a if b[1] is None else b
        if a[2] != b[2]:
            raise Refused(n, f"{short(n)}: a signed and an unsigned number: convert one")
        return a if a[1] >= b[1] else b

    def fit(self, tree, t, n):
        """(the result of an operation in the language's own numbers, its type)."""
        if t == LIT:
            t = self.p.int
        if t[1] is None:
            t = ("int", self.p.int[1], True)
            wide = ("int", None, True)
        else:
            wide = t
        if self.p.int[1] is None:
            return tree, wide
        how = self.p.over if t[2] else self.p.over_unsigned
        lo, hi = between(tree)
        if how == "wrap" and None not in (lo, hi) and limits(t)[0] <= lo and hi <= limits(t)[1]:
            return tree, wide                                  # its types say that it fits
        if self.p.least is not None:                           # R: the lowest pattern of bits means NA, no number
            tree = refine.Meets(tree, "number of the language", (("ge", self.p.least),), at=self.at(n))
        return (T.Wrap if how == "wrap" else T.Fits)(t[1], t[2], tree, at=self.at(n)), wide

    def e_bin(self, e, env):
        if self.p.name == "java" and e[0] == "bin" and e[1] in ("==", "!=") and all(x[0] == "var" and self.declared.get(x[1], ("",))[0] == "opt" for x in e[2:4]):
            raise Refused(e[-1], f"{short(e[-1])}: this asks whether they are the same object, not the same number")
        _, op, l, r, n = e
        at = self.at(n)
        if (got := decimals.binary(self, e, env)) is not None:
            return got
        if op in ("==", "!=") and l[0] == "call" and self.p.known.get(l[1]) == "compare3" and len(l[2]) == 2 and r[0] == "int" and r[1] == 0:
            return self.e_bin(("bin", "same" if op == "==" else "differs", *l[2], n), env)          # strcmp(a, b) == 0
        if op in ("same", "differs", "join") or op == "*" and self.p.name == "julia":
            (a, s), (b, t) = self.ex(l, env), self.ex(r, env)
            if op in ("same", "differs"):
                if not s == t == TEXT:
                    raise Refused(n, f"{short(n)}: {say(s)} and {say(t)}")
                return T.Cmp(a, ("eq" if op == "same" else "ne",), (b,), at=at), BOOL
            if op == "join" or TEXT in (s, t):
                # PHP, Lua and Perl write a whole number out by themselves; Julia's * takes two texts only
                if not all(x == TEXT or op == "join" and whole(x) for x in (s, t)):
                    raise Refused(n, f"{short(n)}: {say(s)} and {say(t)}")
                return T.Make("text", (a, b), at=at), TEXT
        if op in ("==", "!=") and "none" in (l[0], r[0]):
            return self.cond(e, env)[0], BOOL
        if op in BACK:
            if self.p.name == "java" and op in ("==", "!=") and maps.boxed(self, l, env) and maps.boxed(self, r, env):
                raise Refused(n, f"{short(n)}: this asks whether two objects are the same one, not whether their values are equal. Put one of them in an int first")
            (a, s), (b, t) = self.ex(l, env), self.ex(r, env)
            if whole(s) and whole(t):
                if s != LIT and t != LIT:
                    self.widen(s, t, n)
                elif (x := s if t == LIT else t) != LIT and x[-2] is not None and not x[-1] and self.constant(r if t == LIT else l, 0) < 0:
                    raise Refused(n, f"{short(n)}: a negative number and an unsigned one")
            elif not (s == t == BOOL or s == t == TEXT and self.p.text_equal) or op not in ("==", "!="):
                raise Refused(n, f"{short(n)}: {say(s)} and {say(t)}" + (" may be missing: test it first" if "opt" in (s[0], t[0]) else ""))
            if s == t == TEXT and self.p.name in OWN_EQUAL:    # what it says does not settle whether the language calls it equal
                a, b = (T.Make("text", (x,), at=at) for x in (a, b))
            return T.Cmp(a, (BACK[op],), (b,), at=at), BOOL
        if op == "+":
            (a, s), (b, t) = self.ex(l, env), self.ex(r, env)
            if TEXT in (s, t):
                self.no_character(t if s == TEXT else s, n)
            if TEXT in (s, t):                                 # joined; with a number too, where the language writes it out by itself
                other = t if s == TEXT else s
                if other != TEXT and not (self.p.name in JOINS and (whole(other) or other == BOOL)):
                    raise Refused(n, f"{short(n)}: {say(s)} and {say(t)}")
                return T.Make("text", (a, b), at=at), TEXT
        (a, s), (b, t) = self.number(l, env), self.number(r, env)
        if self.p.name == "csharp" and any(x[0] in ("int", "must") and x[-2] == 32 and not x[-1] and y == LIT and (between(c)[0] is None or between(c)[0] < 0) for x, y, c in ((s, t, b), (t, s, a))):
            raise Refused(n, f"{short(n)}: a uint and a negative number make a long there: convert it first")
        if self.p.name == "blood" and s == t == LIT and op in ("+", "-", "*", "/", "%", "<<", ">>"):
            raise Refused(n, f"{short(n)}: nothing says which whole numbers these are: say the type of one, as in `5i64`")
        if op in ("+", "-", "*"):
            if s == t == LIT and isinstance(a, T.Const) and isinstance(b, T.Const):
                v = {"+": a.v + b.v, "-": a.v - b.v, "*": a.v * b.v}[op]
                if self.p.name in FITS_IN or self.p.int[1] is None or limits(self.p.int)[0] <= v <= limits(self.p.int)[1]:
                    return T.Const(v, at=at), LIT                      # else it is counted in the language's int, and does not fit there
            if op == "-" and self.p.name == "clojure" and (between(b)[0] is None or between(b)[0] <= limits(self.p.int)[0]):
                b = T.Un("neg", T.Fits(64, True, T.Un("neg", b, at=at), at=at), at=at)      # it adds -b, and the least number has none
            return self.fit(T.Op({"+": "add", "-": "sub", "*": "mul"}[op], a, b, at=at), self.widen(s, t, n), n)
        if op == "+!":                                         # it stops when it does not fit, also where + goes round (folds.py)
            w = self.widen(s, t, n)
            w = self.p.int if w == LIT else self.promote(w)
            return T.Fits(w[1], w[2], T.Op("add", a, b, at=at), at=at), w
        if op in ("/", "%", "//"):
            return self.divide(self.p.division.get(op), a, b, self.widen(s, t, n), n, self.has_call(l) or self.has_call(r))
        if op in ("<<", ">>") and self.p.shift != "refuse":
            w = self.promote(s) if s != LIT else ("int", *t[-2:]) if self.p.name == "blood" else self.p.int
            bits = w[1] or self.p.int[1]
            b = T.Op("bitand", b, T.Const(bits - 1, at=at), at=at) if self.p.shift == "mask" else T.Fits(bits.bit_length() - 1, False, b, "shift", at=at) if self.p.shift == "within" else b
            if op == ">>":
                return T.Op("ashr", a, b, at=at), w
            if self.p.over == "wrap":
                return self.fit(T.Op("shl", a, b, at=at), w, n)
            return T.Fits(bits - 1, False, T.Op("shl", a, b, at=at), at=at), w
        raise Refused(n, f"{short(n)}: the operator {op}")

    def divide(self, how, a, b, t, n, twice=False):
        """how: trunc, floor or float for a quotient; truncmod or floormod for a rest."""
        at = self.at(n)
        if how == "float":
            return ("quotient", a, b, t, n, twice), FLOAT
        if how is None:
            raise Refused(n, f"{short(n)}: this division")
        zero = lambda op, x, c: T.Cmp(x, (op,), (T.Const(c, at=at),), at=at)
        if how == "euclid":                                    # never negative: the rest of a division by |b|
            if twice:
                raise Refused(n, f"{short(n)}: a call inside a division: give its result a name first")
            tree = T.Choose(zero("lt", b, 0), T.Op("floormod", a, T.Un("neg", b, at=at), at=at), T.Op("floormod", a, b, at=at), at=at)
            return (tree if not isinstance(b, T.Const) else T.Op("floormod", a, T.Const(abs(b.v), at=at), at=at)), t if t != LIT else self.p.int
        if how in ("floor", "floormod"):
            tree = signs(T.Op("floordiv" if how == "floor" else "floormod", a, b, at=at), at)
        else:
            tree = T.Op("truncdiv" if how == "trunc" else "truncmod", a, b, at=at)
            if (between(a)[0] or -1) >= 0 and (between(b)[0] or 0) > 0 or between(a)[0] == 0 and (between(b)[0] or 0) > 0:
                tree = signs(T.Op("floordiv" if how == "trunc" else "floormod", a, b, at=at), at)
            elif not twice:                                    # the two ways of rounding agree here, and more is known of the first
                tree = T.Choose(T.Logic("and_value", (zero("ge", a, 0), zero("gt", b, 0)), at=at), within(T.Op("floordiv" if how == "trunc" else "floormod", a, b, at=at), at), tree, at=at)
        w = t if t != LIT and t[1] is not None else self.p.int
        rest = how in ("floormod", "truncmod")
        if ("%" if rest else "/") in self.p.edge and w[1] is not None and w[2] and not (isinstance(b, T.Const) and b.v != -1) \
                and not (between(b)[0] or -1) >= 0 and between(b)[0] != 0 and not (between(a)[0] is not None and between(a)[0] > limits(w)[0]):
            if twice:
                raise Refused(n, f"{short(n)}: a call inside a division: give its result a name first")
            minus = T.Fits(w[1], w[2], T.Un("neg", a, at=at), at=at)      # the least number by -1 stops the program, also for the rest
            return T.Choose(zero("eq", b, -1), T.Op("floormod", minus, T.Const(1, at=at), at=at) if rest else minus, tree, at=at), t if t != LIT else self.p.int
        if rest or self.p.int[1] is None or isinstance(b, T.Const) and b.v != -1 or (between(b)[0] or -1) >= 0 or between(b)[0] == 0:
            return tree, t if t != LIT else self.p.int
        if (self.p.over if t[-1] or t == LIT else "wrap") == "wrap":
            return self.fit(tree, t, n)
        if twice:
            raise Refused(n, f"{short(n)}: a call inside a division: give its result a name first")
        w = t if t != LIT and t[1] is not None else self.p.int  # the least number divided by -1 does not fit
        return T.Choose(zero("eq", b, -1), T.Fits(w[1], w[2], T.Un("neg", a, at=at), at=at), tree, at=at), t if t != LIT else self.p.int

    def place_of(self, e, env):
        seq, t = self.ex(e[1], env)
        if t[0] == "map":
            raise Refused(e[-1], f"{short(e[-1])}: a map is only read, not changed")
        i, ti = self.number(e[2], env)
        if t[0] != "list":
            raise Refused(e[-1], f"{short(e[-1])}: an item of {say(t)}")
        if self.p.base:
            i = T.Op("sub", i, T.Const(self.p.base, at=self.at(e[-1])), at=self.at(e[-1]))
        return seq, i, t[1]

    def e_index(self, e, env):
        if (got := maps.read(self, e, env)) is not None:
            return got
        if self.p.name in ("go", "csharp") and (seq := self.ex(e[1], env))[1] == TEXT:       # s[i]: a byte in Go, and a character in C#
            w = ("int", 8, False) if self.p.name == "go" else ("int", 16, False)
            item = T.Typed(T.Item(seq[0], self.number(e[2], env)[0], at=self.at(e[-1])), (ty(w), (("declared", "what a text is made of"),)), at=self.at(e[-1]))
            return self.known(item, w, e[-1]), w
        seq, i, t = self.place_of(e, env)
        item = T.Typed(T.Item(seq, i, at=self.at(e[-1])), (ty(t), (("declared", f"the items of the list are {say(t)}"),)), at=self.at(e[-1]))
        return self.known(item, t, e[-1]), t

    def e_method(self, e, env):
        _, x, name, args, n = e
        if self.of_record(e):                                  # a field that the line declares, read
            if name not in dict(self.sig.records[x[1]]):
                raise Refused(n, f"{x[1]} has no field {name} in its line")
            return self.e_var(("var", f"{x[1]}__{name}", n), env)
        if (got := maps.read(self, e, env)) is not None or (got := decimals.method(self, e, env)) is not None:
            return got
        if self.p.name == "java" and name == "equals" and len(args) == 1:
            return self.e_bin(("bin", "same", x, args[0], n), env)
        how = self.p.methods.get(name)
        if how is None and x[0] == "var" and x[1] in env:
            raise Refused(n, f"{short(n)}: the checker does not know .{name}")
        if how is None and self.p.name not in BARE and (isinstance(args, Field) or not args and not text(n).rstrip().endswith((")", "]"))):
            raise Refused(n, f"{short(n)}: a field. Name it in the line, as in `{x[1]}: {{{name}: int}}`" if x[0] == "var" and x[1] in ("this", "self") else f"{short(n)}: a field")
        if how is None:                                        # a module or a class before a function's name: the resolver sees that it lies there
            return self.e_call(("call", path(x, name, n), args, n), env)
        return self.built(how, (x, *args), n, env)

    def e_call(self, e, env):
        _, name, args, n = e
        if (got := maps.read(self, e, env)) is not None or (got := decimals.call(self, name, args, env, n)) is not None:
            return got
        if self.p.known.get(name) == "sametext" and len(args) >= 2:          # strcmp of MATLAB; std.mem.eql of Zig, after the type
            return self.e_bin(("bin", "same", *args[-2:], n), env)
        if self.p.known.get(name) == "jointext" and len(args) == 2:
            return self.e_bin(("bin", "join", *args, n), env)
        if name in self.p.known:
            return self.built(self.p.known[name], args, n, env)
        if self.p.calls_index and name in env and len(args) == 1:
            return self.e_index(("index", ("var", name, n), args[0], n), env)
        unit, sig = self.resolve(name, n)
        if sig.receiver:                                       # a method of this very object: it gets the fields as they are now
            mine = name.split(".")[:-1] in ([], ["this"], ["self"], [self.sig.receiver]) and self.sig.receiver
            have = dict(self.sig.records.get(self.sig.receiver, ()))
            if not mine or not all(f in have for f, _ in sig.records[sig.receiver]):
                raise Refused(n, f"{name}() reads fields of its object: call it on `{sig.receiver}`, from a method whose line names those fields too")
            args = (("var", self.sig.receiver, n), *args)
        if self.sig.records and not self.resolve.steady(name, n):
            raise Refused(n, f"{name}(), or something below it, may set a field, and this function goes by what its line says of some")
        if sig.records:                                        # a record is handed on field by field, and each is shown to fit
            if len(args) != len(sig.shape_of):
                raise Refused(n, f"{name} takes {len(sig.shape_of)} arguments, and gets {len(args)}")
            if sig.trusted:
                raise Refused(n, f"{name}() is not checked and takes a record, whose fields it could change")
            spread = []
            for (p, t), a in zip(sig.shape_of, args):
                if t[0] != "record":
                    spread.append(a)
                    continue
                have = dict(self.sig.records.get(a[1], ())) if a[0] == "var" else {}
                if not all(f in have for f, _ in sig.records[p]):
                    raise Refused(n, f"{name}() takes a record as {p}: hand it a record parameter that has its fields")
                spread += [("var", f"{a[1]}__{f}", a[-1]) for f, _ in sig.records[p]]
            args = spread
        if len(args) != len(sig.params):
            raise Refused(n, f"{name} takes {len(sig.params)} arguments, and gets {len(args)}")
        reads, at = [], self.at(n)
        for (p, t), a in zip(sig.params, args):
            x = self.give(a, env, t, p)
            if p in sig.sizes:
                size = sig.sizes[p]
                many = T.Const(size, at=at) if type(size) is int else self.ex(args[[q for q, _ in sig.params].index(size)], env)[0]
                x = T.Reslice(x, T.Const(0, at=at), many, None, at=self.at(a[-1]))
            reads.append(x)
        self.calls[unit] = None
        r = sig.result
        claim = (ty(r), (("declared", f"{name} gives {say(r)}"),))
        return self.known(T.Call(unit, tuple(reads), "a function with a baby line", f"the result of {name}", claim=claim, at=at), r, n), r

    def built(self, how, args, n, env):
        """What the language's own functions do, by the table."""
        at = self.at(n)
        one = lambda: self.number(args[0], env)
        if how in ("len", "last") and len(args) == 1:
            seq, t = self.ex(args[0], env)
            if t[0] != "list" and not (t[0] == "map" and how == "len" or t[0] == "text" and self.p.name in MEASURED and how == "len"):
                raise Refused(n, f"{short(n)}: the length of {say(t)}")
            size = refine.Known(T.Prim("len", (seq,), at=at), "a length", (("ge", 0), ("le", LONGEST)), at=at)
            return (size if how == "len" else T.Op("sub", size, T.Const(1, at=at), at=at)), self.p.len
        if how in ("empty", "filled") and len(args) == 1:
            size, _ = self.built("len", args, n, env)
            return T.Cmp(size, ("eq" if how == "empty" else "ne",), (T.Const(0, at=at),), at=at), BOOL
        if how == "charat" and len(args) == 2:
            seq, t = self.ex(args[0], env)
            if t != TEXT:
                raise Refused(n, f"{short(n)}: a character of {say(t)}")
            i, _ = self.number(args[1], env)
            return self.known(T.Typed(T.Item(seq, i, at=at), (ty(("int", 16, False)), (("declared", "a character is a number from 0 to 65535"),)), at=at), ("int", 16, False), n), ("int", 16, False)
        if how in ("trunc", "floor", "ceil") and len(args) == 1:
            q, t = self.ex(args[0], env)
            if t == FLOAT and q[0] == "quotient" and how == "ceil":
                _, a, b, t, m, twice = q                       # a / b rounded up is (a + b - 1) / b rounded down, for a b that is a number
                if not isinstance(b, T.Const) or b.v < 1:
                    raise Refused(n, f"{short(n)}: rounding up is read for a division by a positive number that stands there")
                return self.divide("floor", T.Op("add", a, T.Const(b.v - 1, at=at), at=at), b, t, m, twice)
            if t == FLOAT and q[0] == "quotient":
                return self.divide(how, *q[1:])
            if whole(t):
                return q, t
        if how in ("divtrunc", "divfloor", "truncmod", "floormod") and len(args) == 2:
            (a, s), (b, t) = self.number(args[0], env), self.number(args[1], env)
            return self.divide(how.removeprefix("div"), a, b, self.widen(s, t, n), n, self.has_call(args))
        if how in ("min", "max") and len(args) == 2:
            (a, s), (b, t) = self.number(args[0], env), self.number(args[1], env)
            return T.Prim(how, (a, b), at=at), self.widen(s, t, n)
        if how == "abs or stop" and len(args) == 1:            # it goes round nowhere, also where the language's own - does
            a, t = one()
            w = self.promote(t) if t != LIT else self.p.int
            return T.Fits(w[1], w[2], T.Prim("abs", (a,), at=at), at=at), w
        if how == "abs" and len(args) == 1:
            a, t = one()
            return self.fit(T.Prim("abs", (a,), at=at), self.promote(t), n)
        if how == "same" and len(args) == 1:                   # a conversion that must not change the number
            a, t = one()
            return a, t
        if how in WIDTHS and len(args) == 1:
            a, t = one()
            w = WIDTHS[how]
            return (a if t != LIT and t[-2] is not None and self.wide(t, w) else T.Fits(w[1], w[2], a, at=at)), w
        raise Refused(n, short(n))

    def give(self, e, env, want, what):
        """The tree of e where a value of type `want` is needed: with the obligation that it is one."""
        n = e[-1]
        if want == ANY:                                        # it is only kept and handed on, so all will do that is a value
            if e[0] == "none":
                return T.Const(None, at=self.at(n))
            tree, t = self.ex(e, env)
            if t == FLOAT or not isinstance(tree, T.Node if hasattr(T, "Node") else object):
                raise Refused(n, f"{short(n)} is {say(t)}")
            return tree
        if want[0] == "opt":
            if e[0] == "none":
                return T.Const(None, at=self.at(n))
            if self.p.name == "rust" and e[0] == "call" and e[1] == "Some" and len(e[2]) == 1:
                return self.give(e[2][0], env, want[1], what)
            if e[0] == "if":
                if self.p.name == "java" and "none" not in (e[2][0], e[3][0]):
                    raise Refused(n, f"{short(n)}: Java makes a number of both, and stops if it is null: use an if")
                c, yes, no = self.cond(e[1], env)
                return T.Choose(c, self.give(e[2], yes, want, what), self.give(e[3], no, want, what), at=self.at(n))
            if e[0] in ("var", "call"):
                tree, t = self.ex(e, env)
                if t == want:
                    return tree
            return self.give(e, env, want[1], what)
        if want[0] in ("must", "dec") and e[0] == "if":
            c, yes, no = self.cond(e[1], env)
            return T.Choose(c, self.give(e[2], yes, want, what), self.give(e[3], no, want, what), at=self.at(n))
        tree, t = self.ex(e, env)
        if t[0] == "opt":
            raise Refused(n, f"{short(n)} may be missing, and {what} is {say(want)}: test it first")
        if want[0] == "dec" and (t[0] == "dec" or whole(t) and self.p.name not in ("java", "kotlin")):
            return decimals.give(self, tree, t, want, what, n)
        if whole(want) and whole(t):
            if t != LIT and e[0] == "int" and want[-2] is not None and limits(want)[0] <= e[1] <= limits(want)[1]:
                t = LIT                                                # a number that is written out, and fits
            if t != LIT and not self.wide(t, want):
                if self.p.name != "mysql":
                    raise Refused(n, f"{short(n)} is wider than {what}: convert it")
                tree = T.Fits(want[-2], want[-1], tree, "overflow", at=self.at(n))      # MySQL converts by itself, and fails if it does not fit
                t = (*t[:-2], *want[-2:])
            if t == LIT and want[-2] is not None and isinstance(tree, T.Const) and not limits(want)[0] <= tree.v <= limits(want)[1]:
                raise Refused(n, f"{tree.v} does not fit in {what}")
            if want[0] == "must" and t[:3] != want[:3]:
                return refine.Meets(tree, want[1], want[2], at=self.at(n))
            return tree
        if t == want or want[0] == t[0] == "list" and e[0] == "list" and all(whole(x) for x in (t[1], want[1])) and want[1][0] != "must":
            return tree
        raise Refused(n, f"{short(n)} is {say(t)}, and {what} is {say(want)}")


def between(e):
    """(least, greatest) value of a tree as its types and constants say, None where they say nothing."""
    none = None, None
    if isinstance(e, T.Const):
        return (e.v, e.v) if type(e.v) is int else none
    if isinstance(e, refine.Known):
        lo, hi = between(e.e)
        for op, c in e.conds:
            low, high = {"ge": (c, None), "gt": (c + 1, None), "le": (None, c), "lt": (None, c - 1), "eq": (c, c), "ne": none}[op]
            lo, hi = low if lo is None or low is not None and low > lo else lo, high if hi is None or high is not None and high < hi else hi
        return lo, hi
    if isinstance(e, T.Typed):
        return between(e.e)
    if isinstance(e, T.Fits):
        return between(e.e)
    if isinstance(e, T.Wrap):
        lo, hi = between(e.e)
        a, b = limits((e.bits, e.signed))
        return (lo, hi) if None not in (lo, hi) and a <= lo and hi <= b else (a, b)
    if isinstance(e, T.Choose):
        (a, b), (c, d) = between(e.a), between(e.b)
        return None if None in (a, c) else min(a, c), None if None in (b, d) else max(b, d)
    if isinstance(e, T.Op):
        (a, b), (c, d) = between(e.l), between(e.r)
        if e.op == "add":
            return None if None in (a, c) else a + c, None if None in (b, d) else b + d
        if e.op == "sub":
            return None if None in (a, d) else a - d, None if None in (b, c) else b - c
        if e.op == "mul":
            if None not in (a, b, c, d):
                ends = [x * y for x in (a, b) for y in (c, d)]
                return min(ends), max(ends)
            return (a * c, None) if None not in (a, c) and a >= 0 and c >= 0 else none
        if e.op == "floormod" and c is not None and c > 0:
            return 0, None if d is None else d - 1
        if e.op == "floordiv" and None not in (a, c) and a >= 0 and c > 0:
            return 0, None if b is None else b // c
    return none


def within(e, at):
    """a / b for a >= 0 and b > 0, written as the same number between 0 and a: so the prover sees both ends, and nothing is taken on trust."""
    if e.op != "floordiv" or isinstance(e.r, T.Const):
        return e
    return T.Prim("max", (T.Const(0, at=at), T.Prim("min", (e, e.l), at=at)), at=at)


def signs(e, at):
    """A quotient by something that is no constant, with what the ends of both sides say of it: the prover does not multiply unknowns."""
    lo, hi = between(e)
    if e.op != "floordiv" or isinstance(e.r, T.Const) or lo is None:
        return e
    return refine.Known(e, "a quotient", (("ge", lo), *([("le", hi)] if hi is not None else [])), at=at)


def reads_field(e, p):
    """Is `x.name` here a field that is read, and no call? Ruby, Scala and Pascal write both alike, and there the line decides."""
    return e[:1] == ("method",) and not e[3] and (isinstance(e[3], Field) or p.name in BARE or not text(e[-1]).rstrip().endswith((")", "]")))


def path(x, name, n):
    """`shop.Rules.fare` of the call of fare on what stands before it. A value there is no path."""
    if x[0] == "var":
        return f"{x[1]}.{name}"
    if x[0] == "method" and not x[3]:
        return path(x[1], f"{x[2]}.{name}", n)
    raise Refused(n, f"{short(n)}: a call on a value, and the checker does not know .{name.split('.')[-1]} of it")


def calls_of(e):
    """The names that are called in these statements, whether they are the language's own or not."""
    if not isinstance(e, (tuple, list)):
        return set()
    out = {e[1].split(".")[0]} if isinstance(e, tuple) and len(e) > 2 and e[0] == "call" and type(e[1]) is str else set()
    return out.union(*(calls_of(x) for x in e))


def called(e, p, records):
    """[(name, node)] of all functions that are called in these statements and are none of the language's own."""
    out = []
    if isinstance(e, (tuple, list)) and not isinstance(e, Field):
        if e and e[0] == "call" and isinstance(e, tuple) and e[1] not in p.known:
            out.append((e[1], e[-1]))
        if e and e[0] == "method" and isinstance(e, tuple) and not isinstance(e[3], Field) and e[2] not in p.methods \
                and not (e[1][0] == "var" and not e[3] and e[2] in dict(records.get(e[1][1], ())) and reads_field(e, p)):
            out.append((path(e[1], e[2], e[-1]), e[-1]))
        for x in e:
            out += called(x, p, records)
    return out


def both(s, t):
    """The type of a value that is an s or a t. None if there is no word for it."""
    if s == t:
        return s
    if whole(s) and whole(t):
        w = s if t[-2] is None or s[-2] is not None and s[-2] > t[-2] else t
        return ("int", *w[-2:])
    if "opt" in (s[0], t[0]):
        inner = both(s[1] if s[0] == "opt" else s, t[1] if t[0] == "opt" else t)
        return ("opt", inner) if inner is not None else None
    return None


def every(body):
    """All statements, those inside of others too."""
    for s in body:
        yield s
        for x in s[1:-1]:
            if isinstance(x, list):
                yield from every(x)


def flat(body):
    """The statements of a body that a break or continue in it could mean: not those of an inner loop, but its other ones."""
    for s in body:
        yield s
        if s[0] == "if":
            yield from flat(s[2])
            yield from flat(s[3])
        elif s[0] == "try":
            for x in s[1:-1]:
                yield from flat(x)
        elif s[0] in ("while", "range", "each"):
            for x in flat(s[2] if s[0] == "while" else s[-2]):
                if x[0] not in ("break", "continue"):
                    yield x
