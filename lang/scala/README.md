# Scala

Say in a comment above a function what its numbers may be:

```scala
// baby: (total: Money, seats: Seats) -> int
def each(total: Int, seats: Int): Int = total / seats
```

`Seats` is `1 <= self <= 500`, from the file [`rattle.types`](../rattle.types) that all languages share. So this never divides by zero, and
neither does anything it calls. A caller that may give `0` is told so before the program runs.

## Install and run

```sh
brew install punnerud/baby-rattle-types/baby-rattle-types             # macOS and Linux
pipx install git+https://github.com/punnerud/baby-rattle-types   # or this: Linux, macOS, Windows

baby                  # check everything below this folder
baby init             # set up this repository: rattle.types, merge check, GitHub workflow
baby --full           # Rattle's proof checker judges too (Apple silicon and x86 Linux)
```

No Scala tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`Fares.scala`](examples/Fares.scala), [`Stock.scala`](examples/Stock.scala). How to install, and what a rattle
line can say: [the front page](../../README.md).

## In Scala

- `int` has 32 bits and goes round when it is full. The check follows it round, so a value that may go round does not meet a type by luck.
- `xs(i)` is read as an item where `xs` is a list in the baby line.
- The last expression is the result, `for (x <- xs)` and `0 until n` are read. `match` is read for numbers, texts, true and false; one that can miss is an error.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 4.3 ns with the language's own compiler, about the same as Rust. The same file [built by Baby](../COMPILE.md) takes 1.1 ns.
<!-- end bench -->
