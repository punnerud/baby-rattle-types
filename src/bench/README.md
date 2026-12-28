# Benchmarks: each language's own compiler, and Baby's

Baby can be used in two ways, and they have different times:

- **As a type system.** Baby checks, and your own compiler builds. The program is then exactly as fast as without Baby: the column *its own*.
- **As a compiler, which is an option.** [`baby build`](../../lang/COMPILE.md) makes machine code itself, from the same file and from what was proved: the column
  *built by Baby*. Or it writes the functions as [Rattle](https://github.com/punnerud/rattle), which Rattle's own compiler builds: *Baby to Rattle*.

For whole programs of Rust and Rattle, with sorting, maps, threads and memory, see the
[benchmarks of Rattle MPE](https://github.com/punnerud/rattle-mpe/blob/main/rattle/docs/BENCHMARKS.md).

## The loop

[The same loop](programs) is written in every language: a multiplication, a sum, a rest and a division for each turn.

```c
// baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
int mix(int n) {
    int x = 1, total = 0, i = 1;
    while (i <= n) {
        x = (x * 1103 + 12345) % 65536;
        total = (total + x / 3) % 1000003;
        i = i + 1;
    }
    return total;
}
```

Baby proves it in all 35 languages: for every `n` up to a hundred million, no number leaves its range on the way, and the answer is between 0 and
1,000,002. Every program gave the right answer in the run that was timed.

<!-- table -->
| Language | Its own compiler | Bits of a whole number | Its own, ns | **Built by Baby, ns** | Times faster | Baby to Rattle, ns | `split(1000, 0)` without Baby |
|---|---|---|---:|---:|---:|---:|---|
| [C++](../../lang/cpp/README.md) | `-O2` | 32 | 3.5 | 1.1 | 3.1 | 18.9 | stops: killed by a signal, an accident of the build |
| [Ada](../../lang/ada/README.md) | `-O2` | 32 | 3.5 | 1.2 | 3.0 | 18.1 | stops: CONSTRAINT_ERROR : fares.adb:42 divide by zero |
| [Swift](../../lang/swift/README.md) | `-O` | 64 | 3.6 | 1.3 | 2.9 | 18.7 | stops: killed by a signal |
| [Fortran](../../lang/fortran/README.md) | `-O2` | 32 | 3.7 | 1.1 | 3.3 | 17.4 | stops: killed by a signal |
| [Rust](../../lang/rust/README.md) | `-C opt-level=3` | 32 | 3.7 | 1.2 | 3.2 | 17.3 | stops: attempt to divide by zero |
| [C#](../../lang/csharp/README.md) | Release | 32 | 3.8 | 1.2 | 3.3 | 29.8 | stops: DivideByZeroException |
| [Go](../../lang/go/README.md) | as it is run | 32 | 3.8 | 1.1 | 3.5 | 19.1 | stops: integer divide by zero |
| [Visual Basic](../../lang/vb/README.md) | Release | 32 | 3.9 | 1.2 | 3.4 | 18.7 | stops: DivideByZeroException |
| [C](../../lang/c/README.md) | `-O2` | 32 | 4.1 | 1.1 | 3.6 | 18.8 | **goes on** with `-296222464`, an accident of the build |
| [JavaScript](../../lang/javascript/README.md) | Node | decimal | 4.1 | 1.1 | 3.7 | 18.1 | **goes on** with `Infinity` |
| [Objective-C](../../lang/objc/README.md) | `-O2` | 32 | 4.1 | 1.2 | 3.5 | 27.2 | **goes on** with `-296222464`, an accident of the build |
| [Blood](../../lang/blood/README.md) | `--release --opt 3` | 32 | 4.1 | 1.2 | 3.6 | 18.2 | stops: division_by_zero |
| [Scala](../../lang/scala/README.md) | HotSpot | 32 | 4.3 | 1.1 | 3.8 | 18.9 | stops: ArithmeticException: / by zero |
| [Java](../../lang/java/README.md) | HotSpot | 32 | 4.3 | 1.1 | 3.9 | 19.2 | stops: ArithmeticException: / by zero |
| [Kotlin](../../lang/kotlin/README.md) | HotSpot | 32 | 4.5 | 1.1 | 3.9 | 18.8 | stops: ArithmeticException: / by zero |
| [Zig](../../lang/zig/README.md) | `ReleaseSafe` | 64 | 4.5 | 1.2 | 3.9 | 16.9 | stops: killed by a signal |
| [TypeScript](../../lang/typescript/README.md) | Bun | decimal | 4.6 | 1.8 | 2.6 | 18.0 | **goes on** with `Infinity` |
| [Julia](../../lang/julia/README.md) | `-O2` | 64 | 5.5 | 1.2 | 4.7 | 19.0 | stops: DivideError: integer division error |
| [Dart](../../lang/dart/README.md) | `dart run` | 64 | 5.6 | 1.1 | 4.9 | 19.6 | stops: IntegerDivisionByZeroException |
| [Object Pascal](../../lang/pascal/README.md) | `-O2` | 32 | 5.7 | 1.1 | 5.0 | 18.9 | stops: Division by zero |
| [Scheme](../../lang/scheme/README.md) | as it is run | any | 17.4 | 1.2 | 14.8 | 26.8 | stops: Numerical overflow |
| [Lua](../../lang/lua/README.md) | as it is run | 64 | 19.1 | 1.2 | 16.3 | 18.0 | stops: attempt to divide by zero |
| [Clojure](../../lang/clojure/README.md) | HotSpot | 64 | 20.2 | 1.1 | 17.7 | 21.7 | stops: Divide by zero |
| [Common Lisp](../../lang/commonlisp/README.md) | as it is run | any | 20.9 | 1.1 | 18.2 | 18.9 | stops: DIVISION-BY-ZERO |
| [PHP](../../lang/php/README.md) | as it is run | 64 | 25.0 | 1.2 | 21.7 | 18.0 | stops: DivisionByZeroError: Division by zero |
| [Ruby](../../lang/ruby/README.md) | as it is run | any | 56.6 | 1.1 | 49.7 | 29.6 | stops: ZeroDivisionError |
| [Python](../../lang/python/README.md) | as it is run | any | 84.1 | 1.1 | 73.4 | 17.1 | stops: ZeroDivisionError |
| [Perl](../../lang/perl/README.md) | as it is run | 64 | 126 | 1.1 | 112 | 18.9 | stops: division by zero |
| [PowerShell](../../lang/powershell/README.md) | as it is run | decimal | 137 | 1.1 | 121 | 19.2 | **goes on** with `0`, and prints an error |
| [SQL](../../lang/sql/README.md) | PL/pgSQL, by the clock | 32 | 155 | 1.1 | 139 | 16.2 | stops: division by zero |
| [R](../../lang/r/README.md) | as it is run | 32 | 288 | 1.1 | 262 | 17.5 | **goes on** with `NA` |
| [COBOL](../../lang/cobol/README.md) | `-O2` | 32 | 521 | 1.1 | 455 | 16.8 | **goes on** with `0` |
| [Scratch](../../lang/scratch/README.md) | scratch-vm, turbo | decimal | 1,341 | 1.1 | 1,167 | 18.3 | **goes on** with `Infinity` |
| [Shell](../../lang/shell/README.md) | as it is run | 64 | 3,860 | 1.1 | 3,411 | 19.0 | stops: division by 0 |
| [MATLAB](../../lang/matlab/README.md) | Octave | decimal | 4,363 | 1.1 | 3,966 | 18.9 | **goes on** with `Inf` |

Measured on Apple M3 Pro, in nanoseconds for a turn. 9 of the 35 go on after a division by zero, with a value that means nothing.

The same loop [written by hand](programs/hand/mix.c) in C, by somebody who worked out the ranges first: **1.2 ns**.
<!-- end -->

## Why Baby's is faster here

The proof knows that `x` is below 65,536 and `total` below 1,000,003. So `total + x / 3` is below twice 1,000,003, and the last `%` is one
subtraction and no division. Clang does not find that by itself, and neither do the others. That is all of the gain: it is not that Baby has a better
compiler, for Baby writes C and clang builds it. Whoever works out the ranges by hand gets the same in C, as the last line above shows. Baby
does it from the line that is there already, and the file may as well be Python or COBOL: all 35 become nearly the same machine code.

**How much there is to gain depends on the function, and may be nothing:**

<!-- more -->
| | Rust's own compiler | Built by Baby | Baby to Rattle |
|---|---:|---:|---:|
| `shared`: the greatest common divisor, 20 million times | 6.6 | 6.6 | 123 |
| `primes`: which numbers to a million are prime | 62.5 | 60.4 | 571 |
| `digits`: the sum of the digits, 20 million times | 8.8 | 5.0 | 140 |
<!-- end -->

In nanoseconds for each number, from [`more.rs`](programs/more.rs). `shared` and `primes`
divide by a number that changes, and there Baby is as fast as Rust and no faster. In `digits` it gains from numbers that are never negative and fit 32
bits, where the file says `i64`.

## Another road for each function

[`baby build --with auto`](../../lang/COMPILE.md#let-baby-find-the-fastest-road) writes each function in several ways, gives them to several compilers, and
puts the best of each into one program. The functions of [`roads.rs`](programs/roads.rs), in clock cycles for each turn:

<!-- roads -->
| | Rust's own compiler | Baby, the plain way | **Baby, `--with auto`** | Times faster than Rust | The road that was found |
|---|---:|---:|---:|---:|---|
| `mix` | 12.79 | 5.17 | **2.95** | 4.3 | Clang, the remainder after the loop |
| `squares` | 11.18 | 5.01 | **1.91** | 5.9 | GCC, the remainder after the loop |
| `shared` | 99.43 | 102.06 | **85.73** | 1.2 | GCC, the plain way |
| `primes` | 181.13 | 182.13 | **193.00** | 0.9 | Clang, the plain way |

Measured on the energy-saving cores of Apple M3 Pro.
<!-- end -->

The same proved functions, and the same answers. The gain is largest where a remainder can wait until after the loop. Where no road is faster, as in a function that is mostly one division, nothing is gained.
Cycles are counted by the system, and change much less than seconds when the machine is busy; each is the least of thirty runs. Differences below a tenth mean nothing.

## Several compilers in one program, or one alone

Four more functions, of [`together.rs`](programs/together.rs), and each compiler alone gets the way of writing that suits it best, function by function.
Clock cycles for each turn, on another machine than above:

<!-- together -->
| | Rust's own compiler | Baby by Clang | Baby by GCC | Baby by Rust | Baby by Blood | **Baby, several in one program** | Made by |
|---|---:|---:|---:|---:|---:|---:|---|
| `mix` | 13.17 | 3.13 | 4.57 | 3.09 | 3.10 | **3.13** | Rust |
| `squares` | 11.29 | 1.36 | 1.05 | 1.36 | 1.69 | **1.08** | GCC |
| `shared` | 66.03 | 69.14 | 71.58 | 63.71 | 70.27 | **69.36** | Rust |
| `primes` | 65.09 | 66.97 | 58.65 | 67.85 | 69.63 | **60.90** | GCC |
| `digits` | 22.62 | 15.23 | 16.57 | 13.61 | 14.80 | **13.98** | Rust |
| `power` | 13.51 | 14.59 | 14.27 | 16.50 | 14.57 | **14.34** | GCC |
| `thirds` | 11.39 | 4.95 | 3.91 | 4.41 | 4.63 | **4.31** | GCC |
| `evens` | 3.48 | 1.03 | 1.30 | 1.04 | 4.10 | **1.08** | Clang |
| Geometric mean | 17.22 | 8.29 | 8.38 | 8.11 | 10.06 | **7.77** | |

Measured on the fast cores of Apple M1, the median of 30 runs. In the mean the program of several takes 2.2 times fewer cycles than Rust's own compiler gives, and 4% fewer than Baby by Rust alone, the best of the single ones.
<!-- end -->

- **Most of the gain is in how the function is written**, which the proved ranges allow, and less in which compiler gets it.
- The program of several is the best in the mean by little, so little that it may be noise. It is not the best at any one function: the compiler
  that is best there does as well or a little better alone. What it does is to avoid the bad ones, such as Blood at `evens`.
- **Rust's own compiler is ahead at `power` and `shared`**, by about a twentieth. Blood was not chosen for any of the eight.
- All of it was done a second time, from the build on: within a tenth of these numbers, and the program of several was then 5% ahead of the best single one.
- The roads were chosen from one round of measurements and all was measured again afterwards, by [`together.py`](together.py) and not by `--with auto`.
  Eight small functions say little about a large program.

## Loops split over the cores

With [`--cores`](../../lang/COMPILE.md#split-a-loop-over-the-cores) a loop whose turns can be done in any order is shared between the cores. The same eight functions, with ten million turns
in most of them:

<!-- cores -->
| Function | Plain Rust, ms | Baby by C, one core, ms | **`--cores`, ms** | Against one core | Against plain Rust |
|---|---:|---:|---:|---:|---:|
| `squares` | 35.2 | 4.1 | **1.1** | 3.9 | 32.9 |
| `shared` | 78.0 | 83.9 | **15.2** | 5.5 | 5.1 |
| `primes` | 63.3 | 62.8 | **14.6** | 4.3 | 4.3 |
| `digits` | 91.1 | 57.7 | **13.3** | 4.3 | 6.8 |
| `thirds` | 38.7 | 17.9 | **4.3** | 4.1 | 8.9 |
| `evens` | 10.9 | 3.2 | **0.9** | 3.6 | 12.4 |
| `mix` | 41.1 | 9.7 | **9.7** | 1.0 | 4.3 |
| `power` | 41.7 | 45.0 | **45.0** | 1.0 | 0.9 |

Milliseconds by the clock on Apple M1 with 8 cores, four fast and four slow, the median of 45 runs, without what starting takes.
<!-- end -->

`mix` and `power` are not split, for each turn needs the number that the turn before made: both columns are the same program. The comparison is not a fair one between
compilers, since plain Rust was not told to use more than one core; it shows what is gained without changing the file. What takes about a millisecond is measured less surely.

Would the turns be faster if Rust or Blood made them? The same threads, and the work of each part by each compiler, ten million turns on all 8 cores of the M1, in
milliseconds, the better of two ways of writing for each:

| | Clang | GCC | Rust | Blood | Rust or Blood against the best of Clang and GCC |
|---|---:|---:|---:|---:|---:|
| `digits` | 12.4 | 15.6 | 11.5 | 12.4 | 1.08 times as fast |
| `shared` | 35.0 | 38.8 | 34.3 | 37.8 | 1.02 |
| `evens` | 0.67 | 0.71 | 0.65 | 2.93 | 1.03 |
| `thirds` | 3.5 | 3.0 | 3.3 | 3.6 | 0.93 |
| a sum like `squares` | 0.91 | 0.70 | 0.92 | 1.55 | 0.76 |

So a split loop stays with Clang and GCC.

## What each step gives

By the clock on the same M1. The first column is the geometric mean of the eight functions above. The second is [one loop](programs/table.rs)
that asks ten million times what a day costs:

| | Eight functions, against plain Rust | One loop with a small function, ms |
|---|---:|---:|
| Plain Rust | 1 | 35.5 |
| Baby, one core | 2.1 times as fast | 15.8 |
| and [small functions as tables](../../lang/COMPILE.md#a-small-function-as-a-table) | nothing there to make a table of | 3.5 |
| and `--cores`, on 8 cores | **6.2 times as fast** | **0.8** |

Plain Rust was not told to use more than one core, so the last line shows what is gained without changing the file, and not which compiler is best.

## Why Rattle's is slower here

Rattle checks each operation once more as it runs, and on a Mac only the first of its code generators, which does not optimize, is in the package
that was used. The numbers say how that build does today, and not what Rattle can do. Baby's own proof is the same in both.

## How to read it

- **One loop says little about a language.** It says how whole numbers in a loop are run, and nothing of texts, memory, threads or libraries. Do
  not choose a language by it.
- A turn's time is the time of a long run less that of a short one, divided by the turns: what starting costs is not in it. It is the least of
  five runs, in seconds of the processor and not of the clock, for the machine did other work too. *Built by
  Baby* and *Baby to Rattle* were measured two to four times on different occasions, and the least was kept; the languages' own times once. SQL runs in a server and is timed by the clock.
- **Less than a fifth between two languages means nothing here.** C and C++ run the same code by the same compiler, and still do not measure alike.
- The languages do not do the same work for `%`: some check for overflow, some use 64 bits, some a floating number, some numbers of any size.
- `split(1000, 0)` is `total / people` from the examples of each language, run without Baby's word. With its line, Baby refuses it in all of them
  before it runs, and says where.
- What Baby built is timed the same way, as a program that gets `n` when it starts. The differences between the languages in that column are
  noise: it is the same code.
- Baby builds functions of whole numbers, bools and lists. [What it does not build](../../lang/COMPILE.md#what-is-not-built).

## Measure it yourself

```sh
LANG_TOOLS=/folder/with/tools BLOOD=/path/to/blood python3 src/bench/run.py          # all, or name some: rust python go
python3 src/bench/run.py --more                                                      # the functions of more.rs
python3 src/bench/together.py                                                        # says how several compilers in one program are measured
python3 src/bench/run.py --page                                                      # writes this page
```
