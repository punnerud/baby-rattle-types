#!/usr/bin/env python3
"""Long-running program that calls reduced(price, off) in a loop.

A watcher thread looks at live/reduced.py. When the file changes, the new
version is copied to a snapshot, checked by `baby`, and only swapped in if
Baby proves it and it keeps the declared type of the running version.
Usage: app.py [--native] [--poll 0.02]
Prints one JSON line per event to stdout (the log).
"""
import ast, ctypes, hashlib, json, os, shutil, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(HERE, "live", "reduced.py")
BUILD = os.path.join(HERE, "build")
BABY = os.environ.get("BABY", "baby")
FUNC = "reduced"
NATIVE = "--native" in sys.argv
POLL = float(sys.argv[sys.argv.index("--poll") + 1]) if "--poll" in sys.argv else 0.02

lock = threading.Lock()
state = {"fn": None, "version": 0, "kind": None, "contract": None, "calls": 0, "errors": 0,
         "out_of_type": 0, "last": None, "versions_seen": {}}
_keep = []  # keep ctypes libraries alive


def log(**kw):
    kw["t"] = time.time()
    print(json.dumps(kw), flush=True)


def contract_of(src):
    """The '# baby:' line directly above 'def reduced'."""
    lines = src.splitlines()
    for i, l in enumerate(lines):
        if l.startswith(f"def {FUNC}("):
            j = i - 1
            while j >= 0 and lines[j].strip().startswith("#") and not lines[j].strip().startswith("# baby:"):
                j -= 1
            if j >= 0 and lines[j].strip().startswith("# baby:"):
                return lines[j].strip()
    return None


def check(path):
    """Run baby. Returns (ok, reason)."""
    p = subprocess.run([BABY, "--json", path], capture_output=True, text=True, timeout=120)
    try:
        out = json.loads(p.stdout)
    except Exception:
        return False, f"baby gave no JSON (exit {p.returncode}): {(p.stdout + p.stderr).strip()[:300]}"
    if p.returncode != 0 or out.get("problems"):
        probs = "; ".join(f"{x['file']}:{x['line']}: {x['what']}" for x in out.get("problems", []))
        return False, f"baby exit {p.returncode}: {probs or 'problem'}"
    langs = out.get("languages", {})
    covered = sum(v.get("covered", 0) for v in langs.values())
    if covered < 1:
        return False, "baby exit 0, but no function with a baby line was checked (nothing proved)"
    return True, f"proved ({covered} covered)"


def load_python(path):
    ns = {}
    with open(path) as f:
        exec(compile(f.read(), path, "exec"), ns)
    fn = ns[FUNC]
    return fn


def load_native(path, n):
    base = os.path.join(BUILD, f"v{n}")
    shutil.copy(path, base + ".py")
    p = subprocess.run([BABY, "build", base + ".py", "--out", base + ".so"], capture_output=True, text=True, timeout=300)
    if p.returncode != 0 or not os.path.exists(base + ".so"):
        raise RuntimeError(f"baby build failed (exit {p.returncode}): {(p.stdout + p.stderr).strip()[:300]}")
    lib = ctypes.CDLL(base + ".so")
    cfn = getattr(lib, f"v{n}_{FUNC}")
    cfn.argtypes = [ctypes.c_int64, ctypes.c_int64]
    cfn.restype = ctypes.c_int64
    _keep.append(lib)
    return cfn


def try_swap(data, changed_at, n):
    t_seen = time.time()
    snap = os.path.join(BUILD, f"cand{n}.py")
    with open(snap, "wb") as f:
        f.write(data)
    src = data.decode("utf-8", "replace")
    sha = hashlib.sha256(data).hexdigest()[:12]
    try:
        ast.parse(src)
    except SyntaxError as e:
        log(event="refused", candidate=n, sha=sha, kept_version=state["version"], reason=f"not valid Python: {e}")
        return
    c = contract_of(src)
    if c is None:
        log(event="refused", candidate=n, sha=sha, kept_version=state["version"], reason=f"no '# baby:' line above def {FUNC}")
        return
    if c != state["contract"]:
        log(event="refused", candidate=n, sha=sha, kept_version=state["version"],
            reason=f"declared type changed: {c!r} instead of {state['contract']!r}")
        return
    ok, why = check(snap)
    if not ok:
        log(event="refused", candidate=n, sha=sha, kept_version=state["version"], reason=why)
        return
    try:
        fn = load_native(snap, n) if NATIVE else load_python(snap)
    except Exception as e:
        log(event="refused", candidate=n, sha=sha, kept_version=state["version"], reason=f"load failed: {e}")
        return
    with lock:
        state["fn"] = fn            # single reference assignment: the swap itself
        state["version"] = n
        state["kind"] = "native" if NATIVE else "python"
    t_live = time.time()
    log(event="swapped", version=n, sha=sha, kind=state["kind"], baby=why,
        latency_ms=round((t_live - changed_at) * 1000, 1),
        detect_ms=round((t_seen - changed_at) * 1000, 1),
        check_ms=round((t_live - t_seen) * 1000, 1))


def watcher():
    last = None
    n = state["version"]
    while True:
        try:
            st = os.stat(LIVE)
            with open(LIVE, "rb") as f:
                data = f.read()
        except FileNotFoundError:
            time.sleep(POLL)
            continue
        key = hashlib.sha256(data).hexdigest()
        if last is None:
            last = key
        elif key != last:
            last = key
            n += 1
            try_swap(data, st.st_mtime, n)
        time.sleep(POLL)


def main():
    os.makedirs(BUILD, exist_ok=True)
    with open(LIVE, "rb") as f:
        data = f.read()
    snap = os.path.join(BUILD, "cand1.py")
    with open(snap, "wb") as f:
        f.write(data)
    src = data.decode()
    state["contract"] = contract_of(src)
    ok, why = check(snap)
    if not ok or state["contract"] is None:
        log(event="start_refused", reason=why)
        sys.exit(1)
    state["fn"] = load_native(snap, 1) if NATIVE else load_python(snap)
    state["version"] = 1
    state["kind"] = "native" if NATIVE else "python"
    log(event="started", pid=os.getpid(), version=1, kind=state["kind"], contract=state["contract"], baby=why)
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
            with open(os.path.join(HERE, "status.json.tmp"), "w") as f:
                json.dump({k: state[k] for k in ("version", "kind", "calls", "errors", "out_of_type", "last", "versions_seen")} | {"pid": os.getpid()}, f)
            os.replace(os.path.join(HERE, "status.json.tmp"), os.path.join(HERE, "status.json"))
        time.sleep(0.001)


if __name__ == "__main__":
    main()
