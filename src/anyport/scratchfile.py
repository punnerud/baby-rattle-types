"""An .sb3 file as the text that scratch.py reads, that text as an .sb3 file, and the blocks as a picture.

    baby scratch game.sb3 --out game.scratch        # what git can compare and merge
    baby scratch game.scratch --out game.sb3        # a new project, to open in Scratch
    baby scratch game.scratch --out game.svg        # the blocks, drawn

The text holds the scripts, not costumes and sounds. A block that has no text here stops the way back, and is named.
"""
import hashlib
import io
import json
import re
import zipfile

from . import scratch
from .scratch import chosen, inside, shape
from .syntax import text

N, S, C, STACK = 4, 10, None, "stack"
# text: (opcode, [one of: (input, shadow type), ("field", NAME), ("list", NAME), ("variable", NAME), a condition: (input, None)], a mouth's names)
BLOCKS = {
    "set _ to _": ("data_setvariableto", [("variable", "VARIABLE"), ("VALUE", S)]), "change _ by _": ("data_changevariableby", [("variable", "VARIABLE"), ("VALUE", N)]),
    "if _ then": ("control_if", [("CONDITION", C)]), "repeat _": ("control_repeat", [("TIMES", 6)]), "repeat until _": ("control_repeat_until", [("CONDITION", C)]), "forever": ("control_forever", []),
    "stop _": ("control_stop", [("field", "STOP_OPTION")]), "add _ to _": ("data_addtolist", [("ITEM", S), ("list", "LIST")]), "delete _ of _": ("data_deleteoflist", [("INDEX", 7), ("list", "LIST")]),
    "delete all of _": ("data_deletealloflist", [("list", "LIST")]), "insert _ at _ of _": ("data_insertatlist", [("ITEM", S), ("INDEX", 7), ("list", "LIST")]),
    "replace item _ of _ with _": ("data_replaceitemoflist", [("INDEX", 7), ("list", "LIST"), ("ITEM", S)]), "say _": ("looks_say", [("MESSAGE", S)]),
    "say _ for _ seconds": ("looks_sayforsecs", [("MESSAGE", S), ("SECS", N)]), "think _": ("looks_think", [("MESSAGE", S)]), "ask _ and wait": ("sensing_askandwait", [("QUESTION", S)]),
    "wait _ seconds": ("control_wait", [("DURATION", 5)]), "wait until _": ("control_wait_until", [("CONDITION", C)]), "move _ steps": ("motion_movesteps", [("STEPS", N)]), "show": ("looks_show", []), "hide": ("looks_hide", []),
    "when flag clicked": ("event_whenflagclicked", []), "when _ key pressed": ("event_whenkeypressed", [("field", "KEY_OPTION")]), "when this sprite clicked": ("event_whenthisspriteclicked", []),
}
VALUES = {
    "_ + _": ("operator_add", [("NUM1", N), ("NUM2", N)]), "_ - _": ("operator_subtract", [("NUM1", N), ("NUM2", N)]), "_ * _": ("operator_multiply", [("NUM1", N), ("NUM2", N)]),
    "_ / _": ("operator_divide", [("NUM1", N), ("NUM2", N)]), "_ mod _": ("operator_mod", [("NUM1", N), ("NUM2", N)]), "round _": ("operator_round", [("NUM", N)]),
    "pick random _ to _": ("operator_random", [("FROM", N), ("TO", N)]), "_ < _": ("operator_lt", [("OPERAND1", S), ("OPERAND2", S)]), "_ > _": ("operator_gt", [("OPERAND1", S), ("OPERAND2", S)]),
    "_ = _": ("operator_equals", [("OPERAND1", S), ("OPERAND2", S)]), "_ and _": ("operator_and", [("OPERAND1", C), ("OPERAND2", C)]), "_ or _": ("operator_or", [("OPERAND1", C), ("OPERAND2", C)]),
    "not _": ("operator_not", [("OPERAND", C)]), "item _ of _": ("data_itemoflist", [("INDEX", 7), ("list", "LIST")]), "length of _": ("data_lengthoflist", [("list", "LIST")]),
    "join _ _": ("operator_join", [("STRING1", S), ("STRING2", S)]), "_ of _": ("operator_mathop", [("field", "OPERATOR"), ("NUM", N)]), "answer": ("sensing_answer", []),
}
BOOLEANS = {"operator_lt", "operator_gt", "operator_equals", "operator_and", "operator_or", "operator_not", "argument_reporter_boolean"}
BACK = {op: (s, parts) for table in (BLOCKS, VALUES) for s, (op, parts) in table.items()}


class Lost(Exception):
    """Something that has no counterpart on the other side."""


# ---------------------------------------------------------------- .sb3 to text

def read(data):
    """The text of an .sb3 file."""
    try:
        project = json.loads(zipfile.ZipFile(io.BytesIO(data)).read("project.json"))
    except (zipfile.BadZipFile, KeyError, ValueError) as e:
        raise Lost(f"this is no Scratch 3 project: {e}") from None
    out = []
    for t in project["targets"]:
        blocks, notes = t["blocks"], {c.get("blockId"): c["text"] for c in t.get("comments", {}).values()}
        tops = sorted((b["y"], b["x"], i) for i, b in blocks.items() if isinstance(b, dict) and b.get("topLevel"))
        if tops:
            out.append(f"// sprite: {t['name']}\n")
        for _, _, i in tops:
            said = notes.get(i, "")
            out.append("".join(f"// {x}\n" for x in said.splitlines()) + "\n".join(lines(blocks, i, "", [], notes)) + "\n")
    return "\n".join(out)


def lines(blocks, i, pad, args, notes, top=True):
    out = []
    while i:
        b = blocks[i]
        op = b["opcode"]
        tail = "" if top or i not in notes else "  // " + " ".join(notes[i].split())
        top = False
        if op == "procedures_definition":
            m = blocks[b["inputs"]["custom_block"][1]]["mutation"]
            names = iter(json.loads(m["argumentnames"]))
            args = [x for x in json.loads(m["argumentnames"])]
            line = "define " + re.sub(r"%[sbn]", lambda x: ("<{}>" if x[0] == "%b" else "({})").format(next(names)), m["proccode"])
            if str(m.get("warp")).lower() != "true":
                tail += "  // " + scratch.REFRESH
        elif op == "procedures_call":
            m, ids = b["mutation"], iter(json.loads(b["mutation"]["argumentids"]))
            line = re.sub(r"%[sbn]", lambda x: written(blocks, b, next(ids), args, x[0] == "%b"), m["proccode"])
        elif op == "event_whenbroadcastreceived":
            line = f"when I receive [{b['fields']['BROADCAST_OPTION'][0]} v]"
        elif op in ("event_broadcast", "event_broadcastandwait"):
            line = "broadcast " + written(blocks, b, "BROADCAST_INPUT", args) + (" and wait" if op.endswith("wait") else "")
        elif op == "control_if_else":
            line = f"if {written(blocks, b, 'CONDITION', args, True)} then"
        elif op in BACK:
            line = filled(blocks, b, args)
        else:                                                  # said by its name, so that a reader sees that something stands here
            line = " ".join([op.replace("_", " "), *(written(blocks, b, k, args) for k in b["inputs"] if not k.startswith("SUBSTACK")), *(f"[{v[0]} v]" for v in b["fields"].values())])
        out.append(pad + line + tail)
        if op in ("control_if", "control_if_else", "control_repeat", "control_repeat_until", "control_forever") or "SUBSTACK" in b["inputs"]:
            mouth = lambda k: lines(blocks, (b["inputs"].get(k) or [2, None])[1], pad + "  ", args, notes, False)
            out += mouth("SUBSTACK")
            if op == "control_if_else":
                out += [pad + "else", *mouth("SUBSTACK2")]
            out.append(pad + "end")
        i = b.get("next")
    return out


def filled(blocks, b, args):
    s, parts = BACK[b["opcode"]]
    it = iter(parts)

    def one(_):
        k, what = next(it)
        if k in ("field", "list", "variable"):
            return f"[{b['fields'][what][0]} v]"
        return written(blocks, b, k, args, what is C)
    return re.sub("_", one, s)


def written(blocks, b, k, args, yes=False):
    got = b["inputs"].get(k)
    x = got[1] if got else None
    if x is None:
        return "<>" if yes else "()"
    if isinstance(x, list):
        kind, v = x[0], str(x[1])
        if kind == 12:
            if v in args or re.fullmatch(r"-?[\d.]+", v) or not re.fullmatch(r"\w+( \w+)*", v) or v.endswith(" v"):
                raise Lost(f"the variable {v!r}: its name is a number, has signs in it, or is also the name of an input, so the text could not tell them apart. Give it another name in Scratch")
            return f"({v})"
        if kind == 11:
            return f"[{v} v]"
        if kind == 13:
            raise Lost(f"the list {v!r} is used as one value")
        if "]" in v or "\n" in v or v.endswith(" v"):
            raise Lost(f"the text {v[:30]!r}")
        return f"({v})" if re.fullmatch(r"-?\d+(\.\d+)?", v) else f"[{v}]"
    r = blocks[x]
    op = r["opcode"]
    if op in ("argument_reporter_string_number", "argument_reporter_boolean"):
        s = r["fields"]["VALUE"][0]
    elif op in BACK:
        s = filled(blocks, r, args)
    elif r.get("shadow") and r["fields"]:
        return f"[{next(iter(r['fields'].values()))[0]} v]"
    else:
        s = " ".join([op.replace("_", " "), *(written(blocks, r, k, args) for k in r["inputs"]), *(f"[{v[0]} v]" for v in r["fields"].values())])
    return f"<{s}>" if op in BOOLEANS or yes else f"({s})"


# ---------------------------------------------------------------- text to .sb3

class Project:
    def __init__(self, data):
        self.tree, self.blocks, self.variables, self.lists, self.comments, self.made, self.y = scratch.root(data, None), {}, {}, {}, {}, 0, 40
        if self.tree.has_error:
            bad = next(n for n in scratch.own_nodes(self.tree) if n.type == "ERROR")
            raise Lost(f"line {bad.start_point[0] + 1}: {text(bad)[:60]}: a bracket is not closed")
        self.own = {}
        for n in self.tree.children:
            if n.type == "function":
                self.define(scratch.head(n))
        note = []
        for n in self.tree.children:
            if n.type == "comment":
                note.append(text(n)[2:].strip())
                continue
            self.script(n, "\n".join(x for x in note if not x.startswith("sprite:")))
            note = []

    def id(self, kind="b"):
        self.made += 1
        return f"{kind}{self.made}"

    def define(self, h):
        names, code = [], []
        for x in h.children[1:]:
            if x.type == "word":
                code.append(text(x))
            else:
                names.append(inside(x))
                code.append("%b" if x.type == "angle" else "%s")
        ids = [self.id("a") for _ in names]
        self.own[shape(h).removeprefix("define ")] = " ".join(code), ids, names

    def put(self, op, parent, top=False, **more):
        i = self.id()
        self.blocks[i] = {"opcode": op, "next": None, "parent": parent, "inputs": {}, "fields": {}, "shadow": False, "topLevel": top, **more}
        return i, self.blocks[i]

    def script(self, n, note):
        rows, at, args = [x for x in n.children if x.type != "comment"], 0, {}
        first, prev = None, None
        if n.type == "function":
            code, ids, names = self.own[shape(rows[0]).removeprefix("define ")]
            i, b = self.put("procedures_definition", None, True, x=40, y=self.y)
            j, proto = self.put("procedures_prototype", i, shadow=True)
            b["inputs"]["custom_block"] = [1, j]
            args = {q: "b" if x.type == "angle" else "s" for q, x in zip(names, [x for x in rows[0].children if x.type != "word"])}
            proto["mutation"] = {"tagName": "mutation", "children": [], "proccode": code, "argumentids": json.dumps(ids), "argumentnames": json.dumps(names),
                                 "argumentdefaults": json.dumps(["false" if args[q] == "b" else "" for q in names]), "warp": "false" if any(scratch.REFRESH in text(x) for x in n.children if x.type == "comment") else "true"}
            for a, q in zip(ids, names):
                r, rb = self.put("argument_reporter_boolean" if args[q] == "b" else "argument_reporter_string_number", j, shadow=True)
                rb["fields"]["VALUE"], proto["inputs"][a] = [q, None], [1, r]
            first, prev, at = i, i, 1
        f, _ = self.chain(rows, at, prev, args, n.type != "function")
        first = first or f
        if note and first:
            c = self.id("c")
            self.comments[c] = {"blockId": first, "x": 420, "y": self.y, "width": 420, "height": 90, "minimized": False, "text": note}
            self.blocks[first]["comment"] = c
        self.y += 60 * len(rows) + 120

    def chain(self, rows, at, prev, args, top=False):
        """The blocks from a line on until an `end` or `else`. Returns (the first, the line that stopped it)."""
        first = None
        while at < len(rows) and shape(rows[at]) not in ("end", "else"):
            n, s = rows[at], shape(rows[at])
            k = [x for x in n.children if x.type != "word"]
            at += 1
            is_top = top and first is None
            place = dict(x=40, y=self.y) if is_top else {}
            if s in self.own:
                code, ids, names = self.own[s]
                i, b = self.put("procedures_call", prev, is_top, **place)
                b["mutation"] = {"tagName": "mutation", "children": [], "proccode": code, "argumentids": json.dumps(ids), "warp": "true"}
                for a, x in zip(ids, k):
                    self.input(i, a, x, C if x.type == "angle" else S, args)
            elif s in ("broadcast _", "broadcast _ and wait", "when I receive _"):
                raise Lost(f"line {n.start_point[0] + 1}: {text(n)}: messages are not written to an .sb3 yet")
            elif s in BLOCKS:
                op, parts = BLOCKS[s]
                i, b = self.put(op, prev, is_top, **place)
                self.fill(i, parts, k, args)
                if op == "control_stop":
                    b["mutation"] = {"tagName": "mutation", "children": [], "hasnext": "false"}
                if scratch.STACK.get(s):
                    f, at = self.chain(rows, at, i, args)
                    if f:
                        b["inputs"]["SUBSTACK"] = [2, f]
                    if at < len(rows) and shape(rows[at]) == "else":
                        b["opcode"] = "control_if_else"
                        f, at = self.chain(rows, at + 1, i, args)
                        if f:
                            b["inputs"]["SUBSTACK2"] = [2, f]
                    if at >= len(rows) or shape(rows[at]) != "end":
                        raise Lost(f"line {n.start_point[0] + 1}: {text(n)}: its `end` is missing")
                    at += 1
            else:
                raise Lost(f"line {n.start_point[0] + 1}: {text(n)}: no block that is known here")
            if prev and self.blocks[prev]["next"] is None and first is not None or prev and first is None and self.blocks[prev]["opcode"] == "procedures_definition":
                self.blocks[prev]["next"] = i
            first, prev = first or i, i
        return first, at

    def fill(self, i, parts, k, args):
        b = self.blocks[i]
        for (what, kind), x in zip(parts, k):
            if what in ("field", "list", "variable"):
                name = chosen(x)
                if name is None:
                    raise Lost(f"line {x.start_point[0] + 1}: {text(x)}: something to choose from is written [name v]")
                b["fields"][kind] = [name, None if what == "field" else self.named(what, name)]
            else:
                self.input(i, what, x, kind, args)

    def named(self, what, name):
        table = self.lists if what == "list" else self.variables
        return table.setdefault(name, f"{what[0]}-{len(table)}")

    def input(self, i, k, x, kind, args):
        while x.type == "round" and len(x.children) == 1 and x.children[0].type in ("round", "angle"):
            x = x.children[0]
        t, inputs = inside(x).strip(), self.blocks[i]["inputs"]
        shadow = None if kind is C else [kind, ""]
        if x.type == "square" or x.type == "round" and (not t or re.fullmatch(r"-?\d+(\.\d+)?", t)):
            inputs[k] = [1, [kind or S, t]]
            return
        if not t:
            return
        if all(c.type == "word" for c in x.children) and shape(x) not in VALUES:
            if t in args:
                j, r = self.put("argument_reporter_boolean" if args[t] == "b" else "argument_reporter_string_number", i)
                r["fields"]["VALUE"] = [t, None]
                inputs[k] = [3, j, shadow] if shadow else [2, j]
            elif x.type == "angle":
                raise Lost(f"line {x.start_point[0] + 1}: {text(x)}: no input of this block has that name, and a variable is written ({t})")
            else:
                inputs[k] = [3, [12, t, self.named("variable", t)], shadow]
            return
        if shape(x) not in VALUES:
            raise Lost(f"line {x.start_point[0] + 1}: {text(x)}: no block that is known here")
        op, parts = VALUES[shape(x)]
        j, _ = self.put(op, i)
        self.fill(j, parts, [c for c in x.children if c.type != "word"], args)
        inputs[k] = [3, j, shadow] if shadow else [2, j]


PLAIN = b'<svg version="1.1" width="2" height="2" viewBox="-1 -1 2 2" xmlns="http://www.w3.org/2000/svg"></svg>'


def write(data):
    """The bytes of an .sb3 file with these scripts."""
    p, md5 = Project(data), hashlib.md5(PLAIN).hexdigest()
    look = [{"name": "empty", "dataFormat": "svg", "assetId": md5, "md5ext": md5 + ".svg", "rotationCenterX": 1, "rotationCenterY": 1}]
    base = {"broadcasts": {}, "currentCostume": 0, "costumes": look, "sounds": [], "volume": 100}
    stage = {"isStage": True, "name": "Stage", "variables": {i: [n, 0] for n, i in p.variables.items()}, "lists": {i: [n, []] for n, i in p.lists.items()}, "blocks": {}, "comments": {}, **base,
             "layerOrder": 0, "tempo": 60, "videoTransparency": 50, "videoState": "on", "textToSpeechLanguage": None}
    sprite = {"isStage": False, "name": "Sprite1", "variables": {}, "lists": {}, "blocks": p.blocks, "comments": p.comments, **base, "layerOrder": 1, "visible": True, "x": 0, "y": 0, "size": 100,
              "direction": 90, "draggable": False, "rotationStyle": "all around"}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, what in (("project.json", json.dumps({"targets": [stage, sprite], "monitors": [], "extensions": [], "meta": {"semver": "3.0.0", "vm": "0.2.0", "agent": "baby"}}).encode()), (md5 + ".svg", PLAIN)):
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), what)      # the same text gives the same file
    return out.getvalue()


# ---------------------------------------------------------------- the picture

COLOUR = {"data": "#e8710a", "control": "#c98600", "operator": "#3a8a3a", "own": "#c2456b", "event": "#b58900", "looks": "#7c5cd6", "motion": "#2f6fd0", "sensing": "#2b8fb0", "list": "#c4501b", "other": "#667"}
CHAR, HIGH = 7.3, 24


def colour(op):
    return COLOUR["list"] if "list" in op else COLOUR.get(op.split("_")[0], COLOUR["other"])


class Picture:
    def __init__(self, tree):
        self.out, self.args = [], set()
        y = widest = 16
        for n in tree.children:
            if n.type == "comment":
                y = self.note(16, y, text(n)[2:].strip()) + 4
                widest = max(widest, 40 + len(text(n)) * CHAR)
                continue
            rows = [x for x in n.children if x.type != "comment"]
            self.args = {inside(x) for x in scratch.head(n).children if x.type != "word"} if n.type == "function" else set()
            y, w = self.stack(rows, 0, 16, y)[1:]
            widest, y = max(widest, w), y + 26
        self.width, self.height = widest + 24, y

    def add(self, s):
        self.out.append(s)

    def words(self, x, y, s, fill="#fff"):
        self.add(f'<text x="{x:.0f}" y="{y:.0f}" fill="{fill}">{s.replace("&", "&amp;").replace("<", "&lt;")}</text>')

    def note(self, x, y, s):
        self.add(f'<rect x="{x}" y="{y}" width="{len(s) * CHAR + 20:.0f}" height="22" rx="4" fill="#fff3b0" stroke="#d8b93a"/>')
        self.words(x + 10, y + 15, s, "#3a3000")
        return y + 22

    def size(self, n):
        """(width, height) of an input."""
        n = bare(n)
        if not n.children or n.type == "square":
            return max(24, len(chosen(n) or inside(n)) * CHAR + (30 if chosen(n) else 18)), HIGH - 4
        w, h = self.row(n)
        return w + (26 if n.type == "angle" else 18), h + 6

    def row(self, n):
        w, h = -5, HIGH - 8
        for x in n.children:
            if x.type == "word":
                w += len(text(x)) * CHAR + 5
            elif x.type != "comment":
                a, b = self.size(x)
                w, h = w + a + 5, max(h, b)
        return w, h

    def inner(self, n, x, mid, own=False):
        for c in n.children:
            if c.type == "word":
                self.words(x, mid + 4.5, text(c))
                x += len(text(c)) * CHAR + 5
            elif c.type != "comment":
                x += self.input(c, x, mid, own) + 5

    def input(self, n, x, mid, own=False):
        n = bare(n)
        w, h = self.size(n)
        y, t, s = mid - h / 2, inside(n).strip(), shape(n)
        number = re.fullmatch(r"-?\d+(\.\d+)?", t) or not t
        if n.type == "square" and chosen(n) is None or number and n.type == "round":
            self.add(f'<rect x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h}" rx="{h / 2 if n.type == "round" else 4}" fill="#fff"/>')
            self.words(x + 9, mid + 4.5, t, "#222")
            return w
        if chosen(n) is not None:
            self.add(f'<rect x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h}" rx="4" fill="#0003" stroke="#0004"/>')
            self.words(x + 8, mid + 4.5, chosen(n))
            self.words(x + w - 16, mid + 4.5, "\u25be")
            return w
        fill = COLOUR["own"] if own or t in self.args else colour(VALUES[s][0]) if s in VALUES else COLOUR["data"]
        if n.type == "angle":
            c = min(h / 2, 11)
            self.add(f'<path d="M{x:.0f} {mid:.0f}l{c} {-h / 2}h{w - 2 * c:.0f}l{c} {h / 2}l{-c} {h / 2}h{-(w - 2 * c):.0f}z" fill="{fill}" stroke="#0004"/>')
        else:
            self.add(f'<rect x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}" rx="{min(h / 2, 14):.0f}" fill="{fill}" stroke="#0004"/>')
        self.inner(n, x + (13 if n.type == "angle" else 9), mid)
        return w

    def stack(self, rows, at, x, y):
        """Draws from a line on until an `end` or `else`. Returns (the line that stopped it, y below, the widest x)."""
        widest = x
        while at < len(rows) and shape(rows[at]) not in ("end", "else"):
            n, s = rows[at], shape(rows[at])
            at += 1
            w, h = self.row(n)
            w, h = max(w + 24, 90), h + 14
            hat = s.startswith(("define ", "when "))
            fill = COLOUR["own"] if s.startswith("define ") or s not in scratch.STACK else colour(BLOCKS.get(s, ("event_",))[0])
            mouth = scratch.STACK.get(s)
            place = len(self.out)
            self.inner(n, x + 12, y + h / 2 + (4 if hat else 0), s.startswith("define "))
            draw, top = self.out[place:], y
            del self.out[place:]
            y += h + (6 if hat else 0)
            if not mouth:
                self.shape(x, top, w, y - top, fill, hat)
                self.out += draw
            else:
                bars, spots = [(top, y - top)], []
                kept, self.out = self.out, []
                while True:
                    start = y
                    at, y, inner = self.stack(rows, at, x + 16, y)
                    y, widest = max(y, start + 18), max(widest, inner)
                    if at < len(rows) and shape(rows[at]) == "else":
                        spots.append((x + 12, y + 16, "else"))
                        bars.append((y, 24))
                        y, at = y + 24, at + 1
                        continue
                    bars.append((y, 14))
                    y, at = y + 14, at + 1
                    break
                inside_, self.out = self.out, kept
                self.add(f'<rect x="{x}" y="{top:.0f}" width="16" height="{y - top:.0f}" fill="{fill}"/>')
                for a, b in bars:
                    self.shape(x, a, w, b, fill, False)
                self.out += draw + inside_
                for q in spots:
                    self.words(*q)
            widest = max(widest, x + w)
        return at, y, widest

    def shape(self, x, y, w, h, fill, hat):
        top = f"M{x} {y + 10:.0f}q40 -20 80 0h{w - 80:.0f}" if hat else f"M{x} {y:.0f}h12l4 4h10l4 -4h{w - 30:.0f}"
        self.add(f'<path d="{top}V{y + h:.0f}h{-(w - 30):.0f}l-4 4h-10l-4 -4h-12z" fill="{fill}" stroke="#0003"/>')


def bare(n):
    """((a)) is drawn as (a)."""
    while n.type == "round" and len(n.children) == 1 and n.children[0].type in ("round", "angle"):
        n = n.children[0]
    return n


def draw(data):
    p = Picture(scratch.root(data, None))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {p.width:.0f} {p.height:.0f}" width="{p.width:.0f}" height="{p.height:.0f}" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="12" font-weight="600">'
            f'<rect width="100%" height="100%" fill="#f7f8fb"/>' + "\n".join(p.out) + "</svg>\n").encode()
