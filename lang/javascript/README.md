# JavaScript

Say in a comment above a function what its numbers may be:

```javascript
// baby: (total: Money, seats: Seats) -> int
function each(total, seats) {
  return Math.trunc(total / seats);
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

No JavaScript tools are needed for the check. In GitHub Actions: `uses: punnerud/baby-rattle-types@main` with `full: true`.

Examples, each with mistakes put there on purpose (`want`): [`fares.js`](examples/fares.js), [`stock.js`](examples/stock.js). How to install, and what a rattle
line can say: [the front page](../../README.md).

## In JavaScript

- Numbers are exact up to 2^53. A result that may be larger is a problem, because the language would round it without a word.
- `/` gives a decimal number, so a whole number is asked for: `Math.floor(a / b)` or `Math.trunc(a / b)`.
- `xs[i]` outside the list gives `undefined` and no error. Here it is a problem.
- Read: `if`, `while`, `for (;;)`, `for (const x of xs)`, `Math.min`, `max`, `abs`, `floor`, `trunc`, and `ceil` of a division by a number. Not read: `for ... in` (its keys are texts), `forEach` and other callbacks: write the loop. `map`, `filter` and `reduce` with a start: [how](../FOLDS.md).
- A caller without a baby line can still give `1.5` or a text as an `int`: use `strict` for the files that matter.

## In a Node.js project

Node runs JavaScript and TypeScript, so its code is covered as it is: `.js`, `.mjs`, `.cjs` and `.ts`. Let `npm` check first, in `package.json`:

```json
"scripts": {
  "types": "baby src",
  "pretest": "npm run types",
  "test": "node --test"
}
```

`npm test` then stops before the tests if something is not proved. What comes from `req.body`, a file or `process.env` is no number that is known: test it
before a function with a baby line gets it.

A parameter that may be missing is tested with `x == null`, which holds for `null` and `undefined`. `x === null` is refused there, and so is a
function that promises `int?` and ends without `return null`.

<!-- bench -->
**[Benchmarks](../../src/bench/README.md)**: a turn of the same small loop takes 4.1 ns with the language's own compiler, about the same as Rust. The same file [built by Baby](../COMPILE.md) takes 1.1 ns.
<!-- end bench -->
