Call C functions from the C library through the language's `extern` form:
`strlen` (takes a C string, returns a `size_t`), `atoi` (takes a C string, returns a C `int`) and
`abs` (takes and returns a C `int`). Print `strlen("conformance")`, `atoi("-1234")` and
`abs(atoi("-77"))`, one per line.
