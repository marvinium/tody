Define `add(a: Int, b: Int) -> Int`, `between(lo: Int, hi: Int, x: Int) -> Bool` (inclusive)
and `scale(factor: Int, x: Int) -> Int`. Pass functions built with lambdas that call them:
map `add(100, x)` over `[1, 2, 3]`, filter `[1, 5, 10, 15, 20]` with `between(5, 15, x)`, and
map `scale(3, x)` over the filtered list. Print the three resulting lists, one per line.
