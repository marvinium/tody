# The website

The site has a landing page, the tour, a playground and the docs. Lesson and playground pages compile and run Tody
in the browser: the real compiler and runtime on Chez Scheme, compiled to WebAssembly. No server is involved, so
the site is static files.

```sh
bash scripts/build_site.sh                       # into _build/web/dist
python3 -m http.server -d _build/web/dist 8000   # file:// cannot load wasm or workers
```

The first engine build clones and builds Chez Scheme 10.4.1 twice into `~/.cache/tody-web`, which takes a few
minutes. It needs `emcc` (`brew install emscripten`).

## Pages

| Path | Source |
|---|---|
| `/` | `web/templates/home.html`; see [The home page](#the-home-page) |
| `/tour/` | contents, from the intro and headings of `docs/tour.md` |
| `/tour/<lesson>/` | one `###` lesson: prose on the left, editor and output on the right |
| `/tour/everything/` | all lessons on one page |
| `/tour/what-next/` | the last `##` chapter, the one without lessons |
| `/play/` | the editor alone, starting with the program from `README.md` |
| `/docs/spec/`, `/docs/std/`, `/docs/editors/` | `SPEC.md`, `docs/std-surface.md`, `docs/editors.md` |

`web/build_site.tody` generates every page. `web/site/` holds its modules: a Markdown renderer for the subset the
docs use, the Tody highlighter, the tour splitter, the inlay hints and the lookups for the home page. Links between
the Markdown files are rewritten to site pages; links to other repository files go to GitHub. All links are relative,
so the site works at a domain root or under a path.

`docs/tour.md` is the only source of the tour. Its shape is fixed: `##` chapters, `###` lessons, and in each
lesson one ```` ```tody ```` program followed by its ```` ```output ````. A lesson whose program declares
`extern "..."` is shown read-only, since the browser has no C.

### The home page

The program, its output and its signatures are the first `tody`, `output` and `text` blocks of `README.md`.
`web/site/hints.tody` compares each `fn` line with its signature and shows what the author did not write as an inlay
hint, as the language server does. The keywords come from SPEC §1.2 and the version from `README.md`.

The generator runs `./tody sig` on the program, so it has to be started in the repository root. It stops with an error
if the README's signatures are out of date, or if a function that has a note beside it is gone.

## Design

`web/static/site.css` holds the whole design; its custom properties are the palette and the type scale. The colours
come from the bird: leaf green `#1f7a45` for actions and for what the compiler infers, throat red `#d8402f` in the
mark, and its darker form `#b5301f`, which has enough contrast for text, in errors and nowhere
else. The only decorative motion is the hints opening on the home page; `prefers-reduced-motion` turns it off.

The fonts are in `web/static/fonts/`, each with its licence. The site makes no third-party requests.

| Font | Use | Licence |
|---|---|---|
| [Literata](https://github.com/googlefonts/literata), variable: optical size 7–72, weight 400–700 | headings, prose, controls | SIL Open Font License 1.1 |
| [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono), variable: weight 400–700 | code, commands, file names | SIL Open Font License 1.1 |

Both are subsets of the Google Fonts files: Latin, Latin-1, Latin Extended-A, and the punctuation, arrows and signs the
docs use. Together they are about 137 KB: Literata 104 KB, JetBrains Mono 33 KB. Its programming ligatures (`->`, `>=`,
`!=`) are on, so the subset keeps all its layout features. The shipped file differs from upstream by the subset and by
one removed ligature: `#{` would fuse Tody's interpolation syntax into one sign. The lesson editor is a transparent textarea over the
highlighted code; both use the same font settings, or the caret would drift from the text.

The highlighter exists twice: `web/site/highlight.tody` for the static blocks and `web/static/highlight.js` for the
editors. Both take the same steps and must give the same markup, so change them together. A first pass follows the
compiler's rules for strings and interpolations; if a string or an interpolation never closes, a second pass ends it at
the end of its line, so the lines below stay readable while someone types.

JetBrains Mono is 0.6 em wide, so at 15 px the lesson editor just fits 55 columns, the most `build_site` accepts in a
tour program. A wider font needs a smaller size or a wider editor.

To replace one, limit the upstream file to the weights in use and subset it with fontTools:

```sh
CHARS=U+0020-007E,U+00A0-017F,U+2010-2015,U+2018-201E,U+2020-2022,U+2026,U+2030,U+2032,U+2033,U+2039,U+203A,U+2070-2089,U+20AC,U+2122,U+2190-2193,U+2212,U+2248,U+2260,U+2264,U+2265,U+FFFD

fonttools varLib.instancer Literata.ttf wght=400:700 -o serif.ttf
pyftsubset serif.ttf --flavor=woff2 --no-hinting --desubroutinize --unicodes=$CHARS \
  --layout-features=kern,liga,ccmp,locl,mark,mkmk,rvrn,lnum,tnum,pnum,onum,case \
  --output-file=web/static/fonts/literata.woff2

fonttools varLib.instancer JetBrainsMono.ttf wght=400:700 -o mono.ttf
python3 scripts/drop_ligature.py mono.ttf numbersign_braceleft.liga mono-tody.ttf
pyftsubset mono-tody.ttf --flavor=woff2 --no-hinting --desubroutinize --unicodes=$CHARS \
  '--layout-features=*' --output-file=web/static/fonts/jetbrains-mono.woff2
```

## The engine

`scripts/build_engine.sh` builds `engine.{js,wasm,data}`:

- Chez Scheme for the `pb` machine type (portable bytecode) without threads, linked by Emscripten.
- `tody.boot`: the runtime from `runtime/chez/`, the same sources as a native build, and `web/engine/start.ss`.
- `tody.so`: the compiler, emitted from `src/` by the native `./tody`.
- `std/` and `runtime/chez/` in the preloaded file system.

`web/static/worker.js` runs it in a Web Worker. Each request boots a fresh instance, which takes about 40 ms, so no
state leaks from one run into the next. A run is two instances: `tody emit`, then `load-program` on the result.
The worker fetches the wasm and the data file once and reuses them.

Results match a native run, exit codes, panics, `time.sleep_ms` and the in-memory file system included, except where a
program needs something the browser does not have:

- stdin is empty: `io.read_line` returns `None` and `io.read_all` returns `""`.
- Starting another program gives an `Err`, from `process.run` as from `process.run_capture`.
- C calls panic: `extern` functions, `std/sqlite`, whose library cannot be loaded, and gzip (`std/compress/gzip`,
  `file.write_gzip`, and `file.read_gzip` of a compressed file).

`web/static/bench.js` runs the program 400 ms after the last edit, or at once on Run, Ctrl-Enter or Cmd-Enter.
A run that takes longer than 10 seconds is stopped by terminating the worker; output beyond 200,000 characters
stops the run.

## Tests

```sh
./tody test                   # includes web/site/*_test.tody and builds web/build_site.tody
node web/test/smoke.cjs       # after build_engine.sh: every tour program and tests/*.tody with expected output
```

The smoke test runs every runnable tour lesson and every `tests/*.tody` file that has `// OUTPUT:` markers and
needs no C, `std/process` or local imports, through the engine in Node, and compares the output.

## Publishing

`.github/workflows/pages.yml` publishes the site with GitHub Pages on every push to main (or when run by hand).
The build job builds `tody`, checks the doc blocks, builds the site with a pinned Emscripten and runs the smoke
test; if any of these fails, nothing is published. The two Chez Scheme builds are cached, keyed by the Chez and
Emscripten versions. The deploy job only deploys the uploaded artifact. Generated files are never committed.

The repository's Settings → Pages → Source must be **GitHub Actions**.

The site's domain is `tody.dev`:

- Set it in Settings → Pages → Custom domain. With the Actions source, a `CNAME` file in the repository is
  ignored, so there is none. Without a custom domain the address is `https://marvinium.github.io/tody/`; with
  one, that address redirects to `tody.dev`.
- DNS: `tody.dev` needs A records `185.199.108.153`, `185.199.109.153`, `185.199.110.153` and `185.199.111.153`.
  `www.tody.dev` needs a CNAME to `marvinium.github.io` (without the repository name), and GitHub redirects it to
  `tody.dev`. Do not add a `*.tody.dev` wildcard pointing at GitHub: anyone could claim a subdomain.
- Verify the domain in the account's Settings → Pages (a TXT record), so nobody else can bind it to their
  repository.
- `.dev` is on the browsers' HSTS preload list, so the site works over HTTPS only, once GitHub has issued the
  certificate.
