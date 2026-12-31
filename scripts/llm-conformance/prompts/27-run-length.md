Write a run-length encoder `encode(s: String) -> String` that turns `"aaabccdddd"` into
`"a3b1c2d4"`. Convert the string to a list of single characters and process it with a recursive
function that pattern-matches on the cons list (no loops, no mutable state). Print the encoding of
`"aaabccdddd"` and of `"xyz"`.
