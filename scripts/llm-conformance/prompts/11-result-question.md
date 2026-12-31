Write `parse_sum(s: String) -> Result(Int, String)` that splits `s` on commas, trims each part,
parses each part as an Int and returns the sum. If a part is not a number, return
`Err("not a number: <part>")` with the trimmed part. Use the `?` operator.
In `main`, for each of the inputs `"1, 2, 3"`, `"10,20"` and `"4, x, 6"`,
print `sum = <n>` on success or `error: <message>` on failure.
