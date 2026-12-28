# To do

All languages share one tree and one prover, so what is done there counts for every language at once. That comes first.

## The shared prover

- [x] Measure how much real code with baby lines passes, and publish the number whatever it is: [8% of those that can have a line, 6% of all](src/survey/PROVED.md) in four languages
- [ ] The same for the other languages, and with lines written by a person
- [ ] Products and quotients of two variables, such as the average of a list
- [ ] Say why a proof failed with an example that breaks it, wherever there is one
- [ ] Conditions between two parameters, such as `low <= high`
- [ ] More loop facts, so that fewer loops need a test inside
- [ ] Show that a loop ends, where a counter says so

## The shared reader

- [ ] `float` and `double`: ranges, with what rounding may add
- [x] The length of a text, and its characters in Java, C# and Go
- [ ] Texts that are numbers, and parts of a text
- [x] Fields that are named without `this`, and fields that a method sets
- [ ] Lists, maps and objects as fields: what stops most functions in the measurement
- [x] Calls of methods that read fields, from one that names the same fields
- [ ] Calls of methods that set fields, from one that reads them
- [x] A word for a value that is only kept and handed on: `any`
- [ ] Overloads that differ only in their types
- [ ] Objects: more than fields and simple methods
- [ ] Writing to maps, and loops over them
- [ ] `map`, `filter` and `reduce` in Swift, Scala, Rust and more
- [ ] `finally`, and `else` after `try`
- [ ] Records in the Lisps, Visual Basic and Blood, and maps in Clojure
- [ ] `Option`, `fails` and `catch` in Blood
- [ ] Translation to the Lisps, Visual Basic and Fortran

## The compiler

- [x] [Build what is proved](lang/COMPILE.md) as machine code, from all languages
- [x] [Choose the compiler by itself](lang/COMPILE.md#let-baby-find-the-fastest-road): C, Rust, Blood and Rattle are tested and timed, and the fastest is kept
- [x] [Build once for all languages](lang/COMPILE.md#built-once-for-all-languages): the same function in Python and in Ruby is one program in the cache
- [ ] Build for another system (from a Mac for Linux), with the answers tested there
- [x] [Choose for each function](lang/COMPILE.md#let-baby-find-the-fastest-road): how it is written and who compiles it, with C, GCC, Rust and Blood in one program
- [x] [Functions of several languages in one program](lang/COMPILE.md#several-languages-in-one-program)
- [x] [Programs shared between machines](lang/COMPILE.md#shared-between-machines), signed
- [x] A loop that is split over several cores, where the order of its turns cannot matter: `--cores`
- [x] Split loops that store into a list, each turn at its own place
- [x] Tables for functions with few arguments
- [ ] Split loops on Windows, and tables in Blood
- [ ] Texts, exact decimals and records
- [ ] Lists that are made inside a function
- [ ] Prove, and not only test, that the C does what the tree says

## Trust

- [x] Look for programs that are called safe and are not. Five searches found 492; all are refused now, and [kept as tests](src/cli/holes.json)
- [ ] Do that search again after each larger change, and by people who did not write baby
- [ ] A library's own class may have a method that suits a call better than the one that baby sees: only the project's classes are known
- [x] Imports: a function of another file is meant only by code that loads it. MATLAB and Swift see their folder or module, Visual Basic, COBOL and SQL the whole project
- [ ] Compare more of each language's rules with its own compiler, with random programs
- [ ] Let AnTT check more than the proofs: the step from the shared tree to what is proved
- [ ] Two threads: refuse what is shared and changed, where the language shows it

## Not planned

- Whether the result is the one you meant. A narrower type or a test says more of it.
- Running out of memory.
