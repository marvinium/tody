# Tody

Small, fast, type-safe.

A functional language you can learn in an hour, compiled to native code.

Tody is at version 0.1.0 and experimental. The language and the standard library can change
incompatibly between versions.

```tody
import std/io
import std/list
import std/option
import std/string

fn parse_port(s) {
    let n = s.trim().parse_int().ok_or("not a number: #{s}")?
    if n < 1 or n > 65535 { Err("out of range: #{n}") } else { Ok(n) }
}

fn check(svc) {
    case parse_port(svc.port) {
        Ok(port) -> "#{svc.name}: port #{port}"
        Err(msg) -> "#{svc.name}: #{msg}"
    }
}

pub fn main() {
    let services = [
        { name: "web", port: "8080" },
        { name: "admin", port: "http" },
        { name: "metrics", port: "70000" },
    ]
    services.each(fn(svc) { io.println(check(svc)) })
}
```

```output
web: port 8080
admin: not a number: http
metrics: out of range: 70000
```

```bash
tody run ports.tody              # compile, cache and run
tody build ports.tody -o ports   # a single native executable
```

## Small

Sixteen keywords and one way to write each thing: no macros, no operator overloading, no
classes, no exceptions, no null. The compiler is written in Tody and compiles itself.

## Fast

Tody compiles through Chez Scheme's optimizing native-code compiler. The type checker has
already proven what runtime checks would verify, so programs run without them, and generic
functions get a copy per concrete type so that `==` on Ints is an integer comparison. A program runs
on a single thread. `tody build` produces a single executable of about 3 MB.
[docs/performance.md](docs/performance.md) covers the sampling profiler and profile-guided builds.

## Type-safe

The example has no type annotations, yet it is fully checked before it runs. The compiler
infers the whole module; `tody sig` and the editor's inlay hints show what it found.

```text
$ tody sig ports.tody
fn parse_port(s: String) -> Result(Int, String)
fn check(svc: {name: a, port: String, ..b}) -> String
pub fn main() -> Unit
```

Nothing is thrown and nothing is null. `parse_port` returns a `Result`, `?` passes the failure
up, and a `case` that misses a variant does not compile.

## Why another language?

Just for fun!

## Install

Tody runs on Apple Silicon macOS, aarch64 Linux and x86-64 Linux, and builds programs for the
platform it runs on. Building needs a C compiler and Chez Scheme 10.0.0 or later (tested with 10.0.0
and 10.4.1).

```bash
# macOS (Xcode command line tools provide cc)
brew install chezscheme
bash build.sh

# Debian / Ubuntu
sudo apt install chezscheme chezscheme-dev gcc zlib1g-dev liblz4-dev uuid-dev libncurses-dev
bash build.sh
```

Set `TODY_CHEZ` or `TODY_CHEZ_BOOTDIR` if `build.sh` cannot find your Chez installation.

## Commands

```
tody run FILE [ARGS...]  compile FILE into a cache and run it
tody build FILE -o OUT   compile FILE and its imports into one native executable
tody check FILE          parse and type-check FILE and the local modules it imports
                         (--json: machine-readable diagnostics for FILE only)
tody sig FILE            print the inferred signature of every function
tody test FILE           run the file's test blocks (--coverage also reports the lines that ran)
tody format FILE         print FILE in its one canonical layout
tody lsp                 language server: diagnostics, inlay types, hover, formatting
tody --version           print the version
```

## Learn more

- [docs/tour.md](docs/tour.md): a 30-minute tour
- [SPEC.md](SPEC.md): the language specification
- [docs/std-surface.md](docs/std-surface.md): standard library signatures
- [docs/editors.md](docs/editors.md): language server, tree-sitter grammar, Zed extension
- [examples/](examples/): small programs, including SQLite through its C API
- [docs/website.md](docs/website.md): the website, with the tour and a playground that run in the browser

## License

[MIT](LICENSE), except the benchmark ports in `bench/awfy/tody/`, which carry the
[licenses of their originals](bench/awfy/README.md#licenses).
