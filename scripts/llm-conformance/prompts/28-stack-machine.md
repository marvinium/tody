Define `type Instr { Push(value: Int), Add, Mul, Dup, Swap }` and
`run(prog: [Instr], stack: [Int]) -> Result(Int, String)` that executes the program on a stack
(a cons list, top first) and returns the top of the stack at the end. Binary operations pop two values;
`Dup` duplicates the top; `Swap` swaps the top two. Popping from a too-short stack returns
`Err("stack underflow at <instruction>")` where the instruction is printed with string interpolation;
ending with an empty stack returns `Err("empty stack")`. Run the programs
`[Push(2), Push(3), Add, Dup, Mul]`, `[Push(1), Add]` and `[]`, printing `result: <n>` or `error: <message>`.
