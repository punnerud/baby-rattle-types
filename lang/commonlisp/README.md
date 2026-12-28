# Common Lisp

Say in a comment above a function what its numbers may be:

```lisp
; baby: (total: Money, seats: Seats) -> int
(defun per-seat (total seats)
  (floor total seats))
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

No Lisp tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`fares.lisp`](examples/fares.lisp), [`stock.lisp`](examples/stock.lisp). What a baby line can say: [the front page](../../README.md).

## In Common Lisp

- A `-` in a name is `_` in the line: `per-seat` is `per_seat` there.
- Whole numbers have no end, so nothing overflows. `(/ a b)` is a fraction and is refused: write `floor`, `truncate` or `ceiling`.
- `floor` and `mod` round down, `truncate` and `rem` towards 0, each as the language does.
- Read: `defun`, `let`, `let*`, `setf`, `incf`, `if`, `when`, `unless`, `cond`, `case`, `dotimes`, `dolist`, `loop` with `for`, `while`, `sum`, `count`, `maximize`, and `reduce`.
- A list and a vector are two things. `aref` on what another line reads with `dolist` is an error, also through a call.
- A number is always true here, 0 too, so a number as a condition is refused: write the comparison.
- A file with a `defmacro`, or one that gives a word such as `floor` another meaning, is not read: a macro may change any line.
- Not read yet: `defstruct`, hash tables, `format`, `handler-case`, optional and keyword parameters.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 20.9 ns with the language's own compiler, 5.6 times Rust. The same file [built by Baby](../COMPILE.md) takes 1.1 ns.
<!-- end bench -->
