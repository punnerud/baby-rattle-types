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
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SRC), str(SRC / "cli")]
from anyport import check, cli, lower, machine, meaning, pick, real, translate     # noqa: E402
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


OTHERWISE = [0]                                               # answers of functions that were written in another way than the plain one


SPLIT = [0, 0]                                                 # functions with a loop that is split over several cores, and their answers


def library(units, stem, style=None, cores=False):
    prog = machine.Program(stem, units, machine.C(), style, cores)
    return prog, prog.order_of(), ("#define BABY_EAGER             // several cores for every loop, however short\n" if cores else "") + machine.to_c(prog, stem)[0]


def compare(p, path, text, seed, many, watch=True, say=None):
    """(functions compiled, answers compared, {function: why not}), in every way that the tree can be written"""
    units, trees = lowered(p, path, text)
    plain = machine.Program("x", units, machine.C())
    out, seen = compare_by(p, path, units, trees, seed, many, watch), {tuple(plain.closure(u) for u in plain.order_of())}
    for st in machine.STYLES[1:]:
        style = {plain.shown(u): st for u in units}
        prog = machine.Program("x", units, machine.C(), style)
        if (said := tuple(prog.closure(u) for u in prog.order_of())) in seen:
            continue
        if prog.order_of() != plain.order_of():
            FAILED.append(f"{p.name} {Path(path).name}, {st}: not the same functions are compiled")
        seen.add(said)
        OTHERWISE[0] += compare_by(p, path, units, trees, seed, max(4, many // 2), watch, style)[1]
    if sys.platform != "win32":
        for st in ("plain", "late"):                           # each split loop by three cores, however short it is
            style = {plain.shown(u): st for u in units}
            prog = machine.Program("x", units, machine.C(), style, True)
            if any(prog.split(u) for u in prog.order_of()) and (said := tuple(prog.closure(u) for u in prog.order_of())) not in seen:
                seen.add(said)
                if prog.order_of() != plain.order_of():
                    FAILED.append(f"{p.name} {Path(path).name}, over several cores: not the same functions are compiled")
                SPLIT[0] += sum(prog.split(u) for u in prog.order_of()) if st == "plain" else 0
                SPLIT[1] += compare_by(p, path, units, trees, seed, max(4, many // 2), watch, style, True)[1]
    return out


def compare_by(p, path, units, trees, seed, many, watch, style=None, cores=False):
    prog, done, code = library(units, Path(path).stem, style, cores)
    os.environ["BABY_CORES"] = "3"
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
                        FAILED.append(f"{p.name} {Path(path).name}: {prog.shown(u)}({xs}){f' ({style[prog.shown(u)]})' if style else ''} is {got}, and the tree says {want}")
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
            for kind, what in (("undefined", "C leaves this undefined"), *([("thread", "two cores at the same number")] if cores else [])):
                r = subprocess.run([machine.compiler(), "-O1", "-std=gnu11", "-w", f"-fsanitize={kind}", *(["-fno-sanitize-recover=undefined"] if kind == "undefined" else []), "-pthread", "-o", str(Path(d) / "w"), str(src)], capture_output=True, text=True)
                if r.returncode:
                    FAILED.append(f"{p.name} {Path(path).name}: {r.stderr[-400:]}")
                    continue
                r = subprocess.run([str(Path(d) / "w")], capture_output=True, text=True)
                if r.returncode or "WARNING" in r.stderr:
                    FAILED.append(f"{p.name} {Path(path).name}: {what}: {r.stderr[:600]}")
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
            pick.make = made                                   # it may build another one, if it was not sure of the times: that is as wrong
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


LISTS = """// baby: (xs: [0 <= self <= 1000]) -> 0 <= self <= 1000000
fn total(xs: &[i64]) -> i64 {
    let mut t: i64 = 0;
    for i in 0..xs.len() {
        t = (t + xs[i]) % 1000001;
    }
    t
}

// baby: (xs: [0 <= self <= 1000; 2], a: 0 <= self <= 1000, up: bool) -> bool
fn put(xs: &mut [i32], a: i32, up: bool) -> bool {
    if up { xs[0] = a; } else { xs[1] = a / 2; }
    a > 500
}

// baby: (n: 0 <= self <= 100000) -> 0 <= self <= 96
fn turns(n: i32) -> i32 {
    let mut t: i32 = 0;
    let mut i: i32 = 1;
    while i <= n {
        t = (t * 7 + i) % 97;
        i += 1;
    }
    t
}
"""


def mixing():
    """C, Rust and Blood in one program, whoever does what; functions of several languages in one; and what is known of a function is used in another file."""
    here = [w for w in ("gcc", "clang", "rust", "blood") if not missing(pick.TOOL[w])]
    judge = cli.Judge({"--no-cache": True})
    with tempfile.TemporaryDirectory() as d:
        path, home = Path(d) / "lists.rs", Path(d) / "k"
        path.write_text(LISTS)
        home.mkdir()
        units = machine.units_of(str(path), judge)[0]
        programs = {w: pick.written(w, units) for w in ("c", *here)}
        names = [programs["c"].shown(u) for u in programs["c"].order_of()]
        expect("all of them are built", sorted(names) == ["put", "total", "turns"], (names, programs["c"].why))
        asked = pick.questions(programs["c"])
        for k in range(len(here) + 1) if here else ():         # each function by each compiler
            parts = {f: w for j, f in enumerate(names) if (w := ["c", *here][(j + k) % (len(here) + 1)]) != "c"}
            said = pick.right(pick.kept("mix", pick.mixed(programs, parts), home), asked)
            expect(f"in one program: {parts}, and C the rest", said is None and len(asked) > 20, said)
            style = {f: machine.STYLES[(j + k) % len(machine.STYLES)] for j, f in enumerate(names)}
            said = pick.right(pick.kept("mix", pick.mixed({w: pick.written(w, units, style) for w in programs}, parts), home), asked)
            expect(f"the same, written as {style}", said is None, said)
        for w in here:
            for st in machine.STYLES[1:]:
                said = pick.right(pick.kept(w, pick.text(w, pick.written(w, units, {f: st for f in names})), home), asked)
                expect(f"all of them by {pick.TITLE[w]}, {pick.SAID[st]}", said is None, said)
            for st in machine.STYLES:                          # with C alone: what one compiler's library brings must not hide what another lacks
                said = pick.right(pick.kept("mix", pick.mixed({x: pick.written(x, units, {f: st for f in names}) for x in ("c", w)}, {f: w for f in names}), home), asked)
                expect(f"C and {pick.TITLE[w]} alone in one program, {st}", said is None, said)
        late = "\n".join(pick.written("c", units, {f: "late" for f in names}).closure(u) for u in programs["c"].order_of())
        expect("the remainder of the sum over a list waits, and the one that is looked at does not", late.count("t_ = (t_ + ") == 1 and "* 7" in late, late)
        for w in ("rust", "blood"):
            if w not in here:
                print(f"NOT RUN: a part by {pick.TITLE[w]}, whose compiler is not here")

        files = {"a.py": "# baby: (n: 0 <= self <= 1000) -> 0 <= self <= 2000\ndef twice(n):\n    return n + n\n",
                 "b.rb": "# baby: (n: 0 <= self <= 1000) -> 0 <= self <= 3000\ndef thrice(n)\n  n * 3\nend\n",
                 "c.go": "package p\n\n// baby: (n: 0 <= self <= 1000) -> 0 <= self <= 500\nfunc half(n int) int {\n\treturn n / 2\n}\n",
                 "d.js": "// baby: (n: 0 <= self <= 1000) -> 0 <= self <= 1000\nfunction half(n) {\n  return n;\n}\n"}
        for n, t in files.items():
            (Path(d) / n).write_text(t)
        at = lambda *n: [str(Path(d) / x) for x in n]
        exe, found, refused = pick.choose(at("a.py", "b.rb", "c.go"), judge, ("c",), home=str(home))
        got = [pick.run(exe, a)[0] for a in (["twice", "21"], ["thrice", "5"], ["half", "9"])]
        expect("Python, Ruby and Go in one program", got == [["42"], ["15"], ["4"]] and not refused, (got, refused))
        try:
            got = pick.choose(at("a.py", "c.go", "d.js"), judge, ("c",), home=str(home))
        except machine.Cannot as e:
            got = e.why
        expect("two of one name are refused", "half is in" in got and "c.go" in got and "d.js" in got, got)
        _, found, _ = pick.choose(at("b.rb", "a.py"), judge, ("c",), home=str(home))
        expect("what each function took is known in another program", found["new"] == 0 or not all(found["sure"]), found)

        if here:                                               # as if one of them were much faster at one function
            w, real_time, short, pick.SHORT = here[0], pick.Speeds.time, pick.SHORT, -1
            pick.Speeds.time = lambda self, args, exes, wait, core=None: ({x: (0.001 if (x[0] == w) == (args[0] == "turns") else 0.01, 9) for x in exes}, "fast")
            try:
                exe, found, _ = pick.choose(str(path), judge, ("c", w), home=str(Path(d) / "k3"))
            finally:
                pick.Speeds.time, pick.SHORT = real_time, short
            expect(f"{pick.TITLE[w]} does what it is faster at, and C the rest", found["chosen"] == "mix" and found["parts"] == {"turns": w} and pick.right(exe, asked) is None, found)
            if len(here) > 1:                                  # one is clearly ahead at one function, and another a little at each of them, which is more in all
                x, pick.SHORT = here[1], -1
                pick.Speeds.time = lambda self, args, exes, wait, core=None: ({y: ({x: (0.0131, 0.0098), w: (0.0120, 0.0108)}.get(y[0], (0.0145, 0.0108))[args[0] != "turns"], 9) for y in exes}, "fast")
                try:
                    _, got, _ = pick.choose(str(path), judge, ("c", w, x), home=str(Path(d) / "k4"))
                finally:
                    pick.Speeds.time, pick.SHORT = real_time, short
                expect("one compiler alone is taken where it does as well as all of them together", got["chosen"] == x, got)
            made, pick.make = pick.make, None
            try:
                again = pick.choose(str(path), judge, ("c", w), home=str(Path(d) / "k3"))
                expect("and that is kept", again[0] == exe and again[1].get("again"), again)
            finally:
                pick.make = made


APART = """
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 6000000
fn yes_plain(n: i64) -> i64 { let mut t: i64 = 0; let mut i: i64 = 0; while i < n { t = t + i % 300; i += 1; } t }
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 1000000
fn yes_last(n: i64) -> i64 { let mut t: i64 = 0; let mut last: i64 = 5; let mut i: i64 = 1; while i <= n { last = i * 7 % 13; t = (t + last) % 101; i += 3; } t * 1000 + last * 10 + i % 10 }
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 3000
fn yes_two(n: i64) -> i64 { let mut a: i64 = 3; let mut b: i64 = 0; for i in 0..n { if i % 3 == 0 { a = (a + i) % 11; } else { b = (b + 2) % 17; } } a * 100 + b }
// baby: (n: 0 <= self <= 300) -> 0 <= self <= 10000
fn yes_deep(n: i64) -> i64 { let mut t: i64 = 0; for i in 0..n { let mut j: i64 = 0; let mut s: i64 = 0; while j < i % 7 { s = (s + j) % 50; j += 1; } t = (t + s) % 9973; } t }
// baby: (xs: [0 <= self <= 50; 3]) -> 0 <= self <= 96
fn yes_list(xs: &[i64]) -> i64 { let mut t: i64 = 0; for i in 0..3 { t = (t + xs[i] * 3) % 97; } t }
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 100
fn yes_early(n: i64) -> i64 { let mut t: i64 = 0; let mut i: i64 = 0; while !(i > n) { let y: i64 = i * 3 % 8; i += 2; t = (t + y) % 101; } t }
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 100
fn no_after(n: i64) -> i64 { let mut t: i64 = 0; let mut i: i64 = 0; while n > i { i += 1; t = (t + i % 9) % 101; } t }
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 100
fn no_before(n: i64) -> i64 { let mut x: i64 = 1; let mut t: i64 = 0; for i in 0..n { t = (t + x) % 101; x = i % 5; } t }
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 100
fn no_read(n: i64) -> i64 { let mut t: i64 = 0; for i in 0..n { if t > 50 { t = (t + 1) % 101; } else { t = (t + i % 9) % 101; } } t }
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 500
fn no_above(n: i64) -> i64 { let mut t: i64 = 500; for i in 0..n { if i % 7 == 6 { t = (t + i) % 101; } } t }
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 700
fn no_leaves(n: i64) -> i64 { let mut t: i64 = 0; for i in 0..n { if i == 40 { break; } t = t + 1; } t }
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 700
fn no_sometimes(n: i64) -> i64 { let mut last: i64 = 0; let mut t: i64 = 0; for i in 0..n { if i % 5 == 0 { last = i; } t = (t + 1) % 7; } last }
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 100
fn no_times(n: i64) -> i64 { let mut t: i64 = 1; for i in 0..n { t = (t * 3 + i) % 101; } t }
// baby: (xs: [0 <= self <= 1000], k: 1 <= self <= 50)
fn yes_scale(xs: &mut [i64], k: i64) { let mut i = 0; while i < xs.len() { xs[i] = xs[i] * k % 1001; i += 1; } }
// baby: (a: [0 <= self <= 1000; 5], b: [0 <= self <= 1000; 5]) -> 0 <= self <= 96
fn yes_both(a: &[i64], b: &mut [i64]) -> i64 { let mut t: i64 = 0; for i in 0..5 { b[i] = a[i] / 2; t = (t + b[i]) % 97; } t }
// baby: (xs: [0 <= self <= 1000; 9])
fn no_next(xs: &mut [i64]) { for i in 0..8 { xs[i] = xs[i + 1] / 2; } }
// baby: (xs: [0 <= self <= 1000; 9])
fn no_same(xs: &mut [i64]) { for i in 0..8 { xs[3] = (i as i64) + 1; } }
// baby: (xs: [0 <= self <= 1000; 9])
fn yes_moved(xs: &mut [i64]) { for i in 0..8 { xs[i + 1] = xs[i + 1] / 3 + 5; } }
"""

# a small function that another calls, for the way that writes all its answers out; and one that has too many
SMALL = """
// baby: (k: 0 <= self <= 365) -> 0 <= self <= 1000
fn season(k: i64) -> i64 { let mut left = k; let mut m: i64 = 0; while left > 30 { left -= 30; m += 1; } if m < 3 { 700 + left } else if m < 8 { 300 + left * 2 } else { 550 - left } }
// baby: (n: 0 <= self <= 900) -> 0 <= self <= 1000002
fn year(n: i64) -> i64 { let mut t: i64 = 0; let mut i: i64 = 0; while i < n { t = (t + season(i * 7 % 366)) % 1000003; i += 1; } t }
// baby: (a: -3 <= self <= 3, b: 1 <= self <= 4) -> -9 <= self <= 9
fn two(a: i32, b: i32) -> i32 { if a % b == 0 { a * 3 } else { a - b } }
// baby: (a: -40 <= self <= 40, b: 1 <= self <= 40) -> -200 <= self <= 200
fn many(a: i32, b: i32) -> i32 { if a % b == 0 { a * 3 } else { a - b } }
// baby: (n: 0 <= self <= 900) -> 0 <= self <= 100
fn slow(n: i64) -> i64 { let mut t: i64 = 0; let mut i: i64 = 0; while i < n { t = (t + i) % 101; i += 1; } t }
// baby: (a: -3 <= self <= 3, b: 1 <= self <= 4) -> -300 <= self <= 400
fn asks(a: i32, b: i32) -> i32 { two(a, b) + many(a, b) + slow(5) as i32 }
"""


def tables():
    """A function of few arguments as the list of its answers."""
    judge = cli.Judge({"--no-cache": True})
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "small.rs"
        path.write_text(SMALL)
        units = machine.units_of(str(path), judge)[0]
        for writer, word in ((machine.C, "answers["), (machine.Rust, "ANSWERS[")):
            prog = machine.Program("x", units, writer(), {u.split("@")[0]: "table" for u in units})
            got = {prog.shown(u): any(word in x for x in prog.done[u].lines) for u in prog.order_of()}
            expect(f"which functions are tables in {writer.name}", got == {"season": True, "year": False, "two": True, "many": False, "slow": False, "asks": False}, (got, prog.why))
        before = len(FAILED)
        compare(BY["rust"], str(path), SMALL, 5, 60)
        for way in ("rust", "blood"):
            if not missing(pick.TOOL[way]):
                for st in ("table", "late table"):
                    prog = pick.written(way, units, {u.split("@")[0]: st for u in units})
                    exe = Path(d) / "x"
                    pick.make(way, pick.text(way, prog), exe)
                    expect(f"{pick.TITLE[way]}, {st}", (wrong := pick.right(exe, pick.questions(prog))) is None, wrong)
        expect("tables give the answers of the tree", len(FAILED) == before, FAILED[before:])


def overlap():
    """Two lists that are partly the same memory: one core does it all, in order."""
    text = "// baby: (a: [0 <= self <= 1000; 3000], b: [0 <= self <= 1000; 3000])\nfn half(a: &[i64], b: &mut [i64]) { for i in 0..3000 { b[i] = a[i] / 2 + 1; } }\n"
    units, _ = lowered(BY["rust"], "half.rs", text)
    prog, done, code = library(units, "half", None, True)
    with tempfile.TemporaryDirectory() as d:
        machine.make(code, lib := Path(d) / "t.so", "library")
        fn = getattr(ctypes.CDLL(str(lib)), prog.outer(done[0]))
        fn.restype, size = None, ctypes.c_int64(3000)
        for far in (3500, 1, 0):
            memory = (ctypes.c_int64 * 7000)(*(k * 37 % 1000 for k in range(7000)))
            want = list(memory)
            for i in range(3000):
                want[far + i] = want[i] // 2 + 1
            fn(memory, size, ctypes.byref(memory, 8 * far), size)
            expect(f"two lists {far} apart", list(memory) == want and prog.split(done[0]), far)


COUNTS = """
// baby: (n: 1 <= self <= 700) -> 0 <= self <= 106
fn squares(n: i32) -> i32 { let mut t: i32 = 0; let mut i: i32 = 1; while i <= n { t = (t + i % 109) % 107; i += 1; } t }
// baby: (n: 0 <= self <= 700) -> 0 <= self <= 700
fn sixths(n: i32) -> i32 { let mut many: i32 = 0; for i in 0..n { if i % 6 == 1 { many += 1; } } many }
"""


def all_of_them():
    """The loop of the benchmarks in every language, without what one turn needs of the one before: it is split in each, and right."""
    folder, seen = Path(__file__).resolve().parent.parent / "bench" / "programs", []

    def one(f):
        text = f.read_text(encoding="utf-8")
        p = check.language_of(str(f), text.encode())
        new = re.sub(r"(?i)([$@]?)\bx\b(\)*)( *\* *\(?)1103", lambda m: f"{m[1]}i{m[2]}{m[3]}7", text).replace("(* x 1103)", "(* i 7)")
        units, trees = lowered(p, str(f), new)
        prog = machine.Program("x", units, machine.C(), cores=True)
        if new == text or not any(prog.split(u) for u in prog.order_of()):
            FAILED.append(f"{p.name}: the loop of the benchmarks is not split: {prog.why}")
            return
        seen.append(p.name)
        compare_by(p, str(f), units, trees, 5, 6, True, None, True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, sorted(x for x in folder.rglob("*") if x.is_file() and x.stem.lower() == "mix" and x.parent.name != "hand")))
    expect(f"the loop of the benchmarks is split in {len(seen)} languages", len(seen) == 35, seen)


def apart():
    """Which loops are split over several cores, and that the answers are the same by one, three and all of them, also when the program itself decides."""
    if sys.platform == "win32":
        return print("NOT RUN: split loops: on Windows one core does it all")
    judge = cli.Judge({"--no-cache": True})
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "apart.rs"
        path.write_text(APART)
        units = machine.units_of(str(path), judge)[0]
        for st in machine.STYLES[:4]:                      # as tables these have no loop left
            prog = machine.Program("x", units, machine.C(), {u.split("@")[0]: st for u in units}, True)
            names = [prog.shown(u) for u in prog.order_of()]
            wrong = [f for f, u in zip(names, prog.order_of()) if prog.split(u) != f.startswith("yes")]
            expect(f"which loops are split, {st}", len(names) == 18 and not wrong, (wrong, prog.why, names))
        before = len(FAILED)
        compare(BY["rust"], str(path), APART, 5, 24)
        judge_ = cli.Judge({"--no-cache": True})
        for to in ("java", "go", "c", "python", "scratch"):    # and the same loops as another language writes them, where a number may go round
            path.write_text(COUNTS)
            said = translate.translate(str(path), to, judge_)[0]
            units_, trees = lowered(BY[to], f"Counts.{to}", said)
            prog = machine.Program("x", units_, machine.C(), cores=True)
            expect(f"split in {BY[to].name} too", [prog.split(u) for u in prog.order_of()] == [True, True], (said, prog.why))
            compare(BY[to], f"Counts.{to}", said, 5, 16)
        expect("split loops give the answers of the tree", len(FAILED) == before and SPLIT[1] > 200, (SPLIT, FAILED[before:]))
        path.write_text(APART.replace("700)", "50000000)", 1).replace("0 <= self <= 6000000", "0 <= self <= 100000000000", 1))
        exe, found, _ = pick.choose(str(path), judge, ("c",), ["yes_plain 50000000".split()], str(Path(d) / "k"), True)
        want = sum(range(300)) * (50000000 // 300) + sum(range(50000000 % 300))
        for cores in ("1", "2", "7", "", "1000", "x"):
            got = pick.run(exe, ["yes_plain", "50000000"], 60.0, cores)
            expect(f"BABY_CORES={cores}", got and got[0] == [str(want)], got)
        expect("what sharing gives is told", list(found["shares"]) == ["yes_plain"] and "split over the cores" in "\n".join(pick.told(found)), found)


def sharing():
    """Programs between machines: taken with the right key only, tested, and never when somebody has changed them."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    store, puts = {}, []

    class Server(BaseHTTPRequestHandler):
        def do_GET(self):
            data = store.get(self.path)
            self.send_response(200 if data else 404)
            self.end_headers()
            self.wfile.write(data or b"")

        def do_PUT(self):
            data = self.rfile.read(int(self.headers["Content-Length"]))
            if self.headers.get("Authorization") == "Bearer writer":
                store[self.path] = data
            puts.append(self.path)
            self.send_response(204)
            self.end_headers()

        def log_message(self, *a):
            pass
    server = HTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    was = {k: os.environ.get(k) for k in ("RATTLE_TYPES_CACHE", "RATTLE_TYPES_CACHE_URL", "RATTLE_TYPES_CACHE_KEY", "RATTLE_TYPES_CACHE_TOKEN", "NO_PROXY")}
    made, count = pick.make, [0]

    def counted(way, said, out):
        count[0] += said != pick.KNOWN_WORK                    # the known work is each machine's own
        return made(way, said, out)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "loop.py"
        path.write_text("# baby: (n: 1 <= self <= 300000) -> 0 <= self <= 96\ndef f(n):\n    t = 0\n    i = 1\n    while i <= n:\n        t = (t * 7 + i) % 97\n        i += 1\n    return t\n")

        def on(machine_, key="k" * 32, token=None):
            """As another machine, with a cache of its own: (what was found, how many programs it built)."""
            os.environ.update({"RATTLE_TYPES_CACHE": str(Path(d) / machine_), "RATTLE_TYPES_CACHE_URL": f"http://127.0.0.1:{server.server_port}", "RATTLE_TYPES_CACHE_KEY": key, "NO_PROXY": "127.0.0.1"})
            os.environ.pop("RATTLE_TYPES_CACHE_TOKEN", None)
            if token:
                os.environ["RATTLE_TYPES_CACHE_TOKEN"] = token
            count[0] = 0
            exe, found, _ = pick.choose(str(path), cli.Judge({"--no-cache": True}), ("c",))
            return found if pick.run(exe, ["f", "1000"])[0] == [str(functional(1000))] else "WRONG ANSWER", count[0]
        pick.make = counted
        try:
            found, n = on("a", token="writer")
            expect("the first machine builds, and sends", n >= 1 and len(store) == n + 1, (found, n, list(store)))
            found, n = on("b")
            expect("the second builds nothing", n == 0 and found.get("shared") == "another machine", (found, n))
            found, n = on("c", key="x" * 32)
            expect("with another key nothing is taken", n >= 1 and not found.get("shared"), (found, n))
            good = dict(store)
            for k in store:
                store[k] = store[k][:40] + bytes([store[k][40] ^ 1]) + store[k][41:]
            found, n = on("d")
            expect("what was changed is not taken", n >= 1 and not found.get("shared"), (found, n))
            store.update(zip(good, [*list(good.values())[1:], *list(good.values())[:1]]))
            found, n = on("e")
            expect("nor one thing under the name of another", n >= 1 and not found.get("shared"), (found, n))
            store.clear()
            puts.clear()
            found, n = on("f")
            expect("without a token nothing is sent", n >= 1 and not puts, (n, puts))
            try:
                got = on("g", key="short")
            except machine.Cannot as e:
                got = e.why
            expect("a short key is refused", "too short" in str(got), got)
        finally:
            pick.make = made
            for k, v in was.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
            server.shutdown()


def functional(n):
    t = 0
    for i in range(1, n + 1):
        t = (t * 7 + i) % 97
    return t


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


# ---------------------------------------------------------------- sums with a remainder, that may or may not wait until after the loop

def random_sum(rnd, i):
    """A function in Java with loops that add something up by a remainder: sometimes less than 0, sometimes looked at in the loop, left early, or started too high."""
    m = rnd.choice([2, 7, 97, 1009, 65536, 1000003, 2147483647])
    m2 = rnd.choice([3, 101, 1000003])

    def term(k):
        return rnd.choice([f"{k} % 13", f"{k} * {k} % 1009", "xs[0]", f"({k} % 7) * 3", "5", f"Math.abs(b) + {k}", f"{k} % 11 - {rnd.choice([0, 0, 0, 3])}", "b", f"xs[0] * {k} % 17"])
    add = lambda x, k, mod: f"{x} = ({x} + {term(k)}) % {mod};" if rnd.random() < 0.7 else f"{x} = ({term(k)} + {x}) % {mod};"
    body, pad = [], "    "
    for part in range(rnd.randint(1, 2)):
        k = f"k{part}"
        one = [add("t", k, m)]
        if rnd.random() < 0.4:
            one = [f"if ({rnd.choice([f'{k} % 3 == 1', 'b > 0', 'xs[0] > 0', 't > 5'])}) {{ {one[0]} }}" + (f" else {{ {rnd.choice(['w += 1;', add('t', k, m)])} }}" if rnd.random() < 0.4 else "")]
        if rnd.random() < 0.5:
            one.append(add("w", k, m2))
        if rnd.random() < 0.2:
            one.append(rnd.choice([f"if ({k} == 4) {{ break; }}", "if (t == 3) { break; }", f"if ({k} == 2) {{ continue; }}", f"if ({k} == 5) {{ return w; }}", "if (w > 100) { return t; }", "w = t;"]))
        if rnd.random() < 0.3:
            one.append(f"for (int j = 0; j < {rnd.choice([0, 1, 4])}; j++) {{ {add(rnd.choice(['t', 'w']), 'j', rnd.choice([m, m2]))} }}")
        rnd.shuffle(one) if rnd.random() < 0.3 and not any("continue" in x for x in one) else None
        end = rnd.choice(["12", "Math.min(Math.abs(a), 40)", "0", "Math.max(xs[0], 3)"])
        body += [f"{pad}for (int {k} = {rnd.choice([0, 1])}; {k} < {end}; {k}++) {{", *(f"{pad}    {x}" for x in one), f"{pad}}}"]
    first = rnd.choice(["0", "0", "0", "1", "m - 1", "m", "a % 100", "b"]).replace("m", str(m))
    if first.startswith(str(m)) and m == 2147483647:
        first = "1"
    return (f"// baby: (a: int, b: -1000 <= self <= 1000, xs: [-50 <= self <= 50; 1]) -> int\nstatic int f{i}(int a, int b, int[] xs) {{\n    int t = {first};\n    int w = {rnd.choice(['0', '2', 'b'])};\n"
            + "\n".join(body) + f"\n    return {rnd.choice(['t', 't % 7 + w', 'w', 't - w'])};\n}}\n")


def sums(seed, many):
    before, was, moved, done = len(FAILED), OTHERWISE[0], 0, 0
    for part in range(0, many, 25):
        rnd = random.Random(f"{seed}-sums-{part}")
        text = "class Probe {\n" + "\n".join(random_sum(rnd, i) for i in range(25)) + "}\n"
        units, _ = lowered(BY["java"], "Probe.java", text)
        plain = machine.Program("x", units, machine.C())
        after = machine.Program("x", units, machine.C(), {plain.shown(u): "late" for u in units})
        moved += sum(plain.closure(u) != after.closure(u) for u in plain.order_of())
        done += compare(BY["java"], "Probe.java", text, seed, 40)[0]
    print(f"{'FAIL' if len(FAILED) > before else 'ok  '} random sums: {done} functions; in {moved} a remainder waits until after the loop; {OTHERWISE[0] - was} answers of functions written in another way are the tree's", flush=True)
    if moved < many // 10:
        FAILED.append(f"only in {moved} of {many} random sums the remainder was moved")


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
    parts = os.environ.get("PARTS", "languages rust blood rattle pick mix cores share sums fuzz border").split()
    if "languages" in parts:
        languages(int(os.environ.get("TURNS", "80")))
    for way in ("rust", "blood"):
        if way in parts:
            by_way(way)
    if "pick" in parts:
        picking()
    if "mix" in parts:
        mixing()
    if "cores" in parts:
        apart()
        if sys.platform != "win32":
            all_of_them()
            overlap()
        tables()
    if "share" in parts:
        sharing()
    if "rattle" in parts:
        by_rattle()
    if "fuzz" in parts:
        fuzz(seed, many)
    if "sums" in parts:
        sums(seed, many)
    if "border" in parts:
        border()
    if OTHERWISE[0]:
        print(f"      {OTHERWISE[0]} answers came from functions written in another way")
    if SPLIT[0]:
        print(f"      {SPLIT[0]} functions had a loop that was split over three cores, with {SPLIT[1]} answers")
    for f in FAILED[:12]:
        print("FAIL", f[:700])
    print(f"{len(FAILED)} failure(s)")
    return bool(FAILED)


if __name__ == "__main__":
    sys.exit(main())
