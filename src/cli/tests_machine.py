"""baby build: the machine code must give the answers of the tree that was proved, and what may not be compiled is refused.

    python3 cli/tests_machine.py            SEED=1 MANY=150

For every language its examples and the probes of real.py (which compares the same trees with the language's own compiler), and random functions
with nested loops, lists, shifts and widths. All that can be read is compiled here, proved or not, and called where the tree has no fault: there a
proof would say just that. Everything is built twice, once with the C compiler watching for whatever C leaves undefined.
"""
import contextlib
import ctypes
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SRC), str(SRC / "cli")]
from anyport import check, cli, lower, machine, meaning, pick, real     # noqa: E402
from anyport.profiles import ALL, BY                              # noqa: E402

FAILED = []
CT = {"i8": ctypes.c_int8, "i16": ctypes.c_int16, "i32": ctypes.c_int32, "i64": ctypes.c_int64, "u8": ctypes.c_uint8, "u16": ctypes.c_uint16, "u32": ctypes.c_uint32, "u64": ctypes.c_uint64, "bool": ctypes.c_bool}


def lowered(p, path, text):
    """Program of every function that is read, proved or not, and its trees."""
    c = check.Checked(p, [(path, text.encode())], check.Project(), lambda u, tree: {"too_large": False, "sites": []})
    c.run()
    f, by = c.files[0], {u.name: u for u in c.units if u.tree is not None}
    units = {c.unit(f, g): (by[c.unit(f, g)], g.sig, g) for g in f.functions if g.sig and c.unit(f, g) in by}
    return units, {n: u.tree for n, u in by.items()}


def inputs(p, sig, rnd):
    xs = [real.value(p, t, rnd) for _, t in sig.params]
    names = [q for q, _ in sig.params]
    for q, size in sig.sizes.items():
        if type(size) is str:
            xs[names.index(size)] = len(xs[names.index(q)])
        else:
            xs[names.index(q)] += [real.value(p, dict(sig.params)[q][1], rnd) for _ in range(size - len(xs[names.index(q)]))]
    return xs


def library(units, stem):
    prog = machine.Program(stem, units, machine.C())
    return prog, prog.order_of(), machine.to_c(prog, stem)[0]


def compare(p, path, text, seed, many, watch=True, say=None):
    """(functions compiled, answers compared, {function: why not})"""
    units, trees = lowered(p, path, text)
    prog, done, code = library(units, Path(path).stem)
    why = {prog.shown(u): e.why for u, e in prog.why.items()}
    if not done:
        return 0, 0, why
    rnd, compared = random.Random(seed), 0
    with tempfile.TemporaryDirectory() as d:
        lib = Path(d) / ("t.dll" if sys.platform == "win32" else "t.so")
        machine.make(code, lib, "library")
        so = ctypes.CDLL(str(lib))
        lines = []
        for u in done:
            f, wrong = prog.done[u], 0
            fn = getattr(so, prog.outer(u))
            fn.restype = CT.get(f.out_type)
            for turn in range(many):
                xs = inputs(p, f.sig, rnd)
                if turn < len(real.EDGES) and [t[0] for _, t in f.sig.params] == ["int", "int"]:
                    lo, hi = real.ends(p, f.sig.params[0][1])
                    xs = [{"lo": lo, "hi": hi}.get(x, x) for x in real.EDGES[turn]]
                kept = [list(x) if isinstance(x, list) else x for x in xs]
                if any(not (r[0] <= x <= r[1]) for x, (_, t, s, r) in zip(xs, f.params) if t[0] != "list" and s != "bool"):
                    continue
                try:
                    want = meaning.Run(trees, 20_000).call(u, kept)
                except meaning.Fault:
                    continue
                given, lists = [], []
                for x, (_, t, s, _) in zip(xs, f.params):
                    if t[0] == "list":
                        a = (CT[s] * len(x))(*x)
                        lists.append(a)
                        given += [a, ctypes.c_int64(len(x))]
                    else:
                        given.append(CT[s](x))
                got = fn(*given)
                after = [list(a) for a in lists]
                compared += 1
                if got != want or after != [x for x in kept if isinstance(x, list)]:
                    wrong += 1
                    if wrong < 3:
                        FAILED.append(f"{p.name} {Path(path).name}: {prog.shown(u)}({xs}) is {got}, and the tree says {want}")
                lines.append((u, xs))
        if watch and sys.platform != "win32":                  # the same calls again, one after another, with every rule of C watched
            calls = [f"{prog.shown(u)}" for u, _ in lines]
            w = prog.w
            body = []
            for k, (u, xs) in enumerate(lines[:4000]):
                args = []
                for x, (_, t, s, _) in zip(xs, prog.done[u].params):
                    if t[0] == "list":
                        body.append(f"{{ static {w.type(s)} l{k}_{len(args)}[] = {{{', '.join(str(int(v)) for v in x) or 0}}};")
                        args.append(f"l{k}_{len(args)}, {len(x)}")
                        continue
                    args.append(str(x).lower() if s == "bool" else w.literal(x, "u64" if s == "u64" else "i64"))
                body.append(f"(void){prog.outer(u)}({', '.join(args)});" + "}" * sum(t[0] == "list" for _, t, _, _ in prog.done[u].params))
            src = Path(d) / "w.c"
            src.write_text(code + "\nint main(void) {\n" + "\n".join(body) + "\nreturn 0;\n}\n")
            r = subprocess.run([machine.compiler(), "-O1", "-std=gnu11", "-w", "-fsanitize=undefined", "-fno-sanitize-recover=undefined", "-o", str(Path(d) / "w"), str(src)], capture_output=True, text=True)
            if r.returncode:
                FAILED.append(f"{p.name} {Path(path).name}: {r.stderr[-400:]}")
            else:
                r = subprocess.run([str(Path(d) / "w")], capture_output=True, text=True)
                if r.returncode:
                    FAILED.append(f"{p.name} {Path(path).name}: C leaves this undefined: {r.stderr[:400]}")
    return len(done), compared, why


def by_rattle(many=12):
    """The examples and the rules of every language, built by Rattle's compiler."""
    try:
        machine.rattle_compiler()
    except machine.Cannot:
        print("NOT RUN: Rattle's compiler is not here")
        return
    for p in ALL:
        if p.name == "neural":
            continue
        rnd, total, before = random.Random(3), 0, len(FAILED)
        folder = real.LANG / p.name / "examples"
        files = [(str(f), f.read_text(encoding="utf-8")) for f in sorted(folder.glob("*.*")) if check.language_of(str(f), f.read_bytes()) is p and f.stem.lower() in ("fares", "stock")]
        for path, text in [*files, (str(folder / f"probe{p.ext[0]}"), real.probes(p))]:
            units, trees = lowered(p, path, text)
            prog = machine.Program(Path(path).stem, units, machine.Rattle())
            calls, want = [], []
            for u in prog.order_of():
                f = prog.done[u]
                for _ in range(many * (f.out_type is not None)):
                    xs = inputs(p, f.sig, rnd)
                    if any(not (r[0] <= x <= r[1]) for x, (_, t, s, r) in zip(xs, f.params) if t[0] != "list" and s != "bool"):
                        continue
                    try:
                        v = meaning.Run(trees, 20_000).call(u, [list(x) if isinstance(x, list) else x for x in xs])
                    except meaning.Fault:
                        continue
                    calls.append((prog.shown(u), xs))
                    want.append(str(v).lower() if f.out_type == "bool" else str(v))
            if not calls:
                continue
            with tempfile.TemporaryDirectory() as d:
                try:
                    machine.make_rattle(machine.to_rattle(prog, Path(path).name, calls), Path(d) / "t")
                except machine.Cannot as e:
                    FAILED.append(f"{p.name} {Path(path).name} by Rattle: {e.why}")
                    continue
                r = subprocess.run([str(Path(d) / "t")], capture_output=True, text=True)
            got = r.stdout.split()
            total += len(got)
            if r.returncode or got != want:
                wrong = next(((c, w, g) for c, w, g in zip(calls, want, got) if w != g), r.stderr[-300:])
                FAILED.append(f"{p.name} {Path(path).name} by Rattle: {wrong}")
        print(f"{'FAIL' if len(FAILED) > before else 'ok  '} {p.title} by Rattle: {total} answers are the tree's", flush=True)


def by_way(way):
    """The examples and the rules of every language as programs of Rust or Blood, run as anybody would."""
    try:
        pick.TOOL[way]()
    except machine.Cannot as e:
        print(f"NOT RUN: by {pick.TITLE[way]}: {e.why}")
        return
    for p in ALL:
        if p.name == "neural":
            continue
        total, before, left = 0, len(FAILED), set()
        folder = real.LANG / p.name / "examples"
        files = [(str(f), f.read_text(encoding="utf-8")) for f in sorted(folder.glob("*.*")) if check.language_of(str(f), f.read_bytes()) is p and f.stem.lower() in ("fares", "stock")]
        for path, text in [*files, (str(folder / f"probe{p.ext[0]}"), real.probes(p))]:
            units, _ = lowered(p, path, text)
            prog = machine.Program(Path(path).stem, units, machine.WRITERS[way]())
            if not prog.order_of():
                continue
            left |= {e.why for e in prog.why.values() if "128 bits" in e.why}
            with tempfile.TemporaryDirectory() as d:
                exe = Path(d) / ("t.exe" if sys.platform == "win32" else "t")
                try:
                    pick.make(way, pick.text(way, prog), exe)
                except machine.Cannot as e:
                    FAILED.append(f"{p.name} {Path(path).name} by {way}: {e.why}")
                    continue
                for args, want in pick.questions(prog):
                    total += 1
                    if (got := pick.run(exe, args)) is None or got[0] != want:
                        FAILED.append(f"{p.name} {Path(path).name} by {way}: {args} is {got}, and the tree says {want}")
                        break
        print(f"{'FAIL' if len(FAILED) > before else 'ok  '} {p.title} by {pick.TITLE[way]}: {total} answers are the tree's" + ("; some need 128 bits" if left and way == "blood" else ""), flush=True)


def picking():
    """--with auto: the ways are tested against the tree, one that is wrong is left out, and what is known is not built again."""
    def expect(what, ok, got=""):
        print(f"{'ok  ' if ok else 'FAIL'} {what}", flush=True)
        if not ok:
            FAILED.append(f"{what}: {got}")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "loop.py"
        path.write_text("# baby: (n: 1 <= self <= 3000000) -> 0 <= self <= 96\ndef f(n):\n    t = 0\n    i = 1\n    while i <= n:\n        t = (t * 7 + i) % 97\n        i += 1\n    return t\n")
        ways = [w for w in ("c", "rust", "blood") if not missing(pick.TOOL[w])]
        exe, found, _ = pick.choose(str(path), cli.Judge({"--no-cache": True}), pick.WAYS, home=str(Path(d) / "k"))
        expect(f"auto chose {found['chosen']}", exe.is_file() and all("seconds" in found["ways"][w] or "slower" in found["ways"][w]["out"] for w in ways), found)
        made, pick.make = pick.make, None
        try:
            again = pick.choose(str(path), cli.Judge({"--no-cache": True}), pick.WAYS, home=str(Path(d) / "k"))
            expect("the second time nothing is built", again[1].get("again") and again[0] == exe, again)
        finally:
            pick.make = made
        _, found, _ = pick.choose(str(path), cli.Judge({"--no-cache": True}), ("c",), [["f", "1000"]], home=str(Path(d) / "k"))
        expect("--try", found["timed"] == ["f 1000"], found)
        for args in (["f", "0"], ["g", "1"]):
            try:
                got = pick.choose(str(path), cli.Judge({"--no-cache": True}), ("c",), [args], home=str(Path(d) / "k"))
            except machine.Cannot as e:
                got = e.why
            expect(f"--try {args} is refused", "does not take it" in got, got)
        other, bad = Path(d) / "other.rb", Path(d) / "bad.js"      # the same function in two more languages
        other.write_text("# baby: (n: 1 <= self <= 3000000) -> 0 <= self <= 96\ndef f(n)\n  t = 0\n  i = 1\n  while i <= n\n    t = (t * 7 + i) % 97\n    i += 1\n  end\n  t\nend\n")
        bad.write_text("// baby: (n: 1 <= self <= 3000000) -> 0 <= self <= 96\nfunction f(n) {\n  let t = 0;\n  let i = 1;\n  while (i <= n) {\n    t = (t * 7 + i) % 97;\n    i += 1;\n  }\n  return t;\n}\n")
        made, pick.make = pick.make, None
        asked = pick.questions
        try:
            got = pick.choose(str(other), cli.Judge({"--no-cache": True}), pick.WAYS, home=str(Path(d) / "k"))
            expect("Ruby takes what was built from Python", got[1].get("shared") and got[0] == exe, got)
            got = pick.choose(str(other), cli.Judge({"--no-cache": True}), pick.WAYS, home=str(Path(d) / "k"))
            expect("and then knows it", got[1].get("again") and not got[1].get("shared"), got)
            pick.questions = lambda program: [(a, ["-1"]) for a, _ in asked(program)]
            try:
                got = pick.choose(str(bad), cli.Judge({"--no-cache": True}), pick.WAYS, home=str(Path(d) / "k"))
            except machine.Cannot as e:
                got = e.why
            expect("what is there is not taken when it is wrong for this language", "WRONG" in got, got)
        finally:
            pick.make, pick.questions = made, asked
        if "rust" in ways:
            write, pick.text = pick.text, lambda way, prog: write(way, prog).replace("97", "89") if way == "rust" else write(way, prog)
            try:
                _, found, _ = pick.choose(str(path), cli.Judge({"--no-cache": True}), ("c", "rust"), home=str(Path(d) / "k2"))
                expect("a compiler that gives a wrong answer is left out", found["chosen"] == "c" and "WRONG" in found["ways"]["rust"].get("out", ""), found)
            finally:
                pick.text = write


def missing(tool):
    """Why this compiler cannot be used, or None."""
    try:
        tool()
    except machine.Cannot as e:
        return e.why
    return None


def languages(many):
    for p in ALL:
        if p.name in ("neural",):
            continue
        folder = real.LANG / p.name / "examples"
        files = [(str(f), f.read_text(encoding="utf-8")) for f in sorted(folder.glob("*.*")) if check.language_of(str(f), f.read_bytes()) is p and f.stem.lower() in ("fares", "stock")]
        try:
            files.append((str(folder / f"probe{p.ext[0]}"), real.probes(p)))
        except (KeyError, FileNotFoundError):
            pass
        done = total = 0
        why = {}
        for path, text in files:
            a, b, w = compare(p, path, text, 1, many)
            done, total, why = done + a, total + b, {**why, **w}
        bad = any(x.startswith(p.name + " ") for x in FAILED)
        print(f"{'FAIL' if bad else 'ok  '} {p.title}: {done} functions compiled, {total} answers are the tree's" + (f"; not compiled: {len(why)}" if why else ""), flush=True)
        if os.environ.get("WHY"):
            for k, v in why.items():
                print("        ", k, ":", v)


# ---------------------------------------------------------------- random functions, in Java and Go: they go round, and in Go they are 64 bits wide

def random_function(rnd, i, go):
    ints, longs = ["a", "b"], [] if go else ["w"]
    fresh = [0]

    def atom(wide):
        return rnd.choice([*ints, *ints, *(longs if wide else []), str(rnd.choice([0, 1, 2, 3, 7, 10, 255, 1103, 65536, 2147483647]))] + ["xs[0]"] * (rnd.random() < 0.2) + ["len(xs)" if go else "xs.length"] * (rnd.random() < 0.2))

    def e(depth, wide=False):
        if depth <= 0 or rnd.random() < 0.2:
            return atom(wide)
        op = rnd.choice(["+", "-", "*", "+", "-", "*", "/", "%", "&", "|", "^", "<<", ">>", "min", "abs"])
        x = e(depth - 1, wide)
        if op in ("/", "%"):
            return f"({x} {op} {rnd.choice([1, 2, 3, 7, 16, 1000003, -5, -1]) if not go or rnd.random() < 0.5 else rnd.choice([3, 8])})"
        if op in ("<<", ">>"):
            return f"({x} {op} {rnd.randint(0, 31)})"
        if op == "min":
            return f"{'' if go else 'Math.'}{rnd.choice(['min', 'max'])}({x}, {e(depth - 1, wide)})"
        if op == "abs":
            return f"(-({x}))"
        return f"({x} {op} {e(depth - 1, wide)})"

    def c():
        one = f"{e(1)} {rnd.choice(['<', '<=', '>', '>=', '==', '!='])} {e(1)}"
        return one if rnd.random() < 0.7 else f"({one}) {rnd.choice(['&&', '||'])} {'!' if rnd.random() < 0.3 else ''}({e(1)} {rnd.choice(['<', '>=', '!='])} {e(1)})"

    def block(depth, loop, pad):
        out = []
        for _ in range(rnd.randint(1, 3)):
            kind = rnd.choice(["set", "set", "set", "if", "for", "while", "store", "leave"])
            if depth <= 0 and kind in ("if", "for", "while"):
                kind = "set"
            if kind == "set":
                x = rnd.choice([y for y in [*ints, *longs] if not y.startswith("k")])
                out.append(f"{pad}{x} {rnd.choice(['=', '=', '+=', '-=', '*='])} {e(2, x in longs)};")
            elif kind == "store":
                out.append(f"{pad}if ({'len(xs)' if go else 'xs.length'} > 1) {{\n{pad}  xs[{rnd.choice(['0', '1'])}] = {e(1)};\n{pad}}}")
            elif kind == "leave":
                if loop and rnd.random() < 0.6:
                    out.append(f"{pad}if ({c()}) {{\n{pad}  {rnd.choice(['break', 'continue'])};\n{pad}}}")
            elif kind == "if":
                other = f" else {{\n{block(depth - 1, loop, pad + '  ')}\n{pad}}}" if rnd.random() < 0.5 else ""
                out.append(f"{pad}if ({c()}) {{\n{block(depth - 1, loop, pad + '  ')}\n{pad}}}{other}")
            else:
                fresh[0] += 1
                k = f"k{fresh[0]}"
                ints.append(k)
                start, n = rnd.choice([0, 1, -3]), rnd.choice([3, 5, 12])
                inner = block(depth - 1, True, pad + "  ")
                ints.remove(k)
                if kind == "for":
                    out.append(f"{pad}for {'' if go else '('}{'' if go else 'int '}{k} {':=' if go else '='} {start}; {k} < {n}; {k}++{'' if go else ')'} {{\n{inner}\n{pad}}}")
                else:
                    out.append(f"{pad}{'' if go else 'int '}{k} {':=' if go else '='} {start};\n{pad}{'for' if go else 'while'} {'' if go else '('}{k} < {n}{'' if go else ')'} {{\n{pad}  {k} += {rnd.choice([1, 2])};\n{inner}\n{pad}}}")
        return "\n".join(out) or f"{pad}{rnd.choice(['a', 'b'])} = {e(2)};"
    body = block(3, False, "  ")
    lines = "// baby: (a: int, b: -1000 <= self <= 1000, xs: [-50 <= self <= 50; 1]) -> int\n"
    if go:
        import re
        body = re.sub(r"if \((.*)\) \{(?=\n)", r"if \1 {", body).replace(";\n", "\n").rstrip(";")
        return f"{lines}func f{i}(a int, b int, xs []int) int {{\n{body}\n  return a - b\n}}\n"
    return f"{lines}static int f{i}(int a, int b, int[] xs) {{\n  long w = 5;\n{body}\n  return a - b + (int) w;\n}}\n"


def fuzz(seed, many):
    for name, go in (("java", False), ("go", True)):
        done = total = 0
        why = {}
        for part in range(0, many, 25):                        # one file for so many
            rnd = random.Random(f"{seed}-{name}-{part}")
            some = [random_function(rnd, i, go) for i in range(25)]
            text = "package probe\n\n" + "\n".join(some) if go else "class Probe {\n" + "\n".join(some) + "}\n"
            a, b, w = compare(BY[name], f"Probe{BY[name].ext[0]}", text, seed, 30)
            done, total = done + a, total + b
            for x in w.values():
                why[x[:70]] = why.get(x[:70], 0) + 1
        bad = any(f"{name} Probe" in x for x in FAILED)
        print(f"{'FAIL' if bad else 'ok  '} random {BY[name].title}: {done} of {many} functions compiled, {total} answers are the tree's; not: {dict(sorted(why.items(), key=lambda x: -x[1])[:4])}", flush=True)
        if done < many // 4:
            FAILED.append(f"only {done} of {many} random functions in {name} were compiled")


# ---------------------------------------------------------------- the border, and what is refused

BORDER = """type Percent = 0 <= self <= 100
# baby: (base: 0 <= self <= 1000000, off: 0 <= self <= 100) -> 0 <= self <= 1000000
def fare(base, off):
    return base * (100 - off) // 100

# baby: (total: int, people: int) -> int
def split(total, people):
    return total // people

# baby: (a: int, b: int) -> int
def product(a, b):
    return a * b

# baby: (xs: [0 <= self <= 9; 1]) -> int
def total(xs):
    n = 0
    for x in xs:
        n += x
    return n

# baby: (name: text) -> bool
def known(name):
    return name == "x"
""".split("\n", 1)[1]


def border():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "shop.py"
        path.write_text(BORDER)
        exe = Path(d) / ("shop.exe" if sys.platform == "win32" else "shop")
        run = lambda *a: subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv.pop(1)); from anyport.cli import main; sys.exit(main(sys.argv[1:]))", str(SRC), *a], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(SRC / "cli")})
        r = run("build", str(path), "--out", str(exe))
        expect("what is not proved or does not fit is said, and the rest is built", r.returncode == 1 and exe.is_file() and all(x in r.stderr for x in ("split", "product", "known")) and "fare" not in r.stderr, r.stdout + r.stderr)
        ask = lambda *a: subprocess.run([str(exe), *a], capture_output=True, text=True)
        expect("it runs", ask("fare", "1000", "20").stdout == "800\n", ask("fare", "1000", "20"))
        expect("a list", ask("total", "1,2,9").stdout == "12\n", ask("total", "1,2,9"))
        for args in (("fare", "1000", "101"), ("fare", "-1", "5"), ("total", ""), ("total", "1,10"), ("fare", "x", "1"), ("split", "1", "0"), ("fare", "99999999999999999999", "1")):
            r = ask(*args)
            expect(f"{args} is stopped at the border", r.returncode in (2, 3) and not r.stdout and r.stderr, r)
        r = run("call", str(path), "fare", "1000", "20")
        expect("baby call", r.returncode == 0 and r.stdout == "800\n", r)
        r = run("call", str(path), "fare", "1000", "101")
        expect("baby call at the border", r.returncode == 1 and "off" in r.stderr, r)
        r = run("call", str(path), "split", "1", "2")
        expect("baby call of one that is not proved", r.returncode == 1 and "not proved" in r.stderr, r)
        try:
            machine.rattle_compiler()
        except machine.Cannot:
            print("NOT RUN: with Rattle's compiler, which is not here")
        else:
            other = Path(d) / "by-rattle"
            r = run("build", str(path), "--with", "rattle", "--out", str(other))
            expect("built by Rattle", r.returncode == 1 and other.is_file(), r)
            for args in (("fare", "1000", "20"), ("total", "1,2,9"), ("fare", "1000", "101"), ("fare", "-1", "5"), ("total", ""), ("total", "1,10"), ("fare", "x", "1"), ("split", "1", "0"), ("fare", "99999999999999999999", "1")):
                a, b = ask(*args), subprocess.run([str(other), *args], capture_output=True, text=True)
                expect(f"{args}: the same by Rattle", (a.returncode, a.stdout) == (b.returncode, b.stdout), (a, b))
        for name in ("shop.c", "shop.rt"):
            r = run("build", str(path), "--out", str(Path(d) / name))
            expect(name, r.returncode == 1 and "fare" in (Path(d) / name).read_text(), r)
        expect("a header beside the C", "shop_fare(int64_t" in (Path(d) / "shop.h").read_text() if (Path(d) / "shop.h").is_file() else False, "")


def expect(what, holds, seen):
    print(f"{'ok  ' if holds else 'FAIL'} {what}", flush=True)
    if not holds:
        FAILED.append(f"{what}: {str(seen)[:500]}")


def main():
    try:
        machine.compiler()
    except machine.Cannot as e:
        print("NOT RUN:", e.why)
        return 0
    seed, many = int(os.environ.get("SEED", "1")), int(os.environ.get("MANY", "150"))
    parts = os.environ.get("PARTS", "languages rust blood rattle pick fuzz border").split()
    if "languages" in parts:
        languages(int(os.environ.get("TURNS", "80")))
    for way in ("rust", "blood"):
        if way in parts:
            by_way(way)
    if "pick" in parts:
        picking()
    if "rattle" in parts:
        by_rattle()
    if "fuzz" in parts:
        fuzz(seed, many)
    if "border" in parts:
        border()
    for f in FAILED[:12]:
        print("FAIL", f[:700])
    print(f"{len(FAILED)} failure(s)")
    return bool(FAILED)


if __name__ == "__main__":
    sys.exit(main())
