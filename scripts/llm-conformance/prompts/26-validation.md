Define a record `Signup` with fields `name: String`, `age: Int` and `email: String`.
Write `validate(s: Signup) -> Result(Signup, String)` that checks, in this order and stopping at the
first failure: the name is not empty (`"name is required"`), the age is between 13 and 120 inclusive
(`"age out of range: <age>"`), the email contains `@` (`"invalid email: <email>"`). Write each check
as its own function returning `Result(Signup, String)` and chain them with `?`. Validate the three
signups shown by the expected output: `("ana", 30, "ana@x.io")`, `("bo", 9, "bo@x.io")` and
`("", 40, "nobody")`, printing `ok <name>` or `rejected: <message>`.
