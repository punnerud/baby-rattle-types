"""Writes README.md here, and one line in every lang/*/README.md, from results.json."""
import json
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
    return "Blood" if name == "blood" else (LANG / name / "README.md").read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()


def write():
    said = json.loads(RESULTS.read_text())
    got = said["languages"]
    ns = {n: r["mix"]["ns"] for n, r in got.items() if "ns" in r.get("mix", {})}
    rust, rows = ns["rust"], []
    for n in sorted(ns, key=ns.get):
        wide = "64" if n in WIDE else "any" if n in ANY else "decimal" if n in ("javascript", "typescript", "matlab", "scratch", "powershell") else "32"
        name = f"[Blood](https://github.com/anomalyco/blood)" if n == "blood" else f"[{title(n)}](../../lang/{n}/README.md)"
        rows.append(f"| {name} | {HOW.get(n, 'as it is run')} | {wide if n != 'clojure' else '64'} | {number(ns[n])} | {ns[n] / rust:,.1f} | {outcome(got[n].get('zero'), n)} |")
    left = [title(n) for n in got if n not in ns]
    goes = sum("goes on" in outcome(r.get("zero"), n) for n, r in got.items())
    text = PAGE.read_text(encoding="utf-8")
    table = ["| Language | Built or run | Bits of a whole number | ns for a turn | Times Rust | `split(1000, 0)` without Baby |", "|---|---|---|---:|---:|---|", *rows]
    table += ["", f"Measured on {said['machine']['chip']}." + (f" Not measured: {', '.join(left)}." if left else "") + f" {goes} of the {len(got)} go on after a division by zero, with a value that means nothing."]
    text = re.sub(r"(?s)(<!-- table -->\n).*?(<!-- end -->)", lambda m: m[1] + "\n".join(table) + "\n" + m[2], text)
    PAGE.write_text(text, encoding="utf-8")
    for f in sorted(LANG.glob("*/README.md")):
        n = f.parent.name
        if n not in ns:
            continue
        def beside(o):
            x = ns[n] / ns[o]
            return f"about the same as {o.title()}" if 0.8 <= x <= 1.25 else f"{x:,.1f} times {o.title()}" if x < 100 else f"{x:,.0f} times {o.title()}"
        others = [beside(o) for o in ("rust", "blood") if o != n and o in ns]
        line = f"<!-- bench -->\n**[Benchmarks](../../src/bench/README.md)**, against Rust and Blood: a turn of the same small loop takes {number(ns[n])} ns here, {' and '.join(others)}. Baby adds nothing to it.\n<!-- end bench -->"
        s = f.read_text(encoding="utf-8")
        s = re.sub(r"(?s)<!-- bench -->.*?<!-- end bench -->", lambda m: line, s) if "<!-- bench -->" in s else s.rstrip("\n") + "\n\n" + line + "\n"
        f.write_text(s, encoding="utf-8")
    return 0
