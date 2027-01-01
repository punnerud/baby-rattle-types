#!/usr/bin/env python3
"""Long-running host for one case. Watches a live source file and swaps only if Baby proves it.

Usage:
  host.py --live PATH --entry NAME --lang python|c --mode plain|native --status PATH [--cores]
"""
import ctypes, hashlib, json, os, shutil, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
BABY = os.environ.get("BABY", "baby")
LIVE = sys.argv[sys.argv.index("--live") + 1]
ENTRY = sys.argv[sys.argv.index("--entry") + 1]
LANG = sys.argv[sys.argv.index("--lang") + 1]
MODE = sys.argv[sys.argv.index("--mode") + 1]
STATUS = sys.argv[sys.argv.index("--status") + 1]
SIG = sys.argv[sys.argv.index("--sig") + 1]
RANGES = json.loads(sys.argv[sys.argv.index("--ranges") + 1])
CORES = "--cores" in sys.argv
BUILD = os.path.join(os.path.dirname(STATUS), "build")
STEM = os.path.splitext(os.path.basename(LIVE))[0]

lock = threading.Lock()
state = {"fn": None, "version": 0, "contracts": None, "calls": 0, "errors": 0, "last": None}
_keep = []
load_n = 0


def log(**kw):
    kw["t"] = time.time()
    print(json.dumps(kw), flush=True)


def contracts_of(src):
    lines = src.splitlines()
    found = []
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("def ") or (LANG == "c" and "(" in stripped and stripped.endswith("{")):
            j = i - 1
            while j >= 0 and lines[j].strip().startswith(("//", "#")) and "baby:" not in lines[j]:
                j -= 1
            if j >= 0 and "baby:" in lines[j]:
                found.append(lines[j].strip())
            else:
                found.append(None)
    return found


def prove(path):
    p = subprocess.run([BABY, "--json", path], capture_output=True, text=True, timeout=120)
    try:
        out = json.loads(p.stdout)
    except Exception:
        return False, f"baby gave no JSON (exit {p.returncode})"
    if p.returncode != 0 or out.get("problems"):
        probs = "; ".join(x.get("what", "") for x in out.get("problems", []))
        return False, f"baby exit {p.returncode}: {probs or 'problem'}"
    covered = sum(v.get("covered", 0) for v in out.get("languages", {}).values())
    if covered < 1:
        return False, "nothing proved"
    return True, f"proved ({covered} covered)"


def load_python(path):
    ns = {}
    with open(path, encoding="utf-8") as f:
        exec(compile(f.read(), path, "exec"), ns)
    return ns[ENTRY]


def compile_c(path, out):
    shim = out + ".shim.c"
    with open(shim, "w") as f:
        f.write("#include <stdint.h>\n")
        f.write(f"int {ENTRY}();\n")
        f.write(f"int64_t src_{ENTRY}(int64_t a, int64_t b, int64_t c) {{ return {ENTRY}((int)a, (int)b, (int)c); }}\n")
    p = subprocess.run(["cc", "-shared", "-fPIC", "-o", out, path, shim], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip()[:300])
    lib = ctypes.CDLL(out)
    fn = getattr(lib, f"src_{ENTRY}")
    fn.argtypes = [ctypes.c_int64, ctypes.c_int64, ctypes.c_int64]
    fn.restype = ctypes.c_int64
    _keep.append(lib)
    return fn


def load_native(path):
    global load_n
    load_n += 1
    base = os.path.join(BUILD, f"{STEM}{load_n}")
    src = base + os.path.splitext(path)[1]
    so = base + ".so"
    shutil.copy(path, src)
    cmd = [BABY, "build", src, "--out", so]
    if CORES:
        cmd.append("--cores")
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    build_ms = round((time.time() - t0) * 1000, 1)
    if p.returncode != 0 or not os.path.exists(so):
        raise RuntimeError(f"baby build failed (exit {p.returncode}): {(p.stdout + p.stderr).strip()[:300]}")
    lib = ctypes.CDLL(so)
    raw = getattr(lib, f"{os.path.splitext(os.path.basename(src))[0]}_{ENTRY}")
    raw.restype = ctypes.c_int64
    if SIG == "list":
        raw.argtypes = [ctypes.POINTER(ctypes.c_int64), ctypes.c_int64]
    else:
        raw.argtypes = [ctypes.c_int64] * len(SIG)
    _keep.append(lib)
    return raw, build_ms


def call(fn, args):
    if MODE == "plain" and LANG == "python":
        return fn(*args)
    if SIG == "list":
        xs = args[0]
        n = len(xs)
        arr = (ctypes.c_int64 * max(n, 1))(*(xs or [0]))
        return int(fn(arr, n))
    return int(fn(*args))


def sample(i):
    if SIG == "list":
        lo, hi = RANGES[0]
        n = i % 6
        return [[(lo + (i * 17 + k * 13) % (hi - lo + 1)) for k in range(n)]]
    args = []
    for k, (lo, hi) in enumerate(RANGES):
        args.append(lo + (i * (17 + k * 4) + k) % (hi - lo + 1))
    return args


def try_swap(data, changed_at, n):
    t_seen = time.time()
    snap = os.path.join(BUILD, f"cand{n}{os.path.splitext(LIVE)[1]}")
    with open(snap, "wb") as f:
        f.write(data)
    src = data.decode("utf-8", "replace")
    contracts = contracts_of(src)
    if not contracts or any(c is None for c in contracts):
        log(event="refused", candidate=n, kept_version=state["version"], reason="a function has no baby line")
        return
    if contracts != state["contracts"]:
        log(event="refused", candidate=n, kept_version=state["version"], reason="declared type changed")
        return
    ok, why = prove(snap)
    if not ok:
        log(event="refused", candidate=n, kept_version=state["version"], reason=why)
        return
    build_ms = None
    try:
        if MODE == "native":
            fn, build_ms = load_native(snap)
        elif LANG == "c":
            fn = compile_c(snap, os.path.join(BUILD, f"plain{n}.so"))
        else:
            fn = load_python(snap)
    except Exception as e:
        log(event="refused", candidate=n, kept_version=state["version"], reason=f"load failed: {e}")
        return
    with lock:
        state["fn"] = fn
        state["version"] = n
    t_live = time.time()
    log(event="swapped", version=n, kind=MODE, baby=why, build_ms=build_ms,
        latency_ms=round((t_live - changed_at) * 1000, 1),
        detect_ms=round((t_seen - changed_at) * 1000, 1),
        check_ms=round((t_live - t_seen) * 1000, 1))


def watcher():
    last = None
    n = state["version"]
    while True:
        try:
            with open(LIVE, "rb") as f:
                data = f.read()
            mtime = os.path.getmtime(LIVE)
        except FileNotFoundError:
            time.sleep(0.02)
            continue
        key = hashlib.sha256(data).hexdigest()
        if last is None:
            last = key
        elif key != last:
            last = key
            n += 1
            try_swap(data, mtime, n)
        time.sleep(0.02)


def main():
    os.makedirs(BUILD, exist_ok=True)
    with open(LIVE, "rb") as f:
        data = f.read()
    src = data.decode()
    state["contracts"] = contracts_of(src)
    snap = os.path.join(BUILD, "cand1" + os.path.splitext(LIVE)[1])
    with open(snap, "wb") as f:
        f.write(data)
    ok, why = prove(snap)
    if not ok or any(c is None for c in state["contracts"]):
        log(event="start_refused", reason=why)
        sys.exit(1)
    if MODE == "native":
        fn, build_ms = load_native(snap)
    elif LANG == "c":
        fn, build_ms = compile_c(snap, os.path.join(BUILD, "plain1.so")), None
    else:
        fn, build_ms = load_python(snap), None
    state["fn"] = fn
    state["version"] = 1
    log(event="started", pid=os.getpid(), version=1, kind=MODE, baby=why, build_ms=build_ms)
    threading.Thread(target=watcher, daemon=True).start()
    i = 0
    while True:
        with lock:
            fn, v = state["fn"], state["version"]
        try:
            args = sample(i)
            r = call(fn, args)
            state["calls"] += 1
            state["last"] = [args, r, v]
        except Exception as e:
            state["errors"] += 1
            log(event="call_error", version=v, error=repr(e))
        i += 1
        if i % 50 == 0:
            tmp = STATUS + ".tmp"
            with open(tmp, "w") as f:
                json.dump({"version": state["version"], "calls": state["calls"], "errors": state["errors"],
                           "pid": os.getpid(), "kind": MODE}, f)
            os.replace(tmp, STATUS)
        time.sleep(0.001)


if __name__ == "__main__":
    main()
