# Baby as a compiler

What is proved can also be built, by Baby and not by the language's own compiler:

```sh
baby call shop.py fare 1000 20          # builds it and runs one function: 800
baby build shop.py                      # a program: ./shop fare 1000 20
baby build shop.py --out shop.so        # a library with a header, shop.h (.dylib on a Mac, .dll on Windows, .o to link in)
baby build shop.py --out shop.c         # the C itself
baby build shop.py --with auto          # each function by the fastest of C, GCC, Rust, Blood and Rattle, in one program
baby build a.py b.rb c.go --out all     # functions of several languages in one program
baby build shop.py --out shop.rt        # the same functions as Rattle, to read or go on with
```

It works from all 35 languages, as they share one tree: a function in COBOL or Ruby becomes nearly the same machine code as the same function in C. You
need `cc`, `clang` or `gcc`; Baby writes C, and that compiler writes the machine code. Your own build is not touched.

## Let Baby find the fastest road

```
$ baby build roads.rs --with auto
roads, by Mixed:
  C (Clang)  137.9 million clock cycles
  GCC        149.5 million clock cycles
  Rust       136.6 million clock cycles
  Blood      131.0 million clock cycles
  Mixed      124.1 million clock cycles   chosen
  185.8 million clock cycles by C, if every function is written in the plain way
    squares: by GCC, the remainder after the loop
    mix: by C (Clang), the remainder after the loop
    shared: by GCC
  72 answers of each are those of the tree
```

That is [this file](../src/bench/programs/roads.rs) on an Apple M3 Pro. One proof, and then every function gets its own best road, by two choices:

- **How the tree is written.** The plain way is as narrow as the ranges allow. Others reckon in 64 bits, so that nothing is widened inside a loop, or take
  the remainder of a sum once, *after* the loop: `t = (t + x) % m` becomes `t = t + x`, and then `t % m`. That is only done where nothing else in the loop looks
  at `t`, nothing that is added can be negative, and the number of turns shows that the sum fits 64 bits.
- **Which compiler takes it.** Clang, Rust and Blood share much of their machinery and are often close. GCC is another one, and wins and loses elsewhere.

What happens:

1. **Written** in each way, and built by C, and by GCC or Clang if `cc` is the other one. That says which way is best for each function.
2. **Built** in that way by Rust, Blood and Rattle too. One that is not installed, or cannot take all of the functions, is left out and named.
3. **Tested.** Each program is asked up to 12 times for each function, and has to give the answers of the tree that was proved. One wrong answer, and
   that road is closed. The answers are compared in the timed work too.
4. **Timed**, each function by itself, on work that the baby lines allow, or on yours: `--try "digits 5000000"`.
5. **Put together.** Where one compiler is clearly faster at a function than C, it does that function, and C does the rest: one program, with
   up to four compilers in it. Then it is tested as a whole.

What a function took is kept by its fingerprint, the way it was written, the compiler and the processor. So the same function in another file, or beside other
functions, is known already. The first build takes from some seconds to about a minute; if nothing changed, the next takes about one second.

On Apple silicon the clock cycles are counted, which hardly change when the machine is busy. Elsewhere it is seconds, and only runs between two quiet
runs of a known piece of work count. The fewer good runs there were, the larger a difference has to be before it decides anything, and Baby says what it is not sure of.

`--with c,gcc,rust` tries only these, `--with rattle` uses that one alone, and without `--with` it is C. Libraries, object files and C are always made through C.

| | compiler | while it runs |
|---|---|---|
| `c` | `cc`, `clang` or `gcc`, or `CC` | nothing is asked again inside |
| `gcc`, `clang` | the other C compiler, beside the one that `cc` is; or `GCC`, `CLANG` | nothing is asked again inside |
| `rust` | `rustc`, or `RUSTC` | places in a list are checked once more |
| `blood` | [`blood`](https://github.com/anomalyco/blood), or `BLOOD`; has no numbers of 128 bits | each operation is checked once more |
| `rattle` | [`rattle-mpe`](https://github.com/punnerud/rattle-mpe) on a Mac with Apple silicon (`brew install punnerud/rattle/rattle-macos`), [Rattle](https://github.com/punnerud/rattle) elsewhere, or `RATTLE` | each operation is checked once more; [much slower today](../src/bench/README.md#why-rattles-is-slower-here), and tested on a Mac only |

## Built once for all languages

Programs, also those of `baby call` and of `baby build` without `--with`, are kept by what Baby writes, and that names no file and no language. So a function that is the same in Python, Ruby and PHP is
built, tested and timed once. The loop of the benchmarks took 5.3 seconds from Python the first time, and then 0.2 to 0.8 from Ruby, JavaScript, PHP, Lua and Rust.
Built from all 35 languages it is 18 programs: the rest have another name for the function, numbers of another size, or say it in another way.

With `--with`, before a program is taken over from another language, it has to give the answers of the tree of this one. So a mistake in how Baby reads one language
cannot hide behind another. The *proofs* are not shared between languages: their rules for numbers differ, and each is proved by its own.

## A small function as a table

A function that can only be asked for 1,024 things or fewer, for the line says how large its arguments may be, is also tried as a list of all its answers, if another function calls it. They are found from the
proved tree when the program is built, unless that takes more than about a second. `--with auto` keeps it only where it is clearly faster, which it is if the function does some work and is called in a loop. C, Rust and Blood do this. In
[this file](../src/bench/programs/table.rs) a loop asks ten million times what a day costs. Milliseconds by the clock on an Apple M1, the median of 41 runs, where Rust's own compiler takes 35.5:

| Baby by | without the table | with it | times as fast |
|---|---:|---:|---:|
| Clang | 15.8 | 4.1 | 3.8 |
| GCC | 24.9 | 5.2 | 4.8 |
| Rust | 17.4 | 3.4 | 5.1 |
| Blood | 18.4 | 6.9 | 2.7 |
| `--with auto` | | 3.4 | |
| `--with auto --cores`, on 8 cores | | 0.8 | |

## Split a loop over the cores

```
baby build shop.rs --cores --out shop
```

A loop is shared between the cores of the machine if the order of its turns cannot matter. That is so when it counts from one number to another, and
every variable it sets is either set anew in each turn, or a sum: `x = x + e` or `x = (x + e) % m`, where `e` is proved never to be negative and nothing
else in the loop reads `x`. It may store into a list if each turn touches only its own place, `xs[i]` or `xs[i + 1]`; if two lists turn out to be partly the same
memory when the function is called, one core does it all. Such a loop may not be left in the middle. Each core adds up its own turns from 0, and then the sums are added.
This holds for all 35 languages, for it is seen in the shared tree. Every other loop is left as it was, so `--cores` never asks you to know which are safe.

- The program finds out by itself whether it is worth it: it does some turns alone, and wakes other cores only if more than about a third of a millisecond is left.
- `BABY_CORES=4` in the environment is the most it may use, and `BABY_CORES=1` is one.
- C, GCC and Clang do this, also with `--with auto`. The turns of a split loop are always made by one of those, and not by Rust or Blood. [We measured](../src/bench/README.md#loops-split-over-the-cores) what those would give: at most 8% more, and `--with auto` does not change road for less than 12%. On Windows its own threads are used. A `.c` file that is built this way needs `-pthread` elsewhere.
- The tests run every split loop of all the examples on three cores, compare the answers with the tree, and let Clang's or GCC's thread sanitizer look for two cores at the same number. It is tested, not proved.

[What it gives](../src/bench/README.md#loops-split-over-the-cores): on an M1 six of eight small functions became 3.6 to 5.5 times as fast as on one core.

## Several languages in one program

`baby build a.py b.rb c.go` puts the proved functions of all these files into one program. All languages come down to the same kind of tree, so nothing has to be
translated between them. If two files have a function of the same name, nothing is built and both are named. A function calls only functions of its own file.

## Shared between machines

Two ways:

- **The same folder**: `RATTLE_TYPES_CACHE` names it. It can be on a shared disk, or be kept between runs of GitHub Actions with `actions/cache`. What is in it is keyed by what the compilers
  say of themselves and by the kind of machine, not by where they are installed. Whoever can write there can put programs there that you will run.
- **A server**: `RATTLE_TYPES_CACHE_URL` and `RATTLE_TYPES_CACHE_KEY`, a secret of 16 characters or more that your machines share. `RATTLE_TYPES_CACHE_TOKEN` is needed to send.
  Any server will do that keeps what is `PUT` and gives it back on `GET`. Only programs of `--with` are shared so.

A program that comes from a server is signed with the key. It is not run if the signature is not right, and it has to give the answers of the tree on your machine
before it is used. The choice comes along too: it is right on your machine, but on another processor another road may be faster.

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
