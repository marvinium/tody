# Are We Fast Yet

The 14 benchmarks of [Are We Fast Yet](https://github.com/smarr/are-we-fast-yet) (Marr, Daloze,
Mössenböck, *Cross-Language Compiler Benchmarking: Are We Fast Yet?*, DLS 2016), ported to Tody and
measured against the suite's own C++, Java and Lua implementations. Results: `RESULTS.md`, charts:
`results.html`.

AWFY compares language implementations rather than languages: every port uses the same algorithm,
the same data structures and the same number of operations, written with a small common core of
objects, closures, arrays and strings, instead of the fastest way to solve the problem in each
language. Each benchmark checks its own result.

## Licenses

The ports in `tody/` are derived from the Java versions in AWFY. Upstream has no single license: its
`LICENSE.md` says "The benchmarks in this repository are from different sources and have different
licenses." The Java sources at the pinned commit state:

| Benchmark | License and copyright, as stated upstream |
|---|---|
| Bounce, List, Permute, Queens, Sieve, Storage, Towers, the harness and the `som` library | MIT license text, "Copyright (c) 2001-2016 see AUTHORS.md file" (the authors of the SOM class library, listed in upstream's `AUTORS.md`) |
| CD | MIT license text, "Copyright (c) 2001-2016 Stefan Marr" (in `CD.java`; the files in `cd/` have no header) |
| Json | MIT license text, "Copyright (c) 2015 Stefan Marr" and "Copyright (c) 2013, 2015 EclipseSource." |
| Havlak | Apache License 2.0, "Copyright 2011 Google Inc." (`Havlak.java`: MIT license text, "Copyright (c) 2001-2016 Stefan Marr") |
| Mandelbrot | Revised BSD license, "Copyright (C) 2004-2013 Brent Fulgham" |
| NBody | The Computer Language Benchmarks Game: Revised BSD license, "Copyright 2008-2012 Isaac Gouy" |
| Richards, DeltaBlue | "derived from Mario Wolczko's Java and Smalltalk version"; upstream links to [the license details](http://web.archive.org/web/20050825101121/http://www.sunlabs.com/people/mario/java_benchmarking/index.html) |

The full texts are in upstream's
[LICENSE.md](https://github.com/smarr/are-we-fast-yet/blob/74306fec151070fd07157cefeacf19e7e0bcdc89/LICENSE.md)
and in the headers of its source files.

## Running

```
python3 scripts/awfy.py --report bench/awfy        # all four languages, rewrite the results
python3 scripts/awfy.py --only Richards,CD         # some benchmarks, results printed only
python3 scripts/awfy.py --quick --langs tody       # every Tody port once, verified (part of ./tody test)
```

The official sources are fetched once, at the commit pinned in `scripts/awfy.py`, into
`build/awfy/src`, and built unmodified: C++ with the flags of its `build.sh` (`-O3 -flto
-march=native -ffp-contract=off -std=c++17`), Java with `javac`, Lua with the `lua` on `PATH`. The
Tody ports are `tody/harness.tody` and one module per benchmark.

Every implementation is run as `Harness NAME ITERATIONS INNER` and prints one runtime per iteration.
The reported time is the mean of the second half of the iterations, the first half being warm-up, as
AWFY reports peak performance. Java gets 100 iterations so its JIT has warmed up; Tody and C++ get 30,
Lua 10. Peak memory is the RSS of the whole process. INNER is the standard size of each benchmark
from AWFY's `rebench.conf`.

## The Tody ports

Tody has no mutable state, and the AWFY benchmarks are written around objects whose fields change.
The ports keep the algorithm, data structures and operation counts of the Java version and thread the
state instead: a mutated field becomes a record returned with `{ ..r, field: v }`, a mutated array an
`Array` returned by `set`, an object graph an array of records addressed by `Int` ids, a `null` an
`Option`, a loop a tail-recursive function. `som.Vector` is `std/array` (or a list where the code
only pushes and iterates), `som.Dictionary` and `som.Set` are `std/dict` and `std/set`. Failures Java
throws for, and the benchmarks never reach, are `panic`s.

Those are the only transformations allowed: each Java method is one Tody function with the natural
signature (a method that changes state and returns a value returns the new state and the value), and
the code is not reshaped around what the Tody compiler happens to optimize. Merging loops or
parallel arrays so an array stays uniquely owned, per-field setters, avoiding `==` on a slow type,
or sharing an object where Java allocates a fresh one would hide the compiler's limits, which are
what the numbers are meant to show. What else differs:

- **Bounce**: `Ball.bounce` returns a new ball and the bounced flag; the pass over the balls returns
  the updated ball array and the bounce count, which the 50-step loop threads.
- **CD**: the red-black tree is the same algorithm (parent links, rotations, insert and remove fixup,
  successor-based remove) over an arena, `{ root, nodes: Array(Node) }` with nodes addressed by index;
  removed nodes are not reclaimed. Rotations and inserts return the new tree with Java's return
  value. Keys are compared through a function argument instead of `Comparable`. `putIntoMap` puts
  the grown motion array back with a second `put`, since the stored array cannot change in place.
  The collision detector is a value returned with each frame's collisions.
- **DeltaBlue**: the planner is a record of a variable array and a constraint array, threaded through
  every operation; variables and constraints are ids. The constraint hierarchy is a tagged type with
  one function per method and a `case` per subclass. Destroyed constraints stay in the array,
  unreferenced.
- **Havlak**: basic blocks, union-find nodes and loops are ids, indexes into arrays. The loop finder
  keeps Java's fields as separate collections in one record: `number` is a `std/dict`, `nodes`,
  `header`, `type`, `last` and the predecessor collections are arrays, with `None` where Java has
  null. Methods that change several loops at once (`setParent`, `addNode`) take the loop graph and
  loop ids. The predecessor sets and a loop's blocks and children are `std/set`, which does not keep
  insertion order; no result depends on it.
- **Json**: the parser's mutable fields are a `Parser` record that every read function takes and
  returns; `readChar` and friends return `(Bool, Parser)`. The input is indexed with `char_at`, the
  capture buffer is built with `+` as in Java. `JsonObject` keeps Java's parallel name and value arrays
  and its 32-slot hash index table.
- **List**: `Element` is a Tody list (`null` is `[]`, `getNext` the tail); `length` recurses like
  `Element.length()`.
- **Mandelbrot**: the bit accumulator is a record passed through the loops; `<<` and `^` are
  `math.shift_left` and `math.bit_xor`.
- **NBody**: the system is an `Array` of body records; each pair update writes both bodies back.
  The arithmetic is in Java's order, so the energy is bit-identical.
- **Permute**, **Queens**: the counter and the arrays are a state record that every recursive call
  returns.
- **Richards**: the scheduler state is a record returned by every operation, and tasks refer to each
  other by identity through the task table instead of by reference. A queue is a list of packets, so
  a packet has no `link` field; updating the packet at the head of a queue replaces the head. The four
  task functions are one tagged type dispatched by `case`. Tracing, dead code in Java, is left out.
- **Sieve**: the flags are an `Array(Bool)` written in place.
- **Storage**: `Object[]` is `type Tree { Tree(slots: Array(Option(Tree))) }`.
- **Towers**: a pile is a list of disks, so a disk has no `next` field.
