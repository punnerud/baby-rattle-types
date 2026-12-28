"""The table of languages on the front page, from one list of what is asked of every language. `--check` fails if the page is not up to date.

The first ten are shown by tests for every language (cli/tests_languages.py, anyport/real.py). The rest is what ordinary code is made of
besides, and is counted only where a reader for it exists and is tested.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT)]
from anyport.profiles import ALL                                 # noqa: E402

SHOWN = {"own types with conditions": 6, "division and rest as the language does them": 6, "items of lists": 6, "overflow": 6, "loops": 6, "calls: all below is covered": 6,
         "strict files": 6, "merges by function": 6, "answers kept by fingerprint": 6, "run by the language's own compiler": 6}
MORE = {"text": 5, "decimals": 5, "records or structs": 5, "maps": 5, "methods of objects": 5, "caught errors": 5, "functions as values": 5, "in the language's own build": 5}
HAS = {"ada": ('text', 'records or structs'),
       "blood": ('text',),
       "c": ('records or structs', 'text'),
       "clojure": ('text', 'functions as values'),
       "cobol": ('decimals',),
       "commonlisp": ('functions as values',),
       "cpp": ('records or structs', 'text', 'methods of objects', 'caught errors', 'maps'),
       "csharp": ('records or structs', 'text', 'methods of objects', 'caught errors', 'maps', 'decimals'),
       "dart": ('records or structs', 'text', 'caught errors', 'maps'),
       "fortran": ('text', 'records or structs'),
       "go": ('records or structs', 'text', 'methods of objects', "in the language's own build", 'maps'),
       "java": ('records or structs', 'text', 'methods of objects', 'caught errors', 'maps', 'decimals'),
       "javascript": ('records or structs', 'text', 'methods of objects', 'caught errors', 'maps'),
       "julia": ('records or structs', 'text', 'maps'),
       "kotlin": ('records or structs', 'text', 'methods of objects', 'caught errors', 'maps', 'decimals'),
       "lua": ('text', 'records or structs'),
       "matlab": ('text',),
       "objc": ('text', 'records or structs'),
       "pascal": ('text', 'records or structs'),
       "perl": ('text',),
       "php": ('records or structs', 'text', 'methods of objects', 'caught errors', 'maps'),
       "powershell": ('text', 'maps', 'decimals'),
       "python": ('records or structs', 'text', 'maps', 'methods of objects', 'functions as values', 'caught errors', 'decimals'),
       "r": ('text',),
       "ruby": ('text', 'records or structs', 'caught errors', 'maps', 'decimals'),
       "rust": ('records or structs', 'text', 'methods of objects', 'maps'),
       "scala": ('records or structs', 'text', 'maps', 'decimals'),
       "scheme": ('text', 'functions as values'),
       "scratch": ('text',),
       "shell": ('text',),
       "sql": ('text', 'decimals'),
       "swift": ('records or structs', 'text', 'methods of objects', 'maps'),
       "typescript": ('records or structs', 'text', 'methods of objects', 'caught errors', 'maps'),
       "vb": ('text',),
       "zig": ('records or structs', 'text')}
ORDER = "javascript python java php csharp typescript cpp ruby c swift go r shell kotlin scala powershell dart objc rust sql matlab perl fortran pascal lua cobol vb julia commonlisp scheme clojure zig ada scratch blood".split()
# What a language and its standard library do not have cannot be missing here: it is left out of its 100%. Scratch has no files, records or maps, for one
LACKS = {"blood": ("decimals",), "c": ("decimals", "maps", "methods of objects", "caught errors"), "cobol": ("maps", "functions as values"), "commonlisp": ("decimals",), "cpp": ("decimals",), "dart": ("decimals",),
         "fortran": ("decimals", "maps", "caught errors"), "go": ("decimals", "caught errors"), "javascript": ("decimals",), "julia": ("decimals",), "lua": ("decimals",), "matlab": ("decimals",), "r": ("decimals",),
         "rust": ("decimals", "caught errors"), "scheme": ("decimals",), "scratch": ("decimals", "records or structs", "maps", "methods of objects", "caught errors", "functions as values", "in the language's own build"),
         "shell": ("decimals", "records or structs", "methods of objects", "caught errors", "functions as values"), "sql": ("maps", "methods of objects", "functions as values", "in the language's own build"),
         "typescript": ("decimals",), "zig": ("decimals", "caught errors")}
START, END = "<!-- languages: written by src/anyport/progress.py -->", "<!-- end -->"


def percent(p):
    """Of what the language itself has."""
    has, lacks = HAS.get(p.name, ()), LACKS.get(p.name, ())
    assert not {*has} & {*lacks}, p.name
    return 100 * (sum(SHOWN.values()) + sum(MORE[x] for x in has)) // (100 - sum(MORE[x] for x in lacks))


def table():
    by = {p.name: p for p in ALL}
    assert sorted(by) == sorted(ORDER) and sum(SHOWN.values()) + sum(MORE.values()) == 100
    # neural networks: a "language" that is written to and not read. Of the ten above, what holds for it
    neural = sum(SHOWN[x] for x in ("own types with conditions", "division and rest as the language does them", "overflow", "loops", "calls: all below is covered",
                                    "answers kept by fingerprint", "run by the language's own compiler"))
    lines = [f"{i}. [{by[n].title}](lang/{n}/README.md) {percent(by[n])}%" for i, n in enumerate(ORDER, 1)]
    return START + "\n" + "\n".join([*lines, f"{len(lines) + 1}. [Neural networks](lang/neural/README.md) {neural}%"]) + "\n" + END


def main(argv):
    page = ROOT.parent / "README.md"
    s = page.read_text(encoding="utf-8")
    new = s[:s.index(START)] + table() + s[s.index(END) + len(END):]
    missing = [n for n in ORDER if not (ROOT.parent / "lang" / n / "README.md").is_file()]
    if missing:
        print("no page for", ", ".join(missing))
        return 1
    if "--check" in argv:
        print("up to date" if s == new else "README.md is not what progress.py writes")
        return s != new
    page.write_text(new, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
