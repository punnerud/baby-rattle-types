# Scheme

Say in a comment above a function what its numbers may be:

```scheme
; baby: (total: Money, seats: Seats) -> int
(define (per-seat total seats)
  (quotient total seats))
```

`Seats` is `1 <= self <= 500`, from the file [`rattle.types`](../rattle.types) that all languages share. So this never divides by zero, and
neither does anything it calls. A caller that may give `0` is told so before the program runs.

## Install and run

```sh
brew install punnerud/baby-rattle-types/baby-rattle-types        # macOS and Linux
pipx install git+https://github.com/punnerud/baby-rattle-types   # or this: Linux, macOS, Windows

baby                  # check everything below this folder
baby init             # set up this repository: rattle.types, merge check, GitHub workflow
baby --full           # Rattle's proof checker judges too (Apple silicon and x86 Linux)
```

No Scheme tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`fares.scm`](examples/fares.scm), [`stock.scm`](examples/stock.scm). What a baby line can say: [the front page](../../README.md).

## In Scheme

- A `-` in a name is `_` in the line: `per-seat` is `per_seat` there.
- Whole numbers have no end, so nothing overflows. `(/ a b)` is a fraction and is refused: write `quotient` or `floor`.
- `quotient` and `remainder` round towards 0, `modulo` and `floor-quotient` down.
- A named `let` that calls itself last is a loop, and so is `do`. One that calls itself inside a calculation is refused.
- Read: `define`, `let`, `let*`, `letrec`, `set!`, `if`, `when`, `unless`, `cond`, `case`, `do`, `for-each`, `map`, `filter`, `fold` and `apply +`.
- A list and a vector are two things, also through a call.
- 0 is true here, so a number as a condition is refused: write the comparison.
- A file with `define-syntax`, or one that gives a word of the language another meaning, is not read.
- `.rkt` files are read where they keep to these words. Tested against Guile.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 17.4 ns with the language's own compiler, 4.7 times Rust. The same file [built by Baby](../COMPILE.md) takes 1.2 ns.
<!-- end bench -->
