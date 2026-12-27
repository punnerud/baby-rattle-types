"""A function of another language as Scratch blocks (scratch.py), for `baby translate FILE --to scratch`. The interface is the one of translate.function.

What Scratch lacks is written out: a call becomes a block of its own above the line that uses it, and `a if c else b`, min and max become an `if`. All variables
are shared there, so a name that two functions use gets the name of its function in front. A loop is left only at its end or with the result.
"""
from .syntax import place


def writer(Out, Cannot):
    class Blocks(Out):
        def __init__(self, sig, p, functions, name, shared):
            super().__init__("scratch", p, sig, functions)
            self.own, self.shared, self.before, self.made = name, shared, [], 0
            self.given = {q for q, _ in sig.params}

        def named(self, x):
            x = f"{self.own} {x}" if x in self.shared and x not in self.given else x
            return f"{x} value" if x == self.own else x

        def fresh(self):
            self.made += 1
            return f"{self.own} part {self.made}"

        def quiet(self, e, f, why):
            """f(e), where nothing may have to be done first."""
            kept, self.before = self.before, []
            got, some = f(e), self.before
            self.before = kept
            if some:
                raise Cannot(e[-1], why)
            return got

        def test(self, e):
            tag, n = e[0], e[-1]
            if tag == "bool":
                return "<(1) = (1)>" if e[1] else "<(1) = (0)>"
            if tag == "var" and self.kinds.get(e[1]) == "bool" and e[1] in self.given:
                return f"<{e[1]}>"
            if tag in ("and", "or"):
                return f"<{self.test(e[1])} {tag} {self.quiet(e[2], self.test, 'something that is done only if the first half of the condition holds')}>"
            if tag == "un" and e[1] == "!":
                return f"<not {self.test(e[2])}>"
            if tag == "bin" and e[1] in ("==", "!=", "<", "<=", ">", ">="):
                a, b = self.num(e[2]), self.num(e[3])
                got = f"<{a} {({'==': '=', '!=': '=', '<=': '>', '>=': '<'}).get(e[1], e[1])} {b}>"
                return f"<not {got}>" if e[1] in ("!=", "<=", ">=") else got
            raise Cannot(n, "a yes or no that is kept in a variable or comes from a function: Scratch has none")

        def num(self, e):
            tag, n = e[0], e[-1]
            if tag == "int":
                return f"({e[1]})"
            if tag == "var":
                if self.kinds.get(e[1]) != "int":
                    raise Cannot(n, f"{e[1]} is not a number that is set here")
                return f"({self.named(e[1])})"
            if tag == "un" and e[1] == "-":
                return f"((0) - {self.num(e[2])})"
            if tag == "un" and e[1] == "+":
                return self.num(e[2])
            if tag == "bin" and e[1] in ("+", "-", "*"):
                return f"({self.num(e[2])} {e[1]} {self.num(e[3])})"
            if tag == "bin" and e[1] in ("/", "//", "%"):
                how = self.p.division.get(e[1])
                if how in (None, "float"):
                    raise Cannot(n, f"`{e[1]}` does not give a whole number in {self.p.title}")
                return self.parted("floor" if how.startswith("floor") else "trunc", how.endswith("mod"), e[2], e[3], n)
            if tag == "index":
                i, least = e[2], self.least(e[2])
                if self.p.index == "from_end" and (least is None or least < 0):
                    raise Cannot(n, "an index that may count from the end")
                if not self.p.base:
                    i = ("int", i[1] + 1, n) if i[0] == "int" else ("bin", "+", i, ("int", 1, n), n)
                    if i[0] == "bin" and i[2][0] == "bin" and i[2][1] == "-" and i[2][3][:2] == ("int", 1):
                        i = i[2][2]                            # (i - 1) + 1
                return f"(item {self.num(i)} of [{self.list(e[1])} v])"
            if tag == "method" and self.p.methods.get(e[2]) == "len" and not e[3]:
                return f"(length of [{self.list(e[1])} v])"
            if tag == "if":
                x = self.fresh()
                self.choose(x, e)
                return f"({x})"
            if tag == "store" and not e[1].scale and e[2] == "down":
                e = e[3]
                return self.parted("trunc", False, e[2], e[3], n) if e[0] == "bin" and e[1] == "/" and self.p.division.get("/") == "float" else self.num(e)
            if tag == "call":
                return self.called(e)
            raise Cannot(n, {"text": "a text", "format": "a text", "fold": "a map, filter, sum or reduce", "list": "a list that is made here"}.get(tag, f"this: {tag}"))

        def choose(self, x, e):
            c = self.test(e[1])
            for side, word in ((e[2], f"if {c} then"), (e[3], "else")):
                kept, self.before = self.before, []
                v = self.num(side)
                some, self.before = self.before, kept
                self.before += [word, *("  " + l for l in [*some, f"set [{x} v] to {v}"])]
            self.before.append("end")

        def list(self, e):
            if e[0] != "var" or self.kinds.get(e[1]) not in ("list", "bools"):
                raise Cannot(e[-1], "something that is no list with a name")
            if self.kinds[e[1]] == "bools":
                raise Cannot(e[-1], "a list of yes and no: Scratch keeps numbers and texts")
            return e[1]

        def parted(self, rounding, rest, l, r, n):
            both = (self.least(l) if self.least(l) is not None else -1) >= 0 and (self.least(r) or 0) > 0
            if rounding == "trunc" and not both:
                raise Cannot(n, "a division that rounds towards 0, of numbers that may be negative: Scratch rounds down")
            a, b = self.num(l), self.num(r)
            return f"({a} mod {b})" if rest else f"([floor v] of ({a} / {b}))"

        def called(self, e):
            _, name, args, n = e
            how = self.p.known.get(name)
            if how == "len" and len(args) == 1:
                return f"(length of [{self.list(args[0])} v])"
            if how in ("divtrunc", "divfloor", "truncmod", "floormod") and len(args) == 2:
                return self.parted("floor" if how in ("divfloor", "floormod") else "trunc", how.endswith("mod"), *args, n)
            if how in ("trunc", "floor", "ceil") and len(args) == 1 and args[0][0] == "bin" and args[0][1] == "/" and self.p.division.get("/") == "float":
                return self.parted(how, False, *args[0][2:4], n) if how != "ceil" else f"([ceiling v] of ({self.num(args[0][2])} / {self.num(args[0][3])}))"
            if how == "abs" and len(args) == 1:
                return f"([abs v] of {self.num(args[0])})"
            if how in ("min", "max") and len(args) == 2:
                x = self.fresh()
                a, b = self.num(args[0]), self.num(args[1])
                self.before += [f"set [{x} v] to {a}", f"if <{b} {'<' if how == 'min' else '>'} ({x})> then", f"  set [{x} v] to {b}", "end"]
                return f"({x})"
            got = self.functions.get(self.p.fold(name.split(".")[-1].split("::")[-1])) if how is None else None
            if got is None:
                raise Cannot(n, f"{name}() is not translated")
            said = []
            for a, (q, t) in zip(args, got[3]):
                if t[0] == "list":
                    if self.list(a) != q:
                        raise Cannot(n, f"it hands {name}() the list {a[1]}, which is called {q} there: lists have one name for all in Scratch")
                elif t[0] == "bool":
                    said.append(self.test(a))
                else:
                    said.append(self.num(a))
            self.before.append(" ".join([got[0].replace("_", " "), *said]))
            x = self.fresh()                                   # a second call would write over the first result
            self.before.append(f"set [{x} v] to ({got[0].replace('_', ' ')})")
            return f"({x})"

        # ---- statements

        def done(self, lines):
            some, self.before = self.before, []
            return [*some, *lines]

        def block(self, body, w):
            out = []
            for s in body:
                out += w.lines(s[-1])
                kept, self.before = self.before, []
                made = self.write(s, w)
                self.before = kept
                if made and (tail := w.trail(s[-1])):
                    made[0] += "  " + tail[0]
                out += made
            return out

        def mouth(self, head, *bodies):
            out = [head]
            for i, b in enumerate(bodies):
                out += ["else"] * (i > 0) + ["  " + l for l in b]
            return [*out, "end"]

        def value_into(self, x, e):
            """set [x v] to e, without a name on the way where e is a choice or a call."""
            n = e[-1]
            if e[0] == "if":
                self.before = []
                self.choose(x, e)
                some = self.done([])
                return some
            v = self.num(e)
            last = self.before[-1:] and self.before[-1]
            if last and e[0] == "call" and last.startswith("set [") and v == f"({last[5:].split(' v]')[0]})":
                self.before.pop()
                v = last.split(" v] to ", 1)[1]
            return self.done([f"set [{x} v] to {v}"])

        def write(self, s, w):
            tag, n = s[0], s[-1]
            if tag == "return":
                if s[1] is None:
                    raise Cannot(n, "a return without a value")
                return [*self.value_into(self.own, s[1]), "stop [this script v]"]
            if tag == "set" and s[1][0] == "var":
                x, e = s[1][1], s[2]
                if x in self.given:
                    raise Cannot(n, f"{x} is set, and an input is only read in Scratch")
                out = self.value_into(self.named(x), e)
                self.kinds.setdefault(x, "int")
                self.learn(x, self.ends(e))
                return out
            if tag == "aug" and s[1][0] == "var" and s[1][1] not in self.given and s[2] in ("+", "-", "*", "/", "//", "%"):
                whole = ("bin", s[2], s[1], s[3], n)
                if s[2] in ("+", "-"):
                    v = f"({-s[3][1]})" if s[2] == "-" and s[3][0] == "int" else f"((0) - {self.num(s[3])})" if s[2] == "-" else self.num(s[3])
                    self.learn(s[1][1], self.ends(whole))
                    return self.done([f"change [{self.named(s[1][1])} v] by {v}"])
                return self.write(("set", s[1], whole, None, n), w)
            if tag == "if":
                c = self.test(s[1])
                some, before = self.done([]), (dict(self.low), dict(self.high))
                self.suppose(s[1], True)
                then = self.block(s[2], w)
                after = self.low, self.high
                self.low, self.high = before
                self.suppose(s[1], False)
                other = self.block(s[3], w)
                for x in {*after[0], *after[1], *self.low, *self.high}:
                    a, b, lo, hi = after[1].get(x), self.high.get(x), after[0].get(x), self.low.get(x)
                    self.learn(x, (None if None in (lo, hi) else min(lo, hi), None if None in (a, b) else max(a, b)))
                return [*some, *self.mouth(f"if {c} then", then, *([other] if other else []))]
            if tag in ("while", "range", "each"):
                self.forget([s])
                out = self.loop(s, w)
                self.forget([s])
                return out
            if tag == "do" and s[1][0] == "call":
                self.num(s[1])
                return self.done([])
            raise Cannot(n, {"set": "a list that is changed", "aug": "a list that is changed", "break": "a loop that is left in the middle: Scratch has no block for it", "continue": "`continue`: Scratch has no block for it",
                             "stop": "an error that is thrown", "push": "a list that grows", "try": "an error that is caught"}.get(tag, f"this statement: {tag}"))

        def loop(self, s, w):
            tag, n = s[0], s[-1]
            if tag == "while":
                c = s[1]
                turned = {"<": ">=", "<=": ">", ">": "<=", ">=": "<", "==": "!=", "!=": "=="}
                if c[:2] == ("bool", True):
                    return self.mouth("forever", self.block([*s[2], *s[3]], w))
                c = c[2] if c[0] == "un" and c[1] == "!" else ("bin", turned[c[1]], *c[2:]) if c[0] == "bin" and c[1] in turned else ("un", "!", c, n)
                if c[0] == "bin" and c[1] == ">=" and c[2][0] == "var" and c[3][0] == "int":
                    c = ("bin", ">", c[2], ("int", c[3][1] - 1, n), n)
                return self.mouth(f"repeat until {self.quiet(c, self.test, 'a loop whose condition calls something')}", self.block([*s[2], *s[3]], w))
            if tag == "each":
                item, xs = s[1], self.list(s[2])
                self.kinds[item] = "int"
                i = self.named(f"place of {item}")
                body = self.block(s[3], w)
                return [f"set [{i} v] to (1)", *self.mouth(f"repeat until <({i}) > (length of [{xs} v])>", [f"set [{self.named(item)} v] to (item ({i}) of [{xs} v])", *body, f"change [{i} v] by (1)"])]
            _, x, low, high, inside, body, n = s
            self.kinds[x] = "int"
            a, b = self.num(low), self.num(high)
            some, v = self.done([]), self.named(x)
            least = self.least(low)
            self.learn(x, (least, None))
            inner = self.block(body, w)
            stop = f"<({v}) > {b}>" if inside else f"<not <({v}) < {b}>>"
            if not inside and high[0] == "bin" and high[1] == "+" and high[3][:2] == ("int", 1):
                stop = f"<({v}) > {self.num(high[2])}>"
            return [*some, f"set [{v} v] to {a}", *self.mouth(f"repeat until {stop}", [*inner, f"change [{v} v] by (1)"])]

    return Blocks


def without_stops(lines, own):
    """`stop [this script]` at the very end, and at the end of both ways through the last `if`, is not needed."""
    if lines and lines[-1] == "stop [this script v]":
        return lines[:-1]
    if lines and lines[-1] == "end":
        depth, start = 0, None
        for i in range(len(lines) - 1, -1, -1):
            if not lines[i].startswith(" "):
                if lines[i] != "end" and lines[i] != "else" and not lines[i].startswith("//"):
                    start = i
                    break
        if start is not None and lines[start].startswith("if "):
            inner = lines[start + 1:-1]
            k = next((i for i, l in enumerate(inner) if l == "else"), len(inner))
            cut = lambda b: ["  " + l for l in without_stops([l[2:] for l in b], own)]
            return [*lines[:start + 1], *cut(inner[:k]), *(["else", *cut(inner[k + 1:])] if k < len(inner) else []), "end"]
    return lines
