# LLM conformance baseline

| Item | Value |
|---|---|
| Date | 2026-12-31 |
| Compiler and SPEC | The development tree of 2026-12-31, after concurrency, the network modules and the PostgreSQL / MySQL drivers were removed |
| Platform | Apple Silicon macOS, programs built and run locally |
| Context | The instruction paragraph of `run.sh`, SPEC.md, `examples/sqlite.tody` and `examples/sqlite_raii.tody`: 45,375 bytes, the same bytes for both models |
| Tasks | 30, one answer each, default sampling settings. No answer was regenerated because it was wrong; two tasks were run again for the reasons below |
| Reference solutions | 30 / 30 pass |

## Results

| Model | Access | First-try compile rate | Run correctness rate |
|---|---|---|---|
| `vllm/deepseek-flash` | OpenAI-compatible endpoint, which reports the model as `dsv41` | **30 / 30 (100%)** | **30 / 30 (100%)** |
| `claude-sonnet-5-5` | `claude -p` (Claude Code 2.1.358) | **29 / 30 (96.7%)** | **29 / 30 (96.7%)** |

The `claude-sonnet-5-5` numbers come from one run. The `vllm/deepseek-flash` numbers combine a full run, which gave 28
correct answers, with one further run of each of the other two tasks:

- 22-ffi-libc: the prompt named the library `libc.so.6`, which exists only on Linux. The model copied the name, and the
  program compiled but could not load the library on macOS. The prompt now says "the C library"; SPEC §8 gives the
  name, `"c"`. Both models pass with the new prompt.
- 30-inventory: the endpoint's proxy timed out (HTTP 524) before the model had answered, so there was no program to
  judge. `run.sh` now streams the answer. The answer took 13,711 tokens, 12,951 of them reasoning.

`claude -p` ran in the system's temporary directory with `--safe-mode`, no tools and `--system-prompt-file`. A probe
with the same flags showed that Claude Code adds its own text (a one-line identity, permission rules, the account's
email address, the working directory, platform and date), but no project instructions, memory or tools, and nothing
about Tody.

## Failures

| Cause | `vllm/deepseek-flash` | `claude-sonnet-5-5` |
|---|---|---|
| A method of `Option` used without importing `std/option` | none | 15-dict-wordcount |

In 15-dict-wordcount the program calls `acc.get(w).unwrap_or(0)` and imports `std/dict` but not `std/option`:
``error: no function `unwrap_or` taking 2 arguments is defined in this module or its imports``. The compiler's help
line names the missing import. SPEC §5.6 said that a method is looked up in the current module and the imported
modules, but not that a value returned by one module can need the import of another. It now says so, with this call as
the example; neither model has been run again since.

No task failed for both models.

## Warnings

Programs that pass can still draw warnings. All of them, from both models, are the same one: a prefixed call that SPEC
§5.6 wants written as a method call.

| Model | Warnings | Tasks |
|---|---|---|
| `vllm/deepseek-flash` | 14 | 15, 19, 20, 24, 30 |
| `claude-sonnet-5-5` | 33 | 15, 19, 20, 24, 25, 30 |

In this run the prompts of 15, 19, 20, 24 and 25 named functions in the prefixed form (`json.get_int`, `list.fold`), and
so did the introduction of SPEC §9, so the warnings do not show that §5.6 is unclear. Both now use the method form or
the bare name.

## Earlier run, not comparable

2026-10-06, `claude-sonnet-5-5`: 26 / 30 on both rates, with an older SPEC, an older compiler and a different second
example program in the context.
