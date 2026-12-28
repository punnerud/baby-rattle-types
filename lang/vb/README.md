# Visual Basic

Say in a comment above a function what its numbers may be:

```vb
' baby: (total: Money, seats: Seats) -> int
Public Function PerSeat(total As Integer, seats As Integer) As Integer
    Return total \ seats
End Function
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

No Visual Basic tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`Fares.vb`](examples/Fares.vb), [`Stock.vb`](examples/Stock.vb). What a baby line can say: [the front page](../../README.md).

## In Visual Basic

- This is the Visual Basic on .NET (`.vb`). VBA and VB6 are not read.
- An `Integer` that grows too large stops the program, so that is an error here. `RemoveIntegerChecks` in the project turns that off: do not use it.
- `/` gives a `Double`, also of two whole numbers, and is refused: write `\`. `\` and `Mod` round towards 0.
- `And` and `Or` ask both sides: `b <> 0 And a \ b > 1` still divides by 0. They are refused: write `AndAlso` and `OrElse`.
- `For i = 0 To n` counts one past `n`, so `n + 1` has to fit in an `Integer` too.
- Read: `Integer`, `Long`, `Short`, `Boolean`, `String` with `&`, arrays, `If`, `Select Case`, `For`, `For Each`, `While`, `Do`, `Exit`, `Continue`, `Math.Min`, `Math.Max` and `Math.Abs`.
- Not read yet: `Structure`, `Dictionary`, `Decimal`, `Try`, LINQ, `ByRef`.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 3.9 ns with the language's own compiler, about the same as Rust. The same file [built by Baby](../COMPILE.md) takes 1.2 ns.
<!-- end bench -->
