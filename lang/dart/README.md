# Dart

Say in a comment above a function what its numbers may be:

```dart
// baby: (total: Money, seats: Seats) -> int
int each(int total, int seats) {
  return total ~/ seats;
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

No Dart tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`fares.dart`](examples/fares.dart), [`stock.dart`](examples/stock.dart). How to install, and what a rattle
line can say: [the front page](../../README.md).

## In Dart

- `int` has 64 bits and goes round when it is full. The check follows it round, so a value that may go round does not meet a type by luck. On the web Dart's numbers are JavaScript's, and that is not checked.
- `~/` cuts towards 0, and `%` is never negative.
- `xs[i]`, `xs.length`, `xs.add(x)` and both kinds of `for` are read.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 5.6 ns with the language's own compiler, 1.5 times Rust. The same file [built by Baby](../COMPILE.md) takes 1.1 ns.
<!-- end bench -->
