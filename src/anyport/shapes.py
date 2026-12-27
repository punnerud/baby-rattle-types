"""What else in the project a name may mean: a class that overrides the method, a `min` of the project's own, a macro, a type called int.

names.py finds the function that a call means where it stands. This asks whether something else in the files that were given takes its place
when the program runs. What may is refused: the names in the proof are the names of the language, and hold only as long as nobody else has them.
"""
import re
import unicodedata
from functools import lru_cache

from .names import CLASS, bound_to, called, home, of_class
from .syntax import text, walk

KINDS = r"class|struct|interface|trait|protocol|object|enum|record|extension|mixin|actor|union|@interface|impl"
# where a class may put a method of its own in the place of one that it got
VIRTUAL = ("java", "csharp", "cpp", "kotlin", "swift", "scala", "dart", "python", "javascript", "typescript", "php", "ruby", "rust", "objc")
WORDS = {                                                       # what the readers know by name besides the tables of profiles.py
    "rust": "Some None",
    "python": "len range sum min max abs int bool list map filter reduce any all sorted reversed enumerate zip divmod round Decimal str set dict tuple isinstance",
    "go": "len cap append make new copy panic delete min max int int8 int16 int32 int64 uint uint8 uint16 uint32 uint64 byte rune string bool true false nil",
    "javascript": "Math Number BigInt Array Map String parseInt undefined NaN Infinity",
}
WORDS["typescript"] = WORDS["javascript"]
BOX = r"Integer|Array|String|Hash|Numeric|Float|Object|NilClass|Kernel|Comparable|Enumerable|Rational|BigDecimal|BasicObject|TrueClass|FalseClass"


@lru_cache(maxsize=None)
def plain(p, data, code="utf-8"):
    """The text of a file without comments, each left as a blank, and with its lines where they were."""
    s = data.decode(code, "replace").replace("\r\n", " \n")
    blank = lambda m: m[0] if m[0][0] in "\"'`" else re.sub(r"[^\n]", " ", m[0])
    texts = r"\"\"\".*?\"\"\"|'''.*?'''|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'"
    if p.name == "python" and code == "utf-8":
        s = unicodedata.normalize("NFKC", s) if not s.isascii() else s      # which is how it reads names
    if p.name in ("python", "ruby"):
        s = s.replace("\\\n", "  ")                            # one line, written on two
    if p.name in ("python", "ruby", "r", "julia", "perl", "shell", "powershell"):
        return re.sub(texts + r"|#[^\n]*", blank, s, flags=re.S)
    return re.sub(texts + r"|/\*.*?\*/|//[^\n]*" + (r"|#(?!\[)[^\n]*" if p.name == "php" else ""), blank, s, flags=re.S)


def words(s):
    return set(re.findall(r"[A-Za-z_]\w*", s))


def outside(s):
    """A class's head without what stands in <...>, [...] and (...): there stand arguments, and not what it grew from."""
    out, depth = [], 0
    for i, c in enumerate(s):
        if c in "<[(":
            depth += 1
        elif c in ")]" or c == ">" and s[i - 1:i] not in ("-", "="):
            depth = max(0, depth - 1)
        elif not depth:
            out.append(c)
    return "".join(out)


@lru_cache(maxsize=None)
def heads(p, data):
    """[(class, what it says that it grew from, every word of its head)] of a file; anonymous classes are called ""."""
    s, out = plain(p, data), []
    if p.name == "python":
        for m in re.finditer(r"(?m)(?:^|[:;])[ \t]*class\s+(\w+)\s*", s):
            end, depth = m.end(), 0
            while end < len(s) and not (s[end] == ":" and not depth):
                depth += (s[end] in "([{") - (s[end] in ")]}")
                end += 1
            head = s[m.end():end].strip()[1:-1]
            out.append((m[1], words(outside(re.sub(r"\w+\s*=[^,]*", "", head))), words(head)))
        for m in re.finditer(r"(?m)^(\w+)[ \t]*=[ \t]*([\w.]+)[ \t]*$", s):
            out.append((m[1], {m[2].split(".")[-1]}, words(m[2])))
        for m in re.finditer(r"\bimport\b[^\n]*?\b(\w+)\s+as\s+(\w+)", s):
            out.append((m[2], {m[1]}, {m[1]}))
        return out
    if p.name == "ruby":
        for m in re.finditer(r"(?m)^[ \t]*(?:class|module)\s+([\w:]+)[ \t]*(?:<[ \t]*([\w:]+))?", s):
            body = s[m.end():]
            body = body[:n.start()] if (n := re.search(r"(?m)^[ \t]*(?:class|module)\s", body)) else body
            grew = words(m[2] or "") | {w for x in re.findall(r"(?m)^[ \t]*(?:include|prepend|extend)[ \t(]+([^\n#]+)", body) for w in words(x)}
            out.append((m[1].split("::")[-1], grew, grew))
        return out
    s = re.sub(r"@[\w.]+(?:\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))?", " ", s)      # annotations stand anywhere in a head
    if p.name == "php":
        s = s.lower()
    for m in re.finditer(rf"(?<![\w.])(?:{KINDS})\b([^{{;]*?)(?=[{{;]|\n[ \t]*(?:public|private|class|fun|func|def|val|var|override|abstract|sealed|open|data|case|final|static|object|struct|enum|trait|interface|import|package)\b|\n[ \t]*[}}]|\s*\Z)", s):
        head = re.sub(r"^\s*(?:class|struct|object)\b", "", m[1])
        if m[0].startswith("impl"):                             # impl<T> Rule for Shop
            a, mark, b = outside(head).partition(" for ")
            if w := re.findall(r"\w+", b if mark else a):
                out.append((w[-1], words(a) if mark else set(), words(head)))
            continue
        name = re.match(r"\s*(?:<[^>]*>\s*)?([A-Za-z_]\w*)", head)
        if not name or name[1] in ("extends", "implements"):
            out.append(("", words(outside(head)), words(head)))
            continue
        rest = head[name.end():]
        grew = words(outside(rest)) - {"extends", "implements", "with", "where", "public", "private", "protected", "virtual", "final", "on", "by", "sealed", "permits", "derives", "int", "string"}
        if p.name in ("php", "scala", "dart") and p.name == "php":
            rest = s[m.end():]
            rest = rest[:n.start()] if (n := re.search(rf"\b(?:class|trait|interface|enum)\s+\w", rest)) else rest
            grew |= {w for x in re.findall(r"(?m)^[ \t{]*use\s+([^;{(]+)[;{]", rest) for w in words(x)}
        out.append((name[1], grew, words(head) - {name[1]} | grew))
    for m in re.finditer(r"\b(?:typealias|using|type)\s+(\w+)\s*(?:<[^>=]*>)?\s*=\s*([^;\n]+)|\btypedef\s+([\w:]+)\s+(\w+)\s*;", s):
        a, b = (m[1], m[2]) if m[1] else (m[4], m[3])
        out.append((a, words(outside(b)), words(b)))
    for m in re.finditer(r"\bnew\s+([\w.]+)[^;{}]*\{|\bobject\s*:\s*([^{]+)\{", s):       # new Rule() { ... }
        some = words(m[1] or m[2])
        out.append(("", some, some))
    return out


FIELDS = {"field_declaration", "property_declaration", "public_field_definition", "field_definition", "val_definition", "var_definition", "assignment", "class_parameter", "property_signature", "delegate_declaration"}


class Shapes:
    """The classes of all files of one language, and what is called by which name."""

    def __init__(self, p, files, texts, near=()):
        """near: [(path, text)] of languages whose classes may grow from these, such as Kotlin's from Java's."""
        self.near, self.paths = [d for _, d in near], [x for x, _ in [*texts, *near]]
        self.p, self.files, self.pairs, self.texts = p, files, texts, [d for _, d in texts]
        self.grew, self.loose, self.nameless, self.kept = {}, {}, [], {}
        for d in [*self.texts, *self.near] if p.name in VIRTUAL else ():
            for name, a, b in heads(p, d):
                if name:
                    self.grew.setdefault(name, set()).update(a - {name})
                    self.loose.setdefault(name, set()).update(b - {name})
                else:
                    self.nameless.append(b)

    def above(self, name, loose=False):
        """The classes that it grew from, however far up; with those that nobody gave us."""
        name = name.lower() if self.p.name == "php" else name
        table, out, todo = self.loose if loose else self.grew, set(), [name]
        while todo:
            for x in table.get(todo.pop(), ()):
                if x not in out:
                    out.add(x)
                    todo.append(x)
        return out - {name}

    def unknown(self, name):
        """A class above this one that is in none of the files, or None."""
        return min((x for x in self.above(name) if x not in self.grew), default=None)

    def family(self, name):
        """The classes whose methods may stand in for those of this one: what grew from it, and what those grew from besides."""
        name = name.lower() if self.p.name == "php" else name
        key = "family", name
        if key not in self.kept:
            below = [d for d in self.loose if name in self.above(d, True) or any(self.anything(x) for x in self.loose[d])]
            out = set(below).union(*(self.above(d, True) for d in below)) if below else set()
            if any(name in b or any(self.anything(x) for x in b) or any(name in self.above(x, True) for x in b) for b in self.nameless):
                out.add("")
            self.kept[key] = out - {name} - self.above(name)
        return self.kept[key]

    def related(self, name):
        """The text of the files that say something of this class, of what it grew from or of what grew from it. None if it is not known."""
        name = name.lower() if self.p.name == "php" and name else name
        if name not in self.grew:
            return None
        some = {name, *self.above(name), *(d for d in self.loose if name in self.above(d, True))}
        return [d for d in self.texts if any(h[0] in some for h in heads(self.p, d))]

    def anything(self, x):
        """Is x a class that is handed over, as in `(Base) => class extends Base`? Then it may be any."""
        if self.p.name not in ("javascript", "typescript", "python") or x in self.grew:
            return False
        key = "anything", x
        if key not in self.kept:
            self.kept[key] = any(re.search(rf"(?:\(|,)\s*{re.escape(x)}\s*(?::[^,()]*)?(?:,[^()]*)?\)\s*(?::[^=\n]*)?(?:=>|\{{|:)|\b{re.escape(x)}\s*=>", plain(self.p, d)) for d in self.texts)
        return self.kept[key]

    def methods(self, name):
        """[(file, function, class)] of all methods of a name; the class of a nameless one is ""."""
        key = "methods", name
        if key not in self.kept:
            out = []
            for f in self.files:
                for g in f.functions:
                    if (g.name == name or self.p.name == "php" and g.name.lower() == name.lower()) and (c := nameless(g.node) and "" if nameless(g.node) else of_class(self.p, g)) is not None:
                        out.append((f, g, c.lower() if self.p.name == "php" else c))
            self.kept[key] = out
        return self.kept[key]

    def replaced(self, h, g):
        """What may run where the method g is called: said as a reason, or None. A method that takes its place under the very same line is
        shown to keep that line, so it is no reason."""
        p = self.p
        if p.name not in VIRTUAL or (mine := of_class(p, g)) is None:
            return None
        if why := self.member(g.name):
            return why
        head = text(g.node).split("(")[0]
        if re.search(r"\b(?:private|static)\b", head) and p.name in ("java", "csharp", "php", "cpp", "kotlin", "swift", "scala", "dart"):
            return None
        mine = mine.lower() if p.name == "php" else mine
        others = [(f, x, c) for f, x, c in self.methods(g.name) if x is not g and (c == "" or c != mine)]
        if p.name == "cpp" and not any(re.search(r"\bvirtual\b|\boverride\b", around(x.node)) for x in [g, *(x for _, x, _ in others)]):
            return None                                        # C++ calls the method of the type that it sees
        for d in self.near:
            if re.search(rb"\b" + g.name.encode() + rb"\b", d) and any(h[0] in self.family(mine) or not h[0] for h in heads(p, d)):
                return f"a class in another language may have its own {g.name}() in its place"
        family = self.family(mine) if others else ()
        for f, x, c in others:
            if (c in family or c == "" and inside(x.node, home(g.node))) and not (x.sig and g.sig and not x.why and x.text.replace(" ", "") == g.text.replace(" ", "") and x.sig.params == g.sig.params and x.sig.result == g.sig.result and not x.weak):
                return f"{c or 'a class without a name'} may have its own {g.name}() in its place, and that one does not have the same baby line"
        return None

    def member(self, name):
        """Is there a field, a property or an assignment that hides a method of this name?"""
        key = "member", name
        if key not in self.kept:
            self.kept[key] = self.hides(name)
        return self.kept[key]

    def hides(self, name):
        p, w = self.p, re.escape(name)
        if p.name == "java" and any(re.search(r"\\u+00[4-7]", re.sub(r"\"[^\"\n]*\"|'[^'\n]*'", "", plain(p, d))) for d in self.texts if b"\\u00" in d):
            return "a name in this project is written with \\u...., and the checker does not read such ones"
        if p.name in ("python", "javascript", "typescript", "ruby"):
            for d in self.texts:
                if m := re.search(rf"\.\s*{w}\s*(?::[^=\n]*)?=(?![=>])|\[\s*['\"]{w}['\"]\s*\]\s*=(?!=)|setattr\([^,\n]*,\s*['\"]{w}['\"]|(?:define_method|define_singleton_method|alias_method|alias)[ (]+:?{w}\b|\bdef\s+(?!self\b)[\w@]+\.{w}\b|Object\.assign\([^,]*prototype|setPrototypeOf|__proto__", plain(p, d)):
                    return f"`{' '.join(m[0].split())}` puts something else in the place of {name}()"
        if any(named(p, n, name) for n in self.fields().get(name, ())):
            return f"a class has a field called {name} too"
        return None

    def fields(self):
        """{word: the declarations in classes, and in no function, that it stands in}"""
        if "fields" not in self.kept:
            out = self.kept["fields"] = {}
            for f in self.files:
                for n in walk(f.tree):
                    if n.type in FIELDS and home(n) is not None and not within(n):
                        for w in words(re.split(r"=(?!>)", text(n), maxsplit=1)[0]):
                            out.setdefault(w, []).append(n)
        return self.kept["fields"]

    # ------------------------------------------------------------ names of the language

    def taken(self, f, g, parts, used):
        """[(node, reason)] for each name of the language, or macro, that the function g of the file f uses and the project has made its own."""
        p, out = self.p, []
        known = {k.split(".")[0].strip("[]") for k in p.known} | set(p.native) | set(WORDS.get(p.name, "").split())
        for part in parts:
            for n in walk(part):
                if n.children or not re.fullmatch(r"[$@]?[A-Za-z_]\w*", text(n)):
                    continue
                w = text(n).lstrip("$@")
                if n.prev_sibling is not None and text(n.prev_sibling) in (".", "->", "?.", "&.") and p.name not in ("rust", "swift", "kotlin"):
                    continue                                   # a member, whose object is known
                if p.name in ("c", "cpp", "objc") and (why := self.macro(w)):
                    out.append((n, why))
                elif (w in known or p.fold(w) in known) and (why := self.own(f, g, w)):
                    out.append((n, why))
                elif p.name in ("rust", "swift", "kotlin") and w in p.methods and (why := self.method(w)):
                    out.append((n, why))
        if p.name == "ruby" and (why := self.reopened()):
            out.append((g.node, why))
        return out

    def macro(self, w):
        if "macros" not in self.kept:
            self.kept["macros"] = {m[1] for d in [*self.texts, *self.near] for m in re.finditer(r"(?m)^[ \t]*#[ \t]*define[ \t]+(\w+)", plain(self.p, d))}
        return f"{w} is a macro here, and the checker does not know what stands in its place" if w in self.kept["macros"] else None

    def missing(self, f):
        """A file that is included by its own name and that nobody gave us. C and its kin only."""
        if self.p.name not in ("c", "cpp", "objc"):
            return None
        key = "missing", id(f)
        if key not in self.kept:
            have = {re.split(r"[/\\]", x)[-1] for x in self.paths}
            seen, todo, lost = set(), [f.data], None
            by = {re.split(r"[/\\]", x)[-1]: d for x, d in zip(self.paths, [*self.texts, *self.near])}
            while todo and lost is None:
                for m in re.finditer(r'(?m)^[ \t]*#[ \t]*(?:include|import)[ \t]+"([^"\n]+)"', plain(self.p, todo.pop())):
                    last = m[1].split("/")[-1]
                    if last not in have:
                        lost = m[1]
                    elif last not in seen:
                        seen.add(last)
                        todo.append(by[last])
            self.kept[key] = lost
        return self.kept[key]

    def twice(self, f, g):
        """A field that the line of g names, where f is of another class and more than one class has a field by the name."""
        a, b = of_class(self.p, f), of_class(self.p, g)
        if a == b or not g.sig or not g.sig.receiver:
            return None
        for x, _ in g.sig.records.get(g.sig.receiver, ()):
            if x.startswith(("__", "#")) and not x.endswith("__") or self.p.name in ("java", "kotlin", "scala", "csharp", "cpp", "php", "dart") and len({home(n).id for n in self.fields().get(x, ()) if named(self.p, n, x)}) > 1:
                return x
        return None

    def last(self):
        """What the project runs when a value is let go."""
        looks = {"python": r"\bdef\s+__del__\b|\bfinalize\b|\bref\([^()\n]*,", "swift": r"\bdeinit\b"}.get(self.p.name)
        if "last" not in self.kept:
            self.kept["last"] = next((m[0] for d in self.texts if (m := re.search(looks, plain(self.p, d)))), None) if looks else None
        return self.kept["last"]

    def anys(self, g):
        """Why a value that the line calls `any` is changed or tested by the language when it is handed on, or None."""
        p, some = self.p, {x: t for x, t in g.sig.params if t == ("any",)}
        inner = {x for r in g.sig.records.values() for x, t in r if t == ("any",)}
        if p.name not in ("java", "dart", "swift") or not some and not inner and g.sig.result != ("any",):
            return None
        types = {}
        for n in walk(g.node):
            if n.type in ("formal_parameter", "spread_parameter", "parameter") and (x := next((x for x in some if named(p, n, x)), None)):
                t = n.child_by_field_name("type")
                types[x] = text(t) if t is not None and p.name == "java" else re.split(rf"\b{re.escape(x)}\b", text(n), maxsplit=1)[p.name == "swift"].strip(" :")
        mine = of_class(p, g)
        near = {mine, *self.above(mine)} if mine else set()
        for x in inner:
            for n in self.fields().get(x, ()):
                if named(p, n, x) and (called(home(n)) in near or not near):
                    t = n.child_by_field_name("type")
                    types[x] = text(t) if t is not None else re.split(rf"\b{re.escape(x)}\b", text(n), maxsplit=1)[p.name == "swift"].strip(" :")
        if g.sig.result == ("any",) and (t := g.node.child_by_field_name("type")) is not None:
            types["the result"] = text(t)
        for x, t in types.items():
            t = re.sub(r"@\w+(?:\([^)]*\))?|\bfinal\b|\brequired\b|\bthis\.", " ", t).strip()
            if p.name == "java" and t in ("int", "long", "short", "byte", "char", "boolean", "float", "double"):
                return f"{x} is a {t} in Java, so `any` says too little of it"
            if p.name == "dart" and (t in ("", "var", "late") or "dynamic" in t):
                return f"{x} has no type in Dart, which then tests it where it is handed on: write its type, or Object?"
            if p.name == "swift" and re.search(r"!\s*(?:=|$)", t):
                return f"{x} is a `{t}`, which Swift unpacks by itself, and stops if it is nil"
        boxed = {t for t in types.values() if t in ("Integer", "Long", "Short", "Byte", "Character", "Boolean", "Float", "Double")}
        if p.name == "java" and len(boxed) > 1 and g.body is not None and "?" in plain(p, text(g.body).encode()):
            return "`a ? b : c` of numbers of different classes: Java makes one kind of them, and stops at null"
        return None

    def reopened(self):
        if "reopened" not in self.kept:
            self.kept["reopened"] = next((f"{m[0].strip()}: the project changes what the language's own values do" for d in self.texts if (m := re.search(rf"(?m)^[ \t]*(?:class|module|refine)\s+(?:::\s*)?(?:{BOX})\b(?!::)[^\n]*|\b(?:{BOX})\s*\.\s*(?:class_eval|class_exec|instance_eval|prepend|include|define_method|alias_method|send|public_send|__send__)\b", plain(self.p, d)))), None)
        return self.kept["reopened"]

    def method(self, w):
        """A method of the project by the name of one that the language's numbers and lists have."""
        key = "method", w
        if key not in self.kept:
            looks = rf"\bfn\s+{w}\s*[(<]" if self.p.name == "rust" else rf"\b(?:fun|val)\s+(?:<[^>\n]*>\s*)?\w+(?:<[^>\n]*>)?\??\.{w}\b" if self.p.name == "kotlin" else rf"\bextension\s+(?:Int\w*|UInt\w*|Array|String|Collection|Sequence|BinaryInteger|Comparable|Numeric|SignedNumeric|Optional|Dictionary)\b"
            self.kept[key] = next((f"the project has a {w} of its own, and it may be the one that is meant" for d in self.texts if re.search(looks, plain(self.p, d)) and (self.p.name == "kotlin" or re.search(rf"\b(?:fn|func|var|let)\s+{w}\b", plain(self.p, d)))), None)
        return self.kept[key]

    def own(self, f, g, w):
        mine = of_class(self.p, g)
        near = {mine, *self.above(mine)} if mine else set()
        near = tuple(sorted({c for _, _, c in self.methods(w) if c in near}))      # of its classes, those that have a method called w
        key = "own", w, id(f) if self.p.name in ("python", "javascript", "typescript", "perl", "go") else 0, near
        if key not in self.kept:
            self.kept[key] = self.says(f, near, w)
        return self.kept[key]

    def says(self, f, near, w):
        """Does the project give this name of the language a meaning of its own, where the function g stands?"""
        p, why = self.p, f"{w} has a meaning of its own in this project, and is not the one of the language"
        e = re.escape(w)
        define = re.compile(
            (r"(?i)" if p.ignores_case else "") + rf"(?m)\bfunction\s+[^\n=()]*=\s*{e}\b|^[ \t]*(?:\w+\.)?{e}\([^\n]*\)\s*=(?!=)|\b\w+\s+{e}\s*\([^;{{}}]*\)\s*\{{?\s*=>|^[ \t]*{e}\s*\(\)\s*\{{|(?<![\w.$]){e}\s*<<?-|\b(?:def|func|fun|function|fn|sub|class|struct|object|enum|interface|trait|record|namespace|module|type|typealias|using|let|var|val|global|nonlocal" + (r"|const" if p.name in ("javascript", "typescript", "go", "php") else "") + rf"|import\s+static[\w. \t]*\.)\s*(?:<[^>\n]*>\s*)?(?<![\w.]){e}\b(?!\s*\.)(?!\s*;)"
            + (rf"|(?<![\w.$>:])(?<!: ){e}\s*(?::[^=\n(){{}};,]{{1,60}})?(?::=|=(?![=>~]))" if p.name != "go" else "") + rf"|\bas\s+{e}\b|=>\s*{e}\s*[,}}]|\btypedef\b[^;\n]*\b{e}\s*;"
            rf"|\bfrom\s+[\w.]+\s+import\b[^\n]*(?<![\w.]){e}\b(?!\s+as)|\bimport\s*\{{[^}}]*\b{e}\b|\bimport\s+(?!java\.lang\.|scala\.|kotlin\.)[\w.]+\.{e}\s*;?[ \t]*(?:\n|$)|(?<![\w.]){e}\s*\.\s*\w+\s*=(?![=>])"
            + (rf"|\b(?!(?:return|else|new|throw|case|in|not|and|or|is|await|yield|do|if|when|of)\b)[A-Za-z_][\w>\]]*[&*?\s]+{e}\s*\([^;{{}}]*\)[^;{{}}=]*\{{" if p.name in ("c", "cpp", "objc", "csharp", "java", "dart") else ""))
        bare = {"java": r"\bMath\b(?!\s*\.)", "csharp": r"(?<!System\.)\bMath\b(?!\s*\.)", "kotlin": r"\bMath\b(?!\s*\.)", "javascript": r"\bMath\b(?!\s*\.|\s*;|\s*\[[^\]\n]*\]\s*(?:[^=\s]|=[=>]))|\[[^\]\n]*\bMath\s*\.\s*\w+[^\]\n]*\]\s*=(?!=)|\bfor\s*\(\s*Math\b|\bMath\s*\.\s*\w+\s*(?:(?:&&|\|\||\?\?|[-+*/%&|^]|\*\*|<<|>>)?=(?![=>])|\+\+|--)|(?:\+\+|--)\s*Math\b"}
        bare["typescript"] = bare["javascript"]
        if w == "Math" and p.name in bare and any(re.search(bare[p.name], re.sub(r"\"[^\"\n]*\"|'[^'\n]*'|(?m:^\s*import\s+java\.lang\.[\w.]+;)", "", plain(p, d))) for d in [*self.texts, *self.near] if b"Math" in d):
            return why
        if p.name == "python":
            library = {"Decimal": "decimal", "reduce": "functools"}.get(w)
            fine = library and sum(bool(re.search(rf"\b{e}\b(?!\s+as)", m[1])) for m in re.finditer(rf"(?m)^from\s+{library}\s+import\s+(\([^)]*\)|[^\n]*)", plain(p, f.data))) == 1
            if bound_to(f, None, w) > bool(fine) or any(re.search(r"\b(?:builtins|__builtins__)\b", plain(p, d)) for d in self.texts if b"builtins" in d):
                return why
            return None
        spread = re.compile(rf"\b(?:let|var|val|const)\s*[(\[{{][^)\]}}\n]*\b{e}\b[^=\n]*=" + (rf"|(?m:^)[ \t]*{e}[ \t]+(?:=[ \t]*)?[\w*\[(]|(?m:^)[ \t]*(?:var[ \t]+)?(?:\w+[ \t]*,[ \t]*)*{e}[ \t]*(?:,[^=\n]*)?=(?!=)" if p.name == "go" else ""))
        path = lambda x: re.split(r"[/\\]", x)[:-1]
        if p.name == "python" and (m := re.search(r"(?m)^[ \t]*from\s+(\S+)\s+import\s*\*", plain(p, f.data))):
            return f"`{' '.join(m[0].split())}` may give {w} another meaning"
        if p.name == "go" and re.search(r"(?m)^\s*(?:import\s+)?\.\s+[\"`]", plain(p, f.data)):
            return f"`import .` may give {w} another meaning"
        for path_, data in self.everywhere(f, path):
            s = self.skeleton(path_, data, near)
            if w not in s and not p.ignores_case:
                continue
            if p.name == "zig" and w == "std":
                s = re.sub(r"\bconst\s+std\s*=\s*@import\(\"std\"\)", "", s)
            if define.search(s) or spread.search(s):
                return why
        return None

    def everywhere(self, f, path):
        """The files whose names are seen in the file f without a word."""
        if self.p.name in ("python", "javascript", "typescript", "perl"):
            return [(f.path, f.data)] + [(None, d) for d in self.texts if self.p.name in ("javascript", "typescript") and re.search(rb"\b(?:Math|Number|Array|String|Map)\s*(?:\.\s*\w+\s*)+=(?!=)", d)]
        if self.p.name == "go":
            return [(a, d) for a, d in self.pairs if path(a) == path(f.path)]
        return [*self.pairs, *((None, d) for d in self.near)] if self.p.name in ("java", "kotlin", "scala") else self.pairs

    def skeleton(self, path, data, near):
        """A file without what stands inside its functions; and without the methods of classes that are none of `near`."""
        key = "skeleton", data, tuple(sorted(x for x in near if x))
        if key in self.kept:
            return self.kept[key]
        f = next((x for x in self.files if x.path == path), None) if path is not None else None
        s = plain(self.p, data, "latin-1")                      # one letter for each byte, as the parser counts
        if f is not None:
            cuts = []
            for g in f.functions:
                n, c = g.node, of_class(self.p, g)
                end = max(n.end_byte, g.body.end_byte if getattr(g, "body", None) is not None else 0)
                i = s.find("(", n.start_byte, end)
                if c is not None and c not in near:
                    cuts.append((n.start_byte, end))
                elif i >= 0:
                    cuts.append((i + 1, end))
            for a, b in cuts:
                gone = re.sub(r"[^\n]", " ", s[a:b])
                s = s[:a] + ("){" + gone[2:] if b - a > 2 and s[a - 1] == "(" else gone) + s[b:]      # still a function with a body
        self.kept[key] = s
        return s


def nameless(n):
    """Does this function stand in a class without a name?"""
    while (n := n.parent) is not None:
        if n.type in ("object_creation_expression", "object_literal", "anonymous_class", "instance_expression", "new_expression", "enum_constant", "enum_entry"):
            return True
        if CLASS.search(n.type) and not n.type.endswith(("body", "_list", "call", "expression", "declarations")):
            return False
    return False


def inside(n, outer):
    return outer is not None and outer.start_byte <= n.start_byte and n.end_byte <= outer.end_byte


def within(n):
    """Does this node stand in a function?"""
    while (n := n.parent) is not None:
        if re.search(r"function|method|lambda|accessor|init_declaration|constructor", n.type) and "signature" not in n.type:
            return True
        if CLASS.search(n.type) and not n.type.endswith(("body", "_list")):
            return False
    return False


def named(p, n, name):
    """Does the declaration n give something this name, that is no function?"""
    head = re.split(r"=(?!>)", text(n), maxsplit=1)[0]
    if p.name == "python":
        return bool(re.fullmatch(rf"\s*{re.escape(name)}\s*(?::.*)?\s*", head, re.S))
    if n.type == "field_declaration" and re.search(rf"\b{re.escape(name)}\s*\(", head) and not re.search(rf"\*\s*{re.escape(name)}\s*\)", head):
        return False                                           # a method that is only declared here
    return bool(re.search(rf"(?<![\w.<]){re.escape(name)}\b(?!\s*[<(.])", re.sub(r"<[^<>]*>", " ", head).split(":")[0] if p.name not in ("cpp", "csharp") else re.sub(r"<[^<>]*>", " ", head)))


def around(n):
    """The words before a method's parameters, with those that the parser puts one node further out."""
    return (text(n.parent).split("{")[0] if n.parent is not None and "body" not in n.parent.type and "list" not in n.parent.type else "") + " " + text(n).split("{")[0]
