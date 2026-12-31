(comment) @comment
(doc_comment) @comment.doc

(string "\"" @string)
(backquoted_string "`" @string)
(string_content) @string
(escape_sequence) @string.escape
(interpolation "#{" @punctuation.special "}" @punctuation.special)

(number) @number
(boolean) @boolean

[
  "pub" "opaque" "fn" "type" "const" "import" "extern" "test" "as"
] @keyword
(keyword) @keyword
(where_keyword) @keyword
"where" @keyword

((type_identifier) @type.builtin
  (#any-of? @type.builtin "Int" "Float" "String" "Bool" "Unit" "Bytes" "Option" "Result" "CInt" "Ptr" "Foreign"))
(type_identifier) @type

(function_definition name: (_) @function)
(const_declaration name: (_) @constant)
(test_declaration name: (string) @string.special)
(import_declaration path: (module_path) @string.special)

(block (identifier) @function.call . (parenthesized))
(block (member name: (identifier) @function.call) . (parenthesized))
(parenthesized (identifier) @function.call . (parenthesized))
(parenthesized (member name: (identifier) @function.call) . (parenthesized))
(bracketed (identifier) @function.call . (parenthesized))
(bracketed (member name: (identifier) @function.call) . (parenthesized))
(interpolation (identifier) @function.call . (parenthesized))
(interpolation (member name: (identifier) @function.call) . (parenthesized))
(source_file (identifier) @function.call . (parenthesized))
(source_file (member name: (identifier) @function.call) . (parenthesized))
(member name: (identifier) @property)

(block (type_identifier) @constructor . (parenthesized))
(block (member name: (type_identifier) @constructor) . (parenthesized))
(parenthesized (type_identifier) @constructor . (parenthesized))
(parenthesized (member name: (type_identifier) @constructor) . (parenthesized))
(bracketed (type_identifier) @constructor . (parenthesized))
(bracketed (member name: (type_identifier) @constructor) . (parenthesized))
(interpolation (type_identifier) @constructor . (parenthesized))
(interpolation (member name: (type_identifier) @constructor) . (parenthesized))
(function_definition parameters: (parenthesized "(" . (identifier) @variable.parameter))
(function_definition parameters: (parenthesized "," . (identifier) @variable.parameter))
(lambda (parenthesized "(" . (identifier) @variable.parameter))
(lambda (parenthesized "," . (identifier) @variable.parameter))
((keyword) @_let . (identifier) @variable (#eq? @_let "let"))
(import_declaration (identifier) @module)
(operator) @operator
["->" "=" ".." ":"] @operator
["(" ")" "[" "]" "{" "}"] @punctuation.bracket
["," "." ";"] @punctuation.delimiter
