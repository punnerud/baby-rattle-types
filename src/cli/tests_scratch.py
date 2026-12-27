"""Scratch projects as text and back (anyport/scratchfile.py), pictures, and the command `baby scratch`."""
import io
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import xml.dom.minidom
import zipfile
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SRC), str(SRC / "cli")]
from anyport import scratchfile                                              # noqa: E402

FAILED = []


def check(what, ok, more=""):
    if not ok:
        FAILED.append(f"{what}: {more}"[:900])


def script(rnd):
    """Random blocks, as text."""
    def num(d):
        if d <= 0 or rnd.random() < 0.3:
            return rnd.choice(["(a)", "(b)", "(score)", "(my score)", f"({rnd.randint(-9, 99)})"])
        x = lambda: num(d - 1)
        return rnd.choice([lambda: f"({x()} {rnd.choice(['+', '-', '*', '/', 'mod'])} {x()})", lambda: f"([{rnd.choice(['floor', 'abs', 'ceiling'])} v] of {x()})", lambda: f"(item {x()} of [things v])",
                           lambda: "(length of [things v])", lambda: f"(round {x()})", lambda: f"(pick random {x()} to {x()})", lambda: f"(join [hello there] {x()})"])()

    def yes(d):
        if d <= 0 or rnd.random() < 0.4:
            return f"<{num(1)} {rnd.choice(['<', '>', '='])} {num(1)}>"
        return rnd.choice([lambda: f"<{yes(d - 1)} {rnd.choice(['and', 'or'])} {yes(d - 1)}>", lambda: f"<not {yes(d - 1)}>", lambda: "<sure>"])()

    def block(d, pad):
        out = []
        for _ in range(rnd.randint(1, 3)):
            k = rnd.randint(0, 9 if d else 5)
            mouth = lambda: block(d - 1, pad + "  ")
            if k > 5:
                out += {6: lambda: [f"{pad}if {yes(1)} then", *mouth(), pad + "end"], 7: lambda: [f"{pad}if {yes(1)} then", *mouth(), pad + "else", *mouth(), pad + "end"],
                        8: lambda: [f"{pad}repeat {num(1)}", *mouth(), pad + "end"], 9: lambda: [f"{pad}repeat until {yes(1)}", *mouth(), pad + "end"]}[k]()
            else:
                out.append(pad + [f"set [score v] to {num(2)}", f"change [my score v] by {num(1)}", f"add {num(1)} to [things v]", f"replace item {num(0)} of [things v] with {num(1)}", f"say {num(1)}", f"jump {num(1)} high {yes(0)}"][k])
        return out
    return "\n".join(["// baby: (a: int, b: int, sure: bool) -> int", "define jump (a) high <b>", *block(1, ""), "", "define other thing (a) (b) <sure>", *block(3, ""), "", "when flag clicked", *[re.sub(r"\((a|b)\)", "(7)", l).replace("<sure>", "<(1) = (1)>") for l in block(2, "")], ""])


def main():
    code = lambda s: [l for l in s.splitlines() if l.strip() and not l.startswith("// sprite")]
    for seed in range(120):
        text = script(random.Random(seed))
        # `b` is a yes or no in the first block
        text = re.sub(r"(?s)define jump.*?\n\n", lambda m: m[0].replace("(b)", "(a)").replace("<sure>", "<b>"), text, count=1)
        try:
            made = scratchfile.write(text.encode())
            back = scratchfile.read(made)
        except scratchfile.Lost as e:
            check(f"seed {seed}", False, f"{e}\n{text}")
            continue
        check(f"seed {seed}: there and back", code(back) == code(text), "\n".join(f"{a}  |  {b}" for a, b in zip(code(text), code(back)) if a != b))
        check(f"seed {seed}: the same file each time", made == scratchfile.write(text.encode()))
        project = json.loads(zipfile.ZipFile(io.BytesIO(made)).read("project.json"))
        blocks = project["targets"][1]["blocks"]
        for i, b in blocks.items():                            # every link goes both ways, as Scratch wants it
            check(f"seed {seed}: next of {i}", b["next"] is None or blocks[b["next"]]["parent"] == i, b)
            for x in b["inputs"].values():
                check(f"seed {seed}: an input of {i}", not isinstance(x[1], str) or blocks[x[1]]["parent"] == i, b)
        xml.dom.minidom.parseString(scratchfile.draw(text.encode()))
    print(f"{'FAIL' if FAILED else 'ok  '} 120 random projects as .sb3 and back, and drawn")

    for bad, says in (("define f (a)\nset [f v] to (a", "bracket"), ("define f (a)\nif <a b> then\nend", "no input"), ("define f (a)\nfly to the moon", "no block that is known"), ("define f (a)\nif <(a) < (1)> then\nset [f v] to (1)", "end")):
        try:
            scratchfile.write(bad.encode())
            check(bad, False, "was written")
        except scratchfile.Lost as e:
            check(bad, says in str(e), e)
    for name in ("5", "a+b", "x v"):                           # names that the text could not tell from something else
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("project.json", json.dumps({"targets": [{"name": "S", "comments": {}, "blocks": {"a": {"opcode": "looks_say", "next": None, "parent": None, "topLevel": True, "x": 0, "y": 0, "fields": {}, "shadow": False,
                                                                                                           "inputs": {"MESSAGE": [3, [12, name, "id"], [10, ""]]}}}}]}))
        try:
            check(f"the variable {name}", False, scratchfile.read(z.getvalue()))
        except scratchfile.Lost:
            pass

    baby = [sys.executable, "-m", "rattle_types", "scratch"]
    env = {**os.environ, "PYTHONPATH": str(SRC)}
    with tempfile.TemporaryDirectory() as d:
        Path(d, "shop.py").write_text("# baby: (a: 0 <= self <= 9, b: 1 <= self <= 9) -> 0 <= self <= 9\ndef share(a, b):\n    return a // b\n")
        run = lambda *a: subprocess.run([*baby, *a], capture_output=True, text=True, cwd=d, env=env)
        for a, b in (("shop.py", "shop.svg"), ("shop.py", "shop.sb3"), ("shop.sb3", "again.scratch")):
            r = run(a, "--out", b)
            check(f"{a} to {b}", r.returncode == 0 and Path(d, b).stat().st_size > 100, r.stderr)
        check("the text", "set [share v] to ([floor v] of ((a) / (b)))" in Path(d, "again.scratch").read_text(), Path(d, "again.scratch").read_text())
        r = subprocess.run([*baby[:-1], "again.scratch"], capture_output=True, text=True, cwd=d, env=env)
        check("the check of it", r.returncode == 0, r.stdout + r.stderr)
        check("written over", run("shop.py", "--out", "shop.svg").returncode == 2)
        check("a name that is no kind", run("shop.py", "--out", "shop.png").returncode == 2)
    print(f"{'FAIL' if FAILED else 'ok  '} what has no text is named, and the command")
    for f in FAILED[:8]:
        print("FAIL", f)
    return bool(FAILED)


if __name__ == "__main__":
    sys.exit(main())
