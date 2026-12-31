Write `safe_div(a: Int, b: Int) -> Option(Int)` that returns `None` when `b` is 0.
Write `half_then_div(a: Int, b: Int) -> Option(Int)` that divides `a` by 2 with `safe_div`,
then divides the result by `b` with `safe_div`, using the `?` operator for both steps.
In `main`, print `safe_div(10, 2)`, `safe_div(7, 0)`, `half_then_div(40, 5)` and
`half_then_div(40, 0)`, one per line, by printing each Option directly.
