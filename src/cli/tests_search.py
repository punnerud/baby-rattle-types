"""The search for the cleanest code (anyport/search.py): the shorter way gives the same answers, and a wrong rewrite never gets through.

Random roundabout functions are written again as Python and run beside the old ones. Then rewrites that are wrong on purpose join the
search; they look cheap, so the search wants them, and reading back has to turn every one of them down.
"""
import os
import random
import sys
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SRC), str(SRC / "cli")]
from anyport import cli, search, translate                                    # noqa: E402

FAILED = []


def roundabout(rnd, i):
    """A function that says simple things at length."""
    k = lambda: rnd.randint(0, 9)
    def test():
        c = f"{rnd.choice(['a', 'b', 'x', 's'])} {rnd.choice(['<', '<=', '>', '>=', '==', '!='])} {rnd.choice(['a', 'b', str(k())])}"
        return f"not ({c})" if rnd.random() < 0.4 else c
    small = lambda: rnd.choice([f"x + {k()}", "a", "b", f"{k()}", "min(a, x)", "a - b", "x"])
    pieces = [
        lambda: [f"if {test()}:", f"    x = {small()}", "else:", f"    x = {small()}"],
        lambda: [f"if {test()}:", f"    if {test()}:", f"        x = {small()}"],
        lambda: ["if a < x:", "    x = a"],
        lambda: ["if x < b:", "    x = b"],
        lambda: ["i = 0", f"while i < {rnd.choice(['a', 'len(xs)', '3'])}:", f"    if s < 1000:", f"        s = s + {rnd.choice(['i', 'x', 'b'])}", "    i = i + 1"],
        lambda: ["i = 0", "while i < len(xs):", "    if xs[i] > x:", "        x = xs[i]", "    i = i + 1"],
        lambda: ["for i in range(len(xs)):", f"    if xs[i] == {k()}:", rnd.choice(["        continue", "        break", "        s = s - 1"]), "    if s < 1000:", "        s = s + xs[i]"],
        lambda: ["for i in range(len(xs)):", f"    if {test()}:", rnd.choice(["        continue", "        break", "        return x"]), f"    x = max(min(x, {k()}), xs[i])"],
        lambda: [f"if {test()}:", f"    return {small()}", "else:", f"    s = {small()}"],
        lambda: [f"x = {small()}", f"x = x + {k()}"],
    ]
    body = ["x = 0", "s = 0"]
    for _ in range(rnd.randint(1, 4)):
        body += rnd.choice(pieces)()
    body += rnd.choice([["r = s + x", "return r"], ["return s"], ["if s < x:", "    return s", "else:", "    return x"]])
    return f"# baby: (a: 0 <= self <= 9, b: 0 <= self <= 9, xs: [0 <= self <= 9]) -> int\ndef f{i}(a, b, xs):\n" + "".join(f"    {l}\n" for l in body)


def answers(text, name, many):
    space = {}
    exec(text, space)                                          # noqa: S102  our own random functions
    return [space[name](*xs) for xs in many]


def compare(seed, many, word):
    """How many functions became shorter; the answers have to stay."""
    rnd = random.Random(seed)
    text = "\n\n".join(roundabout(rnd, i) for i in range(many))
    inputs = [(rnd.randint(0, 9), rnd.randint(0, 9), [rnd.randint(0, 9) for _ in range(rnd.randint(0, 5))]) for _ in range(150)]
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "Probe.py")
        Path(path).write_text(text)
        said = []
        new, _, done = translate.translate(path, "python", cli.Judge({}), rounds=4, tell=said.append)
    for name in done:
        if answers(text, name, inputs) != answers(new, name, inputs):
            FAILED.append(f"{word}: {name} answers differently after the search:\n{new[new.index('def ' + name):][:600]}")
    return len(done), said


class Out(Exception):
    pass


def run(body, m):
    """The statements as search.same leaves them, carried out. Gives the result, or raises Out for break and continue."""
    def ev(e):
        t = e[0]
        if t in ("int", "bool"):
            return e[1]
        if t == "var":
            return m[e[1]]
        if t == "index":
            return ev(e[1])[ev(e[2])]
        if t == "if":
            return ev(e[2]) if ev(e[1]) else ev(e[3])
        if t in ("and", "or"):
            return ev(e[2]) if ev(e[1]) == (t == "and") else ev(e[1])
        if t == "un":
            return -ev(e[2]) if e[1] == "-" else not ev(e[2])
        if t == "how":
            return {"min": min, "max": max, "len": len}[e[1]](*map(ev, e[2]))
        a, b = ev(e[2]), ev(e[3])
        return {"+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b, "<": lambda: a < b, "<=": lambda: a <= b, ">": lambda: a > b, ">=": lambda: a >= b, "==": lambda: a == b, "!=": lambda: a != b}[e[1]]()

    def go(b):
        for s in b:
            if s[0] == "return":
                return ev(s[1])
            if s[0] in ("break", "continue"):
                raise Out(s[0])
            if s[0] == "set":
                m[s[1][1]] = ev(s[2])
            elif s[0] == "if":
                if (got := go(s[2] if ev(s[1]) else s[3])) is not None:
                    return got
            elif s[0] == "while":
                while ev(s[1]):
                    try:
                        if (got := go(s[2])) is not None:
                            return got
                    except Out as e:
                        if str(e) == "break":
                            break
                    go(s[3])
            else:
                raise ValueError(s[0])
        return None
    return go(body)


def normal_form(many):
    """Carried out, the normal form gives the answers of the function that it was made from; and it comes to rest."""
    rnd, shown = random.Random(11), 0
    text = "\n\n".join(roundabout(rnd, i) for i in range(many))
    from anyport import check as reader
    from anyport.profiles import BY
    p = BY["python"]
    c = reader.Checked(p, [("Probe.py", text.encode())], reader.Project(), lambda u, tree: {"too_large": False, "sites": []})
    space = {}
    exec(text, space)                                          # noqa: S102  our own random functions
    for g in c.files[0].functions:
        got = search.same(c.body_of(c.files[0], g), p, ("a", "b", "xs"))
        if search.tidy(got, True) != got and search.same(got, p, ("a", "b", "xs")) != got:
            FAILED.append(f"the normal form of {g.name} does not come to rest")
        for _ in range(40):
            xs = rnd.randint(0, 9), rnd.randint(0, 9), [rnd.randint(0, 9) for _ in range(rnd.randint(0, 5))]
            shown += 1
            if (was := space[g.name](*xs)) != (now := run(got, dict(zip(("a", "b", "xs"), xs)))):
                FAILED.append(f"the normal form of {g.name} gives {now} for {xs}, and the function {was}")
                break
    print(f"{'FAIL' if FAILED else 'ok  '} the normal form of {many} functions, carried out {shown} times")


def wrong_least(b, i, w):
    """min for max, and max for min"""
    for used, made in search.as_least(b, i, w):
        turn = lambda e: ("call", {"min": "max", "max": "min"}[e[1]], *e[2:]) if search.tagged(e) and e[0] == "call" and e[1] in ("min", "max") else e
        yield used, [tuple(turn(p) if isinstance(p, tuple) else p for p in s) for s in made]


def wrong_range(b, i, w):
    """one turn too few"""
    for used, made in search.as_range(b, i, w):
        s = made[0]
        yield used, [(*s[:2], ("int", 1, s[-1]), *s[3:])]


def wrong_drop(b, i, w):
    """a statement less"""
    if len(b) > 1 and b[i][0] in ("set", "if"):
        yield 1, []


def wrong_both(b, i, w):
    """or for and"""
    for used, made in search.both_at_once(b, i, w):
        s = made[0]
        yield used, [(s[0], ("or", *s[1][1:]), *s[2:])]


def wrong_not(b, i, w):
    """if not c: A else: B, with only the test turned"""
    s = b[i]
    if s[0] == "if" and s[1][0] == "un" and s[1][1] == "!":
        yield 1, [("if", s[1][2], *s[2:])]


def main():
    many = int(os.environ.get("MANY", "25"))
    normal_form(many * 20)
    n, said = compare(int(os.environ.get("SEED", "1")), many, "right rewrites")
    print(f"{'FAIL' if FAILED else 'ok  '} {n} of {many} written again: {'; '.join(said)}", flush=True)
    if not said or " 0 read back" in said[0]:
        FAILED.append("the search found nothing to do")
    kept, asked = search.REWRITES, []
    holds = search.Search.holds
    for bad in (wrong_least, wrong_range, wrong_drop, wrong_both, wrong_not):
        turned = []

        def watched(self, name, body):
            ok = holds(self, name, body)
            turned.append(ok)
            return ok
        search.REWRITES, search.Search.holds = (*kept, bad), watched
        before = len(FAILED)
        try:
            compare(2, max(24, many), bad.__name__)
        finally:
            search.REWRITES, search.Search.holds = kept, holds
        asked.append(turned.count(False))
        print(f"{'FAIL' if len(FAILED) > before else 'ok  '} {bad.__name__} ({bad.__doc__}): turned down {turned.count(False)} times", flush=True)
        if not turned.count(False):
            FAILED.append(f"{bad.__name__} was never tried, so nothing is shown of it")
    for opts, want in (({}, (8, None)), ({"--rounds": "3"}, (3, None)), ({"--time": "60s"}, (8, 60.0)), ({"--time": "2m"}, (8, 120.0)), ({"--time": "1.5"}, (8, 1.5))):
        if cli.longer(opts) != want:
            FAILED.append(f"{opts} is read as {cli.longer(opts)}")
    for f in FAILED[:8]:
        print("FAIL", f)
    print(f"{len(FAILED)} failure(s)")
    return bool(FAILED)


if __name__ == "__main__":
    sys.exit(main())
