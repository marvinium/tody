Decode this JSON text with `json.decode`:
`{"user": {"name": "lin", "admin": true}, "scores": [3, 9, 4]}`.
Print the user's name (use `path_str` with `"user.name"`), whether the user is an admin
(use `path_bool`), and the sum of the `scores` array. Write the extraction as a function
returning `Result(String, String)` that uses `?`, and print the result string. Expected format is below.
