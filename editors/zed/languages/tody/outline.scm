(function_definition
  "pub"? @context
  "fn" @context
  name: (_) @name) @item

(type_definition
  "pub"? @context
  "type" @context
  name: (type_identifier) @name) @item

(const_declaration
  "pub"? @context
  "const" @context
  name: (_) @name) @item

(test_declaration
  "test" @context
  name: (string) @name) @item
