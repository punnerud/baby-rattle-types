# How much of ordinary code passes

Measured on 27 December 2026 with [`proved.py`](proved.py). The 16 projects were chosen before anything was measured, and none was left out.
Tests, examples and scripts of the projects are not counted. No code of theirs is run, changed or kept here.

Every function gets the baby line that its own types say, with no condition made up, and is then checked as `baby` checks it.

| project | commit | language | functions | no types | no word | unread | not shown | below | proved |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| dustin/go-humanize | `40bf541cde` | go | 41 | 0 | 8 | 32 | 0 | 0 | 1 |
| google/uuid | `2d3c2a9cc5` | go | 78 | 0 | 40 | 38 | 0 | 0 | 0 |
| montanaflynn/stats | `58db28338f` | go | 223 | 0 | 175 | 42 | 0 | 1 | 5 |
| spf13/pflag | `e062cfe08b` | go | 699 | 0 | 169 | 469 | 0 | 2 | 59 |
| apache/commons-codec | `0ce498bbef` | java | 1169 | 0 | 223 | 838 | 12 | 31 | 65 |
| apache/commons-lang | `9f8fbc028f` | java | 3893 | 0 | 558 | 2903 | 48 | 111 | 273 |
| google/gson | `e44a74aa31` | java | 1080 | 0 | 121 | 864 | 43 | 4 | 48 |
| jhy/jsoup | `d90d57521d` | java | 2287 | 0 | 255 | 1775 | 26 | 39 | 192 |
| dateutil/dateutil | `b06a4e661a` | python | 329 | 314 | 11 | 4 | 0 | 0 | 0 |
| mahmoud/boltons | `d31d821d56` | python | 971 | 931 | 38 | 2 | 0 | 0 | 0 |
| pallets/click | `fb0a8e1a62` | python | 562 | 2 | 58 | 458 | 7 | 3 | 34 |
| python-humanize/humanize | `5455ef8478` | python | 37 | 0 | 1 | 35 | 0 | 0 | 1 |
| date-fns/date-fns | `a9739fb3e5` | typescript | 1180 | 617 | 2 | 494 | 17 | 23 | 27 |
| sodiray/radash | `4cab1900d0` | typescript | 128 | 47 | 12 | 69 | 0 | 0 | 0 |
| toss/es-toolkit | `1d349e5679` | typescript | 1146 | 259 | 138 | 679 | 2 | 49 | 19 |
| uuidjs/uuid | `4337511b55` | typescript | 41 | 28 | 0 | 13 | 0 | 0 | 0 |
| **all** | | | **13864** | **2198** | **1809** | **8715** | **155** | **263** | **724** |

- **no types**: a parameter or the result has none. **no word**: baby has no word for one of the
  types, such as several results at once, or a type in a language where a value may run code of its own when it is copied.
- A type that baby knows nothing of, such as an object, is called `any` here: it may be kept and handed on, and no more.
- **unread**: the line is there, and the checker refuses something in the body.
- **not shown**: it is read, and an error is not ruled out. Most of these throw on purpose if a value is wrong, so they need a narrower type.
- **below**: it is shown, but something that it calls is not. **proved**: all of it is shown, and all that it calls.

**What the number does not say.** Most of the proved functions are small: 544 of the 724 only give back or set one thing. A person would write
narrower types and get further, or put the computing in functions of its own. In TypeScript a `number` was taken to be whole.

**Before and after.** The first measurement, the same day, gave 138 and the second 303. Since then `any` was added, which gives 9,857 functions a
line where 2,322 had one, and methods with `@Override` between the line and the head are counted, which they were not. The
checker has also become stricter, and what the second measurement called proved still is.

## What stops the 8,715 that are not read

| reason (a function may have several) | functions |
|---|---:|
| a field of the object or class that has no word, such as a list or an object | 1,458 |
| a function of a library, or a method that is not known | 1,958 |
| overloads that differ only in their types | 577 |
| a new object | 882 |
| a text: its length, its characters, its methods | 103 |
| a call of a function of the project that got no line | 53 |
| something else | 5,113 |

## What the measurement found wrong in baby

Reading the proved functions by hand showed two mistakes, and looking for more of the kind a third. All are corrected and held by tests:

- `return this.size` was taken for a call of a method `size()` where both exist, so the field got the promise of the method.
- `queue.size()` was taken for a function of a file, folder or package called `queue`, also where `queue` was a variable.
- `fare()` was taken for the function of that name in another file, also where that file was not imported.

In all three cases a function could be called proved without being so. After that we searched for such programs on purpose, in four rounds and in
all languages, and found many more: 483 of them are [kept as tests](../cli/holes.json), and all are refused now. If you used baby before, run `baby` again.
