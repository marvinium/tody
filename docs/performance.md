# Performance

How the compiler makes programs fast, and the tools for finding out where a program spends its time.

## Generic functions are compiled once per type

A function without type annotations is generic: `fn count(xs, x)` works on lists of anything that
supports `==`. Compiled once, its `==` would have to look at the values at run time to pick an
integer, string, float or structural comparison. The same holds for `<`, arithmetic, `show`, reading
a field of a record whose fields are not fixed (`p.x` where `p` is any record with an `x`) and
copying one (`{ ..st, hits: 1 }`).

So the compiler also builds a copy of such a function for each concrete type it is called with.
In the copy for `[Int]` the comparison is integer `=`, in the copy for `[String]` it is
`string=?`, a field read is an indexed load and a record copy calls the record's constructor.
Copies are made transitively: a copy that calls another generic function with now-known types calls
that function's copy for those types.

- Only functions that dispatch on a type somewhere in their body, directly or through the generic
  functions they call, are copied. `list.map`, which only passes values through, is not.
- A call whose types are not known at compile time (inside another generic function that is not
  itself copied) uses the generic original, which is always kept.
- A function gets at most 24 copies. Polymorphic recursion (a function calling itself at a larger
  type) stops there and the deepest copy calls the generic original.
- `==` on a variant type whose constructors all have no fields (an enum) compares identities.

The copies are not visible in the language: they are an implementation detail of `tody build`
and `tody run`. `tody emit FILE` shows them as `module:name$N`.

## Calls through modules are specialized too

`list.contains(xs, x)` and `io.println(v)` are specialized exactly like the method form
`xs.contains(x)`: the copy is chosen from the types at the call, whatever spelling the call uses.

## Options and Results are not boxed

`Some(x)` is `x` itself unless `x` is `None` or another boxed `Some` (`Some(None)`,
`Some(Some(None))`); `Ok(x)` is `x` unless `x` is an `Err` or a boxed `Ok`. `None` is one shared
object and `Err(e)` is always a box. A value has one representation, so `==` and hashing are
unchanged. Showing such a value needs its type: every `show` site (`io.println`, `string.show`,
interpolations, `main`'s `Err`) whose type can contain an Option or a Result passes a descriptor of that
type to the runtime, and the type definitions register descriptors for their fields. A generic
function past its copy limit (or under polymorphic recursion) takes one descriptor parameter per type
variable and passes them on to the generic functions it calls.

## Functions passed to loops are inlined

When a call passes a lambda (or a top-level function) to a recursive function in a parameter that
the recursion passes along unchanged, the call site gets its own copy of that function with the
parameter removed, so Chez inlines the lambda into the loop. `list.map`, `array.map`,
`array.fold` and `array.generate` are runtime macros with the same effect. Function bodies larger
than 160 core nodes, or that can panic with a source location, are not copied.

## Tuple accumulators become separate parameters

A recursive function (top-level or local) whose own calls pass a tuple literal in some parameter
takes the tuple's elements as separate parameters instead, so a loop such as
`xs.fold((0, 0.0), fn(acc, x) { ... })` or `velocity(..., (vx, vy, vz))` allocates no tuple per
iteration. The original function stays as a wrapper for other callers. Small local lambdas called
in such a loop are inlined first so that the tuple they return is visible.

## Arrays are written in place when nobody else can see them

`a.set(i, x)` on a persistent `Array` copies the path to the slot. Where the compiler can prove
that the old array is never seen again, it writes in place instead (`src/owned.tody`).

Ownership is tracked per access path: a variable (`a`), a field of one (`p.piles`), or a part of a
returned tuple (`(flag, board)` hands the caller `board.free_rows`).

- A value is *fresh* in some paths. A whole array is fresh when it comes from `array.generate`,
  `from_list`, `map`, `slice`, `append`, `filter`, `set` or `push`. A record built with `{ ... }`
  or a tuple is fresh in every field whose value is fresh, and `{ ..r, f: v }` keeps the fresh
  fields of `r` that it does not replace. A function call is fresh in the paths that every return
  of that function (or of the `$own` copy being called) is fresh in.
- An owned path may be handed over at most once on each path through the code, after any number of
  reads. Handing over is passing it to `set` or `push`, to a parameter that may be owned, to a
  constructor, as the initial value of `array.fold`, or returning it. Returning or storing the
  record that holds it hands it over too; reading a sibling field does not. Binding it to another
  name moves it when only one of the two names is used afterwards. Capturing it in a lambda, or
  passing it anywhere else, keeps the copying write.
- A function whose parameter (or a field of a record parameter) is used that way gets a copy, named
  `f$own<mask>`, for callers that hand it an owned value; inside it, `set` and `push` on those paths
  are `array.set_owned` / `array.push_owned`. The mask has one bit per parameter, then one per
  parameter field. Fields are only tracked if some code writes them in place, and only for
  parameters that read them, pass the record on, or return it.
- The join points that pattern matching compiles into (`%`-named thunks only ever called, from
  fallthrough and from or-patterns) are analysed as if inlined at each call, so a `case` does not
  hide its uses.
- A local loop that inlining creates (a `%hof` lambda only ever called, once from outside and
  otherwise by itself) gets parameter classes of its own; a parameter is owned when every call
  hands it an owned value.
- A `case` that takes apart an owned tuple hands each component's ownership to the name bound to
  it, unless the tuple is used again. A tuple or record built from the same array twice, such as
  `(a, a)`, owns neither component.
- An `array.fold` callback that only reads an array it captures counts as a read of that array,
  and `let a = p` is analysed as `p` where that is scope safe.
- Every function gets a summary of which paths of its result are fresh, including functions that
  touch no array: one that never returns does not spoil its callers' summaries, and `f(x).1` is
  fresh when that component of `f`'s result is.
- An `array.fold` whose initial value is owned and whose function uses the accumulator once and
  returns it fresh gets its own copy of that function, written in place.
- Functions that touch no array, directly or through what they call, are skipped. The others are
  processed callees first, and the analysis repeats until every function's fresh paths stop
  changing (at most 10 rounds).
- An array is flat until it forks: a count and one store, a plain vector, or an `flvector` /
  `bytevector` when every element is a `Float` / `Bool` and there are more than 32. A copying
  `set` or `push` on a flat array of at most 32 elements copies it; on a larger one it builds a
  persistent trie once and keeps it, so later copies from the same value cost O(log n). An owned
  write drops the kept trie the first two times; after that it writes both, so forks still never
  see it. `array.set_owned` / `push_owned` expand inline at each call site, with one out-of-line
  procedure for every case but an in-range store into a flat array.
- Within a trie, each array being edited has a token and every node is tagged with the token of
  the array that created it, as Clojure's transients do. An owned write changes nodes that carry its
  token and copies the rest once; a copying write that lets another array share nodes kills the
  token first.
- Copies that differ from the original function only in the names they call (they own a field the
  function never writes) are dropped, and their callers call the original.

A wrong decision here would not just be slower: another holder of the array would see it change.
So `TODY_ARRAY_OWNED=0` turns the pass off, and the full `./tody test` run includes
`scripts/owned_fuzz.py`, which generates programs that share arrays through aliases, lists, records,
record updates, tuples, closures and helper functions, builds each with the pass on and off, and
fails on any difference in output. On a sieve of 20 million flags (45 million writes) the pass took
the run from 7.7 s to 1.1 s; the same sieve over a mutable `Bytes` buffer takes 85 ms. On AWFY,
threading arrays through records and tuples took Bounce from 319 to 105 ms per iteration, Permute
from 220 to 100, Queens from 128 to 71, Towers from 108 to 74 and DeltaBlue from 200 to 97.

### Seeing the decisions: `tody owned`

`tody owned FILE` lists every `set` and `push` on an array in FILE and the local modules it
imports, one line per source position, with the copies of the function it appears in:

```
sieve.tody:5:48: set copies in mark: `flags` is a parameter, and this copy of the function is for callers that keep their array (in place in mark$own1)
deltablue.tody:97:75: push copies in add_variable_constraint: `variable.constraints` is a field, and its record is not owned here or is used again
```

A write that copies in the plain function but is in place in an `$own` copy is the normal case:
the plain copy serves callers that keep using their array. The lines worth reading are the ones
with no in-place copy. The reason says what the receiver is: a parameter no caller hands over, a
local that is used again after the write (or passed somewhere that may keep it), a local bound to
an array that was not fresh, a value taken apart by a pattern match, a field of a record that is
not owned, or a variable captured from an enclosing function. Record updates are not listed yet.

## Tuples are returned as multiple values

A function whose every return is a tuple literal of one size (or a call to such a function, or a
call that never returns) gets a second entry, `f$values`, that returns `(values ...)`; `f` itself
builds the tuple from it for callers that keep the tuple as a value. A `let (a, b) = ...` or a
one-arm `case` on a tuple pattern whose subject only produces such values, a call or an `if` /
`case` of tuple literals, receives them with `call-with-values` and allocates nothing. Bounce went
from 81 to 54 ms per iteration. Local loops and fold callbacks still return tuples.

## Self-recursive functions are loops

A function that calls itself in tail position is emitted as a wrapper around a local named `let`
loop with the function's own name. Chez keeps `Float` loop variables unboxed inside a local loop
but boxes them at every procedure entry, so Mandelbrot went from 61 to 22 ms per iteration; for
integer loops the gain is from Chez inlining the small wrapper into its callers, where the loop
becomes a jump (List 12.4 to 9.8 ms, Sieve 108 to 99 ms). The price is that such a loop has no
frame of its own: the sampling profiler shows it under its caller. Keeping the wrapper out of
the inliner restores the frame but costs more than the loop gains (Mandelbrot 20 to 62 ms), so
it is not done.

## Smaller items

- Comparing a `String` with a string literal checks the length first, and a one-character literal
  compares the character; comparing an `Option(String)` with `Some("...")` needs no generic
  equality, since an Option is not boxed (a `Some` string is the string). The AWFY JSON parser went
  from 75 to 33 ms per iteration.
- An array of at most 32 elements built by `array.generate` is a single leaf with a shared empty
  root, instead of allocating a 34-slot root of its own.
- A `const` whose value is a literal or arithmetic on literals is a plain function that Chez
  inlines; other consts are computed once on first use.
- `x % k` and `x / k` with a nonzero integer literal `k` compile to Chez `remainder` / `quotient`
  without the zero check.
- `bytes.get` and `bytes.set` are inlined Chez primitives; only an out-of-range index or byte takes
  the call that reports it.
- A full 32-element chunk of an `Array` whose elements are all `Float` is stored as an
  `flvector` (8 bytes per element instead of a pointer to a boxed float), and one whose elements
  are all `Bool` as a `bytevector` (1 byte per element instead of 8). A write of a value the chunk
  cannot hold turns it back into an ordinary vector. The 20 million flag sieve went from 396 MB to
  129 MB.

## Measured and rejected

Recorded so they are not tried again without a new idea.

### Records updated in place

`{ ..r, f: v }` was rewritten to store into an owned `r`. A store pays only for `Int` / `Bool`
fields: 20M updates of a 7-field record took 18 ms stored against 42 ms allocated, but with one
pointer field 60 ms against 51 ms (Chez allocation is a pointer bump; storing a pointer into an
older object pays the write barrier). Tracking records made 1331 of the compiler's 2351 functions
part of the analysis and `tody emit src/main.tody` 0.3 s slower, for 3 copies and 4 stores in the
compiler. Writing records in place inside arrays ("the element read from an owned array is owned by
its slot") is unsound without more: an array can hold the same record twice (`from_list([r, r])`),
so it would need a per-array element-uniqueness analysis carried across calls. Dropped.

### Unboxed `Float` record fields

On Chez 10.4.1 `$record-ref` on a `double` field returns the raw bits, R6RS record descriptors
reject typed fields, and `==` compares record types, so it would need typed accessors at every read
and a whole-program choice per field set. Tried by hand on NBody: 44.2 ms as now, 47.5 ms with
`make-record-type` and `double` fields, 47.3 ms with `define-record`. NBody builds a new `Body` per
step, so each read re-boxes and each construction unboxes.

### Version arrays

Baker's persistent arrays (Conchon and Filliâtre's version) as the `Array` representation: the newest
version holds a flat vector and older ones are diffs. Faster on Sieve (287 to 189 ms) and CD, slower
on Queens, Permute, DeltaBlue and Richards, and with the ownership pass off NBody and Richards more
than doubled their memory: a generational GC keeps superseded versions' diff chains alive until a
major collection. A version with an older one linked to it can never be written in place again, so
the ownership pass stays needed anyway. Flat until forked keeps the fast case without these.

### Entering an owned loop through the original copy

A loop that allocates a record per iteration ran 52 ms when the caller entered its `$own` copy and
74 ms when the original ran one iteration and then called the copy, with identical machine code for
the loop (about 26 more instructions per iteration, from outside the loop's own code; not
understood). Dead definitions and alignment were ruled out, and the same shape on an array loop
costs nothing. Making call chains reach the `$own` copies directly removes it.

### Smaller ideas

- `cp0-score-limit` 50: no gain where it mattered, compile and bootstrap slower.
- Division and remainder by a power of two as shifts: no faster than Chez's `fxquotient` by a
  literal.
- `fx` operations for loop counters: Chez already inlines the fixnum path of `+` and `<`.
- `fxvector` array leaves: fixnums are immediate, so they save no memory.
- Dropping the checks of an owned array write (record unwrap, flat and forked checks, range, store
  kind) would take the Sieve from 112 to 82 ms but needs proofs the type system does not have.
- A `vfasl` boot image would cut an empty program's 35 MB peak RSS to 25 MB, but Chez 10.4.1 writes
  negative bignums wrong in it.

## Measuring

The benchmarks are the 14 of Are We Fast Yet, measured against the suite's own C++, Java and Lua
implementations; `bench/awfy/README.md` describes them, how the Tody ports differ from the Java
originals, and how the time is taken (mean per iteration after warm-up). `python3 scripts/awfy.py`
fetches and builds the official versions, runs everything and prints the results; `--only` and
`--langs` select, `--quick` checks that every implementation builds and verifies. `--report
bench/awfy` also rewrites `bench/awfy/RESULTS.md` and `bench/awfy/results.html`, a page of bar charts
(lower is better in all of them) built from `scripts/awfy_report.html`.

## Sampling profiler

Set `TODY_SAMPLE=FILE` when running a program built with `tody build` or `tody run`. Every
10 000 Chez timer ticks (roughly every few hundred microseconds of work) the runtime records the
call stack and charges it the CPU time spent since the previous sample, and on exit it writes a
report to FILE:

```sh
env TODY_SAMPLE=/tmp/prof.txt ./myprog
```

Ticks advance per procedure call and loop iteration, not per unit of time, so the timer fires far
more often in call-heavy code. A sample is therefore only taken once at least 0.5 ms of CPU time
has passed since the previous one, which spaces samples evenly in time, and each sample is
charged that CPU time. The report is sorted by time; each row gives the share of the sampled
time, the milliseconds and the sample count. The time the sampler itself takes is left out, so
the total in the header is close to the program's run time without sampling.

Names are those of the compiled code, after Chez's optimizer. A function called from only one
place, or a self-recursive loop called from one place, is often merged into its caller and its time
appears under the caller's name: in the AWFY Sieve, `inner_benchmark_loop` carries the `sieve`
loop and `sieve$own1` carries `mark`. Check a surprising entry by timing the function alone.

The report has three sections:

- `self`: the procedure that was running. Chez and runtime procedures appear under their own
  names (`string=?`, `tody:hash`).
- `caller`: the same, paired with the nearest Tody function on the stack (`string=? <- lexer:lex_loop`),
  which is usually the line to look at.
- `inclusive`: every procedure that was on the stack, so a function's own time plus everything
  it called.

Tody functions are named `module:name`; anonymous functions are named after their source line
(`src/infer.tody:2783`); a specialized copy has its `$N` suffix.

## Profile-guided optimization

```sh
tody build --profile-gen app.tody -o app     # instrumented build
./app < typical-input                         # writes app.tprof on exit
tody build --profile-use app.tprof app.tody -o app
```

The instrumented program counts how often every expression runs and writes the counts on exit
(to `TODY_PROFILE_OUT` if set, else next to the executable as `NAME.tprof`). With
`--profile-use`, Chez reorders the arms of each `case` whose arms test distinct constructors so the
most frequent one is tested first. The profile matches the program by source file contents: after
editing a file, record a new profile.

The gain depends on the program; on the compiler itself it is within measurement noise, because
its `case` expressions already list the common constructors early.

## Test coverage

```sh
tody test --coverage tests/parser_test.tody
```

runs the test blocks as `tody test` does, then lists for each file outside `std/` the share of
lines with code that ran and the line numbers that did not:

```
coverage (lines with code that ran / lines with code):
  src/parse.tody  70.0% (7/10)  not run: 5-6, 14
```

A line counts when it holds the start of an expression. Code the optimizer removes because nothing
calls it still counts as not run.
