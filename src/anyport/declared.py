"""What a function declares: its own variables, with the types and the scopes that the language gives them.

The reader (syntax.py) sees a declaration as a value that is set. That is not all it says: `double x = 5` halves to 2.5, `unsigned x` is
never below 0, an `int x` inside a block is another x than the one outside, and an x that is not declared here belongs to everybody. All of
it is read here, once for every language. What is not known to be harmless is refused.
"""
import re
from functools import lru_cache

from .syntax import Refused, short, text, walk

FIRST = {"c", "cpp", "objc", "java", "csharp", "dart"}         # double x: the type stands before the name
NODES = {
    "c": ("declaration", "for_range_loop"), "java": ("local_variable_declaration", "enhanced_for_statement", "resource"), "csharp": ("variable_declaration", "foreach_statement"),
    "dart": ("initialized_variable_definition", "for_loop_parts"), "go": ("var_spec", "const_spec", "short_var_declaration", "range_clause"), "kotlin": ("variable_declaration",),
    "swift": ("property_declaration", "for_statement"), "rust": ("let_declaration", "for_expression", "const_item", "static_item"),
    "scala": ("val_definition", "var_definition", "val_declaration", "var_declaration", "enumerator"), "zig": ("VarDecl", "PtrIndexPayload", "PtrListPayload", "PtrPayload", "Payload"), "pascal": ("declVar", "declConst"),
    "ada": ("object_declaration", "loop_parameter_specification", "iterator_specification"), "fortran": ("variable_declaration",), "javascript": ("variable_declarator", "for_in_statement"),
    "lua": ("variable_declaration", "local_variable_declaration", "for_numeric_clause", "for_generic_clause"), "perl": ("variable_declaration", "for_statement_2", "foreach_statement"),
}
NODES |= {"cpp": NODES["c"], "objc": NODES["c"], "typescript": NODES["javascript"]}
SCOPE = re.compile(r"(?i)block|body|compound|\bdo\b|^(for|while|if|else|case|switch|match|when|loop|foreach|enhanced_for|repeat|do)_|_(clause|entry|arm|case)$|statements$|function|method|program|subprogram|defproc|^source")
HARMLESS = {"const", "final", "static", "late", "readonly", "volatile", "register", "mut", "constant", "var", "val", "let", "auto", "lazy", "constexpr", "ref", "in", "scoped", "comptime", "lateinit", "aliased", "local", "my", "implicit"}
BOXES = {"list", "arraylist", "vec", "vector", "array", "arrays", "std", "seq", "slice", "mutablelist", "ilist", "ireadonlylist", "readonlylist", "of", "arraybuffer", "arrayslice", "java", "util", "system", "collections", "generic", "ienumerable", "span", "indexedseq"}
FLOATS = {"double", "float", "real", "decimal", "float64", "float32", "float16", "f64", "f32", "f16", "half", "cgfloat", "bigdecimal", "currency", "extended", "single", "numeric", "complex", "long_float", "num", "number"}


class Var:
    def __init__(self, name, type_, node, valued):
        self.name, self.type, self.node, self.valued = name, type_, node, valued
        while (node := node.parent) is not None and (not SCOPE.search(node.type) or node.type in ("for_clause", "for_loop_parts", "for_range_clause", "range_clause")):
            pass
        self.scope = (node.start_byte, node.end_byte) if node is not None else (0, 1 << 60)

    def inside(self, other):
        a, b = self.scope, other.scope
        return a != b and b[0] <= a[0] and a[1] <= b[1]


def cut(n, a, b):
    """The text of a node between two bytes, without comments."""
    s = n.text[max(0, a - n.start_byte):max(0, b - n.start_byte)].decode("utf-8", "replace")
    return re.sub(r"/\*.*?\*/|//[^\n]*", " ", s, flags=re.S)


def words_of(s):
    return re.findall(r"[A-Za-z_]\w*", s)


def variables(p, root):
    """[Var] of all that is declared under a node."""
    out = []
    for n in walk(root):
        if n.type in NODES.get(p.name, ()) and n.children:
            out += [Var(p.fold(name.lstrip("$@%")), t, n, v) for name, t, v in read(p, n)]
    return out


def names_in(n):
    return [c for c in walk(n) if not c.children and re.search(r"(?i)identifier|scalar|varname|^name$", c.type) and re.fullmatch(r"[$@%]?[A-Za-z_]\w*", text(c))]


def read(p, n):
    """[(name, the text of its type or None, has it a value)]"""
    if p.name in ("c", "cpp", "objc", "java", "csharp"):
        t = n.child_by_field_name("type")
        if t is None:
            return
        base = cut(n, n.start_byte, t.end_byte).split("(")[-1]
        ds = [c for c in n.children if c.start_byte >= t.end_byte and c.is_named and "comment" not in c.type]
        if n.type in ("for_range_loop", "enhanced_for_statement", "foreach_statement"):
            ds = ds[:1]
        for d in ds:
            inner, more, valued = d, "", n.type not in ("declaration", "local_variable_declaration", "variable_declaration")
            if d.type in ("init_declarator", "variable_declarator"):
                valued = any(text(c) == "=" or c.type in ("equals_value_clause", "argument_list", "initializer_list") for c in d.children)
                inner = d.child_by_field_name("declarator") or d.child_by_field_name("name") or d.children[0]
                more = "[]" if d.child_by_field_name("dimensions") is not None else ""
            if inner.type != "identifier" and "&" not in text(inner):
                more += "*"
            for name in names_in(inner)[:1]:
                yield text(name), base + more, valued
        return
    if p.name == "dart":
        name = n.child_by_field_name("name")
        if name is None:
            return
        base = cut(n, n.start_byte, name.start_byte).lstrip("(")
        yield text(name), base, n.type == "for_loop_parts" or any(text(c) == "=" for c in n.children)
        for c in n.children:
            if c.type == "initialized_identifier":
                yield text(names_in(c)[0]), base, any(text(x) == "=" for x in c.children)
        return
    if p.name == "swift":
        names, k = [], n.children
        for i, c in enumerate(k):
            if c.type == "pattern":
                t = k[i + 1] if i + 1 < len(k) and k[i + 1].type == "type_annotation" else None
                names.append((c, text(t).lstrip(": ") if t is not None else None, n.type == "for_statement" or any(text(x) == "=" for x in k[i + 1:i + 3])))
        for c, t, v in names:
            for x in names_in(c):
                yield text(x), t, v
        return
    if p.name == "go" and n.type in ("var_spec", "const_spec"):
        t = n.child_by_field_name("type")
        for c in n.children:
            if c.type == "identifier" and (t is None or c.end_byte <= t.start_byte):
                yield text(c), text(t) if t is not None else None, any(text(x) == "=" for x in n.children)
            elif c.type == "=":
                return
        return
    if p.name == "fortran":
        head, _, _ = text(n).partition("::")
        t = n.child_by_field_name("type")
        for c in n.children:
            if "::" in text(n) and c.start_byte < n.start_byte + len(head.encode()) or t is not None and c.start_byte < t.end_byte:
                continue
            for x in names_in(c)[:1]:
                yield text(x), text(t) if t is not None else head, c.type == "init_declarator"
        return
    if p.name == "lua":
        for c in walk(n):
            if c.type in ("variable_list", "attribute_list") or c is n and "for" in n.type:
                for x in c.children if c is not n else n.children[:1]:
                    if re.fullmatch(r"[A-Za-z_]\w*", text(x)):
                        yield text(x), None, True
                if c is not n:
                    return
        return
    # x: T = value, and all that has names alone
    stop = next((c.start_byte for c in n.children if text(c) in ("=", ":=", "<-", "in", "of", "range", "=>") or c.type in ("block",)), n.end_byte)
    if p.name == "zig" and "Payload" in n.type:
        stop = n.end_byte
    colon = next((c for c in n.children if text(c) == ":" and c.start_byte < stop), None)
    note = n.child_by_field_name("type")
    t = cut(n, colon.end_byte, stop) if colon is not None else text(note).lstrip(": ") if note is not None and note.type == "type_annotation" else None
    edge = colon.start_byte if colon is not None else note.start_byte if t is not None else stop
    if n.type in ("for_in_statement", "for_expression", "for_statement_2", "foreach_statement"):       # only what stands before `in`
        first = n.child_by_field_name("left") or n.child_by_field_name("pattern") or n.child_by_field_name("variable")
        found = names_in(first) if first is not None else [x for x in names_in(n) if x.end_byte <= stop][:1]
    else:
        found = [x for c in n.children if c.start_byte < edge for x in names_in(c)]
    for x in found:
        if text(x) not in HARMLESS and x.start_byte < edge:
            yield text(x), t.strip(" ;") if t else None, any(text(c) in ("=", ":=", "in", "of", "range", "<-") for c in n.children) or p.name in ("lua", "perl")


def kind(p, t):
    """What the text of a type says: None (nothing: it follows the value), a number type of lower.py, ("of", number type) for a list of them,
    or ("odd", the text) for all else."""
    if t is None or not p.native:
        return None
    said = " ".join(t.split())
    if p.name == "fortran":
        if m := re.fullmatch(r"(?i)integer\s*(?:\(\s*(?:kind\s*=\s*)?(\d+)\s*\)|\*\s*(\d+))?", said):
            size = int(m[1] or m[2] or 4)
            return ("int", 8 * size, True) if size in (4, 8) else ("odd", said)
        return "odd", said
    ws = [p.fold(w) for w in words_of(said.replace("?", " ")) if w not in HARMLESS]
    if not ws:
        return None
    boxed = bool(re.search(r"[\[<*(]", said)) or any(w.endswith(("Array", "Slice")) and w in p.native for w in ws)
    inner = [w for w in ws if w.lower() not in BOXES] if boxed else ws
    if inner and all(w in p.native or w in ("signed", "unsigned", "int") for w in inner):
        k = p.width(inner)
        if k is not None:
            return ("of", k) if boxed else k
    return "odd", said


def check(p, parts, params):
    """{name: kind}, and the reasons why the declarations of a function cannot be trusted."""
    vs, bad, kinds = [v for n in parts for v in variables(p, n)], [], {}
    by = {}
    for v in vs:
        if v.name != "_":
            by.setdefault(v.name, []).append(v)
    for v in vs:
        s = re.split(r"[=\n]", text(v.node))[0]
        if re.search(r"\b(static|thread_local|_Thread_local|extern|our|state)\b", s) and not re.search(r"\bconst(expr)?\b", s) or p.name == "fortran" and (
                re.search(r"(?i)\bsave\b", s) or v.valued and not re.search(r"(?i)\bparameter\b", s)):
            bad.append(Refused(v.node, f"{v.name} keeps its value from one call to the next"))
    for x, some in by.items():
        if x in params and p.name not in ("fortran", "perl"):
            bad.append(Refused(some[0].node, f"{x} is declared again, and is another variable than the parameter {x}: give it a name of its own"))
            continue
        for v in some:
            if any(v.inside(o) for o in some):
                bad.append(Refused(v.node, f"{x} is declared again inside the block, and is another variable than the {x} outside: give it a name of its own"))
                break
        else:
            if len(some) > 1 and not all(v.valued for v in some):
                bad.append(Refused(some[-1].node, f"{x} is declared more than once, and not always with a value: give each a name of its own"))
        got = {kind(p, v.type) for v in some}
        if len(got) > 1:
            bad.append(Refused(some[-1].node, f"{x} is declared with more than one type: give each a name of its own"))
        elif got:
            kinds[x] = got.pop()
    bad += unseen(p, parts, vs, params)
    return kinds, bad


LETS = ("java", "csharp", "cpp", "c", "objc", "kotlin", "swift", "scala", "dart", "go", "rust", "zig", "javascript", "typescript", "perl", "lua")      # what is declared in a block is gone after it


def unseen(p, parts, vs, params):
    """A name where no declaration of it is in force: there it is a field, or a variable of the file, and not the one of the block."""
    by = {}
    for v in vs if p.name in LETS else ():
        if not (p.name in ("javascript", "typescript") and v.node.type == "variable_declaration") and v.name != "_" and v.name not in params:
            by.setdefault(v.name, []).append(v)
    late = {x for x, some in by.items() if any(p.name in ("javascript", "typescript") and w.name == x and w.node.type == "variable_declaration" for w in vs)}
    for part in parts:
        for n in walk(part):
            if n.children or (x := p.fold(text(n).lstrip("$@%"))) not in by or x in late or not re.search(r"(?i)identifier|scalar|varname|^name$", n.type) or re.search(r"field|property|type", n.type):
                continue
            before, after = n.prev_sibling, n.next_sibling
            if before is not None and text(before) in (".", "->", "::", "?.", "goto") or after is not None and text(after) == ":" or n.parent.type in ("call_expression", "method_invocation", "labeled_statement") and after is not None and text(after)[:1] == "(":
                continue
            if not any(v.scope[0] <= n.start_byte < v.scope[1] and v.node.start_byte <= n.start_byte for v in by[x]):
                yield Refused(n, f"{x} is not the variable of that name that is declared in a block here: give each a name of its own")


def fits(x, k, t, n, lit, whole):
    """Refuses a value of type t for a name that is declared as k. Gives the number type that the name has, or None."""
    if k is None:
        return None
    inner = t[1] if t[0] in ("list", "opt") and len(t) > 1 else t
    number = whole(inner) or inner == lit
    if k[0] == "odd":
        if number or inner[0] == "bool" and not re.search(r"(?i)bool|logical", k[1]):
            raise Refused(n, f"{x} is declared as {k[1]}, which is no whole number that is known here")
        return None
    if k[0] == "of":
        if t[0] == "list" and inner != lit and number and tuple(inner[-2:]) != tuple(k[1][-2:]) or number and t[0] != "list":
            raise Refused(n, f"{x} is declared as another type than what it gets")
        return None
    if inner[0] in ("bool", "any"):
        raise Refused(n, f"{x} is a number and gets {'a bool' if inner[0] == 'bool' else 'a value that is any'}")
    return k


def exact(p, x, k, n):
    """Refuses a decimal for a name that is declared as something else than the language's exact decimal."""
    if k is not None and not is_exact(p, k):
        raise Refused(n, f"{x} is declared as {k[1] if k[0] == 'odd' else 'another type'}, and gets a decimal")


def is_exact(p, k):
    return k is not None and k[0] == "odd" and p.name in DECIMAL and k[1].split(".")[-1].strip() == DECIMAL[p.name]


DECIMAL = {"csharp": "decimal", "java": "BigDecimal", "kotlin": "BigDecimal", "scala": "BigDecimal"}


# ---------------------------------------------------------------- fields

@lru_cache(maxsize=None)
def types_in(p, data):
    """The words of a file that may be the name of a type that it declares: `bodies` looks for no others."""
    s = data.decode("utf-8", "replace")
    looks = r"(?i)^[ \t]*type\b[^\n]*" if p.name == "fortran" else r"(?i)\b\w+\s*(?:=|is\b)\s*(?:packed\s+)?record\b" if p.name in ("pascal", "ada") else r"\b(?:struct|class|record|type|object|union|interface|const)\s+\w+|\}\s*\w+\s*;"
    return frozenset(w.lower() for m in re.finditer(looks, s, re.M) for w in re.findall(r"\w+", m[0]))


@lru_cache(maxsize=None)
def bodies_in(p, data, name):
    return tuple(bodies(p, data.decode("utf-8", "replace"), name)) if name.lower() in types_in(p, data) else ()


def bodies(p, source, name):
    """What stands in the type of this name, wherever the text declares one."""
    source = source.replace("\r\n", "\n")                    # a checkout on Windows
    w, out = re.escape(name), []
    if p.name in ("pascal", "ada"):
        for m in re.finditer(rf"(?i)\b{w}\s*(?:=|is)\s*(?:packed\s+)?record\b", source):
            end = re.compile(r"(?i)\bend\b").search(source, m.end())
            out.append(source[m.end():end.start() if end else len(source)])
        return out
    if p.name == "fortran":
        for m in re.finditer(rf"(?im)^[ \t]*type\b(?!\s*\()[^:\n!]*?(?:::)?[ \t]*\b{w}[ \t]*(?:![^\n]*)?$", source):
            end = re.compile(r"(?im)^[ \t]*end[ \t]*type\b").search(source, m.end())
            out.append(source[m.end():end.start() if end else m.end()])
        return out
    for m in re.finditer(rf"\b(?:struct|class|record|type|object|union|interface)\s+{w}\b(?:\s*<[^<>{{}}]*>)?(?=\s*\(|[^;(){{}}]*\{{)|\bconst\s+{w}\s*=(?=[^;(){{}}]*\{{)", source):
        out.append(source[m.end():])
    for m in re.finditer(rf"\}}\s*{w}\s*;", source):         # typedef struct { ... } Seat;
        out.append(source[source.rfind("struct", 0, m.start()):m.end()])
    return out


def accessor(p, sources, f):
    """Code of the project that runs when the field f is read or set, as it is written; or None. Then nobody knows what the field holds."""
    from .shapes import plain
    x, more = re.escape(f), r"(?:(?:private|protected|internal|fileprivate|public|override|inline|final|open|@\w+)(?:\([^)]*\))?\s+)*"
    script = rf"\b(?:get|set|accessor)\s+{x}\b|\b(?:get|set)\s*(?:\[|['\"]{x}['\"])|\bdefinePropert(?:y|ies)\b|__define[GS]etter__|\bnew\s+Proxy\b|@\w+[^\n]*\n?\s*{x}\b"
    looks = {"csharp": rf"[\w>\]?]\s+(?<!return )(?:\w+\s*\.\s*)*{x}\s*(?:=>|\{{(?!\s*{more}get;\s*(?:{more}(?:set|init);)?\s*\}}))[^\n]*",
             "swift": rf"@[\w.]+(?:<[^\n]*?>)?(?:\([^)]*\))?\s+(?:[\w()]+\s+)*var\s+{x}\b|\blazy\s+(?:\w+\s+)*var\s+{x}\b",
             "python": rf"(?m)^[ \t]+(?:async\s+)?def\s+{x}\s*\(|\b{x}\s*=\s*\(*\s*(?:property|cached_property)\b|__setattr__|__getattribute__|\bsetattr\(\s*(?!self\b)[^,\n]+,\s*['\"]{x}['\"]",
             "php": r"(?i)function\s*&?\s*__[sg]et\b", "ruby": rf"\bdef\s+(?:self\.)?{x}(?:[ \t]*=|\b(?![?!])[ \t]*(?:$|[\n;]|\(\s*(?:\)|[*&]|\w+\s*=)))|\bdefine_method\b[ (]*:?['\"]?{x}\b", "scala": rf"\bdef\s+`?{x}`?(?:_=|\s*(?:\[|\(\s*\))|\b(?!\s*[(\[]))|\blazy\s+val\s+{x}\b",
             "dart": rf"\b(?:get|set)\s+{x}\b|\blate\b[^;\n]*\b{x}\s*=", "javascript": script, "typescript": script}
    for data in sources if p.name in looks or p.name == "kotlin" else ():
        s = plain(p, data)
        if m := re.search(looks.get(p.name, r"(?!)"), s):
            return " ".join(m[0].split())[:50]
        for m in re.finditer({"kotlin": rf"\bva[lr]\s+(?:<[^>\n]*>\s*)?`?{x}\b", "swift": rf"\bvar\s+(?:[^\n=;]*,\s*)?{x}\b", "php": rf"(?i)\b(?:public|protected|private|var|readonly|static)\s[^;{{}}$()]*\${x}\b"}.get(p.name, r"(?!)"), s):
            if part := after(p, s, m.end()):
                return " ".join((m[0] + part).split())[:50]
        if p.name == "python" and (m := next((l for l in class_lines(s) if re.match(rf"\s*{x}\s*(?::[^=]+)?=(?!=)", l) and not re.match(rf"\s*{x}\s*(?::[^=]+)?=\s*(?:[-+\d.'\"\[{{]|(?:None|True|False)\b|\(\s*\)|(?:dataclasses\.)?field\(|(?:int|bool|str|len|min|max|abs)\()", l)), None)):
            return m.strip()[:50]
    return None


def after(p, s, i):
    """The code that belongs to the property whose name ends at i: what gives it, and what looks on when it is set. Or None."""
    depth, start = 0, i
    words = re.compile(r"[A-Za-z_]\w*")
    while i < len(s):
        c = s[i]
        if c == "{" and not depth and p.name in ("swift", "php"):
            return s[start:i + 1] + s[i + 1:i + 30]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth < 0:
                return None
        elif not depth and (c == ";" and p.name != "kotlin" or c == "," or c == "\n" and p.name == "swift" and not re.match(r"\s*(?:\{|=)", s[i:]) and s[start:i].rstrip()[-1:] not in ("=", ":")):
            return None
        elif not depth and p.name == "kotlin" and (m := words.match(s, i)):
            if m[0] in ("by", "get", "set"):
                return s[start:m.end()]
            if m[0] in ("fun", "val", "var", "class", "object", "interface", "init", "constructor", "companion", "typealias"):
                return None
            i = m.end()
            continue
        i += 1
    return None


@lru_cache(maxsize=None)
def class_lines(s):
    """The lines that stand in a class of Python itself, and not in a function of it."""
    out, open_ = [], []
    for line in s.split("\n"):
        if line.strip()[:1] in ("", ")", "]", "}"):          # the last line of a head over several lines ends no class
            continue
        deep = len(line) - len(line.lstrip())
        while open_ and deep <= open_[-1][0]:
            open_.pop()
        if open_ and open_[-1][1] == "class":
            out.append(line)
        if m := re.match(r"\s*(?:async\s+)?(class|def)\b", line):
            open_.append((deep, m[1]))
    return tuple(out)


def own(s):
    """What a type says of its own fields: the parentheses after its name, and its braces without what stands in braces or parentheses there."""
    out, depth, round_, opened = [], 0, 0, False
    for i, c in enumerate(s):
        if c == "}":
            depth -= 1
            if depth <= 0:
                break
            if depth == 1:
                out.append(";")
        elif c == ")":
            round_ -= 1
            if depth == 0 and round_ == 0 and not re.match(r"[^;\n}]*\{", s[i + 1:]):
                break
            if depth == 1 and round_ == 0:
                out.append(" ")
        elif c == "{":
            depth += 1
            out.append(";")
        elif c == "(":
            round_ += 1
            out.append(";" if depth == 0 else " ( ")
        elif depth == 0 or depth == 1 and round_ == 0:
            out.append(c)
    return "".join(out)


def field_kind(p, bodies, f):
    """The kind of the field `f` in the text of the types that may hold it. None if it is not there or says nothing."""
    out = set()
    if p.name == "fortran":
        for row in re.split(r"[\n;]", re.sub(r"![^\n]*", "", "\n".join(bodies))):
            t, mark, names = row.partition("::")
            if not mark:                                       # integer price
                m = re.match(r"\s*(\w+(?:\s*\([^()]*\)|\s*\*\s*\d+)?)\s+(.*)", row)
                t, names = (m[1], m[2]) if m else ("", "")
            for one in re.split(r",(?![^()]*\))", names):
                if one.split("=")[0].split("(")[0].strip().lower() == f:
                    out.add(kind(p, t.strip()) if "(" not in one.split("=")[0] and "&" not in row else ("odd", one.strip()))
        return out
    for body in bodies:
        s = re.sub(r"/\*.*?\*/|//[^\n]*|--[^\n]*" if p.name == "ada" else r"/\*.*?\*/|//[^\n]*", " ", body, flags=re.S)
        s = s if p.name in ("pascal", "ada") else own(re.sub(r"(?s)\"\"\".*?\"\"\"|\"(?:\\.|[^\"\\\n])*\"|`[^`]*`|'(?:\\.|[^'\\\n])'", "0", s))
        flags = re.I if p.ignores_case else 0
        if p.name in FIRST:
            pieces = re.split(r"([;{}()]|=>)", s)
            for piece, end in zip(pieces[::2], [*pieces[1::2], ""]):
                m = re.search(rf"^(.*?)\b{re.escape(f)}\b\s*(=|,|\[|$)", piece.strip(), flags | re.S)
                if m and end == "(" and not m[2] and p.name in ("java", "csharp", "dart"):
                    continue                                   # a method that is called the same
                if not m or "return" in m[1]:
                    continue
                before = m[1].split(",")
                if "=" in m[1]:                                # long sold = 0, price
                    if before[-1].strip() or "=" not in before[0] and len(before) > 1 and any("=" in q for q in before[1:]) and not words_of(before[0]):
                        continue
                    before[0] = before[0].split("=")[0]
                mine = before[-1].strip()
                t = mine if words_of(mine) else before[0].rsplit(None, 1)[0] if words_of(before[0]) else ""
                t = re.sub(r"@\w+|\b(public|private|protected|internal|required|unowned|weak|init|final|static|volatile|transient|readonly)\b", " ", t).strip()
                if words_of(t) and not re.search(r"[-+/%]" if re.fullmatch(r"[\w.]+(?:\s*<[\w.,?<>\[\]\s]*>)?[\[\]\s?]*", t) else r"[-+/%.]", t.replace("::", "")):
                    out.add(kind(p, t + ("[]" if m[2] == "[" else "")))
        elif p.name == "go":
            for m in re.finditer(rf"(?m)^\s*(?:\w+\s*,\s*)*{re.escape(f)}\b(?:\s*,\s*\w+)*\s+([^\s`]+)", s.replace("{", "\n").replace(";", "\n")):
                out.add(kind(p, m[1]))
        elif p.name == "kotlin":                               # a parameter without val is no field
            for m in re.finditer(rf"\bva[lr]\s+{re.escape(f)}\b(?:\s*:\s*([^,;=)}}\n]+))?", s):
                out.add(kind(p, m[1]) if m[1] else ("odd", "of the value it gets"))
        else:
            for m in re.finditer(rf"\b{re.escape(f)}\b(?:\s*,\s*\w+)*\s*:\s*([^,;=)}}\n]+)", s, flags):
                out.add(kind(p, m[1]))
    return out
