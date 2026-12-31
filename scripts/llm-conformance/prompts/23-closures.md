Write `make_multiplier(k: Int) -> fn(Int) -> Int` returning a closure, and
`compose(f: fn(Int) -> Int, g: fn(Int) -> Int) -> fn(Int) -> Int` returning `fn(x) { g(f(x)) }`.
Build `triple = make_multiplier(3)` and `inc = fn(x) { x + 1 }`. Print `compose(triple, inc)(5)`,
`compose(inc, triple)(5)`, and the result of mapping `compose(triple, triple)` over `[1, 2, 3]`.
