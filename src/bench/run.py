"""The same small loop in every language: how long a turn takes when the language's own compiler builds it, when Baby does, and when Baby
writes it as Rattle and Rattle builds it; and what a division by zero does. Then a few more functions in Rust, the same way.

    LANG_TOOLS=... BLOOD=/path/to/blood python3 src/bench/run.py [language ...]     measures, into results.json
    ... run.py --baby,rattle [language ...]     only these; also --mix, --zero, and --more for the functions of more.rs, --roads for those of roads.rs
    python3 src/bench/run.py --page                                                writes README.md and one line in every lang/*/README.md

A turn's time is the difference between a long run and a short one, so what starting costs does not count. Each is the least of ROUNDS runs, in
seconds of the processor and not of the clock: the machine may be busy. SQL runs in a server, and is timed by the clock.
"""
import json
import os
import platform
import re
import resource
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "cli")]
from anyport import cli, machine, real                           # noqa: E402
from anyport.profiles import ALL                                 # noqa: E402
from anyport.progress import ORDER                               # noqa: E402

LANG, BY = HERE.parent.parent / "lang", {p.name: p for p in ALL}
RESULTS, PAGE = HERE / "results.json", HERE / "README.md"
ROUNDS, ENOUGH, MOST, SHORT = 5, 0.6, 100_000_000, 1000
# the tests build without care for speed, and with every check: here each is built as for use
RELEASE = [("swiftc -Onone", "swiftc -O"), ("-Onone", "-O"), ("-A warnings -C debug-assertions=on", "-A warnings -C opt-level=3"), ("-w -O0 -fsanitize=undefined -fno-sanitize-recover=undefined", "-w -O2"),
           ("run -v q", "build -v q -c Release -o out > build.log && dotnet out/t.dll"), ("-w -fno-range-check", "-w -O2"), ("-v0ew", "-v0ew -O2"), ("build-exe ", "build-exe -O ReleaseSafe "),
           ("gnatmake -q", "gnatmake -q -O2"), ("cobc -x", "cobc -x -O2")]
HOW = {"javascript": "Node", "typescript": "Bun", "java": "HotSpot", "kotlin": "HotSpot", "scala": "HotSpot", "clojure": "HotSpot", "c": "`-O2`", "cpp": "`-O2`", "objc": "`-O2`", "swift": "`-O`",
       "rust": "`-C opt-level=3`", "blood": "`--release --opt 3`", "csharp": "Release", "vb": "Release", "fortran": "`-O2`", "pascal": "`-O2`", "ada": "`-O2`", "cobol": "`-O2`", "zig": "`ReleaseSafe`",
       "julia": "`-O2`", "matlab": "Octave", "scratch": "scratch-vm, turbo", "sql": "PL/pgSQL, by the clock", "dart": "`dart run`"}
WIDE = {"swift", "zig", "lua", "shell", "dart", "julia", "php", "perl"}      # whole numbers of 64 bits
ANY = {"python", "ruby", "commonlisp", "scheme"}


def source(p):
    for f in sorted([*(HERE / "programs").glob("[Mm]ix.*"), *(HERE / "programs" / p.name).glob("mix.*")]):
        if f.suffix.lower() in [e.lower() for e in p.ext] and (f.parent.name == p.name or f.parent.name == "programs" and not (HERE / "programs" / p.name).is_dir()):
            return f
    raise FileNotFoundError(p.name)


def build(p, f, text, calls, d):
    """The command that runs the program; what only has to be done once is done."""
    stem = m[1] if p.name == "fortran" and (m := re.search(r"(?m)^module (\w+)", text)) else f.stem
    cmd = real.program(p, stem, text, calls, d)
    if cmd[0] != "bash" or cmd[1] != "-c":
        if "--no-auto-compile" in cmd:                           # Guile compiles a program the first time, and keeps it
            return ["env", f"XDG_CACHE_HOME={d}", *(x for x in cmd if x != "--no-auto-compile")]
        return [x if x != "-O0" else "-O2" for x in cmd]
    line = cmd[2]
    for a, b in RELEASE:
        line = line.replace(a, b)
    parts = line.split(" && ")
    keep = [x for x in parts[:-1] if x.startswith(("cd ", "export "))]
    r = subprocess.run(["bash", "-c", " && ".join(parts[:-1])], capture_output=True, text=True, timeout=600)
    if r.returncode:
        raise RuntimeError((r.stdout + r.stderr)[-500:])
    return ["bash", "-c", " && ".join([*keep, "exec " + parts[-1]])]


def by_baby(f, d):
    """The program that `baby build` makes of a file."""
    program, refused = machine.build(str(f), cli.Judge({"--no-cache": True}))
    if refused:
        raise RuntimeError(f"not built: {refused}")
    machine.make(machine.to_c(program, f.name)[0], d / "t")
    return [str(d / "t")]


def by_rattle(f, calls, d):
    """The same functions as Rattle, built by Rattle's own compiler."""
    rattle = shutil.which(os.environ.get("RATTLE", "rattle-mac")) or shutil.which("rattle")
    if not rattle:
        raise FileNotFoundError("rattle-mac")
    program, _ = machine.build(str(f), cli.Judge({"--no-cache": True}), "rattle")
    (d / "t.rt").write_text(machine.to_rattle(program, f.name, calls))
    r = subprocess.run([rattle, str(d / "t.rt"), "-o", str(d / "t")], capture_output=True, text=True, timeout=600)
    if r.returncode:
        raise RuntimeError((r.stdout + r.stderr)[-500:])
    return [str(d / "t")]


def by_hand(d):
    r = subprocess.run([machine.compiler(), "-O2", "-o", str(d / "t"), str(HERE / "programs" / "hand" / "mix.c")], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return [str(d / "t")]


def blood(text, call, d):
    (d / "pkg").mkdir()
    (d / "pkg" / "package.blood").write_text('Package {\n    name: "bench"\n    version: "0.1.0"\n    entry: "bench.main"\n}\n')
    show = f'\npub fn main() needs {{ std.sys.Stdio }} fails {{ std.sys.IoError }} {{\n    let r = {call}\n    std.sys.Stdio.write_out("$r\\n")?\n}}\n'
    (d / "pkg" / "main.blood").write_text(re.sub(r"(?m)^namespace .*$", "namespace bench", text) + show)
    r = subprocess.run([os.environ["BLOOD"], "build", "-o", str(d / "t"), "--release", "--opt", "3", "--lto", "thin"], cwd=d / "pkg", capture_output=True, text=True, timeout=600,
                       env={"HOME": str(d), "TMPDIR": str(d), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "BLOOD_JOBS": "2"})
    if r.returncode:
        raise RuntimeError((r.stdout + r.stderr)[-900:])
    return [str(d / "t")]


def once(cmd, clock):
    a, t = resource.getrusage(resource.RUSAGE_CHILDREN), time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    b, w = resource.getrusage(resource.RUSAGE_CHILDREN), time.perf_counter() - t
    if r.returncode:
        raise RuntimeError((r.stdout + r.stderr)[-500:])
    return (w if clock else b.ru_utime + b.ru_stime - a.ru_utime - a.ru_stime), int(float(r.stdout.split()[-1]))


def answer(n):
    x = total = 0
    x = 1
    for _ in range(n):
        x = (x * 1103 + 12345) % 65536
        total = (total + x // 3) % 1000003
    return total


def folder(name):
    return Path(tempfile.mkdtemp(prefix=f"bench-{name}-"))


def called(name, text):
    return re.search(NAME.get(name, r"(?i)\b(mix)\b"), text)[1] if name != "cobol" else "mix"


def mix(p, name):
    """Nanoseconds for a turn, as the language itself builds and runs it."""
    f = source(p)
    text = f.read_text()
    if name == "blood":
        return measure(lambda n: blood(text, f"mix({n})", folder(name)), name, answer, name == "sql")
    return measure(lambda n: build(p, f, text, [(called(name, text), [n])], folder(name)), name, answer, name == "sql")


def baby(p, name):
    """The same file, built by Baby."""
    cmd, f = by_baby(source(p), folder(name)), source(p)
    shown = next(iter(subprocess.run(cmd, capture_output=True, text=True).stderr.split(": ", 1)[1].split()))
    return {**measure(lambda n: [*cmd, shown, str(n)], name, answer), "file": f.name}


def rattle(p, name):
    """The same file, written as Rattle by Baby and built by Rattle."""
    f = source(p)
    shown = next(iter(subprocess.run(by_baby(f, folder(name)), capture_output=True, text=True).stderr.split(": ", 1)[1].split()))
    return measure(lambda n: by_rattle(f, [(shown, [n])], folder(name)), name, answer)


def more():
    """The functions of more.rs, by Rust, by Baby and by Rattle."""
    out, rs = {}, HERE / "programs" / "more.rs"
    ours = by_baby(rs, folder("more"))
    for k in ("shared", "primes", "digits"):
        said = {}

        def right(n):
            return said.setdefault(n, int(subprocess.run([*ours, k, str(n)], capture_output=True, text=True).stdout))
        ways = {"rust": lambda n: build(BY["rust"], rs, rs.read_text(), [(k, [n])], folder(k)),
                "baby from rust": lambda n: [*ours, k, str(n)], "rattle from rust": lambda n: by_rattle(rs, [(k, [n])], folder(k))}
        out[k] = {}
        for way, ready in ways.items():
            most = 1_000_000 if k == "primes" else 20_000_000    # the same for all: a number of `primes` takes longer the larger it is
            out[k][way] = measure(ready, way, right, turns=most)
            print(k, way, out[k][way], flush=True)
    return out


def roads():
    """The functions of roads.rs in clock cycles for a turn: by Rust's own compiler, by Baby in the plain way, and in the way that --with auto finds."""
    from anyport import pick
    rs, d, judge = HERE / "programs" / "roads.rs", folder("roads"), cli.Judge({"--no-cache": True})
    if not pick.counter():
        raise RuntimeError("clock cycles are counted on a Mac with Apple silicon only")
    pick.WAIT, pick.ALL = 60.0, 600.0                          # here it may take the time that it needs
    work = {"mix": 10_000_000, "squares": 10_000_000, "shared": 400_000, "primes": 60_000}
    arms = "".join(f'        Some("{k}") => println!("{{}}", {k}(a[2].parse().unwrap())),\n' for k in work)
    main_ = f"\nfn main() {{\n    let a: Vec<String> = std::env::args().collect();\n    match a.get(1).map(|x| x.as_str()) {{\n{arms}        _ => std::process::exit(2),\n    }}\n}}\n"
    (d / "own.rs").write_text(rs.read_text() + main_)
    subprocess.run([machine.rust_compiler(), "-C", "opt-level=3", "-A", "warnings", "-o", str(d / "own"), str(d / "own.rs")], check=True)
    exe, found, refused = pick.choose(str(rs), judge, pick.WAYS, [[k, str(n)] for k, n in work.items()], home=str(d))
    if refused or not all(found["sure"]):
        raise RuntimeError(f"not measured: {refused or 'the machine is too busy'}")
    exes, out = {"rust": d / "own", "plain": Path(by_baby(rs, d)[0]), "auto": exe}, {}
    for k, n in work.items():
        said = {tuple(pick.run(e, [k, str(n)])[0]) for e in exes.values()}
        if len(said) != 1:
            raise RuntimeError(f"{k}: they say {said}")
        took, core = {}, None
        for _ in range(6):                                     # the least of six times five
            now, core = pick.Speeds(str(d)).time([k, str(n)], exes, 60.0, core)
            took = {w: min(x, took.get(w, x)) for w, x in now.items()}
        by = found["parts"].get(k, "c" if found["chosen"] == "mix" else found["chosen"])
        out[k] = {**{w: round(t * pick.HERTZ / n, 2) for w, (t, _) in took.items()}, "by": pick.TITLE[by] if by != "c" else {"clang": "Clang", "gcc": "GCC"}.get(found["cc"], "C"), "style": pick.SAID.get(found["style"].get(k), "the plain way"), "core": core}
        print(k, out[k], flush=True)
    return out


def measure(ready, name, answer, clock=False, turns=None):
    short = ready(SHORT)
    base = min(once(short, clock)[0] for _ in range(ROUNDS))
    n = turns or 20_000
    while True:
        long = ready(n)
        t, got = once(long, clock)
        if turns or t - base > ENOUGH or n >= MOST:
            break
        n = min(MOST, max(n * 4, int(n * 1.3 * ENOUGH / max(t - base, 0.02))))
    if got != answer(n):
        raise RuntimeError(f"{name} says {got} for {n}, and it is {answer(n)}")
    least = min(t, *(once(long, clock)[0] for _ in range(ROUNDS - 1)))
    return {"turns": n, "ns": (least - base) / (n - SHORT) * 1e9, "start": base}


NAME = {"java": r"int (mix)\(", "csharp": r"int (Run)\(", "vb": r"Function (Run)\(", "pascal": r"function (Run)\(", "ada": r"function (Run) ", "go": r"func (Mix)\(", "powershell": r"function (Get-Mix)\("}


def clean(s):
    """On one line, and without the folders of the machine."""
    s = " ".join(re.sub(r"\x1b\[[\d;]*m|\b\d{12,}\b|0x[0-9a-fA-F]+", "", re.sub(r"(?:file://)?/(?:[\w.@+-]+/)+", "", s)).split())
    return s if len(s) <= 300 else s[:150] + " ... " + s[-145:]


def zero(p, name):
    """What split(1000, 0) of the examples does: the last line that is said, and whether the program ended well."""
    d = Path(tempfile.mkdtemp(prefix=f"zero-{name}-"))
    try:
        if name == "blood":
            cmd = blood((LANG / name / "examples" / "fares.blood").read_text(), "split(1000, 0)", d)
        else:
            f = next(x for x in sorted((LANG / name / "examples").glob("[Ff]ares.*")))
            text = f.read_text()
            it = re.search(r"(?im)^.*?\b(split_it|(?:get-)?split)\b[ (.].*$", text)
            cmd = build(p, f, text, [(it[1] if name != "cobol" else "split", [1000, 0])], d)
    except RuntimeError as e:
        return {"built": False, "says": clean(str(e))}
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    return {"built": True, "code": r.returncode, "says": clean(r.stderr if r.returncode else r.stdout), **({"said": clean(r.stderr)} if r.stderr.strip() and not r.returncode else {})}


def main(argv):
    if argv == ["--page"]:
        from page import write                                   # the text stands by itself
        return write()
    old = json.loads(RESULTS.read_text()) if RESULTS.exists() else {"languages": {}}
    jobs = [("mix", mix), ("baby", baby), ("rattle", rattle), ("zero", zero)]
    if argv[:1] == ["--more"]:                                   # only the functions that are in Rust alone, and the loop by hand
        cmd = by_hand(folder("hand"))
        old["more"], old["hand"] = more(), measure(lambda n: [*cmd, str(n)], "by hand", answer)
        RESULTS.write_text(json.dumps(old, indent=1) + "\n")
        return 0
    if argv == ["--roads"]:
        old["roads"] = roads()
        RESULTS.write_text(json.dumps(old, indent=1) + "\n")
        return 0
    if argv and argv[0].startswith("--"):                        # --zero, --baby ...: that alone, and the rest stays as it was
        jobs, argv = [x for x in jobs if x[0] in argv[0][2:].split(",")], argv[1:]
    for name in argv or [n for n in ORDER if n in BY]:
        p = BY[name]
        got = old["languages"].get(name, {}) if len(jobs) < 4 else {}
        for key, do in jobs:
            try:
                got[key] = do(p, name)
            except (FileNotFoundError, StopIteration, KeyError) as e:
                got[key] = {"left out": f"not found: {e}"}
            except Exception as e:                               # noqa: BLE001  one language that fails must not end the others
                got[key] = {"failed": clean(f"{type(e).__name__}: {e}")}
        old["languages"][name] = got
        print(name, json.dumps(got)[:260], flush=True)
        old["machine"] = {"chip": subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip() or platform.machine(), "system": platform.system()}
        RESULTS.write_text(json.dumps(old, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
