"""The type of `let mut i = 0` in Rust: what it is used with says it, wherever that stands. Without anything that says it, it is i32."""
from .syntax import Refused, short, text

SAME = ("+", "-", "*", "/", "%", "//", "&", "|", "^", "==", "!=", "<", "<=", ">", ">=")


class Types:
    def __init__(self, low, body):
        self.low, self.up, self.known, self.fresh = low, {}, {}, 0
        for x, t in low.sig.params:
            self.say(x, t)
        self.result, self.keys = low.sig.result, []
        for s in body:
            self.statement(s)
        if low.p.last_value and body and body[-1][0] == "do":
            self.meet(self.of(body[-1][1]), self.number(self.result))
        for a, n in self.keys:
            if self.root(a) not in self.known:
                raise Refused(n, f"{short(n)}: the key of a map gives a variable its type here, so say the type of the variable")

    def number(self, t):
        t = t[1] if t[0] in ("opt", "list") else t
        return self.fixed(("int", *t[-2:])) if t[0] in ("int", "must") and t[-2] is not None else None

    def say(self, x, t):
        self.meet(("var", x) if t[0] != "list" else ("item", x), self.number(t))

    def fixed(self, t):
        self.known[("type", t)] = t
        return "type", t

    def root(self, a):
        while a in self.up:
            a = self.up[a]
        return a

    def meet(self, a, b):
        if a is None or b is None:
            return a or b
        a, b = self.root(a), self.root(b)
        if a == b:
            return a
        if a in self.known and b in self.known:
            raise Refused(self.low.node, "two whole numbers of different types meet here: say the type of each variable")
        if a in self.known:
            a, b = b, a
        self.up[a] = b
        return b

    def statement(self, s):
        k = s[0]
        if k == "set":
            if s[1][0] == "var":
                kind = s[3] or self.low.kinds.get(s[1][1])
                here = ("item", s[1][1]) if s[2][0] == "list" or kind and kind[0] == "of" else ("var", s[1][1])
                if kind and kind[0] in ("int", "of") and len(kind) > 1:
                    self.meet(here, self.number(kind[1] if kind[0] == "of" else kind))
                self.meet(here, self.of(s[2]))
            else:
                self.meet(self.of(s[1]), self.of(s[2]))
            return
        if k == "aug":
            a, b = self.of(s[1]), self.of(s[3])
            if s[2] in SAME:
                self.meet(a, b)
            return
        if k == "return":
            if s[1] is not None:
                self.meet(self.of(s[1]), self.number(self.result))
            return
        if k == "range":
            self.meet(("var", s[1]), self.meet(self.of(s[2]), self.of(s[3])))
        if k == "each":
            self.meet(("var", s[1]), self.of(s[2]))
        for x in s[1:-1]:
            if isinstance(x, list):
                for y in x:
                    self.statement(y)
            elif isinstance(x, tuple) and k not in ("range", "each"):
                self.of(x)

    def of(self, e):
        """The class of the whole number that e is; for a list, the one of its items."""
        k, low = e[0], self.low
        if k == "var":
            t = dict(low.sig.params).get(e[1])
            return ("item", e[1]) if t and t[0] == "list" or ("item", e[1]) in self.up else ("var", e[1])
        if k == "int":
            for w in ("i8", "i16", "i32", "i64", "u8", "u16", "u32", "u64", "usize", "isize"):
                if text(e[-1]).endswith(w) and w in low.p.native:
                    return self.fixed(low.p.native[w])
            self.fresh += 1
            return "literal", self.fresh
        if k == "bin":
            a, b = self.of(e[2]), self.of(e[3])
            if e[1] in SAME or low.p.name == "blood":           # both sides of a shift too
                a = self.meet(a, b)
            return None if e[1] in ("==", "!=", "<", "<=", ">", ">=") else a
        if k in ("and", "or"):
            self.of(e[1]), self.of(e[2])
            return None
        if k == "un":
            return self.of(e[2]) if e[1] == "-" else (self.of(e[2]), None)[1]
        if k == "if":
            self.of(e[1])
            return self.meet(self.of(e[2]), self.of(e[3]))
        if k in ("index", "method") and e[1][0] == "var" and dict(low.sig.params).get(e[1][1], ("",))[0] == "map":
            keys = [e[2]] if k == "index" else e[3]
            self.keys += [(a, e[-1]) for x in keys if isinstance(x, tuple) and (a := self.of(x)) is not None and a[0] != "literal" and a[1] not in dict(low.sig.params)]
            return None
        if k == "index":
            self.meet(self.of(e[2]), self.fixed(low.p.len))
            return self.of(e[1])
        if k == "list":
            a = None
            for x in e[1]:
                a = self.meet(a, self.of(x))
            return a
        if k == "method":
            if e[1][0] == "var" and e[1][1] in low.sig.records:
                return self.number(dict(low.sig.records[e[1][1]]).get(e[2], ("odd",)))
            a, how = self.of(e[1]), low.p.methods.get(e[2])
            args = [self.of(x) for x in e[3]]
            if how == "len":
                return self.fixed(low.p.len)
            if how in ("min", "max", "floormod"):
                for x in args:
                    self.meet(a, x)
            return a if how else None
        if k == "call":
            args = [self.of(x) for x in e[2]]
            if e[1] in low.p.native:
                return self.fixed(low.p.native[e[1]])
            if low.p.known.get(e[1]) in ("min", "max"):
                a = None
                for x in args:
                    a = self.meet(a, x)
                return a
            if e[1] in low.p.known:
                return None
            try:
                sig = low.resolve(e[1], e[-1])[1]
            except Refused:
                return None
            for (_, t), a in zip(sig.params, args):
                self.meet(a, self.number(t))
            return self.number(sig.result)
        return None

    def variables(self):
        return {x: self.known[r] for (tag, x) in [*self.up] if tag == "var" and (r := self.root((tag, x))) in self.known}
