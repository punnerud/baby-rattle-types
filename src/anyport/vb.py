"""Visual Basic (.vb, the one on .NET), read word by word and line by line. The interface is the one that own.py describes.

A number that does not fit stops the program there, so that is a problem here. `For` counts one past its end, so that has to fit too.
Not read: And and Or (they ask both sides), ByRef, late binding, On Error, Try, and arithmetic with `/`.
"""
import re

from . import own
from .own import Node
from .syntax import Refused, short, text
from .words import Span, Words

TOKEN = re.compile(rb"""(?P<comment>'[^\n]*|(?i:\brem\b)[^\n]*)|(?P<space>[ \t\r]+)|(?P<join>_[ \t]*\r?\n)|(?P<line>\n)|(?P<text>"(?:[^"\n]|"")*"c?)
|(?P<number>&[hHoObB][0-9A-Fa-f_]+[A-Za-z]*|\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?[A-Za-z%&@!\#]*)|(?P<word>[A-Za-z_][A-Za-z_0-9]*)|(?P<op>\\=|<<=|>>=|[-+*/&^]=|<>|<=|>=|:=|<<|>>|[-+*/\\^&=<>().,{}:?!@\#$\[\]])|(?P<other>.)""", re.X | re.S)
NUMBERS = {"integer": ("int", 32, True), "long": ("int", 64, True), "short": ("int", 16, True), "int32": ("int", 32, True), "int64": ("int", 64, True)}
MODIFIERS = set("public private friend protected shared overloads iterator async partial shadows overridable overrides notoverridable mustoverride default readonly".split())
KNOWN = {"math.min": "min", "math.max": "max", "math.abs": "abs or stop", "len of": "len", "clng": "i64", "cint": "i32", "ubound": "last"}
HANGS = {",", "(", "{", "+", "-", "*", "/", "\\", "&", "=", "<>", "<", ">", "<=", ">=", "andalso", "orelse", "mod", "and", "or", "xor", "."}      # a line that ends so goes on


def low(n):
    return text(n).lower()


def root(data, p):
    at, tokens = own.Places(data), []
    for m in TOKEN.finditer(data):
        kind = m.lastgroup
        if kind in ("space", "join"):
            continue
        a, b = m.span()
        if kind == "line":
            tokens.append(Node("line", data, a, a, at(a), at(a)))
        else:
            tokens.append(Node("comment" if kind == "comment" else "ERROR" if kind == "other" else kind, data, a, b, at(a), at(b)))
    out, i = [], 0
    while i < len(tokens):
        end = function_end(tokens, i)
        if end is None:
            out.append(tokens[i])
            i += 1
        else:
            part = tokens[i:end + 1]
            out.append(Node("function", data, part[0].start_byte, part[-1].end_byte, part[0].start_point, part[-1].end_point, part))
            i = end + 1
    tree = Node("program", data, 0, len(data), (0, 0), at(len(data)), out)
    return tree


def function_end(tokens, i):
    """The place of `Function` in `End Function`, if a function with a body begins at i, at the start of a line."""
    if tokens[i].type != "word" or i and tokens[i - 1].type != "line":
        return None
    j = i
    while j < len(tokens) and low(tokens[j]) in MODIFIERS:
        if low(tokens[j]) == "mustoverride":
            return None
        j += 1
    if j + 2 >= len(tokens) or low(tokens[j]) != "function" or tokens[j + 1].type != "word":
        return None
    depth = 1
    for k in range(j + 1, len(tokens) - 1):
        if tokens[k].type == "word" and low(tokens[k]) == "end" and low(tokens[k + 1]) == "function":
            depth -= 1
            if not depth:
                return k + 1
        elif low(tokens[k]) == "function" and low(tokens[k - 1]) != "end" and tokens[k - 1].type != "line" and (tokens[k - 1].type != "word" or low(tokens[k - 1]) in ("sub", "return")):
            if any(low(x) == "return" or x.type == "line" for x in tokens[k:k + 40]) and not one_line(tokens, k):
                depth += 1
        elif tokens[k].type == "word" and low(tokens[k]) == "end" and low(tokens[k + 1]) in ("module", "class", "interface", "structure"):
            return None
    return None


def one_line(tokens, k):
    """`Function(x) x + 1`: a lambda that ends with its line."""
    depth = 0
    for i in range(k + 1, len(tokens)):
        t = text(tokens[i])
        depth += {"(": 1, ")": -1}.get(t, 0)
        if t == ")" and not depth:
            return i + 1 < len(tokens) and tokens[i + 1].type != "line" and low(tokens[i + 1]) != "as"
    return True


def head(n):
    """(name, [words of each parameter], words of the result, the index of the first word of the body)."""
    w = n.children
    i = next(i for i, x in enumerate(w) if low(x) == "function")
    name, j = w[i + 1], i + 2
    if text(w[j]) != "(":
        raise Refused(n, "the head of a function: Function Name(a As Integer) As Integer")
    params, part, depth = [], [], 0
    for k in range(j, len(w)):
        t = text(w[k])
        depth += {"(": 1, "{": 1, ")": -1, "}": -1}.get(t, 0)
        if not depth:
            break
        if k == j or w[k].type in ("line", "comment"):
            continue
        if t == "," and depth == 1:
            params.append(part)
            part = []
        else:
            part.append(w[k])
    if part:
        params.append(part)
    end = next((m for m in range(k, len(w)) if w[m].type == "line"), len(w))
    return name, params, [x for x in w[k + 1:end] if x.type != "comment"], end + 1


def find(tree, data, p):
    out = []
    for n in tree.children:
        if n.type == "function":
            try:
                name = low(head(n)[0])
            except (Refused, StopIteration, IndexError):
                continue
            out.append((n, name, n.start_point[0] + 1))
    return out


def number_type(ws, n, what):
    if len(ws) == 3 and low(ws[0]) == "system" and text(ws[1]) == ".":
        ws = ws[2:]
    if len(ws) != 1 or low(ws[0]) not in NUMBERS:
        raise Refused(n, f"the type of {what} is no whole number that is known here: Integer, Long or Short")
    return NUMBERS[low(ws[0])]


def header(f, p, file):
    whole = " ".join(low(x) for x in file.tree.children if x.type != "comment")
    if "option infer off" in whole:
        raise Refused(f.node, "with Option Infer Off a name without a type may hold anything")
    if "option compare text" in whole:
        raise Refused(f.node, "with Option Compare Text two different texts may be equal")
    name, params, result, start = head(f.node)
    names = [q.lower() for q, _ in f.sig.params]
    f.sig.params = [(q.lower(), t) for q, t in f.sig.params]
    f.sig.sizes = {k.lower(): v.lower() if type(v) is str else v for k, v in f.sig.sizes.items()}
    if len(params) != len(names):
        raise Refused(f.node, f"its line has {len(names)} parameters and the function has {len(params)}")
    for (q, t), ws in zip(list(f.sig.params), params):
        ts = [low(x) for x in ws]
        if ts[:1] == ["byval"]:
            ws, ts = ws[1:], ts[1:]
        if ts[:1] and ts[0] in ("byref", "optional", "paramarray"):
            raise Refused(ws[0], f"{text(ws[0])} parameters are not read")
        if not ts or ts[0] != q:
            raise Refused(ws[0] if ws else f.node, f"the parameter {text(ws[0]) if ws else '?'} is called {q} in its line")
        many = ts[1:3] == ["(", ")"] or ts[-2:] == ["(", ")"]
        kind = [x for x in ws[1:] if text(x) not in ("(", ")")]
        if not kind or low(kind[0]) != "as":
            raise Refused(ws[0], f"{text(ws[0])} has no `As` with a type")
        check_type(f, q, t, kind[1:], many, ws[0])
    if [low(x) for x in result[:1]] != ["as"]:
        raise Refused(f.node, "the function has no `As` with the type of its result")
    many = [text(x) for x in result[-2:]] == ["(", ")"]
    if many:
        raise Refused(f.node, "an array as the result is not read")
    r = f.sig.result
    if r[0] in ("int", "must", "lit"):
        w = number_type(result[1:], f.node, "the result")
        f.sig.result = ("must", *r[1:3], *w[1:]) if r[0] == "must" else w
    elif [low(x) for x in result[1:]] != {("bool",): ["boolean"], ("text",): ["string"]}.get(r):
        raise Refused(f.node, "the type of the result is not the one in its line")
    inner = f.node.children[start:-2]
    f.body, f.result = own.over(inner, f.node), None


def check_type(f, q, t, ws, many, n):
    if (t[0] == "list") != many:
        raise Refused(n, f"{q} is {'an array' if many else 'no array'}, and its line says {'one value' if many else 'a list'}")
    inner = t[1] if many else t
    if inner[0] in ("int", "must"):
        f.sig.native(q, number_type(ws, n, f"the parameter {q}"))
    elif [low(x) for x in ws] != {("bool",): ["boolean"], ("text",): ["string"]}.get(inner):
        raise Refused(n, f"the type of the parameter {q} is not the one in its line")


# ---------------------------------------------------------------- expressions: comparisons bind tighter than Not, and Mod looser than \

class Line(Words):
    comparisons = {"=": "==", "<>": "!=", "<": "<", "<=": "<=", ">": ">", ">=": ">="}
    joins = ()

    def __init__(self, words, whole, reader):
        super().__init__(words, whole)
        self.r = reader

    def is_or(self):
        if self.peek() in ("or", "xor"):
            raise Refused(self.here(), f"`{text(self.here())}` asks both sides, also when the first decides: write OrElse")
        return self.take("orelse")

    def is_and(self):
        if self.peek() == "and":
            raise Refused(self.here(), "`And` asks both sides, also when the first decides: write AndAlso")
        return self.take("andalso")

    def compares(self):
        t = self.comparisons.get(self.peek())
        self.i += bool(t)
        return t

    def compare(self):
        start, e = self.i, self.joined()
        op = self.compares()
        if not op:
            return e
        r = self.joined()
        if self.peek() in self.comparisons:
            raise Refused(self.here(), "a comparison of a comparison")
        return "bin", op, e, r, self.span(start)

    def joined(self):
        start, e = self.i, self.sum()
        while self.take("&"):
            e = "bin", "join", e, self.sum(), self.span(start)
        return e

    def sum(self):
        start, e = self.i, self.rest()
        while self.peek() in ("+", "-"):
            op = text(self.next())
            e = "bin", op, e, self.rest(), self.span(start)
        return e

    def rest(self):
        start, e = self.i, self.whole_()
        while self.take("mod"):
            e = "bin", "%", e, self.whole_(), self.span(start)
        return e

    def whole_(self):
        start, e = self.i, self.product()
        while self.take("\\"):
            e = "bin", "//", e, self.product(), self.span(start)
        return e

    def product(self):
        start, e = self.i, self.signed()
        while self.peek() in ("*", "/"):
            op = text(self.next())
            if op == "/":
                raise Refused(self.span(start), "`/` gives a Double, also of two whole numbers: write \\")
            e = "bin", "*", e, self.signed(), self.span(start)
        return e

    def signed(self):
        start = self.i
        if self.peek() in ("-", "+"):
            minus = text(self.next()) == "-"
            e = self.signed()
            return self.negative(e, start) if minus else e
        e = self.one()
        if self.peek() == "^":
            raise Refused(self.here(), "`^` gives a Double")
        return e

    def arguments(self):
        out = []
        self.need("(")
        while not self.take(")"):
            if out:
                self.need(",")
            if self.peek(1) == ":=":
                raise Refused(self.here(), "an argument with its name")
            out.append(self.either())
        return tuple(out)

    def one(self):
        start, n = self.i, self.next()
        t = low(n)
        if n.type == "number":
            m = re.fullmatch(r"(\d[\d_]*?)([lis%&]?)", t)
            if not m:
                raise Refused(n, f"the number {t[:30]}: only whole numbers are read")
            v = int(m[1].replace("_", ""))
            if m[2] in ("l", "&"):
                return "call", "clng", (("int", v, n),), n
            return "int", v, n
        if n.type == "text":
            if t.endswith("c"):
                raise Refused(n, "a Char is not read")
            return "text", text(n), n
        if t in ("true", "false"):
            return "bool", t == "true", n
        if t == "(":
            e = self.either()
            self.need(")")
            return e
        if n.type != "word" or t in ("nothing", "function", "sub", "new", "from", "await", "typeof", "not", "ctype", "directcast", "trycast", "iif"):
            raise Refused(n, f"{text(n)[:30]} is not read")
        if t == "if":
            a = self.arguments()
            if len(a) != 3:
                raise Refused(n, "If(a, b): If with a test and two values is read")
            return "if", *a, self.span(start)
        if self.r.is_local(t):
            e = "var", self.r.known(t), n
            if self.peek() == "(":
                i = self.arguments()
                if len(i) != 1:
                    raise Refused(self.span(start), "an array with several dimensions")
                e = "index", e, i[0], self.span(start)
            elif self.peek() == ".":
                what = self.peek(1)
                self.i += 2
                if what == "getupperbound" and self.take("(", "0", ")"):
                    return "call", "ubound", (e,), self.span(start)
                if what != "length" or self.take("(", ")"):
                    raise Refused(self.span(start), f".{what} is not read")
                return "call", "len of", (e,), self.span(start)
            return e
        name = t
        while self.peek() == "." and self.i + 1 < len(self.w) and self.w[self.i + 1].type == "word":
            self.next()
            name += "." + low(self.next())
        if name in ("integer.maxvalue", "integer.minvalue", "long.maxvalue", "long.minvalue"):
            bits = 31 if name[0] == "i" else 63
            v = ("int", 2 ** bits - 1 if "max" in name else -2 ** bits, self.span(start))
            return v if bits == 31 else ("call", "clng", (v,), self.span(start))
        name = name.removeprefix("system.")
        if self.peek() != "(":
            raise Refused(self.span(start), f"{name} is no parameter and no local of this function")
        if name in KNOWN or "." not in name or not name.startswith("math."):
            return "call", name.removeprefix("me."), self.arguments(), self.span(start)
        raise Refused(self.span(start), f"{name} is not read")


# ---------------------------------------------------------------- statements

class Reader:
    def __init__(self, g, p):
        self.g, self.p, self.names, self.loops, self.made = g, p, {q for q, _ in g.sig.params}, [], 0
        self.depth = 0
        self.lines, self.at = lines(g.body.children), 0

    def is_local(self, t):
        return t in self.names

    def known(self, t):
        return t

    def expr(self, ws, whole):
        if not ws:
            raise Refused(whole, "something is missing here")
        return Line(ws, whole, self).full()

    def temp(self, what):
        self.made += 1
        return f"{what}__{self.made}"

    def starts(self, *ends):
        """Do the next words begin with one of these?"""
        return self.at < len(self.lines) and any([low(x) for x in self.lines[self.at][:len(e)]] == list(e) for e in ends)

    def block(self, *ends):
        out = []
        while not self.starts(*ends):
            if self.at >= len(self.lines):
                raise Refused(self.g.node, f"`{' '.join(ends[0])}` is missing")
            w = self.lines[self.at]
            self.at += 1
            out += self.statement(w)
        return out

    def body(self):
        out = []
        while self.at < len(self.lines):
            w = self.lines[self.at]
            self.at += 1
            out += self.statement(w)
        return out

    def looped(self, kind, *ends):
        self.loops.append(kind)
        out = self.block(*ends)
        self.loops.pop()
        return out

    def statement(self, w):
        n, ts = Span(w[0], w[-1]), [low(x) for x in w]
        t = ts[0]
        if t == "return":
            return [("return", self.expr(w[1:], n) if len(w) > 1 else None, n)]
        if t in ("dim", "const"):
            return self.dim(w, n)
        if t == "if":
            return self.if_(w, ts, n)
        if t == "for":
            return self.for_(w, ts, n)
        if t == "while" or t == "do" and ts[1:2] in (["while"], ["until"]):
            c = self.expr(w[1 + (t == "do"):], n)
            c = ("un", "!", c, n) if ts[1:2] == ["until"] else c
            body = self.looped(t, ("end", "while") if t == "while" else ("loop",))
            self.closing(1 + (t == "while"))
            return [("while", c, body, [], n)]
        if ts == ["do"]:
            body = self.looped("do (tested last)", ("loop",))
            end = self.lines[self.at]
            self.at += 1
            if len(end) == 1:
                return [("while", ("bool", True, n), body, [], n)]
            if low(end[1]) not in ("while", "until"):
                raise Refused(end[1], short(end[1]))
            c = self.expr(end[2:], end[0])
            stop = ("un", "!", c, end[0]) if low(end[1]) == "while" else c
            return [("while", ("bool", True, n), [*body, ("if", stop, [("break", end[0])], [], end[0])], [], n)]
        if t == "select":
            return self.select(w, ts, n)
        if t in ("exit", "continue") and len(w) == 2:
            inner = self.loops[-1].split()[0] if self.loops else None
            if ts[1] != inner or t == "continue" and self.loops[-1] != inner:
                raise Refused(n, f"{text(w[0])} {text(w[1])} for the loop that it stands in is read")
            return [("break" if t == "exit" else "continue", n)]
        if t == "throw":
            return [("stop", n)]
        k = next((i for i, x in enumerate(ts) if x in ("=", "+=", "-=", "*=", "\\=", "&=")), None)
        depth = 0
        for i, x in enumerate(ts):                             # not one that stands inside parentheses
            depth += {"(": 1, ")": -1}.get(x, 0)
            if not depth and x in ("=", "+=", "-=", "*=", "\\=", "&=", "/=", "^=", "<<=", ">>="):
                k = i
                break
        else:
            k = None
        if k is not None:
            if t == self.g.name and k == 1:
                raise Refused(n, "the result by the name of the function: write Return")
            target = self.expr(w[:k], n)
            if target[0] not in ("var", "index"):
                raise Refused(n, f"a store into {short(n)}")
            e = self.expr(w[k + 1:], n)
            op = {"+=": "+", "-=": "-", "*=": "*", "\\=": "//", "&=": "join"}.get(ts[k])
            if ts[k] != "=" and op is None:
                raise Refused(n, f"`{ts[k]}` is not read")
            return [("set", target, ("bin", op, target, e, n) if op else e, None, n)]
        e = self.expr(w[1:] if t == "call" else w, n)
        if e[0] != "call":
            raise Refused(n, f"{short(n)} is not read")
        return [("do", e, n)]

    def closing(self, words):
        if len(self.lines[self.at]) != words:
            raise Refused(self.lines[self.at][0], "this line has more than its end")
        self.at += 1

    def dim(self, w, n):
        out, part, depth, parts = [], [], 0, []
        for x in w[1:]:
            depth += {"(": 1, "{": 1, ")": -1, "}": -1}.get(text(x), 0)
            if text(x) == "," and not depth:
                parts.append(part)
                part = []
            else:
                part.append(x)
        for part in [*parts, part]:
            ts = [low(x) for x in part]
            if not part or part[0].type != "word":
                raise Refused(n, short(n))
            k = ts.index("=") if "=" in ts else len(ts)
            kind = part[2:k] if ts[1:2] == ["as"] else None
            if kind is None and k != 1 or ts[0] in self.names:
                raise Refused(n, f"{short(n)}: a name, its type and its value are read, and each name once")
            what = None
            if kind is not None:
                said = [low(x) for x in kind]
                if said not in (["boolean"], ["string"]):
                    what = number_type(kind, n, ts[0])
            if k == len(ts):
                if self.loops or kind is None or said == ["string"]:
                    raise Refused(n, f"{ts[0]} gets no value here")
                e = ("bool", False, n) if said == ["boolean"] else ("int", 0, n)
            else:
                e = self.expr(part[k + 1:], n)
            self.names.add(ts[0])
            out.append(("set", ("var", ts[0], n), e, what, n))
        return out

    def if_(self, w, ts, n):
        k = split(ts, "then")
        if k is None:
            raise Refused(n, "an If without Then")
        c = self.expr(w[1:k], n)
        if k + 1 < len(w):                                     # on one line
            e = split(ts, "else", k + 1)
            return [("if", c, self.beside(w[k + 1:e], n), self.beside(w[e + 1:], n) if e is not None else [], n)]
        then, other = self.block(("elseif",), ("else",), ("end", "if")), []
        end = self.lines[self.at]
        self.at += 1
        if low(end[0]) == "elseif":
            return [("if", c, then, self.if_(end, [low(x) for x in end], Span(end[0], end[-1])), n)]
        if low(end[0]) == "else":
            if len(end) == 2 and low(end[1]) == "if" or len(end) > 1:
                raise Refused(end[0], "write ElseIf, or the If on a line of its own")
            other = self.block(("end", "if"))
            self.closing(2)
        return [("if", c, then, other, n)]

    def beside(self, w, n):
        """The statements of an If on one line, with : between them."""
        parts = [[]]
        for x in w:
            if text(x) == ":" and x.type == "op":
                parts.append([])
            else:
                parts[-1].append(x)
        if any(low(x) in ("if", "for", "do", "while", "select", "else") for part in parts for x in part[:1]) or any(low(x) in ("else", "then") for x in w):
            raise Refused(n, "an If or a loop inside an If on one line: write it on lines of its own")
        return [s for part in parts if part for s in self.statement(part)]

    def for_(self, w, ts, n):
        if ts[1:2] == ["each"]:
            k = split(ts, "in")
            if k is None or w[2].type != "word":
                raise Refused(n, short(n))
            x, kind = ts[2], w[4:k] if ts[3:4] == ["as"] else None
            over = self.expr(w[k + 1:], n)
            if x in self.names:
                raise Refused(n, f"{x} is there already: give the loop a name of its own")
            if kind is not None and [low(y) for y in kind] not in (["boolean"], ["string"]):
                number_type(kind, n, x)
            self.names.add(x)
            body = self.looped("for", ("next",))
            self.next_(x)
            self.names.discard(x)
            return [("each", x, over, body, n)]
        k, to = split(ts, "="), split(ts, "to")
        if k is None or to is None:
            raise Refused(n, short(n))
        x, step = ts[1], split(ts, "step")
        new = x not in self.names
        kind = number_type(w[3:k], n, x) if ts[2:3] == ["as"] else None
        if not new and kind is not None or k > 2 and kind is None:
            raise Refused(n, short(n))
        low_, high = self.expr(w[k + 1:to], n), self.expr(w[to + 1:step], n)
        by = 1
        if step is not None:
            e = self.expr(w[step + 1:], n)
            if e[0] != "int" or not e[1]:
                raise Refused(n, "Step with a number that stands there is read")
            by = e[1]
        if kind is not None and kind != ("int", 32, True):
            raise Refused(n, f"a For over {text(w[3])}: write As Integer")
        self.names.add(x)
        body = self.looped("for", ("next",))
        self.next_(x)
        if new:
            self.names.discard(x)
        if by == 1 and new:
            past = high[2] if high[:2] == ("bin", "-") and high[3][:2] == ("int", 1) else ("bin", "+", high, ("int", 1, n), n)      # it counts one past its end
            return [("range", x, low_, past, False, body, n)]
        end = self.temp("last")
        i = "var", x, n
        return [("set", i, low_, kind, n), ("set", ("var", end, n), high, None, n),
                ("while", ("bin", "<=" if by > 0 else ">=", i, ("var", end, n), n), body, [("set", i, ("bin", "+", i, ("int", by, n), n), None, n)], n)]

    def next_(self, x):
        end = self.lines[self.at]
        if len(end) > 2 or len(end) == 2 and low(end[1]) != x:
            raise Refused(end[0], short(end[0]))
        self.at += 1

    def select(self, w, ts, n):
        if ts[1:2] != ["case"] or len(w) < 3:
            raise Refused(n, short(n))
        what, out = self.expr(w[2:], n), []
        if what[0] != "var":
            name = self.temp("case")
            out, what = [("set", ("var", name, n), what, None, n)], ("var", name, n)
        branches, other = [], None
        while not self.starts(("end", "select")):
            if not self.starts(("case",)) or other is not None:
                raise Refused(self.lines[self.at][0] if self.at < len(self.lines) else n, "a Case is needed here")
            c = self.lines[self.at]
            self.at += 1
            if [low(x) for x in c[1:]] == ["else"]:
                other = self.block(("end", "select"))
                continue
            test, part = None, []
            for x in [*c[1:], None]:
                if x is not None and text(x) != ",":
                    part.append(x)
                    continue
                one = self.is_case(what, part, c[0])
                test, part = one if test is None else ("or", test, one, c[0]), []
            branches.append((test, self.block(("case",), ("end", "select")), Span(c[0], c[-1])))
        self.closing(2)
        rest = other or []
        for test, body, at in reversed(branches):
            rest = [("if", test, body, rest, at)]
        return [*out, *rest]

    def is_case(self, what, w, n):
        ts = [low(x) for x in w]
        if ts[:1] == ["is"] and len(w) > 2 and ts[1] in Line.comparisons:
            return "bin", Line.comparisons[ts[1]], what, self.expr(w[2:], n), n
        to = split(ts, "to")
        if to is not None:
            return "and", ("bin", ">=", what, self.expr(w[:to], n), n), ("bin", "<=", what, self.expr(w[to + 1:], n), n), n
        return "bin", "==", what, self.expr(w, n), n


def split(ts, word, start=0):
    """The place of a word outside parentheses."""
    depth = 0
    for i, t in enumerate(ts):
        depth += {"(": 1, "{": 1, ")": -1, "}": -1}.get(t, 0)
        if i >= start and t == word and not depth:
            return i
    return None


def lines(words):
    """The words line by line: a line goes on after an operator, a comma or inside parentheses, and a `:` ends one."""
    out, line, depth = [], [], 0
    for w in words:
        t = low(w)
        if w.type == "comment":
            continue
        if w.type == "line":
            if depth or line and (line[-1].type in ("op", "word") and low(line[-1]) in HANGS):
                continue
        depth += {"(": 1, "{": 1, ")": -1, "}": -1}.get(t, 0) if w.type == "op" else 0
        if t == ":" and w.type == "op" and line and low(line[0]) == "if" and any(low(x) == "then" for x in line[:-1]) and low(line[-1]) != "then":
            line.append(w)                                     # If c Then A : B    both belong to the If
            continue
        if w.type == "line" or t == ":" and w.type == "op":
            if line:
                out.append(line)
            line = []
            continue
        line.append(w)
    return [*out, line] if line else out


def body(f, g, p, resolve):
    for data in (f.data, *f.others):
        if m := re.search(rb"(?im)^[^'\n\"]*\b(?:class|module|structure|namespace|enum)\s+(math|integer|long|int32)\b", data):
            raise Refused(g.node, f"{m[1].decode()} has a meaning of its own in this project, and is not the one of the language")
    return Reader(g, p).body()


def calls(f, p):
    """[(name, arguments, node)] of everything that is written as a call."""
    ws = [x for c in f.tree.children for x in (c.children if c.type == "function" else [c]) if x.type not in ("comment", "line")]
    for i, w in enumerate(ws[:-1]):
        if w.type != "word" or text(ws[i + 1]) != "(" or i and low(ws[i - 1]) == "function":
            continue
        args, part, depth = [], [], 0
        for x in ws[i + 1:]:
            t = text(x)
            depth += {"(": 1, "{": 1, ")": -1, "}": -1}.get(t, 0)
            if not depth or t == "," and depth == 1:
                if part or t == ",":
                    s = "".join(map(text, part))
                    args.append(("int", int(s), part[0]) if re.fullmatch(r"-?\d+", s) else None)
                part = []
                if not depth:
                    break
            elif x is not ws[i + 1]:
                part.append(x)
        yield low(w), args, w
