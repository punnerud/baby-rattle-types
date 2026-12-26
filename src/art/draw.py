"""The pictures of "How it works" on the front page, in light and dark: `python3 src/art/draw.py` writes them beside this file.

One thing in each, 800 wide with letters of at least 22, so that they can be read on a phone too. What they show is what the tool says of
the functions in lang/python/examples/tickets.py, lang/java/examples/Tickets.java and lang/c/examples/tickets.c.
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
        if font == MONO and x + len(s) * size * 0.61 > W - 34:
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
    p.card(["type Price = 0 <= self <= 10000", "type Percent = 0 <= self <= 100"], "rattle.types")
    p.card([("# baby: (price: Price, off: Percent) -> Price", "say"), "def reduced(price, off):", "    return price * (100 - off) // 100"])
    p.card([("# baby: (price: Price, age: int) -> Price", "say"), "def fare(price, age):", "    if age < 12:", "        return reduced(price, 50)", "    return price"])
    p.card([("# baby: (prices: [Price], age: int) -> Price", "say"), "def dearest(prices, age):", "    return reduce(lambda most, p:", "        max(most, fare(p, age)), prices, 0)"], "Python")


def same(p):
    p.card([("// baby: (prices: [Price], age: int) -> Price", "say"), "static int dearest(int[] prices, int age) {", "    return Arrays.stream(prices)", "        .map(p -> fare(p, age))",
            "        .reduce(0, (a, b) -> Math.max(a, b));", "}"], "Java")
    p.card([("// baby: (p: [Price; n], n: int, a: int) -> Price", "say"), "int dearest(const int *p, int n, int a) {", "    int most = 0;", "    for (int i = 0; i < n; i++) {",
            "        int f = fare(p[i], a);", "        if (f > most) { most = f; }", "    }", "    return most;", "}"], "C")


def ast(p):
    for name, op, extra in (("Python", "comparison_operator  age < 12", "call"), ("C", "binary_expression  age < 12", "call_expression")):
        p.card(["if_statement", f"├─ {op}", "└─ return_statement", f"   └─ {extra}  reduced(price, 50)", "return_statement  price"], name)


def tree(p):
    top = p.y
    for i, name in enumerate(("Python", "Java", "C")):
        x = 150 + i * 250
        p.text(x, top + 20, name, "name", 25, SANS, 700, "middle")
        p.y = top + 42
        p.arrow(x)
    p.y = top + 84
    p.card(["If  age < 12", "└─ Return", "   └─ Call reduced      0 <= self <= 10000", "      ├─ price          0 <= self <= 10000", "      └─ 50             0 <= self <= 100",
            "Return", "└─ price                0 <= self <= 10000"], edge="say", fill="tree")


def proof(p):
    p.card([("✓ reduced gives a Price for every Percent", "say"), ("✓ fare gives a Price in both branches", "say"), ("✓ most is a Price after every turn", "say"), ("✓ no index outside, and nothing overflows", "say")], edge="say")
    for code, says in (("reduced(price, 150)", "this value breaks its type: Percent"), ("price * (100 + off) / 100", "not shown to be a Price"), ("for (int i = 0; i <= n; i++)", "the index may be out of range")):
        p.card([code, (says, "bad")], edge="bad")


def runs(p):
    p.card(["LOAD_FAST  age", "COMPARE_OP  < 12", "POP_JUMP_IF_FALSE", "LOAD_GLOBAL  reduced ; CALL"], "Python bytecode")
    p.card(["iload_1 ; bipush 12", "if_icmpge", "invokestatic  reduced"], "JVM bytecode")
    p.card(["cmp  w1, #11", "b.gt", "mov  w1, #50 ; b  _reduced"], "C, arm64 machine code")


PICTURES = {"1-source": (source, "Three functions in Python with arithmetic, an if and a reduce over a list, and one comment above each"),
            "2-same": (same, "The last of the three in Java, with map and reduce, and in C, with a loop"), "3-ast": (ast, "The syntax tree of the function with the if, in Python and in C"),
            "4-tree": (tree, "Python, Java and C become the same small tree, with what each value may be"),
            "5-proof": (proof, "What is proved of the three functions, and what is said of three mistakes in them"), "6-runs": (runs, "The bytecode or machine code that each language's own tools make of the if")}

if __name__ == "__main__":
    for name, (draw, label) in PICTURES.items():
        for end, colours in (("", LIGHT), ("-dark", DARK)):
            p = Picture(colours)
            draw(p)
            Path(__file__).with_name(f"how-{name}{end}.svg").write_text(p.svg(label), encoding="utf-8")
