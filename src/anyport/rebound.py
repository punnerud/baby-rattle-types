"""Names that get another meaning in a way that looks like no definition: `*g = sub {...}`, `alias g h`, `Set-Alias`, `math.abs = f`; and switches
in a file that change what the language does. One row for each language. What is found here is refused and never followed.

EVERYWHERE, HERE, INSIDE   what is refused in any file, in the file of the function, and in the function itself
AGAIN    how a name is given a meaning (~~ stands for the name), other than by the definition that the parser finds
DEFINES  every definition of a name, at any depth: more than one, or one of a name of the language, is refused
"""
import re
from functools import lru_cache

from .syntax import walk

HEAD = r"(?:^|(?<=[;{(\s]))"
EVERYWHERE = {
    "blood": r"\bfn\s+(?:[iu](?:8|16|32|64)|Vec|str|bool)\s*(?:<[^>\n]*>\s*)?\.\s*(?:len|abs|is_empty|push|to_\w+)\b|\bnamespace\s+std\b",                                                  # in any of the files that were given
    "lua": r"\b_G\b|\b_ENV\b|\brawset\b|\bsetfenv\b|\bdebug\s*\.\s*set\w+|\bsetmetatable\s*\(\s*(?:_G|math|string|table)\b",
    "r": r"[`\"'](?:[^\w\s`\"'.]+|if|for|while|repeat|function|return|\[\[?)(?:<-)?[`\"']\s*(?:<<?-|=(?!=))|\b(?:assignInNamespace|assignInMyNamespace|makeActiveBinding|delayedAssign|assign|unlockBinding|setMethod|trace|list2env|attach|globalenv|environment)\s*\(|\.GlobalEnv\b|\bdo\.call\s*\(\s*[\"']",
    "perl": r"(?m)(?:^|[;{}])\s*(?:local\s+)?\*\s*[\w:{$]|\*\s*[\w:]+\s*\)?\s*=(?![=~])|\*\s*\{\s*[\"'$]|\$(?:main)?::\s*\{|\bCORE::GLOBAL\b|\bSub::Install\b|\bno\s+strict\b[^;]*\brefs\b|\bno\s+strict\s*;",
    "ruby": r"\bInteger\s*\.\s*(?:send|class_eval|define_method|prepend|include)\b|\binstance_method_added\b",
    "julia": r"@eval\b|\beval\s*\(|(?m:^\s*(?:(?:const|global|local)\s+)?\(?[-+*/%<>=!&|^÷]+\)?\s*(?:\([^)\n]*\)[^=\n]*)?=(?!=))|\bfunction\s+Base\s*\.|\bimport\s+Base\b[^\n]*\bas\b|\bconst\s+[-+*/%<>=!&|^÷]+\s*=|\bfunction\s+\(?[-+*/%<>=!&|^÷]+\)?\s*\(",
    "scheme": r"\(\s*(?:define-syntax|define-syntax-rule|define-macro|let-syntax|letrec-syntax|eval|module-set!|module-define!)[\s)]",
    "commonlisp": r"(?i)\b(?:fdefinition|symbol-function|macro-function)\b|\(\s*compile\s+'|\(\s*(?:fmakunbound|eval|define-symbol-macro|set-macro-character|shadow|shadowing-import)[\s)]|\(\s*:shadow\b",
    "clojure": r"(?<![\w-])(?:alter-var-root|with-redefs|with-redefs-fn|ns-unmap|load-string|bindRoot|doReset)(?![\w-])|\(\s*(?:intern|eval)[\s)]|:refer-clojure\b|\(\s*binding[\s\[]",
    "powershell": r"(?i)\b(?:set|new|import)-alias\b|(?:^|[;{|\s])(?:sal|nal|iex)\s|\binvoke-expression\b|\bfunction:|\balias:|&\s*\(?\s*[\"'](?:sal|nal|iex|\w+-(?:alias|item))\b|\bset-item\b|\b(?:set|new)-\$|[\"']function|-alias\b",
    "postgresql": r"(?i)\bsearch_path\b[^;]*,\s*[\"']*pg_catalog\b|\bcreate\s+operator\b|\bcreate\s+(?:or\s+replace\s+)?function\s+(?:[\w\"]+\s*\.\s*)?\"|\bexecute\s+(?:format\s*\(\s*)?(?:'|\$)[^;]*\bfunction\b",
    "mysql": r"(?i)/\*M?!|\bsql_mode\b",
    "ada": r"(?i)\bfunction\s+\"",
    "shell": r"(?m)(?:^|[;&|\s])alias\s+[\w-]+=|\bexpand_aliases\b|\bBASH_ALIASES\b|\bshopt\s[^\n]*['\"\\$]|\bset\s+-o\s+posix\b|(?:^|[;&|({\s])IFS=|(?:^|[;&|\s])(?:readonly\b|(?:declare|typeset|export)\s+-\w*[rnul]\w*)|(?:^|[;&|\s])(?:enable\s+-n|set\s+-\w*[kn]\w*)\b",
}
EVERYWHERE["plpgsql"] = EVERYWHERE["sql"] = EVERYWHERE["postgresql"]
HERE = {                                                       # in the file of the function
    "perl": r"(?m)^\s*(?:use|no)\s+(?:integer|bigint|bignum|bigrat|overload|sort|feature\s+[^;]*bitwise)\b",
    "pascal": r"(?i)(?:\{|\(\*)\$(?!\s*(?:mode\s+(?:objfpc|delphi)|modeswitch|H\s*[+-]|H\s*,|longstrings|warn\w*|hints?|notes?|codepage|apptype|R\s+\*\.|I\s*[+-]|IOCHECKS|[RQ]\s*[+-]|rangechecks|overflowchecks|J\s*[+-]|M\s*[+-]|optimization|inline|region|endregion))[^})]*",
    "vb": r"(?i)^\s*#(?:if|const)\b",
}
INSIDE = {                                                     # in the text of the function itself
    "shell": r"(?:^|[;&|\s])(?:local|declare|typeset)\s+-\w*[nrulaA]\w*(?=\s)[^\n]*|(?m:^[ \t]*(?:local\s+)?\w+\+=[^\n]*)|(?<=[;&|{])\s*(?:local\s+)?\w+\+=[^\n]*",
    "powershell": r"(?<!for)(?<!for )\(\s*(?:\(\s*)*(?:(?:\+\+|--)\s*\$\w+|\$\w+\s*(?:=|[-+*/%]=|\?\?=|\+\+|--))",
}
AGAIN = {
    "lua": r"(?m)(?:^|[;\s])(?!local\s)(?:[\w.]+\s*,\s*)*(?:\w+\s*[.:]\s*)*~~\s*(?:,\s*[\w.]+\s*)*=(?!=)(?!\s*(?:\{\s*\}|require\b))|\[\s*[\"']~~[\"']\s*\]\s*=(?!=)",
    "r": r"(?m)(?:^|[;{(])\s*~~\s*(?:<<?-|=(?!=))(?!\s*function\b)|[`\"']~~[`\"']\s*(?:<<?-|=(?!=))|->>?\s*[`\"']?~~\b",
    "ruby": r"\balias\s+:?[\"']?~~\b|\balias_method\W+~~\b|\bdefine(?:_singleton)?_method\W+~~\b|\b(?:undef|undef_method|remove_method)\W+~~\b|\bclass\s*<<[^\n]*(?:\n[^\n]*){0,40}?\bdef\s+~~\b",
    "julia": r"(?m)(?:^|;)\s*~~\s*\([^)\n]*\)[^=\n<>!]*=(?!=)|\bBase\s*\.\s*~~\b[^\n]*=(?!=)|\bimport\b[^\n]*\bas\s+~~\b|\busing\b[^\n]*\bas\s+~~\b",
    "fortran": r"(?im)^\s*use\b[^!]*?\b~~\s*=>|^\s*interface\s+~~\b|^\s*(?:procedure|external)\b[^\n]*\b~~\b|\b~~\s*=>",
    "perl": r"\buse\s+(?:subs|constant)\b[^;]*\b~~\b",
}
OVER = {                                                       # only for names that the language has: a method may be called abs too
    "php": r"(?<!public )(?<!private )(?<!protected )(?<!static )(?<!final )(?<!abstract )\bfunction\s+&?\s*~~\s*\(",
    "lua": r"\bfunction\s+\w+\s*[.:]\s*~~\b",
}
DEFINES = {
    "scheme": r"\(\s*(?:(?:define\*?|define-record-type|define-public|define-inlinable|set!)\s+[\s(]*|define-values\s+\((?:[^()\s]+\s+)*?)~~(?=[\s()])",
    "commonlisp": r"(?i)\(\s*(?:defun|defmacro|defgeneric|defmethod|define-compiler-macro|flet|labels|macrolet|setf|setq)\s+[\s(]*(?:[^\s()]*::?)?~~(?=[\s()])",
    "clojure": r"\(\s*(?:defn-?|def|defmacro|defmulti|defonce|declare|letfn)\s+[\s(\[]*(?:\^\S+\s+)*~~(?=[\s()\[])",
}
GAPS = {"blood": r"//[^\n]*", "php": r"//[^\n]*|#(?!\[)[^\n]*|/\*.*?\*/", "lua": r"--\[\[.*?\]\]|--[^\n]*", "ada": r"--[^\n]*", "scheme": r";[^\n]*|#\|.*?\|#", "commonlisp": r";[^\n]*|#\|.*?\|#", "clojure": r";[^\n]*", "fortran": r"![^\n]*", "vb": r"'[^\n]*",
        "postgresql": r"--[^\n]*|/\*.*?\*/", "plpgsql": r"--[^\n]*|/\*.*?\*/", "sql": r"--[^\n]*|/\*.*?\*/", "mysql": r"--[^\n]*|#[^\n]*|/\*(?!M?!).*?\*/", "pascal": r"//[^\n]*",
        "r": r"#[^\n]*", "perl": r"(?<![$@%\\])#[^\n]*", "ruby": r"#(?!\{)[^\n]*", "julia": r"#=.*?=#|#[^\n]*", "shell": r"(?<![\w$\{])#[^\n]*", "powershell": r"<#.*?#>|#[^\n]*"}
KEEP = {"vb": r"\"[^\"\n]*\"", "ada": r"\"[^\"\n]*\"|'.'", "commonlisp": r"\"(?:\\.|[^\"\\])*\"|#\\.", "scheme": r"\"(?:\\.|[^\"\\])*\"|#\\.", "clojure": r"\"(?:\\.|[^\"\\])*\"|\\."}
KEEP.update(dict.fromkeys(("postgresql", "plpgsql", "sql"), r"(?:[eE]'(?:\\.|''|[^'\\])*'|'(?:''|[^'])*'|\$(?P<q>\w*)\$.*?\$(?P=q)\$)"))


@lru_cache(maxsize=None)
def code(name, data):
    """The text without comments. The parser knows where they are: a sign in a text or a pattern begins none. Where it does not understand
    the file, only lines that are nothing but a comment are left out."""
    from .profiles import BY, DIALECTS
    from . import own
    from .check import parser
    if name not in DIALECTS and own.module(name) is None:
        root = parser(BY[name].grammar).parse(data).root_node
        if root.has_error:
            s = re.sub(r"(?m)^[ \t]*(?:#|//|--(?!\[)|!)[^\n]*", " ", data.decode("utf-8", "replace"))
        else:
            out, at = [], 0
            for n in walk(root):
                if "comment" in n.type and n.start_byte >= at:
                    out += [data[at:n.start_byte], b" "]
                    at = n.end_byte
            s = b"".join([*out, data[at:]]).decode("utf-8", "replace")
        return tidy(name, s.replace("\r\n", "\n"))
    s, keep = data.decode("utf-8", "replace").replace("\r\n", "\n"), KEEP.get(name, r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'")
    return tidy(name, re.sub(f"(?s)({keep})|{GAPS[name]}", lambda m: m[1] if m[1] is not None else " ", s))


def tidy(name, s):
    """The same words however they are spelled."""
    if name in ("ruby", "shell"):
        s = s.replace("\\\n", " ")
    if name == "powershell":
        s = re.sub(r"`(?=[A-Za-z])", "", s.replace("`\n", " "))
    if name == "commonlisp":
        s = re.sub(r"(?i)\b(?:cl|common-lisp)::?", "", s)
    return s.replace("clojure.core/", "") if name == "clojure" else s


@lru_cache(maxsize=None)
def found(name, table, data):
    looks = {"everywhere": EVERYWHERE, "here": HERE, "inside": INSIDE}[table].get(name)
    m = re.search(looks, code(name, data)) if looks else None
    return " ".join(m[0].split())[:60] if m else None


@lru_cache(maxsize=None)
def again(name, w, data, over):
    looks = "|".join(x for x in (AGAIN.get(name), over and OVER.get(name)) if x)
    m = re.search(looks.replace("~~", re.escape(w)), code(name, data)) if looks and w.encode() in data else None
    return " ".join(m[0].split())[:60] if m else None


@lru_cache(maxsize=None)
def defined(name, w, data):
    return len(re.findall(DEFINES[name].replace("~~", re.escape(w)), code(name, data)))


def check(p, f, texts, inner, mine, known):
    """Reasons why the names in a function may not mean what they seem to. `inner` is its text, `mine` its own variables, `known` the names
    that the language gives a meaning."""
    name = p.name
    if name == "sqlite":
        for w in sorted({w for w in re.findall(r"[:@$](\w+)", re.sub(r"--[^\n]*", "", f.data.decode("utf-8", "replace"))) if w not in mine and w.lower() in mine}):
            yield f":{w}: SQLite takes this for another parameter than :{w.lower()}. Write it in small letters"
    if name not in GAPS:
        return
    texts = list(dict.fromkeys([f.data, *texts]))
    for d in texts:
        if what := found(name, "everywhere", d):
            yield f"`{what}`: in this project a name or a rule of the language may mean something else"
            break
    if what := found(name, "here", f.data):
        yield f"`{what}`: this changes the rules of the language in this file"
    if what := found(name, "inside", inner):
        yield f"`{what}`: this is not read" + (": in PowerShell it is a part of what the function gives" if name == "powershell" else "")
    known = known | {k.split(".")[-1] for k in known}
    if name not in AGAIN and name not in DEFINES and name not in OVER:
        return
    for w in sorted(set(re.findall(r"[^\s()\[\]'\"`,;]+" if name in DEFINES else r"[A-Za-z_]\w*", code(name, inner))) - mine):
        if any(what := again(name, w, d, w in known) for d in texts):
            yield f"`{what}` gives {w} another meaning"
        if name in DEFINES and (many := sum(defined(name, w, d) for d in texts)) > (w not in known) and w != "define":
            yield f"{w} is given a meaning in {many} places" if many > 1 else f"{w} has a meaning of its own in this project, and is not the one of the language"
