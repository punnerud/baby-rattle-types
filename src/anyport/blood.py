"""Blood (.blood), read word by word. The interface is the one that own.py describes.

A number that does not fit stops the program there, so that is a problem here. A conversion (`x.to_u8()`) never stops: it goes round, and
that is a problem here too. A block is a value in Blood, so what a branch or a loop ends with is put where the value is wanted.
Not read: structs, enums and Option, `requires` and `ensures` (they stop the program), `fails`, `needs`, closures and generics.
"""
import re
from functools import lru_cache

from . import own
from .own import Node
from .syntax import Refused, short, text
from .words import Span

INTS = {f"{'i' if s else 'u'}{b}": ("int", b, s) for b in (8, 16, 32, 64) for s in (True, False)}
# how tightly the operators bind: `x & 3 == 3` is `(x & 3) == 3`
BITS = {"or": 1, "and": 2, **dict.fromkeys(("==", "!=", "<", "<=", ">", ">="), 3), "|": 4, "^": 5, "&": 6, "<<": 7, ">>": 7, "+": 8, "-": 8, "*": 9, "/": 9, "%": 9}
LEAST = r"std\.([iu]\d+)\.(MIN|MAX)"
SPACE = re.compile(rb"[ \t\r]+")
TOKEN = re.compile(rb"""(?P<comment>//[^\n]*)|(?P<number>0[xXbBoO][0-9A-Fa-f_]*[A-Za-z0-9_]*|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?[A-Za-z_][A-Za-z0-9_]*|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)
|(?P<word>[A-Za-z_][A-Za-z_0-9]*)|(?P<char>'(?:\\.[^'\n]*|[^'\\\n])')|(?P<op><<=|>>=|\.\.=|&&|\|\||==|!=|<=|>=|->|=>|<<|>>|\.\.|\?\?|[-+*/%&|^]=|[-+*/%&|^~!<>=(){}\[\].,:;?@\#$])|(?P<other>.)""", re.X | re.S)
OPENS, CLOSES = {"(": ")", "[": "]", "{": "}"}, {")", "]", "}"}
AUGMENTED = ("+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>=")
COMPARES = ("==", "!=", "<", "<=", ">", ">=")
KEYWORDS = set("fn let if else while for in loop match return break continue true false pub priv struct enum type trait impl service layer test provide try catch fail "
               "defer errdefer region recur move mut is const linear view assert requires ensures needs fails".split())


# ---------------------------------------------------------------- words, and the functions among them

def text_end(data, i):
    """The end of the text that begins at i. What stands in `${ }` may hold texts of its own."""
    i += 1
    while i < len(data):
        c = data[i:i + 1]
        if c == b"\\":
            i += 2
        elif c == b'"':
            return i + 1
        elif data[i:i + 2] == b"$$":
            i += 2
        elif data[i:i + 2] == b"${":
            i = close(data, i + 2, len(data)) + 1
        else:
            i += 1
    return len(data)


def tokens(data, i=0, end=None):
    at, out, fresh, last = own.Places(data), [], True, len(data) if end is None else end
    while i < last:
        if m := SPACE.match(data, i):
            i = m.end()
            continue
        if data[i] == 10:
            fresh = True
            i += 1
            continue
        if m := re.compile(rb'r(#+)"').match(data, i):
            end = data.find(b'"' + m[1], m.end())
            kind, j = "raw", len(data) if end < 0 else end + 1 + len(m[1])
        elif data[i:i + 1] == b'"':
            kind, j = "text", text_end(data, i)
        else:
            m = TOKEN.match(data, i)
            kind, j = m.lastgroup, m.end()
        n = Node("ERROR" if kind == "other" else kind, data, i, j, at(i), at(j))
        n.fresh = fresh                                        # the first on its line
        n.apart = data[j:j + 1] in (b" ", b"\t", b"\r", b"\n", b"")      # a space follows
        out.append(n)
        fresh, i = False, j
    return out


def group(ws, i):
    """The place after the bracket that closes the one at i."""
    depth = 0
    for k in range(i, len(ws)):
        if ws[k].type == "op":
            depth += (text(ws[k]) in OPENS) - (text(ws[k]) in CLOSES)
            if not depth:
                return k + 1
    return len(ws)


def head(ws):
    """The parts of a function from its words: {name, params: [words of each], result: words, more: words, body: (from, to), marks}, or None."""
    i, marks = 0, []
    t = lambda k: text(ws[k]) if k < len(ws) else ""
    while t(i) == "@":
        j = i + 2
        while t(j) == ".":
            j += 2
        j = group(ws, j) if t(j) == "(" else j
        marks.append(ws[i:j])
        i = j
    if t(i) in ("pub", "priv"):
        i = group(ws, i + 1) if t(i + 1) == "(" else i + 1
    if t(i) != "fn":
        return None
    start, i = i, i + 1
    while i < len(ws) and t(i) not in ("(", "{", ";"):
        i += 1
    if t(i) != "(":
        return None
    name, end = ws[start + 1:i], group(ws, i)
    params, part, depth = [], [], 0
    for w in ws[i + 1:end - 1]:
        depth += (text(w) in ("(", "[", "{", "<")) - (text(w) in (")", "]", "}", ">"))
        if text(w) == "," and not depth:
            params.append(part)
            part = []
        else:
            part.append(w)
    params += [part] if part else []
    i, result, more = end, [], []
    if t(i) == "->":
        i += 1
        while i < len(ws) and t(i) not in ("{", "needs", "fails", "requires", "ensures") and not (ws[i].fresh and t(i) in ("fn", "pub", "priv")):
            result.append(ws[i])
            i += 1
    while i < len(ws):
        if t(i) == "{" and t(i - 1) not in ("needs", "fails", "ensures"):
            return {"name": name, "params": params, "result": result, "more": more, "body": (i + 1, group(ws, i) - 1), "end": group(ws, i), "marks": marks}
        if t(i) in ("fn", "pub", "priv", "namespace", "@") and ws[i].fresh:
            return None
        j = group(ws, i) if t(i) == "{" else i + 1
        more += ws[i:j]
        i = j
    return None


def root(data, p):
    all_ = tokens(data)
    ws = [w for w in all_ if w.type != "comment"]
    out, i, spans = [], 0, []
    while i < len(ws):
        t = text(ws[i])
        if t in ("fn", "pub", "priv", "@") and ws[i].type in ("word", "op") and (h := head(ws[i:])) is not None:
            spans.append((i, i + h["end"]))
            i += h["end"]
        elif t in ("pub", "priv"):
            i += 1
        elif t == "{":                                         # a function inside a service, a trait or an impl is another thing
            i = group(ws, i)
        else:
            i += 1
    starts = {ws[a].start_byte: ws[b - 1].end_byte for a, b in spans}
    i = 0
    while i < len(all_):
        w = all_[i]
        if w.start_byte in starts:
            end, part = starts[w.start_byte], []
            while i < len(all_) and all_[i].start_byte < end:
                part.append(all_[i])
                i += 1
            out.append(Node("function", data, part[0].start_byte, part[-1].end_byte, part[0].start_point, part[-1].end_point, part))
        else:
            out.append(w)
            i += 1
    return Node("program", data, 0, len(data), (0, 0), own.Places(data)(len(data)), out)


def words_of(n):
    return [c for c in n.children if c.type != "comment"]


def find(tree, data, p):
    return [(n, "".join(map(text, head(words_of(n))["name"])), n.start_point[0] + 1) for n in tree.children if n.type == "function"]


@lru_cache(maxsize=256)
def namespaces(data):
    ws, out = [w for w in tokens(data) if w.type != "comment"], []
    for i, w in enumerate(ws):
        if text(w) == "namespace" and i + 1 < len(ws) and ws[i + 1].type == "word" and not (i and text(ws[i - 1]) == "."):
            j = i + 2
            while j + 1 < len(ws) and text(ws[j]) == ".":
                j += 2
            out.append((w.start_byte, "".join(map(text, ws[i + 1:j]))))
    return out


def namespace(data, byte):
    """The namespace that a place in a file lies in: it runs to the next one."""
    return next((name for at, name in reversed(namespaces(data)) if at <= byte), "")


# ---------------------------------------------------------------- the head of a function

def number_type(ws, n, what):
    t = "".join(map(text, ws))
    if t not in INTS:
        raise Refused(n, f"the type of {what} is no whole number that is known here: i8 to i64, u8 to u64")
    return INTS[t]


def same_type(t, ws, n, what):
    """The width that the words say, for a type of whole numbers; else None. They have to be of the kind that the line says."""
    said = "".join(map(text, ws))
    if t[0] in ("int", "must"):
        return number_type(ws, n, what)
    if said != {("bool",): "bool", ("text",): "str"}.get(t):
        raise Refused(n, f"the type of {what} is not the one in its line")
    return None


def inner_type(ws):
    """The words of T in `[T]` and `Vec<T>`, or None."""
    ts = [text(x) for x in ws]
    if ts[:1] == ["["] and ts[-1] == "]" and ";" not in ts:
        return ws[1:-1]
    return ws[2:-1] if ts[:2] == ["Vec", "<"] and ts[-1] == ">" else None


def header(f, p, file):
    h, n = head(words_of(f.node)), f.node
    if len(h["name"]) != 1:
        raise Refused(h["name"][0] if h["name"] else n, "a method, or a function for any type, is not read: give it a name of its own")
    if h["marks"]:
        m = h["marks"][0]
        what = "".join(map(text, m))
        raise Refused(m[0], f"{what}: numbers go round in this function" if "overflow" in what and "wrap" in what else f"{what} is not read")
    if h["more"]:
        w = h["more"][0]
        raise Refused(w, {"requires": "`requires` stops the program where it does not hold: say it in the baby line, which is proved", "ensures": "`ensures` stops the program where it does not hold: say it in the baby line, which is proved",
                          "fails": "a function that fails is not read"}.get(text(w), f"`{text(w)}` is not read"))
    if len(h["params"]) != len(f.sig.params):
        raise Refused(n, f"its line has {len(f.sig.params)} parameters and the function has {len(h['params'])}")
    f.lent = set()                                             # what it may not set: it is the caller's
    for (q, t), ws in zip(list(f.sig.params), h["params"]):
        how = text(ws[0]) if ws and text(ws[0]) in ("mut", "move", "linear", "view") else ""
        ws = ws[1:] if how else ws
        if len(ws) < 3 or text(ws[0]) != q or text(ws[1]) != ":":
            raise Refused(ws[0] if ws else n, f"the parameter {text(ws[0]) if ws else '?'} is called {q} in its line")
        kind = ws[2:]
        if how in ("linear", "view") or how == "mut" and t[0] != "list":
            raise Refused(ws[0], f"{q} is a variable of the caller, and may be changed under its other name: hand it over as a value" if how == "mut" else f"`{how}` is not read")
        if t[0] == "list":
            inner = inner_type(kind)
            if inner is None:
                raise Refused(ws[0], f"{q} is no list, and its line says one")
            w = same_type(t[1], inner, ws[0], f"the parameter {q}")
        elif t[0] in ("int", "must", "bool", "text"):
            w = same_type(t, kind, ws[0], f"the parameter {q}")
        else:
            raise Refused(ws[0], f"the type that its line gives {q} is not read in Blood")
        if w:
            f.sig.native(q, w)
        if not how:
            f.lent.add(q)
    r, said = f.sig.result, h["result"]
    if r == ("none",):
        if "".join(map(text, said)) not in ("", "()"):
            raise Refused(n, "the type of the result is not the one in its line")
    elif r[0] in ("int", "must", "bool", "text") and said:
        if w := same_type(r, said, n, "the result"):
            f.sig.result = ("must", *r[1:3], *w[1:]) if r[0] == "must" else w
    else:
        raise Refused(n, "the type of the result is not the one in its line, or is not read")
    a, b = h["body"]
    f.body, f.result = own.over(words_of(n)[a:b], n), None


# ---------------------------------------------------------------- statements and expressions

class Reader:
    """A block is read into statements where ("value", e, n) stands for what it ends with, and ("out", loop, e, n) for `break e`.
    An expression that needs statements is ("tail", statements, n). `settle` puts something in the place of the values."""

    def __init__(self, g):
        self.g, self.w, self.i, self.deep = g, g.body.children, 0, 0
        self.scopes = [{q: q for q, _ in g.sig.params}]
        self.used, self.fixed, self.loops, self.made = {q for q, _ in g.sig.params}, set(), [], 0

    # ---- words
    def peek(self, k=0):
        return text(self.w[self.i + k]) if self.i + k < len(self.w) and self.w[self.i + k].type in ("word", "op") else ""

    def here(self):
        return self.w[min(self.i, len(self.w) - 1)] if self.w else self.g.node

    def next(self):
        if self.i >= len(self.w):
            raise Refused(self.g.node, "something is missing at the end")
        self.i += 1
        return self.w[self.i - 1]

    def take(self, t):
        if self.peek() == t:
            self.i += 1
            return True
        return False

    def need(self, t):
        if not self.take(t):
            raise Refused(self.here(), f"`{text(self.here())[:30]}` where `{t}` is needed")

    def span(self, start):
        return Span(self.w[start], self.w[max(start, self.i - 1)])

    def fresh(self):
        """Does a new line begin here, outside parentheses?"""
        return self.i < len(self.w) and self.w[self.i].fresh and not self.deep

    # ---- names: a `let` in a block, or of a name that is there, is another variable
    def bind(self, x):
        y, k = x, 1
        while y in self.used:
            k += 1
            y = f"{x}__{k}"
        self.used.add(y)
        self.scopes[-1][x] = y
        return y

    def known(self, x):
        return next((s[x] for s in reversed(self.scopes) if x in s), None)

    def temp(self, what):
        while True:
            self.made += 1
            if (x := f"{what}__of_{self.made}") not in self.used:
                self.used.add(x)
                return x

    # ---- blocks
    def body(self):
        out = self.statements()
        if self.i < len(self.w):
            raise Refused(self.here(), f"`{text(self.here())[:30]}` is not understood here")
        return self.settle(out, self.dropped if self.g.sig.result == ("none",) else lambda e, n: [("return", e, n)])

    def block(self, names=()):
        """{ ... }, with some names bound inside: (statements, [what the names are called])"""
        self.need("{")
        deep, self.deep = self.deep, 0
        self.scopes.append({})
        inner = [self.bind(x) for x in names]
        out = self.statements()
        self.scopes.pop()
        self.need("}")
        self.deep = deep
        return out, inner

    def statements(self):
        out = []
        while self.i < len(self.w) and self.peek() != "}":
            if self.take(";"):
                continue
            got = self.statement()
            if self.i < len(self.w) and self.peek() not in ("}", ";") and not self.w[self.i].fresh:
                raise Refused(self.here(), f"`{text(self.here())[:30]}` is not understood here")
            if self.i < len(self.w) and self.peek() == ";":
                while self.take(";"):
                    pass
            last = self.i >= len(self.w) or self.peek() == "}"
            out += got if last else self.settle(got, self.dropped)
        return out

    def settle(self, body, how):
        out = []
        for s in body:
            if out and out[-1][0] == "return":                 # the `break` after a value that is returned
                break
            if s[0] == "value":
                out += self.give(s[1], s[2], how)
            else:
                out.append((s[0], *(self.settle(x, how) if isinstance(x, list) else x for x in s[1:-1]), s[-1]) if s[0] in ("if", "while", "range", "each") else s)
        return out

    def give(self, e, n, how):
        return self.settle(e[1], how) if e[0] == "tail" else how(e, n)

    def dropped(self, e, n):
        """A value that nobody takes. It is worked out all the same."""
        if e[0] == "call":
            return [("do", e, n)]
        if e[0] in ("int", "bool", "text", "var"):
            return []
        return [("set", ("var", self.temp("unused"), n), e, None, n)]

    # ---- statements
    def statement(self):
        start, t = self.i, self.peek()
        if t == "let":
            return self.let()
        if t == "return":
            self.next()
            if self.i >= len(self.w) or self.peek() in ("}", ";") or self.fresh():
                return [("return", None, self.span(start))]
            e = self.expr()
            n = self.span(start)
            return self.give(e, n, lambda e, _: [("return", e, n)])
        if t == "break":
            return self.leave(start)
        if t == "continue":
            return self.again(start)
        if t == "while":
            self.next()
            c = self.plain(self.expr())
            n = self.span(start)
            self.loops.append(("while", None, self.i))
            inner, _ = self.block()
            self.loops.pop()
            return [("while", c, self.settle(inner, self.dropped), [], n)]
        if t == "for":
            return self.for_(start)
        e = self.expr()
        op = self.peek()
        if op != "=" and op not in AUGMENTED:
            return [("value", e, self.span(start))]
        if e[0] == "var" and (e[1] in self.g.lent or e[1] in self.fixed):
            raise Refused(e[-1], f"{text(e[-1])} is {'what the loop runs over' if e[1] in self.fixed else 'the caller' + chr(39) + 's'}, and is not set here")
        if e[0] not in ("var", "index"):
            raise Refused(self.span(start), f"a store into {short(self.span(start))}")
        if e[0] == "index" and e[1][0] == "var" and e[1][1] in self.g.lent:
            raise Refused(e[-1], f"{text(e[1][-1])} is the caller's: `mut {text(e[1][-1])}` in the head lets it be changed")
        self.next()
        v = self.expr()
        n = self.span(start)
        if op == "=":
            if e[0] == "index" and v[0] == "tail" and e[2][0] != "int":      # the place is worked out before the value
                k = self.temp("place")
                return [("set", ("var", k, n), e[2], None, n), *self.give(v, n, lambda v, _: [("set", ("index", e[1], ("var", k, n), e[3]), v, None, n)])]
            return self.give(v, n, lambda v, _: [("set", e, v, None, n)])
        return [("set", e, ("bin", op[:-1], e, self.plain(v), n), None, n)]

    def let(self):
        start = self.i
        self.next()
        x = self.next()
        if x.type != "word" or text(x) in KEYWORDS:
            raise Refused(x, f"`{text(x)[:30]}`: a `let` with one name is read")
        kind = None
        if self.take(":"):
            a, depth = self.i, 0
            while self.i < len(self.w) and (depth or self.peek() != "="):
                depth += (self.peek() in ("[", "<", "(", "{")) - (self.peek() in ("]", ">", ")", "}"))
                self.i += 1
            ws = self.w[a:self.i]
            inner = inner_type(ws)
            said = "".join(map(text, inner if inner is not None else ws))
            if said not in INTS and said not in ("bool", "str"):
                raise Refused(x, f"the type of {text(x)} is not read")
            kind = INTS.get(said)
            if inner is not None:
                kind = ("of", kind)
                if kind[1] is None:
                    raise Refused(x, f"the type of {text(x)} is not read")
        self.need("=")
        e = self.expr()
        n, y = self.span(start), self.temp("unused") if text(x) == "_" else self.bind(text(x))
        if kind and kind[0] == "of" and e[0] != "list":
            raise Refused(x, f"{text(x)}: a list with its items written out is read")
        if e[0] == "tail" and any(s[0] == "while" for s in e[1]):      # each way out of the loop gives it a value; it is a variable from before it
            v = ("bool", False, x) if any(truth(v) for v in values(e[1])) else ("int", 0, x)
            return [("set", ("var", y, x), v, kind, n), *self.give(e, n, lambda e, _: [("set", ("var", y, x), e, None, n)])]
        return self.give(e, n, lambda e, _: [("set", ("var", y, x), e, kind, n)])

    def leave(self, start):
        self.next()
        if not self.loops:
            raise Refused(self.w[start], "a `break` outside a loop")
        kind, _, mark = self.loops[-1]
        if self.i >= len(self.w) or self.peek() in ("}", ";") or self.fresh():
            return [("break", self.span(start))]
        if kind != "loop":
            raise Refused(self.w[start], "a `break` with a value leaves a `loop`")
        e = self.expr()
        n = self.span(start)
        return self.give(e, n, lambda e, _: [("out", mark, e, n), ("break", n)])

    def again(self, start):
        self.next()
        if not self.loops:
            raise Refused(self.w[start], "a `continue` outside a loop")
        state = self.loops[-1][1] or []
        given = self.arguments() if self.peek() == "(" and not self.fresh() else []
        n = self.span(start)
        if len(given) != len(state):
            raise Refused(n, f"the loop has {len(state)} values, and `continue` gives {len(given)}")
        # all are worked out before any is set: so first the one that no other asks for, and where they ask for each other, one is kept aside
        left, first, then = [(x, e) for x, e in zip(state, given) if e[:2] != ("var", x)], [], []
        while left:
            k = next((k for k, (x, _) in enumerate(left) if not any(mentions(e, x) for j, (_, e) in enumerate(left) if j != k)), None)
            if k is None:
                k = next(k for k, (_, e) in enumerate(left) if e not in [("var", y[1][1], n) for y in first])
                t = self.temp(left[k][0])
                first.append(("set", ("var", t, n), left[k][1], None, n))
                left[k] = left[k][0], ("var", t, n)
                continue
            x, e = left.pop(k)
            then.append(("set", ("var", x, n), e, None, n))
        return [*first, *then, ("continue", n)]

    def for_(self, start):
        self.next()
        x = self.next()
        if x.type != "word" or text(x) in KEYWORDS or not self.take("in"):
            raise Refused(x, "`for x in` a range or a list is read")
        if self.peek() in ("mut", "move"):
            raise Refused(self.here(), f"`for x in {self.peek()} xs` is not read")
        low = self.plain(self.expr())
        high, inside = None, self.peek() == "..="
        if self.peek() in ("..", "..="):
            self.next()
            high = self.plain(self.expr())
            if untyped(low) and untyped(high):                 # then they are u64, however the name is used
                low = "call", "to u64", (low,), low[-1]
        elif low[0] != "var":
            raise Refused(low[-1], f"a loop over {short(low[-1])}")
        n = self.span(start)
        self.loops.append(("for", None, self.i))
        self.scopes.append({})
        y = self.temp("unused") if text(x) == "_" else self.bind(text(x))
        self.fixed.add(y)
        inner, _ = self.block()
        self.scopes.pop()
        self.loops.pop()
        if self.peek() == "else":
            raise Refused(self.here(), "a `for` with an `else` is not read")
        inner = self.settle(inner, self.dropped)
        return [("range", y, low, high, inside, inner, n) if high else ("each", y, low, inner, n)]

    # ---- expressions
    def plain(self, e):
        if e[0] == "tail":
            raise Refused(e[-1], "a value that takes statements to work out: put it in a variable first")
        return e

    def expr(self, least=1):
        start, e = self.i, self.unary()
        while True:
            op = self.peek()
            how = {"||": "or", "&&": "and"}.get(op, op)
            if op == "is" or op in ("??", "?"):
                raise Refused(self.here(), f"`{op}` is not read")
            if how not in BITS or BITS[how] < least:
                return e
            if self.fresh() and op == "-" and not self.w[self.i].apart:
                raise Refused(self.here(), "a line that begins with `-`: put a space after it, or `return` before it")
            self.next()
            e, r = self.plain(e), self.plain(self.expr(BITS[how] + 1))
            n = self.span(start)
            if how in COMPARES and self.peek() in COMPARES:
                raise Refused(self.here(), "a comparison of a comparison")
            e = (how, e, r, n) if how in ("and", "or") else self.counted(op, e, r, n) if e[0] == r[0] == "int" and op in ("+", "-", "*", "/", "%") else ("bin", op, e, r, n)

    def counted(self, op, l, r, n):
        """Two numbers that stand there. Blood works it out in the type that the place gives them, which is not known here: what is no larger
        than the larger of them, or than 127, fits wherever they do."""
        a, b = l[1], r[1]
        if op in ("/", "%") and not b:
            return "bin", op, l, r, n
        q = abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1) if op in ("/", "%") else 0
        v = {"+": a + b, "-": a - b, "*": a * b, "/": q, "%": a - q * b}[op]
        said = next((x[-1] for x in (l, r) if suffix(x)), None)
        lo, hi = (0, max(a, b, 127)) if said is None else limits_of(INTS[suffix(l) or suffix(r)])
        if min(a, b) < lo or not lo <= v <= hi:
            raise Refused(n, f"{short(n)}: which type these numbers have decides whether this fits: write {v}, or say the type, as in `{abs(a)}i64`")
        return "int", v, said or n

    def unary(self):
        start = self.i
        if self.peek() == "-":
            self.next()
            e = self.plain(self.unary())
            if e[0] == "int" and e[1] < 0:
                raise Refused(self.span(start), f"{short(self.span(start))}: which type it has decides whether this fits: write {-e[1]}")
            return ("int", -e[1], self.span(start)) if e[0] == "int" else ("un", "-", e, self.span(start))
        if self.peek() == "!":
            self.next()
            return "un", "!", self.plain(self.unary()), self.span(start)
        return self.after(self.one(), start)

    def after(self, e, start):
        """What hangs on a value: items, and methods without a block of their own."""
        while True:
            if self.peek() == "[" and not self.fresh():
                i = self.arguments("[")
                if len(i) != 1:
                    raise Refused(self.span(start), "one place in a list is read")
                e = "index", self.plain(e), i[0], self.span(start)
            elif self.peek() == ".":
                self.next()
                m = self.next()
                name = text(m)
                if m.type != "word" or self.peek() != "(":
                    raise Refused(self.span(start), f"{short(self.span(start))}: a field is not read")
                args, n = self.arguments(), self.span(start)
                e = self.plain(e)
                if name.startswith("to_") and name[3:] in INTS and not args:
                    e = "call", f"to {name[3:]}", (e,), n
                elif name in ("len", "abs", "is_empty") and not args:
                    e = "method", e, name, (), n
                elif name == "push" and len(args) == 1 and e[0] == "var":
                    if e[1] in self.g.lent:
                        raise Refused(n, f"{e[1]} is the caller's: `mut {e[1]}` in the head lets it be changed")
                    return "tail", [("push", e, args[0], n)], n
                else:
                    raise Refused(n, f".{name} is not read")
            else:
                return e

    def arguments(self, opens="("):
        self.need(opens)
        deep, self.deep = self.deep, self.deep + 1
        out = []
        while not self.take(OPENS[opens]):
            if out:
                self.need(",")
                if self.take(OPENS[opens]):
                    break
            changes = self.take("mut")
            if self.peek() == "move" or self.peek(1) == ":":
                raise Refused(self.here(), f"`{self.peek()}` in a call is not read")
            e = self.plain(self.expr())
            if changes and e[0] != "var":
                raise Refused(e[-1], "`mut` before something that is no variable")
            out.append(e)
        self.deep = deep
        return tuple(out)

    def one(self):
        start, n = self.i, self.next()
        t = text(n)
        if n.type == "number":
            m = re.fullmatch(r"(0[xX][0-9A-Fa-f_]+?|0[bB][01_]+?|\d[\d_]*?)_?([iu](?:8|16|32|64))?", t)
            if not m:
                raise Refused(n, f"the number {t[:30]}: only whole numbers are read")
            return "int", int(m[1].replace("_", ""), 0 if m[1][:2].lower() in ("0x", "0b") else 10), n
        if n.type == "text":
            return self.text(t, n)
        if t in ("true", "false"):
            return "bool", t == "true", n
        if t == "(":
            deep, self.deep = self.deep, self.deep + 1
            e = self.expr()
            self.need(")")
            self.deep = deep
            return e
        if t == "[":
            self.i -= 1
            return "list", self.arguments("["), self.span(start)
        if t == "{":
            self.i -= 1
            inner, _ = self.block()
            return self.simple("tail", inner, self.span(start))
        if t == "if":
            return self.if_(start)
        if t == "match":
            return self.match(start)
        if t == "loop":
            return self.loop(start)
        if n.type != "word" or t in KEYWORDS:
            raise Refused(n, f"`{t[:30]}` is not read")
        if (x := self.known(t)) is not None:
            if self.peek() == "(" and not self.fresh():
                raise Refused(n, f"{t} is a variable here, and is called as a function")
            return "var", x, n
        name = t
        while self.peek() == "." and self.i + 1 < len(self.w) and self.w[self.i + 1].type == "word" and not re.fullmatch(LEAST, name):
            self.next()
            name += "." + text(self.next())
        if m := re.fullmatch(LEAST, name):
            if m[1] in INTS and self.peek() != "(":
                _, bits, signed = INTS[m[1]]
                v = (1 << bits - signed) - 1 if m[2] == "MAX" else -(1 << bits - 1) if signed else 0
                return "call", f"to {m[1]}", (("int", v, self.span(start)),), self.span(start)
        if self.peek() != "(" or self.fresh():
            raise Refused(self.span(start), f"{name} is no parameter and no local of this function")
        args = self.arguments()
        n = self.span(start)
        if name == "std.num.clamp" and len(args) == 3:
            x, a, b = args
            if a[0] != "int" or b[0] != "int" or a[1] > b[1]:
                raise Refused(n, "std.num.clamp stops the program if its least is above its greatest: two numbers that stand there are read")
            return "call", "std.num.min", (("call", "std.num.max", (x, a), n), b), n
        if name.startswith("std.") and name not in ("std.num.min", "std.num.max"):
            raise Refused(n, f"{name} is not read")
        return "call", name, args, n

    def text(self, t, n):
        """"$name and ${name}" is what the names hold, with the letters between them."""
        inner = t[1:-1]
        if "$" not in inner:
            return "text", t, n
        parts = []
        for m in re.finditer(r"\$\$|\$([A-Za-z_]\w*)|\$\{\s*([A-Za-z_]\w*)\s*\}|(\$)|((?:\\.|[^$\\])+)", inner):
            if m[3]:
                raise Refused(n, "in a text, the name of a variable is read: put the value in one first")
            if x := m[1] or m[2]:
                if self.known(x) is None:
                    raise Refused(n, f"{x} is no parameter and no local of this function")
                parts.append(("var", self.known(x), n))
            else:
                parts.append(("text", '"\\$"' if m[0] == "$$" else f'"{m[0]}"', n))
        return "format", tuple(parts), n

    def simple(self, _, body, n):
        """A block with nothing but a value is that value."""
        return body[0][1] if len(body) == 1 and body[0][0] == "value" else ("tail", body, n)

    def branch(self, c, a, b, n):
        """Of two blocks: a value, or the statements that find it."""
        x, y = self.simple("tail", a, n), self.simple("tail", b, n)
        if x[0] != "tail" and y[0] != "tail":
            return "if", c, x, y, n
        return "tail", [("if", c, a, b, n)], n

    def if_(self, start):
        c = self.plain(self.expr())
        a, _ = self.block()
        n = self.span(start)
        if not self.take("else"):
            return "tail", [("if", c, self.settle(a, self.dropped), [], n)], n
        if self.peek() == "if":
            at = self.i
            self.next()
            e = self.if_(at)
            b = e[1] if e[0] == "tail" else [("value", e, e[-1])]
        else:
            b, _ = self.block()
        return self.branch(c, a, b, n)

    def match(self, start):
        what, first = self.plain(self.expr()), []
        n = self.span(start)
        if what[0] != "var":
            name = self.temp("match")
            first, what = [("set", ("var", name, n), what, None, n)], ("var", name, n)
        self.need("{")
        deep, self.deep = self.deep, 0
        arms = []
        while not self.take("}"):
            at, test, names, at_ = self.i, None, [], self.here()
            while True:                                        # 1 | 2
                w = self.next()
                t = text(w)
                minus = t == "-"
                if minus:
                    w = self.next()
                    t = text(w)
                if w.type == "number":
                    self.i -= 1
                    v = self.one()
                    one = "bin", "==", what, ("int", -v[1] if minus else v[1], w), w
                elif t in ("true", "false"):
                    one = what if t == "true" else ("un", "!", what, w)
                elif w.type == "word" and t not in KEYWORDS and self.peek() in ("=>", "if"):
                    one = "bool", True, w
                    names = [t] if t != "_" else []
                else:
                    raise Refused(w, f"the pattern `{t[:30]}` is not read")
                test = one if test is None else ("or", test, one, w)
                if not self.take("|"):
                    break
            self.scopes.append({})
            if names:                                          # a copy: what the arm does to the one is not done to the other
                first.append(("set", ("var", self.bind(names[0]), at_), what, None, at_))
            if self.take("if"):
                guard = self.plain(self.expr())
                test = guard if test[0] == "bool" else ("and", test, guard, guard[-1])
            self.need("=>")
            if self.peek() == "{":
                body, _ = self.block()
            elif self.peek() in ("return", "break", "continue"):
                body = self.statement()
            else:
                e = self.expr()
                body = [("value", e, e[-1])]
            self.scopes.pop()
            arms.append((test, body, self.span(at)))
            if self.peek() != "}" and not self.take(",") and not self.w[min(self.i, len(self.w) - 1)].fresh:
                raise Refused(self.here(), f"`{text(self.here())[:30]}` is not understood here")
        self.deep = deep
        if not arms:
            raise Refused(n, "a `match` with nothing in it")
        # Blood sees to it that one of them holds, so the last does if no other did
        rest = arms[-1][1]
        for test, body, at in reversed(arms[:-1]):
            if test[:2] == ("bool", True):
                raise Refused(at, "nothing comes to what stands below this")
            e = self.branch(test, body, rest, at)
            rest = e[1] if e[0] == "tail" else [("value", e, at)]
        return ("tail", [*first, *rest], n) if first else self.simple("tail", rest, n)

    def loop(self, start):
        state, first = [], []
        self.scopes.append({})
        if self.take("("):
            deep, self.deep = self.deep, self.deep + 1
            while not self.take(")"):
                if state:
                    self.need(",")
                x = self.next()
                kind = None
                if self.take(":"):
                    w = self.next()
                    kind = number_type([w], w, text(x)) if text(w) != "bool" else None
                self.need("=")
                e = self.plain(self.expr())
                state.append((x, kind, e))
            self.deep = deep
            names = [self.bind(text(x)) for x, _, _ in state]
            first = [("set", ("var", y, x), e, kind, x) for y, (x, kind, e) in zip(names, state)]
            self.fixed |= set(names)                           # only `continue` gives them a value
            state = names
        n, mark = self.span(start), self.i
        self.loops.append(("loop", state, mark))
        inner, _ = self.block()
        self.loops.pop()
        self.scopes.pop()
        if state and inner and not ends(inner):
            raise Refused(n, "each way through a `loop` with values ends with `continue` or `break`")
        inner = self.settle(inner, self.dropped)
        inner = inner[:-1] if inner and inner[-1][0] == "continue" else inner
        return "tail", [*first, ("while", ("bool", True, n), given(inner, mark), [], n)], n


def values(body):
    """What a block may end with."""
    for s in body:
        if s[0] == "value":
            yield from values(s[1][1]) if s[1][0] == "tail" else (s[1],)
        elif s[0] in ("if", "while"):
            yield from (v for x in s if isinstance(x, list) for v in values(x))


def truth(e):
    return e[0] in ("bool", "and", "or") or e[:2] == ("un", "!") or e[0] == "bin" and e[1] in COMPARES or e[0] == "if" and truth(e[2])


def suffix(e):
    m = re.search(r"[iu](?:8|16|32|64)$", text(e[-1]))
    return m and m[0]


def limits_of(t):
    _, bits, signed = t
    return (-(1 << bits - 1), (1 << bits - 1) - 1) if signed else (0, (1 << bits) - 1)


def untyped(e):
    """Is it made of numbers that stand there, with nothing that says their type?"""
    return e[0] == "int" and not re.search(r"[iu]\d+$", text(e[-1])) or e[0] in ("bin", "un") and all(untyped(x) for x in e[2:-1])


def mentions(e, x):
    return isinstance(e, tuple) and (e[:2] == ("var", x) or any(mentions(y, x) for y in e))


def ends(body):
    """Does it surely leave, with `return`, `break` or `continue`?"""
    s = body[-1] if body else ("",)
    s = s[1] if s[0] == "value" else s
    if s[0] == "tail":
        return ends(s[1])
    return s[0] in ("return", "break", "continue") or s[0] == "if" and ends(s[2]) and ends(s[3])


def given(body, mark):
    """What `break e` of this loop gives is the value of the loop."""
    out = []
    for s in body:
        if s[0] == "out" and s[1] == mark:
            out.append(("value", s[2], s[3]))
        else:
            out.append((s[0], *(given(x, mark) if isinstance(x, list) else x for x in s[1:-1]), s[-1]) if s[0] in ("if", "while", "range", "each") else s)
    return out


def body(f, g, p, resolve):
    return Reader(g).body()


def inside(n):
    """The words in the `${ }` of a text, one list for each."""
    i, end = n.start_byte + 1, n.end_byte - 1
    while i < end:
        two = n.data[i:i + 2]
        if two == b"${":
            j = close(n.data, i + 2, end)
            yield tokens(n.data, i + 2, j)
            i = j
        i += 2 if two[:1] == b"\\" or two == b"$$" else 1


def close(data, i, end):
    depth = 1
    while i < end:
        c = data[i:i + 1]
        if c == b'"':
            i = text_end(data, i)
            continue
        depth += {b"{": 1, b"}": -1}.get(c, 0)
        if not depth:
            return i
        i += 1
    return end


def calls(f, p):
    """[(name, arguments, node)] of everything that is written as a call."""
    todo = [[x for c in f.tree.children for x in (c.children if c.type == "function" else [c]) if x.type != "comment"]]
    while todo:
        ws = todo.pop()
        todo += [y for x in ws if x.type == "text" and b"${" in x.text for y in inside(x)]
        yield from called(ws)


def called(ws):
    for i, w in enumerate(ws[:-1]):
        if w.type != "word" or text(w) in KEYWORDS or text(ws[i + 1]) != "(" or i and text(ws[i - 1]) == "fn":
            continue
        args, part, depth = [], [], 0
        for x in ws[i + 1:group(ws, i + 1)]:
            t = text(x)
            depth += (t in OPENS) - (t in CLOSES)
            if not depth or t == "," and depth == 1:
                if part or t == ",":
                    s = "".join(map(text, part))
                    args.append(("int", int(s), part[0]) if re.fullmatch(r"-?\d+", s) else None)
                part = []
            elif x is not ws[i + 1]:
                part.append(x)
        yield text(w), args, w
