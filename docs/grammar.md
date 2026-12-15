# Rule Language Grammar

The grammar below is implemented by `core/language/parser.py` — one method
per rule — and consumes the tokens produced by `core/language/lexer.py`.

## EBNF

```
rule          → "IF" or_expr "THEN" action EOF
command       → action EOF            (used by POST /run)
or_expr       → and_expr ( "OR" and_expr )*
and_expr      → comparison ( "AND" comparison )*
comparison    → primary ( ( ">" | "<" | ">=" | "<=" | "==" | "!=" ) primary )?
primary       → argument | "(" or_expr ")"
argument      → IDENTIFIER | NUMBER | TIME
action        → function_call
function_call → IDENTIFIER "(" [ argument ( "," argument )* ] ")"
```

## Tokens

| Token | Examples | Notes |
|---|---|---|
| `IF`, `THEN`, `AND`, `OR` | `IF`, `then` | Case-insensitive |
| `IDENTIFIER` | `temp`, `AC_livingroom` | Letters, digits, `_`; must not start with a digit |
| `NUMBER` | `28`, `21.5`, `-5` | Stored as `float` |
| `TIME` | `22:00`, `7:30` | `HH:MM`, validated by the parser (00:00–23:59, two-digit minutes) |
| Comparison | `>` `<` `>=` `<=` `==` `!=` | Looked up in the `SYMBOLS` table, longest match first |
| Punctuation | `(` `)` `,` | Same table |

## Precedence (tightest first)

1. Parentheses
2. Comparison (`>`, `<`, `>=`, `<=`, `==`, `!=`) — non-chaining: `a > b > c` is an error
3. `AND` (left-associative)
4. `OR` (left-associative)

Precedence is encoded in the grammar itself: each level calls the next,
tighter level, so no precedence table is needed.

## AST

| Node | Fields | Produced for |
|---|---|---|
| `Rule` | `condition`, `action` | the whole rule |
| `BinOp` | `op` (`"AND"` / `"OR"`), `left`, `right` | logical operators |
| `Condition` | `op` (`">"`, `"=="`, ...), `left`, `right` | comparisons |
| `Identifier` | `name` | sensor / variable / device names |
| `NumberLiteral` | `value` | numbers |
| `TimeLiteral` | `hour`, `minute` (+ `.minutes`) | times of day |
| `Action` | `call` | the THEN part |
| `FunctionCall` | `name`, `args` (tuple) | `turn_on(AC)` |

Example:

```
IF motion_detected AND door_open THEN turn_on(hallway_light)
```

```
Rule(
  condition=BinOp("AND", Identifier("motion_detected"), Identifier("door_open")),
  action=Action(FunctionCall("turn_on", (Identifier("hallway_light"),))))
```

## Errors

- `LexerError` — an unknown character, or a lone `=` / `!`.
- `ParseError` — the tokens do not match the grammar. The message says what
  was expected, what was found, and the character position.

Both carry a `.position` attribute.

## Out of scope for the parser

The parser only checks **syntax**. It does not check that a device or
function name exists — that is resolved by the interpreter / House.
