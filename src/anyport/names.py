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
OPEN = ("java", "csharp", "cpp", "kotlin", "swift", "scala", "dart", "ruby")      # f() may be a method of the class around it


GO = set("archive bufio bytes cmp compress container context crypto database debug embed encoding errors expvar flag fmt go hash html image index io iter log maps "
         "math mime net os path plugin reflect regexp runtime slices sort strconv strings structs sync syscall testing text time unicode unique unsafe weak".split())


def home(n):
    """The class that a node stands in, or None."""
    while (n := n.parent) is not None:
        if CLASS.search(n.type) and not n.type.endswith(("body", "_list", "call", "expression", "declarations")):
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


# What loads another file, or names what it holds: the first group that is there says which.
LOADS = {
    "php": r"\b(?:require|include)(?:_once)?\b[^;\n]*?['\"]([^'\"\n]+)['\"]",
    "ruby": r"^[ \t]*(?:require|require_relative|load)\b[ (]*['\"]([^'\"\n]+)",
    "r": r"^[^#\n]*\bsource\(\s*['\"]([^'\"\n]+)",
    "shell": r"^[ \t]*(?:source|\.)[ \t]+[\"']?([^\s\"';]+)",
    "lua": r"^(?:(?!--)[^\n])*\b(?:require|dofile)\s*\(?\s*['\"]([^'\"\n]+)",
    "julia": r"^[^#\n]*\binclude\(\s*\"([^\"\n]+)\"|^[ \t]*(?:using|import)[ \t]+([\w., :\t]+)",
    "perl": r"^[ \t]*(?:use|require|do)[ \t]+['\"]?([\w:./]+)",
    "powershell": r"^[ \t]*\.[ \t]+[\"']?([^\"'\n]+)|^[ \t]*(?:Import-Module|using module)[ \t]+[\"']?([^\s\"']+)",
    "dart": r"^[ \t]*(?:import|part|part of)[ \t]+['\"]([^'\"\n]+)",
    "fortran": r"^[ \t]*use\b[ \t]*(?:,[^:\n]*)?(?:::)?[ \t]*(\w+)",
    "pascal": r"\buses\s+([^;]+);",
    "ada": r"\buse\s+(?!type\b)([^;]+);",
    **dict.fromkeys(("c", "cpp", "objc"), r"^[ \t]*#[ \t]*(?:include|import)[ \t]+\"([^\"\n]+)\""),
    **dict.fromkeys(("commonlisp", "scheme"), r"^[^;\n]*\((?:load|include|require)\s+[#']*[\":]?([^\"\s()]+)"),
    "clojure": r"^[^;\n]*(?:\(load-file\s+\"([^\"\n]+)\"|\[([\w.-]+)[^\]]*:(?:refer|as)\b|\(:use\s+\[?([\w.-]+))",
}
ONE_SPACE = ("php", "ruby", "r", "shell", "lua", "julia", "perl", "powershell", "commonlisp", "scheme")     # a file that loads both puts them in one space of names
PACKAGE = {"kotlin": r"^[ \t]*package[ \t]+([\w.]+)", "scala": r"^[ \t]*package[ \t]+([\w.]+)", "php": r"^[ \t]*namespace[ \t]+([\w\\]+)", "perl": r"^[ \t]*package[ \t]+([\w:]+)",
           "commonlisp": r"^\(in-package\s+[#:'\"]*([\w.-]+)", "clojure": r"^\(ns\s+([\w.-]+)"}


def package(p, source):
    m = re.search(PACKAGE[p.name], source, re.M)
    return m[1].lower() if m else ""


def stem(path):
    return os.path.splitext(os.path.basename(path))[0]


def loaded(p, source, path, name, holds):
    """Does this text load the file `path`, or the module that it holds?"""
    flags = re.M | (re.I if p.ignores_case or p.name in ("powershell", "commonlisp") else 0)
    fold = lambda x: x.lower().replace("-", "_")
    want = {fold(stem(path)), *map(fold, holds)}
    for m in re.finditer(LOADS[p.name], source, flags):
        for one in re.split(r"[,\s]+", next(g for g in m.groups() if g)):
            one = one.strip("\"'$ ")
            if os.path.splitext(one)[1].lower() in (*p.ext, ".h", ".hpp", ".pm", ".psm1"):
                one = os.path.splitext(one)[0]
            parts = [fold(x) for x in re.split(r"[/\\.:]+", one) if x]
            if parts and parts[-1] in want:
                return True
    return False


def visible(p, f, h, g, files):
    """May code in the file f mean the free function g of the file h by its bare name? files: [(path, text)] of the language."""
    if h is f:
        return True
    text_of = lambda data: data.decode("utf-8", "replace")
    here, there, name = text_of(f.data), text_of(h.data), g.name
    if p.name in ("kotlin", "scala"):
        a, b = package(p, here), package(p, there)
        return a == b or p.name == "scala" and a.startswith(b + ".") or bool(re.search(rf"(?mi)^[ \t]*import[ \t]+{re.escape(b)}\.(?:{re.escape(name)}|\*|_|given)[ \t]*;?[ \t]*(//.*)?$", here))
    if p.name == "rust":
        home_ = stem(h.path) if stem(h.path) != "mod" else os.path.basename(os.path.dirname(os.path.abspath(h.path)))
        for m in re.finditer(r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?use\s+([^;]+);", here):
            words = re.findall(r"\w+|\*", m[1])
            if " as " not in m[1] and (name in words or "*" in words) and words[0] in ("crate", "super", "self", home_) and (home_ in words or home_ in ("lib", "main") and words[1:2] in ([name], ["*"], []) or home_ in ("lib", "main") and len(words) > 1 and name in words and m[1].count("::") == 1):
                return True
        return False
    if p.name == "matlab" or p.name == "r" and os.path.basename(os.path.dirname(os.path.abspath(h.path))) == "R":      # a folder is looked in before all else; a package of R is one
        return os.path.dirname(os.path.abspath(h.path)) == os.path.dirname(os.path.abspath(f.path))
    if p.name == "swift":                                        # a module sees all of itself, and before what it imports
        module = lambda x: (m[1] if (m := re.search(r"/Sources/([^/]+)/", os.path.abspath(x).replace(os.sep, "/"))) else "")
        return module(f.path) == module(h.path)
    if p.name in PACKAGE and p.name != "scala" and package(p, here) == package(p, there) != "":
        return True
    if p.name not in LOADS:
        return True
    if p.name in ("c", "cpp", "objc"):
        if re.match(r"\s*(?:inline\s+)?static\b", text(g.node)):
            return stem(h.path) + os.path.splitext(h.path)[1] in here and loaded(p, here, h.path, name, ()) and h.path.endswith((".h", ".hpp"))
        if re.search(rf"(?m)^[A-Za-z_][\w \t*:<>]*\b{re.escape(name)}\s*\([^;{{}}]*\)\s*;", here) or loaded(p, here, h.path, name, ()):
            return True
        return any(re.search(rf"\b{re.escape(name)}\s*\([^;{{}}]*\)\s*;", text_of(data)) and loaded(p, here, path, name, ()) for path, data in files if path.endswith((".h", ".hpp")))
    holds = re.findall(r"(?im)^\s*(?:module|unit|package\s+body|package|\(ns|\(defpackage)\s+[#:]*([\w.:-]+)", there)
    if p.name in PACKAGE and package(p, there) and p.name not in ("clojure", "perl", "commonlisp"):
        return False                                             # it lies in a namespace that this file is not in
    if loaded(p, here, h.path, name, holds):
        return True
    return p.name in ONE_SPACE and any(loaded(p, t, h.path, name, holds) and loaded(p, t, f.path, name, ()) for path, data in files if (t := text_of(data)))


def chain(p, n):
    """A class with all that it lies in, for two classes may share a name."""
    out = []
    while n is not None:
        out.append((called(n), sum(c.type.startswith("type_param") and text(c).count(",") + 1 for c in n.children) if p.name == "csharp" else 0))
        n = home(n)
    return out


def spaces(p, n):
    out = []
    while (n := n.parent) is not None:
        if "namespace" in n.type and (c := n.child_by_field_name("name")) is not None:
            out.append(text(c))
    return out


def find(p, by, f, caller, name, n, files=(), shapes=None):
    """[(file, function)] that `name` may mean where the node n calls it in the file f. `by`: all functions of a name. `shapes`: the classes."""
    *before, last = re.split(r"\.|::", name)
    got = [(h, g) for h, g in by.get(last, []) if not (p.name == "typescript" and g.node.type == "function_signature")]
    inside = home(n)
    mine = called(inside) if inside is not None else None
    if inside is None and p.name in ("cpp", "go") and caller is not None:
        mine = of_class(p, caller)

    above = shapes.above(mine) if shapes and mine else set()
    lost = shapes.unknown(mine) if shapes and mine else None
    if (inside is not None or p.name == "php") and (not before or p.fold(before[-1]) in ("this", "self", "me")):
        up = n
        while (up := up.parent) is not None and (inside is None or up.id != inside.id):
            if up.type in ("object_creation_expression", "object_literal", "anonymous_class", "instance_expression") and any("body" in c.type or c.type == "declaration_list" for c in up.children):
                raise Refused(n, f"{name}() is called in a class without a name, and may be a method that it got")

    def same_class(h, g):
        """Is g a method of a class around the call, or of one that its class grew from, however far up?"""
        c, around = home(g.node), inside
        if c is None:
            return bool(mine) and of_class(p, g) in {mine, *above}
        while around is not None:
            if h is f and c.start_byte == around.start_byte:
                return True
            if called(c) and called(c) != called(around) and shapes and called(c) in shapes.above(called(around)):
                return True
            around = home(around)
        if not mine or p.name not in ("swift", "csharp", "rust", "cpp", "ruby", "objc", "scala", "kotlin"):
            return False
        if inside is None:
            return called(c) in {mine, *above}
        return called(c) == mine and chain(p, c) == chain(p, inside) and spaces(p, c) == spaces(p, inside)      # a class in parts

    known = imports(p, f.data.decode("utf-8", "replace")) if p.name in LISTED else []
    if before:
        q = p.fold(before[-1])
        if q in ("this", "self", "me"):
            got = [x for x in got if same_class(*x)] if inside is not None or mine else [x for x in got if x[0] is f and of_class(p, x[1]) is None]
        else:
            by_import = [x for x in got if of_class(p, x[1]) is None and x[0] is not f and any(names is None and p.fold(here) == q and lies_in(p, module, f.path, x[0].path) for module, names, here in known)]
            colons = "::" in text(n).split("(")[0]
            got = by_import or [x for x in got if q in outer(p, *x) and (of_class(p, x[1]) is not None or p.name in LISTED or p.name == "rust" and colons or qualified(p, before, f, *x, files))]
    else:
        free = [x for x in got if of_class(p, x[1]) is None]
        if p.name in LISTED:
            own_file = [x for x in free if x[0] is f]
            if p.name == "go":                                   # a package is a folder
                free = [x for x in free if os.path.dirname(os.path.abspath(x[0].path)) == os.path.dirname(os.path.abspath(f.path))]
            else:
                if p.name == "python" and (many := bound_to(f, caller, last)) != 1:
                    raise Refused(n, f"{name} is given a meaning {many} times in this file" if many else f"nothing gives {name} a meaning where this function can see it")
                free = own_file or [x for x in free if any(names and names.get(last) == last and lies_in(p, module, f.path, x[0].path) for module, names, _ in known)]
        else:
            free = [x for x in free if visible(p, f, *x, files)]
        near = [x for x in got if x not in free and of_class(p, x[1]) is not None and same_class(*x)] if p.name in OPEN else []
        if not near and p.name == "java":                        # import static shop.Rules.fare;
            said = re.findall(rf"(?m)^\s*import\s+static\s+[\w.]*?(\w+)\.(?:{re.escape(last)}|\*)\s*;", f.data.decode("utf-8", "replace"))
            near = [x for x in got if of_class(p, x[1]) in said]
        if not near and free and p.name in OPEN and mine and (lost or p.name == "kotlin" and inside is None):
            raise Refused(n, f"{name}() may be a method that {mine} got from {lost or mine}, which is not in the files that were given")
        if p.name == "julia" and any(re.search(rf"(?m)^[ \t]*(?:\w+\.)?{re.escape(last)}(?:\([^\n]*\)\s*(?:::\w+\s*)?=(?!=)|\s*=(?!=))", d.decode("utf-8", "replace")) for _, d in files):
            raise Refused(n, f"{name} is given another meaning as well: Julia chooses by the types of the arguments")
        if p.name == "kotlin" and caller is not None and re.search(r"\bfun\s+(?:<[^>]*>\s*)?[\w<>?]+\.\w+\s*\(", text(caller.node).split("{")[0].split("=")[0] + "("):
            raise Refused(n, f"{name}() may be a method of the object that this function extends")
        got = near or [x for x in free if x[0] is f] or free
        if not near and got and inside is not None and shapes and p.name in OPEN and (why := shapes.member(last)):
            raise Refused(n, f"{name}(): {why}")
        if got and p.name in ("kotlin", "scala", "php", "rust", "dart", "swift") and of_class(p, got[0][1]) is None \
                and re.search(rf"(?m)^[ \t]*(?:import|use)\b[^\n]*(?:\bas\s+|=>\s*){re.escape(last)}\b", f.data.decode("utf-8", "replace")):
            raise Refused(n, f"{name} is the name of something else that is imported here")
    if len(got) > 1:                                             # overloads: by how many arguments they take, never by the types
        try:
            many = len(f.syntax.callee(n)[2])
            fits = [x for x in got if (c := count(*((x[0], x[1].node))))[0] <= many and (c[1] is None or many <= c[1])]
        except (Refused, IndexError, AttributeError):
            fits = got
        got = fits if fits else got
    return got


def bound_to(f, caller, name):
    """How many times a module of Python says what a name is, as the function `caller` sees it: an import inside it comes first."""
    def count_in(root):
        n, todo = 0, list(root.children)
        while todo:
            c = todo.pop()
            if c.type in ("function_definition", "class_definition"):
                n += text(c.child_by_field_name("name")) == name
            elif c.type in ("import_from_statement", "import_statement"):
                for x in c.children_by_field_name("name"):
                    n += text(x.child_by_field_name("alias") or x) == name
                n += any(x.type == "wildcard_import" for x in c.children) and c.start_byte > here
            elif c.type == "lambda":
                continue
            else:
                if c.type in ("assignment", "augmented_assignment", "named_expression", "for_statement", "as_pattern", "delete_statement", "with_item", "pattern_list", "case_pattern", "global_statement"):
                    left = c.child_by_field_name("left") or c.child_by_field_name("name") or c
                    n += sum(x.type == "identifier" and text(x) == name and not (x.parent.type in ("attribute", "call", "keyword_argument") or c.child_by_field_name("right") is not None and x.start_byte >= c.child_by_field_name("right").start_byte)
                             for x in walk(left) if not x.children)
                todo += c.children
        return n
    here = min((g.node.start_byte for g in f.functions if g.name == name and of_class(f.p, g) is None), default=1 << 60)
    own = count_in(caller.node.child_by_field_name("body")) if caller is not None and caller.node.child_by_field_name("body") is not None else 0
    if own:
        return own
    return count_in(f.tree) + sum(bool(re.search(rf"\b{re.escape(name)}\b", m[1])) for m in re.finditer(r"\bglobal\s+([^\n]+)", f.data.decode("utf-8", "replace")))


def qualified(p, before, f, h, g, files):
    """`fares.fare()` for a free function: in Kotlin and Scala by its whole package, in the others as a file or module that is loaded here."""
    if h is f:
        return True
    if p.name in ("kotlin", "scala"):
        return ".".join(before).lower() == package(p, h.data.decode("utf-8", "replace"))
    if p.name in LOADS:
        return visible(p, f, h, g, files)
    return p.name != "rust"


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
