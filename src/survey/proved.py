"""How much of ordinary code passes: every function of a project gets the baby line that its own types say, and is then checked.

    python survey/proved.py FOLDER... [--json OUT]

Nothing of the project is run, changed or written anywhere: the lines are put in front of the functions in memory. No condition is made up,
so this is what a person gets who writes the line and nothing else. Each function ends in one of these:

    no types    it has parameters or a result without a type (Python, JavaScript)
    no word     baby has no word for the way it takes or gives values: several results, any number of arguments, a constructor
    unread      it has a line, and the checker refuses something in it
    not shown   it is read, and an error is not ruled out: it needs a condition, a test, or has a mistake
    below       it is shown, and something that it calls is not
    proved      it is shown, and so is all that it calls
"""
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "cli")]
from anyport import cache, check, cli                            # noqa: E402
from anyport.syntax import text, walk                            # noqa: E402

LANGUAGES = {"python", "go", "typescript", "java"}
TESTS = re.compile(r"(?i)(^|/)(tests?|testing|testdata|__tests__|spec|benchmarks?|examples?|docs?|scripts?|\.github)(/|$)|_test\.go$|\.(test|spec|bench)\.\w+$|(^|/)tests?\.\w+$|(^|/)(test_\w+|conftest|setup)\.py$|\.d\.ts$|Tests?\.java$")
WHOLE = {
    "go": {"int", "int8", "int16", "int32", "int64", "uint", "uint8", "uint16", "uint32", "uint64", "byte", "rune"},
    "java": {"int", "long", "short", "byte", "char"},
    "python": {"int"},
    "typescript": {"number"},                                    # taken as whole numbers, which is what the line then says
}
OTHER = {"bool": "bool", "boolean": "bool", "string": "text", "str": "text", "String": "text", "None": "none", "void": "none", "": "none"}


class NoWord(Exception):
    pass


def word(p, t):
    """The word for a type of the language. What baby knows nothing of is `any`: a value that is only kept and handed on."""
    try:
        return known(p, t)
    except NoWord as e:
        if "several results" in str(e):
            raise
        return "any"


def known(p, t):
    """The word for a type of the language. The reason is the kind of type that has none."""
    t = " ".join(t.split()).strip("\"' ")
    if t in WHOLE[p]:
        return "int"
    if t in OTHER:
        return OTHER[t]
    if p == "java":
        t = re.sub(r"^(final|@\w+)\s+", "", t)
        if t in WHOLE[p] | set(OTHER):
            return known(p, t)
    for r in {"go": [r"\[\](.+)"], "java": [r"(\w+)\[\]"], "typescript": [r"(?:readonly )?(\w+)\[\]", r"(?:Readonly)?Array<(\w+)>"], "python": [r"(?:typing\.|t\.)?[Ll]ist\[(\w+)\]"]}[p]:
        if m := re.fullmatch(r, t):
            return f"[{known(p, m[1])}]"
    if p in ("python", "typescript"):
        sides = [s.strip() for s in t.split("|")]
        if m := re.fullmatch(r"(?:typing\.|t\.)?Optional\[(.+)\]", t):
            sides = [m[1], "None"]
        some = [s for s in sides if s not in ("None", "null", "undefined")]
        if len(sides) == 2 and len(some) == 1:
            return known(p, some[0]) + "?"
        if len(some) > 1:
            raise NoWord("one of several types")
    if re.fullmatch(r"float(32|64)?|double|float|Double|Float|complex\d*|(np\.)?ndarray|Float64Data", t):
        raise NoWord("fractions (float, double)")
    if t in ("Integer", "Long", "Short", "Byte", "Character", "Boolean"):
        raise NoWord("a box that may be null (Integer)")
    if t in ("error",) or p == "go" and t.startswith("("):
        raise NoWord("several results, or an error as a result")
    if re.search(r"(?i)^(bytes|bytearray)$", t):
        raise NoWord("bytes")
    if re.search(r"=>|Callable|^func|Function|Supplier|Predicate|Consumer|Comparator", t):
        raise NoWord("a function as a value")
    if re.fullmatch(r"any|Any|object|Object|unknown|interface ?\{\}|(typing\.|t\.)Any|[TKVEUROA]\d?", t):
        raise NoWord("any type, or a type parameter")
    if re.search(r"(?i)^(\w+\.)?(dict|map|record|mapping|set|frozenset|hashmap|sequence|iterable|iterator|collection|list|tuple|array|readonlyarray|generator)\b|^map\[|^\[|\[\]$|\.\.\.", t):
        raise NoWord("a list, map or set of something else")
    raise NoWord("an object or a type of the project")


KIND = {"go": "type_spec", "java": "class_declaration", "typescript": "class_declaration", "python": "class_definition"}
HOLDS = {"go": "field_declaration", "java": "field_declaration", "typescript": "public_field_definition", "python": "assignment"}


def record(f, g, taken, homes):
    """`this: {seats: int}` with the fields that the method names and whose own type baby has a word for, or None."""
    p, n = f.p.name, g.node
    if p == "go":
        r = n.child_by_field_name("receiver")
        m = re.fullmatch(r"\(\s*(\w+)\s+\*?(\w+)\s*\)", text(r)) if r is not None else None
        if not m:
            return None
        who, home = m[1], homes.get((os.path.dirname(f.path), m[2]))
    else:
        head = text(n).split("(")[0]
        if re.search(r"\bstatic\b", head) or p == "python" and not re.match(r"\(\s*self\b", text(n.child_by_field_name("parameters"))):
            return None
        who, home = "self" if p == "python" else "this", n.parent
        while home is not None and home.type != KIND[p]:
            if "function" in home.type or "method" in home.type or home.type in ("object_creation_expression", "enum_declaration"):
                return None
            home = home.parent
    if home is None:
        return None
    body, out = text(n.child_by_field_name("body")), []
    todo, held = [home], []
    while todo:                                                  # its own fields, and not those of what is declared inside it
        for c in todo.pop().children:
            if c.type == HOLDS[p]:
                held.append(c)
            elif c.type in ("class_body", "block", "struct_type", "field_declaration_list", "expression_statement"):
                todo.append(c)
    for c in held:
        t = c.child_by_field_name("type")
        if t is None or p == "java" and re.search(r"\bstatic\b", text(c).split(text(t))[0]):
            continue
        names = [text(x.child_by_field_name("name")) for x in c.children if x.type == "variable_declarator"] if p == "java" else [text(x) for x in c.children if x.type == "field_identifier"] if p == "go" \
            else [text(c.child_by_field_name("name" if p == "typescript" else "left"))]
        for x in names:
            used = rf"\b{who}\s*\.\s*{re.escape(x)}\b(?!\s*\()" if p != "java" or x in taken else rf"(?<![\w.]){re.escape(x)}\b(?!\s*\()|\bthis\.{re.escape(x)}\b(?!\s*\()"
            try:
                w = word(p, text(t).lstrip(": "))
            except NoWord:
                continue
            if w in ("int", "bool", "text", "any") and re.fullmatch(r"\w+", x) and re.search(used, body):
                out.append(f"{x}: {w}")
    return f"{who}: {{{', '.join(dict.fromkeys(out))}}}" if out else None


def signature(f, g, homes):
    """(the baby line, None), or (None, (what it ends as, why))."""
    p, n = f.p.name, g.node
    out = []
    for x in f.parameters(n):
        s = " ".join(text(x).split())
        if p == "python" and s in ("self", "cls"):
            continue
        if p == "python" and s in ("*", "/"):
            return None, ("no word", "keyword-only parameters")
        if "..." in s or p == "python" and s.startswith("*"):
            return None, ("no word", "any number of arguments")
        if x.__class__.__name__ == "One":
            name, t = s.split(" ", 1)
        elif p == "go":
            name, _, t = s.partition(" ")
            if not t:
                return None, ("no word", "a parameter without a name")
        elif p == "java":
            t, _, name = s.rpartition(" ")
        else:
            m = re.fullmatch(r"([A-Za-z_]\w*)\s*(\??)\s*(?::\s*(.+?))?\s*(?:=(?!>)\s*(.+))?", s)
            if not m:
                return None, ("no word", "a parameter that is taken apart")
            if not m[3]:
                return None, ("no types", "")
            name, t = m[1], m[3] + (" | undefined" if m[2] else "")
        try:
            out.append(f"{name}: {word(p, t)}")
        except NoWord as e:
            return None, ("no word", str(e))
    r = n.child_by_field_name("result" if p == "go" else "type" if p == "java" else "return_type")
    if n.type == "constructor_declaration":
        return None, ("no word", "a constructor")
    if r is None and p in ("python", "typescript"):
        return None, ("no types", "")
    t = text(r).lstrip(": ") if r is not None else ""
    if re.match(r"\w+ is |asserts ", t):
        t = "boolean"
    try:
        got = word(p, t)
    except NoWord as e:
        return None, ("no word", str(e))
    if got_ := record(f, g, {x.split(":")[0] for x in out}, homes):
        out.insert(0, got_)
    return f"baby: ({', '.join(out)})" + (f" -> {got}" if got != "none" else ""), None


def small(g):
    """Does it only give back or set one thing, or nothing at all?"""
    s = re.sub(r"/\*.*?\*/|//[^\n]*|#[^\n]*|\"\"\".*?\"\"\"", " ", text(g.body) if g.sig and not g.why and g.body is not None else "", flags=re.S).strip().strip("{}").strip()
    return bool(re.fullmatch(r"(return\b\s*)?!?(\w+(\.#?\w+)?|\"[^\"]*\"|'[^']*'|`[^`]*`|-?\d+)?\s*;?|pass|(\w+\.)?\w+\s*=\s*[\w.\"]+\s*;?", s))


def plain(why):
    """A reason without the names that stand in it."""
    why = re.sub(r"^line \d+: ", "", why)
    why = re.sub(r"`[^`]*`|\"[^\"]*\"|'[^']*'", "_", why)
    return re.sub(r"[\w.$\[\]>-]+\(\)", "f()", why)[:110]


def measure(folder):
    by = {}
    for path, data in cli.read([folder]):
        p = check.language_of(path, data)
        if p is not None and p.name in LANGUAGES and not TESTS.search(os.path.relpath(path, folder)) and len(data) < 400_000:
            by.setdefault(p.name, []).append((path, data))
    rows = []
    for name, files in by.items():
        p, project, lined = check.BY[name], check.Project(), []
        read = [check.File(p, path, data, {}) for path, data in files]
        homes = {(os.path.dirname(f.path), text(c.child_by_field_name("name"))): c for f in read for c in walk(f.tree) if c.type == "type_spec"} if name == "go" else {}
        for f in read:
            path, data = f.path, f.data
            put, lines = {}, data.splitlines(keepends=True)
            for g in f.functions:
                if g.node.child_by_field_name("body") is None:
                    continue                                     # only declared here
                line, end = signature(f, g, homes)
                if line is None or g.line in put:
                    end = end or ("no word", "two functions on one line")
                    rows.append({"file": os.path.relpath(path, folder), "name": g.name, "language": name, "end": end[0], "why": [end[1]]})
                else:
                    put[g.line] = f"{p.comment} {line}\n".encode()
            if put:
                lined.append((path, b"".join(put.get(i, b"") + l for i, l in enumerate(lines, 1))))
        if not lined:
            continue
        c = check.Checked(p, lined, project, cache.Off().around(name, cli.asked(None)(p)))
        out, _ = c.run()
        at = {}
        for path, line, _, what in out:
            at.setdefault(path, []).append((line, what))
        units, state = {u.name: u for u in c.units}, {}
        found = []
        for f in c.files:
            for g in f.functions:
                if not g.said:
                    continue
                u = units.get(c.unit(f, g))
                last = (g.node if g.body is None else g.body).end_point[0] + 1 if g.sig and not g.why else 0
                if u is None:
                    end = "unread", [g.why or "?"]
                elif u.why or u.tree is None:
                    end = "unread", list(u.why)
                else:
                    said = [w for l, w in at.get(f.path, []) if g.line <= l <= last]
                    end = ("not shown", said) if said else ("proved", [])
                    state[u.name] = u
                found.append((u, {"file": os.path.relpath(f.path, folder), "name": g.name, "language": name, "line": g.text, "small": small(g), "end": end[0], "why": end[1]}))
        good = {u.name for u, r in found if r["end"] == "proved"}
        while True:                                              # all below has to be shown too
            less = {n for n in good if all(k not in units or k in good for k in units[n].calls)}
            if less == good:
                break
            good = less
        for u, r in found:
            if r["end"] == "proved" and u.name not in good:
                r["end"] = "below"
            rows.append(r)
    return rows


ENDS = ("no types", "no word", "unread", "not shown", "below", "proved")


def main(args):
    out = args[args.index("--json") + 1] if "--json" in args else None
    folders = [a for a in args if a not in ("--json", out)]
    rows = [dict(r, project=os.path.basename(os.path.normpath(d))) for d in folders for r in measure(d)]
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=0)
    for k in sorted({(r["language"], r["project"]) for r in rows}):
        some = Counter(r["end"] for r in rows if (r["language"], r["project"]) == k)
        lines = sum(some[e] for e in ENDS[2:])
        print(f"{k[0]:11}{k[1]:28}{sum(some.values()):6} functions, {lines:5} with a line:  " + "  ".join(f"{e} {some[e]}" for e in ENDS))


if __name__ == "__main__":
    main(sys.argv[1:])
