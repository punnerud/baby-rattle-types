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
python3 src/bench/run.py --page                                                      # writes this page
```
