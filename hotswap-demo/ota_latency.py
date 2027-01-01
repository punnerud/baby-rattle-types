#!/usr/bin/env python3
"""Swaps between two signed proved bundles N times and reports latency. Usage: ota_latency.py N"""
import json, os, shutil, statistics, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
N = int(sys.argv[1])
H = "# baby: (price: 0 <= self <= 10000, off: 0 <= self <= 100) -> 0 <= self <= 10000\n"
A = H + "def reduced(price, off):\n    return price * (100 - off) // 100\n"
B = H + "def reduced(price, off):\n    return price * (100 - off) // 200\n"
KEYS = os.path.join(HERE, "build", "keys")
FACTORY = os.path.join(HERE, "build", "factory")
INBOX = os.path.join(HERE, "inbox")
WORK = os.path.join(HERE, "build", "ota-src")


def put_src(name, text):
    os.makedirs(WORK, exist_ok=True)
    path = os.path.join(WORK, name)
    with open(path, "w") as f:
        f.write(text)
    return path


def publish(source, out):
    if os.path.exists(out):
        shutil.rmtree(out)
    subprocess.run([sys.executable, os.path.join(HERE, "publish.py"), source,
                    "--key", os.path.join(KEYS, "private.pem"), "--out", out], check=True)


def drop(bundle):
    tmp = INBOX + ".tmp"
    if os.path.exists(tmp):
        shutil.rmtree(tmp)
    shutil.copytree(bundle, tmp)
    now = time.time()
    for root, _, files in os.walk(tmp):
        for name in files:
            os.utime(os.path.join(root, name), (now, now))
    if os.path.exists(INBOX):
        shutil.rmtree(INBOX)
    os.replace(tmp, INBOX)


os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
if not os.path.exists(os.path.join(KEYS, "private.pem")):
    subprocess.run([sys.executable, os.path.join(HERE, "publish.py"), "--gen-keys", KEYS], check=True)
publish(put_src("original.py", A), FACTORY)
bundle_a = os.path.join(HERE, "build", "lat-a")
bundle_b = os.path.join(HERE, "build", "lat-b")
publish(put_src("original.py", A), bundle_a)
publish(put_src("half.py", B), bundle_b)
if os.path.exists(INBOX):
    shutil.rmtree(INBOX)
os.makedirs(INBOX)
if os.path.exists(os.path.join(HERE, "status.json")):
    os.remove(os.path.join(HERE, "status.json"))
log = os.path.join(HERE, "log-ota-latency.jsonl")
lf = open(log, "w")
app = subprocess.Popen([sys.executable, os.path.join(HERE, "device.py"),
                        "--factory", FACTORY, "--pubkey", os.path.join(KEYS, "public.pem"),
                        "--inbox", INBOX], stdout=lf, stderr=subprocess.STDOUT)
time.sleep(1.5)


def evs():
    return [json.loads(l) for l in open(log) if '"swapped"' in l or '"refused"' in l or '"rolled_back"' in l]


for i in range(N):
    before = len(evs())
    drop(bundle_b if i % 2 == 0 else bundle_a)
    while len(evs()) <= before:
        time.sleep(0.005)
    time.sleep(0.15)
app.terminate()
app.wait()
e = evs()
lat = [x["latency_ms"] for x in e if x["event"] == "swapped"]
s = json.load(open(os.path.join(HERE, "status.json")))
print(f"ota: {len(lat)} swaps, refused {sum(x['event']=='refused' for x in e)}, "
      f"rolled_back {sum(x['event']=='rolled_back' for x in e)}, "
      f"latency ms min {min(lat)} median {statistics.median(lat)} max {max(lat)}; "
      f"calls {s['calls']}, errors {s['errors']}, out_of_type {s['out_of_type']}, versions seen {s['versions_seen']}")
