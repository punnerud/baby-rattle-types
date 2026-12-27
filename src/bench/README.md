# Benchmarks, beside Rust and Blood

Baby runs before the program does. It changes neither your code nor your compiler, so **a language is as fast with Baby as without it**. What
it changes is what can go wrong. This page shows both: how fast every language is on the same small loop, beside Rust and
[Blood](https://github.com/anomalyco/blood), and what each does with a division by zero.

For whole programs of Rust, Blood and Rattle, with sorting, maps, threads and memory, see the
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

Baby proves it in all 34 languages: for every `n` up to a hundred million, no number leaves its range on the way, and the answer is between 0 and
1,000,002. Blood is not one of Baby's languages, and is here to compare with. Every program gave the right answer in the run that was timed.

<!-- table -->
| Language | Built or run | Bits of a whole number | ns for a turn | Times Rust | `split(1000, 0)` without Baby |
|---|---|---|---:|---:|---|
| [C++](../../lang/cpp/README.md) | `-O2` | 32 | 3.5 | 0.9 | stops: killed by a signal, an accident of the build |
| [Ada](../../lang/ada/README.md) | `-O2` | 32 | 3.5 | 0.9 | stops: CONSTRAINT_ERROR : fares.adb:42 divide by zero |
| [Swift](../../lang/swift/README.md) | `-O` | 64 | 3.6 | 0.9 | stops: killed by a signal |
| [Fortran](../../lang/fortran/README.md) | `-O2` | 32 | 3.7 | 0.9 | stops: killed by a signal |
| [C#](../../lang/csharp/README.md) | Release | 32 | 3.8 | 0.9 | stops: DivideByZeroException |
| [Go](../../lang/go/README.md) | as it is run | 32 | 3.8 | 1.0 | stops: integer divide by zero |
| [Visual Basic](../../lang/vb/README.md) | Release | 32 | 3.9 | 1.0 | stops: DivideByZeroException |
| [Rust](../../lang/rust/README.md) | `-C opt-level=3` | 32 | 4.0 | 1.0 | stops: attempt to divide by zero |
| [C](../../lang/c/README.md) | `-O2` | 32 | 4.1 | 1.0 | **goes on** with `-296222464`, an accident of the build |
| [JavaScript](../../lang/javascript/README.md) | Node | decimal | 4.1 | 1.0 | **goes on** with `Infinity` |
| [Objective-C](../../lang/objc/README.md) | `-O2` | 32 | 4.1 | 1.0 | **goes on** with `-296222464`, an accident of the build |
| [Blood](https://github.com/anomalyco/blood) | `--release --opt 3` | 32 | 4.2 | 1.0 | stops: division_by_zero |
| [Scala](../../lang/scala/README.md) | HotSpot | 32 | 4.3 | 1.1 | stops: ArithmeticException: / by zero |
| [Java](../../lang/java/README.md) | HotSpot | 32 | 4.3 | 1.1 | stops: ArithmeticException: / by zero |
| [Kotlin](../../lang/kotlin/README.md) | HotSpot | 32 | 4.5 | 1.1 | stops: ArithmeticException: / by zero |
| [Zig](../../lang/zig/README.md) | `ReleaseSafe` | 64 | 4.5 | 1.1 | stops: killed by a signal |
| [TypeScript](../../lang/typescript/README.md) | Bun | decimal | 4.6 | 1.1 | **goes on** with `Infinity` |
| [Julia](../../lang/julia/README.md) | `-O2` | 64 | 5.5 | 1.4 | stops: DivideError: integer division error |
| [Dart](../../lang/dart/README.md) | `dart run` | 64 | 5.6 | 1.4 | stops: IntegerDivisionByZeroException |
| [Object Pascal](../../lang/pascal/README.md) | `-O2` | 32 | 5.7 | 1.4 | stops: Division by zero |
| [Scheme](../../lang/scheme/README.md) | as it is run | any | 17.4 | 4.3 | stops: Numerical overflow |
| [Lua](../../lang/lua/README.md) | as it is run | 64 | 19.1 | 4.8 | stops: attempt to divide by zero |
| [Clojure](../../lang/clojure/README.md) | HotSpot | 64 | 20.2 | 5.0 | stops: Divide by zero |
| [Common Lisp](../../lang/commonlisp/README.md) | as it is run | any | 20.9 | 5.2 | stops: DIVISION-BY-ZERO |
| [PHP](../../lang/php/README.md) | as it is run | 64 | 25.0 | 6.2 | stops: DivisionByZeroError: Division by zero |
| [Ruby](../../lang/ruby/README.md) | as it is run | any | 56.6 | 14.1 | stops: ZeroDivisionError |
| [Python](../../lang/python/README.md) | as it is run | any | 90.5 | 22.5 | stops: ZeroDivisionError |
| [Perl](../../lang/perl/README.md) | as it is run | 64 | 126 | 31.2 | stops: division by zero |
| [PowerShell](../../lang/powershell/README.md) | as it is run | decimal | 137 | 34.1 | **goes on** with `0`, and prints an error |
| [SQL](../../lang/sql/README.md) | PL/pgSQL, by the clock | 32 | 155 | 38.5 | stops: division by zero |
| [R](../../lang/r/README.md) | as it is run | 32 | 288 | 71.7 | **goes on** with `NA` |
| [COBOL](../../lang/cobol/README.md) | `-O2` | 32 | 521 | 129.7 | **goes on** with `0` |
| [Scratch](../../lang/scratch/README.md) | scratch-vm, turbo | decimal | 1,341 | 333.8 | **goes on** with `Infinity` |
| [Shell](../../lang/shell/README.md) | as it is run | 64 | 3,860 | 960.5 | stops: division by 0 |
| [MATLAB](../../lang/matlab/README.md) | Octave | decimal | 4,363 | 1,085.6 | **goes on** with `Inf` |

Measured on Apple M3 Pro. 9 of the 35 go on after a division by zero, with a value that means nothing.
<!-- end -->

## How to read it

- **One loop says little about a language.** It says how whole numbers in a loop are run, and nothing of texts, memory, threads or libraries. Do
  not choose a language by it.
- A turn's time is the time of a long run less that of a short one, divided by the turns: what starting costs is not in it. It is the least of
  five runs, in seconds of the processor and not of the clock, for the machine did other work too. SQL runs in a server and is timed by the clock.
- **Less than a fifth between two languages means nothing here.** C and C++ run the same code by the same compiler, and still do not measure alike.
- The languages do not do the same work for `%`: some check for overflow, some use 64 bits, some a floating number, some numbers of any size.
- `split(1000, 0)` is `total / people` from the examples of each language, run without Baby's word. With its line, Baby refuses it in all of them
  before it runs, and says where.

## Measure it yourself

```sh
LANG_TOOLS=/folder/with/tools BLOOD=/path/to/blood python3 src/bench/run.py          # all, or name some: rust blood go
python3 src/bench/run.py --page                                                      # writes this page
```
