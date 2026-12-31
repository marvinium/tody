# LLM conformance test

Measures whether a large model that has read only SPEC.md can write correct Tody on the first try. SPEC.md plus
two example programs form the system context. The model completes 30 tasks of increasing difficulty; each task
is checked, built and run in a container, and its stdout compared.
The two rates are acceptance metrics for syntax and standard library changes.

## Files

| Path | Content |
|---|---|
| `prompts/NN-name.md` | Task description (English, sent to the model verbatim) |
| `expected/NN-name.out` | Expected stdout; run.sh appends it to the task description sent to the model |
| `reference/NN-name.tody` | Reference solution, to verify the task is solvable and to generate expected |
| `run.sh` | Host entry point: generate programs, call evaluate.sh, summarize |
| `evaluate.sh` | Runs in the container: check, build, run, compare |
| `baseline.md` | Baseline results and SPEC improvement suggestions |

Task coverage: ADTs and exhaustive case (08, 09, 16, 28, 29), Result and `?` (11, 20, 21, 26, 29, 30),
Option (10), record update (12), cons list recursion (05, 27, 28), dict (15, 29, 30), string interpolation (07),
passing functions as lambdas (13, 25), multi-value case (04, 16, 28), method call chains (14), closures (23),
test blocks (18), json (19, 20, 30), file read/write (21, 30), FFI (22), arbitrary-precision Int (03).

## Running

Run from the repository root. Generated programs are compiled and run on the local machine (run
`bash build.sh` first to get `./tody`):

```bash
bash scripts/llm-conformance/run.sh              # all 30
env LIMIT=3 bash scripts/llm-conformance/run.sh  # first 3, to confirm the pipeline works
bash scripts/llm-conformance/run.sh 05 22        # tasks whose names start with 05 or 22
env MODEL=claude-opus-5-5 bash scripts/llm-conformance/run.sh
```

Model calls: when `OPENAI_BASE_URL` is set, use the chat completions of that OpenAI-compatible endpoint, with the
bearer token from `OPENAI_API_KEY` if there is one; `MODEL` is then required. Otherwise, if the host has a `claude`
command, use `claude -p` (`--safe-mode`, no tools, no saved session). Otherwise use the Anthropic Messages API with
the key from the `ANTHROPIC_API_KEY` environment variable. Both HTTP ways need `curl` and `jq`. Except with
`OPENAI_BASE_URL`, the default model is `claude-sonnet-5-5`; change it with `MODEL`.

```bash
env OPENAI_BASE_URL=http://localhost:8000/v1 MODEL=my-model JOBS=2 bash scripts/llm-conformance/run.sh
```

Chat completions are streamed, so that a proxy does not time out on a long answer. A failed call is not retried: the
run stops without a score, and `call-failures.txt` in the run directory names the task.

Other environment variables: `JOBS` (concurrent calls, default 4), `EXAMPLES` (example programs placed in the
context, default `examples/sqlite.tody examples/sqlite_raii.tody`), `CONTAINER` / `CONTAINER_ROOT` (when set,
compile and run in that apple/container container instead; the repository mount path defaults to `/work`),
and `TODY` / `BUILD_CMD` / `TEST_CMD`, passed to evaluate.sh.

After changing tasks or the standard library, self-check with the reference solutions first; expect 30/30:

```bash
env REFERENCE=1 bash scripts/llm-conformance/run.sh
env REFERENCE=1 UPDATE_EXPECTED=1 bash scripts/llm-conformance/run.sh 30   # regenerate one task's expected
```

## Reading the results

The terminal prints one line per task (`compile`, `run`, first error), followed by:

- **First-try compile rate**: share of tasks where the model's first program passes both `tody check` and
  `tody build`.
- **Run correctness rate**: share of tasks whose stdout matches expected exactly (test block tasks compare only
  the `ok` / `FAIL` / summary lines).
- **Compile error clusters**: the first line of each task's compile error, with line/column numbers and quoted
  names normalized, counted; top 10.

All materials for each run are in `_build/llm-conformance/<timestamp>/`: `context.md` is the system context;
each task directory has `prompt.md`, `response.md` (raw model answer), `program.tody`, `check.log`,
`build.log`, `stdout`, `status`; the summary table is `results.tsv`.

When reading the clusters, separate three causes: the model did not see it (SPEC omits it or it is not
prominent), SPEC states it but the model followed another language's habits, or a compiler bug (the reference
solution fails too). Only the first two are grounds for SPEC improvements.
