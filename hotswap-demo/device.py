#!/usr/bin/env python3
"""Device-side loader: verify a signed bundle, health-check it, then swap.

The running program calls reduced(price, off) in a loop. A watcher looks at
inbox/. A new bundle is loaded only if the signature is from the trusted
key, the signature covers the binary and the proof of the source it was
built from, and the contract is the one this program expects. The previous
version stays loaded until the new one has passed a short health check.
If the health check fails, the previous version stays live.

Usage: device.py --factory BUNDLE --pubkey PUB.pem --inbox DIR [--poll 0.02]
Prints one JSON line per event to stdout.
"""
import ctypes, hashlib, json, os, shutil, sys, threading, time

from bundle import FORMAT, FUNC, SYMBOL, read_bundle, sha256_file, signed_bytes, verify

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
FACTORY = sys.argv[sys.argv.index("--factory") + 1]
PUBKEY = sys.argv[sys.argv.index("--pubkey") + 1]
INBOX = sys.argv[sys.argv.index("--inbox") + 1]
POLL = float(sys.argv[sys.argv.index("--poll") + 1]) if "--poll" in sys.argv else 0.02

HEALTH = [(0, 0), (0, 100), (10000, 0), (10000, 100), (5000, 50), (1, 1), (9999, 99)]

lock = threading.Lock()
state = {"fn": None, "version": 0, "contract": None, "calls": 0, "errors": 0,
         "out_of_type": 0, "last": None, "versions_seen": {}, "slot": None}
_keep = []  # both A and B stay loaded
load_n = 0


def log(**kw):
    kw["t"] = time.time()
    print(json.dumps(kw), flush=True)


def write_status():
    tmp = os.path.join(HERE, "status.json.tmp")
    with open(tmp, "w") as f:
        json.dump({k: state[k] for k in ("version", "calls", "errors", "out_of_type", "last",
                                         "versions_seen", "slot")} | {"pid": os.getpid(), "kind": "ota"}, f)
    os.replace(tmp, os.path.join(HERE, "status.json"))


def check_bundle(path, expect_contract):
    try:
        manifest, binary, signature, source = read_bundle(path)
    except Exception as e:
        return None, f"bundle unreadable: {e}"
    if manifest.get("format") != FORMAT:
        return None, f"unknown bundle format {manifest.get('format')!r}"
    if not verify(PUBKEY, signed_bytes(manifest, binary), signature):
        return None, "signature is not from the trusted key, or the bundle was changed"
    if hashlib.sha256(binary).hexdigest() != manifest.get("binary_sha256"):
        return None, "binary hash does not match the signed manifest"
    if source is not None and hashlib.sha256(source).hexdigest() != manifest.get("source_sha256"):
        return None, "source hash does not match the signed manifest"
    if manifest.get("baby_verdict") != "proved":
        return None, f"signed verdict is {manifest.get('baby_verdict')!r}, not proved"
    if manifest.get("function") != FUNC or manifest.get("symbol") != SYMBOL:
        return None, "bundle is not the reduced function this program calls"
    if expect_contract is not None and manifest.get("contract") != expect_contract:
        return None, f"contract mismatch: {manifest.get('contract')!r} instead of {expect_contract!r}"
    return (manifest, binary), None


def load_binary(binary):
    global load_n
    load_n += 1
    path = os.path.join(BUILD, f"slot{load_n}.so")
    with open(path, "wb") as f:
        f.write(binary)
    lib = ctypes.CDLL(path)
    cfn = getattr(lib, SYMBOL)
    cfn.argtypes = [ctypes.c_int64, ctypes.c_int64]
    cfn.restype = ctypes.c_int64
    _keep.append(lib)
    return cfn


def health(fn):
    for price, off in HEALTH:
        try:
            r = fn(price, off)
        except Exception as e:
            return False, f"health check raised {e!r} at ({price}, {off})"
        if not (isinstance(r, int) and 0 <= r <= 10000):
            return False, f"health check: reduced({price}, {off}) gave {r!r}, outside 0..10000"
    return True, "health check passed"


def inbox_ready():
    need = ("manifest.json", "manifest.sig", "reduced.so")
    return all(os.path.exists(os.path.join(INBOX, n)) for n in need)


def inbox_key():
    h = hashlib.sha256()
    for name in ("manifest.json", "manifest.sig", "reduced.so", "reduced.py"):
        p = os.path.join(INBOX, name)
        if os.path.exists(p):
            h.update(name.encode() + b"\0")
            with open(p, "rb") as f:
                h.update(f.read())
    return h.hexdigest()


def try_update(changed_at, n):
    t_seen = time.time()
    snap = os.path.join(BUILD, f"inbox{n}")
    if os.path.exists(snap):
        shutil.rmtree(snap)
    shutil.copytree(INBOX, snap)
    checked, why = check_bundle(snap, state["contract"])
    if checked is None:
        log(event="refused", candidate=n, kept_version=state["version"], reason=why)
        return
    manifest, binary = checked
    try:
        fn = load_binary(binary)
    except Exception as e:
        log(event="refused", candidate=n, kept_version=state["version"], reason=f"load failed: {e}")
        return
    ok, health_why = health(fn)
    if not ok:
        log(event="rolled_back", candidate=n, kept_version=state["version"],
            reason=health_why, source_sha256=manifest.get("source_sha256"))
        return
    with lock:
        state["fn"] = fn
        state["version"] = n
        state["slot"] = "B" if state.get("slot") == "A" else "A"
    # Confirm again on the live function. The previous version is still loaded.
    ok, health_why = health(fn)
    if not ok:
        with lock:
            state["fn"] = state["prev_fn"]
            state["version"] = state["prev_version"]
            state["slot"] = state["prev_slot"]
        log(event="rolled_back", candidate=n, kept_version=state["version"],
            reason=health_why, source_sha256=manifest.get("source_sha256"))
        return
    t_live = time.time()
    log(event="swapped", version=n, kind="ota", baby=manifest.get("baby_said"),
        contract=manifest.get("contract"), source_sha256=manifest.get("source_sha256"),
        latency_ms=round((t_live - changed_at) * 1000, 1),
        detect_ms=round((t_seen - changed_at) * 1000, 1),
        check_ms=round((t_live - t_seen) * 1000, 1))
    state["prev_fn"] = fn
    state["prev_version"] = n
    state["prev_slot"] = state["slot"]


def watcher():
    last = inbox_key() if inbox_ready() else None
    n = state["version"]
    while True:
        if inbox_ready():
            key = inbox_key()
            if last is None or key != last:
                last = key
                n += 1
                try:
                    mtime = max(os.path.getmtime(os.path.join(INBOX, name))
                                for name in ("manifest.json", "manifest.sig", "reduced.so")
                                if os.path.exists(os.path.join(INBOX, name)))
                except OSError:
                    mtime = time.time()
                try_update(mtime, n)
        time.sleep(POLL)


def boot():
    os.makedirs(BUILD, exist_ok=True)
    os.makedirs(INBOX, exist_ok=True)
    checked, why = check_bundle(FACTORY, None)
    if checked is None:
        log(event="start_refused", reason=why)
        sys.exit(1)
    manifest, binary = checked
    fn = load_binary(binary)
    ok, health_why = health(fn)
    if not ok:
        log(event="start_refused", reason=health_why)
        sys.exit(1)
    state["fn"] = fn
    state["version"] = 1
    state["contract"] = manifest["contract"]
    state["slot"] = "A"
    state["prev_fn"] = fn
    state["prev_version"] = 1
    state["prev_slot"] = "A"
    log(event="started", pid=os.getpid(), version=1, kind="ota",
        contract=state["contract"], baby=manifest.get("baby_said"))


def main():
    boot()
    threading.Thread(target=watcher, daemon=True).start()
    i = 0
    while True:
        price = (i * 37) % 10001
        off = (i * 13) % 101
        with lock:
            fn, v = state["fn"], state["version"]
        try:
            r = fn(price, off)
            state["calls"] += 1
            if not (isinstance(r, int) and 0 <= r <= 10000):
                state["out_of_type"] += 1
            state["last"] = [price, off, r, v]
            state["versions_seen"][str(v)] = state["versions_seen"].get(str(v), 0) + 1
        except Exception as e:
            state["errors"] += 1
            log(event="call_error", version=v, error=repr(e))
        i += 1
        if i % 200 == 0:
            write_status()
        time.sleep(0.001)


if __name__ == "__main__":
    main()
