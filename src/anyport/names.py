"""Which function is meant by a name: by the classes, the imports and the number of arguments, and never by the name alone.

A name that is found in the wrong place gives a promise that nobody made, so what is not clear is no match. Languages with a reader of
their own (own.py), COBOL and the SQL dialects have one space of names, and do not come here.
"""
import os
import re
import sys

from .syntax import Refused, text, walk

CLASS = re.compile(r"class|struct|impl_item|object_definition|object_declaration|companion_object|interface|enum|trait|record_declaration|extension|protocol|mixin")
LISTED = ("python", "javascript", "typescript", "go")          # an import has to say it, and is read here
OPEN = ("java", "csharp", "cpp", "kotlin", "swift", "scala", "dart", "ruby", "php", "objc")      # f() may be a method of the class around it


GO = set("archive bufio bytes cmp compress container context crypto database debug embed encoding errors expvar flag fmt go hash html image index io iter log maps "
         "math mime net os path plugin reflect regexp runtime slices sort strconv strings structs sync syscall testing text time unicode unique unsafe weak".split())


def home(n):
    """The class that a node stands in, or None."""
    while (n := n.parent) is not None:
        if CLASS.search(n.type) and not n.type.endswith(("body", "_list", "call", "expression")):
            return n
    return None


def called(n):
    c = n.child_by_field_name("name") or n.child_by_field_name("type") or next((c for c in n.children if re.search(r"identifier|constant|name$", c.type)), None)
    return re.split(r"[<\[(]", text(c))[0].strip() if c is not None else None


def of_class(p, g):
    """The name of the class whose method g is; "" if nobody can say it; None if it is no method."""
    if p.name == "go" and (r := g.node.child_by_field_name("receiver")) is not None:
        return re.sub(r"[()*]", " ", text(r)).split()[-1]
    c = home(g.node)
    if c is not None:
        return called(c) or ""
    if p.name == "cpp" and (m := re.search(rf"(\w+)\s*::\s*{re.escape(g.name)}\s*$", text(g.node).split("(")[0])):
        return m[1]
    return None


def imports(p, source):
    """[(module as it is written, {name here: name there} or None for the whole module, the name of the module here)] of a file."""
    out = []
    if p.name == "python":
        for m in re.finditer(r"(?m)^[ \t]*from[ \t]+([.\w]+)[ \t]+import[ \t]+(\([^)]*\)|[^\n#;]+)", source):
            names = {}
            for one in re.sub(r"#[^\n]*|[()\\]", " ", m[2]).split(","):
                if w := re.fullmatch(r"\s*(\w+)(?:\s+as\s+(\w+))?\s*", one):
                    names[w[2] or w[1]] = w[1]
            out.append((m[1], names, None))
            out += [(m[1] + ("" if m[1].endswith(".") else ".") + there, None, here) for here, there in names.items()]      # `from . import rules`
        for m in re.finditer(r"(?m)^[ \t]*import[ \t]+([^\n#;]+)", source):
            for one in m[1].split(","):
                if w := re.fullmatch(r"\s*([\w.]+)(?:\s+as\s+(\w+))?\s*", one):
                    out.append((w[1], None, w[2] or w[1].split(".")[-1]))
    elif p.name == "go":
        block = "\n".join(m[1] or m[2] for m in re.finditer(r"(?m)^import\s*(?:\(([^)]*)\)|([^\n]+))", source))
        for m in re.finditer(r"(?m)^\s*([\w.]+\s+)?[\"`]([^\"`]+)[\"`]", block):
            out.append((m[2], None, (m[1] or m[2].split("/")[-1]).strip()))
    else:
        for m in re.finditer(r"(?m)^\s*import\s+([^;'\"]*?)\s*from\s*['\"]([^'\"]+)['\"]", source):
            if whole := re.search(r"\*\s*as\s+(\w+)", m[1]):
                out.append((m[2], None, whole[1]))
            if braces := re.search(r"\{([^}]*)\}", m[1]):
                names = {}
                for one in re.sub(r"//[^\n]*|/\*.*?\*/", " ", braces[1], flags=re.S).split(","):
                    if w := re.fullmatch(r"\s*([\w$]+)(?:\s+as\s+([\w$]+))?\s*", one):
                        names[w[2] or w[1]] = w[1]
                out.append((m[2], names, None))
            if first := re.match(r"([\w$]+)\s*(?:,|$)", m[1]):   # the default export: it has the name that it has there, or it is not found
                out.append((m[2], {first[1]: first[1]}, None))
        for m in re.finditer(r"\b(?:const|let|var)\s+(\w+|\{[^}]*\})\s*=\s*require\(\s*['\"]([^'\"]+)['\"]\s*\)", source):
            if m[1].startswith("{"):
                names = {w[2] or w[1]: w[1] for one in m[1][1:-1].split(",") if (w := re.fullmatch(r"\s*(\w+)(?:\s*:\s*(\w+))?\s*", one))}
                out.append((m[2], names, None))
            else:
                out.append((m[2], None, m[1]))
    return out


def under(path, folder):
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def lies_in(p, module, here, there):
    """Can the file `there` be what `module` means in the file `here`? A folder means what lies below it, for it may hand on their names."""
    here, there = os.path.abspath(here), os.path.splitext(os.path.abspath(there))[0]
    if p.name == "go":
        return module.split("/")[0] not in GO and os.path.basename(os.path.dirname(there)) == module.split("/")[-1]
    if p.name == "python":
        dots = len(module) - len(module.lstrip("."))
        path = module.lstrip(".").replace(".", "/")
        if not dots:                                             # from a folder above this file, or `src` in one
            if path.split("/")[0] in sys.stdlib_module_names:
                return False
            folder, wants = os.path.dirname(here), []
            while True:
                wants += [os.path.join(folder, path), os.path.join(folder, "src", path)]
                if os.path.dirname(folder) == folder:
                    break
                folder = os.path.dirname(folder)
            return any(under(there, w) for w in wants)
        folder = here
        for _ in range(dots):
            folder = os.path.dirname(folder)
        want = os.path.join(folder, path) if path else folder
    else:
        if not module.startswith("."):
            return False                                         # a package: its files are not these, as far as anybody can see here
        want = os.path.normpath(os.path.join(os.path.dirname(here), module))
        if re.search(r"\.[cm]?[jt]sx?$", want):
            want = os.path.splitext(want)[0]
        if os.path.basename(want) == "index":
            want = os.path.dirname(want)
    return under(there, want)


def count(f, n):
    """(the least, the most) number of arguments that a function takes. None as the most: any number."""
    ps = f.parameters(n)
    if f.p.name == "python" and ps and text(ps[0]) in ("self", "cls"):
        ps = ps[1:]
    free = sum(bool(re.search(r"=(?!>)|\?\s*:", text(x))) for x in ps)
    return len(ps) - free, None if any("..." in text(x) or re.search(r"\b(params|vararg)\b|^\*", text(x)) for x in ps) else len(ps)


def find(p, by, f, caller, name, n):
    """[(file, function)] that `name` may mean where the node n calls it in the file f. `by`: all functions of a name."""
    *before, last = re.split(r"\.|::", name)
    got = [(h, g) for h, g in by.get(last, []) if not (p.name == "typescript" and g.node.type == "function_signature")]
    inside = home(n)
    mine = called(inside) if inside is not None else None
    if inside is None and p.name in ("cpp", "go") and caller is not None:
        mine = of_class(p, caller)

    def same_class(h, g):
        """Is g a method of a class around the call, or of one that its class says it grew from?"""
        c, around = home(g.node), inside
        if c is None:
            return bool(mine) and of_class(p, g) == mine
        while around is not None:
            if h is f and c.start_byte == around.start_byte:
                return True
            head = text(around).split("{")[0].split("\n")[0]
            if called(c) and called(c) != called(around) and re.search(rf"\b{re.escape(called(c))}\b", head):
                return True
            around = home(around)
        return bool(mine) and called(c) == mine and (p.name in ("swift", "csharp", "rust", "cpp", "ruby", "objc", "scala", "kotlin"))      # a class in parts

    known = imports(p, f.data.decode("utf-8", "replace")) if p.name in LISTED else []
    if before:
        q = p.fold(before[-1])
        if q in ("this", "self", "me"):
            got = [x for x in got if same_class(*x)] if inside is not None or mine else [x for x in got if x[0] is f and of_class(p, x[1]) is None]
        else:
            by_import = [x for x in got if of_class(p, x[1]) is None and x[0] is not f and any(names is None and p.fold(here) == q and lies_in(p, module, f.path, x[0].path) for module, names, here in known)]
            got = by_import or [x for x in got if q in outer(p, *x)]
    else:
        free = [x for x in got if of_class(p, x[1]) is None]
        if p.name in LISTED:
            own_file = [x for x in free if x[0] is f]
            if p.name == "go":                                   # a package is a folder
                free = [x for x in free if os.path.dirname(os.path.abspath(x[0].path)) == os.path.dirname(os.path.abspath(f.path))]
            else:
                free = own_file or [x for x in free if any(names and names.get(last) == last and lies_in(p, module, f.path, x[0].path) for module, names, _ in known)]
        near = [x for x in got if x not in free and of_class(p, x[1]) is not None and same_class(*x)] if p.name in OPEN else []
        if not near and p.name == "java":                        # import static shop.Rules.fare;
            said = re.findall(rf"(?m)^\s*import\s+static\s+[\w.]*?(\w+)\.(?:{re.escape(last)}|\*)\s*;", f.data.decode("utf-8", "replace"))
            near = [x for x in got if of_class(p, x[1]) in said]
        got = near or [x for x in free if x[0] is f] or free
    if len(got) > 1:                                             # overloads: by how many arguments they take, never by the types
        try:
            many = len(f.syntax.callee(n)[2])
            fits = [x for x in got if (c := count(*((x[0], x[1].node))))[0] <= many and (c[1] is None or many <= c[1])]
        except (Refused, IndexError, AttributeError):
            fits = got
        got = fits if fits else got
    return got


def outer(p, h, g):
    """The names that stand before a function of another place: its classes; for one in no class its modules, and where a name needs no import
    also its file and folder."""
    out, n = [], g.node
    while (n := n.parent) is not None:
        c = n.child_by_field_name("name") or (n.child_by_field_name("type") if "impl" in n.type else None)
        if c is not None and "function" not in n.type and "method" not in n.type:
            out.append(text(c))
    source = h.data.decode("utf-8", "replace")
    for line in source.splitlines()[g.node.start_point[0]:g.node.start_point[0] + 3]:      # `function M.fare`, `int Rules::fare`
        if m := re.search(rf"(?i)\b{re.escape(g.name)}\b", line):
            out += re.findall(r"(\w+)\s*(?:\.|::|:)\s*$", line[:m.start()])
            break
    if of_class(p, g) is None and p.name not in LISTED:
        path = os.path.abspath(h.path)
        out += [os.path.splitext(os.path.basename(path))[0], os.path.basename(os.path.dirname(path))]
        for m in re.finditer(r"(?im)^\s*(?:package|module|namespace|unit|defmodule|(?:pub\s+)?mod|package\s+body)\s+([\w.:\\]+)", source):
            out += re.split(r"[.:\\]+", m[1])
    return {p.fold(x) for x in out}
