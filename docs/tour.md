# A Tour of Tody

This tour teaches Tody in short lessons. Each lesson explains one idea and shows one complete program with its
output. [SPEC.md](../SPEC.md) is the authority on every rule; lesson headings name the matching SPEC section.

To try a program on your own machine, save it to a file and run `tody run FILE`. Every program in this document is
compiled and run by `scripts/check-doc-blocks.sh`, which compares its output with the output shown.

## Basics

### Hello, world (SPEC §4.2)

Every program starts at `main`. It takes no parameters and has no return type.

Library functions are called with the module prefix: `import std/io` brings in the module, and `io.println` prints
any value followed by a newline.

```tody
import std/io

pub fn main() {
    io.println("Hello, Tody!")
}
```

```output
Hello, Tody!
```

`tody run` compiles the program and runs it. The result is cached by source, so unchanged source does not
recompile. `tody build hello.tody -o hello` produces a native executable, and `tody check FILE` only type-checks:
the file and the local modules it imports, so a program that checks also builds.

### Let bindings (SPEC §5.1)

`let` gives a name to a value. Bindings are immutable: to get a changed value, bind a new name.

A type annotation after the name is optional. The compiler infers the type from the value.

```tody
import std/io

pub fn main() {
    let name = "Tody"
    let year: Int = 2026
    io.println(name)
    io.println(year)

    let next_year = year + 1
    io.println(next_year)
}
```

```output
Tody
2026
2027
```

A second `let` with the same name shadows the first; it is not an assignment. The compiler accepts it but warns,
since a new name is clearer. It also warns about unused variables; a name that starts with `_` is unused on purpose
and gets no warning.

### Numbers (SPEC §1.3, §1.4)

`Int` has arbitrary precision and never overflows. `Float` is a 64-bit IEEE double, and a float literal needs
digits on both sides of the point: `1.0`, not `1.`.

- `/` on `Int` truncates toward zero. `%` is defined only on `Int`; the remainder takes the sign of the dividend.
  The `Float` remainder is `math.fmod`.
- `+ - * /` never mix `Int` and `Float`. Convert first with `to_float()` or `math.round`.
- Integer literals accept `_` separators and `0x`, `0b`, `0o` prefixes.

```tody
import std/io
import std/math

pub fn main() {
    io.println(123456789012345678901234567890 * 10)
    io.println(7 / 2)
    io.println(-7 / 2)
    io.println(-7 % 3)
    io.println(2.0 / 3.0)
    io.println(1_000_000 + 0xFF)
    io.println(3.to_float() * 1.5)
    io.println(math.round(2.5))
}
```

```output
1234567890123456789012345678900
3
-3
-1
0.6666666666666666
1000255
4.5
3
```

Dividing an `Int` by zero panics.

### Strings (SPEC §1.3)

A `String` is a sequence of characters. Indexes and lengths count characters, not bytes. There is no character
type: one character is a `String` of length 1.

`+` joins two strings. Escapes are `\n` `\t` `\"` `\\` `\#`. A string in backquotes may span lines and holds
`"` with no escape.

```tody
import std/io
import std/string

pub fn main() {
    let name = "Tody"
    io.println("Hello, " + name + "!")
    io.println("héllo".length())
    io.println("a \"quoted\" word")
    io.println(`say "hi"
on two lines`)
    io.println(name.char_at(0))
    io.println(name.to_upper())
}
```

```output
Hello, Tody!
5
a "quoted" word
say "hi"
on two lines
Some("T")
TODY
```

`char_at` returns an `Option` because the index may be out of range. The Errors chapter covers `Option`.

### Bools and comparisons (SPEC §1.4)

`Bool` has two values, `true` and `false`. The logical operators are the words `and` and `or`, and `!` negates.
`and` and `or` short-circuit. `&&` and `||` are compile errors.

`==` and `!=` compare any two values of the same type structurally. `< <= > >=` work on `Int`, `Float` and
`String` (by code point).

```tody
import std/io

pub fn main() {
    let warm = 22 > 18
    io.println(warm and !false)
    io.println(warm or 1 / 0 == 0)
    io.println("apple" < "banana")
    io.println([1, 2] == [1, 2])
    io.println((1, "a") != (1, "b"))
}
```

```output
true
true
true
true
true
```

`warm or 1 / 0 == 0` does not divide by zero: `or` stops at the first `true`.

### Tuples (SPEC §2.1, §5.1)

A tuple groups a fixed number of values of any types. Read an element with `t.0`, `t.1`, and so on. A tuple has at
least two elements.

`let (a, b) = t` destructures a tuple into names. A function can return several values as a tuple.

```tody
import std/io

fn divmod(a: Int, b: Int) -> (Int, Int) {
    (a / b, a % b)
}

fn second(p: (_, _)) {
    p.1
}

pub fn main() {
    let pair = ("Tody", 2026)
    io.println(pair.0)
    io.println(pair.1 + 1)
    let (q, r) = divmod(17, 5)
    io.println("17 = 5 * #{q} + #{r}")
    io.println(second((true, "yes")))
}
```

```output
Tody
2027
17 = 5 * 3 + 2
yes
```

A parameter used with `.1` must spell out the tuple shape, `(_, _)`. The element types can still be inferred.

### Interpolation (SPEC §1.3)

`#{...}` inside a string interpolates an expression. Any expression works, and its value is turned into text with
`string.show`, with no import needed.

A top-level `String` is inserted as is. A `String` nested in a list, tuple or constructor is quoted. Write `\#{` for
a literal `#{`.

```tody
import std/io

pub fn main() {
    let p = { x: 3, y: -4 }
    let items = [1, 2, 3]
    let d = "dist2 = #{p.x * p.x + p.y * p.y}"
    io.println("(#{p.x}, #{p.y}): #{d}")
    io.println("#{items}, #{3 > 2} and #{Some(1.5)}")
    io.println("#{["a"]} and #{Some("x")}")
    io.println("literal: \#{p.x}")
}
```

```output
(3, -4): dist2 = 25
[1, 2, 3], true and Some(1.5)
["a"] and Some("x")
literal: #{p.x}
```

### Lists (SPEC §2.1, §5.1)

`[T]` is a list of values of one type. It is a cons list: adding or taking one element at the head with
`[x, ..rest]` is O(1), while `get` and `length` are O(n).

List literals and `..` are syntax. The functions that work on lists live in `std/list`.

```tody
import std/io
import std/list

pub fn main() {
    let xs = [3, 1, 4]
    let ys = [9, 2, ..xs]
    io.println(ys)
    io.println(ys.length())
    io.println(xs.get(1))
    io.println(xs.get(10))
    io.println(ys.reverse())
    io.println(xs)
}
```

```output
[9, 2, 3, 1, 4]
5
Some(1)
None
[4, 1, 3, 2, 9]
[3, 1, 4]
```

Lists are immutable, so `ys` shares `xs` instead of copying it. To build a list at the tail, add to the head and
call `reverse` at the end.

### Constants (SPEC §4.3)

`const` names a value at the top level of a module. The right-hand side is a pure expression, evaluated once when
the program starts.

The type is inferred. When no single type can be inferred, as for the empty list, write it.

```tody
import std/io

const MAX_RETRY = 3

const GREETING = "hello"

const NO_TAGS: [String] = []

pub fn main() {
    io.println("#{GREETING}, #{MAX_RETRY} retries")
    io.println(NO_TAGS)
}
```

```output
hello, 3 retries
[]
```

### Blocks (SPEC §5.1)

A block `{ ... }` is an expression. Its value is its last line, so a block can compute a value with local names.

Every line before the last must have type `Unit`. A value cannot be dropped silently: `xs.map(f)` on a line of its
own is a compile error. To discard a value on purpose, write `let _ = e`.

```tody
import std/io
import std/list

pub fn main() {
    let area = {
        let w = 3
        let h = 4
        w * h
    }
    io.println(area)
    let _ = [1, 2, 3].map(fn(x) { x * 2 })
    io.println("discarded on purpose")
}
```

```output
12
discarded on purpose
```

A `let` is not a value, so the last line of a block must be an expression.

## Functions

### Functions (SPEC §4.1)

`fn name(params) -> type { body }` declares a function. The last expression of the body is the return value. There
is no `return`.

Declaration order does not matter: `main` can call a function declared below it. `pub` makes a function visible to
other modules.

```tody
import std/io

fn square(n: Int) -> Int {
    n * n
}

pub fn main() {
    io.println(square(12))
    io.println(cube(3))
}

fn cube(n: Int) -> Int {
    n * square(n)
}
```

```output
144
27
```

### Recursion and tail calls (SPEC §2.5)

Tody has no loops. Repetition is recursion. Tail calls use no stack, so a tail-recursive function runs as a loop,
here one million calls deep.

Functions can be mutually recursive. Non-tail recursion is limited only by memory; there is no fixed-size stack.

```tody
import std/io

fn sum_to(n: Int, acc: Int) -> Int {
    if n == 0 { acc } else { sum_to(n - 1, acc + n) }
}

fn is_even(n: Int) -> Bool {
    if n == 0 { true } else { is_odd(n - 1) }
}

fn is_odd(n: Int) -> Bool {
    if n == 0 { false } else { is_even(n - 1) }
}

pub fn main() {
    io.println(sum_to(1000000, 0))
    io.println(is_even(10))
    io.println(is_odd(7))
}
```

```output
500000500000
true
true
```

### Type inference (SPEC §4.1)

Parameter and return types can be omitted. The compiler infers them from the function body alone, never from the
callers. `tody sig FILE` prints the inferred signatures.

When the body only compares or adds, the function becomes generic with a constraint. There are two: `Ord` (Int,
Float or String) and `Num` (Int or Float). `tody sig` shows `larger` below as
`fn larger(x: a, y: a) -> a where a: Ord`.

```tody
import std/io

fn larger(x, y) {
    if x >= y { x } else { y }
}

fn double(x: t) -> t where t: Num {
    x + x
}

fn label(n) {
    if n > 0 { "positive" } else { "not positive" }
}

pub fn main() {
    io.println(larger(3, 7))
    io.println(larger("pear", "apple"))
    io.println(larger(2.5, 1.0))
    io.println(double(21))
    io.println(label(-1))
}
```

```output
7
pear
2.5
42
not positive
```

With an annotation that uses type variables, list every constraint in `where`. A lowercase name in a type is a
type variable; there is no `forall`.

### Anonymous functions (SPEC §5.4)

A lambda is written `fn(params) { body }`. Its types are inferred from context, or written as in a top-level
function. A lambda captures the variables of the enclosing scope.

Functions are values: they can be passed as arguments, returned, and stored in variables.

```tody
import std/io
import std/list

fn make_label(prefix: String) -> fn(Int) -> String {
    fn(n) { "#{prefix}-#{n}" }
}

fn twice(f: fn(Int) -> Int, x: Int) -> Int {
    f(f(x))
}

pub fn main() {
    let label = make_label("item")
    io.println([1, 2, 3].map(label))
    io.println(twice(fn(x) { x * 3 }, 5))
    let limit = 3
    io.println([5, 2, 7].filter(fn(x) { x > limit }))
    let add: fn(Int, Int) -> Int = fn(a, b) { a + b }
    io.println(add)
}
```

```output
["item-1", "item-2", "item-3"]
45
[5, 7]
<fn/2>
```

### Method calls (SPEC §5.6)

`x.f(a)` means `f(x, a)`. `f` is looked up in this module and in every imported module, with no prefix. Operations
on values are written this way, so calls chain from left to right.

When several functions share a name, the type of `x` picks one: `w.length()` is `string.length` on a string and
`list.length` on a list. `text.trim()` can only be `string.trim`, so `long_words` infers a `String` parameter
without annotations.

```tody
import std/io
import std/list
import std/option
import std/string

fn long_words(text) {
    let words = text.trim().to_lower().split(" ")
    words.filter(fn(w) { w.length() > 3 })
}

pub fn main() {
    let text = "  The quick brown fox jumps high  "
    let words = long_words(text)
    io.println(words.map(string.to_upper).join("-"))
    io.println(words.length())
    io.println(Some(4).map(fn(n) { n * 2 }))
}
```

```output
QUICK-BROWN-JUMPS-HIGH
4
Some(8)
```

A line that starts with `.` continues the previous line. The compiler warns when a prefixed call such as
`list.length(xs)` could be written as `xs.length()`.

## Control flow

### if (SPEC §5.2)

`if` is an expression: both branches have the same type, and the whole `if` has that value. `else if` chains
conditions. `else` must be on the same line as the `}` before it.

When the then branch is `Unit`, `else` can be omitted.

```tody
import std/io

fn sign(n: Int) -> Int {
    if n > 0 { 1 } else if n < 0 { -1 } else { 0 }
}

pub fn main() {
    io.println(sign(-3))
    io.println(sign(0))
    let temp = 25
    if temp > 20 { io.println("no coat today") }
}
```

```output
-1
0
no coat today
```

### case (SPEC §5.3)

`case` matches a value against patterns, tried in order. Arms are separated by lines, not commas. The first
matching arm wins.

- `200 | 204` is an or-pattern: either value matches.
- A name binds the value; `_` matches anything and binds nothing.
- `if` after a pattern is a guard. When it is false, matching goes on with the next arm.

```tody
import std/io

fn http_class(code: Int) -> String {
    case code {
        200 | 204 -> "ok"
        404 -> "not found"
        c if c >= 500 -> "server error #{c}"
        _ -> "other"
    }
}

pub fn main() {
    io.println(http_class(204))
    io.println(http_class(404))
    io.println(http_class(503))
    io.println(http_class(302))
}
```

```output
ok
not found
server error 503
other
```

An arm body is one expression; use a block `{ }` for several lines. The arms must cover every case.

### Matching several values (SPEC §5.3)

`case a, b { x, y -> ... }` matches several values at once, with one pattern per value in each arm. Writing a
parenthesized tuple `case (a, b)` is a compile error.

In such an arm, `|` separates whole rows: `Rock, Scissors | Paper, Rock` means either pair.

```tody
import std/io
import std/list

type Move { Rock, Paper, Scissors }

fn fizzbuzz(n: Int) -> String {
    case n % 3, n % 5 {
        0, 0 -> "FizzBuzz"
        0, _ -> "Fizz"
        _, 0 -> "Buzz"
        _, _ -> "#{n}"
    }
}

fn first_wins(a: Move, b: Move) -> Bool {
    case a, b {
        Rock, Scissors | Paper, Rock -> true
        Scissors, Paper -> true
        _, _ -> false
    }
}

pub fn main() {
    io.println(list.range(9, 16).map(fizzbuzz))
    io.println(first_wins(Paper, Rock))
}
```

```output
["Fizz", "Buzz", "11", "Fizz", "13", "14", "FizzBuzz"]
true
```

### List patterns (SPEC §6)

`[]` matches the empty list, `[x]` a list of one, and `[x, ..rest]` a list with a head and a tail. `..rest` can
appear only at the end, and `rest` may be `_`.

Recursion over a list is a `case` with one arm for the empty list and one for the rest. `[a, b, ..rest]` matches a
list of at least two elements.

```tody
import std/io
import std/list

fn total(xs: [Int]) -> Int {
    case xs {
        [] -> 0
        [x, ..rest] -> x + total(rest)
    }
}

fn describe(xs: [Int]) -> String {
    case xs {
        [] -> "empty"
        [x] -> "one: #{x}"
        [x, .._] if x > 100 -> "big head #{x}"
        [_, ..rest] -> "#{rest.length() + 1} items"
    }
}

pub fn main() {
    io.println(total([3, 1, 4, 1, 5]))
    io.println(describe([7]))
    io.println(describe([500, 1, 2]))
}
```

```output
14
one: 7
big head 500
```

## Data types

### Records (SPEC §2.2, §5.5)

A record is a set of named fields, written `{ field: value }`. `r.field` reads a field.

`type User = { ... }` only gives the record type a name: records with the same fields and field types are the same
type. `==` compares structurally, and field order does not matter.

```tody
import std/io

type User = { name: String, age: Int, admin: Bool }

fn describe(u: User) -> String {
    let role = if u.admin { "admin" } else { "user" }
    "#{u.name} (#{u.age}, #{role})"
}

pub fn main() {
    let ada = { name: "Ada", age: 36, admin: false }
    io.println(describe(ada))
    let other = { admin: false, age: 36, name: "Ada" }
    io.println(ada == other)
    io.println(ada)
}
```

```output
Ada (36, user)
true
{admin: false, age: 36, name: "Ada"}
```

A record is shown with its fields sorted by name. Record types cannot be recursive; use custom types for recursive
data.

### Record update (SPEC §5.5)

`{ ..r, field: value }` copies a record and replaces some fields. It can only replace existing fields, and their
types stay the same. The original record does not change.

A field whose value is a variable of the same name can be written as the name alone: `{ name, age }`. A `let` with
a record pattern takes fields apart.

```tody
import std/io

pub fn main() {
    let ada = { name: "Ada", age: 36, admin: false }
    let older = { ..ada, age: ada.age + 1 }
    let boss = { ..older, admin: true }
    io.println(boss)
    io.println(ada.age)

    let name = "Bo"
    let age = 7
    let bo = { name, age }
    let { name: n, .. } = bo
    io.println("#{n} is #{bo.age}")
}
```

```output
{admin: true, age: 37, name: "Ada"}
36
Bo is 7
```

A record pattern without `..` must list every field. With a single field, `{ name }` is a block whose value is
`name`; write `{ name: name }`.

### Open records (SPEC §4.1, §5.5)

A function that reads `p.name` on an unannotated parameter accepts any record with at least a `name` field.
`tody sig` shows `fn greet(p: {name: String, ..a}) -> String`.

In a type, `{ x: Int, .. }` is open (at least these fields) and `{ x: Int }` is closed (exactly these fields).
Record patterns use `..` the same way.

```tody
import std/io

fn greet(p) {
    "hi " + p.name
}

fn norm(v: { x: Int, y: Int, .. }) -> Int {
    v.x * v.x + v.y * v.y
}

fn where_is(t: { kind: String, line: Int }) -> String {
    case t {
        { kind: "eof", .. } -> "end"
        { kind, line } -> "#{kind} at #{line}"
    }
}

pub fn main() {
    io.println(greet({ name: "Bo", pet: "cat" }))
    io.println(greet({ name: "Cy", age: 4 }))
    io.println(norm({ x: 3, y: 4, label: "p" }))
    io.println(where_is({ kind: "ident", line: 3 }))
    io.println(where_is({ kind: "eof", line: 9 }))
}
```

```output
hi Bo
hi Cy
25
ident at 3
end
```

### Custom types (SPEC §2.3)

`type Name { ... }` declares a type with several variants. Each variant is a constructor, used by its bare name.
A variant with no fields is a plain value, such as `Red`. Fields are passed by position.

`case` is the only way to read the fields of a variant; there is no `.field` on variants.

```tody
import std/io
import std/list

type Color { Red, Green, Blue }

type Shape {
    Circle(radius: Float)
    Rect(w: Float, h: Float)
    Triangle(base: Float, height: Float)
}

fn area(s: Shape) -> Float {
    case s {
        Circle(r) -> 3.0 * r * r
        Rect(w, h) -> w * h
        Triangle(b, h) -> b * h / 2.0
    }
}

pub fn main() {
    let tri = Triangle(4.0, 5.0)
    let shapes = [Circle(1.0), Rect(2.0, 3.0), tri]
    io.println(shapes.map(area))
    io.println([Red, Blue])
    io.println(Rect(2.0, 3.0))
}
```

```output
[3.0, 6.0, 10.0]
[Red, Blue]
Rect(2.0, 3.0)
```

Field names are documentation only: `Rect(w: 2.0, h: 1.0)` is a compile error. Constructor names must be unique
within a module.

### Exhaustive matching (SPEC §6.2)

A `case` must cover every possible value. Delete the `Ping | Pong` arm below and `tody check` reports
`non_exhaustive_case` with `Ping` as the missing example.

Arms with a guard do not count toward coverage. An arm that earlier arms already cover is the error
`unreachable_pattern`. Patterns nest: `Text("")` matches a `Text` holding the empty string.

```tody
import std/io
import std/list

type Msg { Text(body: String), Ping, Pong }

fn handle(m: Msg) -> String {
    case m {
        Ping | Pong -> "control"
        Text("") -> "empty"
        Text(body) -> body
    }
}

pub fn main() {
    let msgs = [Ping, Text(""), Text("hi")]
    io.println(msgs.map(handle))
    io.println(handle(Pong))
}
```

```output
["control", "empty", "hi"]
control
```

### Generic types (SPEC §2.3, §2.4)

A type can take type parameters, such as `a` in `Tree(a)`. The variant `Node` refers to `Tree(a)` itself, so the
type is recursive.

`to_list` takes a `Tree(a)`, so it works on a tree of any element type.

```tody
import std/io
import std/list

type Tree(a) {
    Leaf
    Node(left: Tree(a), value: a, right: Tree(a))
}

fn add(t: Tree(Int), x: Int) -> Tree(Int) {
    case t {
        Leaf -> Node(Leaf, x, Leaf)
        Node(l, v, r) if x < v -> Node(add(l, x), v, r)
        Node(l, v, r) -> Node(l, v, add(r, x))
    }
}

fn to_list(t: Tree(a)) -> [a] {
    case t {
        Leaf -> []
        Node(l, v, r) -> {
            let right = [v, ..to_list(r)]
            to_list(l).append(right)
        }
    }
}

pub fn main() {
    let tree = [5, 2, 8, 1, 9].fold(Leaf, add)
    io.println(to_list(tree))
    io.println(to_list(Node(Leaf, "only", Leaf)))
}
```

```output
[1, 2, 5, 8, 9]
["only"]
```

`type Pair(a) = (a, a)` is an alias: like `type User` for records, it names an existing type and expands to it.

## Errors

### Option (SPEC §2.1, §7)

Tody has no null and no exceptions. A value that may be absent has type `Option(a)`: either `Some(value)` or
`None`. Both constructors are predefined and need no import.

Functions that may find nothing return an `Option`, such as `list.find`, `list.get` and `string.parse_int`. Read it
with `case`, or give a default with `unwrap_or`.

```tody
import std/io
import std/list
import std/option
import std/string

fn describe(n: Option(Int)) -> String {
    case n {
        Some(x) -> "got #{x}"
        None -> "nothing"
    }
}

pub fn main() {
    let xs = [3, 8, 5]
    io.println(xs.find(fn(x) { x > 4 }))
    io.println(describe(xs.find(fn(x) { x > 10 })))
    io.println("42".parse_int().unwrap_or(0))
    io.println("forty".parse_int().unwrap_or(0))
}
```

```output
Some(8)
nothing
42
0
```

### Result (SPEC §7)

An operation that can fail with a reason returns `Result(a, e)`: either `Ok(value)` or `Err(reason)`. Failures are
ordinary values, made with `Err(...)` and consumed with `case`.

```tody
import std/io

fn safe_div(a: Int, b: Int) -> Result(Int, String) {
    case b {
        0 -> Err("divide by zero")
        _ -> Ok(a / b)
    }
}

fn report(r: Result(Int, String)) -> String {
    case r {
        Ok(n) -> "result #{n}"
        Err(e) -> "error: #{e}"
    }
}

pub fn main() {
    io.println(report(safe_div(10, 3)))
    io.println(report(safe_div(1, 0)))
    io.println(safe_div(8, 2))
}
```

```output
result 3
error: divide by zero
Ok(4)
```

In the standard library, file, process and JSON operations return `Result(_, String)`.

### The ? operator (SPEC §7)

`e?` unwraps an `Ok` or a `Some`. On an `Err` or a `None` it makes the enclosing function return it at once. It
keeps the happy path flat.

`?` applies to the nearest function body, including a lambda. On a `Result`, the function must return a `Result`
with the same error type; on an `Option`, an `Option`.

```tody
import std/io
import std/list
import std/option
import std/string

fn parse_port(s: String) -> Result(Int, String) {
    let n = s.parse_int().ok_or("not a number: #{s}")?
    let bad = n < 1 or n > 65535
    if bad { Err("out of range: #{n}") } else { Ok(n) }
}

type Addr = (String, Int)

fn parse_addr(s: String) -> Result(Addr, String) {
    case s.split(":") {
        [host, port] -> Ok((host, parse_port(port)?))
        _ -> Err("expected host:port, got #{s}")
    }
}

pub fn main() {
    ["web:8080", "db:99999", "nonsense"].each(fn(s) {
        let line = case parse_addr(s) {
            Ok((host, port)) -> "#{host} on #{port}"
            Err(e) -> "error: #{e}"
        }
        io.println(line)
    })
}
```

```output
web on 8080
error: out of range: 99999
error: expected host:port, got nonsense
```

### Converting Option and Result (SPEC §7)

`Option` and `Result` do not mix under `?`. Convert first:

- `option.ok_or(o, err)` turns `None` into `Err(err)`.
- `result.ok(r)` turns `Err` into `None`.
- `result.context(r, prefix)` adds a prefix to the error message.
- `map` changes the value inside, and `unwrap_or` gives a default.

```tody
import std/io
import std/list
import std/option
import std/result
import std/string

fn first_long(words: [String]) -> Option(String) {
    let w = words.find(fn(w) { w.length() > 4 })?
    Some(w.to_upper())
}

pub fn main() {
    io.println(first_long(["a", "tiny", "example"]))
    let missing = first_long(["a", "b"])
    io.println(missing.ok_or("no long word"))
    let parsed: Result(Int, String) = Err("bad digit")
    io.println(parsed.ok())
    io.println(parsed.context("port"))
    let inc = fn(n) { n + 1 }
    io.println(Ok(20).map(inc).unwrap_or(0))
}
```

```output
Some("EXAMPLE")
Err("no long word")
None
Err("port: bad digit")
21
```

### main returning Result (SPEC §4.2)

`main` can return a `Result` instead of `Unit`, which allows `?` directly inside it. End it with `Ok(())`.

When a `?` in `main` hits an `Err(e)`, the program prints `error: ` and `e` to standard error and exits with code 1.
For any other exit code, call `process.exit(code)`.

```tody
import std/io
import std/option
import std/string

pub fn main() {
    let port = "8080".parse_int().ok_or("bad port")?
    let host = "db".trim()
    io.println("#{host}:#{port}")
    Ok(())
}
```

```output
db:8080
```

### Panics (SPEC §5.7)

`panic(msg)` stops the program with `panic at <file>:<line>: <msg>` and exit code 1. Use it only when an invariant
that the types cannot express is broken. Ordinary failures use `Result`.

Here `average` promises its callers an answer, so an empty list is a bug in the caller. `report` checks its data first
and the panic never fires; `average([])` would end the program with `panic at average.tody:6: average of no values`.

```tody
import std/io
import std/list

fn average(xs: [Int]) -> Int {
    case xs {
        [] -> panic("average of no values")
        _ -> xs.sum() / xs.length()
    }
}

fn report(xs: [Int]) -> String {
    case xs {
        [] -> "no data"
        _ -> "average #{average(xs)}"
    }
}

pub fn main() {
    io.println(report([3, 4, 8]))
    io.println(report([]))
}
```

```output
average 5
no data
```

A panic cannot be caught. Open files are flushed and closed before the program ends. `panic` has the bottom type, so
it fits wherever a value is needed.

## Modules and tests

### Modules (SPEC §3)

One file is one module, named after the file. `import geometry` loads `geometry.tody` from the directory of the
importing file, and `import std/x` loads a standard library module.

Everything from a module is used through its prefix: functions, constants, constructors and types alike. A type
annotation writes `dict.Dict(String, Int)`, and a constructor writes `json.Null`. `as` renames the prefix. There are
no selective imports.

```tody
import std/dict
import std/io
import std/json
import std/list as l

fn ages() -> dict.Dict(String, Int) {
    dict.from_list([("ada", 36), ("bo", 7)])
}

pub fn main() {
    io.println(l.range(1, 4))
    io.println(ages().get("ada"))
    let arr = json.Array([json.Int(1), json.Null])
    io.println(arr.encode())
}
```

```output
[1, 2, 3]
Some(36)
[1,null]
```

Only `pub` declarations are visible outside a module. `pub type` exports the type and its constructors;
`pub opaque type` exports only the type, so other modules use it through its functions, as with `dict.Dict`.

### Test blocks (SPEC §4.4)

`test "name" { ... }` declares a test next to the code it tests. `std/assert` provides `eq`, `ne`, `ok` and
`fail`, and is meant only for test blocks.

`tody test FILE` runs each test block and prints `ok <name>` or `FAIL <name>: <message>`, then a summary line. The
exit code is 1 if any test fails. `tody run` and `tody build` leave test code out, but `tody check` always
type-checks it. `tody test --coverage FILE` also lists, for each file, the lines with code that never ran.

```tody
import std/assert
import std/io
import std/string

fn slug(s: String) -> String {
    s.trim().to_lower().replace(" ", "-")
}

test "slug lowercases and joins" {
    assert.eq(slug("  Hello Tody "), "hello-tody")
}

test "slug keeps the empty string" {
    assert.ok(slug("") == "", "empty stays empty")
}

pub fn main() {
    io.println(slug("A Tour of Tody"))
}
```

```output
a-tour-of-tody
```

Under `tody test`, `main` is checked but not run.

## Standard library

### list (SPEC §9)

`std/list` holds the functions on lists. Each takes the list first, so it reads as a method call. `map`, `each`
and `fold` call their function in list order. `sort_by` is stable.

```tody
import std/io
import std/list

pub fn main() {
    let xs = list.range(1, 8)
    io.println(xs)
    let odds = xs.filter(fn(x) { x % 2 == 1 })
    io.println(odds.map(fn(x) { x * x }))
    io.println(xs.fold(0, fn(acc, x) { acc + x }))
    io.println(xs.take(2).append(xs.drop(5)))
    io.println(xs.any(fn(x) { x > 6 }))
    let pairs = ["b", "c", "a"].zip([2, 3, 1])
    io.println(pairs.sort_by(fn(a, b) { a.1 < b.1 }))
    io.println([[1], [2, 3]].concat().max())
    io.println(["x", "y"].enumerate())
}
```

```output
[1, 2, 3, 4, 5, 6, 7]
[1, 9, 25, 49]
28
[1, 2, 6, 7]
true
[("a", 1), ("b", 2), ("c", 3)]
Some(3)
[(0, "x"), (1, "y")]
```

`docs/std-surface.md` lists every function with its signature.

### dict (SPEC §9)

`dict.Dict(k, v)` maps keys to values. It is persistent: `insert` and `delete` return a new dict and leave the old
one unchanged. Keys compare structurally, so any value works as a key.

`get` returns an `Option`. The order of `keys` and `to_list` is not defined, so sort them when the order matters.

```tody
import std/dict
import std/io
import std/list
import std/option
import std/string

type Counts = dict.Dict(String, Int)

fn bump(acc: Counts, w: String) {
    acc.insert(w, acc.get(w).unwrap_or(0) + 1)
}

fn count_words(text: String) -> Counts {
    text.split(" ").fold(dict.new(), bump)
}

pub fn main() {
    let text = "the cat saw the dog and the cat"
    let counts = count_words(text)
    io.println(counts.get("the"))
    io.println(counts.get("cow"))
    io.println(counts.length())
    let higher = fn(a, b) { a.1 > b.1 }
    let top = counts.to_list().sort_by(higher).take(2)
    io.println(top)
    io.println(counts.delete("and").has_key("and"))
}
```

```output
Some(3)
None
5
[("the", 3), ("cat", 2)]
false
```

A dict is shown as the call that rebuilds it, such as `dict.from_list([("a", 1)])`, with entries sorted.

### string (SPEC §9)

`std/string` covers splitting, searching and changing text. All indexes count characters. `parse_int` and
`parse_float` return an `Option`, since the text may not be a number.

```tody
import std/io
import std/list
import std/string

pub fn main() {
    let line = "  name=Ada, lang=Tody  "
    let fields = line.trim().split(", ")
    io.println(fields)
    io.println(fields.map(fn(f) { f.split_once("=") }))
    io.println(line.contains("Ada"))
    io.println("tody".index_of("d"))
    io.println("a-b-c".replace("-", "+"))
    io.println(["x", "y", "z"].join(" | "))
    io.println("7".pad_left(3, "0"))
    io.println("ab".repeat(3))
    io.println("12".parse_int())
}
```

```output
["name=Ada", "lang=Tody"]
[Some(("name", "Ada")), Some(("lang", "Tody"))]
true
Some(2)
a+b+c
x | y | z
007
ababab
Some(12)
```

There is no string builder. To join many pieces, collect them in a list and call `join(parts, "")`.

### json (SPEC §9)

`json.decode` parses text into the type `json.Json`, whose variants are `Null`, `Bool`, `Int`, `Float`, `String`,
`Array` and `Object`. It returns a `Result`. `get_str`, `get_int` and the other getters read one member and return
an `Option`.

`encode` writes compact JSON.

```tody
import std/io
import std/json
import std/list
import std/option

type Order = { customer: String, amount: Int }

fn parse_order(j: json.Json) -> Result(Order, String) {
    let name = j.get_str("customer")
    let customer = name.ok_or("missing customer")?
    let missing = "missing amount for #{customer}"
    let amount = j.get_int("amount").ok_or(missing)?
    Ok({ customer: customer, amount: amount })
}

pub fn main() {
    let text = `[
        {"customer":"ada","amount":120},
        {"customer":"bob"}
    ]`
    case json.decode(text) {
        Ok(json.Array(items)) -> {
            let orders = items.map(parse_order)
            io.println(orders)
        }
        Ok(_) -> io.println("expected an array")
        Err(e) -> io.println(e)
    }
    let yes = json.Bool(true)
    let fields = [("ok", yes), ("count", json.Int(2))]
    io.println(json.Object(fields).encode())
}
```

```output
[Ok({amount: 120, customer: "ada"}), Err("missing amount for bob")]
{"ok":true,"count":2}
```

`json.Object` keeps its members in order. `path` reads nested members with a dotted key such as `"user.name"`.

### ratio

`std/ratio` is an exact rational number. It is always in lowest terms. There are no literals and no operators:
arithmetic is written as method calls.

Use it where `Float` rounding would be wrong. `0.1 + 0.2` is not `0.3` in `Float`, but `1/10 + 2/10` is exactly
`3/10`.

```tody
import std/io
import std/ratio

pub fn main() {
    io.println(0.1 + 0.2)
    let sum = ratio.new(1, 10).add(ratio.new(2, 10))
    io.println(sum.show())
    io.println(sum == ratio.new(3, 10))
    let three = ratio.from_int(3)
    let third = ratio.from_int(1).div(three)
    io.println(third.mul(three).show())
    io.println(ratio.new(7, 2).round())
    io.println(ratio.new(2, 4))
}
```

```output
0.30000000000000004
3/10
true
1
4
ratio.new(1, 2)
```

`ratio` never mixes with `Int` or `Float`; `from_int` and `to_float` convert. `<` does not apply to `Ratio`; use
`compare`.

## Interop

### Calling C (SPEC §8)

`extern "lib" fn` declares a C function, which Tody then calls like any other. The library loads on the first call.
All parameter and return types are required, since they decide how values are passed.

- `"c"` is the platform's C runtime. A short name such as `"sqlite3"` is resolved per platform, so the same code
  works on Linux and macOS.
- C's `int` is written `CInt`. A `String` argument gets a NUL appended, so `strlen` counts UTF-8 bytes.

```tody
import std/io

extern "c" fn strlen(s: String) -> Int

extern "c" fn abs(n: CInt) -> CInt

extern "c" fn atoi(s: String) -> CInt

pub fn main() {
    io.println(strlen("héllo"))
    io.println(abs(-42))
    io.println(atoi("123abc") + 1)
}
```

```output
6
42
124
```

For a C variadic function such as `printf`, `..` in the parameter list separates the fixed parameters from the
variadic ones. Platform differences such as struct layouts go into `name_linux.tody` and `name_macos.tody`.

A program runs on a single thread, so a C function that waits blocks the program until it returns.

### Callbacks and Bytes (SPEC §8)

`Bytes` is a mutable byte buffer that C can read and write; C structs and out-parameters go through it at offsets.
`Ptr` is a raw address that Tody can only pass back or read through `std/bytes`.

A parameter of function type is wrapped as a C callback, valid during the call. Here `qsort` calls a Tody lambda to
compare two bytes.

```tody
import std/bytes
import std/io

extern "c" fn qsort(
    buffer: Bytes,
    count: Int,
    item_size: Int,
    compare: fn(Ptr, Ptr) -> CInt
) -> Unit

fn byte_at(p: Ptr) -> Int {
    bytes.get(bytes.from_ptr(p, 1), 0)
}

fn sort_bytes(xs: [Int]) -> [Int] {
    let buf = bytes.from_list(xs)
    let cmp = fn(a, b) { byte_at(a) - byte_at(b) }
    qsort(buf, bytes.length(buf), 1, cmp)
    bytes.to_list(buf)
}

pub fn main() {
    io.println(sort_bytes([30, 10, 20]))
}
```

```output
[10, 20, 30]
```

Memory that C allocates is freed through an extern for the matching free function; Tody does not free `Ptr` on its
own.

## What next

You have seen the whole language. For the details:

- [SPEC.md](../SPEC.md) is the only specification of syntax and semantics. §11 lists common mistakes and their
  fixes.
- [std-surface.md](std-surface.md) lists every function signature in the standard library, including the second
  tier: `set`, `array`, `regex`, `flag`, `log`, `sqlite` and more.
- `examples/` has complete programs, including three that call the SQLite C library.
