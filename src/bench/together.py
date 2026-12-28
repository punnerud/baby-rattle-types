"""One program by several compilers, against each compiler alone. Apple silicon: clock cycles are counted, on the fast cores only.

    together.py build DIR                  every function by C, GCC, Rust and Blood in each way of writing it, and by Rust's own compiler
    together.py measure DIR RUNS > FIRST   needs only Python 3.9 and DIR, so DIR may be copied to another Mac and measured there
    together.py combine DIR FIRST          the best road of each function by FIRST, in one program
    together.py measure DIR RUNS > SECOND  everything again: what is told is not what the choice was made from
    together.py cores DIR RUNS > THIRD     by the clock: Rust's own compiler, and Baby's C with --cores on one core and on all of them
    together.py keep FIRST SECOND CHIP [THIRD]  into results.json; then run.py --page
"""
import ctypes
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = [HERE / "programs" / "roads.rs", HERE / "programs" / "together.rs"]
WAYS = ("c", "gcc", "rust", "blood")
WORK = {"mix": 4000000, "squares": 4000000, "shared": 200000, "primes": 40000, "digits": 400000, "power": 2000000, "thirds": 4000000, "evens": 4000000}

LONG = {"squares": 10000000, "shared": 4000000, "primes": 1000000, "digits": 10000000, "thirds": 10000000, "evens": 10000000, "mix": 10000000, "power": 10000000}


def proved():
    sys.path[:0] = [str(HERE.parent), str(HERE.parent / "cli")]
    from anyport import cli, machine, pick
    units, wrong = machine.units_of([str(f) for f in FILES], cli.Judge({"--no-cache": True}))
    assert not wrong, wrong
    base = pick.written("c", units)
    return machine, pick, units, base, pick.questions(base)


def build(out):
    machine, pick, units, base, asked = proved()
    names = [base.shown(u) for u in base.order_of()]
    out.mkdir(parents=True, exist_ok=True)
    for w in WAYS:
        for st in machine.STYLES:
            exe = out / f"{w}-{st.replace(' ', '_')}"
            pick.make(w, pick.text(w, pick.written(w, units, {n: st for n in names})), exe)
            bad = pick.right(exe, asked)
            assert not bad, (w, st, bad)
            print(exe.name, "right", flush=True)
    arms = "".join(f'Some("{k}") => println!("{{}}", {k}(a[2].parse().unwrap())),' for k in WORK)
    own = "".join(f.read_text() + "\n" for f in FILES) + f"fn main() {{ let a: Vec<String> = std::env::args().collect(); match a.get(1).map(|x| x.as_str()) {{ {arms} _ => std::process::exit(2) }} }}"
    (out / "own.rs").write_text(own)
    subprocess.run([machine.rust_compiler(), "-C", "opt-level=3", "-A", "warnings", "-o", str(out / "rustc"), str(out / "own.rs")], check=True)
    pick.make("c", pick.text("c", pick.written("c", units, {n: "late" for n in names}, True)), out / "split")
    bad = pick.right(out / "split", asked)
    assert not bad, bad
    (out / "together.py").write_text(Path(__file__).read_text())


def best(first, way=None):
    """{function: the program that was best at it}, of all or of one compiler."""
    return {f: min((e for e in x if "-" in e and x[e] and e.split("-")[0] in (way or e.split("-")[0],)), key=lambda e: x[e][1]) for f, x in first.items()}


def combine(out, first):
    _, pick, units, base, asked = proved()
    roads = {f: e.replace("_", " ").split("-") for f, e in best(first).items()}
    style, parts = {f: st for f, (_, st) in roads.items()}, {f: w for f, (w, _) in roads.items() if w != "c"}
    for f in list(style):
        for v in pick.called(base, next(u for u in units if base.shown(u) == f)):
            style.setdefault(base.shown(v), style[f])
    pick.make("mix", pick.mixed({w: pick.written(w, units, style) for w in {"c", *parts.values()}}, parts), out / "together")
    bad = pick.right(out / "together", asked)
    assert not bad, bad
    print("together", roads)


def measure(out, runs):
    lib = ctypes.CDLL(None)

    def run(exe, args):
        p = subprocess.Popen([str(out / exe)] + args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        said, info, usage = p.stdout.read(), ctypes.create_string_buffer(256), (ctypes.c_uint64 * 80)()
        lib.waitid(1, p.pid, info, 0x24)                       # it has ended, and is still there to be asked
        lib.proc_pid_rusage(p.pid, 6, ctypes.byref(usage))
        p.wait()
        return said, usage[32], usage[41] >= usage[32] * 0.98  # all cycles, and whether they were on the fast cores
    exes = sorted(e for e in os.listdir(out) if e in ("rustc", "together") or e.split("-")[0] in WAYS and "-" in e)
    start = {e: min(c for _, c, fast in (run(e, ["--"]) for _ in range(12)) if fast) for e in exes}
    found = {}
    for f, n in WORK.items():
        took, answers = {e: [] for e in exes}, set()
        for _ in range(runs):
            for e in exes:
                said, c, fast = run(e, [f, str(n)])
                answers.add(said)
                if fast:
                    took[e].append(c)
        assert len(answers) == 1, (f, answers)
        found[f] = {e: [round((min(v) - start[e]) / n, 3), round((sorted(v)[len(v) // 2] - start[e]) / n, 3), len(v)] if v else None for e, v in took.items()}
    json.dump(found, sys.stdout)


def cores(out, runs):
    roads = {"rustc": ("rustc", "1"), "one": ("split", "1"), "all": ("split", "")}

    def once(way, args):
        exe, many = roads[way]
        begun = time.perf_counter()
        said = subprocess.run([str(out / exe)] + args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={**os.environ, "BABY_CORES": many}).stdout
        return said, time.perf_counter() - begun
    middle = lambda some: sorted(some)[len(some) // 2]
    start, found = {w: middle([once(w, ["--"])[1] for _ in range(runs)]) for w in roads}, {}
    for f, n in LONG.items():
        took, answers = {w: [] for w in roads}, set()
        for k in range(runs):
            for w in [*roads][k % 3:] + [*roads][:k % 3]:      # none is always the one after another
                said, secs = once(w, [f, str(n)])
                answers.add(said)
                took[w].append(secs)
        assert len(answers) == 1, (f, answers)
        found[f] = {w: round((middle(v) - start[w]) * 1000, 2) for w, v in took.items()}
    json.dump({"cores": os.cpu_count(), "runs": runs, "functions": found}, sys.stdout)


def keep(first, second, chip, third=None):
    alone = {w: best(first, w) for w in WAYS}
    rows = {f: {"rustc": x["rustc"][1], **{w: x[alone[w][f]][1] for w in WAYS}, "together": x["together"][1], "by": best(first)[f].split("-")[0]} for f, x in second.items()}
    p = HERE / "results.json"
    said = json.loads(p.read_text())
    said["together"] = {"chip": chip, "runs": max(x["together"][2] for x in second.values()), "functions": rows}
    if third:
        said["cores"] = {"chip": chip, **third}
    p.write_text(json.dumps(said, indent=1) + "\n")


if __name__ == "__main__":
    what, *a = sys.argv[1:] or ["help"]
    if what == "build":
        build(Path(a[0]).resolve())
    elif what == "measure":
        measure(Path(a[0]).resolve(), int(a[1]))
    elif what == "combine":
        combine(Path(a[0]).resolve(), json.loads(Path(a[1]).read_text()))
    elif what == "cores":
        cores(Path(a[0]).resolve(), int(a[1]))
    elif what == "keep":
        keep(json.loads(Path(a[0]).read_text()), json.loads(Path(a[1]).read_text()), a[2], json.loads(Path(a[3]).read_text()) if a[3:] else None)
    else:
        print(__doc__)
