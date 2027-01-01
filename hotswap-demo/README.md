# Hot swap

A long-running program calls `reduced(price, off)` in a loop. Two flows live here.

In the first, a watcher thread looks at `live/reduced.py`. When the file changes, the new version is copied to a snapshot and given to `baby`. The new version is swapped into the running process only if Baby proves it and the `# baby:` line is present and unchanged. Otherwise the old version stays, and the reason is logged.

`--native` builds the candidate with `baby build` to a `.so` and loads it with `ctypes`.

In the second, a field update, the binary is bound to its proof. The build side proves, builds and signs a bundle. The device side verifies the signature, loads the library, runs a short health check, and only then swaps. The previous version stays loaded until the new one is confirmed. If the health check fails, the old version stays live.

## Install

Install Baby as [the front page](../README.md#install) says, so that `baby` is on your PATH:

```sh
brew install punnerud/baby-rattle-types/baby-rattle-types   # Mac and Linux
pipx install git+https://github.com/punnerud/baby-rattle-types     # Mac, Linux and Windows
```

From this clone, `pip install .` at the repository root also works. Native mode needs `cc`, `clang` or `gcc`. The field-update flow needs Ed25519: the `cryptography` package, or OpenSSL 3.

## Run

```sh
cd hotswap-demo
python3 scenario.py              # Python mode
python3 scenario.py --native     # native mode
python3 latency.py 20            # 20 swaps, Python
python3 latency.py 20 --native

python3 publish.py --gen-keys build/keys
python3 publish.py live/reduced.py --key build/keys/private.pem --out build/factory
python3 ota_scenario.py          # signed field-update cases
python3 ota_latency.py 20        # 20 signed swaps
```

To watch the first flow yourself, start `python3 app.py` (or `python3 app.py --native`) and edit `live/reduced.py`. The log is one JSON line per event on stdout. `status.json` holds the live version, the call counts and the last result.

## Files

| File | What it is |
|---|---|
| `app.py` | the running program of the first flow |
| `live/reduced.py` | the function that is swapped |
| `scenario.py`, `latency.py` | the first flow: cases, and file-change-to-live latency |
| `publish.py` | prove, build, and write a signed bundle |
| `device.py` | verify, load, health-check, swap, roll back |
| `bundle.py` | the bundle format and the Ed25519 signature |
| `ota_scenario.py`, `ota_latency.py` | the field-update cases, and inbox-to-live latency |

Build output, logs, keys and `status.json` stay in this folder and are not committed.

## Signing

This repository already signs programs that machines share through a cache: HMAC with `RATTLE_TYPES_CACHE_KEY`, a secret that every machine holds. See [Shared between machines](../lang/COMPILE.md#shared-between-machines). That does not fit a field device. Whoever holds the secret can sign, so a stolen device key would be a signing key. The field-update flow uses Ed25519 instead. The publisher keeps the private key. The device holds only the public key.

The signature covers the manifest and the binary. The manifest names the source hash, the declared `# baby:` contract, the Baby verdict, and the Baby version, tool hash and rules hash.

## What was measured

On Linux x86_64, Python 3.12, with `baby` installed from this clone.

`scenario.py` in Python mode: the type-correct change, `100 + off`, and the return to the original were swapped in. `price + off`, `off - price - 1`, a syntax error, `eval`, a removed baby line and a weakened contract were refused. The process id stayed the same. 7600 calls, 0 errors, 0 results outside the type.

`scenario.py --native`: the same cases, with the same answers. 8000 calls, 0 errors, 0 results outside the type.

`latency.py 20`: 20 swaps, 0 refused. Python: min 132.4 ms, median 150.4 ms, max 480.6 ms; 8200 calls, 0 errors. Native: min 317.6 ms, median 339.2 ms, max 349.0 ms; 11600 calls, 0 errors.

`ota_scenario.py`: a valid signed proved bundle was swapped in. A tampered binary, a tampered manifest, a bundle signed by an untrusted key, and a contract mismatch were refused. A source that Baby does not prove was refused on the build side, and no bundle was written. A signed bundle whose binary failed the health check was rolled back, and the previous version stayed live. A valid bundle after those refusals was swapped in. The process id stayed the same. 5800 calls, 0 errors, 0 results outside the type.

`ota_latency.py 20`: 20 swaps, 0 refused, 0 rolled back. Min 6.9 ms, median 9.8 ms, max 13.3 ms; 4400 calls, 0 errors. That time is from the inbox change to the live function. Prove, build and sign happen on the build side, before the device sees the bundle.

The front page says that writing `100 + off` by mistake is stopped. That is not so. The result is always 100 to 200, inside 0 to 10000, so Baby proves it, and the demo swaps it in.

## What is proved, and what is only checked

Baby proves the declared type of `reduced`: for every price in 0..10000 and every discount in 0..100, the result is in 0..10000. That is the proof bound into the signed bundle.

The loader, the signature check, the health check and the rollback are tested by the cases above. They are not proved.

The device does not run Baby again. It trusts the signed verdict. The health check is seven calls with arguments in range, and asks only that each result is an integer in 0..10000. A function that is in type and still wrong for the shop can pass.

## Larger cases

[`cases/`](cases/README.md) runs five programs with several functions each, in Python and in C. It hot-swaps them, compares the source, Baby's tree and the native binary, and records the results.

## Limitations

- Baby proves only the declared type, not that the new version is the same function as the old one.
- `baby` exits 0 on a file without a baby line. The first flow requires the baby line to be present and unchanged. The build side of the field update does the same.
- One function, integer arguments, the same process.
- This is a process on Linux, not firmware. There is no secure boot, no flash A/B partition, and no hardware key store. The private key is a file. A real ESP32 deployment would keep the public key in eFuse or flash, sign images with a key the device never holds, and roll back if the new image does not mark itself valid.
- The health-check failure case is a stub binary signed together with a proved source. An honest publisher would not write that bundle. The case shows that a binary which does not keep the type is not left live.
