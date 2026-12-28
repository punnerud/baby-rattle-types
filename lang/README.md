# Languages

One folder for each of the [languages](../README.md#languages): what is particular to it, and two example files. The examples are the same
in every language, so you can compare.

| | |
|---|---|
| [`rattle.types`](rattle.types) | the types that all the examples use |
| `*/examples/fares.*` | division, percent, hours of the day, calls |
| `*/examples/stock.*` | lists, loops, sums |

A line marked `want` is a mistake put there on purpose. The tests demand that each of them is found, and that nothing else is.

## What is taken for granted

- No list has more than 2^31 - 1 items.
- Code without a baby line may call a function that has one with anything. That is a warning, and an error in a `strict` file.
- The parsers are [tree-sitter](https://tree-sitter.github.io)'s. Where a parser groups `a - b - c` in another way than the language does, the check goes by the language's own rules.
- Without `--antt` the answers come from baby' own prover. With it, [AnTT](https://github.com/punnerud/rattle) has to accept every proof.

## A new language

One entry in [`src/anyport/profiles.py`](../src/anyport/profiles.py) says how it divides, counts, overflows and loops. A language that tree-sitter does not read gets a reader of its own, as the
Lisps, Visual Basic, Scratch and Blood have ([`own.py`](../src/anyport/own.py) says what it has to give). `src/anyport/real.py` then runs its
examples with the language's own compiler, and the answers have to be the same.

## Variables

- The type in a declaration counts. `double x`, `unsigned char x` or a field `double price` is no whole number, and a function that uses one as such is refused.
- A variable of the same name inside a block is another variable. That is refused too: give it a name of its own.
- So are variables that others may change: globals, `static` in C, `our` in Perl, and what is not declared where the language wants it declared.
- The type of a record has to stand in one of the files that are checked.
