A complete program. The JSON text below is an inventory:
`[{"item": "bolt", "qty": 120, "price": 2}, {"item": "nut", "qty": 280, "price": 1}, {"item": "gear", "qty": 7, "price": 45}, {"item": "bolt", "qty": 30, "price": 2}]`.
Decode it into a list of records `type Line = { item: String, qty: Int, price: Int }` (return an error for a
missing field), merge lines with the same item by adding quantities (use `std/dict`), and compute the
value `qty * price` per item. Write a report with one line per item, sorted by value from highest to lowest,
formatted `<item> <qty> <value>`, followed by a line `total <sum of values>`. Write the report to
`/tmp/tody_conformance_30.txt`, read it back, print it exactly, and delete the file. All fallible steps go
through a function returning `Result(Unit, String)` with `?`; on error print it to stderr and exit with code 1.
