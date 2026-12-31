# Editor integration

Three parts:

| Part | Location | Purpose |
|---|---|---|
| Language server | `tody lsp` (`src/lsp.tody`) | Diagnostics, inlay hints for inferred types, signatures on hover, formatting |
| tree-sitter grammar | `editors/tree-sitter-tody` | Syntax highlighting, brackets, indentation, outline |
| Zed extension | `editors/zed` | Wires the two above into Zed |

## Language server

`tody lsp` speaks LSP over stdin/stdout. It does not depend on any editor; any editor with LSP
support can use it.

- Diagnostics: type-checks on open, edit and save. Same source as `tody check --json`, including
  parse errors and missing modules. Like `--json`, it reports the open file only; errors inside an
  imported module show when that module is opened (plain `tody check` reports them all).
- Inlay hints: unannotated parameters show their inferred type. A function without a return type
  shows `-> T` after its parameter list. Inferred `where` constraints are shown too (before the
  body's `{` when the return type is written).
- Hover: a function name (at the definition, at a call, or as `module.function`) shows the
  inferred signature, matching `tody sig`.
- Formatting: same as `tody format`. A file that does not parse is left unchanged.

Every request re-checks the whole file, so large files see a delay of a few tenths of a second.

## tree-sitter grammar

A loose grammar: it builds structure only for declarations (`fn`, `type`, `import`, `const`,
`test`). Function bodies are bracket-nested token streams and do not follow the compiler's
precedence. The requirement is that no valid file in the repository has an `ERROR` node:

```sh
cd editors/tree-sitter-tody && tree-sitter generate
cd ../.. && for f in src/*.tody std/*.tody tests/*.tody; do
  tree-sitter parse -p editors/tree-sitter-tody "$f" | grep -q ERROR && echo "$f"
done
```

After changing `grammar.js`, re-run `tree-sitter generate` and commit the generated `src/` (Zed
compiles the grammar from it).

## Zed

One-time setup:

1. Zed compiles dev extensions with Rust and needs `rustup` on PATH. Homebrew's `rustup` is keg-only,
   so `brew install rustup` does not put it there: add `$(brew --prefix rustup)/bin` to PATH in your
   shell's configuration. Restart Zed after changing PATH.
2. If the older `zed-tody` extension is installed (highlighting only, also with id `tody`),
   uninstall it from the extensions page first. Then run `zed: install dev extension` from the
   command palette and pick the `editors/zed` directory. Zed fetches the grammar from GitHub, at the commit
   named by `rev` in `extension.toml`.

Zed settings (`~/.config/zed/settings.json`):

```json
{
  "inlay_hints": { "enabled": true },
  "lsp": { "tody": { "binary": { "path": "/path/to/tody/tody", "arguments": ["lsp"] } } }
}
```

Replace `/path/to/tody` with your checkout. When `binary.path` is set, Zed starts the server with
exactly the command and arguments from the settings. `arguments` must include `["lsp"]`; otherwise
Zed starts `tody` with no arguments, which prints usage and exits (Zed reports `Server reset the
connection`). Without `binary.path`, Zed looks for `tody` on PATH. The language server's output is
under `zed: open language server logs`.

### Changing the grammar

Zed loads the grammar by commit, so commit changes to `editors/tree-sitter-tody` first, then run:

```sh
sh editors/zed/sync-grammar-rev.sh           # rev = the last commit that touched the grammar
sh editors/zed/sync-grammar-rev.sh --local   # also load it from this checkout, to try an unpushed commit
```

Rebuild the dev extension in Zed afterwards. `--local` sets the grammar's `repository` to a `file://` URL that
works only on your machine: do not commit it. Running the script without `--local` restores the GitHub URL;
Zed can then load the grammar once that commit is pushed.
