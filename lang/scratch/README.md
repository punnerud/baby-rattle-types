# Scratch

<img src="blocks.svg" alt="A block called fill, with a baby line as its comment, that divides by seats and stops at 100" width="460">

A comment on a block of your own says what its inputs may be. `Seats` is `1 <= self <= 500`, so this never divides by zero, and neither does any
block that it uses.

Git cannot compare or merge an `.sb3` file. So the blocks are checked as text, in the way the Scratch community writes them:

```
// baby: (sold: Count, seats: Seats) -> Percent
define fill (sold) (seats)
set [fill v] to ([floor v] of (((sold) * (100)) / (seats)))
if <(fill) > (100)> then
  set [fill v] to (100)
end
```

## Install and run

```sh
brew install punnerud/baby-rattle-types/baby-rattle-types        # macOS and Linux
pipx install git+https://github.com/punnerud/baby-rattle-types   # or this: Linux, macOS, Windows

baby scratch game.sb3 --out game.scratch     # the scripts of a project, as text
baby                                         # check everything below this folder
baby scratch game.scratch --out new.sb3      # a new project, to open in Scratch
baby scratch game.scratch --out game.svg     # the blocks, drawn
```

In Scratch itself, right-click the `define` block and add the comment there.

## See any language as blocks

```sh
baby scratch shop.py --out shop.svg          # or .go, .java, .cbl ...
```

The functions with a baby line are translated, proved again as Scratch, and drawn.

Examples, each with mistakes put there on purpose (`want`): [`fares.scratch`](examples/fares.scratch), [`stock.scratch`](examples/stock.scratch).

## In Scratch

- A block of your own gives nothing back, so its result is the variable that has the block's name. `(fill)` above is that.
- Tick **Run without screen refresh**. Without it, other scripts run in the middle of the block, and nothing would hold.
- All blocks share their variables. A block that uses `n`, and calls another that sets `n`, is an error. So is a block that calls itself.
- `/` gives decimals: use `floor` of it. `mod` rounds down. Whole numbers are exact up to 2^53, and what may pass that is an error.
- Lists start at 1. Name them in the line: `(prices: [Money], i: int) -> int` for `define at (i)`.
- Scratch never stops at a mistake: a division by zero gives `Infinity`, and an item that is not there gives nothing. Here both are errors.
- Not read in a block with a baby line: changing a list, waiting, asking, moving, messages.
- The text holds the scripts, not costumes and sounds, so `new.sb3` is a new project with the blocks in it.

Scratch has no records, maps, objects, files or caught errors, so they are left out of its percentage on the front page.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 1,341 ns with the language's own compiler, 361 times Rust. The same file [built by Baby](../COMPILE.md) takes 1.1 ns.
<!-- end bench -->
