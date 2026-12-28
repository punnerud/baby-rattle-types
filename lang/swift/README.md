# Swift

Say in a comment above a function what its numbers may be:

```swift
// baby: (total: Money, seats: Seats) -> int
func perSeat(_ total: Int, _ seats: Int) -> Int {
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
```

No Swift tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`fares.swift`](examples/fares.swift), [`stock.swift`](examples/stock.swift). How to install, and what a rattle
line can say: [the front page](../../README.md).

## In Swift

- `int` has 64 bits. A result that may not fit is a problem: Swift would stop the program.
- `/` and `%` cut towards 0.
- `guard`, `for x in xs`, `0..<n` and `if let` free code with whole numbers are read.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 3.6 ns with the language's own compiler, about the same as Rust. The same file [built by Baby](../COMPILE.md) takes 1.3 ns.
<!-- end bench -->
