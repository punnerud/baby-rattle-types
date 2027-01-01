# Larger hot-swap cases

Five programs, each with several typed functions that call each other. `run.py` starts each one as a long-running process, swaps a type-correct change, refuses a type-breaking change, an unreadable change, a callee that breaks the proof, and a contract change, then swaps the original back. It does this once with the source run by its own language, and once with a binary from `baby build`.

For every swapped version it compares three answers on the same inputs: the source, Baby's evaluator of the shared tree, and the native binary. Inputs are the ends of the declared ranges and 80 random values inside them.

```sh
cd hotswap-demo/cases
python3 run.py
```

## Cases

| Case | Language | What it exercises |
|---|---|---|
| `billing` | Python | discount, VAT, clamp, and a call chain |
| `checksum` | Python | a Fletcher-style loop over a list of bytes |
| `lists` | Python | index, max, and a capped sum; native build uses `--cores` |
| `filter` | Python | integer EMA, slew limit, and clamp |
| `fares` | C | the same kind of fare functions, built from C |

CRC-32, varint and zigzag need `^`, `&`, `<<` and `>>`. Baby does not read those operators in Python, C, Go or Rust, so the checksum case uses addition and a remainder-style fold instead. The unreadable change in `checksum` and in `fares` is exactly that refused operator.

## Results

On Linux x86_64, Python 3.12, with `baby` from this clone. Each case accepted 2 swaps and refused 4, in both plain and native mode. No call failed. No compared input disagreed.

| Case | Functions | Swaps | Inputs compared | Mismatches | Median latency, plain | Median latency, native | Median native build |
|---|---:|---|---:|---:|---:|---:|---:|
| billing | 4 | 2 accepted, 4 refused, both modes | 328 | 0 | 148.2 ms | 367.3 ms | 212.5 ms |
| checksum | 4 | 2 accepted, 4 refused, both modes | 336 | 0 | 145.8 ms | 374.7 ms | 225.1 ms |
| lists | 4 | 2 accepted, 4 refused, both modes | 336 | 0 | 146.1 ms | 408.4 ms | 259.7 ms |
| filter | 4 | 2 accepted, 4 refused, both modes | 328 | 0 | 146.6 ms | 370.1 ms | 212.5 ms |
| fares | 3 | 2 accepted, 4 refused, both modes | 328 | 0 | 206.6 ms | 369.5 ms | 210.7 ms |

Calls during the runs: billing 2550 plain and 2950 native, checksum 2600 and 3000, lists 2650 and 3100, filter 2550 and 2950, fares 2750 and 3050. Errors: 0.

The signed path was run for `billing` and `fares`. A proved bundle signed with the trusted key was accepted and swapped in: billing went from 23716 to 11858, fares from 251 to 125, matching the new source. A tampered binary was refused and the live binary stayed. A contract change was refused. A source that Baby does not prove was not published.

## What is proved, and what is tested

Baby proves the declared type of each function, and of the functions it calls. The swap guard, the signature check, and the comparison of source, tree and binary are tested on these inputs. They are not proved.

The tree evaluator is the one in `src/anyport/meaning.py`. That the C written by `baby build` does what the tree says is tested here, as it is in the rest of the repository.

## Gaps

- Bitwise operators are not read, so a real CRC-32 cannot be proved or built.
- A list has no length in the Python line, so a sum has to cap itself.
- `--cores` was passed for the list case. This run did not check whether a loop was split.
- The signed path here checks the bundle and swaps the binary. It does not repeat the health-check rollback of `device.py`.
