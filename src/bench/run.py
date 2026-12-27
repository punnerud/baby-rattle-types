"""The same small loop in every language, beside Rust and Blood: how long a turn takes, and what a division by zero does.

    LANG_TOOLS=... BLOOD=/path/to/blood python3 src/bench/run.py [language ...]     measures, into results.json
    python3 src/bench/run.py --page                                                writes README.md and one line in every lang/*/README.md

A turn's time is the difference between a long run and a short one, so what starting costs does not count. Each is the least of ROUNDS runs, in
seconds of the processor and not of the clock: the machine may be busy. SQL runs in a server, and is timed by the clock.
"""
import json
import os
import platform
import re
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "cli")]
from anyport import real                                         # noqa: E402
from anyport.profiles import ALL                                 # noqa: E402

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


def blood(text, call, d):
    (d / "pkg").mkdir()
    (d / "pkg" / "package.blood").write_text('Package {\n    name: "bench"\n    version: "0.1.0"\n    entry: "bench.main"\n}\n')
    show = f'\npub fn main() needs {{ std.sys.Stdio }} fails {{ std.sys.IoError }} {{\n    let r = {call}\n    std.sys.Stdio.write_out("$r\\n")?\n}}\n'
    (d / "pkg" / "main.blood").write_text(text + show)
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


def mix(p, name):
    """Nanoseconds for a turn."""
    clock = name == "sql"

    def ready(n):
        d = Path(tempfile.mkdtemp(prefix=f"bench-{name}-"))
        if p is None:
            return blood((HERE / "programs" / "mix.blood").read_text(), f"mix({n})", d)
        f = source(p)
        text = f.read_text()
        return build(p, f, text, [(re.search(NAME.get(name, r"(?i)\b(mix)\b"), text)[1] if name != "cobol" else "mix", [n])], d)
    short = ready(SHORT)
    base = min(once(short, clock)[0] for _ in range(ROUNDS))
    n = 20_000
    while True:
        long = ready(n)
        t, got = once(long, clock)
        if t - base > ENOUGH or n >= MOST:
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
        if p is None:
            cmd = blood("namespace bench\n\nfn split(total: i32, people: i32) -> i32 {\n    total / people\n}\n", "split(1000, 0)", d)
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
    jobs = [("mix", mix), ("zero", zero)]
    if argv[:1] == ["--zero"]:                                   # the times stay as they were
        jobs, argv = jobs[1:], argv[1:]
    for name in argv or [*(n for n in BY if n != "neural"), "blood"]:
        p = None if name == "blood" else BY[name]
        got = old["languages"].get(name, {}) if len(jobs) == 1 else {}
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
