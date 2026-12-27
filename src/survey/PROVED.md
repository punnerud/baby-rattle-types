# How much of ordinary code passes

Measured on 27 December 2026 with [`proved.py`](proved.py). The 16 projects were chosen before anything was measured, and none was left out.
Tests, examples and scripts of the projects are not counted. No code of theirs is run, changed or kept here.

Every function gets the baby line that its own types say, with no condition made up, and is then checked as `baby` checks it.

| project | commit | language | functions | no types | no word | unread | not shown | below | proved |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| dustin/go-humanize | `40bf541cde` | go | 41 | 0 | 26 | 14 | 0 | 0 | 1 |
| google/uuid | `2d3c2a9cc5` | go | 78 | 0 | 53 | 25 | 0 | 0 | 0 |
| montanaflynn/stats | `58db28338f` | go | 223 | 0 | 215 | 6 | 0 | 0 | 2 |
| spf13/pflag | `e062cfe08b` | go | 699 | 0 | 557 | 87 | 0 | 0 | 55 |
| apache/commons-codec | `0ce498bbef` | java | 1021 | 0 | 620 | 351 | 8 | 15 | 27 |
| apache/commons-lang | `9f8fbc028f` | java | 3577 | 0 | 2787 | 639 | 16 | 17 | 118 |
| google/gson | `e44a74aa31` | java | 958 | 0 | 833 | 101 | 10 | 1 | 13 |
| jhy/jsoup | `d90d57521d` | java | 2048 | 0 | 1534 | 429 | 9 | 17 | 59 |
| dateutil/dateutil | `b06a4e661a` | python | 329 | 314 | 14 | 1 | 0 | 0 | 0 |
| mahmoud/boltons | `d31d821d56` | python | 971 | 931 | 38 | 2 | 0 | 0 | 0 |
| pallets/click | `fb0a8e1a62` | python | 540 | 0 | 428 | 101 | 0 | 1 | 10 |
| python-humanize/humanize | `5455ef8478` | python | 37 | 0 | 30 | 6 | 0 | 0 | 1 |
| date-fns/date-fns | `a9739fb3e5` | typescript | 1180 | 584 | 539 | 48 | 1 | 0 | 8 |
| sodiray/radash | `4cab1900d0` | typescript | 128 | 16 | 107 | 5 | 0 | 0 | 0 |
| toss/es-toolkit | `1d349e5679` | typescript | 1146 | 155 | 873 | 67 | 2 | 40 | 9 |
| uuidjs/uuid | `4337511b55` | typescript | 41 | 12 | 29 | 0 | 0 | 0 | 0 |
| **all** | | | **13017** | **2012** | **8683** | **1882** | **46** | **91** | **303** |

- **no types**: a parameter or the result has none. **no word**: baby has no word for one of the types: an object, a fraction, a function.
- **unread**: the line is there, and the checker refuses something in the body.
- **not shown**: it is read, and an error is not ruled out. Most of these throw on purpose if a value is wrong, so they need a narrower type.
- **below**: it is shown, but something that it calls is not. **proved**: all of it is shown, and all that it calls.

**What the number does not say.** Most of the proved functions are small: 198 of the 303 only give back or set one thing. A person would write
narrower types and get further, or put the computing in functions of its own. In TypeScript a `number` was taken to be whole.

**Before and after.** The first measurement, the same day, gave 138. Since then a method may name its fields without `this` and may set them, and
the lines here name the fields whose own type baby has a word for, as a person would.

## What stops the 1,882 that are not read

| reason (a function may have several) | functions |
|---|---:|
| a field of the object or class that has no word, such as a list or an object | 576 |
| a function of a library, or a method that is not known | 422 |
| overloads that differ only in their types | 157 |
| a new object | 102 |
| a text: its length, its characters, its methods | 96 |
| a call of a function of the project that got no line | 86 |
| something else | 770 |

## What the measurement found wrong in baby

Reading the proved functions by hand showed two mistakes, and looking for more of the kind a third. All are corrected and held by tests:

- `return this.size` was taken for a call of a method `size()` where both exist, so the field got the promise of the method.
- `queue.size()` was taken for a function of a file, folder or package called `queue`, also where `queue` was a variable.
- `fare()` was taken for the function of that name in another file, also where that file was not imported.

In all three cases a function could be called proved without being so. If you used baby before, run `baby` again.
