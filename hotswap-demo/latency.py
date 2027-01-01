#!/usr/bin/env python3
"""Swaps between two proved versions N times and reports latency. Usage: latency.py N [--native]"""
import json, os, subprocess, sys, time, statistics
HERE = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(HERE, "live", "reduced.py")
N = int(sys.argv[1]); NATIVE = "--native" in sys.argv
H = "# baby: (price: 0 <= self <= 10000, off: 0 <= self <= 100) -> 0 <= self <= 10000\n"
A = H + "def reduced(price, off):\n    return price * (100 - off) // 100\n"
B = H + "def reduced(price, off):\n    return price * (100 - off) // 200\n"
def put(t):
    with open(LIVE + ".tmp", "w") as f: f.write(t)
    os.replace(LIVE + ".tmp", LIVE)
put(A)
log = os.path.join(HERE, "log-latency.jsonl")
lf = open(log, "w")
app = subprocess.Popen([sys.executable, os.path.join(HERE, "app.py")] + (["--native"] if NATIVE else []), stdout=lf, stderr=subprocess.STDOUT)
time.sleep(2)
def evs():
    return [json.loads(l) for l in open(log) if '"swapped"' in l or '"refused"' in l]
for i in range(N):
    before = len(evs()); put(B if i % 2 == 0 else A)
    while len(evs()) <= before: time.sleep(0.005)
    time.sleep(0.2)
app.terminate(); app.wait()
e = evs(); lat = [x["latency_ms"] for x in e if x["event"] == "swapped"]
s = json.load(open(os.path.join(HERE, "status.json")))
print(f"{'native' if NATIVE else 'python'}: {len(lat)} swaps, refused {sum(x['event']=='refused' for x in e)}, latency ms min {min(lat)} median {statistics.median(lat)} max {max(lat)}; calls {s['calls']}, errors {s['errors']}, out_of_type {s['out_of_type']}, versions seen {s['versions_seen']}")
