# Baby as a compiler

What is proved can also be built, by Baby and not by the language's own compiler:

```sh
baby call shop.py fare 1000 20          # builds it and runs one function: 800
baby build shop.py                      # a program: ./shop fare 1000 20
baby build shop.py --out shop.so        # a library with a header, shop.h (.dylib on a Mac, .dll on Windows, .o to link in)
baby build shop.py --out shop.c         # the C itself
baby build shop.py --with auto          # a program by the fastest of C, Rust, Blood and Rattle, as far as you have them
baby build shop.py --out shop.rt        # the same functions as Rattle, to read or go on with
```

It works from all 35 languages, as they share one tree: a function in COBOL or Ruby becomes nearly the same machine code as the same function in C. You
need `cc`, `clang` or `gcc`; Baby writes C, and that compiler writes the machine code. Your own build is not touched.

## Let Baby choose the compiler

```
$ baby build more.rs --with auto
more, by Blood:
  C           760.3 ms
  Rust        754.3 ms
  Blood       597.6 ms   chosen
  Rattle    5,065.7 ms
  64 answers of each are those of the tree
```

That is [this file](../src/bench/programs/more.rs) on an Apple M3 Pro. For [the loop of the benchmarks](../src/bench/programs/mix.py) the first three were equal, and C was taken.

One proof, and then each compiler that you have makes a program from the same tree:

1. **Written and built** in C, Rust, Blood and Rattle. One that is not installed, or cannot take all of the functions, is left out and named.
2. **Tested.** Each program is asked up to 12 times for each function, and has to give the answers of the tree that was proved. One wrong answer, and
   that compiler is out.
3. **Timed** on the largest work that the baby lines allow, or on yours: `--try "digits 5000000"`. The answers are compared there too.
4. **The fastest is kept.** Within a twentieth of each other they count as equal, and the first in the list is taken.

The proof, each compiler's program and the choice are kept by fingerprint. As long as neither the functions nor the compilers change, the next build
takes about a second. The first may take a minute, mostly for the timing. On a busy machine the times are less sure, and so is the choice between two that are close.

`--with c,rust` tries only these, `--with rattle` uses that one alone, and without `--with` it is C. Libraries, object files and C are always made through C.

| | compiler | while it runs |
|---|---|---|
| `c` | `cc`, `clang` or `gcc`, or `CC` | nothing is asked again inside |
| `rust` | `rustc`, or `RUSTC` | places in a list are checked once more |
| `blood` | [`blood`](https://github.com/anomalyco/blood), or `BLOOD`; has no numbers of 128 bits | each operation is checked once more |
| `rattle` | [`rattle-mpe`](https://github.com/punnerud/rattle-mpe) on a Mac with Apple silicon (`brew install punnerud/rattle/rattle-macos`), [Rattle](https://github.com/punnerud/rattle) elsewhere, or `RATTLE` | each operation is checked once more; [much slower today](../src/bench/README.md#why-rattles-is-slower-here), and tested on a Mac only |

## Built once for all languages

Programs, also those of `baby call` and of `baby build` without `--with`, are kept by what Baby writes, and that names no file and no language. So a function that is the same in Python, Ruby and PHP is
built, tested and timed once. The loop of the benchmarks took 5.3 seconds from Python the first time, and then 0.2 to 0.8 from Ruby, JavaScript, PHP, Lua and Rust.
Built from all 35 languages it is 18 programs: the rest have another name for the function, numbers of another size, or say it in another way.

With `--with`, before a program is taken over from another language, it has to give the answers of the tree of this one. So a mistake in how Baby reads one language
cannot hide behind another. The *proofs* are not shared between languages: their rules for numbers differ, and each is proved by its own.

## Why it can be faster

The tree that is built is the one that was proved, so nothing is asked again while it runs: no test for 0, for a place outside a list or for a number
that does not fit. And Baby knows how large each number can be:

- a number gets the narrowest of 32, 64 and 128 bits that holds it, whatever the language would have used;
- `a % m`, where `a` is known to be below `2 * m`, is one subtraction and no division;
- where nothing can be negative, no sign is looked at.

In [the loop of the benchmarks](../src/bench/README.md) this makes it about three times as fast as Rust and C. Where the ranges say nothing useful, it is as fast as C and no
faster. Somebody who works out the same ranges by hand gets the same speed in C or Rust.

## What stays safe

Code that nobody proved may call a function that Baby built. So each function first asks whether its arguments are what its line says, and stops
the program if they are not:

```
$ ./shop each 1000 0
baby: each: seats is not self >= 1 and self <= 500
```

Between functions of the same file nothing is asked, as every call there is proved. A list is given as a pointer and a length.

## What is not built

Whole numbers, bools and lists that come in as parameters are built. A function with anything else is named, with the reason, and the rest of the file is built:

- one that is not proved;
- texts, exact decimals, records, maps, values that may be missing;
- a list that is made or grows inside the function;
- a number with no upper end that is known, as Python has them: say in the line how large the arguments may be.

`baby build` ends with status 1 if something was left out, and 0 if all was built.

## What is trusted

The proof says that the tree is safe. That the C does what the tree says is tested, not proved: [`tests_machine.py`](../src/cli/tests_machine.py) builds the examples and
the rules of every language and thousands of random functions, compares the answers with those of the tree, and lets the compiler look for undefined
behaviour. The same examples and rules are built through Rust, Blood and Rattle too. The compiler that is used is trusted, as always. In Rattle (`.rt`) each operation is checked once more as it runs, which is slower.
