"""baby build --with auto: the same proved functions through every compiler that is here, tested against each other, and the fastest is kept.

    C, Rust, Blood and Rattle each make a program from the same tree. A way is left out if its compiler is not here, if it cannot take all of the
    functions, or if one of its answers is not the answer of the tree. The others are timed on the largest work that the lines of the functions allow,
    or on what --try says. Programs and choice are kept by the fingerprint of what was written and of the compiler: the second time nothing is built.
    What is written names no file and no language, so the same function in Python and in Ruby is built once. What another language finds there is
    asked for the answers of its own tree before it is used: a mistake in one language cannot hide behind another.
"""
import hashlib
import json
import operator
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import cache, machine, meaning

WAYS = ("c", "rust", "blood", "rattle")
TITLE = {"c": "C", "rust": "Rust", "blood": "Blood", "rattle": "Rattle"}
TOOL = {"c": machine.compiler, "rust": machine.rust_compiler, "blood": machine.blood_compiler, "rattle": machine.rattle_compiler}
OPS = {"eq": operator.eq, "ne": operator.ne, "lt": operator.lt, "le": operator.le, "gt": operator.gt, "ge": operator.ge}
FEW, LONG, LIMIT, NEAR, SLOW = 12, 10_000, 1.0, 1.05, 20      # calls that are tested, items of a list that is timed, seconds for one, what counts as equal, and what is too slow to wait for


def text(way, program):
    """The program without its comments, which say from what file it is."""
    said = machine.to_c(program, "")[0] if way == "c" else machine.to_blood(program, "") if way == "blood" else machine.to_rattle(program, "")
    return "\n".join(x for x in said.split("\n") if not x.lstrip().startswith("//"))


def written(way, units):
    """The functions as this way writes them, by one name for every file."""
    return machine.Program("baby", units, machine.WRITERS[way]())


def origin(program):
    """What was proved: the trees of the functions that are built and their lines. Another language or another way to write it has another one."""
    h = hashlib.sha256()
    for u in program.order_of():
        unit, sig, _ = program.units[u]
        h.update("\0".join([program.shown(u), str(sig.line), *cache.text(unit.tree, unit.tree.at[0], []), ""]).encode("utf-8", "surrogatepass"))
    return h.hexdigest()


def right(exe, asked):
    """None if the program gives these answers, or what it said instead."""
    for args, want in asked:
        got = run(exe, args)
        if got is None or got[0] != want:
            return f"WRONG: {' '.join(args)} is {'not there in time' if got is None else ' '.join(got[0])}, and must be {' '.join(want)}"
    return None


def make(way, said, out):
    {"c": machine.make, "rust": machine.make_rust, "blood": machine.make_blood, "rattle": machine.make_rattle}[way](said, out)


def key(way, said):
    """What was written, and which compiler reads it."""
    p = os.path.realpath(TOOL[way]())
    s = os.stat(p)
    h = hashlib.sha256(f"{way}\0{p}\0{s.st_size}\0{s.st_mtime_ns}\0{sys.platform}\0{machine.FLAGS}\0".encode() + cache.tool())
    return hashlib.sha256(h.digest() + said.encode("utf-8", "surrogatepass")).hexdigest()


def kept(way, said, home):
    """The program of this text by this compiler, built once."""
    exe = Path(home) / key(way, said) / ("program.exe" if sys.platform == "win32" else "program")
    if not exe.is_file():
        exe.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=home) as d:
            made = Path(d) / exe.name
            make(way, said, made)
            os.replace(made, exe)
    return exe


def through_c(program, home=None):
    """The program by the C compiler alone, from what is kept if it is there."""
    home = home or os.path.join(cache.user_folder(), "built")
    os.makedirs(home, exist_ok=True)
    return kept("c", text("c", written("c", program.units)), home)


# ---- what to ask
def fits(f, q, v):
    t = next(t for p, t, _, _ in f.params if p == q)
    inner = t[1] if t[0] == "list" else t
    return inner[0] != "must" or all(OPS[op](v, c) for op, c in inner[2])


def some(f, q, s, r, rnd):
    """A value of the parameter q, or of an item of it, that its line allows; None if none is found."""
    if s == "bool":
        return rnd.random() < 0.5
    lo, hi = r
    for _ in range(40):
        v = rnd.choice((lo, hi, 0, 1, -1, 7, rnd.randint(lo, hi), rnd.randint(lo, min(hi, lo + 20)), rnd.randint(-100, 100)))
        if lo <= v <= hi and fits(f, q, v):
            return v
    return None


def sized(f, xs, more):
    """Lists that are as long as the line says; None if that cannot be."""
    names = [q for q, *_ in f.params]
    for q, size in f.sig.sizes.items():
        k = names.index(q)
        if type(size) is str:
            xs[names.index(size)] = len(xs[k])
            if not fits(f, size, len(xs[k])) or not f.params[names.index(size)][3][0] <= len(xs[k]) <= f.params[names.index(size)][3][1]:
                return None
        while type(size) is int and len(xs[k]) < size:
            xs[k].append(more(k))
    return None if any(x is None or type(x) is list and None in x for x in xs) else xs


def given(f, rnd):
    one = lambda k: some(f, f.params[k][0], *f.params[k][2:], rnd)
    return sized(f, [[one(k) for _ in range(rnd.choice((0, 1, 2, 3, 5)))] if t[0] == "list" else one(k) for k, (_, t, _, _) in enumerate(f.params)], one)


def largest(f, less, rnd):
    """The most work that the line allows, divided by `less`."""
    def one(k):
        q, t, s, (lo, hi) = f.params[k]
        if s == "bool" or t[0] == "list":
            return some(f, q, s, (lo, hi), rnd)
        v = max(lo, hi // less) if hi > 0 else hi
        return v if fits(f, q, v) else some(f, q, s, (lo, hi), rnd)
    return sized(f, [[one(k) for _ in range(max(1, LONG // less))] if t[0] == "list" else one(k) for k, (_, t, _, _) in enumerate(f.params)], one)


def shown(v):
    return ",".join(map(shown, v)) if type(v) is list else str(v).lower() if type(v) is bool else str(v)


def answer(f, v, xs):
    """What the program prints: the answer, and each list that it changed."""
    return [*([] if f.out_type is None else [shown(v)]), *(shown(x) for x, (q, t, _, _) in zip(xs, f.params) if t[0] == "list" and q in f.changed)]


def spent_below():
    """Seconds of the processor in the programs that were run; None where the system does not say."""
    try:
        import resource
    except ImportError:
        return None
    return resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime


def run(exe, args, limit=30.0):
    """(what it printed, seconds of the processor), or None when it took too long."""
    was, begun = spent_below(), time.perf_counter()
    try:
        r = subprocess.run([str(exe), *args], capture_output=True, text=True, timeout=limit)
    except subprocess.TimeoutExpired:
        return None
    spent = time.perf_counter() - begun if was is None else spent_below() - was
    return (r.stdout.splitlines() if r.returncode == 0 else [f"stopped with {r.returncode}"]), spent


# ---- the choice
def questions(program):
    """[(arguments, what must be printed)]: answers of the tree itself."""
    trees, rnd, out = {u: x[0].tree for u, x in program.units.items()}, random.Random(1), []
    for u in program.order_of():
        f = program.done[u]
        for _ in range(FEW):
            if (xs := given(f, rnd)) is None:
                continue
            args = [program.shown(u), *map(shown, xs)]
            try:
                v = meaning.Run(trees, 20_000).call(u, xs)
            except meaning.Fault:                              # more steps than are taken here
                continue
            out.append((args, answer(f, v, xs)))
    return out


def works(program, exe):
    """For each function its largest work that this program does in time."""
    out, rnd = [], random.Random(2)
    for u in program.order_of():
        f, less = program.done[u], 1
        while less <= 10 ** 9:
            xs = largest(f, less, rnd)
            if xs is None:
                break
            args = [program.shown(u), *map(shown, xs)]
            if (got := run(exe, args, LIMIT)) is not None:
                out.append((args, got[0]))
                break
            less *= 10
    return out


def choose(path, judge, ways, tries=None, home=None):
    """(the program that was chosen, {what was found}, [(line, function, why it is not there)])."""
    home = home or os.path.join(cache.user_folder(), "built")
    os.makedirs(home, exist_ok=True)
    rows, texts = {}, {}
    units, refused = machine.units_of(path, judge)
    programs = {way: written(way, units) for way in dict.fromkeys(("c", *ways))}
    whole = programs["c"]
    names = whole.order_of()
    refused += [(e.line or units[u][0].line, whole.shown(u), e.why) for u, e in whole.why.items()]
    refused = sorted(set(refused))
    if not names:
        return None, {}, refused
    for way in ways:
        try:
            TOOL[way]()
            if missing := [u for u in names if u not in programs[way].order_of()]:
                raise machine.Cannot(None, f"it cannot take {', '.join(map(whole.shown, missing))}: {programs[way].why[missing[0]].why}")
            texts[way] = text(way, programs[way])
        except machine.Cannot as e:
            rows[way] = {"out": e.why.split(": ")[0] if "is not here" in e.why or "is found" in e.why else e.why}
    if not texts:
        raise machine.Cannot(None, "none of these compilers can be used: " + "; ".join(f"{TITLE[w]}: {r['out']}" for w, r in rows.items()))
    note = Path(home) / (hashlib.sha256("\0".join([*(key(w, t) for w, t in texts.items()), *sorted(rows), *map(" ".join, tries or ())]).encode()).hexdigest() + ".json")
    try:
        found = json.loads(note.read_text(encoding="utf-8"))
        exe, mine = kept(found["chosen"], texts[found["chosen"]], home), origin(whole)
        if mine in found["origins"]:
            return exe, {**found, "again": True}, refused
        if right(exe, questions(whole)) is None:               # the same program from another language or file: it is right for this one too
            found["origins"].append(mine)
            save(note, found)
            return exe, {**found, "again": True, "shared": True}, refused
    except (OSError, ValueError, KeyError):
        pass

    exes, asked = {}, questions(whole)
    for way, said in texts.items():
        try:
            exes[way] = kept(way, said, home)
        except machine.Cannot as e:
            rows[way] = {"out": e.why}
            continue
        if wrong := right(exes[way], asked):
            rows[way] = {"out": wrong}
            del exes[way]
    if not exes:
        raise machine.Cannot(None, "no program gave the right answers: " + "; ".join(f"{TITLE[w]}: {r['out']}" for w, r in rows.items()))
    first = next(iter(exes))
    if tries:
        work = []
        for args in tries:
            got = run(exes[first], args, 60.0)
            if got is None or got[0][:1] and got[0][0].startswith("stopped with"):
                raise machine.Cannot(None, f"--try {' '.join(args)}: " + ("it takes more than a minute" if got is None else "the program does not take it"))
            work.append((args, got[0]))
    else:
        work = works(whole, exes[first])
    usual = {}                                                 # what the first took for each, by the clock
    for way, exe in list(exes.items()):
        start = min(run(exe, ["--"])[1] for _ in range(3))     # what it takes to start, and say that this is no function
        total, late = 0.0, False
        for k, (args, want) in enumerate(work):
            least = None
            for _ in range(3):
                begun = time.perf_counter()
                got = run(exe, args, 60.0 if way == first else max(1.0, SLOW * usual.get(k, 3.0)))
                if way == first:
                    usual[k] = max(usual.get(k, 0.0), time.perf_counter() - begun)
                if got is None:
                    late = True
                    break
                if got[0] != want:
                    rows[way] = {"out": f"WRONG: {' '.join(args)[:200]} is {' '.join(got[0])[:200]}, and by {TITLE[first]} {' '.join(want)[:200]}"}
                    break
                least = got[1] if least is None else min(least, got[1])
            if late or way in rows:
                break
            total += max(0.0, least - start)
        if late:
            rows[way] = {"out": "more than a minute for one call" if way == first else f"more than {SLOW} times slower"}
        elif way not in rows:
            rows[way] = {"seconds": round(total, 5)}
    timed = {w: rows[w]["seconds"] for w in ways if "seconds" in rows.get(w, {})}
    if not timed or any("WRONG" in r.get("out", "") for r in rows.values()) and len(timed) < 2 and len(exes) > 1:
        raise machine.Cannot(None, "the programs do not agree: " + "; ".join(f"{TITLE[w]}: {r['out']}" for w, r in rows.items() if "out" in r))
    best = min(timed.values())
    chosen = next(w for w in ways if w in timed and timed[w] <= max(best * NEAR, best + 0.005))      # nearly the same is the same: the first that was named
    found = {"chosen": chosen, "ways": {w: rows[w] for w in ways}, "tested": len(asked), "timed": [" ".join(a)[:80] for a, _ in work], "origins": [origin(whole)]}
    save(note, found)
    return exes[chosen], found, refused


def save(note, found):
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=note.parent, delete=False) as f:
        f.write(json.dumps(found))
    os.replace(f.name, note)


def told(found):
    """What was found, in lines."""
    out = []
    for w, r in found["ways"].items():
        out.append(f"  {TITLE[w]:7} " + (f"{r['seconds'] * 1000:9,.1f} ms" + ("   chosen" if w == found["chosen"] else "") if "seconds" in r else f"left out: {r['out']}"))
    return [*out, f"  {found['tested']} answers of each are those of the tree" + ("; the same program was there already, from another file, and is right for this one" if found.get("shared") else "; nothing had changed, so nothing was built again" if found.get("again") else "")]


def put(exe, out):
    shutil.copy2(exe, out)
