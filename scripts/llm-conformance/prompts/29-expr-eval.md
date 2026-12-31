Define an expression type `Expr` with variants `Num(value: Int)`, `Var(name: String)`,
`Add(left: Expr, right: Expr)`, `Mul(left: Expr, right: Expr)` and `Div(left: Expr, right: Expr)`.
Write `eval(e: Expr, env: dict.Dict(String, Int)) -> Result(Int, String)` using `?`; an unknown variable
returns `Err("unbound variable: <name>")` and division by zero returns `Err("division by zero")`.
With an environment where x = 6 and y = 0, evaluate `(x + 4) * 3`, `x / y` and `z + 1`,
printing `ok <n>` or `err <message>`.
