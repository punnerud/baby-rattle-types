"""Scratch as text (.scratch), in the way its community writes blocks: `set [n v] to ((a) + (1))`. The interface is the one that own.py describes.

A function is a custom block, made with "run without screen refresh". Its result is the variable that has the block's own name, since a block of
one's own gives nothing back. All variables are shared by everything in the project, so a block may not call another that changes a
variable that it uses itself. Lists are shared too: the baby line names those that are read, and they are not changed here.
scratchfile.py turns an .sb3 file into this text, and back.
"""
import re

from . import own
from .own import Node
from .syntax import Refused, short, text

KNOWN = {f"{how} of": how for how in ("floormod", "abs", "len", "floor", "ceil")}
OPERATORS = {"+": "+", "-": "-", "*": "*", "/": "/", "mod": "mod", "<": "<", ">": ">", "=": "==", "and": "and", "or": "or"}
# What stands on a line, with _ for each input, and whether a mouth of blocks follows
STACK = {"set _ to _": 0, "change _ by _": 0, "if _ then": 1, "repeat _": 1, "repeat until _": 1, "forever": 1, "stop _": 0,
         "add _ to _": 0, "delete _ of _": 0, "delete all of _": 0, "insert _ at _ of _": 0, "replace item _ of _ with _": 0, "say _": 0, "say _ for _ seconds": 0, "think _": 0, "ask _ and wait": 0, "wait _ seconds": 0,
         "wait until _": 0, "broadcast _": 0, "broadcast _ and wait": 0, "move _ steps": 0, "show": 0, "hide": 0, "when flag clicked": 0, "when _ key pressed": 0, "when I receive _": 0, "when this sprite clicked": 0}
OPEN = {"(": (")", "round"), "<": (">", "angle"), "[": ("]", "square")}


def name_of(words):
    return re.sub(r"\W+", "_", " ".join(words).strip()).strip("_").lower()


# ---------------------------------------------------------------- the text as a tree: program > function or script > line > word, round, angle, square

def root(data, p):
    at, out, group, depth, start = own.Places(data), [], [], 0, 0

    def close():
        nonlocal group, depth
        if group:
            kind = "function" if text(group[0]).startswith("define ") else "script"
            out.append(Node(kind, data, group[0].start_byte, group[-1].end_byte, group[0].start_point, group[-1].end_point, group))
        group, depth = [], 0

    for raw in data.split(b"\n"):
        a, b = start + len(raw) - len(raw.lstrip()), start + len(raw.rstrip())
        start += len(raw) + 1
        if a >= b:
            if not depth:
                close()
            continue
        line, note = data[a:b], comment_at(data[a:b])
        if note is not None:
            b = a + len(line[:note].rstrip())
        if b > a:
            first = data[a:b].split()[0]
            if first in (b"define", b"when"):
                close()
            n = Node("line", data, a, b, at(a), at(b), parts(data, a, b, at))
            group.append(n)
            said = shape(n)
            depth += STACK.get(said, 0) - (said == "end")
        if note is not None:
            c = a + note if b <= a else data.index(b"//", b)
            end = start - 1 - (len(raw) - len(raw.rstrip()))
            (group if group and b > a else out if not group else group).append(Node("comment", data, c, end, at(c), at(end)))
    close()
    return Node("program", data, 0, len(data), (0, 0), at(len(data)), sorted(out, key=lambda n: n.start_byte))


def comment_at(line):
    """Where `// ...` begins, outside the brackets of a text."""
    depth = 0
    for i in range(len(line)):
        depth += {91: 1, 93: -1}.get(line[i], 0)
        if depth <= 0 and line[i:i + 2] == b"//":
            return i
    return None


def parts(data, a, b, at):
    """The words and inputs between two places. `<` and `>` with a space on both sides are the operators."""
    out, i = [], a
    while i < b:
        c = chr(data[i])
        if c.isspace():
            i += 1
        elif c in OPEN and not operator(data, i, a, b):
            end = closing(data, i, b)
            if end is None:
                return [*out, Node("ERROR", data, i, b, at(i), at(b))]
            inner = [] if c == "[" else parts(data, i + 1, end, at)
            out.append(Node(OPEN[c][1], data, i, end + 1, at(i), at(end + 1), inner))
            i = end + 1
        else:
            j = i + 1
            while j < b and not chr(data[j]).isspace() and chr(data[j]) not in "([<":
                j += 1
            out.append(Node("word", data, i, j, at(i), at(j)))
            i = j
    return out


def operator(data, i, a, b):
    return data[i] in b"<>" and i > a and data[i - 1:i] == b" " and data[i + 1:i + 2] == b" "


def closing(data, i, b):
    end, i = OPEN[chr(data[i])][0], i + 1
    while i < b:
        c = chr(data[i])
        if c == end and (end != ">" or not operator(data, i, 0, b)):
            return i
        if end == "]":
            i += 1
        elif c in OPEN and not operator(data, i, 0, b):
            i = closing(data, i, b)
            if i is None:
                return None
            i += 1
        elif c in ")]" or c == ">" and not operator(data, i, 0, b):
            return None
        else:
            i += 1
    return None


def shape(n):
    return " ".join("_" if x.type != "word" else text(x) for x in n.children if x.type != "comment")


def words(n):
    return [text(x) for x in n.children if x.type == "word"]


def inside(n):
    return text(n)[1:-1]


def chosen(n):
    """The name in `[name v]`, or None."""
    t = inside(n)
    return t[:-2].strip() if n.type == "square" and t.endswith(" v") else None


def label(n):
    """The name of a block of one's own: the words of its line."""
    return name_of(words(n))


def head(f):
    return next(x for x in f.children if x.type == "line")


def find(tree, data, p):
    out = []
    for n in tree.children:
        if n.type == "function" and (w := name_of(words(head(n))[1:])):
            out.append((n, w, n.start_point[0] + 1))
    return out


def params(f):
    """[(name, node, whether it is a yes or no)] of the inputs of a define line."""
    return [(name_of([inside(x)]), x, x.type == "angle") for x in head(f).children if x.type != "word"]


def header(f, p, file):
    given = params(f.node)
    f.sig.params = [(q.lower(), t) for q, t in f.sig.params]
    f.sig.sizes = {k.lower(): v.lower() if type(v) is str else v for k, v in f.sig.sizes.items()}
    lists = [q for q, t in f.sig.params if t[0] == "list"]
    rest = [q for q, t in f.sig.params if t[0] != "list"]
    if [q for q, _, _ in given] != rest:
        raise Refused(head(f.node), f"the inputs of the block are ({', '.join(q for q, _, _ in given)}), and its line says ({', '.join(rest)})" + (", beside its lists" if lists else ""))
    types = dict(f.sig.params)
    for q, x, yes in given:
        if (types[q] == ("bool",)) != yes:
            raise Refused(x, f"{q} is {'a yes or no, so its line says bool' if yes else 'no yes or no: write it as <' + q + '>'}")
    r = f.sig.result
    if r[0] not in ("int", "must", "text"):
        raise Refused(f.node, "the result is the variable with the name of the block, and it holds a number or a text")
    if any(REFRESH in text(x) for x in f.node.children if x.type == "comment"):
        raise Refused(head(f.node), "the block has to be made with `Run without screen refresh`: otherwise other scripts may change its variables on the way")
    if bad := alike(file.tree):
        raise Refused(f.node, f"{bad[0]} and {bad[1]} are two names that are too alike here: give one of them another")
    lines = [x for x in f.node.children if x.type != "comment"]
    f.body, f.result = own.over(lines[1:], f.node), None


REFRESH = "with screen refresh"


def alike(tree):
    """Two different names of variables, lists or inputs that name_of makes one. Scratch tells N from n."""
    seen = {}
    for n in own_nodes(tree):
        t = chosen(n) if n.type == "square" else inside(n).strip() if n.type == "round" and n.children and all(x.type == "word" for x in n.children) else None
        if t and not re.fullmatch(r"-?[\d.]+", t) and seen.setdefault(name_of([t]), t) != t:
            return seen[name_of([t])], t
    return None


# ---------------------------------------------------------------- blocks

class Reader:
    def __init__(self, g, p, resolve):
        self.g, self.p, self.resolve = g, p, resolve
        self.types = dict(g.sig.params)
        self.lines, self.at, self.made = [x for x in g.body.children if x.type != "comment"], 0, 0
        self.used = {g.name}
        for n in own_nodes(g.body):
            if n.type == "round" and all(x.type == "word" for x in n.children):
                self.used.add(name_of([inside(n)]))
            elif (c := chosen(n)) is not None:
                self.used.add(name_of([c]))

    def read(self):
        out = self.block()
        if self.at < len(self.lines):
            raise Refused(self.lines[self.at], "an `end` or `else` too many")
        return [*out, ("return", ("var", self.g.name, self.g.node), self.g.node)]

    def block(self, inner=False):
        out = []
        while self.at < len(self.lines):
            n = self.lines[self.at]
            if shape(n) in ("end", "else"):
                return out
            self.at += 1
            out += self.statement(n)
        if inner:
            raise Refused(self.g.node, "an `end` is missing")
        return out

    def mouth(self, other=False):
        body, rest = self.block(True), []
        if other and shape(self.lines[self.at]) == "else":
            self.at += 1
            rest = self.block(True)
        if shape(self.lines[self.at]) != "end":
            raise Refused(self.lines[self.at], "an `end` is needed here")
        self.at += 1
        return (body, rest) if other else body

    def variable(self, n):
        name = chosen(n)
        if name is None:
            raise Refused(n, f"{short(n)}: a variable is chosen as [name v]")
        q = name_of([name])
        if q in self.types:
            raise Refused(n, f"{name} is an input or a list of this block, and a variable has the same name")
        return "var", q, n

    def statement(self, n):
        k, s = [x for x in n.children if x.type != "word"], shape(n)
        if s == "set _ to _":
            return [("set", self.variable(k[0]), self.value(k[1]), None, n)]
        if s == "change _ by _":
            v = self.variable(k[0])
            return [("set", v, ("bin", "+", v, self.number(k[1]), n), None, n)]
        if s == "if _ then":
            c = self.test(k[0])
            then, other = self.mouth(True)
            return [("if", c, then, other, n)]
        if s == "repeat _":
            self.made += 1
            e = self.number(k[0])
            return [("range", f"turn__{self.made}", ("int", 0, n), e, False, self.mouth(), n)]
        if s == "repeat until _":
            c = self.test(k[0])
            return [("while", ("un", "!", c, k[0]), self.mouth(), [], n)]
        if s == "forever":
            return [("while", ("bool", True, n), self.mouth(), [], n)]
        if s == "stop _" and chosen(k[0]) == "this script":
            return [("return", ("var", self.g.name, n), n)]
        if s in STACK:
            raise Refused(n, f"`{s.replace('_', '…')}` is not read in a block with a baby line")
        return self.call(n, k)

    def call(self, n, k):
        name = label(n)
        g = self.resolve.function(name, n)
        if g is None or g.sig is None or g.why:
            self.resolve(name, n)
            raise Refused(n, f"{name} is not read")
        if name == self.g.name:
            raise Refused(n, "a block that calls itself: all calls share one set of variables")
        touched = changes(g, self.resolve, n) - {name}
        if both := sorted(touched & self.used):
            raise Refused(n, f"{name} changes the variable {both[0]}, which this block uses too: all blocks share their variables, so give it a name of its own")
        args, i = [], 0
        for q, t in g.sig.params:
            if t[0] == "list":
                if self.types.get(q, ("",))[0] != "list":
                    raise Refused(n, f"{name} reads the list {q}, so the line of this block has to name it too")
                args.append(("var", q, n))
            elif i >= len(k):
                raise Refused(n, f"{name} has more inputs than this")
            else:
                args.append(self.test(k[i]) if t == ("bool",) else self.value(k[i]))
                i += 1
        if i != len(k):
            raise Refused(n, f"{name} has fewer inputs than this")
        return [("set", ("var", name, n), ("call", name, tuple(args), n), None, n)]

    # ---- values

    def value(self, n):
        if n.type == "square" and chosen(n) is None and not re.fullmatch(r"-?(0|[1-9]\d*)", inside(n)):
            return "text", '"' + inside(n).replace("\\", "\\\\").replace('"', '\\"') + '"', n
        return self.number(n)

    def number(self, n):
        t = inside(n).strip()
        if n.type in ("round", "square") and re.fullmatch(r"-?(0|[1-9]\d*)", t):
            return "int", int(t), n
        if n.type == "round" and not n.children:
            raise Refused(n, "an empty input")
        if n.type != "round":
            raise Refused(n, f"{short(n)} is no number")
        while len(n.children) == 1 and n.children[0].type == "round":      # ((a)) is (a)
            n = n.children[0]
            return self.number(n)
        k, s = [x for x in n.children if x.type != "word"], shape(n)
        if not k:
            q = name_of([inside(n)])
            if self.types.get(q, ("",))[0] == "list" or self.types.get(q) == ("bool",):
                raise Refused(n, f"{q} is no number")
            return "var", q, n
        m = re.fullmatch(r"_ ([-+*/]|mod) _", s)
        if m:
            a, b = self.number(k[0]), self.number(k[1])
            return ("call", "floormod of", (a, b), n) if m[1] == "mod" else ("bin", m[1], a, b, n)
        if s == "_ of _" and chosen(k[0]) in ("abs", "floor", "ceiling"):
            how = {"ceiling": "ceil"}.get(chosen(k[0]), chosen(k[0]))
            return "call", f"{how} of", (self.number(k[1]),), n
        if s == "item _ of _":
            return "index", self.list(k[1]), self.number(k[0]), n
        if s == "length of _" and chosen(k[0]) is not None:
            return "call", "len of", (self.list(k[0]),), n
        if s == "join _ _":
            return "bin", "join", self.value(k[0]), self.value(k[1]), n
        raise Refused(n, f"{short(n)} is not read")

    def list(self, n):
        q = name_of([chosen(n) or ""])
        if self.types.get(q, ("",))[0] != "list":
            raise Refused(n, f"the list {chosen(n) or short(n)} has to be in the baby line, as in ({q or 'xs'}: [int])")
        return "var", q, n

    def test(self, n):
        if n.type == "round" and len(n.children) == 1 and n.children[0].type == "angle":
            n = n.children[0]
        if n.type != "angle":
            raise Refused(n, f"{short(n)} is no yes or no")
        k, s = [x for x in n.children if x.type != "word"], shape(n)
        if s in ("_ < _", "_ > _", "_ = _"):
            return "bin", OPERATORS[s[2]], self.number(k[0]), self.number(k[1]), n
        if s in ("_ and _", "_ or _"):
            return s[2:-2], self.test(k[0]), self.test(k[1]), n
        if s == "not _":
            return "un", "!", self.test(k[0]), n
        if s == "_" and k[0].type == "angle":
            return self.test(k[0])
        q = name_of([inside(n)])
        if not k and self.types.get(q) == ("bool",):
            return "var", q, n
        raise Refused(n, f"{short(n)} is not read")


def own_nodes(n):
    todo = [n]
    while todo:
        x = todo.pop()
        yield x
        todo += x.children


def changes(g, resolve, n, seen=()):
    """The variables that a block changes, and those of all that it calls."""
    if g.name in seen or g.body is None:
        return set()
    out = {g.name}
    for x in g.body.children:
        if x.type == "comment":
            continue
        s = shape(x)
        if s in ("set _ to _", "change _ by _"):
            out.add(name_of([chosen(next(c for c in x.children if c.type != "word")) or ""]))
        elif s not in STACK and s not in ("end", "else") and (h := resolve.function(label(x), n)) is not None:
            out |= changes(h, resolve, n, (*seen, g.name))
    return out


def body(f, g, p, resolve):
    return Reader(g, p, resolve).read()


def calls(f, p):
    """[(name, arguments, node)] of the blocks of one's own that are used, in every script."""
    known = {g.name: g for g in f.functions}
    for x in own_nodes(f.tree):
        if x.type != "line" or x.parent.type == "function" and x is head(x.parent) or shape(x) in (*STACK, "end", "else"):
            continue
        k = iter([c for c in x.children if c.type != "word"])
        name, args = label(x), []
        sig = known[name].sig if name in known else None
        for t in [t for _, t in sig.params] if sig else [None] * sum(c.type != "word" for c in x.children):
            c = None if t is not None and t[0] == "list" else next(k, None)
            args.append(("int", int(inside(c)), c) if c is not None and re.fullmatch(r"-?\d+", inside(c)) else None)
        yield name, args, x
