# std function signatures

Signatures of every public function in the standard library. The number after a module name counts its functions
and constants; types are not counted. The 11 modules in §1 are the body of `SPEC.md` §9
(which lists only their names). §2 is the second tier, not part of the spec body. `Int` is arbitrary precision,
`String` is indexed by character, `[a]` is a cons list. A program runs on a single thread, so a function that waits
blocks the program until it returns.

General conventions:

- All functions are called with the module prefix (`list.map`).
- Functions that can fail return `Option(a)` (the only failure is "absent") or `Result(a, String)` (with a reason).
- Functions that take a collection take it as the first parameter, so they read as method calls: `xs.map(f)`.

## 1. The eleven modules

### io (6)

| Signature | Description |
|---|---|
| `println(value: a) -> Unit` | Prints any value as `string.show` does, followed by a newline |
| `print(value: a) -> Unit` | |
| `eprintln(value: a) -> Unit` | Standard error. Flushes stdout before writing to stderr, so interleaved output keeps program order |
| `eprint(value: a) -> Unit` | |
| `read_line() -> Option(String)` | Reads one line (without the newline). Returns `None` at EOF |
| `read_all() -> String` | Reads to EOF |

### string (22)

| Signature | Description |
|---|---|
| `length(s: String) -> Int` | Number of characters |
| `char_at(s: String, index: Int) -> Option(String)` | O(1) |
| `chars(s: String) -> [String]` | Splits by code point into single-character strings. Combining marks are separate elements; use `graphemes` to split by user-perceived character |
| `substring(s: String, start: Int, end: Int) -> String` | Excludes `end`. Out-of-range bounds are clamped |
| `starts_with(s: String, prefix: String) -> Bool` | |
| `ends_with(s: String, suffix: String) -> Bool` | |
| `contains(s: String, sub: String) -> Bool` | |
| `index_of(s: String, sub: String) -> Option(Int)` | Character index. Empty `sub` gives `Some(0)` |
| `trim(s: String) -> String` | Whitespace means space, tab, `\n` and `\r` only |
| `to_upper(s: String) -> String` | |
| `to_lower(s: String) -> String` | |
| `is_empty(s: String) -> Bool` | |
| `split(s: String, sep: String) -> [String]` | Adjacent separators produce empty segments. Empty `sep` gives `[s]` |
| `join(items: [String], sep: String) -> String` | Collection first: `xs.join(", ")` |
| `replace(s: String, from: String, to: String) -> String` | Replaces all occurrences. Returns `s` unchanged when `from` is empty |
| `repeat(s: String, times: Int) -> String` | `times <= 0` gives `""` |
| `parse_int(s: String) -> Option(Int)` | Decimal of any length, optional sign. Rejects whitespace, underscores and base prefixes |
| `parse_float(s: String) -> Option(Float)` | The whole string must match. Rejects `inf` and `nan` |
| `show(v: a) -> String` | Backend of string interpolation. ADTs print structurally |
| `compare(a: String, b: String) -> Int` | By code point. Returns -1/0/1, for `list.sort_by` |
| `from_codepoint(cp: Int) -> String` | Negative values, surrogates and values above U+10FFFF give U+FFFD |
| `to_codepoint(c: String) -> Int` | Code point of the first character. Panics on the empty string |

### list (26)

| Signature | Description |
|---|---|
| `length(xs: [a]) -> Int` | O(n) |
| `is_empty(xs: [a]) -> Bool` | |
| `first(xs: [a]) -> Option(a)` | |
| `last(xs: [a]) -> Option(a)` | O(n) |
| `get(xs: [a], index: Int) -> Option(a)` | O(n), documented as such. Negative index gives `None` |
| `append(xs: [a], ys: [a]) -> [a]` | O(len xs). `ys` is shared, not copied |
| `reverse(xs: [a]) -> [a]` | |
| `take(xs: [a], n: Int) -> [a]` | Gives the whole list when it has fewer than `n` elements |
| `drop(xs: [a], n: Int) -> [a]` | |
| `map(xs: [a], f: fn(a) -> b) -> [b]` | Calls `f` in list order |
| `filter(xs: [a], pred: fn(a) -> Bool) -> [a]` | |
| `fold(xs: [a], init: b, f: fn(b, a) -> b) -> b` | Left to right |
| `each(xs: [a], f: fn(a) -> Unit) -> Unit` | |
| `any(xs: [a], pred: fn(a) -> Bool) -> Bool` | |
| `all(xs: [a], pred: fn(a) -> Bool) -> Bool` | |
| `find(xs: [a], pred: fn(a) -> Bool) -> Option(a)` | |
| `contains(xs: [a], x: a) -> Bool` | Structural equality |
| `range(start: Int, end: Int) -> [Int]` | Half-open. Empty when `end <= start` |
| `sum(xs: [Int]) -> Int` | |
| `max(xs: [Int]) -> Option(Int)` | |
| `min(xs: [Int]) -> Option(Int)` | |
| `flat_map(xs: [a], f: fn(a) -> [b]) -> [b]` | |
| `concat(xss: [[a]]) -> [a]` | Flattens one level |
| `zip(xs: [a], ys: [b]) -> [(a, b)]` | Stops at the shorter list |
| `zip_with(xs: [a], ys: [b], f: fn(a, b) -> c) -> [c]` | |
| `sort_by(xs: [a], less: fn(a, a) -> Bool) -> [a]` | Stable |

### dict (14)

`type Dict(k, v)` is opaque; refer to it as `dict.Dict(String, Int)`. Keys use structural equality and structural hashing.

`Dict` is a persistent HAMT: `insert` / `delete` return a new map and leave the old one unchanged. std has no mutable hash table.
Measured in 2026-10 (10^6 keys, against a mutable Chez hashtable): with String keys, get is on par and insert / delete
are 2–3x slower; with Int keys, get is about 5x slower and insert / delete are 6–14x slower (the cost of path copying);
word counting is about 3x slower overall.
In the compiler's self-build, `Dict` accounts for about 16% of the front end. That gap does not justify a first mutable
compute container, so none is added.

| Signature | Description |
|---|---|
| `new() -> Dict(k, v)` | |
| `insert(d: Dict(k, v), key: k, value: v) -> Dict(k, v)` | Overwrites an existing key |
| `get(d: Dict(k, v), key: k) -> Option(v)` | |
| `has_key(d: Dict(k, v), key: k) -> Bool` | |
| `delete(d: Dict(k, v), key: k) -> Dict(k, v)` | Returns the same Dict when the key is absent |
| `length(d: Dict(k, v)) -> Int` | |
| `is_empty(d: Dict(k, v)) -> Bool` | |
| `keys(d: Dict(k, v)) -> [k]` | Order is fixed for a given set of keys and otherwise undefined |
| `values(d: Dict(k, v)) -> [v]` | |
| `to_list(d: Dict(k, v)) -> [(k, v)]` | |
| `from_list(pairs: [(k, v)]) -> Dict(k, v)` | When a key appears more than once, the last one wins. Builds the whole tree at once, faster than repeated `insert` |
| `merge(a: Dict(k, v), b: Dict(k, v)) -> Dict(k, v)` | Right side wins |
| `map_values(d: Dict(k, v), f: fn(v) -> u) -> Dict(k, u)` | |
| `filter(d: Dict(k, v), pred: fn(k, v) -> Bool) -> Dict(k, v)` | |

### option (11)

| Signature | Description |
|---|---|
| `is_some(o: Option(a)) -> Bool` | |
| `is_none(o: Option(a)) -> Bool` | |
| `map(o: Option(a), f: fn(a) -> b) -> Option(b)` | |
| `flat_map(o: Option(a), f: fn(a) -> Option(b)) -> Option(b)` | |
| `unwrap_or(o: Option(a), default: a) -> a` | |
| `unwrap(o: Option(a)) -> a` | Panics on `None` |
| `expect(o: Option(a), msg: String) -> a` | Panics with `msg` on `None` |
| `filter(o: Option(a), pred: fn(a) -> Bool) -> Option(a)` | |
| `or_else(o: Option(a), f: fn() -> Option(a)) -> Option(a)` | |
| `fold(o: Option(a), default: b, f: fn(a) -> b) -> b` | |
| `ok_or(o: Option(a), err: e) -> Result(a, e)` | Container conversion before `?` |

### result (12)

| Signature | Description |
|---|---|
| `is_ok(r: Result(a, e)) -> Bool` | |
| `is_err(r: Result(a, e)) -> Bool` | |
| `map(r: Result(a, e), f: fn(a) -> b) -> Result(b, e)` | |
| `map_err(r: Result(a, e), f: fn(e) -> g) -> Result(a, g)` | |
| `flat_map(r: Result(a, e), f: fn(a) -> Result(b, e)) -> Result(b, e)` | |
| `unwrap_or(r: Result(a, e), default: a) -> a` | |
| `unwrap(r: Result(a, e)) -> a` | Panics on `Err` and prints the error |
| `expect(r: Result(a, e), msg: String) -> a` | Panics on `Err`. The message is `msg` followed by the error |
| `fold(r: Result(a, e), on_err: fn(e) -> b, on_ok: fn(a) -> b) -> b` | |
| `ok(r: Result(a, e)) -> Option(a)` | |
| `err(r: Result(a, e)) -> Option(e)` | |
| `context(r: Result(a, String), prefix: String) -> Result(a, String)` | Prefixes the error: `Err(e)` becomes `Err(prefix + ": " + e)` |

### math (18)

| Signature | Description |
|---|---|
| `const PI: Float` | |
| `const E: Float` | |
| `abs(n: Int) -> Int` | |
| `min(a: Int, b: Int) -> Int` | |
| `max(a: Int, b: Int) -> Int` | |
| `pow(base: Float, exp: Float) -> Float` | |
| `sqrt(x: Float) -> Float` | |
| `floor(x: Float) -> Int` | |
| `ceil(x: Float) -> Int` | |
| `fmod(a: Float, b: Float) -> Float` | SPEC defines `%` for Int only; Float remainder goes here. The sign follows the dividend |
| `round(x: Float) -> Int` | |
| `to_int(x: Float) -> Int` | Truncates toward zero |
| `to_float(n: Int) -> Float` | An Int outside the Float range gives infinity |
| `bit_and(a: Int, b: Int) -> Int` | Arbitrary-precision two's complement semantics |
| `bit_or(a: Int, b: Int) -> Int` | |
| `bit_xor(a: Int, b: Int) -> Int` | |
| `shift_left(n: Int, bits: Int) -> Int` | Does not wrap |
| `shift_right(n: Int, bits: Int) -> Int` | Arithmetic shift: division by `2^bits` rounded down. Negative `bits` shifts left |

### file (10)

| Signature | Description |
|---|---|
| `read(path: String) -> Result(String, String)` | Whole file, UTF-8. Invalid bytes become U+FFFD |
| `write(path: String, content: String) -> Result(Unit, String)` | |
| `append(path: String, content: String) -> Result(Unit, String)` | Creates the file if it does not exist |
| `exists(path: String) -> Bool` | |
| `is_dir(path: String) -> Bool` | |
| `delete(path: String) -> Result(Unit, String)` | Fails on a non-empty directory |
| `mkdir(path: String) -> Result(Unit, String)` | Creates parents recursively |
| `list_dir(path: String) -> Result([String], String)` | |
| `rename(from: String, to: String) -> Result(Unit, String)` | |
| `copy(from: String, to: String) -> Result(Unit, String)` | |

### process (5)

| Signature | Description |
|---|---|
| `args() -> [String]` | Excludes the program name |
| `exit(code: Int) -> a` | Bottom type; usable in any position. Ends the program after the cleanup of the calls still open, as a panic does |
| `env(name: String) -> Option(String)` | |
| `run(cmd: String) -> Result(Int, String)` | Runs via `sh -c` and returns the exit code. `Err` if the process cannot start. Waits for the child to exit |
| `pid() -> Int` | |

### time (5)

| Signature | Description |
|---|---|
| `now_ms() -> Int` | Unix milliseconds |
| `now_s() -> Int` | |
| `monotonic_ms() -> Int` | |
| `monotonic_us() -> Int` | Microseconds on the same clock as `monotonic_ms` |
| `sleep_ms(ms: Int) -> Unit` | Returns immediately when `ms <= 0`. Flushes stdout before sleeping |

### json (28)

```tody
pub type Json {
    Null
    Bool(value: Bool)
    Int(value: Int)
    Float(value: Float)
    String(value: String)
    Array(items: [Json])
    Object(pairs: [(String, Json)])
}
```

Outside the module, write constructors as `json.Null`. `Object` is an order-preserving list of key-value pairs.

| Signature | Description |
|---|---|
| `decode(input: String) -> Result(Json, String)` | Errors look like `expected ':' at position 12`; the position is a character index into `input`. Lone surrogate escapes become U+FFFD |
| `encode(value: Json) -> String` | Compact output |
| `get(obj: Json, key: String) -> Option(Json)` | With duplicate keys, takes the first |
| `get_str(obj: Json, key: String) -> Option(String)` | |
| `get_int(obj: Json, key: String) -> Option(Int)` | |
| `get_float(obj: Json, key: String) -> Option(Float)` | |
| `get_bool(obj: Json, key: String) -> Option(Bool)` | |
| `get_array(obj: Json, key: String) -> Option([Json])` | |
| `path(obj: Json, dotted: String) -> Option(Json)` | `"a.b.c"`. `""` returns `obj` |
| `path_str(obj: Json, dotted: String) -> Option(String)` | |
| `path_int(obj: Json, dotted: String) -> Option(Int)` | |
| `path_bool(obj: Json, dotted: String) -> Option(Bool)` | |
| `set(obj: Json, key: String, value: Json) -> Json` | Returns a new value: replaces the first member with that name, or appends one at the end. Non-objects are returned unchanged |
| `delete(obj: Json, key: String) -> Json` | Returns a new value with every member of that name removed. Non-objects are returned unchanged |
| `set_path(obj: Json, dotted: String, value: Json) -> Json` | Missing intermediate levels become empty objects. A non-object on the path leaves the whole value unchanged. `""` returns `value` |
| `decode_int(v: Json) -> Result(Int, String)` | Typed decoding, the building block for hand-written decoders. Errors look like `expected Int, got String` |
| `decode_float(v: Json) -> Result(Float, String)` | Also accepts `Int` |
| `decode_string(v: Json) -> Result(String, String)` | |
| `decode_bool(v: Json) -> Result(Bool, String)` | |
| `decode_list(v: Json, item: fn(Json) -> Result(a, String)) -> Result([a], String)` | Errors carry the index: `[1]: ...` |
| `decode_option(v: Json, item: fn(Json) -> Result(a, String)) -> Result(Option(a), String)` | `null` is `None` |
| `decode_field(obj: Json, key: String, item: fn(Json) -> Result(a, String)) -> Result(a, String)` | Errors carry the key, as in `point.x: expected Int, got String`. A missing member decodes as `null` (so `Option` fields may be omitted); if that fails, the error is `key: missing` |
| `decode_variant(v: Json) -> Result((String, Json), String)` | `"Name"` or `{"Name": fields}`. For a constructor without fields, fields is `null` |
| `encode_list(xs: [a], item: fn(a) -> Json) -> Json` | |
| `encode_option(x: Option(a), item: fn(a) -> Json) -> Json` | `None` is `null` |
| `object(members: [(String, Option(Json))]) -> Json` | Writes only the members that are present |
| `member(key: String, value: Json) -> (String, Option(Json))` | |
| `optional(key: String, value: Option(a), item: fn(a) -> Json) -> (String, Option(Json))` | Omitted when `None` |

### Test helper: assert (4, not counted in §1)

For tests only.

| Signature | Description |
|---|---|
| `eq(actual: a, expected: a) -> Unit` | On failure prints both sides with `string.show` |
| `ne(actual: a, expected: a) -> Unit` | |
| `ok(cond: Bool, msg: String) -> Unit` | To assert falsehood, write `ok(!c, m)` |
| `fail(msg: String) -> a` | Fails unconditionally. Bottom type |

### Boundary semantics

- `process.exit(code)`: flushes stdout/stderr, then runs the cleanup of every call still open, innermost first: a `file.with_writer` is flushed and closed, a sqlite transaction is rolled back and its database closed. The exit code is `code % 256`.
- Writing to stdout / stderr after the reader has closed (EPIPE, as in `prog | head`): the process runs the cleanup of every call still open, as `process.exit` does, then ends silently as if killed by SIGPIPE (exit code 141; the parent sees termination by signal). A cleanup that fails meanwhile is not reported. A panic message that stderr cannot take is dropped, with exit code 1 as usual. EPIPE on other fds is an ordinary error: a panic in a `file.with_writer`, `Err` from `file.write`; `process.exec_capture` ignores it.
- Any other failure to write stdout / stderr or to read stdin panics with a message that names the stream: `panic: stdout: No space left on device`, exit code 1.
- Open files: at startup the program raises the `RLIMIT_NOFILE` soft limit to the hard limit (capped at `kern.maxfilesperproc` on macOS), like Go. The default in a macOS terminal is 256. Child processes inherit the raised limit.
- `process.run(...)`: returns `-signal` when the child is killed by a signal. While `run` or `exec` waits, SIGINT and SIGQUIT are left to the child, as with C's `system`: a child that Ctrl-C kills gives `Ok(-2)` and the program goes on. While `run_capture` or `exec_capture` waits, SIGINT ends the program at once and leaves the child running. SIGTERM is the same for all four: the program sends it on to the child (the command itself, not processes the command started), waits until the child has ended however long that takes, then runs its cleanup and exits with 143. A second SIGTERM ends the program at once. When SIGTERM is sent to the whole process group, the child receives it twice, once from the sender and once from the program. A child that is a Tody program is not affected: every Tody program sets `TODY_PARENT_PID` to its own pid for its children, and one whose parent's pid is that value disregards one repeated SIGTERM, so forcing it out by signalling it alone takes a third. A child that is another program sees both, which matters only if it treats a second SIGTERM as a forced stop.
- `process.args()`: excludes the program name; the first element is the first argument.
- `file.mkdir`: an existing directory counts as success. `file.delete` removes empty directories. `file.list_dir` does not guarantee order.
- `time.monotonic_ms()` / `monotonic_us()`: the origin is undefined; use them only for differences.
- `string.to_upper` / `to_lower`: full Unicode case mapping, not ASCII only.
- `math.round`: rounds half away from zero. `floor` / `ceil` / `round` / `to_int` panic on nan and inf. `fmod` returns the IEEE value for zero, nan and inf and does not panic.
- `json.encode`: writes non-finite Floats as `null`.
- Error text from failed OS calls is the verbatim libc `strerror` text.

## 2. Second tier (not in the SPEC body)

Second-tier modules are organized like the Go standard library (`std/encoding/base64` and so on; the prefix is the last
segment). Everything that can be written in pure Tody is pure Tody.
`sqlite` depends on a system shared library, loaded only on first call. Programs that do not use it remain
dependency-free single-file executables.

| Module | Scope |
|---|---|
| `url` | Percent encoding and decoding (by UTF-8 byte) and query string splitting / building. 5 functions |
| `sql` | The `Value` and `Row` types of query parameters and results, typed decoding by column name, SQL literal escaping and `WHERE` building. 19 functions, see below |
| `sqlite` | SQLite driver, depends on the system `libsqlite3`. 5 functions, see below |
| `bytes` | Mutable byte buffer (Chez bytevector), the carrier for FFI out-parameters, C structs and binary files. 59 functions in the table below (`std/bytes.tody`) |
| `path` | Pure string path splitting; does not touch the file system. 7 functions |
| `random` | Pseudo-random numbers (Chez `random`). 3 functions |
| `set` | Immutable set based on `Dict`. 16 functions, see below |
| `array` | Immutable array (persistent vector): indexed read and write in O(log₃₂ n), amortized O(1) append. 14 functions, see below |
| `ratio` | Exact rationals (Chez ratnum). 22 functions, see below |
| `encoding/base64` `encoding/hex` `encoding/csv` | Encodings, see below |
| `crypto/sha256` `crypto/sha1` `crypto/md5` `crypto/hmac` `crypto/rand` `hash/crc32` | Digests, MACs, secure random numbers, checksums. Pure Tody (`rand` uses libc `getentropy`), see below |
| `uuid` | v4 / v7, see below |
| `regex` | Regular expressions in RE2 syntax, linear time, see below |
| `flag` | Command-line argument parsing, see below |
| `html` | HTML escaping, see below |
| `compress/gzip` | In-memory gzip compression / decompression, see below |
| `log` | Leveled structured logging, see below |

The §1 modules also have second-tier functions (thin bindings to Chez procedures, not in the SPEC body), listed under
"Second-tier additions to §1 modules".

### Second-tier additions to §1 modules

#### string (+23)

| Signature | Description |
|---|---|
| `graphemes(s: String) -> [String]` | Splits by user-perceived character: a base character with its combining marks is one element. `chars` splits by code point |
| `fold_case(s: String) -> String` | Full case folding: `"Straße"` gives `"strasse"` |
| `title_case(s: String) -> String` | Uppercases the first letter of each word and lowercases the rest |
| `nfc(s: String) -> String` `nfd` `nfkc` `nfkd` | Unicode normalization |
| `eq_ignore_case(a: String, b: String) -> Bool` | Compares by `fold_case` |
| `is_alpha(c: String) -> Bool` `is_digit` `is_space` | Looks at the first character only; false for `""`. Full Unicode |
| `to_base(n: Int, base: Int) -> String` | Lowercase digits; negative numbers get `-`. Panics if `base` is not in 2..36 |
| `parse_int_base(s: String, base: Int) -> Option(Int)` | Accepts only digits of that base (either case) and an optional sign. Panics if `base` is not in 2..36 |
| `format_float(x: Float, digits: Int) -> String` | Exactly `digits` decimal places, round half to even (like C `%.Nf`). nan/inf as `show`. Panics if `digits < 0` |
| `trim_start(s: String) -> String` `trim_end` | Trims one side only; whitespace as in `trim` |
| `lines(s: String) -> [String]` | Splits on `\n` and strips a trailing `\r`. A final newline does not produce an empty line; `""` gives `[]` |
| `split_once(s: String, sep: String) -> Option((String, String))` | Splits into two parts at the first `sep` |
| `strip_prefix(s: String, prefix: String) -> Option(String)` `strip_suffix` | `None` if `s` does not start / end with it |
| `pad_left(s: String, width: Int, pad: String) -> String` `pad_right` | Repeats `pad`, truncated, up to `width` characters. Returns `s` unchanged if already long enough or if `pad` is empty |
| `last_index_of(s: String, sub: String) -> Option(Int)` | Character index. Empty `sub` gives `Some(length(s))` |

To concatenate many strings, collect them in a `list` and call `join(parts, "")`. There is no StringBuilder.

#### list (+12)

| Signature | Description |
|---|---|
| `sort(xs: [a]) -> [a]` | By `<`; elements are Int / Float / String. Stable |
| `partition(xs: [a], pred: fn(a) -> Bool) -> ([a], [a])` | (matching, rest), each in original order |
| `unique(xs: [a]) -> [a]` | Keeps the first of structurally equal elements, in order. O(n) |
| `enumerate(xs: [a]) -> [(Int, a)]` | Indices start at 0 |
| `chunk(xs: [a], n: Int) -> [[a]]` | Groups of `n`; the last group may be shorter. Panics if `n <= 0` |
| `take_while(xs: [a], pred: fn(a) -> Bool) -> [a]` `drop_while` | Splits at the first element that fails `pred` |
| `max_by(xs: [a], key: fn(a) -> k) -> Option(a)` `min_by` | The first element with the largest / smallest key |
| `count(xs: [a], pred: fn(a) -> Bool) -> Int` | |
| `find_index(xs: [a], pred: fn(a) -> Bool) -> Option(Int)` | |
| `unzip(pairs: [(a, b)]) -> ([a], [b])` | Inverse of `zip` |

#### dict (+4)

| Signature | Description |
|---|---|
| `update(d: Dict(k, v), key: k, f: fn(Option(v)) -> v) -> Dict(k, v)` | `f` receives `None` when the key is absent |
| `fold(d: Dict(k, v), init: b, f: fn(b, k, v) -> b) -> b` | Order undefined |
| `each(d: Dict(k, v), f: fn(k, v) -> Unit) -> Unit` | Order undefined |
| `group_by(xs: [a], key: fn(a) -> k) -> Dict(k, [a])` | Each group keeps input order |

`==` and hashing are computed from contents, independent of insertion and deletion history.

#### math (+25)

| Signature | Description |
|---|---|
| `isqrt(n: Int) -> Int` | Integer square root rounded down, arbitrary precision. Panics on negative numbers |
| `gcd(a: Int, b: Int) -> Int` / `lcm` | Always non-negative. `gcd(0, 0)` and `lcm` with a 0 argument are 0 |
| `pow_int(base: Int, exp: Int) -> Int` | Exact power; `pow_int(0, 0)` is 1. Panics if `exp < 0` |
| `exp(x: Float) -> Float` `log` `sin` `cos` `tan` `asin` `acos` `atan` | Outside the domain gives NaN; does not panic |
| `atan2(y: Float, x: Float) -> Float` | As C `atan2` |
| `popcount(n: Int) -> Int` | Number of 1 bits. For negative numbers, follows Chez: `-popcount(bit_not(n)) - 1` |
| `bit_length(n: Int) -> Int` | Number of bits in two's complement excluding the sign bit: `bit_length(255)` is 8, `bit_length(-1)` is 0 |
| `bit_not(n: Int) -> Int` | `-n - 1` |
| `log2(x: Float) -> Float` `log10` | C `log2` / `log10`; exact for integer powers of the base |
| `hypot(x: Float, y: Float) -> Float` | `sqrt(x*x + y*y)` without overflow or underflow in the squares |
| `fabs(x: Float) -> Float` | A C name, like `fmod`. `abs` takes Int only |
| `is_nan(x: Float) -> Bool` `is_inf` | `is_inf` is true for positive and negative infinity, false for NaN |
| `infinity() -> Float` `nan() -> Float` | |
| `clamp(x: a, lo: a, hi: a) -> a` | Int / Float / String. Panics if `lo > hi` |

`min` / `max` already work for Int, Float and String.

#### file (+21)

| Signature | Description |
|---|---|
| `is_file(path: String) -> Bool` | Follows symlinks. False for directories, devices and nonexistent paths |
| `is_symlink(path: String) -> Bool` | The link itself; true for dangling links too |
| `mtime_s(path: String) -> Result(Int, String)` | Modification time, Unix seconds |
| `size(path: String) -> Result(Int, String)` | Bytes. A directory gives `Err("Is a directory")` |
| `mode(path: String) -> Result(Int, String)` | Permission bits only, such as `0o644` |
| `chmod(path: String, mode: Int) -> Result(Unit, String)` | |
| `read_gzip(path: String) -> Result(String, String)` | Decompresses gzip (including files compressed by external `gzip`). A file that does not start with the gzip magic bytes is read as is. Truncated or corrupt gzip data, or other data after it, gives `Err("invalid gzip data")` |
| `write_gzip(path: String, content: String) -> Result(Unit, String)` | Writes standard gzip that external `gunzip` can decompress. Overwrites an existing file |

Streaming I/O: a handle is valid only during the callback. When the callback returns or panics, the handle is flushed and
closed automatically; there is no `close`. `Reader` / `Writer` are two opaque types (shown as `<reader>` / `<writer>`).
Both are binary ports underneath; text is encoded and decoded as UTF-8 (invalid bytes become U+FFFD), so the same file
can be read alternately by line and by byte. Failure to open is `Err`. Read or write failures through a handle (disk
full and so on) panic with a message that includes the path; the functions without a handle (`fold_lines`, `each_line`,
`read_bytes_all`, `write_bytes_all`) return them as `Err`. Written content waits in a buffer, so a failure may show only
when the handle is flushed or closed; it is the same panic (`panic: out.txt: No space left on device`), also when
`process.exit` or a signal closes the handle, and the exit code is then 1. When a panic is already ending the program, a
failing close is not reported. Using a handle after it escapes the callback panics `file.Reader is closed`.

| Signature | Description |
|---|---|
| `with_reader(path: String, f: fn(Reader) -> a) -> Result(a, String)` | |
| `with_writer(path: String, f: fn(Writer) -> a) -> Result(a, String)` | Creates or truncates |
| `with_appender(path: String, f: fn(Writer) -> a) -> Result(a, String)` | Keeps existing content and writes at the end |
| `read_line(r: Reader) -> Option(String)` | Without `\n` (`\r` is kept). `None` at end of file. A last line without a newline is still read |
| `read_bytes(r: Reader, n: Int) -> Bytes` | At most `n` bytes. Shorter near the end, empty at the end |
| `read_all(r: Reader) -> String` | The remainder |
| `write_string(w: Writer, s: String) -> Unit` | `file.write` writes a whole file |
| `write_bytes(w: Writer, b: Bytes) -> Unit` | |
| `flush(w: Writer) -> Unit` | Makes written content visible to other processes mid-stream |
| `fold_lines(path: String, init: acc, f: fn(acc, String) -> acc) -> Result(acc, String)` | Streaming; does not read the whole file into memory |
| `each_line(path: String, f: fn(String) -> Unit) -> Result(Unit, String)` | |
| `read_bytes_all(path: String) -> Result(Bytes, String)` | Raw bytes, no UTF-8 decoding |
| `write_bytes_all(path: String, data: Bytes) -> Result(Unit, String)` | |

#### process (+6)

| Signature | Description |
|---|---|
| `cwd() -> String` | |
| `chdir(path: String) -> Result(Unit, String)` | |
| `set_env(name: String, value: String) -> Unit` | Visible to `env` and to child processes |
| `run_capture(cmd: String) -> Result((Int, String, String), String)` | `sh -c` with stdin closed. Ok is (exit code, stdout, stderr); exit code semantics as `run`. Reads both pipes as output arrives, so a child that fills one of them does not hang |
| `exec(argv: [String]) -> Result(Int, String)` | No shell: `argv[0]` is looked up in PATH and the other arguments are passed verbatim (`$`, `*` and quotes are not interpreted). Exit code as `run`; 127 if the program is not found. An empty list gives `Err("empty argv")` |
| `exec_capture(argv: [String], input: String) -> Result((Int, String, String), String)` | Like `exec`; `input` is written to the child's stdin through a pipe (stdin is closed when it is empty). A child that exits without reading its input does not affect the parent |

#### time (+10)

| Signature | Description |
|---|---|
| `type Date = { year: Int, month: Int, day: Int, hour: Int, minute: Int, second: Int, weekday: Int, yearday: Int }` | `month` 1..12, `weekday` 0 (Sunday)..6, `yearday` from 0 |
| `cpu_ms() -> Int` | Process CPU time (user + system) in milliseconds |
| `to_date(unix_s: Int, offset_s: Int) -> Date` | `offset_s` is the time zone offset from UTC in seconds (east is positive). Panics if it exceeds one day |
| `from_date(d: Date, offset_s: Int) -> Int` | Inverse of `to_date`; ignores `weekday` / `yearday`. Panics on dates such as February 30 |
| `local_offset() -> Int` | Current offset of the local time zone from UTC, in seconds |
| `format(unix_s: Int, offset_s: Int, pattern: String) -> String` | strftime style: `%Y %y %m %d %e %H %I %p %M %S %j %a %A %b %B %z %:z %s %%`, English names. Other `%x` are output as is |
| `parse(s: String, pattern: String, offset_s: Int) -> Result(Int, String)` | Inverse of `format` (no `%j` `%s`). Absent fields default to 1970-01-01 00:00:00. A `%z` in the input overrides `offset_s`. Validates the calendar (February 29 by leap year) |
| `rfc3339(unix_s: Int, offset_s: Int) -> String` | `2026-10-13T08:05:09Z`; non-UTC offsets are written as `+08:00` |
| `parse_rfc3339(s: String) -> Result(Int, String)` | Date and time may be separated by `T`, `t` or a space. Fractional seconds are discarded. A time zone is required |
| `format_duration(ms: Int) -> String` | As Go: `1h2m3.5s`, `2m0s`, `450ms`, `0s` |
| `parse_duration(s: String) -> Result(Int, String)` | Units `h m s ms`, with optional fractions and sign, such as `1h30m`, `-2.5s`. A bare `0` is valid. Sub-millisecond parts are truncated |

Durations are Int milliseconds throughout, consistent with `sleep_ms` / `now_ms`. There is no separate Duration type.

### url (5, second tier)

| Signature | Description |
|---|---|
| `encode(s: String) -> String` | Form encoding: space becomes `+`; UTF-8 bytes outside the unreserved set become `%XX` (uppercase) |
| `encode_component(s: String) -> String` | RFC 3986: space becomes `%20`. For paths |
| `decode(s: String) -> String` | `+` becomes a space. An unpaired `%` is kept as is. Invalid UTF-8 becomes U+FFFD. Never fails |
| `parse_query(q: String) -> [(String, String)]` | Skips a leading `?` and empty segments. A key without `=` has value `""`. Duplicate keys are all kept |
| `encode_query(pairs: [(String, String)]) -> String` | Without `?` |

### sql (19, second tier)

| Signature | Description |
|---|---|
| `type Cond = { text: String }` | Public so it can appear in signatures |
| `escape(s: String) -> String` | `'` becomes `''`. NUL is kept as is |
| `escape_like(s: String) -> String` | Escapes `%` `_` `\`; use with `ESCAPE '\'` |
| `eq_str(field: String, value: String) -> Cond` | |
| `eq_int(field: String, value: Int) -> Cond` | Arbitrary precision |
| `like(field: String, pattern: String) -> Cond` | `LIKE '%..%' ESCAPE '\'` |
| `raw(sql: String) -> Cond` | Not escaped; safety is the caller's responsibility |
| `text(c: Cond) -> String` | The SQL of a single condition |
| `where_and(conds: [Cond]) -> String` | With a leading space. An empty list gives `""` |
| `where_or(conds: [Cond]) -> String` | As `where_and` |

`sqlite` uses the values and rows below. Parameters bind as `Value`; result rows decode by column name, in the same
style as `json.decode_field`:

```tody
fn decode_user(r: sql.Row) -> Result(User, String) {
    let id = r.decode_int("id")?
    let nick = r.decode_option("nick", sql.decode_string)?
    Ok({ id: id, nick: nick })
}
```

| Signature | Description |
|---|---|
| `type Value { Null  Int(value: Int)  Float(value: Float)  Text(value: String)  Blob(value: Bytes) }` | |
| `row(columns: [String], values: [Value]) -> Row` | Builds a row, as `sqlite.query` does |
| `columns(r: Row) -> [String]` `values(r: Row) -> [Value]` | |
| `get(r: Row, name: String) -> Result(Value, String)` | With duplicate column names, takes the first. A missing column gives `Err("no column x")` |
| `decode_int(r: Row, name: String) -> Result(Int, String)` `decode_string` `decode_bytes` | A type mismatch gives `Err("id: expected Text, got Int")`. NULL is also an error |
| `decode_float(r: Row, name: String) -> Result(Float, String)` | Also accepts Int columns |
| `decode_bool(r: Row, name: String) -> Result(Bool, String)` | 0 / 1 from an Int column |
| `decode_option(r: Row, name: String, item: fn(Row, String) -> Result(a, String)) -> Result(Option(a), String)` | NULL is `None` |

### sqlite (5, second tier)

Depends on the system shared library `libsqlite3` (bundled with macOS; on Debian-based systems `apt install libsqlite3-0`),
loaded on the first call. Programs that do not use it are unaffected. Without the library, calls panic
`cannot load shared library "sqlite3"`.

`Db` is one connection to the database, valid only during the callback of `with_db`. Using it afterwards panics
`sqlite.Db is closed`.

| Signature | Description |
|---|---|
| `with_db(path: String, f: fn(Db) -> a) -> Result(a, String)` | Opens or creates the database (`":memory:"` is a private in-memory database). Closes it when the callback returns or panics. `Err` only if it cannot be opened |
| `exec(db: Db, sql: String, params: [sql.Value]) -> Result(Int, String)` | Executes one statement, binding `params` to `?` in order. Ok is the number of rows inserted, updated or deleted |
| `query(db: Db, sql: String, params: [sql.Value]) -> Result([sql.Row], String)` | Executes one statement and returns all rows. Get the id of a new row with `INSERT ... RETURNING id` |
| `transaction(db: Db, f: fn(Db) -> Result(a, String)) -> Result(a, String)` | Runs `f` between BEGIN and COMMIT, passing it the connection. Every statement run before `f` returns is part of the transaction, those on the outer `Db` included. Rolls back when `f` returns Err or panics. Starting another transaction inside `f`, on either `Db`, gives `Err("nested transaction")` |
| `exec_script(db: Db, script: String) -> Result(Unit, String)` | Executes multiple `;`-separated statements in order, without parameters; for creating tables and migrations. Do not build scripts from user input. Stops at the first failing statement; earlier ones remain in effect |

`exec` and `query` execute only one statement per call. Text binds by UTF-8 byte length, so embedded NUL does not
truncate it.
An Int parameter outside 64 bits gives `Err("parameter n: integer outside 64 bits")`.

### path (7, second tier)

Thin bindings to Chez `path-*`; they only split strings. A missing parent directory or extension gives `""`.

| Signature | Description |
|---|---|
| `parent(p: String) -> String` | Directory part. A bare file name gives `""`; a file under the root gives `"/"` |
| `last(p: String) -> String` | Last segment. A trailing `/` gives `""` |
| `extension(p: String) -> String` | Text after the last `.` of the last segment. `".bashrc"` gives `"bashrc"` |
| `root(p: String) -> String` | Removes the extension and the dot |
| `first(p: String) -> String` | First segment. An absolute path gives `"/"`; a bare file name gives `""` |
| `rest(p: String) -> String` | Removes the first segment. A bare file name is returned unchanged |
| `is_absolute(p: String) -> Bool` | Both `/...` and `~...` count |

### random (3, second tier)

| Signature | Description |
|---|---|
| `int(n: Int) -> Int` | Uniform in `[0, n)`; `n` is arbitrary precision. Panics if `n <= 0` |
| `float() -> Float` | `[0.0, 1.0)` |
| `seed(n: Int) -> Unit` | Any Int, first reduced modulo 2^32 - 1. The same seed gives the same sequence |

### set (16, second tier)

`type Set(a)` is opaque, based on `Dict(a, Unit)`. `==` compares contents. Displayed as `set.from_list([...])` (sorted by
display text).

| Signature | Description |
|---|---|
| `new() -> Set(a)` | |
| `from_list(xs: [a]) -> Set(a)` | |
| `to_list(s: Set(a)) -> [a]` | Order undefined |
| `insert(s: Set(a), x: a) -> Set(a)` `delete` | |
| `contains(s: Set(a), x: a) -> Bool` | |
| `length(s: Set(a)) -> Int` `is_empty` | |
| `union(a: Set(a), b: Set(a)) -> Set(a)` `intersection` `difference` | |
| `is_subset(a: Set(a), b: Set(a)) -> Bool` | Every element of `a` is in `b` |
| `filter(s: Set(a), pred: fn(a) -> Bool) -> Set(a)` | |
| `map(s: Set(a), f: fn(a) -> b) -> Set(b)` | |
| `fold(s: Set(a), init: b, f: fn(b, a) -> b) -> b` `each` | Order undefined |

### array (14, second tier)

`type Array(a)` is opaque and immutable, backed by a persistent vector (like Clojure's `PersistentVector`: a 32-way tree
with a tail buffer). `==` compares contents. Displayed as `array.from_list([...])`. `get` / `set` are O(log₃₂ n)
(1 million elements is only 4 levels). `set` copies only the path to that index; `push` is amortized O(1).
`from_list` / `generate` / `map` / `slice` build the whole tree at once.

| Signature | Description |
|---|---|
| `from_list(xs: [a]) -> Array(a)` | |
| `to_list(a: Array(a)) -> [a]` | |
| `generate(n: Int, f: fn(Int) -> a) -> Array(a)` | Element `i` is `f(i)`, called from 0 upward. `n <= 0` gives an empty array |
| `length(a: Array(a)) -> Int` `is_empty` | |
| `get(a: Array(a), i: Int) -> Option(a)` | `None` out of range |
| `set(a: Array(a), i: Int, x: a) -> Array(a)` | Panics out of range |
| `push(a: Array(a), x: a) -> Array(a)` | Appends at the end |
| `slice(a: Array(a), start: Int, end: Int) -> Array(a)` | Half-open; out-of-range bounds are clamped |
| `append(a: Array(a), b: Array(a)) -> Array(a)` | |
| `map(a: Array(a), f: fn(a) -> b) -> Array(b)` | Calls `f` from index 0 upward |
| `filter(a: Array(a), pred: fn(a) -> Bool) -> Array(a)` | |
| `fold(a: Array(a), init: b, f: fn(b, a) -> b) -> b` `each` | From index 0 upward |

### ratio (22, second tier)

`type Ratio` is opaque, backed by Chez exact numbers (integer or ratnum), always in lowest terms with a positive
denominator. `==` compares values; usable as a `Dict` key. Displayed as `ratio.new(1, 3)`. There are no literals or
operators; use method calls: `ratio.new(1, 10).add(ratio.new(2, 10))`.
It does not mix with `Int` / `Float`; exact division is written `ratio.from_int(a).div(ratio.from_int(b))`. It is a
rational number, not decimal fixed point: to round a monetary amount to cents, use `mul` and then `round`.

| Signature | Description |
|---|---|
| `new(n: Int, d: Int) -> Ratio` | Reduces and makes the denominator positive. Panics if `d == 0` |
| `from_int(n: Int) -> Ratio` | |
| `from_float(f: Float) -> Ratio` | The exact value of the double; `from_float(0.1)` is not 1/10. Panics on NaN / infinity |
| `approx(f: Float, eps: Float) -> Ratio` | The simplest fraction within `eps` of `f`; `approx(0.1, 0.001)` is 1/10. Panics on NaN / infinity |
| `add(a: Ratio, b: Ratio) -> Ratio` `sub` `mul` | |
| `div(a: Ratio, b: Ratio) -> Ratio` | Panics on division by zero |
| `neg(a: Ratio) -> Ratio` `abs` | |
| `is_zero(a: Ratio) -> Bool` | |
| `sign(a: Ratio) -> Int` | -1, 0 or 1 |
| `compare(a: Ratio, b: Ratio) -> Int` | -1, 0 or 1. `<` does not apply to `Ratio` |
| `numer(a: Ratio) -> Int` `denom` | The denominator is always positive |
| `to_float(a: Ratio) -> Float` | |
| `floor(a: Ratio) -> Int` `ceil` `truncate` | |
| `round(a: Ratio) -> Int` | Rounds half away from zero, as `math.round` |
| `show(a: Ratio) -> String` | `"1/3"`, `"-1/3"`; `"2"` when the denominator is 1 |
| `parse(s: String) -> Option(Ratio)` | Accepts `"1/3"`, `"-7"`, `" 2/4 "` (trims whitespace, reduces). A zero denominator, a signed denominator or any other form gives `None` |

### Encodings (second tier)

Module paths include directories, and the prefix is the last segment: after `import std/encoding/base64`, write
`base64.encode`.

| Signature | Description |
|---|---|
| `base64.encode(data: Bytes) -> String` | Standard alphabet (RFC 4648 §4), with `=` padding |
| `base64.encode_url(data: Bytes) -> String` | URL-safe alphabet (`-` `_`, RFC 4648 §5), no padding (as in JWT) |
| `base64.decode(s: String) -> Result(Bytes, String)` `decode_url` | Padding is optional. Invalid characters report their position; a bad length reports `invalid base64 length` |
| `hex.encode(data: Bytes) -> String` | Lowercase, two characters per byte |
| `hex.decode(s: String) -> Result(Bytes, String)` | Accepts either case; rejects separators and prefixes. Odd length and non-hex characters are errors |
| `csv.decode(s: String) -> Result([[String]], String)` | RFC 4180, LF or CRLF. Skips blank lines. Quotes may appear only at the start of a field (otherwise an error). Errors carry the line number, as in `line 2: unterminated quoted field` |
| `csv.encode(records: [[String]]) -> String` | Each record ends with `\n`. Quotes only fields containing `,` `"` `\r` `\n`. A record with a single empty field is written as `""`, so round trips are lossless |

### Digests and randomness (second tier)

| Signature | Description |
|---|---|
| `sha256.sum(data: Bytes) -> Bytes` | 32 bytes |
| `sha1.sum(data: Bytes) -> Bytes` | 20 bytes. Collision resistance is broken; use only where a protocol requires it |
| `md5.sum(data: Bytes) -> Bytes` | 16 bytes. Same caveat |
| `hmac.sha256(key: Bytes, msg: Bytes) -> Bytes` `hmac.sha1` | RFC 2104. Keys longer than 64 bytes are hashed first |
| `hmac.equal(a: Bytes, b: Bytes) -> Bool` | Time depends only on length. For comparing MACs and tokens |
| `crc32.checksum(data: Bytes) -> Int` | IEEE CRC-32 (gzip / zip / PNG) |
| `crc32.update(crc: Int, data: Bytes) -> Int` | Continues a checksum: `update(checksum(a), b) == checksum(concat(a, b))` |
| `rand.bytes(n: Int) -> Bytes` | System secure random bytes (`getentropy`). Panics on failure or if `n < 0` |
| `rand.int(n: Int) -> Int` | Uniform in `[0, n)`; `n` is arbitrary precision; unbiased by rejection sampling. Panics if `n <= 0` |
| `uuid.v4() -> String` | Random, lowercase `xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx` |
| `uuid.v7() -> String` | The first 48 bits are Unix milliseconds; values generated in different milliseconds sort by time when sorted as strings |

`std/random` is Chez's pseudo-random generator: reproducible but not secure. Use `crypto/rand` for tokens, keys and uuids.

### regex (8, second tier)

A subset of RE2 syntax, executed by a Pike VM in time linear in input length × pattern length, without backtracking. No
backreferences or lookaround.
Matching is leftmost-first (as in Go / RE2 / Perl). All positions are character indices.

Supported: literals, `.` (excluding `\n`), `[...]` / `[^...]` (with ranges and escapes), `\d \w \s \D \W \S` (ASCII, as
in RE2), `\b \B`, `^ $` (by default the start and end of the whole input), `* + ? {n} {n,} {n,m}` and their lazy forms
(suffix `?`), `|`, `(...)` capture groups, `(?:...)` non-capturing groups, named groups `(?<name>...)` /
`(?P<name>...)` (duplicate names are a compile error), leading flags `(?i)` for case-insensitive, `(?m)` for `^` `$`
also matching at line starts and ends, `(?s)` for `.` matching `\n` (combinable, as in `(?ims)`); `\n \t \r \f \v` and
escaped punctuation.
A `{` that does not start a valid `{n,m}` is a literal. The repetition limit is 1000.

| Signature | Description |
|---|---|
| `type Match = { text: String, start: Int, end: Int, groups: [Option(String)], named: [(String, Option(String))] }` | `groups` excludes the whole match. A group that did not participate is `None`. `named` lists named groups in order of appearance |
| `group(m: Match, name: String) -> Option(String)` | Text captured by a named group. `None` if the name does not exist or the group did not participate |
| `compile(pattern: String) -> Result(Regex, String)` | Errors such as `missing closing )`, `invalid escape \q` |
| `is_match(re: Regex, s: String) -> Bool` | |
| `find(re: Regex, s: String) -> Option(Match)` | The leftmost match |
| `find_all(re: Regex, s: String) -> [Match]` | Successive non-overlapping matches. An empty match immediately after the previous match is skipped |
| `replace(re: Regex, s: String, with: String) -> String` | Replaces all matches. `with` is literal; `$` has no special meaning |
| `replace_map(re: Regex, s: String, f: fn(Match) -> String) -> String` | The replacement for each match is computed by `f` |
| `split(re: Regex, s: String) -> [String]` | As Go's `Split(s, -1)`. Empty `s` gives `[""]` |

### flag (11, second tier)

Declare the spec, then parse and read values by name:

```tody
let p = flag.new("tool", "Does things.")
    .string_flag("output", "o", "out.txt", "where to write")
    .int_flag("count", "n", 3, "how many")
    .bool_flag("verbose", "v", "print more")
    .parse_or_exit(process.args())
p.get_string("output")    p.get_int("count")    p.get_bool("verbose")    p.rest()
```

| Signature | Description |
|---|---|
| `type Error { Help(usage: String)  Invalid(message: String) }` | |
| `new(program: String, about: String) -> Spec` | An empty `about` is not printed |
| `string_flag(spec: Spec, name: String, short: String, default: String, help: String) -> Spec` | `short` is a single letter or `""`. Panics on a duplicate name or short name, or on taking `help` / `h` |
| `int_flag(spec, name, short, default: Int, help) -> Spec` | |
| `bool_flag(spec, name, short, help) -> Spec` | Defaults to false; `--name=false` turns it off |
| `parse(spec: Spec, args: [String]) -> Result(Parsed, Error)` | Accepts `--name value`, `--name=value`, `-n value`, `-n=value` and bare boolean switches, interleaved with positional arguments. Everything after `--` is positional. A repeated flag takes the last value. `-h` / `--help` gives `Help` |
| `parse_or_exit(spec: Spec, args: [String]) -> Parsed` | `-h` prints usage and exits 0. An argument error prints the error and usage to stderr and exits 2 |
| `usage(spec: Spec) -> String` | Usage text, with types and defaults |
| `get_string(p: Parsed, name: String) -> String` `get_int` `get_bool` | Panics if the name was not declared or the type does not match (a programming error) |
| `rest(p: Parsed) -> [String]` | Positional arguments, in order |

### log (14, second tier)

`Logger` is an immutable value with no global state: `let logger = log.new().with_level(log.Debug)`.

| Signature | Description |
|---|---|
| `type Level { Debug Info Warn Error }` `type Format { Text Json }` | |
| `new() -> Logger` | Info and above, text format, writes to stderr |
| `with_level(l: Logger, min: Level) -> Logger` `with_format(l, format: Format)` | |
| `with_output(l: Logger, output: fn(String) -> Unit) -> Logger` | Each line (without the newline) goes to `output`; write it to a file or collect it in tests |
| `str(key: String, value: String) -> Field` `int` `float` `bool` | Typed fields (as in Gleam's glogg and Go's slog). JSON lines keep number and boolean types; non-finite Floats are written as `null` |
| `with_fields(l: Logger, fields: [Field]) -> Logger` | Included on every later line, before the fields of the individual call |
| `debug(l: Logger, msg: String, fields: [Field]) -> Unit` `info` `warn` `error` | Lines below the minimum level are dropped |
| `parse_level(s: String) -> Option(Level)` | Case-insensitive |

Usage: `logger.info("server started", [log.int("port", 8080), log.str("dir", "/srv/my app")])`.
A text line looks like `2026-10-13T08:05:09.123Z INFO server started port=8080 dir="/srv/my app"` (UTC timestamp with milliseconds; numbers and booleans are written directly; a string value is quoted as a JSON string when it is empty or contains a space, `"`, `=`, `\` or a control character).
A JSON line looks like `{"time":"…","level":"info","msg":"…","port":8080}`.

### html (2, second tier)

| Signature | Description |
|---|---|
| `escape(s: String) -> String` | Escapes `& < > " '`. The result is safe in element text and quoted attribute values |
| `unescape(s: String) -> String` | Decodes `&amp; &lt; &gt; &quot; &apos; &nbsp;` and `&#NN;` / `&#xHH;`; everything else is kept as is |

### compress/gzip (2, second tier)

Calls the zlib that every executable already links (the Chez kernel depends on it); adds no dependency.

| Signature | Description |
|---|---|
| `compress(data: Bytes) -> Bytes` | Standard gzip (RFC 1952), decompressible by `gunzip` |
| `decompress(data: Bytes) -> Result(Bytes, String)` | Accepts concatenated gzip members (as `gunzip` does). Corrupt or truncated data gives `Err("invalid gzip data")` |

### bytes (59, second tier)

`Bytes` is a built-in type (SPEC §2.1), fixed-length and mutable. Out-of-bounds access and writing a value outside the
field's range both panic. Multi-byte integers are little-endian by default; names ending in `_be` are big-endian
(network order). Functions that return `Bytes` always return a new buffer; `set` / `fill` / `blit` / `write_*` modify
in place. At run time a `Ptr` is a C address (0 is NULL).

| Signature | Notes |
|---|---|
| `new(n: Int) -> Bytes` | n zero bytes. Panics on a negative value |
| `length(b: Bytes) -> Int` | |
| `get(b: Bytes, index: Int) -> Int` | 0..255 |
| `set(b: Bytes, index: Int, byte: Int) -> Unit` | Panics out of bounds or if `byte` is not in 0..255 |
| `from_string(s: String) -> Bytes` | UTF-8 encoding |
| `to_string(b: Bytes) -> String` | UTF-8 decoding; invalid sequences become U+FFFD |
| `from_list(xs: [Int]) -> Bytes` | Each element 0..255 |
| `to_list(b: Bytes) -> [Int]` | |
| `slice(b: Bytes, start: Int, end: Int) -> Bytes` | Half-open; out-of-range bounds are clamped. Always copies |
| `concat(a: Bytes, b: Bytes) -> Bytes` | |
| `join(parts: [Bytes]) -> Bytes` | Concatenates many parts with one allocation |
| `equal(a: Bytes, b: Bytes) -> Bool` | Same as `==` |
| `compare(a: Bytes, b: Bytes) -> Int` | Lexicographic by unsigned byte, -1/0/1 |
| `index_of(b: Bytes, byte: Int) -> Option(Int)` | |
| `index_of_from(b: Bytes, byte: Int, from: Int) -> Option(Int)` | Searches from `from` |
| `fill(b: Bytes, byte: Int, start: Int, end: Int) -> Unit` | The range is clamped |
| `copy(b: Bytes) -> Bytes` | Copies the whole buffer |
| `blit(src: Bytes, src_off: Int, dst: Bytes, dst_off: Int, n: Int) -> Unit` | Both ranges must be in bounds |
| `read_u8` `read_u16` `read_u32` `read_u64` `read_i16` `read_i32` `read_i64` `(b: Bytes, offset: Int) -> Int` | Little-endian |
| `read_u16_be` `read_u32_be` `read_u64_be` `read_i16_be` `read_i32_be` `read_i64_be` `(b: Bytes, offset: Int) -> Int` | Big-endian |
| `read_f32` `read_f64` `read_f32_be` `read_f64_be` `(b: Bytes, offset: Int) -> Float` | IEEE single / double precision |
| `write_u8` `write_u16` `write_u32` `write_u64` `write_i16` `write_i32` `write_i64` `(b: Bytes, offset: Int, v: Int) -> Unit` | Little-endian. Panics if the value is outside the range of that width |
| `write_u16_be` `write_u32_be` `write_u64_be` `write_i16_be` `write_i32_be` `write_i64_be` `(b: Bytes, offset: Int, v: Int) -> Unit` | Big-endian |
| `write_f32` `write_f64` `write_f32_be` `write_f64_be` `(b: Bytes, offset: Int, v: Float) -> Unit` | Single precision rounds to nearest; out-of-range values become infinity |
| `read_ptr(b: Bytes, offset: Int) -> Ptr` | 8 bytes, native order. Reads `T**` out-parameters |
| `write_ptr(b: Bytes, offset: Int, p: Ptr) -> Unit` | |
| `null() -> Ptr` | NULL |
| `is_null(p: Ptr) -> Bool` | |
| `from_ptr(p: Ptr, n: Int) -> Bytes` | Copies C memory `p[0..n)` into a new buffer; `p` must have at least `n` readable bytes. Panics on NULL |
| `to_ptr(p: Ptr, b: Bytes) -> Unit` | Copies `b` into C memory at `p`; `p` must have room for `length(b)` bytes. Panics on NULL |
| `ptr_string(p: Ptr) -> String` | Reads a NUL-terminated UTF-8 C string. NULL gives `""` |

The last three functions relax SPEC §8's rule that "a `Ptr` can only be read with `bytes.read_ptr`": pointers that
C hands over (the `char**` of the `sqlite3_exec` callback, for example) must be readable. This is equivalent to users
declaring `memcpy` / `strlen` as two externs themselves; these versions are harder to get wrong.

### Excluded and known gaps

Not planned for std:

| Item | Reason |
|---|---|
| Networking (sockets, TLS, HTTP, mail, SSH) and clients for database servers | Outside std's scope; C libraries for them can be called through `extern` |
| BSON, SXML, Markdown to HTML | Niche formats |
| X.509, PKCS#12, age, Ed25519, bcrypt | Depend on cryptography libraries or carry high implementation risk |
| Legacy code page character sets, complex numbers, matrices / vectors, stack evaluators | Unrelated to Tody's scope |
| Text templates | Not now; to be revisited |

Known gaps in included modules: none.
