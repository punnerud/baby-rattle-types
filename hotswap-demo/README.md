# Hot swap

A long-running program calls `reduced(price, off)` in a loop. A watcher thread looks at `live/reduced.py`. When the file changes, the new version is copied to a snapshot and given to `baby`. The new version is swapped into the running process only if Baby proves it and the `# baby:` line is present and unchanged. Otherwise the old version stays, and the reason is logged.

`--native` builds the candidate with `baby build` to a `.so` and loads it with `ctypes`.

## Install

Install Baby as [the front page](../README.md#install) says, so that `baby` is on your PATH:

```sh
brew install punnerud/baby-rattle-types/baby-rattle-types   # Mac and Linux
pipx install git+https://github.com/punnerud/baby-rattle-types     # Mac, Linux and Windows
```

From this clone, `pip install .` at the repository root also works. Native mode needs `cc`, `clang` or `gcc`.

## Run

```sh
cd hotswap-demo
python3 scenario.py              # Python mode
python3 scenario.py --native     # native mode
python3 latency.py 20            # 20 swaps, Python
python3 latency.py 20 --native
```

To watch it yourself, start `python3 app.py` (or `python3 app.py --native`) and edit `live/reduced.py`. The log is one JSON line per event on stdout. `status.json` holds the live version, the call counts and the last result.

## Files

| File | What it is |
|---|---|
| `app.py` | the running program |
| `live/reduced.py` | the function that is swapped |
| `scenario.py` | the cases below |
| `latency.py` | file-change-to-live latency |

Build output, logs and `status.json` stay in this folder and are not committed.

## What was measured

On Linux x86_64, Python 3.12, with `baby` installed from this clone.

`scenario.py` in Python mode: the type-correct change, `100 + off`, and the return to the original were swapped in. `price + off`, `off - price - 1`, a syntax error, `eval`, a removed baby line and a weakened contract were refused. The process id stayed the same. 7600 calls, 0 errors, 0 results outside the type.

`scenario.py --native`: the same cases, with the same answers. 8000 calls, 0 errors, 0 results outside the type.

`latency.py 20`: 20 swaps, 0 refused. Python: min 132.4 ms, median 150.4 ms, max 480.6 ms; 8200 calls, 0 errors. Native: min 317.6 ms, median 339.2 ms, max 349.0 ms; 11600 calls, 0 errors.

The front page says that writing `100 + off` by mistake is stopped. That is not so. The result is always 100 to 200, inside 0 to 10000, so Baby proves it, and the demo swaps it in.

## Limitations

- Baby proves only the declared type, not that the new version is the same function as the old one.
- `baby` exits 0 on a file without a baby line. The guard must itself require the baby line to be present and unchanged.
- One function, integer arguments, the same process.
