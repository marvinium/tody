# The Tody Language Specification

This document is the single source of the syntax, written for language models and humans: each rule has one form, and
each code block is a complete fragment; `scripts/check-doc-blocks.sh` runs `tody check` on every block. The compiler
accepts only the syntax described here; old forms are errors that point to the fix in §11.

## 1. Lexical structure

A source file is UTF-8 text with the extension `.tody`. Each file is one module; the module name is the file name
without the extension. A newline separates statements (rules in §1.4); there are no semicolons.

### 1.1 Comments (no block comments)

```tody
// Line comment, up to the end of the line.
/// Doc comment, attached to the declaration that follows.
pub fn answer() -> Int {
    42
}
```

### 1.2 Identifiers and keywords

An identifier is `[a-zA-Z_][a-zA-Z0-9_]*`. Type and constructor names start with an uppercase letter (`Shape`,
`Some`); function, variable and module names start with a lowercase letter or `_`. A variable whose name starts with
`_` is intentionally unused and does not trigger the unused warning.

There are 16 keywords. They cannot be used as identifiers:

```
fn  pub  let  const  type  import  extern  test
case  if  else  and  or  true  false  panic
```

`as` has meaning only in `import`, `where` only in function signatures (§4.1), and `opaque` only in
`pub opaque type` (§2.3); all three can be variable names. `with`, `return`, `not`, `macro`, `operator` and similar
words are not syntax.

### 1.3 Literals

| Type | Form | Notes |
|---|---|---|
| `Int` | `0` `42` `-7` `1_000_000` `0xFF` `0b1010` `0o77` | Arbitrary precision, no overflow; literals have no digit limit, `123456789012345678901234567890` is valid. A decimal literal does not start with `0` (`0777` is an error; octal is `0o777`) |
| `Float` | `3.14` `1.5e-10` `6.022e23` | IEEE-754 double precision; digits are required on both sides of the decimal point |
| `String` | `"hi"` `"a\nb"` | Escapes `\n` `\t` `\"` `\\` `\#`; there is no character type, a single character is a String of length 1 |
| `String` (backquoted) | `` `say "hi"` `` | May span lines and holds `"` without an escape; escapes and interpolation work as in `"..."` |
| `Bool` | `true` `false` | |
| `Unit` | `()` | The only value |

Both kinds of string literal interpolate: `#{expr}` holds any expression, and `\#` writes a literal `#` (so `\#{` is
not an interpolation). A `#` not followed by `{` and a lone `{` need no escape. The value is converted with `string.show`,
with no import needed. The `show` format: `Int` in decimal; `Float` with the fewest digits that read back as the same
value, always with a decimal point: positional when `0.001 <= |x| < 1e10` (`5.0`, `0.1`, `1234567890.0`), otherwise
as a mantissa and a decimal exponent with no `+` sign (`2.5e-4`, `1.0e10`, `5.0e-324`); `-0.0`, `nan`, `inf` and
`-inf` as written; `String` as is, without quotes; `Bool` as `true`/`false`; `Unit` as `()`; lists as
`[1, 2]`; tuples as `(1, "a")`; records with fields sorted by name, `{x: 1, y: 2}`; constructors as written in source,
`Some(1)`, `None`, `Circle(1.0)` (fields by position), with nested `String` values quoted, `"` `\` newline, tab and
carriage return escaped as `\"` `\\` `\n` `\t` `\r`. Opaque types of the standard
library do not expose their internal representation: a `Dict` is shown as the call that rebuilds it,
`dict.from_list([("a", 1), ("b", 2)])`, with keys and values shown by these rules and entries sorted by the shown text
of the key (independent of insertion order, so equal Dicts show the same); `Bytes` is shown as
`bytes.from_list([104, 105])`; a function is shown as `<fn/N>`, where `N` is the number of parameters
(`fn(a, b) { a }` shows as `<fn/2>`, a function with no parameters as `<fn/0>`), or as `<fn>` when the parameter count
is not available:

```tody
pub fn greet(name: String, n: Int) -> String {
    "hello #{name}, you are visitor ##{n + 1}"
}
```

### 1.4 Operators

The operator characters are `+ - * / % < > = ! & | ^ ~ ? @`. Adjacent operator characters form one token (the
longest run); `//` starts a comment. A run that does not spell one of the built-in operators below is an error, so
`x ==-1` is not `x == -1`: `==-` is not an operator, and the error suggests adding a space. There are no user-defined
operators.

Binary operators, from weakest to strongest precedence:

```text
or                  logical or (short-circuit)
and                 logical and (short-circuit)
==  !=              equality
<  <=  >  >=        ordering
+  -                addition and subtraction; + is also String concatenation
*  /  %             multiplication, division, remainder
```

All are left-associative: `a < b == c` is `(a < b) == c`. Stronger than every binary operator are unary `-` `!`,
postfix `?` (§7), the call `f(x)`, the field access `v.field` and the tuple index `t.0`. Logical operators are written
only as `and` / `or`; `&&` / `||` are compile errors, and `tody format` rewrites them to `and` / `or`.

A newline separates statements: at the top level and inside `{ }`, a line ends one statement (or one `case` arm, or
one type variant). In two cases a newline does not end the statement, and the next line continues the previous one:

- the previous line ends with a binary operator, `=`, `->`, `,`, `.`, `..`, `|` or `:`;
- the next line starts with a binary operator other than `-`, or with `.`, `->`, `|` or `=` (`+ s`, `and ok`,
  `.trim()`). `else` must be on the same line as the `}` before it (`} else {`).

A `-` or `!` at the start of a line always starts a new statement or `case` arm (`-1 -> ...`); it never continues the
previous line. Newlines inside `( )` and `[ ]` have no meaning, so arguments and elements can span lines freely. `{`
must be on the same line as what precedes it (the condition of an `if`, a function signature).
Both operands of `+` are `Int`, both `Float` or both `String`; they are not mixed. `/` on `Int` truncates toward zero;
on `Float` it is floating-point division. `%` is defined only on `Int`, and the sign of the remainder follows the
dividend; the `Float` remainder is `math.fmod`. Dividing an `Int` by zero panics. `== !=` compare all values except
functions structurally; a `Float` inside them compares by IEEE-754, so `nan` equals nothing, itself included, and
`0.0 == -0.0`. `< <= > >=` apply to `Int`, `Float` and `String` (by code point). These operations on
parameters infer `Num` / `Ord` constraints (§4.1); a value inside a function body whose type is unrelated to the
signature and cannot otherwise be determined is `Int`. Integer literals are always `Int`.

## 2. Types

### 2.1 Built-in types

```
Int       arbitrary-precision integer
Float     double-precision floating point
Bool
String    sequence of characters; indexes and length count characters, not bytes
Unit      has the single value ()
[T]       cons list: head and tail [h, ..t] in O(1), indexing in O(n)
(A, B)    tuple; elements are read with t.0 t.1; at least two elements
fn(A, B) -> R   function
Bytes     mutable byte buffer, for FFI and binary data (std/bytes)
Ptr       C pointer; Foreign  C-side handle; CInt  C int, only in extern signatures (§8)
```

Predefined types need no import, and their constructors are always bare names (these are their definitions; user code
cannot redeclare them):

```text
type Option(a) { Some(value: a), None }
type Result(a, e) { Ok(value: a), Err(error: e) }
```

### 2.2 Records

```tody
type Point = { x: Int, y: Int }

pub fn norm(p: Point) -> Int {
    p.x * p.x + p.y * p.y
}

pub fn origin() -> Point {
    { x: 0, y: 0 }
}
```

A record is a collection of named fields, written only with `{ }` (§5.5). `type Name = { fields }` names a record type.
It is only an alias: records with the same field names and types are the same type. Record types cannot be
recursive; use variants (§2.3) for recursive data.

### 2.3 Variants

```tody
type Color { Red, Green, Blue }

type Shape {
    Circle(radius: Float)
    Rect(w: Float, h: Float)
}

type Tree(a) {
    Leaf
    Node(left: Tree(a), value: a, right: Tree(a))
}
```

Variants are separated by newlines; on one line they are separated by commas. Each variant is a constructor, referenced
by its bare name: `Circle(1.0)`, `Red`, `Node(Leaf, 1, Leaf)`. Fields are passed by position in declaration order;
field names are documentation only, and `Rect(w: 2.0, h: 1.0)` is a compile error. Variant fields can be extracted
only with `case` (§5.3); there is no `.field` and no update form. Constructor names must be unique within a module: two
type declarations with a variant of the same name are a compile error (there is no `Type.Ctor` form to tell them apart).

Variants are nominal: a `Box` declared in each of two modules gives two different types. `pub opaque type` exports the
type but not its constructors: outside the module the type cannot be constructed or matched by constructor, and is used
only through the module's functions (`Dict` in `std/dict` and `Set` in `std/set` work this way).

### 2.4 Aliases and generics

```tody
type Pair(a) = (a, a)

type Row = [String]

pub fn swap(p: Pair(a)) -> Pair(a) {
    (p.1, p.0)
}
```

`type Name = type` names any type; it expands to the same type as the original. A `pub` alias is written
`module.Name` in other modules. A lowercase name in a type position is a type variable, implicitly universally
quantified; there is no `forall`.

### 2.5 Runtime guarantees

The following facts come from the Chez Scheme runtime, and programs can rely on them:

- Tail calls use no stack, so recursion is iteration. The depth of non-tail recursion is limited only by memory; there
  is no fixed-size stack.
- `Int` arithmetic does not overflow; values beyond a machine word become big integers automatically. Only `extern`
  (§8) imposes the 64-bit limit.
- All values live on the heap and are passed by reference, never copied. Values are immutable except `Bytes`: every
  holder of a `Bytes` sees what is written to it.
- A program runs on a single thread. A call that waits (`io.read_line`, `process.run`, `time.sleep_ms`, a C function)
  blocks the program until it returns.
- When `main` returns, the program exits with the exit code of §4.2.
- A panic (§5.7) ends the program with exit code 1. The cleanup of the calls it interrupts runs first, innermost call
  first: a `file.with_writer` is flushed and closed, and an open sqlite transaction is rolled back. `process.exit` ends
  the program after the same cleanup, with the exit code it is given. So do SIGINT (Ctrl-C) and SIGTERM, with exit code
  130 or 143; a second signal ends the program at once. A file that cannot be flushed or closed in the cleanup is
  itself a panic, with exit code 1, unless a panic is already ending the program: only the first one is reported.
- SIGTERM that arrives while the program waits for a child process (`process.run`, `exec`, `run_capture`,
  `exec_capture`) is passed on to the child. The cleanup runs once the child has ended. A program started
  directly by another Tody program disregards one repeated SIGTERM, because its parent passes the signal on.
- Writing to stdout or stderr after its reader has gone (`prog | head -1`) ends the program silently, as if killed by
  SIGPIPE (status 141 in a shell), after the same cleanup. A cleanup that fails meanwhile is not reported.
- Programs are compiled in Chez's unsafe mode. The runtime performs no type checks; type safety is guaranteed entirely
  by the compiler. For this reason the std functions that access by index (`string.char_at`, `list.get`, `bytes.get`)
  check bounds before access: out of bounds they return `None` or panic, and never read the wrong memory.

## 3. Modules

```tody
import std/io
import std/list as l
import std/json

pub fn main() {
    io.println(l.range(1, 4))
    io.println(json.Array([json.Int(1), json.Null]).encode())
}
```

- `import std/x` imports a standard library module. `import name` (or `import a/name`) imports the local module file
  `name.tody` (`a/name.tody`), searched in this order: the directory of the file that contains the import, then the
  directory of the entry file (the file passed to `tody build` / `check` / `test`), and finally `src/` in the compiler's
  installation directory (the compiler's own modules, imported by its own tests). The current working directory is not
  searched, so compiling the same file from any directory gives the same result. If none is found, the compile error is
  `module 'name' not found`.
- Everything in a module (functions, types, constructors, constants) is accessed only with the module prefix:
  `list.map`, `json.Null`, `json.Json`, `math.PI`. There are no selective imports.
- The same holds for types: a type annotation that refers to a type from another module must use the prefix,
  `dict.Dict(String, Int)`, `json.Json`; a bare name is a compile error. Types and aliases that are not `pub` cannot be
  referenced outside their module.
- Platform files: in each search location, `name_<platform>.tody` takes precedence over `name.tody`, where the platform
  is `linux` or `macos`, the platform the compiler runs on. The module name is still `name`. The platform files of one
  module must export the same interface (§8).
- `as` renames the prefix. Only `pub` items are visible outside the module. `pub type` also exports all constructors;
  `pub opaque type` exports only the type itself (§2.3).

## 4. Declarations

### 4.1 Functions

```tody
import std/io

pub fn add(a: Int, b: Int) -> Int {
    a + b
}

fn shout(s: String) -> Unit {
    io.println(s)
    io.println(s)
}
```

- A function body is a block; its last expression is the return value. There is no `return`. Declaration order does
  not matter, functions can be mutually recursive, and tail calls use no stack.
- Parameter and return types can be omitted. The compiler infers them group by group along the call graph; the inferred
  type depends only on the function body, not on its callers (the same approach as Ferlium). Types are required only for
  `extern` parameters and returns, and for polymorphically recursive functions. `tody sig FILE` prints the inferred
  signatures.
- Accessing a field of a parameter infers the parameter as a record with at least those fields:
  `fn greet(p) { "hi " + p.name }` infers `fn greet(p: {name: String, ..a}) -> String`, and any record with a `name`
  field can be passed.
- When numeric operations do not determine a concrete type, the function is inferred as generic with constraints,
  written after `where`:

  ```tody
  fn larger(x: t, y: t) -> t where t: Ord { if x >= y { x } else { y } }
  fn half(x: t) -> t where t: Num { x / x }
  ```

  There are only two constraints: `t: Num` (Int or Float, required by `- * /` and unary `-`) and `t: Ord` (Int, Float
  or String, required by `+` and `< <= > >=`; `Num` implies `Ord`).
  A number literal has one fixed type: `2` is `Int` and `2.0` is `Float`. A body generic over `Num` therefore combines
  its parameters and never a literal: `x + x`, not `x * 2`. Unannotated, `fn twice(x) { x * 2 }` infers
  `fn twice(x: Int) -> Int`; annotated `where t: Num`, the same body is a compile error.
  There are no traits, and a type cannot declare itself a member of `Num` / `Ord`. Without annotations, constraints are
  inferred. With an annotation that uses type variables, every constraint the body uses must be listed in `where`, and
  call sites check arguments against `where`. A type variable in `where` must appear in the parameter or return types.
- The tuple index `t.N` requires `t` to be known as a tuple once the function body is inferred; otherwise it is a
  compile error. A parameter must spell out the tuple shape, while element types can be left to inference:
  `fn second(p: (_, _)) { p.1 }` infers `fn second(p: (a, b)) -> b`.

### 4.2 Entry point

```tody
import std/io
import std/process

pub fn main() {
    io.println("bye")
    process.exit(3)
}
```

`main` has no parameters; on normal completion the exit code is 0. Use `process.exit` for a non-zero exit code. `main`
can also return `Result`, which allows `?` (§7) directly inside it: on `Ok` the exit code is 0; on `Err(e)` it prints
`error: ` followed by `e` as shown by `string.show` to standard error, and the exit code is 1.

```tody
import std/file
import std/io
import std/string

pub fn main() {
    let text = file.read("settings.json")?
    io.println(text.length())
    Ok(())
}
```

### 4.3 Constants

```tody
pub const MAX_RETRY = 3

const GREETING = "hello"

const NO_TAGS: [String] = []
```

The type is inferred from the right-hand side. When no unique type can be inferred (such as the empty list `[]`), an
annotation is required; the annotation cannot contain `_` or type variables (neither `[a]` nor `Option(b)` is allowed).
The right-hand side is any pure expression, evaluated once at program start.

### 4.4 Test blocks

```tody
import std/assert

fn double(n: Int) -> Int {
    n * 2
}

test "double doubles" {
    assert.eq(double(21), 42)
    assert.ok(double(0) == 0, "zero stays zero")
}
```

`tody test file.tody` runs the blocks in order and prints one line per block, `ok <name>` or `FAIL <name>: <message>`,
then a final line `<passed> passed, <failed> failed`. If any block fails, the exit code is 1. A failed assertion
panics; a panic fails its own block, and the blocks after it still run. Only a panic inside a C callback (§8) ends the
whole run, with exit code 1.

Test blocks are always type-checked; a broken test block makes `tody check` and `tody build` fail. Only `tody test`
compiles and runs test blocks; in that mode the file's own `main` is checked but not run. Other builds do not include
test code, and test blocks of imported modules never enter the program.

## 5. Expressions

Tody is an expression language: `if`, `case` and blocks have values; the value of a side-effecting expression is `()`.

Evaluation order is always left to right: first the callee, then each argument in turn. Both operands of an operator,
the receiver and arguments of a method call, the interpolations of a string, and the items of list, tuple and
record literals are evaluated in the order written. `and` / `or` short-circuit.

### 5.1 Bindings and blocks

```tody
import std/list

pub fn demo() -> Int {
    let x = 1
    let x = x + 1
    let xs: [Int] = [0, ..[x, 3]]
    let (a, b) = (x, 10)
    let area = {
        let w = 3
        w * 4
    }
    a + b + area + xs.length()
}
```

Bindings are immutable; to get a changed value, bind it to a new name. A `let` that reuses a name already in scope
shadows it: this compiles, with the warning `shadowed_variable`. A `let` is not the value of a block, so the last
line of a block must be an expression. Expressions before the last line must have type `Unit`, otherwise it is a
compile error; to discard a value, write `let _ = e`. The type of a statement is decided after the whole function body
is inferred, so types fixed by later lines count. A statement whose type is still not determined by any other use at
that point (such as `f()` on a parameter) has type `Unit`, so `f()` on its own line in a function body infers the
parameter as `f: fn() -> Unit`. `let (a, b) = e` destructures a tuple, and `let { x, y } = p` destructures a record
(patterns as in §6; add `..` when not all fields are listed). The list literal `[a, b, ..rest]` pushes the elements in
order onto the front of `rest`; `..rest` can appear only at the end. List literals, `..` and list patterns are syntax
and do not need `import std/list`.

### 5.2 if

```tody
import std/io

pub fn sign(n: Int) -> String {
    if n > 0 { "+" } else if n < 0 { "-" } else { "0" }
}

pub fn warn_if_big(n: Int) -> Unit {
    if n > 100 { io.println("big") }
}
```

Both branches have the same type; when the then branch is `Unit`, `else` can be omitted. `if` is a `case` on `Bool`.

### 5.3 case

```tody
import std/list

pub fn describe(xs: [Int]) -> String {
    case xs {
        [] -> "empty"
        [x] -> "one: #{x}"
        [x, ..rest] if x > 100 -> "big head then #{rest.length()} more"
        [_, ..rest] -> "#{rest.length() + 1} items"
    }
}
```

Arms are separated by newlines, not commas. An arm body is one expression; use a block `{ }` for several lines. Arms
are matched in order and the first match wins; when the guard is false, matching continues with the next arm. Arms
must be exhaustive (§6.2). To match several values at once, separate them with commas, and separate the arm patterns
with commas too. Writing a parenthesized tuple `case (a, b)` is a compile error:

```tody
pub fn fizzbuzz(n: Int) -> String {
    case n % 3, n % 5 {
        0, 0 -> "fizzbuzz"
        0, _ -> "fizz"
        _, 0 -> "buzz"
        _, _ -> "#{n}"
    }
}
```

In a multi-value arm, `|` binds more loosely than `,`: `|` separates whole-row patterns, so `Rock, Scissors | Paper,
Rock` means "`(Rock, Scissors)` or `(Paper, Rock)`", and each alternative must have as many patterns as there are
matched values. As with single-value or-patterns, alternatives cannot bind variables; exhaustiveness and reachability
checks are computed on each expanded row:

```tody
type Move { Rock, Paper, Scissors }

pub fn first_wins(a: Move, b: Move) -> Bool {
    case a, b {
        Rock, Scissors | Paper, Rock | Scissors, Paper -> true
        _, _ -> false
    }
}
```

### 5.4 lambda

```tody
import std/list

pub fn evens(xs: [Int]) -> [Int] {
    xs.filter(fn(x) { x % 2 == 0 })
}

pub fn make_adder(n: Int) -> fn(Int) -> Int {
    fn(x: Int) -> Int { x + n }
}
```

A lambda is `fn(params) { body }`. Parameter and return types can be omitted and are inferred from context; when
written, they take the same form as in top-level functions. A lambda captures its lexical environment.

### 5.5 Records: construction, fields, update

```tody
type Point = { x: Int, y: Int }

pub fn move_right(p: Point) -> Point {
    let q = { x: p.x + 1, y: p.y }
    { ..q, y: 0 }
}

fn norm(v: { x: Int, y: Int, .. }) -> Int {
    v.x * v.x + v.y * v.y
}
```

- `{` directly followed by `name:`, `name,` or `..` starts a record; otherwise it starts a block. Fields are separated
  by commas, may span lines, and a trailing comma is allowed. There is no empty record (use `()`).
- A field whose value is a variable of the same name can be written as the name alone: `{ name, age }` is
  `{ name: name, age: age }`, and likewise `{ ..p, age }`. With a single field, `{ name }` is a block whose value is
  `name`; write a single-field record as `{ name: name }`.
- `r.f` reads a field. `{ ..r, f: v }` copies the remaining fields of `r`: it can only replace existing fields, and
  their types do not change.
- The type `{ a: Int, b: String }` is closed (exactly these fields, regardless of order); `{ a: Int, .. }` is open (at
  least these fields); `{ a: Int, ..r }` names the rest so it can be passed through unchanged. The type of a literal is
  closed.
- Reading a field `x.f` of a value of unknown type infers `x` as the open record `{ f: T, .. }` (§4.1). Variants have no
  `.field` (§2.3).
- `==` compares structurally; records are shown as `{age: 3, name: "ann"}` (fields sorted by name).

### 5.6 Method calls

```tody
import std/string

pub fn normalize(s: String) -> String {
    s.trim().to_lower().replace(",", "")
}

fn tidy(s) {
    s.trim()
}
```

`x.f(a, b)` is `f(x, a, b)`. `f` is looked up among the top-level functions of the current module and the `pub`
functions of all imported modules; every function named `f` with a matching parameter count is a candidate, and no
module prefix is needed. With one candidate it is called directly, and it determines the type of `x` (`tidy` above
infers `fn tidy(s: String) -> String`). With several, the one whose first parameter accepts the type of `x` is chosen:
`xs.map(f)` is `list.map` on a list and `option.map` on an `Option`. If the type of `x` is not yet known at the call,
the choice waits until later uses in the function body determine it. If it is still undetermined at the end of the
function, or several candidates accept it, it is an error; write the type or a prefixed call. When `x` is a parameter,
the error gives the annotation for each candidate (`items: [_]` for `list.map`, `items: Option(_)` for `option.map`).
The module that defines `f` must be imported even if the value comes from another one: `d.get(k).unwrap_or(0)` needs
`import std/option`. When `x` is a module alias (`list.map(xs, f)`), it is an ordinary prefixed call. A function stored
in a field is called as `(r.f)(a)`.

Operations on values are written as method calls. The compiler warns when a prefixed call `m.f(x, ...)` can be rewritten
as `x.f(...)`. It does not warn when there is more than one candidate of that name and the type of `x` is not yet known
at the call (for example `dict.get(d, k)` on an unannotated parameter); there the prefix stands in for a type
annotation.

Nested calls read inside out, while a method chain reads in evaluation order. When three or more calls are nested
through their first argument and each one can be written as a method call, the compiler warns once at the outermost
call and shows the chain: `c(b(a(x), y))` becomes `x.a().b(y).c()`. A call counts when it is an unprefixed top-level
function whose method form resolves to that same function, or a prefixed call that the warning above already covers. A
local function value, a constructor or a call whose method form would be ambiguous ends the chain.

### 5.7 panic

```tody
pub fn head(xs: [Int]) -> Int {
    case xs {
        [x, .._] -> x
        [] -> panic("head of empty list")
    }
}
```

`panic(msg)` prints `panic at <file>:<line>: <msg>` to stderr and terminates the program with exit code 1 (dividing an
`Int` by zero or taking a remainder by zero terminates the same way, with `panic at <file>:<line>: division by zero`).
Its type is the bottom type, so it can appear wherever a value is needed. Use it only when an invariant that the type
system cannot express is broken. A statement after `panic` is a compile error.

A program cannot catch a panic. A failure that it should survive is a `Result` (§7).

## 6. Patterns

```
pattern ::= _                          wildcard
          | name                        binding
          | 42 | "s" | true             literal (Int, String, Bool)
          | Ctor | Ctor(p, ...)         constructor; mod.Ctor(p) across modules
          | (p, p, ...)                 tuple
          | { f: p, g, .. }             record; g is short for g: g, .. ignores the other fields
          | [] | [p, p] | [p, ..rest]   list; ..rest only at the end, rest may be _
          | p | p                       or-pattern; alternatives cannot bind variables; for multi-value case see §5.3
```

### 6.1 Examples

```tody
import std/string

type Msg { Text(body: String), Ping, Pong }

type Token = { kind: String, line: Int }

pub fn handle(m: Msg) -> String {
    case m {
        Ping | Pong -> "control"
        Text("") -> "empty"
        Text(body) if body.length() > 80 -> "long #{string.show(m)}"
        Text(body) -> body
    }
}

pub fn where_is(t: Token) -> String {
    case t {
        { kind: "eof", .. } -> "end"
        { kind, line } -> "#{kind} at #{line}"
    }
}
```

A record pattern without `..` must list every field.

### 6.2 Exhaustiveness

Missing any variant is the compile error `non_exhaustive_case`; the error gives an uncovered example (such as `Blue`
or `[_, _, ..]`). Arms with a guard do not count toward coverage; the guard `if true` is the same as no guard. An arm fully covered by earlier arms is the error
`unreachable_pattern`.

## 7. Error handling

There are no exceptions. Failures are values: `Option(a)` means a value may be absent, and `Result(a, e)` means an
operation may fail with a reason. Failure values are constructed as `Err("divide by zero")` and `None`, and consumed
with `case` (§5.3, §11 item 7) or `?`.

```tody
import std/string
import std/list
import std/option

pub fn parse_pair(s: String) -> Result(Int, String) {
    let a = s.split(",").first().ok_or("empty input")?
    let x = a.parse_int().ok_or("not a number: #{a}")?
    if x == 0 { Err("zero") } else { Ok(100 / x) }
}

pub fn first_even(xs: [Int]) -> Option(Int) {
    let x = xs.find(fn(n) { n % 2 == 0 })?
    Some(x * 10)
}
```

Rules for `e?`:

- `e: Result(a, err)` in a function returning `Result(_, err)`: `Ok(v)` yields `v`; `Err(x)` makes the function return
  `Err(x)` immediately.
- `e: Option(a)` in a function returning `Option(_)`: `Some(v)` yields `v`; `None` makes the function return `None`
  immediately.
- Mixing the two container kinds is a compile error; convert first with `option.ok_or` / `result.ok`.
- `?` applies to the nearest function body, including a lambda.
- `?` also works in a `main` that returns `Result`; `Err` is printed to standard error and the program exits with code 1
  (§4.2).

## 8. FFI

```tody
import std/bytes

extern "sqlite3" fn sqlite3_open(path: String, out: Bytes) -> CInt

extern "sqlite3" fn sqlite3_close(db: Ptr) -> CInt

extern "c" fn strlen(s: String) -> Int

extern "c" fn qsort(base: Bytes, n: Int, size: Int, cmp: fn(Ptr, Ptr) -> CInt) -> Unit

pub fn open_memory_db() -> Result(Ptr, String) {
    let slot = bytes.new(8)
    if sqlite3_open(":memory:", slot) != 0 {
        Err("open failed")
    } else {
        Ok(bytes.read_ptr(slot, 0))
    }
}
```

- The only form is `extern "library" fn name(param: type, ...) -> return_type`. The Tody function name is the C symbol
  name. `pub` may be added. The library name has three forms; the first two are written the same on Linux and macOS:
  - `"c"`: the platform's C runtime, libc and libm on Linux, libSystem on macOS.
  - A short name such as `"sqlite3"`: looked up per platform. On Linux, `libsqlite3.so`, then `libsqlite3.so.*` in
    common library directories; on macOS, `libsqlite3.dylib`, then `/opt/homebrew/lib` and `/usr/local/lib`.
  - A name containing `.` or `/` is a file name, passed unchanged to the dynamic linker, for pinning a version, such
    as `"libsqlite3.so.0"`.
- For a C variadic function, `..` in the parameter list separates the fixed parameters from the variadic ones:
  `extern "c" fn open(path: String, flags: CInt, .., mode: CInt) -> CInt`. `..` appears at most once, with at least one
  parameter on each side. The parameters after it are written with names and types as usual, and every call passes
  that number and those types; to use several argument counts for one function, bind it in separate modules. `..` is
  allowed only in `extern "library" fn`; ordinary functions take a variable number of arguments as a list. Variadic
  functions such as `open`, `openat`, `fcntl`, `ioctl`, the `printf` family and the `execl` family must be declared
  this way: a fixed-arity binding compiles, but on Apple Silicon variadic arguments go on the stack, and the wrong
  values are passed silently.
- All parameter and return types are required; they determine marshalling. A C `int` (including an `int` in a
  callback) must be written `CInt`: on aarch64 the upper 32 bits of an `int` return value are undefined, and `Int`
  would read `-1` as `4294967295`.

| Tody type | C side | Notes |
|---|---|---|
| `Int` | `int64_t` / `ptrdiff_t` | Panics outside the 64-bit range |
| `CInt` | `int` | Only in extern signatures; it is `Int` on the Tody side; sign-extended from 32 bits; an argument outside the 32-bit range panics |
| `Float` | `double` | |
| `Bool` | `int` (0/1) | |
| `String` | `const char*` | A NUL is appended to arguments; a return value is copied into a new String |
| `Bytes` | `uint8_t*` | Points to the first byte of the buffer; C may write to it; used for out-parameters and structs; valid only during the call; parameters only |
| `Ptr` | `void*` | A raw address returned by C; Tody can only pass it back, compare it, and read or write through `std/bytes` (`read_ptr` / `from_ptr` / `ptr_string`) |
| `Foreign` | `void*` | Opaque handle; Tody can neither read nor construct it, only pass it between externs |
| `fn(...) -> r` | function pointer | A closure argument is wrapped as a C-callable callback, valid only during this call |
| `Unit` return | `void` | |

- `extern fn name(param: type) -> return_type = "module:procedure"` (no library name, with `=`) binds a procedure in the
  Chez runtime. Its signature is not checked. Only the standard library and the compiler itself may use this form; in
  any other module it is a compile error. Calls into C libraries always use the single form above.
- There is no `unsafe`, no raw memory access, no inline assembly and no attributes. C structs are read and written
  through `Bytes` at offsets.
- Memory allocated by C is freed explicitly through an extern declared for the matching free function; Tody does not
  free `Ptr` or `Foreign` automatically.
- An extern runs on the program's only thread, so a C function that waits (a database query, a sleep, a blocking read)
  blocks the program until it returns.
- A shared library is loaded on the first call to one of its externs (the C runtime is loaded first). A missing
  library or symbol panics; for a short name that is not found, the message is
  `cannot load shared library "name": not found on this system`.
- Platform differences such as struct layouts and constant values go into platform files (§3): `name_linux.tody` and
  `name_macos.tody` export the same interface, and `import name` makes the compiler pick one by platform.

## 9. Standard library overview

The specification covers 11 modules; the signature list is in `docs/std-surface.md`. Functions that take a collection
always take it as the first parameter, so they are called as methods (§5.6): `xs.map(f)`, `d.get(k)`,
`["a", "b"].join(", ")` (gives `"a, b"`). A name such as `list.map` below says which module defines the function; a call
is written with the prefix when there is no value to call it on: `list.range(1, 4)`, `dict.new()`.

| Module | Main functions |
|---|---|
| `std/io` | `println` `print` `eprintln` `eprint` `read_line` `read_all` |
| `std/string` | `length` `char_at` `chars` `substring` `split` `join` `trim` `contains` `starts_with` `ends_with` `index_of` `replace` `repeat` `to_upper` `to_lower` `parse_int` `parse_float` `show` `compare` |
| `std/list` | `length` `is_empty` `first` `get` `append` `reverse` `take` `drop` `map` `filter` `fold` `each` `any` `all` `find` `contains` `range` `sum` `max` `min` `flat_map` `concat` `zip` `sort_by` |
| `std/dict` | `new` `insert` `get` `has_key` `delete` `length` `keys` `values` `to_list` `from_list` `merge` `map_values` `filter` |
| `std/option` | `is_some` `map` `flat_map` `unwrap_or` `unwrap` `expect` `filter` `or_else` `fold` `ok_or` |
| `std/result` | `is_ok` `map` `map_err` `flat_map` `unwrap_or` `unwrap` `expect` `fold` `ok` `err` `context` |
| `std/math` | `PI` `E` `abs` `min` `max` `pow` `sqrt` `floor` `ceil` `round` `to_int` `to_float` `bit_and` `bit_or` `bit_xor` `shift_left` `shift_right` |
| `std/file` | `read` `write` `append` `exists` `is_dir` `delete` `mkdir` `list_dir` `rename` `copy` |
| `std/process` | `args` `exit` `env` `run` `pid` |
| `std/time` | `now_ms` `now_s` `monotonic_ms` `sleep_ms` |
| `std/json` | `type Json` `decode` `encode` `get` `get_str` `get_int` `get_float` `get_bool` `get_array` `path` `path_str` `path_int` `path_bool` `set` `delete` `set_path` |

Functions that return `Option` / `Result` (all other functions return values directly; see §7 for `?` and `case`):

- `Option`: `io.read_line` `string.char_at` `string.index_of` `string.parse_int` `string.parse_float`
  `list.first` `list.get` `list.find` `list.max` `list.min` `dict.get` `process.env` `option.map` `option.flat_map`
  `option.filter` `option.or_else` `result.ok` `result.err`, and all of `json.get*` / `json.path*`.
- `Result(_, String)`: `file.read` `file.write` `file.append` `file.delete` `file.mkdir` `file.list_dir`
  `file.rename` `file.copy` `process.run` `json.decode`. `result.context` returns `Result(a, String)`; `option.ok_or`
  and `result.map` / `map_err` / `flat_map` return a `Result` with the error type given by the caller.

`std/assert` is used only in `test` blocks: `eq(actual, expected)`, `ne(actual, expected)`, `ok(cond, msg)`.
The second tier (`bytes`, `set`, `array`, `regex`, `sqlite`, etc.) is outside the scope of this document.

## 10. Complete example

Counts the most frequent words in a file. Covers record types, `case`, `?`, method calls, lambdas, interpolation, `if`
without else, and `test` blocks.

```tody
import std/io
import std/string
import std/list
import std/dict
import std/option
import std/result
import std/file
import std/process
import std/assert

type Config = { path: String, top: Int }

type Entry = { word: String, count: Int }

fn parse_args(args: [String]) -> Result(Config, String) {
    case args {
        [path] -> Ok({ path: path, top: 10 })
        [path, n] -> {
            let top = n.parse_int().ok_or("not a number: #{n}")?
            Ok({ path: path, top: top })
        }
        _ -> Err("usage: wordfreq FILE [TOP]")
    }
}

fn count_words(text: String) -> dict.Dict(String, Int) {
    text.to_lower()
        .split(" ")
        .filter(fn(w) { w != "" })
        .fold(dict.new(), fn(acc, w) { acc.insert(w, acc.get(w).unwrap_or(0) + 1) })
}

fn top_entries(counts: dict.Dict(String, Int), n: Int) -> [Entry] {
    counts.to_list()
        .map(fn(kv) { { word: kv.0, count: kv.1 } })
        .sort_by(fn(a, b) { a.count > b.count })
        .take(n)
}

fn report(entries: [Entry]) -> Unit {
    entries.each(fn(e) {
        let pad = " ".repeat(12 - e.word.length())
        io.println(e.word + pad + "#{e.count}")
    })
}

fn run(config: Config) -> Result(Unit, String) {
    let text = file.read(config.path)?
    let entries = top_entries(count_words(text), config.top)
    if entries.is_empty() { io.println("no words") }
    report(entries)
    Ok(())
}

pub fn main() {
    case parse_args(process.args()).flat_map(run) {
        Ok(()) -> ()
        Err(msg) -> {
            io.eprintln(msg)
            process.exit(1)
        }
    }
}

test "count_words ignores case" {
    let counts = count_words("A a b")
    assert.eq(counts.get("a").unwrap_or(0), 2)
}
```

## 11. Common mistakes and fixes

Each item gives the wrong form first and then the right form. The quoted lines are the compiler's hint messages, which
appear verbatim in the error output. The code blocks in this section contain intentionally wrong code and are marked
`tody-fix`: a form marked `// wrong` (with the unmarked continuation lines after it) must fail when compiled on its
own, and every quoted line must be reported verbatim by one of the wrong forms; a form marked `// right` must pass the
check. `scripts/check-doc-blocks.sh` checks each form separately, after placing it in a function that declares
`n: Int`, `done: Bool`, `total: Int`, `color: Color` and `xs: [Int]` (forms starting with `fn` or `import` go at the
top level).

**1. Constructor with a type prefix**
```tody-fix
let x = Option.Some(1)      // wrong
let x = Some(1)             // right
```
> `Option` is a type, not a module. Constructors are referenced by bare name: write `Some(1)`.
**2. Comma after a case arm**
```tody-fix
case n { 0 -> "zero", _ -> "other" }        // wrong
case n {                                    // right
    0 -> "zero"
    _ -> "other"
}
```
> unexpected `,` after a case arm. Arms are separated by newlines, not commas.
**3. Negation with `not`**
```tody-fix
if not done { "wait" } else { "go" }     // wrong
if !done { "wait" } else { "go" }        // right
```
> unknown name `not`. Logical negation is `!`; conjunction and disjunction are `and` / `or`.
**4. Concatenating strings with `<>`, or adding a non-String to a string**
```tody-fix
let s = "count: " <> n       // wrong
let s = "count: " + n        // wrong: Int cannot be added to a String
let s = "count: #{n}"        // right
```
> unknown operator `<>`; strings are concatenated with `+`.
> cannot add `String` and `Int`. Use interpolation `"count: #{n}"` or `string.show(n)`.
**5. Writing `return`**
```tody-fix
fn double(n: Int) -> Int { return n * 2 }    // wrong
fn double(n: Int) -> Int { n * 2 }           // right
```
> `return` is not a keyword; the last expression of a function body is its value.
**6. Assigning to a variable**
```tody-fix
total = total + 1            // wrong
let total = total + 1        // right
```
> bindings are immutable; `total = ...` is not an assignment. Shadow it with `let total = ...`, or thread the value through a recursive call.
**7. Non-exhaustive case**
```tody-fix
case color {                            // wrong: Blue is missing
    Red -> 0
    Green -> 1
}
case color {                            // right
    Red -> 0
    Green -> 1
    Blue -> 2
}
```
> error[non_exhaustive_case]: `case` on `Color` does not cover `Blue`. Add an arm for it.
**8. `?` in a function that does not return Result/Option**
```tody-fix
fn read_count(path: String) -> Int { file.read(path)?.length() }                  // wrong
fn read_count(path: String) -> Result(Int, String) { Ok(file.read(path)?.length()) }  // right
```
> `?` used in a function returning `Int`; `?` requires the enclosing function to return `Result(_, String)`. Change the return type or handle the value with `case`.
**9. Selective import, or calling a library function by bare name**
```tody-fix
import std/list.{map}                   // wrong
let ys = map(xs, fn(x) { x + 1 })       // wrong
import std/list                         // right
let ys = xs.map(fn(x) { x + 1 })        // right
```
> selective import is not supported. Write `import std/list` and call `list.map(...)`.
**10. `for` / `while` loops**
```tody-fix
for x in xs { io.println(x) }           // wrong
xs.each(fn(x) { io.println(x) })        // right
```
> `for` is not a keyword. Iterate with `list.each`, `list.map`, `list.fold`, or a recursive function.
**11. Discarding a non-Unit value**
```tody-fix
xs.map(fn(x) { x * 2 })                 // wrong
io.println(xs)
let doubled = xs.map(fn(x) { x * 2 })   // right
io.println(doubled)
```
> unused value of type `[Int]`; use it, or discard it with `let _ = ...`
