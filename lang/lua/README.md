# Lua

Say in a comment above a function what its numbers may be:

```lua
-- baby: (total: Money, seats: Seats) -> int
function M.each(total, seats)
  return total // seats
end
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

No Lua tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`fares.lua`](examples/fares.lua), [`stock.lua`](examples/stock.lua). How to install, and what a rattle
line can say: [the front page](../../README.md).

## In Lua

- `int` has 64 bits and goes round when it is full. The check follows it round, so a value that may go round does not meet a type by luck.
- `//` and `%` round down. Lists start at 1, and `#xs` is the length.
- `ipairs(xs)` and `for i = 1, #xs` are read. `xs[i]` outside the list gives `nil`; here it is a problem.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 19.1 ns with the language's own compiler, 5.1 times Rust. The same file [built by Baby](../COMPILE.md) takes 1.2 ns.
<!-- end bench -->
