# Blood

Say in a comment above a function what its numbers may be:

```rust
// baby: (total: Money, seats: Seats) -> int
pub fn each(total: i64, seats: i64) -> i64 {
    total / seats
}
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
baby build FILE       # the proved functions as machine code of Baby's own
```

No Blood tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`fares.blood`](examples/fares.blood), [`stock.blood`](examples/stock.blood),
[`text.blood`](examples/text.blood). How to install, and what a baby line can say: [the front page](../../README.md).

## In Blood

- Blood stops the program when a number does not fit, on a division by zero and on a place outside a list. Here each of these is a problem that
  is shown before it runs.
- A conversion does not stop: `300.to_u8()` is 44. That is a problem here too, so say in the line how large the number may be.
- `if`, `match`, blocks and `loop (i = 0, sum = 0) { ... continue(i + 1, sum + x) }` are read as the values that they are, and `let x = x + 1`
  as a new variable.
- A bare name is a function of the same `namespace`; one of another is written `shop.fare(...)`.
- Not read: structs, enums and `Option`, methods, `fails` and `needs`, closures, generics, `& | ^`, `@overflow(wrap)`. `requires` and `ensures`
  are refused, as they stop the program where they do not hold: the baby line says the same and is proved.
- The answers are compared with those of Blood 0.0.23, the version that this was written against. The language is young and changes often.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 4.1 ns with the language's own compiler, about the same as Rust. The same file [built by Baby](../COMPILE.md) takes 1.2 ns.
<!-- end bench -->
