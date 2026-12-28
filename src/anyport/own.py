"""Languages that are read here and not by tree-sitter: the Lisps, Visual Basic, Scratch and Blood. Each has a module with

    root(data, p)           the file as a tree of Node, comments among them
    find(root, data, p)     [(node, name, line)] of its functions
    header(f, p)            the function against its baby line; sets f.body, and f.result where a name holds the result
    body(f, g, p, resolve)  its statements, as the tuples of syntax.py
    calls(f, p)             [(name, [arguments as tuples, None where one is not read], node)] in the whole file

What is not known is Refused with its place, as everywhere.
"""


class Node:
    """As much of a tree-sitter node as check.py, merge.py and the tests ask for."""
    is_missing = is_extra = False
    is_named = True
    next_named_sibling = None

    def __init__(self, type_, data, start, end, at, to, children=()):
        self.type, self.start_byte, self.end_byte, self.start_point, self.end_point = type_, start, end, at, to
        self.data, self.children, self.parent = data, list(children), None
        for c in self.children:
            c.parent = self

    @property
    def text(self):
        return self.data[self.start_byte:self.end_byte]

    @property
    def has_error(self):
        return self.type == "ERROR" or any(c.has_error for c in self.children)

    def child_by_field_name(self, name):
        return None


def over(nodes, whole, type_="body"):
    """One node over several that stand beside each other. They keep the parent that they have."""
    if not nodes:
        return Node(type_, whole.data, whole.end_byte, whole.end_byte, whole.end_point, whole.end_point)
    n = Node(type_, whole.data, nodes[0].start_byte, nodes[-1].end_byte, nodes[0].start_point, nodes[-1].end_point)
    n.children, n.parent = list(nodes), whole
    return n


class Places:
    """The line and column of a byte."""

    def __init__(self, data):
        self.starts = [0]
        for i, b in enumerate(data):
            if b == 10:
                self.starts.append(i + 1)

    def __call__(self, byte):
        from bisect import bisect_right
        line = bisect_right(self.starts, byte) - 1
        return line, byte - self.starts[line]


def module(name):
    """The module that reads a language, or None."""
    from . import blood, lisp, scratch, vb
    return {"commonlisp": lisp, "scheme": lisp, "clojure": lisp, "vb": vb, "scratch": scratch, "blood": blood}.get(name)


def written(x, tag):
    """The nodes of all expressions with one of the tags in statements or an expression."""
    if isinstance(x, (tuple, list)):
        if isinstance(x, tuple) and x and (x[0] in tag or x[0] == "bin" and x[1] in tag or x[0] == "call" and x[1] in tag):
            yield x[-1]
        for c in x:
            yield from written(c, tag)
