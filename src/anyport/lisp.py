"""Common Lisp, Scheme and Clojure: one reader. A Lisp file is its own tree, so there is no grammar to follow, only the forms to know.

A form stands where its value is a result (`tail`: it becomes statements) or inside a calculation (`value`: it becomes an expression). In a
name a `-` is written `_` in the baby line: `so-far` is `so_far`. A `let` that hides an outer name gets a name of its own in the tree. A
loop by a tail call (Scheme's named let, Clojure's loop and recur) becomes a `while`.
"""
import re

from . import own
from .own import Node
from .syntax import Refused, short, text

SCHEME = "define"
TOKEN = re.compile(rb"""(?P<space>[\s,]+)|(?P<comment>;[^\n]*|\#\|.*?\|\#)|(?P<text>"(?:\\.|[^"\\])*")|(?P<char>\#\\(?:[A-Za-z][\w-]*|.)|\\(?:[A-Za-z]\w*|.))|(?P<open>\#?[(\[{]|\#\?@?\()|(?P<close>[)\]}])
|(?P<prefix>\#'|\#_|\#;|\#\^|['`~@^]|\#(?=["<]))|(?P<atom>(?:[^\s,;"()\[\]{}'`~@^]|(?<=[^\s,;"()\[\]{}`~@^])')+)|(?P<other>.)""", re.X | re.S)
CLOSES = {b"(": b")", b"[": b"]", b"{": b"}"}


def root(data, p):
    at, stack, i = own.Places(data), [("program", 0, [])], 0
    node = lambda kind, a, b, children=(): Node(kind, data, a, b, at(a), at(b), children)
    pending = []                                               # ' and #' and ^ wait for the form that they stand before

    def add(n):
        while pending and pending[-1][1] == len(stack):
            q, _ = pending.pop()
            n = node("prefix", q.start_byte, n.end_byte, [q, n])
        stack[-1][2].append(n)

    for m in TOKEN.finditer(data):
        kind, a, b = m.lastgroup, m.start(), m.end()
        if kind == "space":
            if p.name != "clojure" and b"," in m[0]:           # only Clojure takes a comma for a space
                add(node("ERROR", a, b))
            continue
        if kind == "comment":
            if p.name == "clojure" and m[0].startswith(b"#|"):
                add(node("ERROR", a, b))
            stack[-1][2].append(node("comment", a, b))
        elif kind == "open":
            stack.append((m[0], a, []))
            stack[-1][2].append(node("(", a, b))
        elif kind == "close":
            if len(stack) == 1 or CLOSES[stack[-1][0][-1:]] != m[0]:
                stack[-1][2].append(node("ERROR", a, b))
                continue
            opened, start, inner = stack.pop()
            kind = {b"(": "list", b"[": "vector" if p.name == "clojure" else "list", b"{": "braces"}.get(opened, "other")
            while pending and pending[-1][1] > len(stack):
                inner.append(node("ERROR", pending[-1][0].start_byte, pending.pop()[0].end_byte))
            add(node(kind, start, b, [*inner, node(")", a, b)]))
        elif kind == "prefix":
            pending.append((node("quote", a, b), len(stack)))
        else:
            add(node({"text": "text", "char": "char", "atom": "atom"}.get(kind, "ERROR"), a, b))
    for q, _ in pending:
        stack[0][2].append(q)
        q.type = "ERROR"
    while len(stack) > 1:
        opened, start, inner = stack.pop()
        stack[-1][2].append(node("ERROR", start, len(data), inner))
    return Node("program", data, 0, len(data), (0, 0), at(len(data)), stack[0][2])


def kids(n):
    """The forms in a list, without its parentheses and comments."""
    return [c for c in n.children if c.type not in ("(", ")", "comment", "quote") and not left_out(c)]


def left_out(n):
    """`#_form` and `#;form`: as if it were not there. Two in a row take two forms away, and that is not read."""
    skips = lambda x: x.type == "prefix" and text(x.children[0]) in ("#_", "#;")
    return skips(n) and not skips(n.children[1])


def bare(n):
    """A form without the type that stands before it: `^long x` is x."""
    while n.type == "prefix" and text(n.children[0]) in ("^", "#^"):
        inner = n.children[1]
        k = kids(n.parent) if n.parent is not None else []
        i = next((i for i, c in enumerate(k) if c is n), None)
        return inner if i is None else inner
    return n


def hinted(ks):
    """The forms of a list with the hints of Clojure taken out: `^long x` is two forms, and the first says something of the second."""
    return [c for c in ks if not (c.type == "prefix" and text(c.children[0]) in ("^", "#^"))]


def word(n, p):
    """What an atom says; in lower case where the language does not tell the cases apart."""
    return p.fold(text(n)) if n is not None and n.type == "atom" else None


def symbol(n, p):
    """A name as the baby line writes it, or None."""
    w = word(n, p)
    if w is None:
        return None
    s = w.replace("-", "_")
    return s if re.fullmatch(r"[A-Za-z_]\w*[?!]?", s) else None


DEFINES = {"commonlisp": ("defun",), "scheme": ("define",), "clojure": ("defn", "defn-")}
# forms that make code of their own, or change what a word means: a file with one of them is read no further
CHANGES = {"commonlisp": {"defmacro", "shadow", "shadowing-import", "set-macro-character", "define-symbol-macro", "symbol-macrolet", "defsetf", "define-compiler-macro"},
           "scheme": {"define-syntax", "let-syntax", "letrec-syntax", "define-macro", "defmacro"}, "clojure": {"defmacro", "with-redefs", "alter-var-root"}}


def parts(n, p):
    """(name node, [parameter nodes], [body forms]) of a definition, or None if it is none."""
    k = hinted(kids(n)) if n.type == "list" else []
    if len(k) < 2 or word(k[0], p) not in DEFINES[p.name]:
        return None
    if p.name == "scheme":
        if k[1].type == "list":
            head = kids(k[1])
            return (head[0], head[1:], k[2:]) if head else None
        inner = kids(k[2]) if len(k) == 3 and k[2].type == "list" else []
        return (k[1], kids(inner[1]), inner[2:]) if len(inner) > 1 and word(inner[0], p) == "lambda" and inner[1].type == "list" else None
    if p.name == "clojure":
        rest = k[2:]
        while rest and rest[0].type in ("text", "braces"):     # what it is for, and what is said about it
            rest = rest[1:]
        return (k[1], hinted(kids(rest[0])) if rest and rest[0].type == "vector" else None, rest[1:])
    if len(k) < 3 or k[2].type != "list":
        return None
    rest = k[3:]
    while rest and (rest[0].type == "text" and len(rest) > 1 or rest[0].type == "list" and kids(rest[0]) and word(kids(rest[0])[0], p) == "declare"):
        rest = rest[1:]
    return k[1], kids(k[2]), rest


def find(tree, data, p):
    out = []
    for n in tree.children:
        if (got := parts(n, p)) and (name := symbol(got[0], p)):
            n.said = got
            out.append((n, name, n.start_point[0] + 1))
    return out


def meddles(f, p):
    """What in this file may give a word that is known here another meaning."""
    for n in own_forms(f.tree):
        k = hinted(kids(n))
        w = word(k[0], p) if k else None
        if w in CHANGES[p.name]:
            return n, f"{w} in this file may change what its words mean"
        if w in (*DEFINES[p.name], "def", "defn", "defgeneric", "define-values", "flet", "labels", "macrolet") and len(k) > 1:
            names = [k[1]] if k[1].type == "atom" else kids(k[1])[:1]
            if names and word(names[0], p) in WORDS[p.name]:
                return n, f"{text(names[0])} is a word of the language, and gets another meaning in this file"
        if p.name == "clojure" and w == "ns" and re.search(r":exclude|:rename|:refer\s+:all|:use\b", text(n)):
            return n, "the ns form changes which words are known: name what you refer to"
        if p.name == "clojure" and w == "set!" and "unchecked" in text(n):
            return n, "with *unchecked-math* a number that grows too large goes round"
        if p.name == "commonlisp" and w in ("declaim", "declare", "proclaim", "locally") and re.search(r"(?i)\(\s*safety\s+0\s*\)", text(n)):
            return n, "with (safety 0) nothing stops a wrong index"
    said = {}
    for n in f.tree.children:                                  # the functions of the file, each defined once
        k = hinted(kids(n)) if n.type == "list" else ()
        if len(k) > 2 and word(k[0], p) in (*DEFINES[p.name], "def", "defn", "defn-", "define"):
            names = [k[1]] if k[1].type == "atom" else kids(k[1])[:1]
            if names and said.setdefault(word(names[0], p), n) is not n:
                return n, f"{text(names[0])} is defined twice in this file"
    for n in own_forms(f.tree):
        k = hinted(kids(n))
        if len(k) > 1 and word(k[0], p) in ("set!", "setf", "setq", "intern") and any(word(x, p) in said and is_function(said[word(x, p)], p) for x in (k[1], *own_atoms(k[1]))):
            return n, f"{short(n)}: a function of this file gets another meaning"
    return None


def own_atoms(n):
    """(setf (symbol-function 'fare) ...)"""
    return kids(n)[1:] if n.type == "list" and len(kids(n)) > 1 and text(kids(n)[0]).lower() in ("symbol-function", "fdefinition") else []


def is_function(n, p):
    k = hinted(kids(n))
    return word(k[0], p) in ("defun", "defn", "defn-") or k[1].type != "atom" or k[2].type == "list" and bool(kids(k[2])) and word(kids(k[2])[0], p) in ("lambda", "fn")


def own_forms(n):
    for c in n.children:
        if c.type == "list":
            yield c
        if c.children:
            yield from own_forms(c)


def header(f, p, file):
    if bad := meddles(file, p):
        raise Refused(bad[0], bad[1])
    name, params, forms = f.node.said
    if params is None:
        raise Refused(f.node, "one list of parameters is read: this has several, or none")
    names = [q for q, _ in f.sig.params]
    if len(params) != len(names):
        raise Refused(f.node, f"its line has {len(names)} parameters and the function has {len(params)}")
    for q, x in zip(names, params):
        if x.type != "atom" or text(x).startswith("&") or text(x) == ".":
            raise Refused(x, f"the parameter {short(x)}")
        if symbol(x, p) != p.fold(q):
            raise Refused(x, f"the parameter {short(x)} is called {q} in its line")
    f.sig.params = [(p.fold(q), t) for q, t in f.sig.params]
    f.sig.sizes = {p.fold(k): p.fold(v) if type(v) is str else v for k, v in f.sig.sizes.items()}
    f.body, f.result = own.over(forms, f.node), None


# ---------------------------------------------------------------- the words

ARITH = {"+": "+", "-": "-", "*": "*"}
COMPARE = {"commonlisp": {"=": "==", "/=": "!=", "<": "<", "<=": "<=", ">": ">", ">=": ">=", "eql": "==", "string=": "same", "string/=": "differs"},
           "scheme": {"=": "==", "<": "<", "<=": "<=", ">": ">", ">=": ">=", "eqv?": "==", "string=?": "same"},
           "clojure": {"=": "==", "==": "==", "not=": "!=", "<": "<", "<=": "<=", ">": ">", ">=": ">="}}
# name -> (what lower.py calls it, how many arguments)
CALLS = {"commonlisp": {"mod": ("floormod", 2), "rem": ("truncmod", 2), "floor": ("divfloor", 2), "truncate": ("divtrunc", 2), "abs": ("abs", 1), "length": ("len", 1)},
         "scheme": {"quotient": ("divtrunc", 2), "remainder": ("truncmod", 2), "modulo": ("floormod", 2), "floor-quotient": ("divfloor", 2), "floor-remainder": ("floormod", 2),
                    "truncate-quotient": ("divtrunc", 2), "truncate-remainder": ("truncmod", 2), "abs": ("abs", 1), "length": ("len", 1), "vector-length": ("len", 1)},
         "clojure": {"quot": ("divtrunc", 2), "rem": ("truncmod", 2), "mod": ("floormod", 2), "abs": ("abs", 1),
                     "count": ("len", 1)}}
ROUND = {"commonlisp": {"floor": "floor", "truncate": "trunc", "ceiling": "ceil"}, "scheme": {"floor": "floor", "truncate": "trunc", "ceiling": "ceil"}, "clojure": {}}
STEP = {"1+": ("+", 1), "1-": ("-", 1), "inc": ("+", 1), "dec": ("-", 1)}
SIGN = {"zerop": "==", "plusp": ">", "minusp": "<", "zero?": "==", "positive?": ">", "negative?": "<", "pos?": ">", "neg?": "<"}
EVEN = {"evenp": "==", "oddp": "!=", "even?": "==", "odd?": "!="}
ITEM = {"commonlisp": {"aref": 0, "svref": 0, "elt": 0, "nth": 1}, "scheme": {"vector-ref": 0, "list-ref": 0}, "clojure": {"nth": 0}}
FIRST = {"commonlisp": ("first", "car"), "scheme": ("car",), "clojure": ("first",)}
JOIN = {"scheme": "string-append", "clojure": "str"}
# a vector and a list are two things in these languages, and what reads the one fails on the other
VECTOR = {"aref", "svref", "across", "vector-ref", "vector-length", "vector-for-each", "vector-fold"}
CHAIN = {"nth", "dolist", "in", "first", "car", "list-ref", "length of a list", "for-each", "fold", "fold-left", "apply"}
MERE = {"progn", "begin", "do"}
KNOWN = {f"{how} of": how for how in ("floormod", "truncmod", "divfloor", "divtrunc", "abs", "len", "floor", "trunc", "ceil", "min", "max")}
OTHER = {"commonlisp": "let let* setf setq incf decf if when unless cond case progn dolist dotimes loop return-from the and or not min max reduce error assert t nil lambda function ecase",
         "scheme": "let let* letrec letrec* set! if when unless cond case begin do for-each vector-for-each and or not min max fold fold-left error else lambda define vector-set! assert apply",
         "clojure": "let loop recur if when when-not if-not cond case do doseq dotimes and or not min max reduce throw map filter -> ->> str fn assert apply"}
WORDS = {l: {*ARITH, *COMPARE[l], *CALLS[l], *ROUND[l], *STEP, *SIGN, *EVEN, *ITEM[l], *FIRST[l], *([JOIN[l]] if l in JOIN else ()), *OTHER[l].split()} for l in DEFINES}


class Loop:
    """What a form in the last place of a loop does: it goes round again, or gives its value to what stands around the loop."""

    def __init__(self, name, vars_, outer):
        self.name, self.vars, self.outer = name, vars_, outer


class Reader:
    def __init__(self, f, p, resolve):
        self.f, self.p, self.resolve, self.l = f, p, resolve, p.name
        self.used, self.fixed, self.kinds = {q for q, _ in f.sig.params}, set(), {}
        self.lists = {q for q, t in f.sig.params if t[0] == "list"}
        self.scope = {q: q for q, _ in f.sig.params}

    # ---- names
    def fresh(self, name, scope):
        """A name for a new variable. One that hides another is written with a number."""
        got, i = name, 2
        while got in scope.values():
            got, i = f"{name}__{i}", i + 1
        self.used.add(got)
        return got

    def named(self, n, scope):
        s = symbol(n, self.p) or ({"%": "%1"}.get(text(n), text(n)) if text(n) in ("%", "%1", "%2") else None)
        if s is None:
            raise Refused(n, f"the name {short(n)}")
        if s not in scope or isinstance(scope[s], Loop):
            raise Refused(n, f"{short(n)} is no parameter and no local of this function")
        return scope[s]

    def new(self, n, scope):
        s = symbol(n, self.p)
        if s is None:
            raise Refused(n, f"the name {short(n)}")
        return s, self.fresh(s, scope)

    def seq(self, n, scope, how):
        """A list; `how` is the word that reads it, and says whether it has to be a vector."""
        e = self.value(n, scope)
        self.kind(e, how, n)
        return e

    def kind(self, e, how, n):
        kind = "vector" if how in VECTOR else "list" if how in CHAIN or how == "length" and self.l == "scheme" else None
        if kind and e[0] == "var" and self.l != "clojure":
            if self.kinds.setdefault(e[1], kind) != kind:
                raise Refused(n, f"{short(n)} is read as a vector and as a list, and it is one of them")

    # ---- a form inside a calculation
    def value(self, n, scope):
        p, l = self.p, self.l
        if n.type == "text":
            return "text", text(n), n
        if n.type == "atom":
            w = word(n, p)
            if re.fullmatch(r"[+-]?\d+", w) or l == "commonlisp" and re.fullmatch(r"[+-]?\d+\.", w):
                if l == "clojure" and re.match(r"[+-]?0\d", w):
                    raise Refused(n, f"{w} is octal")
                return "int", int(w.rstrip(".")), n
            if w in {"commonlisp": ("t",), "scheme": ("#t", "#true"), "clojure": ("true",)}[l]:
                return "bool", True, n
            if w in {"commonlisp": (), "scheme": ("#f", "#false"), "clojure": ("false",)}[l]:
                return "bool", False, n
            if w == "nil" and l != "scheme":
                return "none", n
            return "var", self.named(n, scope), n
        if n.type != "list" or not (k := hinted(kids(n))):
            raise Refused(n, f"{short(n)} is not read")
        w, a = word(k[0], p), k[1:]
        if w is None:
            raise Refused(n, f"{short(n)} is not read")
        if l != "commonlisp" and symbol(k[0], p) in scope and not isinstance(scope[symbol(k[0], p)], Loop):      # one space of names
            raise Refused(n, f"{w} is a variable here, and is called as a function")
        v = lambda x: self.value(x, scope)
        one = lambda count: len(a) == count or self.wrong(n, w, count)
        if w in ARITH:
            if not a:
                raise Refused(n, short(n))
            if len(a) == 1:
                return ("un", "-", v(a[0]), n) if w == "-" else v(a[0])
            e = v(a[0])
            for x in a[1:]:
                e = "bin", w, e, v(x), n
            return e
        if w in COMPARE[l]:
            op, xs = COMPARE[l][w], [v(x) for x in a]
            if len(xs) < 2 or op in ("!=", "differs", "same") and len(xs) != 2:
                raise Refused(n, f"{w} of {len(xs)} values")
            if len(xs) > 2 and any(self.calls(x) for x in xs[1:-1]):
                raise Refused(n, f"{short(n)}: a call in the middle would be written twice. Give it a name first")
            e = "bin", op, xs[0], xs[1], n
            for x, y in zip(xs[1:], xs[2:]):
                e = "and", e, ("bin", op, x, y, n), n
            return e
        if w in ROUND[l] and len(a) == 1 and a[0].type == "list" and (q := kids(a[0])) and word(q[0], p) == "/" and len(q) == 3:
            x, y = v(q[1]), v(q[2])                            # a fraction is exact here, so this is a whole division
            return ("call", f"{ROUND[l][w]} of", (("bin", "/", x, y, n),), n) if ROUND[l][w] == "ceil" else ("call", f"div{ROUND[l][w]} of", (x, y), n)
        if w in ROUND[l] and w not in CALLS[l] and len(a) == 2 and l == "commonlisp":
            return "call", "ceil of", (("bin", "/", v(a[0]), v(a[1]), n),), n
        if w in CALLS[l]:
            how, count = CALLS[l][w]
            one(count)
            if how == "len":
                return "call", "len of", (self.seq(a[0], scope, w),), n
            return "call", f"{how} of", tuple(map(v, a)), n
        if w == "/":
            raise Refused(n, f"{short(n)} is a fraction: round it, as in ({'floor (/ a b)' if l != 'clojure' else 'quot a b'})")
        if w in ("min", "max"):
            if not a:
                raise Refused(n, short(n))
            e = v(a[0])
            for x in a[1:]:
                e = "call", f"{w} of", (e, v(x)), n
            return e
        if w in STEP and w in WORDS[l] and (w[0] == "1") == (l == "commonlisp"):
            one(1)
            return "bin", STEP[w][0], v(a[0]), ("int", 1, n), n
        if w in SIGN:
            one(1)
            return "bin", SIGN[w], v(a[0]), ("int", 0, n), n
        if w in EVEN:
            one(1)
            return "bin", EVEN[w], ("call", "floormod of", (v(a[0]), ("int", 2, n)), n), ("int", 0, n), n
        if w in ITEM[l]:
            one(2)
            at = ITEM[l][w]
            return "index", self.seq(a[at], scope, w), v(a[1 - at]), n
        if w in FIRST[l]:
            one(1)
            return "index", self.seq(a[0], scope, w), ("int", 0, n), n
        if w == JOIN.get(l) and len(a) > 1:
            e = v(a[0])
            for x in a[1:]:
                e = "bin", "join", e, v(x), n
            return e
        if w in ("and", "or"):
            if not a:
                return "bool", w == "and", n
            e = self.cond(a[-1], scope)
            for x in reversed(a[:-1]):
                e = w, self.cond(x, scope), e, n
            return e
        if w == "not":
            one(1)
            return "un", "!", self.cond(a[0], scope), n
        if w in ("if", "if-not") and len(a) in (2, 3):
            c = self.cond(a[0], scope)
            return "if", c if w == "if" else ("un", "!", c, n), v(a[1]), v(a[2]) if len(a) == 3 else ("none", n), n
        if w == "cond":
            out = "none", n
            for test, then in reversed(self.clauses(n, a)):
                if len(then) != 1:
                    raise Refused(n, "a cond with several forms in a branch, inside a calculation: give it a name first")
                out = v(then[0]) if test is None else ("if", self.cond(test, scope), v(then[0]), out, n)
            return out
        if w == "the" and l == "commonlisp":
            one(2)
            if (kind := word(a[0], p)) not in ("fixnum", "integer"):
                raise Refused(n, f"the type {short(a[0])}")
            return v(a[1])
        if w in ("->", "->>") and l == "clojure":
            return v(self.thread(n, w, a))
        if (got := self.fold(n, w, a, scope)) is not None:
            return got
        if w in WORDS[l] or w in ("let*", "recur"):
            raise Refused(n, f"{w} inside a calculation: put it around the calculation, or give its value a name first")
        return self.call(n, k, scope)

    def wrong(self, n, w, count):
        raise Refused(n, f"{w} takes {count} here, and gets {len(hinted(kids(n))) - 1}")

    def calls(self, e):
        return isinstance(e, tuple) and (e[:1] == ("call",) and e[1] not in KNOWN or e[:1] == ("fold",) or any(self.calls(x) for x in e))

    def call(self, n, k, scope):
        w = word(k[0], self.p)
        name = ".".join(x.replace("-", "_") for x in re.split(r"/|::?", w) if x)
        if self.l == "clojure" and (how := {"Math/floorDiv": "divfloor", "Math/floorMod": "floormod", "Math/abs": None}.get(w)) and len(k) == 3:
            return "call", f"{how} of", tuple(self.value(x, scope) for x in k[1:]), n
        if isinstance(scope.get(name), Loop):
            raise Refused(n, f"{text(k[0])} goes round again from inside a calculation: only the last thing that a loop does may be that")
        if name in scope or not re.fullmatch(r"[A-Za-z_][\w.]*[?!]?", name):
            raise Refused(n, f"{short(n)} is not read")
        args = tuple(self.value(x, scope) for x in k[1:])
        self.agree(n, name, args)
        return "call", name, args, n

    def agree(self, n, name, args):
        """The callee takes a vector or a list, and it gets the same."""
        if self.l == "clojure" or not any(e[0] == "var" and e[1] in self.lists for e in args):
            return
        for q, e in zip(taken(self.f, name, self.p, self.resolve, n), args):
            if q and e[0] == "var":
                self.kind(e, "aref" if q == "vector" else "nth", n)

    def cond(self, n, scope):
        """A form that decides: nil is false there. A number is refused by lower.py, for it would always be true."""
        e = self.value(n, scope)
        return ("bool", False, n) if e[0] == "none" else e

    def clauses(self, n, a):
        """[(test or None for the last, forms)] of a cond."""
        out = []
        if self.l == "clojure":
            if len(a) % 2:
                raise Refused(n, "a cond with a test and nothing after it")
            pairs = [(a[i], [a[i + 1]]) for i in range(0, len(a), 2)]
        else:
            pairs = []
            for c in a:
                k = kids(c) if c.type == "list" else []
                if len(k) < 2 or word(k[1], self.p) == "=>":
                    raise Refused(c, f"the branch {short(c)}")
                pairs.append((k[0], k[1:]))
        for test, then in pairs:
            last = word(test, self.p) in {"commonlisp": ("t",), "scheme": ("else", "#t"), "clojure": (":else", "true", ":default")}[self.l]
            out.append((None if last else test, then))
            if last:
                break
        return out

    def thread(self, n, w, a):
        """(-> x (f a)) is (f x a), and (->> x (f a)) is (f a x)."""
        x = a[0]
        for form in a[1:]:
            k = [c for c in form.children if c.type not in ("(", ")", "comment")] if form.type == "list" else [form]
            made = Node("list", n.data, n.start_byte, n.end_byte, n.start_point, n.end_point)
            made.children, made.parent = ([k[0], x, *k[1:]] if w == "->" else [*k, x]), n
            x = made
        return x

    # ---- map, filter and reduce: folds.py writes the loops
    def function(self, n, scope, count):
        """(names, expression) of a function that is passed on."""
        p, names = self.p, ("a so far", "an item")[2 - count:]
        if n.type == "prefix" and text(n.children[0]) == "#'":
            n = n.children[1]
        if n.type == "atom" and self.l in ("commonlisp", "scheme", "clojure") and n.parent is not None:
            w = word(n, p)
            xs = tuple(("var", x, n) for x in names)
            if count == 2 and w in ARITH and w != "-":
                return names, ("bin", w, *xs, n)
            if count == 2 and w in ("min", "max"):
                return names, ("call", f"{w} of", xs, n)
            if w in WORDS[self.l]:
                raise Refused(n, f"{w} as a function that is passed on: write (lambda ...)")
            name = symbol(n, p)
            if name is None or name in scope:
                raise Refused(n, short(n))
            return names, ("call", name, xs, n)
        if self.l == "clojure" and n.type == "other" and n.text.startswith(b"#("):       # #(> % 100)
            whole = Node("list", n.data, n.start_byte + 1, n.end_byte, n.start_point, n.end_point)
            whole.children, whole.parent = n.children, n
            out = [self.fresh("it", scope)]
            out += [self.fresh("it", {**scope, "": out[0]})] * (count - 1)
            return tuple(out), self.value(whole, {**scope, **{f"%{i}": x for i, x in enumerate(out, 1)}})
        k = kids(n) if n.type == "list" else []
        if len(k) != 3 or word(k[0], p) not in ("lambda", "fn") or k[1].type not in ("list", "vector") or len(hinted(kids(k[1]))) != count:
            raise Refused(n, f"a function with {count} parameter{'s' * (count > 1)} and one expression is read here")
        inner, out = dict(scope), []
        for x in hinted(kids(k[1])):
            s, u = self.new(x, inner)
            inner[s] = u
            out.append(u)
        return tuple(out), self.value(k[2], inner)

    def fold(self, n, w, a, scope):
        l, start, flip = self.l, None, False
        if l == "commonlisp" and w == "reduce":
            if len(a) == 4 and word(a[2], self.p) == ":initial-value":
                f, xs, start = a[0], a[1], self.value(a[3], scope)
            elif len(a) == 2:
                f, xs = a
            else:
                raise Refused(n, short(n))
        elif l == "scheme" and w in ("fold", "fold-left") and len(a) == 3:
            f, xs, start, flip = a[0], a[2], self.value(a[1], scope), w == "fold"
        elif l == "clojure" and w == "reduce" and len(a) in (2, 3):
            f, xs, start = a[0], a[-1], self.value(a[1], scope) if len(a) == 3 else None
        elif l in ("scheme", "clojure") and w == "apply" and len(a) == 2 and word(a[0], self.p) == "+":
            f, xs = a
        else:
            return None
        plus = f if f.type == "atom" else f.children[1] if f.type == "prefix" and text(f.children[0]) == "#'" else None
        if start is None:
            if plus is None or word(plus, self.p) not in ("+", "*"):
                raise Refused(n, f"{w} without the number that it starts from: it fails on an empty list")
            start = "int", int(word(plus, self.p) == "*"), n
        (acc, item), body = self.function(f, scope, 2)
        if flip:                                               # SRFI 1 gives the item first
            acc, item = item, acc
        steps = []
        if l == "clojure" and xs.type == "list" and kids(xs) and word(kids(xs)[0], self.p) == "->>":
            xs = self.thread(xs, "->>", kids(xs)[1:])
        while xs.type == "list" and (k := hinted(kids(xs))) and word(k[0], self.p) in ("map", "filter", "mapcar", "remove-if-not") and len(k) == 3:
            (x,), e = self.function(k[1], scope, 1)
            steps.insert(0, ("keep" if word(k[0], self.p) in ("filter", "remove-if-not") else "change", x, e))
            xs = k[2]
        return "fold", self.seq(xs, scope, "in" if l == "scheme" or steps and l == "commonlisp" else "reduce"), tuple(steps), start, acc, item, body, n

    # ---- a form whose value is the result, or goes into a variable, or is not used
    def give(self, e, done, n):
        if isinstance(done, Loop):
            out = self.give(e, done.outer, n)
            return out if done.outer == "return" else [*out, ("break", n)]
        if done == "return":
            if e[0] == "none" and self.f.sig.result == ("bool",):
                e = "bool", False, n
            return [("return", e, n)]
        if done is None:
            return [("do", e, n)] if self.calls(e) else [] if e[0] in ("none", "int", "bool", "text", "var") else [("do", e, n)]
        return [("set", ("var", done[1], n), e, None, n)]

    def forms(self, a, scope, done, n):
        """Several forms, of which the last gives the value."""
        if not a:
            return self.give(("none", n), done, n) if done is not None else []
        out, scope = [], dict(scope)
        for x in a[:-1]:
            k = kids(x) if x.type == "list" else []
            if self.l == "scheme" and k and word(k[0], self.p) == "define":
                if len(k) != 3 or k[1].type != "atom":
                    raise Refused(x, "a function inside a function: give it a place and a line of its own")
                s, u = self.new(k[1], {q: v for q, v in scope.items() if q != symbol(k[1], self.p)} | ({"": scope[symbol(k[1], self.p)]} if symbol(k[1], self.p) in scope else {}))
                out += self.tail(k[2], scope, ("var", u))
                scope[s] = u
                continue
            out += self.tail(x, scope, None)
        return [*out, *self.tail(a[-1], scope, done)]

    def tail(self, n, scope, done):
        p, l = self.p, self.l
        k = hinted(kids(n)) if n.type == "list" else []
        w, a = word(k[0], p) if k else None, k[1:]
        if w is None:
            return self.give(self.value(n, scope), done, n)
        if w == "recur" and l == "clojure" or isinstance(scope.get(w.replace("-", "_")), Loop):
            to = done if w == "recur" else scope[w.replace("-", "_")]
            if not isinstance(done, Loop) or to is not done:
                raise Refused(n, f"{w} is not the last thing that its loop does")
            if len(a) != len(to.vars):
                raise Refused(n, f"{w} takes {len(to.vars)} values, and gets {len(a)}")
            return [*self.together(to.vars, [self.value(x, scope) for x in a], n), ("continue", n)]
        if w == ("begin" if l == "scheme" else "do" if l == "clojure" else "progn"):
            return self.forms(a, scope, done, n)
        if w in ("if", "if-not") and w in WORDS[l] and len(a) in (2, 3):
            c = self.cond(a[0], scope)
            if done is None and len(a) == 2:
                other = []
            else:
                other = self.tail(a[2], scope, done) if len(a) == 3 else self.nothing(done, n)
            return [("if", c if w == "if" else ("un", "!", c, n), self.tail(a[1], scope, done), other, n)]
        if w in ("when", "unless", "when-not") and w in WORDS[l] and a:
            c = self.cond(a[0], scope)
            return [("if", c if w == "when" else ("un", "!", c, n), self.forms(a[1:], scope, done, n), self.nothing(done, n), n)]
        if w == "cond":
            out = self.nothing(done, n)
            for test, then in reversed(self.clauses(n, a)):
                body = self.forms(then, scope, done, n)
                out = body if test is None else [("if", self.cond(test, scope), body, out, n)]
            return out
        if w in ("case", "ecase") and w in WORDS[l] and a:
            return self.case(n, w, a, scope, done)
        if w in ("let", "let*", "letrec", "letrec*", "loop") and w in WORDS[l] and a:
            if w == "loop" and l == "commonlisp":
                return self.loop(n, a, scope, done)
            return self.let(n, w, a, scope, done)
        if w in ("->", "->>") and l == "clojure" and a:
            return self.tail(self.thread(n, w, a), scope, done)
        if w in ("setf", "setq", "set!", "incf", "decf", "vector-set!") and w in WORDS[l]:
            return self.store(n, w, a, scope, done)
        if w in ("dolist", "dotimes", "doseq") and w in WORDS[l] and a and a[0].type in ("list", "vector"):
            head = hinted(kids(a[0]))
            if len(head) not in ((2, 3) if l == "commonlisp" else (2,)):
                raise Refused(a[0], short(a[0]))
            s, x = self.new(head[0], scope)
            inner = {**scope, s: x}
            self.fixed.add(x)
            over = self.value(head[1], scope) if w == "dotimes" else self.seq(head[1], scope, w)
            body = self.forms(a[1:], inner, None, n)
            out = [("range", x, ("int", 0, n), over, False, body, n) if w == "dotimes" else ("each", x, over, body, n)]
            return [*out, *(self.tail(head[2], scope, done) if len(head) == 3 else self.nothing(done, n))]
        if w in ("for-each", "vector-for-each") and l == "scheme" and len(a) == 2:
            f = kids(a[0]) if a[0].type == "list" else []
            if len(f) < 3 or word(f[0], p) != "lambda" or f[1].type != "list" or len(kids(f[1])) != 1:
                raise Refused(n, f"{w} with (lambda (x) ...) is read")
            s, x = self.new(kids(f[1])[0], scope)
            self.fixed.add(x)
            return [("each", x, self.seq(a[1], scope, w), self.forms(f[2:], {**scope, s: x}, None, n), n), *self.nothing(done, n)]
        if w == "do" and l == "scheme":
            return self.do(n, a, scope, done)
        if w == "return-from" and l == "commonlisp" and a and symbol(a[0], p) == self.f.name:
            return self.give(self.value(a[1], scope) if len(a) > 1 else ("none", n), "return", n)
        if w == "error" and l != "clojure" or w == "throw" and l == "clojure":
            return [("stop", n)]
        if w == "assert" and w in WORDS[l] and a:
            return [("if", self.cond(a[0], scope), [], [("stop", n)], n), *self.nothing(done, n)]
        return self.give(self.value(n, scope), done, n)

    def nothing(self, done, n):
        return [] if done is None else self.give(("none", n), done, n)

    def together(self, names, values, n):
        """All names get their values at once: by way of others where one of the values is made of a name that is set before it."""
        pairs = [(x, e) for x, e in zip(names, values) if e[:2] != ("var", x)]
        order, left = [], list(pairs)
        while left:                                            # first the one that no other value asks for
            free = next((i for i, (x, _) in enumerate(left) if not any(mentions(e, x) for j, (_, e) in enumerate(left) if j != i)), None)
            if free is None or any(self.calls(e) for _, e in left):
                break
            order.append(left.pop(free))
        out = [("set", ("var", x, n), e, None, n) for x, e in order]
        if len(left) == 1:
            return [*out, ("set", ("var", left[0][0], n), left[0][1], None, n)]
        out += [("set", ("var", f"{x}__next", n), e, None, n) for x, e in left]
        return [*out, *(("set", ("var", x, n), ("var", f"{x}__next", n), None, n) for x, _ in left)]

    def bindings(self, n):
        if self.l == "clojure":
            k = hinted(kids(n)) if n.type == "vector" else None
            if k is None or len(k) % 2:
                raise Refused(n, short(n))
            return [(k[i], k[i + 1]) for i in range(0, len(k), 2)]
        out = []
        for b in kids(n) if n.type == "list" else ():
            k = kids(b) if b.type == "list" else []
            if len(k) != 2:
                raise Refused(b, f"{short(b)}: a name and its value are read")
            out.append((k[0], k[1]))
        return out

    def let(self, n, w, a, scope, done):
        named, rest = None, a
        if w == "let" and self.l == "scheme" and a[0].type == "atom":
            named, rest = symbol(a[0], self.p), a[1:]
            if named is None or not rest:
                raise Refused(n, short(n))
        out, inner, names = [], dict(scope), []
        one_by_one = w != "let" or self.l == "clojure"
        for x, e in self.bindings(rest[0]):
            s, u = self.new(x, {**scope, **inner, **{f" {i}": v for i, v in enumerate([*scope.values(), *names]) if isinstance(v, str)}})
            out += self.tail(e, inner if one_by_one else scope, ("var", u))
            names.append(u)
            inner[s] = u
        if named is None and not (w == "loop" and self.l == "clojure"):
            return [*out, *self.forms(rest[1:], inner, done, n)]
        to = Loop(named or "recur", names, done)
        if named:
            inner[named] = to
        return [*out, *self.around(self.forms(rest[1:], inner, to, n), to, n)]

    def around(self, body, to, n):
        """A loop by tail calls as a while. `if done: result, else: again` is `while not done`, and then the result."""
        *front, last = body
        if not front and last[0] == "if":
            again = [all_again(x) for x in (last[2], last[3])]
            if again[0] != again[1] and not any(leaves(x, "continue") for x, r in zip((last[2], last[3]), again) if not r):
                turn, out = (last[2], last[3]) if again[0] else (last[3], last[2])
                c = last[1] if again[0] else opposite(last[1], n)
                out = without(out, "break")
                return [("while", c, without(turn, "continue"), [], n), *out]
        return [("while", ("bool", True, n), body, [], n)]

    def do(self, n, a, scope, done):
        if len(a) < 2 or a[0].type != "list" or a[1].type != "list" or not kids(a[1]):
            raise Refused(n, short(n))
        out, inner, names, steps = [], dict(scope), [], []
        for b in kids(a[0]):
            k = kids(b) if b.type == "list" else []
            if len(k) not in (2, 3):
                raise Refused(b, short(b))
            s, u = self.new(k[0], {**scope, **inner})
            out += self.tail(k[1], scope, ("var", u))
            inner[s] = u
            if len(k) == 3:
                names.append(u)
                steps.append(k[2])
        test, *result = kids(a[1])
        body = [*self.forms(a[2:], inner, None, n), *self.together(names, [self.value(x, inner) for x in steps], n)]
        return [*out, ("while", opposite(self.cond(test, inner), n), body, [], n), *self.forms(result, inner, done, n)]

    def case(self, n, w, a, scope, done):
        what = self.value(a[0], scope)
        if what[0] != "var":
            raise Refused(a[0], f"{w} of a calculation: give it a name first")
        if self.l == "clojure":
            rest = a[1:]
            pairs = [(rest[i], [rest[i + 1]]) for i in range(0, len(rest) - 1, 2)]
            out = self.tail(rest[-1], scope, done) if len(rest) % 2 else [("stop", n)]
        else:
            pairs, out = [], [("stop", n)] if w == "ecase" else self.nothing(done, n)
            for i, c in enumerate(a[1:]):
                k = kids(c) if c.type == "list" else []
                if len(k) < 2:
                    raise Refused(c, short(c))
                if word(k[0], self.p) in (("t", "otherwise") if self.l == "commonlisp" else ("else",)):
                    if i != len(a) - 2 or w == "ecase":
                        raise Refused(c, "nothing is read after the branch for the rest")
                    out = self.forms(k[1:], scope, done, n)
                else:
                    pairs.append((k[0], k[1:]))
        for key, then in reversed(pairs):
            keys = kids(key) if key.type == "list" else [key]
            if not keys or not all(re.fullmatch(r"-?\d+", text(x)) for x in keys):
                raise Refused(key, f"{short(key)}: whole numbers are read in a case")
            c = None
            for x in reversed(keys):
                one = "bin", "==", what, ("int", int(text(x)), x), x
                c = one if c is None else ("or", one, c, key)
            out = [("if", c, self.forms(then, scope, done, n), out, n)]
        return out

    def store(self, n, w, a, scope, done):
        out = []
        if w == "vector-set!":
            if len(a) != 3:
                raise Refused(n, short(n))
            pairs = [(None, a[2])]
        elif w in ("incf", "decf"):
            if len(a) not in (1, 2):
                raise Refused(n, short(n))
            pairs = [(a[0], a[1] if len(a) == 2 else None)]
        else:
            if len(a) % 2 or not a or w == "set!" and len(a) != 2:
                raise Refused(n, short(n))
            pairs = [(a[i], a[i + 1]) for i in range(0, len(a), 2)]
        for to, e in pairs:
            if to is None:
                target = "index", self.seq(a[0], scope, "vector-ref"), self.value(a[1], scope), n
            elif to.type == "atom":
                target = "var", self.named(to, scope), to
                if target[1] in self.fixed:
                    raise Refused(n, f"{text(to)} is changed inside its own loop")
            else:
                target = self.value(to, scope)
                if target[0] != "index":
                    raise Refused(to, f"a store into {short(to)}")
            if w in ("incf", "decf"):
                e = "bin", "+" if w == "incf" else "-", target, self.value(e, scope) if e is not None else ("int", 1, n), n
                out.append(("set", target, e, None, n))
            elif target[0] == "var":
                out += self.tail(e, scope, ("var", target[1]))
            else:
                out.append(("set", target, self.value(e, scope), None, n))
        if done is not None and (w in ("set!", "vector-set!") or target[0] != "var"):
            raise Refused(n, f"the value of {w}")
        return [*out, *(self.give(target, done, n) if done is not None else [])]

    def loop(self, n, a, scope, done):
        """(loop for x in xs [when c] sum e), and the like."""
        p, i, inner, wraps, before = self.p, 0, dict(scope), [], []
        w = lambda k=0: (word(a[i + k], p) or "").lstrip(":") if i + k < len(a) else ""
        if not w():
            raise Refused(n, "(loop ...) without a word that says how it ends")
        while w() in ("for", "as"):
            s, x = self.new(a[i + 1], inner)
            how = w(2)
            self.fixed.add(x)
            if how in ("in", "across"):
                over = self.seq(a[i + 3], inner, how)
                wraps.append(lambda body, x=x, over=over: ("each", x, over, body, n))
                i += 4
            elif how == "from":
                low, to = self.value(a[i + 3], inner), w(4)
                if to not in ("to", "below", "upto") or w(6) in ("by",):
                    raise Refused(n, "`for i from a to b` and `for i from a below b` are read")
                high = self.value(a[i + 5], inner)
                wraps.append(lambda body, x=x, low=low, high=high, to=to: ("range", x, low, high, to != "below", body, n))
                i += 6
            else:
                raise Refused(n, f"loop for {short(a[i + 1])} {how}")
            inner[s] = x
            if len(wraps) > 1:
                raise Refused(n, "two `for` in one loop run side by side: write one, or a loop in a loop")
        if not wraps:
            if w() not in ("while", "until") or i + 1 >= len(a):
                raise Refused(n, f"loop {w()}")
            c = self.cond(a[i + 1], inner)
            c = c if w() == "while" else opposite(c, n)
            wraps.append(lambda body: ("while", c, body, [], n))
            i += 2
        test = None
        if w() in ("when", "if", "unless"):
            test = self.cond(a[i + 1], inner)
            test = opposite(test, n) if w() == "unless" else test
            i += 2
        result = None
        if w() in ("sum", "summing", "count", "counting"):
            so_far = self.fresh("so_far", {**inner, "": "x"})
            e = self.value(a[i + 1], inner) if w().startswith("sum") else ("int", 1, n)
            if w().startswith("count"):
                c = self.cond(a[i + 1], inner)
                test = c if test is None else ("and", test, c, n)
            before = [("set", ("var", so_far, n), ("int", 0, n), None, n)]
            v = "var", so_far, n
            body, result, i = [("set", v, ("bin", "+", v, e, n), None, n)], v, i + 2
        elif w() in ("do", "doing"):
            body, start = [], i + 1
            i = start
            while i < len(a) and a[i].type == "list":
                body += self.tail(a[i], inner, None)
                i += 1
        else:
            raise Refused(n, f"loop ... {w() or 'without a body'}")
        if i != len(a):
            if w() == "finally" and i + 2 == len(a) and (k := kids(a[i + 1]) if a[i + 1].type == "list" else []) and word(k[0], p) == "return" and len(k) == 2 and result is None:
                result = self.value(k[1], scope)
            else:
                raise Refused(a[i], f"{short(a[i])} in a loop")
        if test is not None:
            body = [("if", test, body, [], n)]
        return [*before, wraps[0](body), *(self.give(result, done, n) if result is not None and done is not None else self.nothing(done, n))]


def mentions(e, x):
    return isinstance(e, tuple) and (e[:2] == ("var", x) or any(mentions(c, x) for c in e))


def opposite(c, n):
    flip = {"<": ">=", ">=": "<", ">": "<=", "<=": ">", "==": "!=", "!=": "=="}
    return ("bin", flip[c[1]], *c[2:]) if c[0] == "bin" and c[1] in flip else c[2] if c[0] == "un" and c[1] == "!" else ("un", "!", c, n)


def all_again(body):
    """Does every way through these statements go round again?"""
    if not body:
        return False
    s = body[-1]
    return s[0] == "continue" or s[0] == "if" and all_again(s[2]) and all_again(s[3])


def leaves(body, tag):
    """Is there a break or continue for this loop in it?"""
    return any(s[0] == tag or s[0] == "if" and (leaves(s[2], tag) or leaves(s[3], tag)) for s in body)


def without(body, tag):
    if not body:
        return body
    *front, s = body
    if s[0] == tag:
        return front
    return [*front, ("if", s[1], without(s[2], tag), without(s[3], tag), s[-1])] if s[0] == "if" else body


TAKEN = {}


def taken(f, name, p, resolve, n):
    """What each parameter of a function that is called is read as: "vector", "list" or None."""
    g = getattr(resolve, "function", lambda *a: None)(name, n)
    if g is None or g.node is None or getattr(g, "busy", False) or g.sig is None or g.why:
        return []
    if not hasattr(g, "takes"):
        g.busy = True
        try:
            r = Reader(g, p, resolve)
            r.read()
            g.takes = [r.kinds.get(q) for q, _ in g.sig.params]
        except Refused:
            g.takes = []
        finally:
            g.busy = False
    return g.takes


def _read(self):
    forms, scope = self.f.node.said[2], dict(self.scope)
    done = None if self.f.sig.result == ("none",) else "return"
    if self.l == "clojure" and any(word(k[0], self.p) == "recur" for x in forms for c in [x, *own_forms(x)] if c.type == "list" and (k := kids(c))) and done:
        names = [q for q, _ in self.f.sig.params]
        to = Loop("recur", names, done)
        if not any(word(kids(c)[0], self.p) == "loop" for x in forms for c in [x, *own_forms(x)] if c.type == "list" and kids(c)):
            return self.around(self.forms(forms, scope, to, self.f.node), to, self.f.node)
    return self.forms(forms, scope, done, self.f.node)


Reader.read = _read


def body(f, g, p, resolve):
    return Reader(g, p, resolve).read()


def calls(f, p):
    """[(name, arguments, node)] of everything that is written as a call."""
    for n in own_forms(f.tree):
        k = hinted(kids(n))
        name = symbol(k[0], p) if k else None
        if name:
            args = []
            for x in k[1:]:
                m = re.fullmatch(r"-?\d+", text(x)) if x.type == "atom" else None
                args.append(("int", int(m[0]), x) if m else None)
            yield name, args, n


def _takes_chain(self):
    try:
        self.read()
    except Refused:
        return False
    return "list" in self.kinds.values()


Reader.takes_chain = _takes_chain
