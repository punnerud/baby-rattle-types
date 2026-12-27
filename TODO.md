# To do

All languages share one tree and one prover, so what is done there counts for every language at once. That comes first.

## The shared prover

- [ ] Measure how much real code with baby lines passes, per language, and publish the number whatever it is
- [ ] Products and quotients of two variables, such as the average of a list
- [ ] Say why a proof failed with an example that breaks it, wherever there is one
- [ ] Conditions between two parameters, such as `low <= high`
- [ ] More loop facts, so that fewer loops need a test inside
- [ ] Show that a loop ends, where a counter says so

## The shared reader

- [ ] `float` and `double`: ranges, with what rounding may add
- [ ] What a text holds: its length, and texts that are numbers
- [ ] Objects: more than fields and simple methods
- [ ] Writing to maps, and loops over them
- [ ] `map`, `filter` and `reduce` in Swift, Scala, Rust and more
- [ ] `finally`, and `else` after `try`
- [ ] Records in the Lisps and Visual Basic, and maps in Clojure
- [ ] Translation to the Lisps, Visual Basic and Fortran

## Trust

- [ ] Compare more of each language's rules with its own compiler, with random programs
- [ ] Let AnTT check more than the proofs: the step from the shared tree to what is proved
- [ ] Two threads: refuse what is shared and changed, where the language shows it

## Not planned

- Whether the result is the one you meant. A narrower type or a test says more of it.
- Running out of memory.
