Using `std/file`, write the text `"alpha\nbeta\n"` to the path `/tmp/tody_conformance_21.txt`,
append `"gamma\n"`, read the file back, and print the number of non-empty lines and the last
non-empty line. Then delete the file and print whether it still exists. Do the file steps inside a
function returning `Result(Unit, String)` that uses `?`.
