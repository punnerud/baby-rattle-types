# Clojure

Say in a comment above a function what its numbers may be:

```clojure
; baby: (total: Money, seats: Seats) -> int
(defn per-seat [total seats]
  (quot total seats))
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

No Clojure tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`fares.clj`](examples/fares.clj), [`stock.clj`](examples/stock.clj). What a baby line can say: [the front page](../../README.md).

## In Clojure

- A `-` in a name is `_` in the line: `per-seat` is `per_seat` there.
- A whole number has 64 bits, and one that grows too large stops the program. That is an error here. `(- a b)` adds `-b`, so it stops for the least `b` too.
- `(/ a b)` is a ratio and is refused: write `quot`. `quot` and `rem` round towards 0, `mod` down.
- `loop` with `recur`, and `recur` to the function itself, are loops. `->` and `->>` are read.
- Read: `defn`, `let`, `if`, `when`, `cond`, `case`, `doseq`, `dotimes`, `map`, `filter`, `reduce`, `(fn [x] ...)` and `#(...)`.
- `case` without a last value stops the program when nothing fits, so that has to be shown not to happen.
- A file with a `defmacro`, with `unchecked-math`, or one that gives a word such as `mod` another meaning, is not read.
- Not read yet: maps such as `{:price 3}`, atoms, `try`, several arities.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 20.2 ns with the language's own compiler, 5.4 times Rust. The same file [built by Baby](../COMPILE.md) takes 1.1 ns.
<!-- end bench -->
