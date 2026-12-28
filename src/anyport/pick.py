"""baby build --with auto: the same proved functions through every compiler that is here, tested against each other, and the fastest is kept.

    C, Rust, Blood and Rattle each make a program from the same tree. A way is left out if its compiler is not here, if it cannot take all of the
    functions, or if one of its answers is not the answer of the tree. The others are timed on the largest work that the lines of the functions allow,
    or on what --try says. Programs and choice are kept by the fingerprint of what was written and of the compiler: the second time nothing is built.
    What is written names no file and no language, so the same function in Python and in Ruby is built once. What another language finds there is
    asked for the answers of its own tree before it is used: a mistake in one language cannot hide behind another.

    Each function is timed by itself, and what it took is kept by its own fingerprint and by compiler: in another file, or beside other functions, it is
    known already. If one compiler is clearly faster at one function and another at the next, C, Rust and Blood go into one program, each with its part.
    Only runs between two quiet runs of a known piece of work count: on a busy machine the same program can take ten times as long.

    RATTLE_TYPES_CACHE_URL with RATTLE_TYPES_CACHE_KEY shares programs and choices between machines. A program is run, so it is taken only if it is
    signed with that key, which nobody but those who may build for you should have; and it has to give the answers of the tree here too.
"""
import errno
import ctypes
import functools
import gzip
import hashlib
import hmac
import json
import operator
import os
import platform
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import cache, machine, meaning

WAYS = ("c", "gcc", "clang", "rust", "blood", "rattle")
TITLE = {"c": "C", "gcc": "GCC", "clang": "Clang", "rust": "Rust", "blood": "Blood", "rattle": "Rattle", "mix": "Mixed"}
TOOL = {"c": machine.compiler, "gcc": functools.partial(machine.other_compiler, "gcc"), "clang": functools.partial(machine.other_compiler, "clang"), "rust": machine.rust_compiler, "blood": machine.blood_compiler, "rattle": machine.rattle_compiler}
C_LIKE = ("c", "gcc", "clang")
SAID = {"wide": "in 64 bits", "late": "the remainder after the loop", "late wide": "the remainder after the loop, in 64 bits", "table": "its answers in a table", "late table": "the remainder after the loop, and answers in a table"}
OPS = {"eq": operator.eq, "ne": operator.ne, "lt": operator.lt, "le": operator.le, "gt": operator.gt, "ge": operator.ge}
AT_ONCE = min(4, os.cpu_count() or 1)                          # programs that are built at the same time
MOST = 50_000_000                                              # bytes of one program from elsewhere
FEW, LONG, LIMIT, NEAR, SLOW = 12, 10_000, 0.03, 1.12, 20     # calls that are tested, items of a list that is timed, seconds for one, what counts as equal, and what is too slow to wait for
HERTZ = 4_000_000_000
QUIET, ENOUGH, WAIT, ALL, SHORT = 1.15, 5, 8.0, 40.0, 0.001   # how near its best the known work has to be, quiet runs of each, seconds to wait for them, for all functions, and what is over too soon to time


def text(way, program):
    """The program without its comments, which say from what file it is."""
    said = machine.to_c(program, "")[0] if way in C_LIKE else machine.to_blood(program, "") if way == "blood" else machine.to_rattle(program, "")
    return "\n".join(x for x in said.split("\n") if not x.lstrip().startswith("//"))


def written(way, units, style=None, cores=False):
    """The functions as this way writes them, by one name for every file. `style`: {function: one of machine.STYLES}, where it is not the plain one.
    `cores`: loops may be split over the cores of the machine, which only C does."""
    return machine.Program("baby", units, machine.WRITERS[way](), style, cores)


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


def mixed(programs, parts):
    """{"c": the C, which calls the others for the functions in `parts`, and what each of the others does}, as one text."""
    bare = lambda x: "\n".join(y for y in x.split("\n") if not y.lstrip().startswith("//"))
    of = {programs["c"].shown(u): u for u in programs["c"].order_of()}
    at = {of[f]: w for f, w in parts.items()}
    return json.dumps({"c": bare(machine.to_c(programs["c"], "", parts=at)[0]), **{w: bare(machine.to_part(programs[w], [u for u in at if at[u] == w])) for w in sorted(set(parts.values()))}})


def make(way, said, out):
    if way == "mix":
        return machine.make_mixed(json.loads(said), out)
    if way in ("gcc", "clang"):
        return machine.make(said, out, cc=TOOL[way]())
    {"c": machine.make, "rust": machine.make_rust, "blood": machine.make_blood, "rattle": machine.make_rattle}[way](said, out)


@functools.lru_cache(maxsize=None)
def who(way, path):
    """Which compiler this is, in words that are the same on another machine: what it says of itself, or for Rattle, which says nothing, its bytes."""
    if way != "rattle":
        try:
            r = subprocess.run([path, "-vV" if way == "rust" else "--version"], capture_output=True, text=True, timeout=30)
            if r.returncode == 0 and r.stdout.strip():
                return "\n".join(x for x in r.stdout.splitlines() if not x.startswith("InstalledDir"))
        except (OSError, subprocess.TimeoutExpired):
            pass
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def key(way, said):
    """What was written, which compiler reads it, and for what kind of machine."""
    tools = [who(w, TOOL[w]()) for w in (json.loads(said) if way == "mix" else (way,))]
    h = hashlib.sha256("\0".join([way, *tools, sys.platform, platform.machine(), *platform.libc_ver(), *machine.FLAGS, ""]).encode() + cache.tool())
    return hashlib.sha256(h.digest() + said.encode("utf-8", "surrogatepass")).hexdigest()


# ---- between machines
def signed(secret, name, data):
    return hmac.new(secret.encode(), b"baby-built-1\0" + name.encode() + b"\0" + data, hashlib.sha256).digest()


def shared():
    """(address, key) of what is shared, or None."""
    url, secret = os.environ.get("RATTLE_TYPES_CACHE_URL", "").rstrip("/"), os.environ.get("RATTLE_TYPES_CACHE_KEY", "")
    if secret and len(secret) < 16:
        raise machine.Cannot(None, "RATTLE_TYPES_CACHE_KEY is too short to keep others out: take 16 characters or more, as from `openssl rand -hex 32`")
    return (url, secret) if url and secret else None


def fetch(name):
    """What another machine put there under this name, if it is signed with our key."""
    if not (at := shared()):
        return None
    try:
        with urllib.request.urlopen(f"{at[0]}/{name}", timeout=10) as r:
            got = r.read(MOST + 1)
        if len(got) <= MOST and hmac.compare_digest(got[:32], signed(at[1], name, got[32:])):
            return gzip.decompress(got[32:])
    except (OSError, ValueError, EOFError):
        pass                                                   # not there, or not to be reached: it is built here
    return None


def send(name, data):
    token = os.environ.get("RATTLE_TYPES_CACHE_TOKEN")
    if not token or not (at := shared()):
        return
    data = gzip.compress(data, mtime=0)
    q = urllib.request.Request(f"{at[0]}/{name}", signed(at[1], name, data) + data, {"Content-Type": "application/octet-stream", "Authorization": f"Bearer {token}"}, method="PUT")
    try:
        urllib.request.urlopen(q, timeout=20).close()
    except (OSError, ValueError):
        pass


def kept(way, said, home, net=False):
    """The program of this text by this compiler, built once; with `net` it may come from another machine."""
    name = key(way, said)
    exe = Path(home) / name / ("program.exe" if sys.platform == "win32" else "program")
    if not exe.is_file():
        exe.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=home) as d:
            made = Path(d) / exe.name
            if not (net and (data := fetch(name)) and starts(made, data)):
                made = Path(d) / f"here-{exe.name}"
                make(way, said, made)
                if net:
                    send(name, made.read_bytes())
            os.replace(made, exe)
    return exe


def starts(made, data):
    """Whether a program from elsewhere runs here at all."""
    made.write_bytes(data)
    made.chmod(0o755)
    try:
        return (got := run(made, ["--"])) is not None and got[0] == ["stopped with 2"]
    except OSError:
        return False


def through_c(program, home=None, cores=False):
    """The program by the C compiler alone, from what is kept if it is there."""
    home = home or os.path.join(cache.user_folder(), "built")
    os.makedirs(home, exist_ok=True)
    return kept("c", text("c", written("c", program.units, cores=cores)), home)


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


@functools.lru_cache(maxsize=None)
def counter():
    """On a Mac with Apple silicon: a function that says how many clock cycles an ended process took, and how many of them on the fast cores.
    That number is the same on a busy machine, where the seconds can be ten times as many. None elsewhere."""
    if sys.platform != "darwin" or platform.machine() != "arm64":
        return None
    try:
        lib = ctypes.CDLL(None, use_errno=True)
        wait, usage = lib.waitid, lib.proc_pid_rusage
    except (OSError, AttributeError):
        return None

    def ask(pid):
        info, got = ctypes.create_string_buffer(256), (ctypes.c_uint64 * 80)()
        if wait(1, pid, info, 0x4 | 0x20) or usage(pid, 6, ctypes.byref(got)):      # P_PID; WEXITED, and it stays to be asked; RUSAGE_INFO_V6
            return None
        return got[2 + 30], got[2 + 39]                        # after the 16 bytes of an id: ri_cycles, ri_pcycles
    p = subprocess.Popen(["/usr/bin/true"])
    got = ask(p.pid)
    p.wait()
    return ask if got and got[0] else None


def spent_below():
    """Seconds of the processor in the programs that were run; None where the system does not say."""
    try:
        import resource
    except ImportError:
        return None
    return resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime


def run(exe, args, limit=30.0, cores="1"):
    """(what it printed, seconds of the processor, the kind of core if turns of its clock were counted), or None when it took too long
    or the system does not start a program with arguments as long as these.
    Where clock cycles are counted, a second is 4,000,000,000 of them. `cores`: how many it may use; roads are compared by the work of one."""
    count = counter()
    was, begun = spent_below(), time.perf_counter()
    try:
        p = subprocess.Popen([str(exe), *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, env={**os.environ, "BABY_CORES": cores})
    except OSError as e:
        if e.errno == errno.E2BIG or getattr(e, "winerror", None) == 206:
            return None
        raise
    late_ = []
    clock = threading.Timer(limit, lambda: (late_.append(1), p.kill()))
    clock.start()
    try:
        said = p.stdout.read()
        turns = count(p.pid) if count else None
        code = p.wait()
    finally:
        clock.cancel()
        p.stdout.close()
    if late_:
        return None
    spent = time.perf_counter() - begun if was is None else spent_below() - was
    if turns:
        spent = turns[0] / HERTZ
    return (said.splitlines() if code == 0 else [f"stopped with {code}"]), spent, None if not turns else "fast" if turns[1] >= turns[0] * 0.98 else "slow" if turns[1] <= turns[0] * 0.02 else None


# ---- the choice
def questions(program):
    """[(arguments, what must be printed)]: answers of the tree itself."""
    trees, rnd, out = {u: x[0].tree for u, x in program.units.items()}, random.Random(1), []
    for u in program.order_of():
        f = program.done[u]
        found = 0
        for k in range(4 * FEW):
            if found == FEW:
                break
            if (xs := given(f, rnd)) is None:
                continue
            args = [program.shown(u), *map(shown, xs)]
            try:
                v = meaning.Run(trees, 20_000 if k < 2 else 1_500).call(u, xs)      # it is slow: two long ones, and else short ones
            except meaning.Fault:                              # more steps than are taken here
                continue
            out.append((args, answer(f, v, xs)))
            found += 1
    return out


def work_for(program, u, exe):
    """The largest work for one function that this program does in a short time: a short run finds a quiet moment more often."""
    f, less, rnd = program.done[u], 1, random.Random(2)
    while less <= 10 ** 9:
        xs = largest(f, less, rnd)
        if xs is None:
            return None
        args = [program.shown(u), *map(shown, xs)]
        got = run(exe, args, 0.5)
        if got is not None and got[1] <= LIMIT:
            return args
        less *= 3 if got is not None and got[1] < LIMIT * 9 else 9
    return None


# ---- how fast each function is by each compiler, by fingerprint
KNOWN_WORK = """#include <stdio.h>
int main(int n, char **a) { (void)a; unsigned long long x = n; for (int i = 0; i < 2000000; i++) x = x * 6364136223846793005ull + (x >> 7) + 1; printf("%llu", x); return 0; }
"""


@functools.lru_cache(maxsize=None)
def processor():
    try:
        if sys.platform == "darwin":
            return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            return next((x.split(":", 1)[1].strip() for x in f if x.startswith("model name")), platform.machine())
    except OSError:
        return platform.processor() or platform.machine()


class Speeds:
    """What functions took: {function's fingerprint: {its work, {compiler and processor: [seconds, quiet runs]}}}, in files."""

    def __init__(self, home):
        self.home, self.known, self.best = Path(home) / "speeds", None, None
        self.home.mkdir(exist_ok=True)
        if counter():
            return
        try:
            self.known = kept("c", KNOWN_WORK, home)
            self.note = self.home / (hashlib.sha256((processor() + key("c", KNOWN_WORK)).encode()).hexdigest() + ".json")
            self.best = self.read(self.note).get("best")
        except machine.Cannot:                                 # no C here: nothing says whether it is quiet, and then little is sure
            pass

    def read(self, path):
        try:
            got = json.loads(path.read_text(encoding="utf-8"))
            return got if type(got) is dict else {}
        except (OSError, ValueError):
            return {}

    def path(self, program, u, tries):
        """By the text of the function and of all that it calls, as Baby writes it in C: the same from every language."""
        said = [program.closure(u), repr(program.done[u].params), repr(tries), str(LIMIT)]
        return self.home / (hashlib.sha256(cache.tool() + "\0".join(said).encode("utf-8", "surrogatepass")).hexdigest() + ".json")

    def by(self, way, said):
        """This compiler on this processor, for the function as it is written here."""
        return hashlib.sha256(f"{way}\0{who(way, TOOL[way]())}\0{processor()}\0{bool(counter())}\0{said}".encode("utf-8", "surrogatepass")).hexdigest()[:24]

    def tick(self):
        return run(self.known, [])[1]

    def time(self, args, exes, wait, core=None):
        """({way: (seconds, quiet runs)}, the kind of core that they are of): in turns, so that a busy time meets all of them alike.
        The two kinds of core of a Mac need different numbers of turns, so only what ran on the same kind is compared: `core`, or what comes first."""
        start, some = {}, {}                                   # {(way, kind of core): ...}
        begun, before = time.perf_counter(), self.tick() if self.known else None
        far = set()                                            # so much slower that nothing more has to be known: in cycles three times as many are no noise
        many = lambda c: min(len(some.get((w, c), ())) for w in exes if w not in far)
        kinds = (core,) if core else ("fast", "slow", "quiet")
        while True:
            if counter() and (None in {c for _, c in some}):
                least = {w: min(some[w, None]) - start[w, None] for w in exes}
                far = {w for w in exes if least[w] > 3 * min(least.values()) + 0.001}
            for w, exe in exes.items():
                if w in far:
                    continue
                got, idle = run(exe, args, 60.0), run(exe, ["--"])
                if got is None:
                    return {w: (60.0, 0)}, core
                for x, c in ((idle, idle[2]), (idle, None), (idle, "quiet")):
                    start[w, c] = min(start.get((w, c), 9e9), x[1])
                some.setdefault((w, None), []).append(got[1])
                if got[2]:
                    some.setdefault((w, got[2]), []).append(got[1])
                if self.known:
                    after = self.tick()
                    if self.best is None or min(before, after) < self.best:
                        if self.best is not None and min(before, after) < self.best * 0.95:      # it was never quiet until now
                            some = {k: v for k, v in some.items() if k[1] != "quiet"}
                        self.best = min(before, after)
                    if max(before, after) <= self.best * QUIET:
                        some.setdefault((w, "quiet"), []).append(got[1])
                    before = after
            if max(map(many, kinds)) >= ENOUGH or time.perf_counter() - begun > wait and many(None):
                break
        if self.known:
            save(self.note, {"best": self.best})
        core = core or max(kinds, key=many)
        out = {}
        for w in exes:
            c = core if some.get((w, core)) else None
            out[w] = round(max(0.0, min(some[w, c]) - start.get((w, c), start[w, None])), 6), ENOUGH if w in far else len(some.get((w, core), ()))
        return out, core


# ---- the choice
def choose(path, judge, ways, tries=None, home=None, cores=False):
    """(the program that was chosen, {what was found}, [(line, function, why it is not there)]).

    First each function is written in several ways, and C (and a second C compiler, if it is here) says which way is the best for it. That way goes
    through the other compilers. Then every function has one best road, by the way that it is written and by who compiles it, and these are put together.
    """
    net = home is None                                         # --no-cache has a folder of its own, and asks nobody else
    home = home or os.path.join(cache.user_folder(), "built")
    os.makedirs(home, exist_ok=True)
    out, texts = {}, {}                                        # why a way is left out; the plain text of the others
    units, refused = machine.units_of(path, judge)
    plain = {way: written(way, units, cores=cores) for way in dict.fromkeys(("c", *ways))}
    whole = plain["c"]
    names = whole.order_of()
    refused += [(e.line or units[u][0].line, whole.shown(u), e.why) for u, e in whole.why.items()]
    refused = sorted(set(refused))
    if not names:
        return None, {}, refused
    for way in ways:
        try:
            TOOL[way]()
            if missing := [u for u in names if u not in plain[way].order_of()]:
                raise machine.Cannot(None, f"it cannot take {', '.join(map(whole.shown, missing))}: {plain[way].why[missing[0]].why}")
            texts[way] = text(way, plain[way])
        except machine.Cannot as e:
            out[way] = e.why.split(": ")[0] if "is not here" in e.why or "is found" in e.why else e.why
    if not texts:
        raise machine.Cannot(None, "none of these compilers can be used: " + "; ".join(f"{TITLE[w]}: {r}" for w, r in out.items()))
    note = Path(home) / (hashlib.sha256("\0".join([*(key(w, t) for w, t in texts.items()), *sorted(out), *map(" ".join, tries or ())]).encode()).hexdigest() + ".json")

    done = {(way, "{}"): p for way, p in plain.items()}

    def by_style(way, style):
        at = way, json.dumps(style, sort_keys=True)
        if at not in done:
            done[at] = written(way, units, style, cores)
        return done[at]

    def said(way, style, parts=None):
        """The text of the program by this way, or by several, with the functions written so."""
        return mixed({w: by_style(w, style) for w in {"c", *parts.values()}}, parts) if way == "mix" else text(way, by_style(way, style))

    try:
        afar = not note.is_file()
        found = json.loads((fetch(note.name) or b"") if afar and net else note.read_text(encoding="utf-8"))
        if afar:                                               # what was right there is asked for once more here
            found["origins"] = []
        exe, mine = kept(found["chosen"], said(found["chosen"], found["style"], found["parts"]), home, net), origin(whole)
        if mine in found["origins"]:
            return exe, {**found, "again": True}, refused
        if right(exe, questions(whole)) is None:               # the same program from another language, file or machine: it is right for this one too
            found["origins"].append(mine)
            save(note, found)
            return exe, {**found, "again": True, "shared": "another machine" if afar else "another file"}, refused
    except (OSError, ValueError, KeyError):
        pass

    asked, speeds, exes, bad, differ = questions(whole), Speeds(home), {}, {}, []

    def program(way, style, parts=None):
        """It, built and tested; or None, and why in `bad`."""
        road = way, json.dumps(style, sort_keys=True), json.dumps(parts, sort_keys=True)
        if road not in exes and road not in bad:
            try:
                exe = kept(way, said(way, style, parts), home, net)
                if wrong := right(exe, asked):
                    bad[road] = wrong
                else:
                    exes[road] = exe
            except machine.Cannot as e:
                bad[road] = e.why
        return exes.get(road), bad.get(road)

    order = []                                                 # the work: [function, arguments, what must be printed, its file]
    for args in tries or [[whole.shown(u)] for u in names]:
        u = next((u for u in names if whole.shown(u) == args[0]), None)
        if u is None:
            raise machine.Cannot(None, f"--try {' '.join(args)}: the program does not take it")
        at = speeds.path(whole, u, args if tries else None)
        order.append({"unit": u, "args": args if tries else speeds.read(at).get("args"), "at": at})
    waited, new = [0.0], set()

    def measure(roads):
        """{road: [seconds of each piece of work, and quiet runs]}, or why a road is closed. A road is (way, {function: style})."""
        closed, tag = {}, lambda r: (r[0], json.dumps(r[1], sort_keys=True))
        took, ids = {tag(r): [] for r in roads}, {}
        progs = {tag(r): by_style("c", r[1]) for r in roads}      # the text in C stands for the way it is written
        lacks = {tag(r) for j in order for r in roads if (speeds.read(j["at"]).get("times", {}).get(speeds.by(r[0], progs[tag(r)].closure(j["unit"]))) or [0, 0])[1] < ENOUGH}
        with ThreadPoolExecutor(AT_ONCE) as pool:              # they are built and tested side by side, and timed one after the other
            list(pool.map(lambda r: program(*r), [r for r in roads if tag(r) in lacks]))
        for job in order:
            known, core = (at := speeds.read(job["at"])).get("times", {}), at.get("core")
            for r in roads:
                ids[tag(r)] = speeds.by(r[0], progs[tag(r)].closure(job["unit"]))
            here = [r for r in roads if tag(r) not in closed]
            if not job["args"] or any(known.get(ids[tag(r)], [0, 0])[1] < ENOUGH for r in here):
                run_by = {}
                for r in here:                                 # all of them, for they are compared in the same moments
                    exe, why = program(*r)
                    if exe:
                        run_by[tag(r)] = exe
                    else:
                        closed[tag(r)] = why
                if not run_by:
                    continue
                first = next(iter(run_by))
                if job["args"] is None:
                    job["args"] = work_for(whole, job["unit"], run_by[first]) or []
                args = job["args"]
                if args:
                    for t, exe in list(run_by.items()):
                        usual = job.get("usual")
                        got = run(exe, args, 60.0)
                        if "want" not in job and tries and (got is None or got[0][:1] and got[0][0].startswith("stopped with")):
                            raise machine.Cannot(None, f"--try {' '.join(args)}: " + ("it takes more than a minute" if got is None else "the program does not take it"))
                        if "want" not in job and got is not None:
                            job["want"], job["usual"], job["by"] = got[0], got[1], t
                        elif got is not None and got[0] == job["want"] and usual is not None and got[1] > max(SLOW * usual, 0.05):
                            closed[t] = f"more than {SLOW} times slower"
                            del run_by[t]
                        elif got is None or got[0] != job["want"]:
                            closed[t] = "more than a minute for one call" if got is None else f"WRONG: {' '.join(args)[:200]} is {' '.join(got[0])[:200]}, and by {TITLE[job['by'][0]]} {' '.join(job['want'])[:200]}"
                            if got is not None:
                                differ.append(t)
                            del run_by[t]
                    new.add(job["unit"])
                    begun = time.perf_counter()
                    short = min(run(run_by[first], args)[1] for _ in range(2)) - min(run(run_by[first], ["--"])[1] for _ in range(2)) < SHORT if first in run_by else False
                    if short:                                  # over too soon to be worth a choice
                        now = {t: (0.0, ENOUGH) for t in run_by}
                    else:
                        now, core = speeds.time(args, run_by, min(WAIT, max(0.0, ALL - waited[0])), core)
                    waited[0] += time.perf_counter() - begun
                    for t, (secs, runs) in now.items():
                        old = known.get(ids[t])
                        known[ids[t]] = [min(secs, old[0]), max(runs, old[1])] if old and old[1] and runs else [secs, runs] if runs or not old else old
                    save(job["at"], {"args": args, "times": known, "core": core})
            for r in here:
                if tag(r) not in closed:
                    took[tag(r)].append(known.get(ids[tag(r)], [0.0, ENOUGH]) if job["args"] else [0.0, ENOUGH])
        return {t: closed.get(t) or [(secs, runs) for secs, runs in rows] for t, rows in took.items()}

    def better(a, b, k):
        """Whether road a is clearly faster than road b at the k-th piece of work."""
        return clearly(a[k][0], b[k][0], min(a[k][1], b[k][1]))

    shown_names = [whole.shown(u) for u in names]
    good, whys, style = {}, dict(out), {}                      # {way: its times, each function written in the best way}
    tested_by = [w for w in ("c", "gcc", "clang") if w in texts]
    plainly = measure([(w, {}) for w in tested_by])
    others, seen = [], {tuple(whole.closure(u) for u in names)}
    for st in machine.STYLES[1:]:                              # a way that changes nothing here is not tried
        prog = by_style("c", {f: st for f in shown_names})
        said_so = tuple(prog.closure(u) if u in prog.order_of() else None for u in names)
        if None not in said_so and said_so not in seen:
            seen.add(said_so)
            others.append(st)
    open_ = [w for w in tested_by if type(plainly[w, "{}"]) is list]
    if others and open_:
        styled = measure([(w, {f: st for f in shown_names}) for st in others for w in open_])
        for k, job in enumerate(order):
            f = whole.shown(job["unit"])
            best = min((plainly[w, "{}"] for w in open_), key=lambda x: x[k][0])
            for st in others:
                for w in open_:
                    got = styled[w, json.dumps({g: st for g in shown_names}, sort_keys=True)]
                    if type(got) is list and better(got, best, k):
                        best = got
                        style[f] = st
        for f in list(style):                                  # what it calls is written as it was when it was timed
            for u in called(whole, next(u for u in names if whole.shown(u) == f)):
                style.setdefault(whole.shown(u), style[f])
    rows = {w: plainly[w, "{}"] for w in tested_by}
    roads = {w: (w, {}) for w in tested_by}
    if style:
        for (w, _), got in measure([(w, style) for w in open_]).items():
            if type(got) is list and clearly(sum(x[0] for x in got), sum(x[0] for x in rows[w]), min(x[1] for x in got)):
                rows[w], roads[w] = got, (w, style)
    rest = [w for w in texts if w not in tested_by]
    for (w, _), got in (measure([*[(w, style) for w in rest]]) if rest else {}).items():
        rows[w], roads[w] = got, (w, style)
    good = {w: got for w, got in rows.items() if type(got) is list}
    whys |= {w: got for w, got in rows.items() if type(got) is not list}
    if not good or differ and len(good) < 2:                   # two that differ on work that the tree was not asked about: which is right is not known
        raise machine.Cannot(None, "the programs do not agree: " + "; ".join(f"{TITLE[w]}: {r}" for w, r in whys.items()))
    ordered = [w for w in ways if w in good]
    spent, many = good, os.cpu_count() or 1
    split = [by_style("c", style).split(j["unit"]) and spent[min(spent, key=lambda w: spent[w][k][0])][k][0] > 0.002 for k, j in enumerate(order)]
    if any(split):                                             # C may share this work between the cores, and the others may not
        good = {w: [(secs / many if split[k] and w in C_LIKE else secs, runs) for k, (secs, runs) in enumerate(rows)] for w, rows in good.items()}
    total = {w: sum(x[0] for x in good[w]) for w in good}
    quiet = [min(good[w][k][1] for w in good) for k in range(len(order))]
    chosen = next(w for w in ordered if not clearly(min(total.values()), total[w], min(quiet)))      # nearly the same is the same: the first that was named
    road, parts = roads[chosen], {}
    best_of = {}                                               # {function: the way that is clearly the best for it}
    for k, job in enumerate(order):
        by = min(ordered, key=lambda w: good[w][k][0])
        if all(w == by or better(good[by], good[w], k) for w in ordered):
            best_of[whole.shown(job["unit"])] = by
    if "c" in good and len(ordered) > 1:
        for k, job in enumerate(order):                        # C stays where nobody is clearly faster than it
            by = min(ordered, key=lambda w: good[w][k][0])
            if by not in ("c", "rattle") and better(good[by], good["c"], k):
                parts[whole.shown(job["unit"])] = by
        both = sum(good[parts.get(whole.shown(j["unit"]), "c")][k][0] for k, j in enumerate(order))
        whole_one = min(ordered, key=total.get)
        if parts and both < total[chosen] * 0.99 and total[whole_one] <= both:      # one compiler alone does as well as all of them together
            chosen, road = whole_one, roads[whole_one]
        elif parts and both < total[chosen] * 0.99:            # each is faster at something: one program of them all
            exe, why = program("mix", style, parts)
            if exe:
                chosen, road = "mix", ("mix", style)
                total["mix"] = both
                spent["mix"] = [spent[parts.get(whole.shown(j["unit"]), "c")][k] for k, j in enumerate(order)]
            else:
                whys["mix"] = why
    parts = parts if chosen == "mix" else {}
    exe, why = program(*road, *([parts] if chosen == "mix" else []))
    if not exe:
        raise machine.Cannot(None, f"{TITLE[chosen]}: {why}")
    for job in order:                                          # and the work itself, once more by the program that is handed out
        if job["args"] and "want" in job and (got := run(exe, job["args"], 60.0)) is not None and got[0] != job["want"]:
            raise machine.Cannot(None, f"the program that was put together says {' '.join(got[0])[:200]} for {' '.join(job['args'])[:200]}, and must say {' '.join(job['want'])[:200]}: a mistake of baby")
    shares = {whole.shown(j["unit"]): sharing(exe, j["args"]) for k, j in enumerate(order) if split[k] and j["args"] and (chosen in C_LIKE or chosen == "mix" and parts.get(whole.shown(j["unit"]), "c") in C_LIKE)}
    if (wrong := next((f for f, s in shares.items() if s is None), None)) is not None:
        raise machine.Cannot(None, f"{wrong} gives another answer by several cores: a mistake of baby")
    total = {w: sum(x[0] for x in spent[w]) for w in total}
    found = {"cores": many, "shares": shares, "cc": machine.family(TOOL["c"]()) if "c" in texts else None, "chosen": chosen, "style": road[1], "parts": parts, "best": best_of, "tested": len(asked), "origins": [origin(whole)], "new": len(new), "sure": [q >= ENOUGH for q in quiet], "quiet": quiet,
             "turns": bool(counter()), "timed": [" ".join(j["args"] or [whole.shown(j["unit"])])[:80] for j in order],
             "ways": {w: {"seconds": round(total[w], 5), **({"each": [x[0] for x in spent[w]]} if w in spent and w != "mix" else {})} if w in total else {"out": whys[w]} for w in (*ways, "mix") if w in total or w in whys}}
    if "c" in ordered:                                         # what it is compared with: the plain way, by cc
        found["plain"] = round(sum(x[0] for x in plainly["c", "{}"]), 5)
    save(note, found)
    if net:
        send(note.name, json.dumps(found).encode())
    return exe, found, refused


def sharing(exe, args):
    """[seconds by the clock with one core, and with all of them], without what starting takes; None if the answers differ."""
    out, answers = [], set()
    for cores in ("1", ""):
        def once(what):
            begun = time.perf_counter()
            got = run(exe, what, 60.0, cores)
            answers.add(tuple(got[0]) if got and what == args else None)
            return time.perf_counter() - begun
        out.append(max(0.0, min(once(args) for _ in range(5)) - min(once(["--"]) for _ in range(5))))
    return None if len(answers - {None}) != 1 else out


def called(program, u):
    """All that a function calls, and what that calls."""
    todo, seen = [u], []
    while todo:
        v = todo.pop()
        if v not in seen:
            seen.append(v)
            todo += [n.fn for n in machine.T.walk(program.units[v][0].tree.body) if isinstance(n, machine.T.Call)]
    return seen[1:]


def clearly(a, b, quiet=99):
    """Whether a seconds are less than b by more than what is noise: the fewer quiet runs there were, the more it takes."""
    return b > max(a * (NEAR if quiet >= ENOUGH else 1.25 if quiet else 2), a + 0.00025)


def save(note, found):
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=note.parent, delete=False) as f:
        f.write(json.dumps(found))
    os.replace(f.name, note)


def told(found):
    """What was found, in lines."""
    out, turns = [], found.get("turns")
    title = {**TITLE, "c": {"clang": "C (Clang)", "gcc": "C (GCC)"}.get(found.get("cc"), "C")}
    size = (lambda t: f"{t * HERTZ / 1e6:,.1f} million clock cycles") if turns else lambda t: f"{t * 1000:,.1f} ms"
    for w, r in found["ways"].items():
        out.append(f"  {title[w]:10} " + (f"{size(r['seconds']):>10}" + ("   chosen" if w == found["chosen"] else "") if "seconds" in r else f"left out: {r['out']}"))
    if found.get("plain") and clearly(found["ways"][found["chosen"]]["seconds"], found["plain"], min(found["quiet"])):
        out.append(f"  {size(found['plain'])} by C, if every function is written in the plain way")
    timed = {t.split(" ")[0] for t in found["timed"]}
    for f in found["timed"]:
        f = f.split(" ")[0]
        by = found["parts"].get(f, found["chosen"] if found["chosen"] != "mix" else "c")
        if f in found["style"] or f in found["parts"]:
            out.append(f"    {f}: by {title[by]}" + (f", {SAID[found['style'][f]]}" if f in found["style"] else ""))
    for f, (one, all_) in found.get("shares", {}).items():
        out.append(f"    {f}: its loop is split over the cores: {one * 1000:,.1f} ms with one, {all_ * 1000:,.1f} ms with all {found['cores']}")
    if not all(found["sure"]):
        out.append("  the machine was too busy to be sure of " + ", ".join(t.split(" ")[0] for t, ok in zip(found["timed"], found["sure"]) if not ok))
    if (known := len(found["timed"]) - found.get("new", 0)) and not found.get("again"):
        out.append(f"  {known} of {len(timed)} functions had been timed before")
    end = {"another machine": "; the program was built on another machine, and is right for this file", "another file": "; the same program was there already, from another file, and is right for this one"}
    return [*out, f"  {found['tested']} answers of each are those of the tree" + end.get(found.get("shared"), "; nothing had changed, so nothing was built again" if found.get("again") else "")]


def put(exe, out):
    shutil.copy2(exe, out)
