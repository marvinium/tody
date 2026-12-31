# Testing the compiler against independent references

`./tody test` checks programs against expected outputs written by hand. Hand-written cases
miss what nobody thought of, so three tools check the compiler against references that do not
share its code.

## Safe-mode builds

Programs run in Chez's unsafe mode: the runtime trusts the type checker and checks nothing
(SPEC §2.5). With `TODY_CHEZ_OPT=2` the same program is built in safe mode, where every Chez
primitive checks its operands. A type hole that would silently read the wrong memory in a
normal build stops with `tody: internal error` and exit code 70 instead.

```sh
env TODY_CHEZ_OPT=2 ./tody test     # the whole suite, built in safe mode
```

## Reference interpreter

`scripts/ref/interp.py` runs the core form of a program (`tody expand --core-json FILE`). It is
written from SPEC.md, not from the Chez runtime, and every primitive checks the types of its
arguments. Two outcomes matter:

- `ref: stuck: ...` (exit 100): the type checker accepted a program that goes wrong. This is a
  soundness hole, with no false positives.
- Output that differs from the compiled program: a bug in the back end (core to Scheme, the
  runtime, a std binding), or a place where SPEC does not say what the output is.

The core form already has types resolved (`a * b` is `%int_mul`, `xs.map` is `list.map`), so a
front end that resolves something wrongly but consistently looks correct here. The generator
below covers the front end.

`scripts/ref/difftest.py FILE_OR_DIR...` runs every program four ways and compares them: the
reference interpreter, the normal build, the safe build and, when the file has `// OUTPUT:`
markers, the expected output. Features the interpreter does not model (files, processes, `Bytes`,
time, C externs) are reported as `skipped`. `Dict`, `Set` and `Array` run the real std code on
top of the interpreter's own hashing and stencil vectors; `Dict` iteration order is undefined, so
a program is run under two hash seeds and not compared when its output depends on that order.

## Generated programs

`scripts/ref/gen.py` builds random well-typed programs as typed trees, computes their output
itself by the rules of SPEC.md, and prints each one in three forms: annotated with method calls,
annotated with prefixed calls, and without annotations. All forms must print the same expected
output, so the front end (inference, method resolution, pattern compilation, interpolation,
evaluation order) is checked against a reference that never goes through it.

```sh
sh scripts/fuzz.sh 500        # 500 programs; failures go to fuzz-failures/
sh scripts/fuzz.sh 500 42     # reproduce the run with seed 42
```

When a generated program is rejected, either the generator wrote something SPEC does not
allow or the compiler refuses a valid program; both are worth a look.

## Programs written by a language model

`scripts/ref/llm_programs.py` asks `claude -p` for programs and never for their output: the
judgement comes from `difftest.py`. `--mode tricky` asks for valid programs that hit corners of
the language; `--mode adversarial` asks for programs that try to slip a type error past the
checker, where an accepted program that gets stuck in the reference interpreter is a confirmed
hole.

```sh
python3 -I scripts/ref/llm_programs.py --mode adversarial --count 20 --out /tmp/llm
python3 -I scripts/ref/difftest.py /tmp/llm
```

`scripts/tc-gauntlet.sh` runs the safe-mode suite and `difftest.py` over the test corpus and a
fixed batch of generated programs (`DIFF_COUNT`, `DIFF_SEED`). `difftest.py` judges at most 4
programs at once (`-j`, or `DIFF_JOBS` in the gauntlet).
