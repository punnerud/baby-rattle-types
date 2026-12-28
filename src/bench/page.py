"""Writes README.md here, and one line in every lang/*/README.md, from results.json."""
import json
import math
import re
from pathlib import Path

from run import ANY, HERE, HOW, LANG, PAGE, RESULTS, WIDE

SAYS = [r"attempt to divide by zero", r"ZeroDivisionError", r"DivisionByZeroError[^;.!]*?Division by zero|Division by zero", r"ArithmeticException: (?:/ by zero|Divide by zero)", r"integer divide by zero",
        r"IntegerDivisionByZeroException", r"DivideByZeroException", r"division by zero", r"Illegal division by zero", r"divided by 0", r"division by 0", r"Attempted to divide by zero", r"attempt to perform 'n//0'",
        r"DivideError: integer division error", r"CONSTRAINT_ERROR[^:]*: [\w.]+:\d+ divide by zero", r"DIVISION-BY-ZERO", r"division_by_zero", r"Divide by zero", r"Numerical overflow", r"EDivByZero|Runtime error 200", r"Division by zero"]


def outcome(z, name):
    if not z or "left out" in z or "failed" in z:
        return "not measured"
    if not z["built"]:
        return "refused when it is built"
    if z["code"]:
        m = next((m for w in SAYS if (m := re.search(w, z["says"], re.I))), None)
        return "stops: " + (m[0] if m else "killed by a signal" if z["code"] < 0 or z["code"] > 128 else "an error") + (", an accident of the build" if name in ("c", "objc", "cpp") else "")
    return f"**goes on** with `{z['says'].split()[0] if z['says'] else ''}`" + (", and prints an error" if z.get("said") else "") + (", an accident of the build" if name in ("c", "objc", "cpp") else "")


def number(x):
    return f"{x:,.1f}" if x < 100 else f"{x:,.0f}"


def title(name):
    return (LANG / name / "README.md").read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()


def ranges(xs):
    xs = sorted(xs)
    return f"{number(xs[0])} to {number(xs[-1])}" if number(xs[0]) != number(xs[-1]) else number(xs[0])


def write():
    said = json.loads(RESULTS.read_text())
    got = said["languages"]
    of = lambda way: {n: r[way]["ns"] for n, r in got.items() if "ns" in r.get(way, {})}
    ns, baby, rattle = of("mix"), of("baby"), of("rattle")
    rows = []
    for n in sorted(ns, key=ns.get):
        wide = "64" if n in WIDE else "any" if n in ANY else "decimal" if n in ("javascript", "typescript", "matlab", "scratch", "powershell") else "32"
        mine = f"{number(baby[n])} | {times(ns[n] / baby[n])}" if n in baby else "not measured | "
        rows.append(f"| [{title(n)}](../../lang/{n}/README.md) | {HOW.get(n, 'as it is run')} | {wide if n != 'clojure' else '64'} | {number(ns[n])} | {mine} | {number(rattle[n]) if n in rattle else 'not measured'} | {outcome(got[n].get('zero'), n)} |")
    left = [title(n) for n in got if n not in ns]
    goes = sum("goes on" in outcome(r.get("zero"), n) for n, r in got.items())
    table = ["| Language | Its own compiler | Bits of a whole number | Its own, ns | **Built by Baby, ns** | Times faster | Baby to Rattle, ns | `split(1000, 0)` without Baby |", "|---|---|---|---:|---:|---:|---:|---|", *rows]
    table += ["", f"Measured on {said['machine']['chip']}, in nanoseconds for a turn." + (f" Not measured: {', '.join(left)}." if left else "")
              + f" {goes} of the {len(got)} go on after a division by zero, with a value that means nothing."]
    if "hand" in said:
        table += ["", f"The same loop [written by hand](programs/hand/mix.c) in C, by somebody who worked out the ranges first: **{number(said['hand']['ns'])} ns**."]
    text = put(PAGE.read_text(encoding="utf-8"), "table", table)
    if "more" in said:
        what = {"shared": "`shared`: the greatest common divisor, 20 million times", "primes": "`primes`: which numbers to a million are prime", "digits": "`digits`: the sum of the digits, 20 million times"}
        ways = ("rust", "baby from rust", "rattle from rust")
        rows = [f"| {what[k]} | " + " | ".join(number(r[w]["ns"]) for w in ways) + " |" for k, r in said["more"].items()]
        text = put(text, "more", ["| | Rust's own compiler | Built by Baby | Baby to Rattle |", "|---|---:|---:|---:|", *rows])
    if "roads" in said:
        rows = [f"| `{k}` | {r['rust']:.2f} | {r['plain']:.2f} | **{r['auto']:.2f}** | {r['rust'] / r['auto']:.1f} | {r['by']}, {r['style']} |" for k, r in said["roads"].items()]
        text = put(text, "roads", ["| | Rust's own compiler | Baby, the plain way | **Baby, `--with auto`** | Times faster than Rust | The road that was found |", "|---|---:|---:|---:|---:|---|", *rows, "", f"Measured on the {' and the '.join({'fast': 'fast', 'slow': 'energy-saving'}.get(c, c) for c in sorted({r['core'] for r in said['roads'].values()}))} cores of {said['machine']['chip']}."])
    if "together" in said:
        r, ways = said["together"], ("rustc", "c", "gcc", "rust", "blood", "together")
        name = {"c": "Clang", "gcc": "GCC", "rust": "Rust", "blood": "Blood"}
        line = lambda x: " | ".join(f"**{x[w]:.2f}**" if w == "together" else f"{x[w]:.2f}" for w in ways)
        mean = {w: math.exp(sum(math.log(x[w]) for x in r["functions"].values()) / len(r["functions"])) for w in ways}
        table = ["| | Rust's own compiler | Baby by Clang | Baby by GCC | Baby by Rust | Baby by Blood | **Baby, several in one program** | Made by |", "|---|---:|---:|---:|---:|---:|---:|---|"]
        table += [f"| `{k}` | {line(x)} | {name[x['by']]} |" for k, x in r["functions"].items()] + [f"| Geometric mean | {line(mean)} | |"]
        alone = min((w for w in ways[1:-1]), key=mean.get)
        table += ["", f"Measured on the fast cores of {r['chip']}, the median of {r['runs']} runs. In the mean the program of several takes {mean['rustc'] / mean['together']:.1f} times fewer cycles than Rust's own compiler gives, "
                  f"and {100 * (1 - mean['together'] / mean[alone]):.0f}% fewer than Baby by {name[alone]} alone, the best of the single ones."]
        text = put(text, "together", table)
        front = HERE.parent.parent / "README.md"
        few = lambda v: f"{v:.2f}" if v < 10 else f"{v:.1f}"
        cells = lambda x: [few(x[w]) for w in ways]
        full = drawn(["Function", "Plain Rust", "Clang", "GCC", "Rust", "Blood", "Combined", "Chosen"],
                     [[k, *cells(x), name[x["by"]]] for k, x in r["functions"].items()] + [["Mean", *cells(mean), ""]])
        full += ["", f"Clock cycles for each turn on {r['chip']}, the median of {r['runs']} runs; fewer is better. *Mean* is the geometric mean, where the combined program is **{mean['rustc'] / mean['together']:.1f} times as fast as plain Rust**."]
        if "cores" in said:
            c = said["cores"]
            ms = lambda v: f"{v:.1f}"
            told = ["| Function | Plain Rust, ms | Baby by C, one core, ms | **`--cores`, ms** | Against one core | Against plain Rust |", "|---|---:|---:|---:|---:|---:|"]
            told += [f"| `{k}` | {ms(x['rustc'])} | {ms(x['one'])} | **{ms(x['all'])}** | {x['one'] / x['all']:.1f} | {x['rustc'] / x['all']:.1f} |" for k, x in c["functions"].items()]
            told += ["", f"Milliseconds by the clock on {c['chip']} with {c['cores']} cores, four fast and four slow, the median of {c['runs']} runs, without what starting takes."]
            text = put(text, "cores", told)
        front.write_text(put(front.read_text(encoding="utf-8"), "speed", full), encoding="utf-8")
    PAGE.write_text(text, encoding="utf-8")
    for f in sorted(LANG.glob("*/README.md")):
        n = f.parent.name
        if n not in ns:
            continue

        def beside(o):
            x = ns[n] / ns[o]
            return f"about the same as {title(o)}" if 0.8 <= x <= 1.25 else f"{x:,.1f} times {title(o)}" if x < 100 else f"{x:,.0f} times {title(o)}"
        others = f", {beside('rust')}" if n != "rust" else ""
        line = f"<!-- bench -->\n**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes {number(ns[n])} ns with the language's own compiler{others}."
        line += f" The same file [built by Baby](../COMPILE.md) takes {number(baby[n])} ns." if n in baby else ""
        line += "\n<!-- end bench -->"
        s = f.read_text(encoding="utf-8")
        s = re.sub(r"(?s)<!-- bench -->.*?<!-- end bench -->", lambda m: line, s) if "<!-- bench -->" in s else s.rstrip("\n") + "\n\n" + line + "\n"
        f.write_text(s, encoding="utf-8")
    print("built by Baby:", ranges(baby.values()), " by Rattle:", ranges(rattle.values()), " missing:", sorted(set(ns) - set(baby)), sorted(set(ns) - set(rattle)))
    return 0


def drawn(head, rows):
    """A table with lines around every cell, as in a terminal. The first and last column stand to the left."""
    wide = [max(len(r[k]) for r in [head, *rows]) for k in range(len(head))]
    line = lambda a, b, c: a + b.join("─" * (w + 2) for w in wide) + c
    row = lambda r: "│" + "│".join(f" {x:<{w}} " if k in (0, len(wide) - 1) else f" {x:>{w}} " for k, (x, w) in enumerate(zip(r, wide))) + "│"
    top = "│" + "│".join(f" {x:^{w}} " for x, w in zip(head, wide)) + "│"
    return ["```text", line("┌", "┬", "┐"), top, *(x for r in rows for x in (line("├", "┼", "┤"), row(r))), line("└", "┴", "┘"), "```"]


def times(x):
    return f"{x:,.1f}" if x < 100 else f"{x:,.0f}"


def put(text, name, lines):
    assert f"<!-- {name} -->" in text, name
    return re.sub(rf"(?s)(<!-- {name} -->\n).*?(<!-- end -->)", lambda m: m[1] + "\n".join(lines) + "\n" + m[2], text)
