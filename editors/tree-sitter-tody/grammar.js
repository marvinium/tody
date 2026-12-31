/**
 * A tolerant Tody grammar for editors: declarations are structured, bodies are
 * token streams nested by brackets. It never needs to agree with the compiler on
 * precedence; it only has to recognize every valid file without errors.
 */
module.exports = grammar({
  name: 'tody',

  extras: $ => [/\s/, $.comment, $.doc_comment],

  word: $ => $.identifier,

  conflicts: $ => [[$.lambda, $._token]],


  rules: {
    source_file: $ => repeat($._item),

    _item: $ => choice(
      $.function_definition,
      $.type_definition,
      $.import_declaration,
      $.const_declaration,
      $.test_declaration,
      $._token,
    ),

    function_definition: $ => prec.right(1, seq(
      optional('pub'),
      optional(seq('extern', optional($.string))),
      'fn',
      field('name', choice($.identifier, $.type_identifier)),
      field('parameters', $.parenthesized),
      optional(seq('->', field('return_type', $.return_type))),
      optional(seq($.where_keyword, repeat1($._signature_token))),
      optional(field('body', $.block)),
    )),

    return_type: $ => prec.right(choice(
      seq(choice($.type_identifier, $.identifier, seq($.identifier, repeat1($.member))), optional($.parenthesized)),
      $.bracketed,
      $.parenthesized,
      $.block,
      seq('fn', $.parenthesized, optional(seq('->', $.return_type))),
    )),

    _signature_token: $ => choice(
      $.where_keyword,
      'opaque',
      $.type_identifier,
      $.identifier,
      $.member,
      $.parenthesized,
      $.bracketed,
      $.string,
      $.operator,
      ',', ':', '->', '=',
      'fn',
    ),

    where_keyword: _ => 'where',

    type_definition: $ => prec.right(1, seq(
      optional('pub'),
      optional('opaque'),
      'type',
      field('name', $.type_identifier),
      optional($.parenthesized),
      choice($.block, seq('=', repeat1(choice($.type_identifier, $.identifier, $.member, $.parenthesized, $.bracketed, $.block, $.operator, ',', '->', 'fn', '..')))),
    )),

    import_declaration: $ => prec.right(seq(
      'import',
      field('path', $.module_path),
      optional(seq('as', $.identifier)),
    )),

    module_path: _ => token(seq(/[A-Za-z_.][A-Za-z0-9_.]*/, repeat(seq('/', /[A-Za-z0-9_.]+/)))),

    const_declaration: $ => prec(1, seq(
      optional('pub'),
      'const',
      field('name', choice($.identifier, $.type_identifier)),
      ':',
      repeat(choice($.type_identifier, $.identifier, $.member, $.parenthesized, $.bracketed, $.block, $.operator, ',', '->', 'fn', '..')),
      '=',
    )),

    test_declaration: $ => seq('test', field('name', $.string), field('body', $.block)),

    block: $ => seq('{', repeat($._item), '}'),
    parenthesized: $ => seq('(', repeat($._item), ')'),
    bracketed: $ => seq('[', repeat($._item), ']'),

    _token: $ => choice(
      $.lambda,
      $.block,
      $.parenthesized,
      $.bracketed,
      $.member,
      $.keyword,
      $.boolean,
      $.number,
      $.string,
      $.backquoted_string,
      $.type_identifier,
      $.identifier,
      $.operator,
      ',', ':', ';', '->', '=', '..', 'as', 'fn', 'where', 'opaque',
    ),

    lambda: $ => prec.dynamic(1, seq('fn', $.parenthesized, optional(seq('->', $.return_type)), $.block)),

    keyword: _ => choice('let', 'case', 'if', 'else', 'and', 'or', 'panic'),

    boolean: _ => choice('true', 'false'),

    member: $ => seq('.', field('name', choice($.identifier, $.type_identifier, $.number, alias('opaque', $.identifier)))),

    number: _ => token(choice(
      /0x[0-9a-fA-F_]+/,
      /0b[01_]+/,
      /0o[0-7_]+/,
      /[0-9][0-9_]*(\.[0-9][0-9_]*)?([eE][+-]?[0-9]+)?/,
    )),

    string: $ => seq(
      '"',
      repeat(choice(
        alias(token.immediate(prec(1, /[^"\\#]+/)), $.string_content),
        alias(token.immediate('#'), $.string_content),
        $.escape_sequence,
        $.interpolation,
      )),
      token.immediate('"'),
    ),

    backquoted_string: $ => seq(
      '`',
      repeat(choice(
        alias(token.immediate(prec(1, /[^`\\#]+/)), $.string_content),
        alias(token.immediate('#'), $.string_content),
        alias(token.immediate('\\'), $.string_content),
        alias(token.immediate(/\\[^`]/), $.escape_sequence),
        $.interpolation,
      )),
      token.immediate('`'),
    ),

    escape_sequence: _ => token.immediate(/\\./),

    interpolation: $ => seq(token.immediate('#{'), repeat($._item), '}'),

    type_identifier: _ => /[A-Z][A-Za-z0-9_]*/,

    identifier: _ => /[a-z_][A-Za-z0-9_]*/,

    operator: _ => token(choice(
      /[+\-*%<>=!&|^~?]+(\.[+\-*%<>=!&|^~?\/]+)*/,
      /\/([+\-*%<>=!&|^~?]+(\.[+\-*%<>=!&|^~?\/]+)*)?/,
    )),

    doc_comment: _ => token(prec(1, seq('///', /.*/))),

    comment: _ => token(seq('//', /.*/)),
  },
});
