#!/usr/bin/env python3
"""Runs the scenarios against app.py. Usage: scenario.py [--native]"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(HERE, "live", "reduced.py")
NATIVE = "--native" in sys.argv
TAG = "native" if NATIVE else "python"
H = "# baby: (price: 0 <= self <= 10000, off: 0 <= self <= 100) -> 0 <= self <= 10000\n"

V = {
 "v1 original": H + "def reduced(price, off):\n    return price * (100 - off) // 100\n",
 "a: half price, still in type": H + "def reduced(price, off):\n    return price * (100 - off) // 200\n",
 "b1: 100 + off (in type, swapped)": H + "def reduced(price, off):\n    return 100 + off\n",
 "b2: price + off (can exceed 10000)": H + "def reduced(price, off):\n    return price + off\n",
 "b3: off - price - 1 (can be negative)": H + "def reduced(price, off):\n    return off - price - 1\n",
 "c1: syntax error": H + "def reduced(price, off\n    return price\n",
 "c2: eval, baby cannot read": H + "def reduced(price, off):\n    return eval(str(price))\n",
 "c3: baby line removed": "def reduced(price, off):\n    return price + off\n",
 "c4: declared type weakened": "# baby: (price: 0 <= self <= 10000, off: 0 <= self <= 100) -> 0 <= self <= 20000\ndef reduced(price, off):\n    return price + off\n",
 "a2: back to original": H + "def reduced(price, off):\n    return price * (100 - off) // 100\n",
}


def put(text):
    tmp = LIVE + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, LIVE)


def status():
    try:
        with open(os.path.join(HERE, "status.json")) as f:
            return json.load(f)
    except Exception:
        return {}


def events():
    with open(log_path) as f:
        return [json.loads(l) for l in f if l.startswith("{")]


put(V["v1 original"])
if os.path.exists(os.path.join(HERE, "status.json")):
    os.remove(os.path.join(HERE, "status.json"))
log_path = os.path.join(HERE, f"log-{TAG}.jsonl")
logf = open(log_path, "w")
env = dict(os.environ)
app = subprocess.Popen([sys.executable, os.path.join(HERE, "app.py")] + (["--native"] if NATIVE else []),
                       stdout=logf, stderr=subprocess.STDOUT, env=env)
time.sleep(2.0)
pid0 = app.pid
results = []
for name, text in V.items():
    if name == "v1 original":
        continue
    before = len(events())
    calls_before = status().get("calls", 0)
    put(text)
    deadline = time.time() + 30
    ev = None
    while time.time() < deadline:
        new = [e for e in events()[before:] if e["event"] in ("swapped", "refused")]
        if new:
            ev = new[0]
            break
        time.sleep(0.01)
    time.sleep(0.6)  # let it run a bit on whatever version is live
    s = status()
    results.append({"case": name, "event": ev, "pid": s.get("pid"), "version_live": s.get("version"),
                    "kind": s.get("kind"), "last_call": s.get("last"), "calls_total": s.get("calls"),
                    "errors": s.get("errors"), "out_of_type": s.get("out_of_type")})

app.terminate()
app.wait()
final = status()
print(f"=== mode {TAG}, app pid {pid0} ===")
for r in results:
    e = r["event"] or {}
    line = f"{r['case']}: {e.get('event', 'NO EVENT')}"
    if e.get("event") == "swapped":
        line += f" v{e['version']} ({e['kind']}), latency {e['latency_ms']} ms (detect {e['detect_ms']} ms, check+load {e['check_ms']} ms)"
    elif e.get("event") == "refused":
        line += f", kept v{e['kept_version']}: {e['reason']}"
    line += f" | live v{r['version_live']}, last call (price, off, result, version)={r['last_call']}, pid {r['pid']}, errors {r['errors']}, out_of_type {r['out_of_type']}"
    print(line)
print("final:", json.dumps(final))
