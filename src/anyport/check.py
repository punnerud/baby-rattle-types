"""Files of any language of profiles.py -> what is wrong in them, by the rule of cover (shared/cover.py).

A function with a `baby:` line is covered as a whole: what it does, and what it calls. The words, the same in every language, each on
a comment line of its own above a function:

    baby: (total: int, off: Percent) -> int     its type
    baby:trust REASON                           nothing in it is checked; it still has its type
    baby:type Percent = 0 <= self <= 100        a type for this file; `rattle.types` holds those of the whole project
"""
import os
import re
from pathlib import Path

from shared import cover, refine
from shared import tree as T
from shared.check import BUDGET, CAP, KEEP, WORK
from shared.tree import Language, Sig

from . import blood, cobol, decimals, declared, lower, cases, maps, names, own, rebound, shapes
from . import sqlw
from .profiles import ALL, BY, DIALECTS, FUNCTIONS
from .syntax import Refused, Syntax, place, short, text, walk

PACK = "tree-sitter-language-pack==0.13.0"
NAME = r"[A-Za-z_][A-Za-z_0-9]*[?!]?"


LISTS = ("program", "statements", "statement_list", "source_file", "module", "block", "compound_statement", "declaration_list", "class_body", "template_body", "non_empty_declarative_part")


class NeedsParser(Exception):
    pass


def parser(grammar):
    try:
        import tree_sitter_language_pack
    except ImportError:
        raise NeedsParser(f"the parsers are not installed: pip install tree-sitter '{PACK}'") from None
    return tree_sitter_language_pack.get_parser(grammar)


def language_of(path, data=b""):
    """The profile for a file, or None. `.m` is Objective-C or MATLAB, and the text says which."""
    ext = os.path.splitext(path)[1].lower()
    got = [p for p in ALL if ext in p.ext]
    if len(got) > 1:
        return BY["objc"] if re.search(rb"^\s*(#import|#include|@interface|@implementation|//|/\*)", data, re.M) else BY["matlab"]
    if got and got[0].name == "sql":
        d = sqlw.dialect(data)
        return got[0] if d == "sql" else BY[d]
    return got[0] if got else None


def rules(p):
    errors = {"divisor": "a division by 0", "shift": "a shift by a count that is not allowed", "index": "an index that is not there",
              "overflow": "a number that the language cannot hold"}
    return Language(name=p.name, version="1", ints="wrap", index=p.index, text_mod="error", bool_is_int=False, division="trunc", errors=errors,
                    methods={("list", "append"): Sig("none", change=("by", 1), keeps=True)}, only={})


# ---------------------------------------------------------------- rattle.types

def read_types(source, where, types, known=None):
    """`type Percent = 0 <= self <= 100` and `strict src/**` -> the problems; `types` gets {name: conditions, or why it is not understood}."""
    out, strict = [], []
    for i, line in enumerate(source.splitlines(), 1):
        s = line.split("#", 1)[0].strip()
        if not s:
            continue
        if m := re.fullmatch(r"strict\s+(\S+)", s):
            strict.append(m[1])
        elif m := re.fullmatch(r"type\s+([A-Za-z_]\w*)\s*=\s*(.+)", s):
            out += one_type(m[1], m[2], (where, i, 1), types)
        else:
            out.append((where, i, 1, f"`{s[:60]}` is not understood: type NAME = CONDITION, or strict PATTERN"))
    return out, strict


def one_type(name, condition, at, types):
    if name in ("int", "bool", "text", "none", "list", "any") or name in lower.WIDTHS:
        return [(*at, f"{name} is a type already")]
    if name in types and types[name] != condition:
        return [(*at, f"the type {name} is declared twice")]
    try:
        types[name] = decimals.parse(condition) or refine.parse(condition, lambda n: types.get(n) if type(types.get(n)) is int else None)
    except refine.NotUnderstood as e:
        types[name] = f"the condition of {name} is not understood: {e}"
        return [(*at, types[name])]
    return []


class Project:
    """The nearest rattle.types above each file."""

    def __init__(self):
        self.seen, self.problems = {}, []

    def of(self, path):
        folder = os.path.dirname(os.path.abspath(path))
        while True:
            p = os.path.join(folder, "rattle.types")
            if os.path.isfile(p) or os.path.dirname(folder) == folder:
                break
            folder = os.path.dirname(folder)
        if p not in self.seen:
            types, strict = {}, []
            if os.path.isfile(p):
                with open(p, encoding="utf-8") as f:
                    bad, strict = read_types(f.read(), os.path.relpath(p) if not os.path.relpath(p).startswith("..") else p, types)
                self.problems += bad
            self.seen[p] = types, strict, folder
        types, strict, folder = self.seen[p]
        name = os.path.relpath(os.path.abspath(path), folder).replace(os.sep, "/")
        return types, any(matches(name, s) for s in strict), name


def matches(name, pattern):
    """`src/**` is everything below src, `*.py` a file of that name in any folder, `src/a.py` that file."""
    r = re.escape(pattern).replace(r"\*\*/", "(?:.*/)?").replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
    return bool(re.fullmatch(r if "/" in pattern else f"(?:.*/)?{r}", name))


# ---------------------------------------------------------------- the functions of a file

class Function:
    def __init__(self, node, name, line):
        self.node, self.name, self.line = node, name, line
        self.sig, self.why, self.trust, self.said, self.weak = None, "", "", 0, False


def leaves(n):
    return [c for c in walk(n) if not c.children]


class File:
    def __init__(self, p, path, data, types, others=()):
        self.others = others                                   # the text of the other files: a type may be declared there
        self.p, self.path, self.types, self.bad, self.data = p, path, dict(types), [], data
        self.syntax = Syntax(p)
        self.functions = []
        if p.name in DIALECTS:                                 # its words are read by sqlw.py
            self.tree = sqlw.root(data, p.name)
            for u in sqlw.find(p.name, data):
                f = Function(u.node, u.name, u.line)
                f.unit = u
                self.functions.append(f)
        elif (mine := own.module(p.name)) is not None:
            self.tree = mine.root(data, p)
            self.functions = [Function(*x) for x in mine.find(self.tree, data, p)]
        else:
            self.tree = parser(p.grammar).parse(data).root_node
            self.find(self.tree)
        self.comments()

    def find(self, n):
        named = n.is_named and (n.type in FUNCTIONS or n.type == "Decl" and any(c.type == "FnProto" for c in n.children) and any(c.type == "Block" for c in n.children)) and not (n.type == "function" and not n.children) \
            and not (n.type == "function_statement" and n.parent.type == "function")
        if named:
            name = self.name_of(n)
            if name:
                line = self.top(n).start_point[0] + 1
                if self.p.name == "cobol":                     # its node may begin with the comments above it
                    line += next((i for i, l in enumerate(text(n).split("\n")) if re.search(r"(?i)\b(identification|id)\s+division", l) and l[6:7] != "*"), 0)
                self.functions.append(Function(n, name, line))
        for c in n.children:
            self.find(c)

    def top(self, n):
        """The node that a comment stands above: with its decorators, `export`, or `name <-`."""
        while n.parent is not None and n.parent.parent is not None and n.parent.type not in LISTS and (n.parent.start_point[0] == n.start_point[0] or n.parent.type == "decorated_definition"):
            n = n.parent
        return n

    def name_of(self, n):
        if self.p.name in ("julia", "zig", "ada", "cobol"):
            kind = {"julia": "signature", "zig": "FnProto", "ada": "function_specification", "cobol": "program_name"}[self.p.name]
            c = next((c for c in walk(n) if c.type == kind), None)
            if c is None:
                return None
            if self.p.name == "zig":
                c = c.child_by_field_name("function")
            if self.p.name == "ada":
                c = c.child_by_field_name("name")
            name = re.split(r"[({:]", text(c))[0].strip().strip("\"'")
            return self.p.fold(name.replace("-", "_") if self.p.name == "cobol" else name.split(".")[-1])
        for f in ("name", "declarator", "header") if self.p.name != "r" else ():
            c = n.child_by_field_name(f)
            while c is not None:
                d = next((x for x in (c.child_by_field_name(g) for g in ("declarator", "name")) if x is not None), None)
                if d is None:
                    break
                c = d
            if c is not None:
                return self.p.fold(re.split(r"::|[.:]", text(c))[-1])
        if n.type in ("arrow_function", "function_expression", "function_definition") and n.parent is not None:
            k = self.syntax.kids(n.parent)
            if len(k) >= 2 and k[-1] == n:
                return self.syntax.name(k[0])
        for c in n.children:
            if c.type in ("function_statement", "subroutine_statement", "function_name", "object_reference", "simple_identifier", "function_signature", "word"):
                return self.p.fold(text(c.child_by_field_name("name") or c))
        return None

    def comments(self):
        above = {}
        for c in walk(self.tree):
            if "comment" in c.type and not c.children or c.type in ("comment", "line_comment"):
                t = text(c)
                for i, line in enumerate(t.splitlines()):
                    if m := re.match(r"(?i)\W*(?:baby|rattle)\s*:\s*(.*?)\s*(?:\*/|-->)?\s*$", line):
                        above[c.start_point[0] + 1 + i] = m[1], c.start_point[1] + 1
        source = [l.decode("utf-8", "replace") for l in self.data.splitlines()]      # the root node may begin below blank lines
        for i, line in enumerate(source, 1) if self.p.name == "cobol" else ():      # the parser does not give the words of a comment
            if m := re.match(r"(?i)(?:.{6}\*|.{6}.*?\*>)\s*(?:baby|rattle)\s*:\s*(.*?)\s*$", line):
                above[i] = m[1], 8
        first = {}
        for f in self.functions:
            first.setdefault(f.line, f)
        for at, (words, col) in sorted(above.items()):
            place_ = self.path, at, col
            if words.startswith("dialect "):                   # says which SQL the file is, and not what a function may
                continue
            if m := re.fullmatch(r"type\s+([A-Za-z_]\w*)\s*=\s*(.+)", words):
                self.bad += one_type(m[1], m[2], place_, self.types)
                continue
            if self.p.name in ("go", "python", "java", "kotlin") and re.fullmatch(r"safe|type\b.*", words):
                continue                                       # said to the older reader of this language (cli/app)
            line = at + 1
            while line <= len(source) and line not in first and (line in above or self.quiet(source[line - 1])):
                line += 1
            f = first.get(line)
            if f is None:
                self.bad.append((*place_, f"`baby:{words[:40]}` does not stand above a function"))
            elif m := re.fullmatch(r"trust\s+(\S.*)", words):
                f.trust = m[1]
            elif words == "weak":
                f.weak = True
            elif words.startswith("("):
                if f.said:
                    self.bad.append((*place_, f"{f.name} has two baby lines"))
                f.said, f.text = at, words
            else:
                self.bad.append((*place_, f"`baby:{words[:40]}` is not understood: baby: (name: type, ...) -> type, baby:trust REASON, baby:weak or baby:type NAME = CONDITION"))
        for f in self.functions:
            if f.said:
                self.sign(f)
            elif (f.trust or f.weak) and self.p.name not in ("go", "python", "java", "kotlin"):
                self.bad.append((self.path, f.line, 1, f"{f.name} is marked baby:{'trust' if f.trust else 'weak'} and has no baby line, so it promises nothing"))

    def quiet(self, line):
        s = line.strip()
        return not s or s.startswith((self.p.comment, "/*", "*", "@", "#[", "[[", "template", "--", "'")) and not re.match(r"@(interface|implementation)", s)

    def sign(self, f):
        try:
            f.sig = lower.Signature(f.text, self.types, self.p.int)
        except lower.BadLine as e:
            f.why = str(e)
            self.bad.append((self.path, f.said, 1, f.why))
            return
        try:
            self.header(f)
            f.sig.flatten(self.p.fold if self.p.ignores_case else str)
            f.sig.trusted = bool(f.trust or f.weak)
        except lower.BadLine as e:
            f.why = str(e)
            self.bad.append((self.path, f.said, 1, f.why))
        except Refused as e:
            f.why = e.why
            self.bad.append((self.path, max(e.at[0], 1), 1, f"{f.name}: {e.why}"))

    def header(self, f):
        """The parameters of the function against its line, their widths, and where its body and its result are."""
        n, s, p = f.node, self.syntax, self.p
        if p.name == "cobol":
            return cobol.header(f)
        if (mine := own.module(p.name)) is not None:
            f.body = f.result = None
            return mine.header(f, p, self)
        if p.name in DIALECTS:
            f.body, f.result = f.node, None
            return sqlw.header(p.name, f, f.sig, lower.whole)
        node = n
        if n.type == "function_signature":                     # Dart: the body stands beside it
            f.body = (n.parent if n.parent.type == "method_signature" else n).next_named_sibling      # in a class it is wrapped once more
            if f.body is not None and f.body.type != "function_body":
                f.body = None
            node = n
        else:
            f.body = n.child_by_field_name("body") or next((c for c in n.children if c.type in ("block", "function_body", "script_block", "body_statement", "compound_statement", "Block")), n if p.name in ("fortran", "ada") else None)
        f.result, names = None, [q for q, _ in f.sig.params]
        if p.name == "shell":
            first = next((c for c in walk(f.body) if c.type == "declaration_command"), None)
            got = {}
            for c in s.named(first) if first is not None else []:
                if m := re.fullmatch(r'(\w+)=(?:"?\$\{?(\d)\}?"?|\("\$\{@:(\d)\}"\))', text(c)):
                    got[int(m[2] or m[3])] = m[1]
            rest = [int(m[1]) for c in s.named(first) if (m := re.search(r"@:(\d)", text(c)))] if first is not None else []
            if rest and rest != [len(names)]:
                raise Refused(n, "the list has to be the last parameter, and the only list")
            if [got.get(i + 1) for i in range(len(names))] != names:
                raise Refused(n, f"its first line must be: local {' '.join(f'{q}=${i}' for i, q in enumerate(names, 1))}")
            return
        if p.name == "perl":
            m = re.search(r"my\s*\(([^)]*)\)\s*=\s*@_\s*;", text(n))
            if names and (not m or [x.strip().lstrip("$") for x in m[1].split(",")] != names):
                raise Refused(n, f"its first line must be: my ({', '.join('$' + q for q in names)}) = @_;")
            return
        params = self.parameters(n)
        method = False
        if p.name in ("python", "rust") and params and re.fullmatch(r"self|cls|&\s*(mut\s+)?self", text(params[0])):
            method, params = text(params[0]) != "cls", params[1:]      # the object itself is not among the types
        skip = 0
        if len(params) + 1 == len(names) and f.sig.params[0][1][0] == "record" and self.receiver(n, names[0], method):
            f.sig.receiver, names, skip = names[0], names[1:], 1   # `self: {seats: Seats}`: the fields that a method reads
        if len(params) != len(names):
            raise Refused(n, f"its line has {len(names)} parameters and the function has {len(params)}")
        for (q, t), x in zip(f.sig.params[skip:], params):
            words = [text(c) for c in leaves(x) if re.fullmatch(r"[$@]?[A-Za-z_]\w*", text(c))]
            if p.fold(q) not in [p.fold(w.lstrip("$@")) for w in words]:
                raise Refused(x, f"the parameter {short(x)} is called {q} in its line")
        if p.ignores_case:
            f.sig.params = [(p.fold(q), t) for q, t in f.sig.params]
            f.sig.sizes = {p.fold(k): p.fold(v) if type(v) is str else v for k, v in f.sig.sizes.items()}
        for (q, t), x in zip(list(f.sig.params)[skip:], params):
            told = text(x)
            self.handed(f, q, t, x, told)
            if p.name == "fortran":
                told = next((text(c) for c in walk(n) if c.type == "variable_declaration" and re.search(rf"\b{q}\b", text(c).split("::")[-1], re.I)), "")
                if t[0] == "list" and re.search(rf"\b{q}\s*\([^)]*(?:\w\s*:|:\s*\w)", told, re.I):
                    raise Refused(x, f"{q} says itself where it begins or ends: write {q}(:)")
                if f.sig.sizes.get(q) is None and lower.whole(t) is False and t[0] == "list" and re.search(rf"\b{q}\s*\(\s*\w+\s*\)", told, re.I):
                    raise Refused(x, f"{q} has a size in its declaration: write [int; n] in its line")
            if t[0] == "record":
                if p.name == "fortran" and not re.search(r"(?i)\bintent\s*\(\s*in\s*\)", told.split("::")[0]):
                    raise Refused(x, f"{q} may be changed for the caller too: declare it with intent(in)")
                self.fields(f, q, t, declared.words_of(told), x)
            inner = t[1] if t[0] in ("opt", "list") else t[2] if t[0] == "map" else t
            if p.name == "fortran" and lower.whole(inner):
                k = declared.kind(p, re.split(r",|::", re.sub(r"(?i)\binteger\s*,", "integer ::", told))[0].strip())
                if k is None or k[0] != "int":
                    raise Refused(x, f"the type of the parameter {short(x)} is no whole number that is known here")
            if p.name == "java" and t[0] == "opt" and lower.whole(inner):
                told = re.sub(r"\bInteger\b", "int", re.sub(r"\bLong\b", "long", told))      # lower.py knows that it is an object
            if t[0] == "map":                                  # the type of the values stands behind the one of the keys
                if p.name not in maps.NAMES:
                    raise Refused(x, f"maps are not read in {p.title}")
                m = re.search(r"(?:[,\]]|(?<!:):(?!:)[^:]*:|=>)\s*([\w.]+)[^,\]]*$", told)
                told = m[1] if m else told
                if p.name in ("java", "scala", "kotlin"):
                    told = {"Integer": "int", "Long": "long"}.get(told, told)
            if p.name == "ada" and t[0] == "list":             # the type of an array has a name of its own
                kind = text(x).split(":")[-1].split()[-1]
                m = re.search(rf"(?i)\btype\s+{re.escape(kind)}\s+is\s+array\s*\(\s*positive\s+range\s*<>\s*\)\s*of\s+(\w+)\s*;", self.data.decode("utf-8", "replace"))
                if not m:
                    raise Refused(x, f"{kind} has to be declared in this file: type {kind} is array (Positive range <>) of Integer;")
                told = m[1]
            if p.name == "julia" and "Abstract" in told:
                raise Refused(x, f"{short(x)}: an AbstractVector may start anywhere: write Vector{{Int}}")
            if inner[0] == "dec":
                self.exact(x, told, q)
                continue
            w = p.width([x_ for x_ in re.findall(r"[A-Za-z_]\w*", told) if p.fold(x_) != q])
            if p.native and lower.whole(inner):
                if w is None:
                    if p.name not in ("php", "powershell") or inner == t:
                        raise Refused(x, f"the type of the parameter {short(x)} is no whole number that is known here")
                else:
                    f.sig.native(q, w)
        if f.sig.receiver:
            home = n
            while home is not None and (home.type.endswith("body") or not re.search(r"class|struct|object_declaration|impl_item|enum|extension|record_declaration", home.type)):
                if home.type in ("object_creation_expression", "object_literal", "anonymous_object_creation_expression"):
                    raise Refused(n, "a method of a class without a name: what `this` holds is said by the type that it extends")
                home = home.parent
            r = f.sig.receiver
            said = declared.words_of(text(home).split("{")[0].split("(")[0]) if home is not None else declared.words_of(text(n).split("{")[0])
            self.fields(f, r, dict(f.sig.params)[r], said, n, home)
        self.result_type(f, n)

    def fields(self, f, q, t, names, x, home=None):
        """The fields of a record against the type that declares them."""
        p = self.p
        if not p.native or p.name in ("php", "powershell", "julia", "shell"):
            return
        bodies = [text(home)] if home is not None and "impl" not in home.type else []
        names = {p.fold(w) for w in names} - {p.fold(q)}
        for data in {self.data, *self.others}:
            for w in names:
                bodies += declared.bodies_in(p, data, w)
        out = []
        for name, ft in t[1]:
            mine = declared.field_kind(p, bodies[:1], p.fold(name)) if home is not None and bodies and p.name in ("java", "csharp") else set()
            for w in names if len(mine) != 1 else ():          # the class around a method says itself what it holds, whatever others are called the same
                some = [bool(declared.field_kind(p, [b], p.fold(name))) for data in dict.fromkeys((self.data, *self.others)) for b in declared.bodies_in(p, data, w)]
                if any(some) and not all(some):
                    raise Refused(x, f"there is more than one type called {w}, and not all of them have a field {name}")
            got = mine if len(mine) == 1 else declared.field_kind(p, bodies, p.fold(name))
            if len(got) != 1:
                raise Refused(x, f"the type of the field {q}.{name} is not found in the files that were given" if not got else f"the field {q}.{name} is declared with more than one type")
            k = got.pop()
            if ft[0] == "dec":
                declared.exact(p, f"the field {q}.{name}", k, x)
            if lower.whole(ft):
                if k is None or k[0] != "int":
                    raise Refused(x, f"the field {q}.{name} is declared as {k[1] if k and k[0] == 'odd' else 'a type'}, which is no whole number that is known here")
                ft = ("must", *ft[1:3], *k[1:]) if ft[0] == "must" else k if ft[0] == "int" else ft
            out.append((name, ft))
        f.sig.params = [(a, ("record", tuple(out)) if a == q else b) for a, b in f.sig.params]

    def handed(self, f, q, t, x, told):
        """A parameter that is the caller's own variable, and what a parameter is when nobody gives it."""
        p = self.p
        head, mark, given = re.sub(r"=>|[<>=!]=", "  ", told).partition("=")
        if p.name == "php" and "&" in head or p.name == "csharp" and re.search(r"\b(ref|out|in)\b", head) or p.name == "vb" and re.search(r"(?i)\bbyref\b", head) or p.name == "ada" and re.search(r"(?i)\bout\b", head) \
                or p.name == "pascal" and re.match(r"(?i)\s*(var|out)\b", getattr(x, "said", head)):
            raise Refused(x, f"{q} is a variable of the caller, and may be changed under its other name: hand it over as a value")
        if p.name == "cpp" and "&" in head and t[0] not in ("list", "map", "record"):
            if t[0] != "text" or not re.search(r"\bconst\b", head):
                raise Refused(x, f"{q} is a variable of the caller, and may be changed under its other name: hand it over as a value")
            f.lent = q
        if mark:
            if re.search(r"[(/%\[*]|\bnew\b", re.sub(r"\"[^\"]*\"|'[^']*'|\(\)|\[\]", "", given)):
                raise Refused(x, f"{q} is computed when nobody gives it: only a plain value is read there")
            if t[0] == "must" and re.fullmatch(r"\s*-?\d+\s*", given) and not refine.holds(t[2], int(given)):
                raise Refused(x, f"{q} is {given.strip()} when nobody gives it, and that does not fit its line")

    def exact(self, x, told, q=None):
        """A decimal in the line has to be the language's exact one in its own declaration."""
        want = decimals.TYPE.get(self.p.name)
        if want is None:
            raise Refused(x, f"exact decimals are not read in {self.p.title}: count in the smallest unit, such as cents")
        if self.p.name not in ("python", "ruby") and want not in [w for w in declared.words_of(told) if w != q]:
            raise Refused(x, f"{q or 'the result'} has decimals in the line, so its type has to be {want}")

    def receiver(self, n, name, method):
        """Is `name` the object that the method `n` is called on?"""
        p = self.p
        if p.name in ("python", "rust"):
            return method and name == "self"
        if p.name == "go":
            r = n.child_by_field_name("receiver")
            return r is not None and name in [text(c) for c in leaves(r)][:2]
        if name != ("self" if p.name == "swift" else "this") or re.search(r"\bstatic\b", text(n).split("(")[0]):
            return False
        if p.name == "cpp" and "::" in text(n).split("(")[0]:
            return True
        while (n := n.parent) is not None:
            if re.search(r"class|struct|object_declaration|impl_item|enum|extension", n.type):
                return True
        return False

    def parameters(self, n):
        for f in ("parameters",):
            c = n.child_by_field_name(f)
            if c is not None:
                break
        else:
            c = next((c for c in walk(n) if c is not n and re.search(r"param|arguments|declArgs|formal_part|argument_list|ParamDeclList", c.type) and c.type != "parameter" and c.start_byte < (n.child_by_field_name("body") or n).start_byte + 10 ** 9), None)
            if c is None and not any(x.type == "parameter" for x in n.children):
                return []
        k = [x for x in (c.children if c is not None else n.children) if x.is_named and "comment" not in x.type]
        if n.type == "function_declaration" and self.p.name == "swift":
            k = [x for x in n.children if x.type == "parameter"]
        while len(k) == 1 and k[0].type in ("parameter_list", "formal_parameters", "parameters"):
            k = [x for x in k[0].children if x.is_named]
        out = []
        for x in k:
            names = [y for y in x.children if y.type == "identifier"]
            if self.p.name == "ada":
                names = [y for y in names if not re.search(r":", self.data[x.start_byte:y.start_byte].decode("utf-8", "replace"))]
            if self.p.name in ("go", "pascal", "ada") and len(names) > 1 and all(y.type in ("identifier", ",") for y in x.children[:2]):
                out += [One(x, y) for y in names]              # a, b int
            elif x.type not in ("open", "close", "comma"):
                out.append(x)
        return out

    def result_type(self, f, n):
        """The width of the result, and the variable that holds it where the language has one."""
        p = self.p
        r = f.sig.result
        if p.name == "matlab":
            o = next((c for c in n.children if c.type == "function_output"), None)
            f.result = text(o).split("=")[0].strip() if o is not None else None
        if p.name == "fortran":
            m = re.search(r"result\s*\(\s*(\w+)\s*\)", text(n).splitlines()[0], re.I)
            f.result = m[1].lower() if m else f.name
        if p.name == "pascal":
            f.result = "result"
        inner = r[1] if r[0] in ("opt", "list") else r
        if inner[0] == "dec":
            body = f.body.start_byte if f.body is not None else n.end_byte
            head = n.text[:max(0, body - n.start_byte)].decode("utf-8", "replace")
            if p.name == "powershell":                         # what it writes out has the type of the value
                return
            return self.exact(n, head[head.rfind(")"):] if p.name in ("kotlin", "scala") else head[head.lower().rfind("returns"):] if p.name == "sql" else head.split("(")[0])
        if not p.native or not lower.whole(inner) or p.name == "shell":
            return
        body = f.body.start_byte if f.body is not None else n.end_byte
        if p.name == "fortran":
            head = "\n".join(x for x in text(n).splitlines() if re.search(rf"\b{f.result}\b", x, re.I) and ("::" in x or "function" in x.lower()))
            cut = b""
        else:
            cut = n.text[:max(0, body - n.start_byte)]
            for a, b in sorted({(x.start_byte - n.start_byte, x.end_byte - n.start_byte) for x in self.parameters(n)}, reverse=True):
                if a >= 0:
                    cut = cut[:a] + b" " + cut[b:]
        if p.name == "ada":
            head, cut = text(next(c for c in walk(n) if c.type == "result_profile")), b""
        head = head if p.name in ("fortran", "ada") else cut.decode("utf-8", "replace")
        if p.name != "fortran":                                # a function called `half` has no result of the type half
            head = re.sub(rf"(?i)\b{re.escape(f.name.split('.')[-1])}\b(?=\s*\()", " ", head)
        w = p.width(re.findall(r"[A-Za-z_]\w*", head))
        if p.name == "fortran" and re.search(r"(?i)integer\s*(\(\s*(kind\s*=\s*)?(?!4\s*\))|\*\s*(?!4\b))", head):
            w = None
        if w is None:
            if p.name in ("php", "powershell", "scala", "julia") and not {w.lower() for w in declared.words_of(head)} & declared.FLOATS - {f.name.lower()}:
                return
            raise Refused(n, "the type of its result is no whole number that is known here")
        put = lambda x: ("must", *x[1:3], *w[1:]) if x[0] == "must" else w if x[0] == "int" else (x[0], put(x[1])) if x[0] in ("opt", "list") else x
        f.sig.result = put(r)


class One:
    """One of the names in `a, b int`, with the words of the whole."""

    def __init__(self, whole, name):
        colon = next((c.start_byte for c in whole.children if c.type == ":"), whole.end_byte)
        self.children, self.start_point, self.end_point = [name, *[c for c in whole.children if c.type not in ("identifier", ",") or c.type == "identifier" and c.start_byte > colon]], name.start_point, name.end_point
        self.start_byte, self.end_byte = whole.start_byte, whole.end_byte
        self.said = text(whole)
        self.text = name.text + b" " + b" ".join(c.text for c in self.children[1:])


# ---------------------------------------------------------------- the check

WORDS = lambda p: cover.Words(trust=f"{p.comment} baby:trust REASON", safe="baby line", stop="fail", column=1, risk={
    "overflow": {54: "the number may be too large to be exact"}.get(p.int[1], "the number may leave its range"), "panic": "this error may be reached",
    "index": "the index may be out of range"})


COUSINS = {}                                                   # languages whose classes and macros reach into each other
for some in (("java", "kotlin", "scala"), ("javascript", "typescript"), ("c", "cpp", "objc")):
    COUSINS.update({x: tuple(y for y in some if y != x) for x in some})


class Checked:
    """The files of one language, and what is wrong in them."""

    def __init__(self, p, files, project, findings, near=()):
        self.p, self.out, self.warnings, self.files, self.findings = p, [], [], [], findings
        self.below = {}                                        # {function: what it calls, or None if it may change a field}
        self.strict, quiet = {}, []                            # quiet: files that say nothing of types, but may call a function that does
        for path, data in files:
            types, strict, _ = project.of(path)
            if not re.search(rb"baby|rattle", data, re.I) and not strict:           # parsed only if it may call a function that has a line
                quiet.append((path, data, types))
                continue
            f = File(p, path, data, types, [d for _, d in files])
            if self.speaks(f) or strict:
                self.files.append(f)
                self.strict[path] = strict
                self.out += f.bad
            else:
                quiet.append((path, data, types))
        self.by = {}
        for f in self.files:
            for g in f.functions:
                self.by.setdefault(g.name, []).append((f, g))
        typed = [g.name.encode() for f in self.files for g in f.functions if g.sig and not g.why]
        self.texts = files
        fold = lambda data: data.lower().replace(b"-", b"_") if p.name == "cobol" or own.module(p.name) and p.name != "blood" else data.lower() if p.ignores_case else data
        self.quiet = [File(p, path, data, types) for path, data, types in quiet if any(n in fold(data) for n in typed)]
        for f in self.quiet:                                   # one of the same name without a line is another one all the same
            for g in f.functions:
                self.by.setdefault(g.name, []).append((f, g))
        self.shapes = shapes.Shapes(p, [*self.files, *self.quiet], files, near)

    def speaks(self, f):
        return any(g.said or g.trust for g in f.functions) or f.bad

    def unit(self, f, g):
        return f"{g.name}@{f.path}:{g.line}"

    def places(self, f, g):
        """The names that a function may be called by from outside: its classes and modules, its file, its folder."""
        out, n = [], g.node
        while (n := n.parent) is not None:
            c = n.child_by_field_name("name") or (n.child_by_field_name("type") if "impl" in n.type else None)
            if c is not None and "function" not in n.type and "method" not in n.type:
                out.append(text(c))
        path = Path(f.path).resolve()
        out += [path.stem, path.parent.name]
        source = f.data.decode("utf-8", "replace")
        for m in re.finditer(r"(?im)^\s*(?:package|module|namespace|unit|defmodule|(?:pub\s+)?mod|package\s+body)\s+([\w.:\\]+)", source):
            out += re.split(r"[.:\\]+", m[1])
        for line in source.splitlines()[g.node.start_point[0]:g.node.start_point[0] + 3]:      # `function M.fare`, `int Rules::fare`
            if m := re.search(rf"(?i)\b{re.escape(g.name)}\b", line):
                out += re.findall(r"(\w+)\s*(?:\.|::|:)\s*$", line[:m.start()])
                break
        return {self.p.fold(x) for x in out}

    def promise(self, f, caller, name, n, here):
        """(unit, line) of the one function that is meant."""
        if not here:
            raise Refused(n, f"{name}() is not in the files that were given, or the checker does not know what it does")
        if len(here) > 1:
            raise Refused(n, f"{name}() is there more than once, so nobody can tell which one is meant")
        (h, g), = here
        if why := self.shapes.replaced(h, g):
            raise Refused(n, f"{name}(): {why}")
        if caller is not None and (x := self.shapes.twice(caller, g)):
            raise Refused(n, f"{name}() reads the {x} of its own class, and more than one class has a field called that")
        if g.sig is None or g.why:
            raise Refused(n, f"{name}() has no baby line" if not g.why else f"the baby line of {name} is not understood")
        if g.weak and not self.strict[h.path] and caller is not None and not (caller.weak and not self.strict[f.path]):
            raise Refused(n, f"{name}() is marked baby:weak, so only another weak function may call it")
        return self.unit(h, g), g.sig

    def resolver(self, f, caller=None):
        def resolve(name, n):
            *before, last = re.split(r"\.|::", name)
            if self.p.name not in DIALECTS and self.p.name != "cobol" and own.module(self.p.name) is None:
                got = names.find(self.p, self.by, f, caller, name, n, self.texts, self.shapes)
                if not got and before:
                    raise Refused(n, f"{name}() is not in the files that were given: no {last} of theirs lies in a class, module or file called {before[-1]}")
                if not got and self.by.get(last):
                    raise Refused(n, f"{name}() is not in the files that were given: a function of that name is in another class or file, and nothing here says that it is meant: import it")
                return self.promise(f, caller, name, n, got)
            got = self.by.get(last, [])
            if self.p.name in names.LOADS and not before and got:       # the Lisps
                got = [x for x in got if names.visible(self.p, f, *x, self.texts)]
                if not got:
                    raise Refused(n, f"{name}() is in another file, and nothing here says that it is meant: load that file")
            if self.p.name == "blood":                          # a bare name is of its own namespace, any other is written out
                here = ".".join(before) or blood.namespace(f.data, n.start_byte)
                got = [(h, g) for h, g in got if blood.namespace(h.data, g.node.start_byte) == here]
                return self.promise(f, caller, name, n, got)
            if before:                                          # `Rules.fare`: only the fare that lies in something called Rules
                q = self.p.fold(before[-1])
                got = [x for x in got if (x[0] is f if q in ("this", "self", "me") else q in self.places(*x))]
                if not got:
                    raise Refused(n, f"{name}() is not in the files that were given: no {last} of theirs lies in a class, module or file called {before[-1]}")
            return self.promise(f, caller, name, n, [x for x in got if x[0] is f] or got)
        resolve.steady = lambda name, n: self.steady(names.find(self.p, self.by, f, caller, name, n, self.texts, self.shapes))
        resolve.function = lambda name, n: next((g for h, g in self.by.get(name, ()) if h is f), None) or next((g for _, g in self.by.get(name, ())), None)
        return resolve

    def steady(self, some):
        """Can no field of any object change while these functions run? They and all that they call are read for it: one that sets a field, or
        that is taken at its word, is enough to say no."""
        todo, seen = list(some), set()
        while todo:
            h, g = todo.pop()
            if id(g) in seen:
                continue
            seen.add(id(g))
            if g.sig is None or g.why or g.trust or g.weak:
                return False
            todo += [(f, x) for f, x, _ in self.shapes.methods(g.name) if x is not g and x.sig and names.of_class(self.p, g) is not None]      # one of them may run in its place
            if id(g) not in self.below:
                try:
                    body, find = self.body_of(h, g), []
                    fields = set(dict(g.sig.records.get(g.sig.receiver, ())))
                    if any(s[0] in ("set", "aug") and (s[1][0] == "method" or s[1][0] == "index" and s[1][1][0] != "var" or s[1][0] == "var" and s[1][1] in fields) for s in lower.every(body)):
                        raise Refused(g.node, "it sets a field")
                    for name, n in lower.called(body, self.p, g.sig.records):
                        got = names.find(self.p, self.by, h, g, name, n, self.texts, self.shapes)
                        if len(got) != 1:
                            raise Refused(n, "nobody knows what is called")
                        find += got
                    self.below[id(g)] = find
                except (Refused, IndexError, AttributeError):
                    self.below[id(g)] = None
            if self.below[id(g)] is None:
                return False
            todo += self.below[id(g)]
        return True

    def run(self):
        units, covered, weak = [], 0, 0
        for f in self.files:
            for g in f.functions:
                if g.sig is None or g.why:
                    if self.strict[f.path] and not g.why:
                        self.out.append((f.path, g.line, 1, f"{g.name} is in a strict file and has no baby line"))
                    continue
                u = self.one(f, g)
                if g.weak and not self.strict[f.path] and not g.trust and (u.tree is None or u.why):
                    # said aloud, never passed over: callers in weak code go by its line, and everybody else may not call it
                    self.warnings.append((f.path, g.line, 1, f"{g.name} is weak and NOT checked: {'; '.join(u.why) or 'the checker cannot read it'}"))
                    u.trust, u.why = True, ()
                    weak += 1
                else:
                    covered += not g.trust
                units.append(u)
            self.outside(f)
        for f in self.quiet:
            self.outside(f, True)
        self.units = units
        words = WORDS(self.p)
        KEEP[0], before = 4 * CAP, KEEP[0]                     # its functions are small, and every number that may go round makes three paths
        BUDGET[0], work = 3 * WORK, BUDGET[0]
        try:
            self.out += cover.problems(units, self.findings, words)
        finally:
            KEEP[0] = before
            BUDGET[0] = work
        # a field is one value in the proof, and is named as the code names it
        fields = {f"{r}__{x}": f"{r}.{x}" for f in self.files for g in f.functions if g.sig for r, some in g.sig.records.items() for x, _ in some}
        if fields:
            said = re.compile("|".join(rf"\b{re.escape(k)}\b" for k in fields))
            self.out = [(*x[:3], said.sub(lambda m: fields[m[0]], x[3])) for x in self.out]
        return sorted(set(self.out)), {"files": len(self.files), "covered": covered, "weak": weak, "functions": sum(len(f.functions) for f in self.files), "warnings": sorted(set(self.warnings)),
                                       "trusted": [(f.path, g.line, g.name, g.trust) for f in self.files for g in f.functions if g.trust and g.sig]}

    def one(self, f, g):
        name = self.unit(f, g)
        u = cover.Unit(name, g.name, f.path, g.line, None, (), "has a baby line", bool(g.trust))
        if g.trust:
            return u
        why = []
        parts = [g.node] if g.body is None or g.node.start_byte <= g.body.start_byte and g.body.end_byte <= g.node.end_byte else [g.node, g.body]
        if errors := [c for part in parts for c in walk(part) if c.type == "ERROR" or c.is_missing]:
            u.why = (f"line {errors[0].start_point[0] + 1}: the parser does not understand it",)
            return u
        try:
            self.lines(f, g, parts)
            body = self.body_of(f, g)
            self.whole(f, g, body)
        except Refused as e:
            u.why = (f"line {e.at[0]}: {e.why}",)
            return u
        except (AttributeError, TypeError, IndexError, KeyError, StopIteration):      # a shape that the reader has never seen
            u.why = (f"line {g.line}: something in {g.name} is written in a way that is not read",)
            return u
        try:
            low = lower.Lower(self.p, g.sig, name, g.node, self.resolver(f, g), g.result)
        except Refused as e:
            u.why = (f"line {e.at[0]}: {e.why}",)
            return u
        if self.p.name not in DIALECTS and self.p.name != "cobol" and own.module(self.p.name) is None:
            low.kinds, bad = declared.check(self.p, parts, {self.p.fold(q) for q, _ in g.sig.params} | set(g.sig.records))
            low.refused += [(e.at, e.why) for e in bad]
            low.refused += [(place(n), why) for n, why in self.shapes.taken(f, g, parts, body)]
            if self.p.name in declared.NODES:                  # a name that is not declared here is everybody's
                for x, n in lower.sets(body):
                    if x not in low.kinds and x not in low.declared and x != g.result and x not in dict(g.sig.records.get(g.sig.receiver, ())):      # lower.py says it of a field
                        low.refused.append((place(n), f"{x} is not declared in this function, so others may change it"))
        if self.p.name == "typescript":
            told = [text(x) for x in f.parameters(g.node)]
            low.loose = {q for q, _ in g.sig.params if any(re.search(rf"\b{re.escape(q)}\b\s*(?:\?|$|=)|\b{re.escape(q)}\b.*\bundefined\b", x, re.S) for x in told)}
        u.tree = low.function(body)
        u.calls = low.calls
        for why in self.objects(f, g, low, body):
            low.refused.append((place(g.node), why))
            u.tree = None
        inner = "\n".join(text(x) for x in parts).encode()
        mine = {q for q, _ in g.sig.params} | {q for q, _ in g.sig.shape_of} | set(low.kinds) | lower.assigned(body)
        for what in rebound.check(self.p, f, [d for _, d in self.texts], inner, {str(x).lstrip("$@") for x in mine}, set(self.p.known) | set(self.p.native) | set(self.p.ops) | set(getattr(own.module(self.p.name), "WORDS", {}).get(self.p.name, ()))):
            low.refused.append((place(g.node), what))
            u.tree = None
        why = sorted(set(low.refused))
        u.why = tuple(f"line {at[0]}: {what}" for at, what in why[:6]) + ((f"and {len(why) - 6} more",) if len(why) > 6 else ())
        if u.tree is not None:
            u.always = self.gaps(f, g, u.tree, body)
        return u

    def lines(self, f, g, parts):
        """Where the language ends a line or a comment and the parser does not; and names that are not what they look like."""
        name = self.p.name
        if lost := self.shapes.missing(f):
            raise Refused(g.node, f'#include "{lost}": it is not among the files that were given, and may change what the words here mean')
        head = text(g.node)[:max(0, g.body.start_byte - g.node.start_byte)] if g.body is not None and name not in ("fortran", "ada") else ""
        if re.search(r"\basync\b", head) or name == "dart" and re.match(r"\s*(?:async|sync)\b", text(g.body)):
            raise Refused(g.node, "it is async: what it gives is not the value, but a promise of it")
        for part in parts:
            s = text(part)
            if m := re.search(r"\r(?!\n|\Z)|[\u2028\u2029\u0085\x0b\x0c]", s):
                raise Refused(part, "a sign that ends a line for some and not for others")
            if name == "cpp" and re.search(r"\bstd\s*(?:\.|->)", s):
                raise Refused(part, "std is a variable here, and not the library")
            if name == "java" and re.search(r"\\u+00[0-7]", s):
                raise Refused(part, "\\u.... of a plain letter: Java reads it as that letter wherever it stands, also in a comment")
            if name == "php" and (m := re.search(r"(?:[(,=>]|\bas)\s*&\s*\$\w+|\$\{|\b(?:extract|parse_str|compact|eval)\s*\(|\bglobal\s+\$", s)):
                raise Refused(part, f"`{m[0].strip()}`: a variable gets another name here")
            if name == "perl":
                lists = set(re.findall(r"@(\w+)|\$#\{?(\w+)|\$(\w+)\s*\[", s))
                both = {next(filter(None, x)) for x in lists} & set(re.findall(r"\$(\w+)\b(?!\s*\[)", re.sub(r"\$#", " ", s)))
                if both - {"_"}:
                    raise Refused(part, f"${min(both)} and @{min(both)} are two variables: give them names of their own")
        if name == "shell":
            mine = {x for m in re.finditer(r"\blocal\s+(?:-\w+\s+)*([^\n;]+)", text(g.node)) for x in re.findall(r"(?:^|\s)([A-Za-z_]\w*)(?==|\s|$)", re.sub(r"\"[^\"]*\"|\$\(\(.*?\)\)|\$\{[^}]*\}", '""', m[1]))}
            for c in walk(g.body):
                x = text(c).split("=")[0].split("[")[0].rstrip("+").strip() if c.type == "variable_assignment" else text(c.child_by_field_name("variable")) if c.type == "for_statement" and c.child_by_field_name("variable") is not None else None
                if x and x not in mine:
                    raise Refused(c, f"{x} is not local, so it is a variable of whoever calls this too: write local {x}")
                if c.type == "command" and c.parent.type in ("compound_statement", "do_group", "if_statement", "else_clause", "list") and c.child_by_field_name("name") is not None:
                    got = [h for _, h in self.by.get(text(c.child_by_field_name("name")), [])]
                    if any(h.sig is None or h.sig.result != lower.NONE for h in got) and not re.search(r">\s*/dev/null", text(c.parent) if c.parent.type == "redirected_statement" else text(c)):
                        raise Refused(c, f"{short(c)}: what it writes out becomes a part of this function's result: take it with $( )")

    def whole(self, f, g, body):
        """Is each statement of the text among those that were read? One that the reader steps over is a gap that nobody would see."""
        if own.module(self.p.name) is not None or self.p.name == "cobol" or self.p.name in DIALECTS or self.p.name == "sql":
            return
        spans, loops = {"set": set(), "go": set()}, set()

        def note(e):
            if isinstance(e, tuple) and e and type(e[0]) is str and hasattr(e[-1], "start_byte"):
                at = e[-1].start_byte, e[-1].end_byte
                if e[0] in ("set", "aug"):
                    spans["set"].add(at)
                elif e[0] in ("return", "stop", "break", "continue"):
                    spans["go"].add(at)
                elif e[0] in ("range", "each"):
                    loops.add(at)
                if e[0] in ("var", "range", "each") and e[1] is None:
                    raise Refused(e[-1], f"the name in {short(e[-1])}")
            if isinstance(e, (tuple, list)):
                for x in e:
                    note(x)
        note(body)
        s, used = f.syntax, {}
        signs = {x for x in self.p.assigns if s.ops.get(x) != "==" and not (x == "=" and self.p.name == "ada")} | {"++", "--"}
        for c in walk(g.body):
            word = text(c)
            if c.children or c.start_byte == c.end_byte or self.p.name == "ada" and c.parent.type == "result_profile":
                continue
            if self.p.name in ("shell", "perl") and re.search(r"=\s*(@_|\"?\$\{?\d\}?\"?|\(\"\$\{@:\d\}\"\))$", text(c.parent)):
                continue                                       # the parameters: header() has read them
            if word in ("return", "break", "continue", "throw", "raise", "goto", "redo", "cycle") and not re.search(r"comment|string|text|content", c.type) and not (c.parent is not None and "string" in c.parent.type):
                up = c
                while up is not None and up.id != g.node.id and (up.start_byte, up.end_byte) not in spans["go"]:
                    if word == "break" and up.type in cases.BRANCH:
                        break                                  # the end of a branch: cases.py says where else one may stand
                    up = up.parent
                if up is None or up.id == g.node.id:
                    raise Refused(c, f"`{short(c.parent)}` stands where the checker does not read it")
            elif word in signs and c.parent is not None and not re.search(r"(?i)for|param|argument|type|attribute|string|enum|field_init|comment|keyword|clause$|test|control|lambda", c.parent.type):
                up = c
                if c.parent.id in (g.body.id, g.node.id):      # fun f(x: Int) = x + 1
                    continue
                while up is not None and up.id != g.node.id and (up.start_byte, up.end_byte) not in spans["set"] | loops:
                    if s.what(up) in ("while", "for", "if", "block") or cases.is_one(s, up):
                        up = None
                        break
                    up = up.parent
                if up is None or up.id == g.node.id:
                    raise Refused(c, f"`{short(c.parent)}` stands where the checker does not read it")
                if (up.start_byte, up.end_byte) not in loops and used.setdefault((up.start_byte, up.end_byte), c.id) != c.id:
                    raise Refused(c, f"`{short(up)}` sets more than one thing")

    def objects(self, f, g, low, body):
        """What may be otherwise with the fields that the line names, and with names that are variables and functions at once."""
        p = self.p
        if p.name in DIALECTS or p.name == "cobol" or own.module(p.name) is not None:
            return
        for r, fields in g.sig.records.items():
            near = self.shapes.related(names.of_class(p, g)) if r == g.sig.receiver else None
            for x, _ in fields:
                if n := declared.accessor(p, near if near else [f.data, *f.others], x):
                    yield f"{x} is not only a field: `{n}` runs when it is read or set"
        if why := self.shapes.anys(g):
            yield why
        made = g.name in ("__init__", "init") or g.node.type.startswith("init")     # a field that is set for the first time lets nothing go
        if low.stored and not made and any(t == lower.ANY for r in g.sig.records.values() for _, t in r) and (n := self.shapes.last()):
            yield f"`{n}` in this project runs when a value is let go, and may change a field"
        if low.stored and getattr(g, "lent", None):
            yield f"{g.lent} may be the very field that is set: hand it over as a value"
        if g.sig.receiver and (g.node.type in ("constructor_declaration", "init_declaration", "secondary_constructor", "constructor_signature") or g.name in ("__init__", "constructor", "__construct", "initialize", "init") or p.name in ("cpp", "dart", "java", "csharp") and g.name == names.of_class(p, g)):
            try:
                calls = bool(lower.called(body, p, g.sig.records))
            except Refused:
                calls = True
            if low.fetched or calls:
                yield "an object that is being made has none of its fields yet: only set them here"
        if p.name == "fortran":
            for x in sorted({q for q, t in g.sig.params if t[0] in ("int", "must", "bool", "text")} & lower.assigned(body)):
                yield f"{x} is a variable of the caller, and is changed here: use another one"
        if p.name not in ("java", "php", "perl", "ruby") and not p.calls_index:
            mine = {q for q, _ in g.sig.shape_of} | {x for x, _ in lower.sets(body)} | set(low.kinds)
            for x in sorted(lower.calls_of(body) & mine):
                yield f"{x} is a variable here, and is called as a function"

    def body_of(self, f, g):
        """The statements of a function, as its language reads them."""
        if self.p.name == "cobol":
            return cobol.body(g, self.resolver(f, g))
        if self.p.name in DIALECTS:
            return sqlw.body(self.p.name, g)
        if (mine := own.module(self.p.name)) is not None:
            return mine.body(f, g, self.p, self.resolver(f, g))
        if g.body is None:
            raise Refused(g.node, "it has no body here, so there is nothing to check")
        return f.syntax.body(f.syntax.named(g.body)) if g.body is g.node else f.syntax.block(g.body)

    def gaps(self, f, g, tree, body=()):
        """What the text has and the tree has not: a gap in the reader must not be a gap in the check."""
        have = {"division": set(), "index": set()}
        for x in T.walk(tree.body):
            if isinstance(x, T.Op) and x.op in T.DIVISIONS:
                have["division"].add(x.at[0])
            if isinstance(x, T.Item):
                have["index"].add(x.at[0])
        out, s = [], f.syntax
        if own.module(self.p.name) is not None:                # its reader leaves nothing out, so what it read is what the text has
            for kind, tags in (("division", ("/", "%", "//", *(f"{x} of" for x in ("divfloor", "divtrunc", "floormod", "truncmod")))), ("index", ("index",))):
                out += [(n.start_point[0] + 1, n.start_point[1] + 1, "this is not reached: is it meant to be?") for n in own.written(body, tags) if n.start_point[0] + 1 not in have[kind]]
            return tuple(out)
        for c in walk(g.body):
            line = c.start_point[0] + 1
            if not c.children and s.ops.get(text(c).lower()) in ("/", "%", "//") and c.parent is not None and len(s.kids(c.parent)) >= 3 and "string" not in c.type:
                if not any(l in have["division"] for l in range(c.parent.start_point[0] + 1, line + 1)):
                    out.append((line, c.start_point[1] + 1, "a division that the checker did not come to: is this code ever reached?"))
            elif s.what(c) == "index" and c.children and not text(c).endswith("[@]") and not any(l in have["index"] for l in range(line, c.end_point[0] + 2)):
                out.append((line, c.start_point[1] + 1, "an item that the checker did not come to: is this code ever reached?"))
        return tuple(out)

    def means(self, f, got, recv, name):
        """Is it that function that is called? Not where the file has one of its own by the name, and `x.split()` is no call of our
        `split` unless x is the module, class or folder that it stands in."""
        h, g = got
        if h is not f and any(x.name == g.name for x in f.functions):
            return False
        if recv is None:
            return True
        where = os.path.abspath(h.path)
        homes = {os.path.splitext(os.path.basename(where))[0], os.path.basename(os.path.dirname(where)), *(text(c) for c in self.classes(g.node))}
        return re.split(r"\.|::|->", text(recv))[-1].lstrip("$").lower() in {x.lower() for x in homes}

    def classes(self, n):
        while (n := n.parent) is not None:
            if "class" in n.type or "module" in n.type or "object" in n.type:
                c = n.child_by_field_name("name")
                if c is not None:
                    yield c

    def outside(self, f, quiet=False):
        """Calls of functions with a baby line from code that has none: nobody shows that the arguments fit."""
        inside = [(g.node.start_byte, (g.body or g.node).end_byte) for g in f.functions if g.sig and not g.why and not g.trust]
        if self.p.name in DIALECTS:
            for name, line, col, byte in sqlw.calls(f.data, self.p.name):
                got = self.by.get(name, [])
                if len(got) == 1 and got[0][1].sig and not any(a <= byte < b for a, b in [*inside, *((g.node.start_byte, g.node.start_byte + len(g.node.text.split(b" ... ")[0])) for g in f.functions)]) \
                        and any(t[0] == "must" for _, t in got[0][1].sig.params) and not any(g.node.start_byte <= byte and g.name == name and g.line == line for g in f.functions):
                    (self.out if self.strict.get(f.path) else self.warnings).append((f.path, line, col + 1, f"{name} is called by code without a baby line, so nobody shows that its arguments fit"))
            return
        if (mine := own.module(self.p.name)) is not None:
            for name, args, n in mine.calls(f, self.p):
                got = [(h, g) for h, g in self.by.get(name, []) if g.sig and not g.why]
                if len(got) == 1 and not any(a <= n.start_byte < b for a, b in inside) and not any(g.node is n for g in f.functions) and len(args) == len(got[0][1].sig.params) \
                        and self.means(f, got[0], None, name):
                    self.said_outside(f, name, got[0][1].sig, args, place(n), quiet)
            return
        for c in walk(f.tree):
            if f.syntax.what(c) != "call" or any(a <= c.start_byte < b for a, b in inside):
                continue
            try:
                recv, name, args = f.syntax.callee(c)
            except (Refused, IndexError, AttributeError):
                continue
            got = [(h, g) for h, g in self.by.get(self.p.fold(name), []) if g.sig and not g.why]
            if len(got) != 1 or len(args) != len(got[0][1].sig.params) or not self.means(f, got[0], recv, name) or not any(t[0] == "must" or t[0] == "opt" and t[1][0] == "must" for _, t in got[0][1].sig.params):
                continue
            read = []
            for a in args:
                try:
                    read.append(f.syntax.expr(a))
                except (Refused, IndexError, AttributeError):
                    read.append(None)
            self.said_outside(f, name, got[0][1].sig, read, place(c), quiet)

    def said_outside(self, f, name, sig, args, at, quiet):
        unknown = False
        for (q, t), v in zip(sig.params, args):
            t = t[1] if t[0] == "opt" else t
            if t[0] != "must":
                continue
            if v is not None and v[0] == "int":
                if quiet and not refine.holds(t[2], v[1]):
                    unknown = True                             # the name may be another one there: nothing says that the file knows the types
                elif not refine.holds(t[2], v[1]):
                    self.out.append((f.path, at[0], at[1] + 1, f"{v[1]} is no {t[1]}: {t[1]} needs {refine.shown(t[2])}"))
            else:
                unknown = True
        if unknown:
            (self.out if self.strict.get(f.path) else self.warnings).append((f.path, at[0], at[1] + 1, f"{name} is called by code without a baby line, so nobody shows that its arguments fit"))
