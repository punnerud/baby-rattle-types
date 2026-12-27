"""map, filter, sum and reduce over a list. They are read as the loop that they stand for, so the prover has nothing new to know:

    sum(half(p) for p in prices if p > 10)          acc = 0; for p in prices: if p > 10: acc = acc + half(p)
    prices.filter(p => p > 10).map(half).reduce((a, p) => a + p, 0)

What is passed on has to be a lambda of one expression or the name of a function with a baby line. A reduce has to say where it starts, for
without that it fails on an empty list. `expression` reads one, as ("fold", list, steps, start, acc, item, body, node), and `expand` writes the loops.
"""
from .syntax import Refused, short, text

# which names keep some items, change each, and end in one number; `fold`: is the start before the function (0) or after (1)?
CHAINS = {
    "javascript": dict(keep=("filter",), change=("map",), sum=(), fold={"reduce": 1}),
    "java": dict(keep=("filter",), change=("map",), sum=("sum",), fold={"reduce": 0}),
    "csharp": dict(keep=("Where",), change=("Select",), sum=("Sum",), fold={"Aggregate": 0}),
    "kotlin": dict(keep=("filter",), change=("map",), sum=("sum", "sumOf"), fold={"fold": 0}),
    "ruby": dict(keep=("select", "filter"), change=("map", "collect"), sum=("sum",), fold={"reduce": 0, "inject": 0}),
}
CHAINS["typescript"] = CHAINS["javascript"]
LAMBDAS = ("lambda", "arrow_function", "lambda_expression", "block", "do_block", "lambda_literal")
LISTS = ("lambda_parameters", "formal_parameters", "inferred_parameters", "parameter_list", "block_parameters", "required_parameter", "variable_declaration", "parameter", "implicit_parameter")


def expression(s, n):
    if s.p.name == "python":
        return python(s, n)
    names = CHAINS.get(s.p.name)
    if names is None or (got := link(s, n)) is None:
        return None
    of, name, args = got
    if name in names["sum"]:
        if len(args) > 1 or args and s.p.name == "java":
            return None
        start, a, x = ("int", 0, n), "sum so far", None
        body = None
    elif name in names["fold"]:
        if len(args) != 2:
            raise Refused(n, f"{name} without the number that it starts from: it fails on an empty list")
        f = args[1 - names["fold"][name]]
        start = s.expr(args[names["fold"][name]])
        (a, x), body = function(s, f, 2)
    else:
        return None
    steps, args = [], args if name in names["sum"] else ()
    if args:
        steps.append(("change", *step(s, args[0])))
    while (got := link(s, of)) is not None and (got[1] in names["keep"] or got[1] in names["change"]):
        of, name, more = got
        if len(more) != 1:
            raise Refused(of, f"{name} with {len(more)} arguments")
        steps.insert(0, ("keep" if name in names["keep"] else "change", *step(s, more[0])))
    if s.p.name == "java":
        got = link(s, of)
        if got is None or got[1] != "stream" or text(got[0]) not in ("Arrays", "java.util.Arrays") or len(got[2]) != 1:
            raise Refused(of, f"{short(of)}: `Arrays.stream(xs)` is read")
        of = got[2][0]
    return "fold", s.expr(of), tuple(steps), start, a, x, body, n


def link(s, n):
    """(receiver, name, arguments) of `receiver.name(arguments)`, a block or a trailing lambda among them."""
    f = lambda n, *names: next((c for x in names if (c := n.child_by_field_name(x)) is not None), None)
    if s.p.name == "kotlin":
        k = s.named(n)
        if n.type != "call_expression" or len(k) != 2 or k[0].type != "navigation_expression" or k[1].type != "call_suffix":
            return None
        of, last = s.named(k[0])[0], s.named(k[0])[-1]
        args = []
        for c in s.named(k[1]):
            args += [s.named(x)[-1] for x in s.named(c)] if c.type == "value_arguments" else [s.named(c)[-1]] if c.type == "annotated_lambda" else [None]
        return (of, text(last).lstrip("."), args) if last.type == "navigation_suffix" and None not in args else None
    if n.type in ("method_invocation", "call"):                 # Java and Ruby
        of, name, args, block = f(n, "object", "receiver"), f(n, "name", "method"), f(n, "arguments"), f(n, "block")
        args = [*(s.named(args) if args is not None else ()), *([block] if block is not None else ())]
    elif n.type in ("call_expression", "invocation_expression"):
        who, args = f(n, "function"), f(n, "arguments")
        if who is None or args is None or who.type not in ("member_expression", "member_access_expression") or "?" in text(who)[len(text(f(who, "object", "expression"))):]:
            return None
        of, name = f(who, "object", "expression"), f(who, "property", "name")
        args = [s.named(c)[-1] if c.type == "argument" and s.named(c) else c for c in s.named(args)]
    else:
        return None
    return (of, text(name), args) if of is not None and name is not None else None


def function(s, f, many):
    """(the names of its parameters, its body) of a lambda with one expression."""
    if f.type not in LAMBDAS:
        raise Refused(f, f"{short(f)}: a lambda of {many} parameters is read here")
    head = f.child_by_field_name("parameters") or f.child_by_field_name("parameter")
    if head is None and f.type == "lambda_literal":
        head = next((c for c in s.named(f) if c.type == "lambda_parameters"), None)
    names = ["it"] if head is None and s.p.name == "kotlin" else []

    def go(n):
        if n.type in ("identifier", "simple_identifier", "implicit_parameter"):
            names.append(text(n))
        elif n.type in LISTS:
            for c in s.named(n):
                go(c)
        elif not n.type.endswith("type") and n.type != "type_annotation":
            raise Refused(n, f"{short(n)} as a parameter of a lambda")
    if head is not None:
        go(head)
    if len(names) != many or len(set(names)) != many or any(c.type == "async" for c in f.children):
        raise Refused(f, f"{short(f)}: a lambda of {many} parameter{'s' if many > 1 else ''} is read here")
    body = f.child_by_field_name("body") or s.named(f)[-1]
    while body.type in ("block_body", "body_statement", "statements", "expression_statement") and len(s.named(body)) == 1:
        body = s.named(body)[0]
    if body.type in ("block_body", "body_statement", "statements", "statement_block", "block", "lambda_parameters"):
        raise Refused(f, "a lambda with statements in it: one expression is read")
    return names, s.expr(body)


def step(s, f):
    """(x, body) of what is done to one item; (None, name) for a function that is passed on by its name."""
    if f.type in ("identifier", "simple_identifier"):
        return None, ("named", text(f), f)
    (x,), body = function(s, f, 1)
    return x, body


def python(s, n):
    if n.type != "call":
        return None
    who, args = n.child_by_field_name("function"), n.child_by_field_name("arguments")
    name = text(who)
    if name not in ("sum", "reduce", "functools.reduce") or args is None:
        return None
    if name == "sum" and args.type == "generator_expression":
        return "fold", *source(s, args), ("int", 0, n), "sum so far", None, None, n
    k = s.named(args)
    if any(c.type in ("keyword_argument", "list_splat") for c in k):
        raise Refused(n, short(n))
    if name == "sum":
        if len(k) != 1:
            raise Refused(n, "sum() with a start")
        return "fold", *source(s, k[0]), ("int", 0, n), "sum so far", None, None, n
    if len(k) != 3:
        raise Refused(n, "reduce without the number that it starts from: it fails on an empty list")
    (a, x), body = function(s, k[0], 2)
    return "fold", *source(s, k[1]), s.expr(k[2]), a, x, body, n


def source(s, n):
    """(the list, the steps) of a list, of map() and filter(), or of a generator or a list comprehension."""
    if n.type == "call" and text(n.child_by_field_name("function")) in ("map", "filter"):
        k = s.named(n.child_by_field_name("arguments"))
        if len(k) != 2:
            raise Refused(n, "map() and filter() over one list are read")
        xs, steps = source(s, k[1])
        return xs, (*steps, ("change" if text(n.child_by_field_name("function")) == "map" else "keep", *step(s, k[0])))
    if n.type in ("generator_expression", "list_comprehension"):
        k = s.named(n)
        if [c.type for c in k[1:]] not in (["for_in_clause"], ["for_in_clause", "if_clause"]) or any(c.type == "async" for c in k[1].children):
            raise Refused(n, "one `for` and at most one `if` are read here")
        x = k[1].child_by_field_name("left")
        if x.type != "identifier":
            raise Refused(x, "one name for each item is read here")
        xs, steps = source(s, k[1].child_by_field_name("right"))
        return xs, (*steps, *([("keep", text(x), s.expr(s.named(k[2])[0]))] if len(k) == 3 else []), ("change", text(x), s.expr(k[0])))
    return s.expr(n), ()


def names(e, inside=False):
    """The variables that are read or set in statements or an expression, without those that belong to a fold."""
    out = set()
    for x in e if isinstance(e, (tuple, list)) else ():
        if isinstance(x, tuple) and x[:1] == ("fold",):
            out |= names((x[1], x[3]))
        elif isinstance(x, (tuple, list)):
            out |= names(x)
    if isinstance(e, tuple) and e[:1] == ("var",):
        out.add(e[1])
    if isinstance(e, tuple) and e[:1] in (("range",), ("each",)) and isinstance(e[1], str):
        out.add(e[1])
    return out


def expand(low, body):
    """The statements, with a loop in front of each that has a fold in it."""
    used = names(body) | {p for p, _ in low.sig.params}
    count = [0]

    def loop(e, before):
        _, xs, steps, start, a, x, inner, n = e
        count[0] += 1
        acc, out = f"{a} {count[0]}", []                            # its own name: two of them may stand in one expression

        def named(name):
            if name in used:
                raise Refused(n, f"{name} is a name outside of it too: give the item another name")
            return name
        item = next((named(s[1]) for s in steps if s[1]), None) or (named(x) if x and not steps else "item")
        if item in used:
            item = f"item {count[0]}"
        value, tests = ("var", item, n), []
        todo = out
        for how, y, f in steps:
            if f[0] == "named":
                if len(low.resolve(f[1], f[2])[1].params) != 1:
                    raise Refused(f[2], f"{f[1]} takes more than the item")
                f = "call", f[1], (value,), f[2]
            else:
                if y != item and y in used:
                    named(y)
                f = put(f, {y: value})
            if how == "change":
                value = f
                if value[0] != "var":                          # worked out once
                    todo.append(("set", ("var", f"{item} {len(tests)} {count[0]}", n), value, None, n))
                    value = "var", f"{item} {len(tests)} {count[0]}", n
                    tests.append(None)
            else:
                rest = []
                todo.append(("if", f, rest, [], n))
                todo = rest
        so_far = "var", acc, n
        if inner is None:
            total = "bin", "+!" if low.p.name == "csharp" else "+", so_far, value, n      # Sum() stops the program where + goes round
        else:
            if x in used and x != item:
                named(x)
            total = put(inner, {a: so_far, x: value})
        todo.append(("set", so_far, total, None, n))
        before += [("set", so_far, start, None, n), ("each", item, xs, out, n)]
        return so_far

    def put(e, new):
        """e with these values for its own names."""
        if not isinstance(e, tuple):
            return e
        if e[:1] == ("var",) and e[1] in new:
            return new[e[1]]
        if e[:1] == ("fold",):
            raise Refused(e[-1], "one inside another: put it in a variable, or in a function of its own")
        return type(e)(put(x, new) for x in e)

    def value(e, before, sure=True):
        if not isinstance(e, tuple):
            return e
        if e[:1] == ("fold",):
            if not sure:
                raise Refused(e[-1], "it only runs sometimes here: put it in a variable first")
            return loop((*e[:3], value(e[3], before), *e[4:]), before)
        if e[:1] in (("and",), ("or",), ("if",)):
            return (e[0], value(e[1], before, sure), *(value(x, before, False) for x in e[2:]))
        return type(e)(value(x, before, sure) for x in e)

    def go(stmts):
        out = []
        for s in stmts:
            before, new = [], []
            if s[0] == "return" and isinstance(s[1], tuple) and s[1][:1] == ("if",) and has(s[1]):      # one of them runs, so each gets a place of its own
                _, c, a, b, n = s[1]
                s = "if", c, [("return", a, n)], [("return", b, n)], n
            for x in s:
                new.append(go(x) if isinstance(x, list) else value(x, before, s[0] != "while") if isinstance(x, tuple) else x)
            out += [*before, tuple(new)]
        return out
    return go(body) if has(body) else body


def has(e):
    return isinstance(e, tuple) and e[:1] == ("fold",) or isinstance(e, (tuple, list)) and any(has(x) for x in e)
