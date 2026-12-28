# Ada

Say in a comment above a function what its numbers may be:

```ada
-- baby: (total: Money, seats: Seats) -> int
function Each (Total, Seats : Integer) return Integer is
begin
   return Total / Seats;
end Each;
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

No Ada tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`fares.adb`](examples/fares.adb), [`stock.adb`](examples/stock.adb). How to install, and what a rattle
line can say: [the front page](../../README.md).

## In Ada

- `int` has 32 bits. A result that may not fit is a problem: Ada would raise `Constraint_Error`.
- `/` and `rem` cut towards 0, `mod` rounds down.
- A list is an array type of the same file, `array (Positive range <>) of Integer`. **It is taken to start at 1**; slices, which may start elsewhere, are refused.
- Conditions are written with `and then` and `or else`: the plain `and` and `or` ask both sides.
- Ada's own subtypes such as `Positive` are not read yet. Say it in the baby line.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 3.5 ns with the language's own compiler, about the same as Rust. The same file [built by Baby](../COMPILE.md) takes 1.2 ns.
<!-- end bench -->
