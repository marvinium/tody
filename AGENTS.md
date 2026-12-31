## About the project

- Positioning: small, fast, type-safe.
  - small: 16 keywords, one way to do each thing; an experienced programmer learns it in an hour.
    The core stays as small as possible; the standard library can be complete.
  - fast: compiled to native code through Chez. Whatever the type checker already guarantees is
    not checked again at run time (unsafe mode).
  - type-safe: whole-module inference, statically safe without type annotations. No null and no
    exceptions; failure is a value.
- A program runs on a single thread; a blocking call blocks the program.
- Trade-offs: the strong goals rank 1. small 2. type-safe 3. fast; on conflict the lower-ranked goal
  gives way. Few annotations counts as part of type-safe (write no types, as in a dynamic language,
  and stay statically safe underneath). C interop, extensibility and readability are weak goals and
  give way on conflict.
- Purpose: explore the limits of what the author and large language models can each do.

## Platforms and development

- Supported platforms: **Apple Silicon macOS, aarch64 Linux, x86-64 Linux**. The backend is Chez
  Scheme: `tody build` compiles the program to Scheme, Chez compiles that to a boot file, and `cc`
  links it into a single native executable (ELF on Linux, Mach-O on macOS). The compiler produces
  programs for the platform it runs on; there is no cross-compilation.
- This machine is Apple Silicon macOS. **Develop and verify directly on it**:
  `brew install chezscheme`, then `bash build.sh && ./tody test`. Bootstrap fixpoint:
  `sh scripts/fixpoint.sh`. After changing src/, update `bootstrap/tody.ss` with
  `bash build.sh bootstrap-update`.
- Verify on Linux only when the user asks. There is no long-running container; when needed, start
  a temporary one with apple/container and delete it afterwards:
  `container build -t tody-dev -f scripts/Dockerfile.linux-dev .`, then
  `container run --rm -m 8G -v "$PWD":/work -w /work tody-dev sh -c 'bash build.sh && ./tody test'`.
  The working directory is shared with the container, so `./tody` can only be a binary for one
  platform. When `build.sh` finds that it does not run, it rebuilds it from the snapshot.
- Commands: `tody build FILE -o OUT`, `tody run FILE [ARGS...]` (compile into the cache, then
  run), `tody check FILE`, `tody sig FILE` (print inferred function signatures), `tody owned FILE`
  (list array writes and why any of them copy), `tody lsp` (language server, see
  docs/editors.md), `tody test [FILE...]`, `tody format FILE`, `tody emit FILE`,
  `tody expand [--core | --core-json] FILE`.
- Differential testing (docs/testing.md): `env TODY_CHEZ_OPT=2 ./tody test` builds the suite in
  Chez safe mode; `sh scripts/fuzz.sh [COUNT] [SEED]` checks generated programs against their own
  expected output and the reference interpreter in `scripts/ref/`.
- Platform differences go in platform files `name_linux.tody` / `name_macos.tody` (SPEC §3, §8).
  Both must export the same interface; `tests/compiler_platform_api.tody` checks this.

## Docs

- Docs are written in English.
- `docs/` holds only current docs for people (tour, std signatures, editor integration).
  SPEC.md is the authority on rules.
- The website (tour, playground, docs) lives in `web/` and is described in `docs/website.md`. The tour pages
  come from `docs/tour.md`, so keep its chapter / lesson shape.
- Designs, research and plans used while implementing a feature go in `docs/todos/`. When the
  feature is done, write the conclusions into SPEC or the current docs, then delete the file.

## Code style and conventions

- New features need unit test coverage.
- Tody is a new project; backward compatibility is not a concern.
- The syntax is stable; add new features with care.

### Comments: zero tolerance

The `.tody`, `.ss` and `.c` files in `src std runtime tests bench examples` contain no comments
at all, `///` included. `python3 scripts/no_comments.py` checks this. The full `./tody test` run
(without `--filter`) and pre-push both run it; a single comment fails them.
The test markers `// OUTPUT:` `// ERROR:` `// WARN:` `// EXIT:` are expected values, not comments.

When you want to write a comment, use one of these instead:

1. A test: make the file name or the `test "..."` name a complete sentence stating the invariant,
   and let the failing test guard the pitfall.
2. Identifiers, named constants, or splitting a function or file, so the names say why.
3. Docs: contracts of the public std API (when it panics, edge values, ordering) go in
   `docs/std-surface.md`; rules go in SPEC.

If none of these works, write nothing: the git history has the background.

## Other

- Docs, identifiers, UI strings, errors, commit messages and code are in English. Talk to the
  user in Chinese.
- Clean up temporary files after debugging.
- Do not commit code automatically.
