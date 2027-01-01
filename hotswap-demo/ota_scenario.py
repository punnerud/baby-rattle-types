#!/usr/bin/env python3
"""Field-update cases against device.py. Usage: ota_scenario.py"""
import json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
H = "# baby: (price: 0 <= self <= 10000, off: 0 <= self <= 100) -> 0 <= self <= 10000\n"
ORIGINAL = H + "def reduced(price, off):\n    return price * (100 - off) // 100\n"
HALF = H + "def reduced(price, off):\n    return price * (100 - off) // 200\n"
WIDE = ("# baby: (price: 0 <= self <= 10000, off: 0 <= self <= 100) -> 0 <= self <= 20000\n"
        "def reduced(price, off):\n    return price + off\n")
BAD = H + "def reduced(price, off):\n    return price + off\n"

KEYS = os.path.join(HERE, "build", "keys")
OTHER = os.path.join(HERE, "build", "other-keys")
FACTORY = os.path.join(HERE, "build", "factory")
INBOX = os.path.join(HERE, "inbox")
WORK = os.path.join(HERE, "build", "ota-src")


def put_src(name, text):
    os.makedirs(WORK, exist_ok=True)
    path = os.path.join(WORK, name)
    with open(path, "w") as f:
        f.write(text)
    return path


def publish(source, key, out):
    if os.path.exists(out):
        shutil.rmtree(out)
    p = subprocess.run([sys.executable, os.path.join(HERE, "publish.py"), source,
                        "--key", key, "--out", out], capture_output=True, text=True)
    return p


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


def status():
    try:
        with open(os.path.join(HERE, "status.json")) as f:
            return json.load(f)
    except Exception:
        return {}


def events():
    with open(log_path) as f:
        return [json.loads(l) for l in f if l.startswith("{")]


def wait_event(before, kinds, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        new = [e for e in events()[before:] if e["event"] in kinds]
        if new:
            return new[0]
        time.sleep(0.01)
    return None


def tamper_binary(bundle):
    path = os.path.join(bundle, "reduced.so")
    with open(path, "rb") as f:
        data = bytearray(f.read())
    data[-1] ^= 0xFF
    with open(path, "wb") as f:
        f.write(data)


def tamper_manifest(bundle):
    path = os.path.join(bundle, "manifest.json")
    with open(path) as f:
        m = json.load(f)
    m["baby_verdict"] = "proved"
    m["source_sha256"] = "0" * 64
    with open(path, "w") as f:
        json.dump(m, f, indent=2, sort_keys=True)
        f.write("\n")


def bad_health_bundle(trusted_bundle, key, out):
    """A bundle signed by the trusted key whose binary fails the health check.

    The source in the signed manifest is the proved one. The binary is a stub
    that returns a value outside the type. This is the case of a publisher
    that signed a binary Baby did not build.
    """
    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(trusted_bundle, out)
    stub_c = os.path.join(WORK, "stub.c")
    stub_so = os.path.join(out, "reduced.so")
    with open(stub_c, "w") as f:
        f.write("#include <stdint.h>\n"
                "int64_t reduced_reduced(int64_t price, int64_t off) { (void)price; (void)off; return 99999; }\n")
    subprocess.run(["cc", "-shared", "-fPIC", "-o", stub_so, stub_c], check=True)
    from bundle import sha256_file, signed_bytes, sign
    with open(os.path.join(out, "manifest.json")) as f:
        manifest = json.load(f)
    manifest["binary_sha256"] = sha256_file(stub_so)
    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
        f.write("\n")
    with open(stub_so, "rb") as f:
        binary = f.read()
    with open(os.path.join(out, "manifest.sig"), "wb") as f:
        f.write(sign(key, signed_bytes(manifest, binary)))


os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
for d in (KEYS, OTHER, INBOX):
    if os.path.exists(d):
        shutil.rmtree(d)
subprocess.run([sys.executable, os.path.join(HERE, "publish.py"), "--gen-keys", KEYS], check=True)
subprocess.run([sys.executable, os.path.join(HERE, "publish.py"), "--gen-keys", OTHER], check=True)
priv = os.path.join(KEYS, "private.pem")
pub = os.path.join(KEYS, "public.pem")
other_priv = os.path.join(OTHER, "private.pem")

src0 = put_src("original.py", ORIGINAL)
p = publish(src0, priv, FACTORY)
if p.returncode != 0:
    print(p.stdout + p.stderr)
    raise SystemExit("factory publish failed")

if os.path.exists(os.path.join(HERE, "status.json")):
    os.remove(os.path.join(HERE, "status.json"))
log_path = os.path.join(HERE, "log-ota.jsonl")
logf = open(log_path, "w")
app = subprocess.Popen([sys.executable, os.path.join(HERE, "device.py"),
                        "--factory", FACTORY, "--pubkey", pub, "--inbox", INBOX],
                       stdout=logf, stderr=subprocess.STDOUT)
time.sleep(1.5)
pid0 = app.pid
results = []
failed = []


def record(name, expect, ev, extra=""):
    s = status()
    results.append((name, expect, ev, s, extra))
    got = (ev or {}).get("event", "NO EVENT")
    ok = got == expect and s.get("pid") == pid0 and s.get("errors") == 0 and s.get("out_of_type") == 0
    if not ok:
        failed.append(name)
    line = f"{name}: {got} (wanted {expect})"
    if ev and ev.get("event") == "swapped":
        line += f" v{ev['version']}, latency {ev['latency_ms']} ms"
    elif ev:
        line += f", kept v{ev.get('kept_version')}: {ev.get('reason')}"
    if extra:
        line += f" | {extra}"
    line += f" | live v{s.get('version')}, pid {s.get('pid')}, errors {s.get('errors')}, out_of_type {s.get('out_of_type')}"
    print(line)


try:
    # valid signed proved bundle
    half = os.path.join(HERE, "build", "bundle-half")
    p = publish(put_src("half.py", HALF), priv, half)
    if p.returncode != 0:
        failed.append("publish half")
        print("publish half failed:", p.stdout + p.stderr)
    before = len(events())
    drop(half)
    ev = wait_event(before, ("swapped", "refused", "rolled_back"))
    time.sleep(0.4)
    record("valid signed proved bundle", "swapped", ev)

    # tampered binary
    tampered = os.path.join(HERE, "build", "bundle-tampered-bin")
    if os.path.exists(tampered):
        shutil.rmtree(tampered)
    shutil.copytree(half, tampered)
    tamper_binary(tampered)
    before = len(events())
    drop(tampered)
    ev = wait_event(before, ("swapped", "refused", "rolled_back"))
    time.sleep(0.3)
    record("tampered binary", "refused", ev)

    # tampered manifest
    tampered_m = os.path.join(HERE, "build", "bundle-tampered-man")
    if os.path.exists(tampered_m):
        shutil.rmtree(tampered_m)
    shutil.copytree(half, tampered_m)
    tamper_manifest(tampered_m)
    before = len(events())
    drop(tampered_m)
    ev = wait_event(before, ("swapped", "refused", "rolled_back"))
    time.sleep(0.3)
    record("tampered manifest", "refused", ev)

    # untrusted key
    untrusted = os.path.join(HERE, "build", "bundle-untrusted")
    p = publish(put_src("half.py", HALF), other_priv, untrusted)
    before = len(events())
    drop(untrusted)
    ev = wait_event(before, ("swapped", "refused", "rolled_back"))
    time.sleep(0.3)
    record("signed by untrusted key", "refused", ev)

    # build side refuses a source Baby does not prove
    bad_out = os.path.join(HERE, "build", "bundle-bad")
    p = publish(put_src("bad.py", BAD), priv, bad_out)
    produced = os.path.exists(os.path.join(bad_out, "manifest.sig"))
    ok = p.returncode != 0 and not produced
    if not ok:
        failed.append("source fails Baby")
    print(f"source fails Baby: publish exit {p.returncode}, bundle written {produced} (wanted refused, no bundle)")
    print("  ", (p.stdout + p.stderr).strip().splitlines()[-1] if (p.stdout + p.stderr).strip() else "")

    # contract mismatch: Baby proves the wider line, device expects the running contract
    wide = os.path.join(HERE, "build", "bundle-wide")
    p = publish(put_src("wide.py", WIDE), priv, wide)
    if p.returncode != 0:
        failed.append("publish wide")
        print("publish wide failed:", p.stdout + p.stderr)
    before = len(events())
    drop(wide)
    ev = wait_event(before, ("swapped", "refused", "rolled_back"))
    time.sleep(0.3)
    record("contract mismatch", "refused", ev)

    # health check failure
    sick = os.path.join(HERE, "build", "bundle-sick")
    bad_health_bundle(half, priv, sick)
    before = len(events())
    drop(sick)
    ev = wait_event(before, ("swapped", "refused", "rolled_back"))
    time.sleep(0.3)
    record("health check failure", "rolled_back", ev)

    # still able to swap a good bundle after the refusals
    back = os.path.join(HERE, "build", "bundle-back")
    p = publish(put_src("original.py", ORIGINAL), priv, back)
    before = len(events())
    drop(back)
    ev = wait_event(before, ("swapped", "refused", "rolled_back"))
    time.sleep(0.4)
    record("valid bundle after refusals", "swapped", ev)
finally:
    app.terminate()
    app.wait()
final = status()
print("final:", json.dumps(final))
if final.get("errors") or final.get("out_of_type") or final.get("pid") != pid0:
    failed.append("final status")
if failed:
    print("FAILED:", ", ".join(failed))
    raise SystemExit(1)
print("all ota cases passed")
