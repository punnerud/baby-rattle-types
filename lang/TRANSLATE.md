# Translate between languages

```
baby translate shop.py --to go --out shop.go
```

The functions of a file are written in Python, JavaScript, TypeScript, Java, C, Go or [Scratch](scratch/README.md), from a file in any language below, COBOL
and SQL too. A list that SQL counts from 1 is counted from 0 where it arrives. Names and comments follow,
and so does the `baby:` line. An `int` without bounds is the new language's `int`; a range that does not fit in it is refused. **Only what is safe to translate is written:**

- the function must be proved: no division by 0, no index outside a list, no number that leaves its range;
- how a quotient and a rest round is written out where the two languages differ (`-7 // 2` is -4 in Python, `-7 / 2` is -3 in Go);
- what is written is checked again as code of the new language, and is left out if it is not proved there too.

## The cleanest way to write it

There is often more than one right way to write a function. The tool looks for the cheapest one, as a route optimizer looks for a route:

| | |
|---|---|
| the cost | fewest imports, then functions, lines and characters. `--cost lines,characters` changes what counts first |
| the moves | `if`/`else` as one value, `min` and `max` for an `if`, a loop over items for one over places, `for` for `while`, no `else` after `return`, and more |
| what must hold | the result is read back and has the same tree as before, and it is proved as code of the new language |
| the search | always the best move, until none helps; then a few at random, and down again |

```
baby translate shop.py --to go --rounds 200      # look for longer: more rounds (8 is usual)
baby translate shop.py --to go --time 60s        # or as many as there is time for
```

The same file and the same `--rounds` give the same result. A short function has few ways to be written, so a long search seldom finds more there.
`baby translate old.py --to python` tidies code in the language that it has. A way that reads back as something else is never used; the tests put
wrong moves into the search and see that each is turned down.

What a language lacks (`min` in C, division
that rounds down in Go) becomes a small function of its own above the others, with a baby line, and is proved like them.

A function that cannot be translated is named, with its line and the reason, and the command ends with 1. Today that is whole numbers,
true and false, lists of them, `if`, loops and calls within one file. Text, records, objects, maps, errors that are thrown and lists
that grow are not translated, and neither is a class, a `package` or an `import`: the result is the functions, not the program.

[src/cli/tests_translate.py](../src/cli/tests_translate.py) translates random functions, and translates them back, and compares the
answers with each language's own compiler.
