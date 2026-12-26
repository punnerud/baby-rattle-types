# map, filter, sum and reduce

They are read as the loops that they stand for, so all that holds for a loop holds for them.

| Language | Read |
|---|---|
| Python | `sum(f(x) for x in xs if x > 0)`, `sum(map(f, xs))`, `reduce(lambda a, x: a + x, xs, 0)` |
| JavaScript, TypeScript | `xs.filter(x => x > 0).map(f).reduce((a, x) => a + x, 0)` |
| Java | `Arrays.stream(xs).filter(x -> x > 0).map(x -> f(x)).sum()`, `.reduce(0, (a, x) -> a + x)` |
| C# | `xs.Where(x => x > 0).Select(x => F(x)).Sum()`, `.Aggregate(0, (a, x) => a + x)` |
| Kotlin | `xs.filter { it > 0 }.map { f(it) }.sum()`, `.fold(0) { a, x -> a + x }` |
| Ruby | `xs.select { \|x\| x > 0 }.map { \|x\| f(x) }.sum`, `.reduce(0) { \|a, x\| a + x }` |

- A lambda is one expression. What it calls has a baby line of its own.
- A `reduce` says where it starts: without that it fails on an empty list.
- The names in a lambda are not names of the function around it.
- A sum gets an end when the list has one: `[Price; n]` with `n: 0 <= self <= 100`, or `if len(xs) > 100: return 0` before it.
- `Sum()` in C# stops the program when it overflows, so it has to be shown to fit.

`tickets` in each language's `examples` shows them. `src/anyport/real.py` compares what the checker reads with what the language's own compiler or
interpreter answers, for `map`, `filter`, sums and reduces in all seven. `baby translate` does not translate them yet.
