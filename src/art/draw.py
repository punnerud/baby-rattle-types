"""The pictures of "How it works" on the front page, in light and dark: `python3 src/art/draw.py` writes them beside this file.

One thing in each, 800 wide with letters of at least 22, so that they can be read on a phone too. What they show is what the tool says of
these three functions.
"""
from html import escape
from pathlib import Path

W, SIZE, LINE = 800, 23, 34
MONO, SANS = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace", "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
DARK = dict(back="#0f172a", frame="#64748b", card="#1e293b", edge="#475569", text="#e2e8f0", say="#34d399", name="#60a5fa", bad="#fbbf24", tree="#14322b")
LIGHT = dict(back="#dde1e7", frame="#1e2a4a", card="#ffffff", edge="#1e2a4a", text="#05081a", say="#04603f", name="#1e40af", bad="#8a2c02", tree="#e3f5ec")


class Picture:
    def __init__(self, colours):
        self.c, self.out, self.y = colours, [], 30

    def text(self, x, y, s, colour="text", size=SIZE, font=MONO, weight=400, anchor="start"):
        if font == MONO and x + len(s) * size * 0.61 > W - 40:
            raise SystemExit(f"too wide: {s}")
        self.out.append(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" fill="{self.c[colour]}" text-anchor="{anchor}" xml:space="preserve">{escape(s)}</text>')

    def card(self, lines, label="", x=30, wide=W - 60, edge="edge", fill="card", below=18):
        """Lines are (text, colour) or a text. The label stands at the bottom right."""
        high = len(lines) * LINE + 26
        self.out.append(f'<rect x="{x}" y="{self.y}" width="{wide}" height="{high}" rx="12" fill="{self.c[fill]}" stroke="{self.c[edge]}" stroke-width="2"/>')
        for i, l in enumerate(lines):
            s, colour = l if isinstance(l, tuple) else (l, "text")
            self.text(x + 20, self.y + 37 + i * LINE, s, colour, weight=700 if colour in ("bad",) or s[:1] == "✓" else 400)
        if label:
            self.text(x + wide - 20, self.y + high - 23, label, "name", 22, SANS, 700, "end")
        self.y += high + below

    def arrow(self, x, high=44):
        a, b = self.y - 8, self.y + high - 14
        self.out.append(f'<path d="M{x} {a} V{b} M{x - 9} {b - 11} L{x} {b} L{x + 9} {b - 11}" stroke="{self.c["say"]}" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')

    def svg(self, label):
        h = self.y + 12
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="{escape(label)}">\n'
                f'<rect x="3" y="3" width="{W - 6}" height="{h - 6}" rx="18" fill="{self.c["back"]}" stroke="{self.c["frame"]}" stroke-width="5"/>\n' + "\n".join(self.out) + "\n</svg>\n")


def source(p):
    p.card(["type Money = 0 <= self <= 1000000", "type Seats = 1 <= self <= 500"], "rattle.types")
    line = " rattle: (total: Money, seats: Seats) -> int"
    p.card([("#" + line, "say"), "def each(total, seats):", "    return total // seats"], "Python")
    for name in ("Java", "C"):
        p.card([("//" + line, "say"), "int each(int total, int seats) {", "    return total / seats; }"], name)


def ast(p):
    for name, op in (("Python", "binary_operator  //"), ("Java and C", "binary_expression  /")):
        p.card(["return_statement", f"└─ {op}", "   ├─ identifier  total", "   └─ identifier  seats"], name)


def tree(p):
    top = p.y
    for i, name in enumerate(("Python", "Java", "C")):
        x = 150 + i * 250
        p.text(x, top + 20, name, "name", 25, SANS, 700, "middle")
        p.y = top + 42
        p.arrow(x)
    p.y = top + 84
    p.card(["Return", "└─ floordiv", "   ├─ total   0 <= self <= 1000000", "   └─ seats   1 <= self <= 500"], edge="say", fill="tree")


def proof(p):
    p.card([("✓ seats is never 0", "say"), ("✓ the result fits", "say")], "Seats from 1", edge="say")
    p.card([("each.py:3:12:   the divisor may be 0", "bad"), ("Each.java:4:12: the divisor may be 0", "bad"), ("each.c:3:12:    the divisor may be 0", "bad")], "Seats from 0", edge="bad")


def runs(p):
    p.card(["LOAD_FAST  total, seats", "BINARY_OP  //", "RETURN_VALUE"], "Python bytecode")
    p.card(["iload_0 ; iload_1", "idiv", "ireturn"], "JVM bytecode")
    p.card(["sdiv  w0, w0, w1", "ret"], "C, arm64 machine code")


PICTURES = {"1-source": (source, "The same comment above the same function in Python, Java and C"), "2-ast": (ast, "The syntax tree of the division in each language"),
            "3-tree": (tree, "Python, Java and C become the same small tree, with what total and seats may be"),
            "4-proof": (proof, "Proved: seats is never 0 and the result fits. If seats may be 0, all three are stopped"), "5-runs": (runs, "The bytecode or machine code that each language's own tools make")}

if __name__ == "__main__":
    for name, (draw, label) in PICTURES.items():
        for end, colours in (("", LIGHT), ("-dark", DARK)):
            p = Picture(colours)
            draw(p)
            Path(__file__).with_name(f"how-{name}{end}.svg").write_text(p.svg(label), encoding="utf-8")
