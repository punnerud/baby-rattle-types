#!/usr/bin/env python3
"""Prove a source file, build it, and write a signed bundle.

Usage:
  publish.py --gen-keys DIR
  publish.py SOURCE --key PRIV.pem --out BUNDLE_DIR

The build side refuses if Baby does not prove the function, or if the
`# baby:` line is missing. Nothing is signed in that case.
"""
import json, os, shutil, subprocess, sys, tempfile

from bundle import FORMAT, FUNC, SYMBOL, generate_keys, sha256_file, write_bundle

HERE = os.path.dirname(os.path.abspath(__file__))
BABY = os.environ.get("BABY", "baby")


def contract_of(src):
    lines = src.splitlines()
    for i, l in enumerate(lines):
        if l.startswith(f"def {FUNC}("):
            j = i - 1
            while j >= 0 and lines[j].strip().startswith("#") and not lines[j].strip().startswith("# baby:"):
                j -= 1
            if j >= 0 and lines[j].strip().startswith("# baby:"):
                return lines[j].strip()
    return None


def baby_version():
    p = subprocess.run([BABY, "version", "--json"], capture_output=True, text=True, timeout=30)
    try:
        tool = json.loads(p.stdout).get("tool", {})
    except Exception:
        tool = {}
    return {
        "version": tool.get("version"),
        "tool_hash": tool.get("tool_hash"),
        "rules_hash": tool.get("rules_hash"),
    }


def prove(path):
    p = subprocess.run([BABY, "--json", path], capture_output=True, text=True, timeout=120)
    try:
        out = json.loads(p.stdout)
    except Exception:
        return False, f"baby gave no JSON (exit {p.returncode}): {(p.stdout + p.stderr).strip()[:300]}", None
    if p.returncode != 0 or out.get("problems"):
        probs = "; ".join(f"{x['file']}:{x['line']}: {x['what']}" for x in out.get("problems", []))
        return False, f"baby exit {p.returncode}: {probs or 'problem'}", out
    covered = sum(v.get("covered", 0) for v in out.get("languages", {}).values())
    if covered < 1:
        return False, "baby exit 0, but no function with a baby line was checked (nothing proved)", out
    return True, f"proved ({covered} covered)", out


def publish(source, key, out_dir):
    with open(source, encoding="utf-8") as f:
        src = f.read()
    contract = contract_of(src)
    if contract is None:
        raise SystemExit(f"refused: no '# baby:' line above def {FUNC}")
    ok, why, verdict = prove(source)
    if not ok:
        raise SystemExit(f"refused: {why}")
    with tempfile.TemporaryDirectory() as d:
        built_src = os.path.join(d, "reduced.py")
        built_so = os.path.join(d, "reduced.so")
        shutil.copy(source, built_src)
        p = subprocess.run([BABY, "build", built_src, "--out", built_so],
                           capture_output=True, text=True, timeout=300)
        if p.returncode != 0 or not os.path.exists(built_so):
            raise SystemExit(f"refused: baby build failed (exit {p.returncode}): {(p.stdout + p.stderr).strip()[:300]}")
        covered = sum(v.get("covered", 0) for v in (verdict or {}).get("languages", {}).values())
        manifest = {
            "format": FORMAT,
            "function": FUNC,
            "symbol": SYMBOL,
            "contract": contract,
            "source_sha256": sha256_file(source),
            "binary_sha256": sha256_file(built_so),
            "baby_verdict": "proved",
            "baby_covered": covered,
            "baby": baby_version(),
            "baby_said": why,
        }
        write_bundle(out_dir, source, built_so, manifest, key)
    print(f"published {out_dir}: {why}, contract {contract}")


def main():
    args = sys.argv[1:]
    if args[:1] == ["--gen-keys"] and len(args) == 2:
        d = args[1]
        generate_keys(os.path.join(d, "private.pem"), os.path.join(d, "public.pem"))
        print(f"wrote {d}/private.pem and {d}/public.pem")
        return
    if len(args) < 5 or "--key" not in args or "--out" not in args:
        raise SystemExit("usage: publish.py SOURCE --key PRIV.pem --out BUNDLE_DIR\n"
                         "       publish.py --gen-keys DIR")
    source = args[0]
    key = args[args.index("--key") + 1]
    out_dir = args[args.index("--out") + 1]
    publish(source, key, out_dir)


if __name__ == "__main__":
    main()
