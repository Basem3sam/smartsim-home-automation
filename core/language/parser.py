"""
Recursive descent parser for the SmartSim rule language — Lab 8 & 9 concept:
syntactic analysis.

Grammar (one method below per rule):

    rule          -> "IF" or_expr "THEN" action EOF
    command       -> action EOF
    or_expr       -> and_expr ( "OR" and_expr )*
    and_expr      -> comparison ( "AND" comparison )*
    comparison    -> primary ( ( ">" | "<" | ">=" | "<=" | "==" | "!=" ) primary )?
    primary       -> argument | "(" or_expr ")"
    argument      -> IDENTIFIER | NUMBER | TIME
    action        -> function_call
    function_call -> IDENTIFIER "(" [ argument ( "," argument )* ] ")"

Operator precedence comes from the grammar itself: AND sits one level
deeper than OR, so it binds tighter, and comparisons sit deeper still.
"""

from core.errors import SmartSimError
from core.language.ast_nodes import (
    Action,
    BinOp,
    Condition,
    FunctionCall,
    Identifier,
    NumberLiteral,
    Rule,
    TimeLiteral,
)
from core.language.lexer import Token, TokenType, tokenize

COMPARISON_OPS = (
    TokenType.GT,
    TokenType.LT,
    TokenType.GTE,
    TokenType.LTE,
    TokenType.EQ,
    TokenType.NEQ,
)


class ParseError(SmartSimError):
    """Raised when the token stream does not match the rule grammar."""

    def __init__(self, message: str, position: int):
        super().__init__(f"{message} (at position {position})")
        self.position = position


class Parser:
    def __init__(self, tokens: list):
        self.tokens = tokens
        self.pos = 0

    # ---------- helpers ----------

    def _peek(self) -> Token:
        return self.tokens[self.pos]

    def _advance(self) -> Token:
        token = self.tokens[self.pos]
        if token.type is not TokenType.EOF:
            self.pos += 1
        return token

    def _check(self, *types) -> bool:
        return self._peek().type in types

    def _match(self, *types):
        """Consume and return the next token if it has one of `types`."""
        if self._check(*types):
            return self._advance()
        return None

    @staticmethod
    def _describe(token: Token) -> str:
        if token.type is TokenType.EOF:
            return "end of input"
        return repr(token.value)

    def _expect(self, token_type: TokenType, what: str) -> Token:
        token = self._peek()
        if token.type is not token_type:
            raise ParseError(
                f"Expected {what} but found {self._describe(token)}",
                token.position,
            )
        return self._advance()

    # ---------- grammar rules ----------

    def parse_rule(self) -> Rule:
        self._expect(TokenType.IF, "'IF'")
        condition = self._or_expr()
        self._expect(TokenType.THEN, "'THEN'")
        action = self._action()
        self._expect_end("rule")
        return Rule(condition, action)

    def parse_command(self) -> Action:
        """command -> action EOF   e.g. turn_on(hallway_light), run right away."""
        action = self._action()
        self._expect_end("command")
        return action

    def _expect_end(self, what: str) -> None:
        token = self._peek()
        if token.type is not TokenType.EOF:
            raise ParseError(
                f"Unexpected {self._describe(token)} after the end of the {what}",
                token.position,
            )

    def _or_expr(self):
        left = self._and_expr()
        while self._match(TokenType.OR):
            right = self._and_expr()
            left = BinOp("OR", left, right)
        return left

    def _and_expr(self):
        left = self._comparison()
        while self._match(TokenType.AND):
            right = self._comparison()
            left = BinOp("AND", left, right)
        return left

    def _comparison(self):
        left = self._primary()
        if self._check(*COMPARISON_OPS):
            operator = self._advance()
            right = self._primary()
            if self._check(*COMPARISON_OPS):
                raise ParseError(
                    "Chained comparisons are not allowed; "
                    "combine them with AND/OR instead",
                    self._peek().position,
                )
            return Condition(operator.value, left, right)
        return left

    def _primary(self):
        if self._match(TokenType.LPAREN):
            expr = self._or_expr()
            self._expect(TokenType.RPAREN, "')'")
            return expr
        return self._argument()

    def _argument(self):
        token = self._peek()
        if token.type is TokenType.IDENTIFIER:
            self._advance()
            return Identifier(token.value)
        if token.type is TokenType.NUMBER:
            self._advance()
            return NumberLiteral(token.value)
        if token.type is TokenType.TIME:
            self._advance()
            return self._make_time(token)
        raise ParseError(
            "Expected a value (identifier, number or time) "
            f"but found {self._describe(token)}",
            token.position,
        )

    @staticmethod
    def _make_time(token: Token) -> TimeLiteral:
        hour_text, minute_text = token.value.split(":")
        hour = int(hour_text)
        minute = int(minute_text)
        if len(minute_text) != 2 or not (0 <= hour <= 23) or not (0 <= minute <= 59):
            raise ParseError(
                f"Invalid time {token.value!r}; expected HH:MM between 00:00 and 23:59",
                token.position,
            )
        return TimeLiteral(hour, minute)

    def _action(self) -> Action:
        return Action(self._function_call())

    def _function_call(self) -> FunctionCall:
        name = self._expect(TokenType.IDENTIFIER, "an action name")
        self._expect(TokenType.LPAREN, "'('")

        args = []
        if not self._check(TokenType.RPAREN):
            args.append(self._argument())
            while self._match(TokenType.COMMA):
                args.append(self._argument())

        self._expect(TokenType.RPAREN, "')'")
        return FunctionCall(name.value, tuple(args))


def parse(text: str) -> Rule:
    """Convenience wrapper: tokenize and parse a rule string in one call."""
    return Parser(tokenize(text)).parse_rule()


def parse_command(text: str) -> Action:
    """Tokenize and parse a single action such as turn_on(hallway_light)."""
    return Parser(tokenize(text)).parse_command()
