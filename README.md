# Baby

A language agnostic Rattle Types system

<p align="center">
<img src="src/art/logo.svg" alt="A baby in a green romper sits and shakes a rattle" width="300">
</p>

**One type system for 35 languages.** Say in one comment what a function takes and what it gives back. Baby proves that it holds for every input
of those types, not just the ones you test, and through every function that it calls. What could crash, overflow or give a value outside its
type is stopped before the program runs. Your code, your compiler and your build stay as they are.

A green answer means proved. What Baby cannot read or cannot prove in such a function is an error, never a silent pass, so some code that is
right is stopped too. [What it does not check](#what-it-does-not-check).

```python
# baby: (price: 0 <= self <= 10000, off: 0 <= self <= 100) -> 0 <= self <= 10000
def reduced(price, off):
    return price * (100 - off) // 100
```

That is over a million combinations of price and discount, all proved at once. Write `100 + off` by mistake, and it is stopped.

One comment in the file you already have is all it takes. The same line works in Go, Java, C++, TypeScript, SQL and the rest. A name helps when a
type is used more than once, in the file or, for the whole project, in `rattle.types`:

```
# baby:type Seats = 1 <= self <= 500        in a file, for that file

type Money = 0 <= self <= 1000000             in rattle.types, for all
strict src/money/**
```

The command is `baby`. The project was called rattle-types before, and that command still works.

## How it works

### 1. Your source, with a comment above each function

Arithmetic, an `if`, and a reduce over a list.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="src/art/how-1-source-dark.svg">
  <img src="src/art/how-1-source.svg" alt="Three functions in Python with arithmetic, an if and a reduce over a list, and one comment above each">
</picture>

### 2. The same in your other languages

`map` and `reduce` in Java, a plain loop in C.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="src/art/how-2-same-dark.svg">
  <img src="src/art/how-2-same.svg" alt="The last of the three in Java, with map and reduce, and in C, with a loop">
</picture>

### 3. Each language has its own parser

It gives the syntax tree (AST) of that language. This is `fare`. The parsers are tree-sitter's.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="src/art/how-3-ast-dark.svg">
  <img src="src/art/how-3-ast.svg" alt="The syntax tree of the function with the if, in Python and in C">
</picture>

### 4. All languages share one small tree

The language's own rules are written into it, such as how it divides and how large a number may be. It plays the part that MIR plays in a compiler.
`map`, `filter` and `reduce` become loops here.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="src/art/how-4-tree-dark.svg">
  <img src="src/art/how-4-tree.svg" alt="Python, Java and C become the same small tree, with what each value may be">
</picture>

### 5. One prover for all of them

It answers in seconds, and a mistake is stopped in every language. With `--full`, Rattle's own proof checker has to agree.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="src/art/how-5-proof-dark.svg">
  <img src="src/art/how-5-proof.svg" alt="What is proved of the three functions, and what is said of three mistakes in them">
</picture>

### 6. Your program is built as before

Baby makes no bytecode, and nothing is added at run time. This is what the language's own tools make of the `if`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="src/art/how-6-runs-dark.svg">
  <img src="src/art/how-6-runs.svg" alt="The bytecode or machine code that each language's own tools make of the if">
</picture>

## Languages

The number is how much of the plan is done, of what the language itself has: Scratch has no records or maps, so they do not count there. Each page says what is read and what is not. SQL is PostgreSQL, PL/pgSQL,
[MySQL, MariaDB and SQLite](lang/sql/README.md#mysql-mariadb-and-sqlite).

<!-- languages: written by src/anyport/progress.py -->
1. [JavaScript](lang/javascript/README.md) 89%
2. [Python](lang/python/README.md) 95%
3. [Java](lang/java/README.md) 90%
4. [PHP](lang/php/README.md) 85%
5. [C#](lang/csharp/README.md) 90%
6. [TypeScript](lang/typescript/README.md) 89%
7. [C++](lang/cpp/README.md) 89%
8. [Ruby](lang/ruby/README.md) 85%
9. [C](lang/c/README.md) 87%
10. [Swift](lang/swift/README.md) 80%
11. [Go](lang/go/README.md) 94%
12. [R](lang/r/README.md) 68%
13. [Shell](lang/shell/README.md) 86%
14. [Kotlin](lang/kotlin/README.md) 90%
15. [Scala](lang/scala/README.md) 80%
16. [PowerShell](lang/powershell/README.md) 75%
17. [Dart](lang/dart/README.md) 84%
18. [Objective-C](lang/objc/README.md) 70%
19. [Rust](lang/rust/README.md) 88%
20. [SQL](lang/sql/README.md) 87%
21. [MATLAB](lang/matlab/README.md) 68%
22. [Perl](lang/perl/README.md) 65%
23. [Fortran](lang/fortran/README.md) 82%
24. [Object Pascal](lang/pascal/README.md) 70%
25. [Lua](lang/lua/README.md) 73%
26. [COBOL](lang/cobol/README.md) 72%
27. [Visual Basic](lang/vb/README.md) 65%
28. [Julia](lang/julia/README.md) 78%
29. [Common Lisp](lang/commonlisp/README.md) 68%
30. [Scheme](lang/scheme/README.md) 73%
31. [Clojure](lang/clojure/README.md) 70%
32. [Zig](lang/zig/README.md) 77%
33. [Ada](lang/ada/README.md) 70%
34. [Scratch](lang/scratch/README.md) 100%
35. [Blood](lang/blood/README.md) 68%
36. [Neural networks](lang/neural/README.md) 42%
<!-- end -->

At 60% own types, division, lists, overflow, loops, calls, strict files, merges and the cache work, and every example gives the same answers
as the language's own compiler. What remains is text, decimals and maps in more of them, objects, functions as values, and a place in the language's own build.

## How fast

As a type system Baby adds nothing to the time of your program. As a compiler it knows from the proof how large each number can be, and can write a
loop in a faster way. *Plain Rust* is the file as it is, by `rustc`. The others are what Baby writes from the same file, given to each compiler, and
*Combined* is one program where each function is made by the compiler that was best at it:

<!-- speed -->
```text
┌──────────┬────────────┬───────┬──────┬──────┬───────┬──────────┬────────┐
│ Function │ Plain Rust │ Clang │ GCC  │ Rust │ Blood │ Combined │ Chosen │
├──────────┼────────────┼───────┼──────┼──────┼───────┼──────────┼────────┤
│ mix      │       13.2 │  3.13 │ 4.57 │ 3.09 │  3.10 │     3.13 │ Rust   │
├──────────┼────────────┼───────┼──────┼──────┼───────┼──────────┼────────┤
│ squares  │       11.3 │  1.36 │ 1.05 │ 1.36 │  1.69 │     1.08 │ GCC    │
├──────────┼────────────┼───────┼──────┼──────┼───────┼──────────┼────────┤
│ shared   │       66.0 │  69.1 │ 71.6 │ 63.7 │  70.3 │     69.4 │ Rust   │
├──────────┼────────────┼───────┼──────┼──────┼───────┼──────────┼────────┤
│ primes   │       65.1 │  67.0 │ 58.7 │ 67.8 │  69.6 │     60.9 │ GCC    │
├──────────┼────────────┼───────┼──────┼──────┼───────┼──────────┼────────┤
│ digits   │       22.6 │  15.2 │ 16.6 │ 13.6 │  14.8 │     14.0 │ Rust   │
├──────────┼────────────┼───────┼──────┼──────┼───────┼──────────┼────────┤
│ power    │       13.5 │  14.6 │ 14.3 │ 16.5 │  14.6 │     14.3 │ GCC    │
├──────────┼────────────┼───────┼──────┼──────┼───────┼──────────┼────────┤
│ thirds   │       11.4 │  4.95 │ 3.91 │ 4.41 │  4.63 │     4.31 │ GCC    │
├──────────┼────────────┼───────┼──────┼──────┼───────┼──────────┼────────┤
│ evens    │       3.48 │  1.03 │ 1.30 │ 1.04 │  4.10 │     1.08 │ Clang  │
├──────────┼────────────┼───────┼──────┼──────┼───────┼──────────┼────────┤
│ Mean     │       17.2 │  8.29 │ 8.38 │ 8.11 │  10.1 │     7.77 │        │
└──────────┴────────────┴───────┴──────┴──────┴───────┴──────────┴────────┘
```

Clock cycles for each turn on Apple M1, the median of 30 runs; fewer is better. *Mean* is the geometric mean, where the combined program is **2.2 times as fast as plain Rust**.
<!-- end -->

- **Most of the gain is in the rewriting**, which the proved ranges allow. Which compiler gets it matters less.
- **Combined is the most even.** It wins no single function, but avoids the bad choices, such as Blood at `evens` and Rust at `power`. It is only 4%
  ahead of Baby by Rust alone, which may be noise.
- **`--cores` gives more**: it [splits a loop over the cores](lang/COMPILE.md#split-a-loop-over-the-cores) where the order of the turns cannot matter. Six of
  the eight then took [about a fourth of the time of one core](src/bench/README.md#loops-split-over-the-cores), and
  all eight together are [6.2 times as fast as plain Rust](src/bench/README.md#what-each-step-gives) on one core.
- **Plain Rust wins two**: `power` and `shared` are about a twentieth faster without Baby.

[How it was measured](src/bench/README.md#several-compilers-in-one-program-or-one-alone).

[The same loop in all 35 languages](src/bench/README.md), by the language's own compiler and [built by Baby](lang/COMPILE.md): there Baby's is about three times as fast as
Rust's and C's. Without Baby, 9 of the 35 go on after a division by zero with a value that means nothing.

## What it covers

In a function with a baby line, and in all that it calls:

| Covered | Python | Java | C |
|---|---|---|---|
| division or `%` by 0 | yes | yes | yes |
| reading or writing outside a list or array | yes | yes | yes, with `[int; n]` in the line |
| a value outside its type, also from a caller | yes | yes | yes |
| numbers too large for the language | no upper end | followed as they go round | overflow is a problem |

Everyday forms are read too: short functions (`=>`), methods with `self`, and in most of the languages values put into a text (f-strings,
templates, `$"…"`, `+`), where a division inside is checked like any other.

## What it does not check

| Not checked | What that means |
|---|---|
| whether the result is the one you meant | a price of 40 is a valid `Price`, also when it should have been 50 |
| that a loop ends | what is proved holds if the function comes to an end |
| running out of memory or stack | |
| two threads that change the same thing | |
| `float` and `double` | refused in a covered function; whole numbers in all languages, exact decimals in 9 |
| what a text holds | a text may be passed on, joined and compared, and its length is known in 12 languages, no more |
| most objects | fields and simple methods are read in some languages; inheritance and shared state are not |
| code without a baby line | a call from there is a warning, and an error in a strict file |
| `baby:trust` and `baby:weak` | taken at their word, and listed or warned about in every run |

**Who proves it.** `baby` uses a small prover of its own. With `--full`, Rattle's proof checker AnTT has to accept every proof too. Neither checks
that the code was *read* correctly: the parsers, the reader and the table of each language's rules are trusted. They are tested against the
languages' own compilers, and mistakes have been found there. If you find one, please open an issue.

**How much it can prove.** Little of ordinary code, so far. We gave every function of 16 known open source projects in Java, TypeScript, Go and
Python the baby line that its own types say, and changed nothing else. Of 13,864 functions, 9,857 have types that a line can name, if only as `any`,
and **781 of those (8%) are proved** as they stand, most of them small; that is 6% of all. Baby fits functions that compute: prices, limits, dates, counters. Code that
is mostly objects and calls to libraries is refused, not guessed. [The numbers, and what stops the rest](src/survey/PROVED.md).

## Install

```sh
brew install punnerud/baby-rattle-types/baby-rattle-types   # Mac and Linux
pipx install git+https://github.com/punnerud/baby-rattle-types     # Mac, Linux and Windows
```

Then, in your project:

```sh
baby init       # writes rattle.types, a GitHub workflow, and lets git merge by function
baby            # checks
baby run -- make test     # checks, and only then builds or tests, in any language
```

## Build with Baby, if you want faster code

Baby checks, and your own compiler builds: that is how it is mostly used. As an option, what is proved can also be built by Baby, from any of the 35
languages. The thought is Rattle's: what is proved need not be tested while it runs, and what is known can make the code faster.

```sh
baby call shop.py reduced 1000 20             # 800
baby build shop.py --out shop.so              # a library with a header; or a program, .c, .o
baby build shop.py --with auto --out shop     # each function by the fastest of C, GCC, Rust, Blood and Rattle, tested
```

Nothing is tested again while it runs, except where code that nobody proved calls in, and the ranges make the numbers narrower and some divisions
needless. It takes functions of whole numbers, bools and lists: [how, and what it cannot build](lang/COMPILE.md).

## What you get

- **All or nothing.** A function with a baby line is covered whole, and so is all it calls. Start with one function and go on from there.
- **A way out that everyone can see:** `baby:trust REASON`.
- **A gentle start:** above a baby line, `baby:weak` turns code that the tool cannot read into a warning that says the function is not checked.
  What it can read is checked as ever. A fully covered function cannot call a weak one, and strict files do not allow it.
- **Strict files.** There every function needs a line, and nobody may call it with something unchecked.
- **Fast again and again.** Answers are kept by a fingerprint of the function. Only what changed is checked, also in GitHub Actions.
- **It works alone.** No account and no server. Nothing is sent.

## For a coding agent

Put this in `AGENTS.md` or `CLAUDE.md`:

```
Run `baby` after each change; 0 means proved, 1 means problems, 2 means it could not be answered.
- Above a function: `baby: (name: RANGE, flag: bool, xs: [RANGE]) -> RANGE`, where RANGE is `0 <= self <= 100` or a type in rattle.types.
- The names are those of the parameters. `[RANGE; 1]` is a list with at least one item. A line cannot relate two parameters.
- "not shown: self <= 100. The checker can show 0 <= self <= 109" means that 109 can happen, or that the checker cannot see why not. If the number is wrong for the domain, correct the
  code. If not, narrow a parameter, widen the result, or test the value before it is used. Do not add a test that hides a real mistake.
- A sum over a list has no upper end that is known: give the result as `int`, or cap the sum inside the loop.
- "does not read" names the line. Write it with plain `if`, `switch`, loops and variables: no callbacks, no `map` or `filter`.
- Before you start on a function: `baby claim FILE::FUNCTION --as NAME`. Before a merge: `baby merge-check A B`.
```

`switch`, `match` and `when` are read in 23 languages, and `CASE` in SQL: [what a branch may say](lang/SWITCH.md). `map`, `filter`, `sum` and `reduce` are read in 7: [how](lang/FOLDS.md). Maps are read in 16, written `[text: Money]`: [how](lang/MAPS.md). Exact decimals in 9, written `0.00 <= self <= 1000.00`: [how](lang/DECIMALS.md).

## Many people or agents at once

Git merges lines. This merges functions, and then checks the result:

| Two branches | |
|---|---|
| change two functions, or add one each at the same place | goes through, also where git gives up |
| change the same function | stops |
| one narrows a type, the other calls the function with something that no longer fits | stops, and names the line |

```sh
baby merge-check A B                          # would they collide?
baby merge B                                  # merge, if they do not
baby claim src/shop.py::each --as agent-1     # nobody else takes this function now
baby claims                                   # who works on what, in all worktrees
```

`merge-check` also stops if one of the two is broken by itself, and says so. A claim is for a whole function or file, not for lines in it.
`init` tells git to use `baby` in this clone; where the command is not found, git merges lines as before.

On GitHub the workflow from `init` compares each pull request with the open ones before it. Those that overlap stop, the others go through.

The check reports; it does not by itself lock the merge button. To have GitHub refuse the merge, open **Settings → Branches**, add a
rule for your main branch, turn on **Require status checks to pass before merging** and pick `types`. GitHub offers this for public
repositories, and for private ones on a paid plan.

## The full check, as we recommend it

Every answer above comes from a small prover of its own. With `--full`, [Rattle](https://github.com/punnerud/rattle-mpe)'s proof checker AnTT has to
accept each proof too.

| Where | Command | When |
|---|---|---|
| your machine | `baby` | all the time: seconds |
| Mac with Apple silicon, or x86 Linux | `baby --full` | to see the proofs accepted here |
| GitHub Actions on Linux | `full: true`, written by `baby init` | a check on every pull request |

The first `--full` fetches AnTT (48 MB, pinned by its SHA-256) and its libraries. Both caches stay: an unchanged function is not checked again.

## Translate between languages

```
baby translate shop.py --to go --out shop.go
```

From any language in the list to Python, JavaScript, TypeScript, Java, C, Go or [Scratch blocks](lang/scratch/README.md). It looks for the shortest way to write
it that still is the same function; `--time 60s` lets it look for longer. Names, comments and the `baby:` line follow. Only a proved
function is written, and it is proved again as code of the new language. What cannot be translated safely is named, with the reason.
[What is translated, and how](lang/TRANSLATE.md).

`baby scratch shop.py --out shop.svg` draws the functions of any of these languages as Scratch blocks:

<img src="lang/scratch/blocks.svg" alt="A function drawn as Scratch blocks: it divides by seats and stops at 100" width="460">

## Records, methods, caught errors and neural networks

- [Records and methods](lang/RECORDS.md): `(seat: {price: Money, count: 1 <= self <= 10}) -> int` says it field by field.
- [`try` and `catch`](lang/RECORDS.md#errors-that-are-caught) are read in ten languages.
- [Neural networks](lang/neural/README.md): a proved function written as an exact PyTorch network, and networks proved within a range.

## More

| | |
|---|---|
| [`lang/`](lang/README.md) | one folder per language: examples, and what is particular to it |
| [Benchmarks](src/bench/README.md) | every language by its own compiler and by Baby's: speed, and what a division by zero does |
| [`src/`](src/README.md) | the code, its tests, and what has been measured |
| [`TODO.md`](TODO.md) | what is missing, and what comes next |

A line in full: `baby: (total: int, xs: [Money], off: Percent?) -> Money`. `[ ]` is a list, `?` may be missing, `[Money; n]` has at least `n`
items. A cache that several machines share: `RATTLE_TYPES_CACHE_URL` (off until you set it).

A method names the fields that it reads or sets, and what is put in them has to fit:

```java
class Trip {
    int seats;

    // baby: (this: {seats: 0 <= self <= 500}, n: 1 <= self <= 9)
    void book(int n) {
        if (seats >= n) { seats -= n; }        // without the test: may be below 0
    }
}
```

`x ?? 0`, `x ?: 0` and `x!!` are read for a value that may be missing, in the languages that have them.

A value that is only kept and handed on needs no type of its own: `any` says that nothing is known of it, and nothing may be asked of it but
whether it is there.

```java
// baby: (this: {owner: any}) -> any
Object getOwner() { return owner; }
```

What stands in for something else is looked for in all files that are given. If a subclass has its own `fare()`, it needs the same baby line, or a call
of `fare()` in the class above is refused. The same goes for a `min` of your own, a macro, a getter, a variable that the caller shares, and an
`#include "..."` whose file is missing. So give `baby` the whole project and not one file of it.

A function of another file is found if the code imports or loads that file, in the way of its language. A name alone is not enough.

## Licence

Apache-2.0, see [LICENSE](LICENSE).
