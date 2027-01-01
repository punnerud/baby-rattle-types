#!/usr/bin/env python3
"""Run the five hot-swap cases. Usage: run.py"""
import ctypes, json, os, random, shutil, statistics, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.dirname(HERE)
ROOT = os.path.dirname(DEMO)
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, DEMO)

from anyport import check, meaning
from anyport.profiles import BY
from bundle import generate_keys, sha256_file, signed_bytes, sign, verify

BABY = os.environ.get("BABY", "baby")
WORK = os.path.join(HERE, "work")
N_RANDOM = 80

CASES = [
    {"name": "billing", "lang": "python", "ext": ".py", "entry": "invoice", "sig": "iiii",
     "ranges": [(0, 10000), (0, 100), (0, 25), (1, 20)], "ota": True, "functions": 4},
    {"name": "checksum", "lang": "python", "ext": ".py", "entry": "fletcher", "sig": "list",
     "ranges": [(0, 255)], "ota": False, "functions": 4},
    {"name": "lists", "lang": "python", "ext": ".py", "entry": "score", "sig": "list",
     "ranges": [(0, 1000)], "ota": False, "functions": 4, "cores": True},
    {"name": "filter", "lang": "python", "ext": ".py", "entry": "step", "sig": "iiii",
     "ranges": [(0, 10000), (0, 10000), (0, 10000), (0, 10000)], "ota": False, "functions": 4},
    {"name": "fares", "lang": "c", "ext": ".c", "entry": "each", "sig": "iii",
     "ranges": [(0, 10000), (0, 100), (1, 20)], "ota": True, "functions": 3},
]

SWAPS = [
    ("v_ok", "swapped"),
    ("v_break", "refused"),
    ("v_unread", "refused"),
    ("v_callee", "refused"),
    ("v_contract", "refused"),
    ("v0", "swapped"),
]


def put(path, src):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(open(src, encoding="utf-8").read())
    os.replace(tmp, path)


def events(log):
    with open(log) as f:
        return [json.loads(l) for l in f if l.startswith("{")]


def wait_event(log, before, timeout=40):
    deadline = time.time() + timeout
    while time.time() < deadline:
        new = [e for e in events(log)[before:] if e["event"] in ("swapped", "refused")]
        if new:
            return new[0]
        time.sleep(0.01)
    return None


def status(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return {}


def inputs_for(case, seed):
    rnd = random.Random(seed)
    out = []
    ranges = case["ranges"]
    if case["sig"] == "list":
        lo, hi = ranges[0]
        out.append([[]])
        out.append([[lo]])
        out.append([[hi]])
        out.append([[lo, hi, lo, hi]])
        for _ in range(N_RANDOM):
            n = rnd.randint(0, 8)
            out.append([[rnd.randint(lo, hi) for _ in range(n)]])
        return out
    edges = []
    for lo, hi in ranges:
        edges.append(lo)
    out.append(edges)
    out.append([hi for _, hi in ranges])
    for _ in range(N_RANDOM):
        out.append([rnd.randint(lo, hi) for lo, hi in ranges])
    return out


def trees_of(lang, path):
    text = open(path, encoding="utf-8").read()
    c = check.Checked(BY[lang], [(path, text.encode())], check.Project(),
                      lambda u, tree: {"too_large": False, "sites": []})
    c.run()
    trees = {u.name: u.tree for u in c.units if u.tree is not None}
    unit = next(n for n in trees if n.startswith(os.path.basename(path) and CASES_BY_ENTRY[lang]))
    return trees, unit


CASES_BY_ENTRY = {}


def eval_tree(lang, path, entry, args):
    text = open(path, encoding="utf-8").read()
    c = check.Checked(BY[lang], [(path, text.encode())], check.Project(),
                      lambda u, tree: {"too_large": False, "sites": []})
    c.run()
    trees = {u.name: u.tree for u in c.units if u.tree is not None}
    unit = next(n for n in trees if n.split("@")[0] == entry)
    return meaning.Run(trees).call(unit, args)


def source_caller(case, path):
    if case["lang"] == "python":
        ns = {}
        exec(compile(open(path, encoding="utf-8").read(), path, "exec"), ns)
        fn = ns[case["entry"]]
        return lambda args: fn(*args)
    so = os.path.join(WORK, "src_" + case["name"] + "_" + str(abs(hash(path)) % 100000) + ".so")
    shim = so + ".shim.c"
    with open(shim, "w") as f:
        f.write("#include <stdint.h>\n")
        f.write(f"int {case['entry']}();\n")
        f.write(f"int64_t src_entry(int64_t a, int64_t b, int64_t c) {{ return {case['entry']}((int)a, (int)b, (int)c); }}\n")
    subprocess.run(["cc", "-shared", "-fPIC", "-o", so, path, shim], check=True, capture_output=True)
    lib = ctypes.CDLL(so)
    fn = lib.src_entry
    fn.argtypes = [ctypes.c_int64, ctypes.c_int64, ctypes.c_int64]
    fn.restype = ctypes.c_int64
    source_caller.keep = getattr(source_caller, "keep", [])
    source_caller.keep.append(lib)
    return lambda args: int(fn(*args))


def binary_caller(case, path, cores=False):
    stem = "bin_" + case["name"] + "_" + str(abs(hash(path)) % 100000)
    src = os.path.join(WORK, stem + case["ext"])
    so = os.path.join(WORK, stem + ".so")
    shutil.copy(path, src)
    cmd = [BABY, "build", src, "--out", so]
    if cores:
        cmd.append("--cores")
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    build_ms = round((time.time() - t0) * 1000, 1)
    if p.returncode != 0:
        raise RuntimeError((p.stdout + p.stderr).strip()[:300])
    lib = ctypes.CDLL(so)
    fn = getattr(lib, f"{stem}_{case['entry']}")
    fn.restype = ctypes.c_int64
    binary_caller.keep = getattr(binary_caller, "keep", [])
    binary_caller.keep.append(lib)
    if case["sig"] == "list":
        fn.argtypes = [ctypes.POINTER(ctypes.c_int64), ctypes.c_int64]

        def call(args):
            xs = args[0]
            n = len(xs)
            arr = (ctypes.c_int64 * max(n, 1))(*(xs or [0]))
            return int(fn(arr, n))
        return call, build_ms
    fn.argtypes = [ctypes.c_int64] * len(case["sig"])
    return (lambda args: int(fn(*args))), build_ms


def differential(case, path):
    mismatches = []
    compared = 0
    source = source_caller(case, path)
    binary, build_ms = binary_caller(case, path, case.get("cores"))
    text = open(path, encoding="utf-8").read()
    checked = check.Checked(BY[case["lang"]], [(path, text.encode())], check.Project(),
                            lambda u, tree: {"too_large": False, "sites": []})
    checked.run()
    trees = {u.name: u.tree for u in checked.units if u.tree is not None}
    unit = next(n for n in trees if n.split("@")[0] == case["entry"])
    for args in inputs_for(case, 1):
        src = source(args)
        tree = meaning.Run(trees).call(unit, args)
        got = binary(args)
        compared += 1
        if not (src == tree == got):
            mismatches.append({"args": args, "source": src, "tree": tree, "binary": got})
            if len(mismatches) >= 5:
                break
    return compared, mismatches, build_ms


def run_mode(case, mode):
    name = case["name"]
    live_dir = os.path.join(WORK, name, mode)
    os.makedirs(live_dir, exist_ok=True)
    live = os.path.join(live_dir, name + case["ext"])
    status_path = os.path.join(live_dir, "status.json")
    log_path = os.path.join(live_dir, "log.jsonl")
    put(live, os.path.join(HERE, name, "v0" + case["ext"]))
    if os.path.exists(status_path):
        os.remove(status_path)
    logf = open(log_path, "w")
    cmd = [sys.executable, os.path.join(HERE, "host.py"),
           "--live", live, "--entry", case["entry"], "--lang", case["lang"],
           "--mode", mode, "--status", status_path, "--sig", case["sig"],
           "--ranges", json.dumps(case["ranges"])]
    if case.get("cores") and mode == "native":
        cmd.append("--cores")
    app = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT)
    deadline = time.time() + 30
    while time.time() < deadline:
        if any(e["event"] in ("started", "start_refused") for e in events(log_path)):
            break
        time.sleep(0.05)
    pid0 = app.pid
    rows = []
    latencies = []
    build_times = []
    mismatches = []
    compared = 0
    accepted_ok = True
    try:
        started = [e for e in events(log_path) if e["event"] == "started"]
        if not started:
            raise RuntimeError(f"{name} {mode} did not start: {open(log_path).read()[-400:]}")
        if started[0].get("build_ms") is not None:
            build_times.append(started[0]["build_ms"])
        for ver, want in SWAPS:
            before = len(events(log_path))
            src = os.path.join(HERE, name, ver + case["ext"])
            put(live, src)
            ev = wait_event(log_path, before)
            time.sleep(0.25)
            got = (ev or {}).get("event", "NO EVENT")
            if got != want:
                accepted_ok = False
            row = {"version": ver, "want": want, "got": got, "reason": (ev or {}).get("reason"),
                   "latency_ms": (ev or {}).get("latency_ms"), "build_ms": (ev or {}).get("build_ms")}
            if got == "swapped":
                if ev.get("latency_ms") is not None:
                    latencies.append(ev["latency_ms"])
                if ev.get("build_ms") is not None:
                    build_times.append(ev["build_ms"])
                n, bad, _ = differential(case, src)
                compared += n
                mismatches.extend(bad)
                row["compared"] = n
                row["mismatches"] = len(bad)
            rows.append(row)
            print(f"  {name} {mode} {ver}: {got} (wanted {want})"
                  + (f", latency {ev.get('latency_ms')} ms" if ev and ev.get("event") == "swapped" else "")
                  + (f", {ev.get('reason')}" if ev and ev.get("event") == "refused" else ""))
    finally:
        app.terminate()
        app.wait()
    st = status(status_path)
    return {
        "mode": mode,
        "rows": rows,
        "expected": accepted_ok,
        "compared": compared,
        "mismatches": mismatches,
        "latency_median_ms": statistics.median(latencies) if latencies else None,
        "build_median_ms": statistics.median(build_times) if build_times else None,
        "calls": st.get("calls"),
        "errors": st.get("errors"),
        "pid": st.get("pid"),
        "pid0": pid0,
    }


def publish_case(case, source, key, out):
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    stem = case["name"]
    built_src = os.path.join(out, stem + case["ext"])
    built_so = os.path.join(out, stem + ".so")
    shutil.copy(source, built_src)
    p = subprocess.run([BABY, "--json", built_src], capture_output=True, text=True, timeout=120)
    verdict = json.loads(p.stdout) if p.stdout.strip().startswith("{") else {}
    if p.returncode != 0 or verdict.get("problems"):
        raise RuntimeError("publish refused: baby did not prove the source")
    b = subprocess.run([BABY, "build", built_src, "--out", built_so], capture_output=True, text=True, timeout=300)
    if b.returncode != 0:
        raise RuntimeError("publish refused: build failed")
    contracts = []
    lines = open(source, encoding="utf-8").read().splitlines()
    for line in lines:
        if "baby:" in line:
            contracts.append(line.strip())
    manifest = {
        "format": "baby-hotswap-case-1",
        "case": case["name"],
        "entry": case["entry"],
        "contracts": contracts,
        "source_sha256": sha256_file(built_src),
        "binary_sha256": sha256_file(built_so),
        "baby_verdict": "proved",
    }
    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    with open(built_so, "rb") as f:
        binary = f.read()
    with open(os.path.join(out, "manifest.sig"), "wb") as f:
        f.write(sign(key, signed_bytes(manifest, binary)))
    return manifest


def ota_case(case, keys):
    """Signed path: valid bundle accepted, tampered binary refused, contract change refused."""
    pub = os.path.join(keys, "public.pem")
    priv = os.path.join(keys, "private.pem")
    base = os.path.join(WORK, case["name"], "ota")
    os.makedirs(base, exist_ok=True)
    factory = os.path.join(base, "factory")
    good = os.path.join(base, "good")
    publish_case(case, os.path.join(HERE, case["name"], "v0" + case["ext"]), priv, factory)
    publish_case(case, os.path.join(HERE, case["name"], "v_ok" + case["ext"]), priv, good)

    def load_ok(bundle, expect_contracts):
        manifest = json.load(open(os.path.join(bundle, "manifest.json")))
        binary = open(os.path.join(bundle, "manifest.sig"), "rb").read()
        so = open(os.path.join(bundle, case["name"] + ".so"), "rb").read()
        sig = binary
        if not verify(pub, signed_bytes(manifest, so), sig):
            return False, "signature"
        if manifest.get("contracts") != expect_contracts:
            return False, "contract"
        if manifest.get("baby_verdict") != "proved":
            return False, "verdict"
        return True, "ok"

    factory_contracts = json.load(open(os.path.join(factory, "manifest.json")))["contracts"]
    results = []
    ok, why = load_ok(good, factory_contracts)
    results.append(("valid signed bundle", ok, why))

    tampered = os.path.join(base, "tampered")
    if os.path.exists(tampered):
        shutil.rmtree(tampered)
    shutil.copytree(good, tampered)
    path = os.path.join(tampered, case["name"] + ".so")
    data = bytearray(open(path, "rb").read())
    data[-1] ^= 0xFF
    open(path, "wb").write(data)
    ok, why = load_ok(tampered, factory_contracts)
    results.append(("tampered binary", not ok, why))

    wide = os.path.join(base, "wide")
    try:
        publish_case(case, os.path.join(HERE, case["name"], "v_contract" + case["ext"]), priv, wide)
        ok, why = load_ok(wide, factory_contracts)
        results.append(("contract change", not ok, why))
    except RuntimeError as e:
        results.append(("contract change", False, str(e)))

    bad = os.path.join(base, "bad")
    try:
        publish_case(case, os.path.join(HERE, case["name"], "v_break" + case["ext"]), priv, bad)
        results.append(("source fails Baby", False, "bundle written"))
    except RuntimeError:
        results.append(("source fails Baby", True, "publish refused"))

    # Load the signed factory binary, then swap in the signed good binary.
    def load_so(bundle):
        so = os.path.join(bundle, case["name"] + ".so")
        lib = ctypes.CDLL(so)
        fn = getattr(lib, f"{case['name']}_{case['entry']}")
        fn.restype = ctypes.c_int64
        fn.argtypes = [ctypes.c_int64] * len(case["sig"])
        load_so.keep = getattr(load_so, "keep", [])
        load_so.keep.append(lib)
        return fn

    live = load_so(factory)
    args = inputs_for(case, 2)[-1]
    before = int(live(*args))
    ok, why = load_ok(good, factory_contracts)
    if ok:
        live = load_so(good)
    after = int(live(*args))
    source_after = source_caller(case, os.path.join(HERE, case["name"], "v_ok" + case["ext"]))(args)
    swapped = ok and after == source_after
    results.append(("signed swap in process", swapped, f"before {before}, after {after}"))
    ok_t, why_t = load_ok(tampered, factory_contracts)
    still = int(live(*args))
    results.append(("tampered keeps live binary", (not ok_t) and still == after, why_t))

    passed = all(r[1] for r in results)
    for name, ok, why in results:
        print(f"  {case['name']} ota {name}: {'ok' if ok else 'FAIL'} ({why})")
    return {"passed": passed, "results": results}


def main():
    if os.path.exists(WORK):
        shutil.rmtree(WORK)
    os.makedirs(WORK)
    keys = os.path.join(WORK, "keys")
    generate_keys(os.path.join(keys, "private.pem"), os.path.join(keys, "public.pem"))
    report = []
    failed = []
    for case in CASES:
        print(f"=== {case['name']} ===")
        plain = run_mode(case, "plain")
        native = run_mode(case, "native")
        ota = ota_case(case, keys) if case["ota"] else None
        row = {"case": case["name"], "functions": case["functions"], "plain": plain, "native": native, "ota": ota}
        report.append(row)
        if not plain["expected"] or not native["expected"]:
            failed.append(case["name"] + " swaps")
        if plain["mismatches"] or native["mismatches"]:
            failed.append(case["name"] + " mismatch")
        if (plain["errors"] or 0) or (native["errors"] or 0):
            failed.append(case["name"] + " errors")
        if ota and not ota["passed"]:
            failed.append(case["name"] + " ota")
    out = os.path.join(HERE, "results.json")
    with open(out, "w") as f:
        json.dump(report, f, indent=2)
    print("wrote", out)
    if failed:
        print("FAILED:", ", ".join(failed))
        raise SystemExit(1)
    print("all cases passed")


if __name__ == "__main__":
    main()
