# Objective-C

Say in a comment above a function what its numbers may be:

```objectivec
// baby: (total: Money, seats: Seats) -> int
int each(int total, int seats) {
  return total / seats;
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
```

No Objective-C tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`fares.m`](examples/fares.m), [`stock.m`](examples/stock.m). How to install, and what a rattle
line can say: [the front page](../../README.md).

## In Objective-C

- The C part of the language is read; messages in `[ ]` are not yet, except in functions marked `baby:trust`.
- A pointer has no length, so the line says it: `xs: [Money; n]` means that `xs` has at least `n` items.
- `.m` is MATLAB's ending too. A file with `#import`, `@interface` or `//` counts as Objective-C.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 4.1 ns with the language's own compiler, about the same as Rust. The same file [built by Baby](../COMPILE.md) takes 1.2 ns.
<!-- end bench -->
