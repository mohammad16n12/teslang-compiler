from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ast_nodes import (
    ArrayLiteral,
    AssignExpr,
    BinaryOp,
    Block,
    CallExpr,
    DoWhileStmt,
    ErrorExpr,
    ErrorStmt,
    Expr,
    ExprStmt,
    FuncDecl,
    Identifier,
    IfStmt,
    IndexExpr,
    IntLiteral,
    LoopStmt,
    MStringLiteral,
    Param,
    Program,
    ReturnStmt,
    Stmt,
    StringLiteral,
    TernaryOp,
    TypeNode,
    UnaryOp,
    VarDecl,
    WhileStmt,
)
from tokens import Token, TokenType


TYPE_TOKEN_TYPES = (
    TokenType.INT,
    TokenType.ARRAY,
    TokenType.TEXT,
    TokenType.MTEXT,
    TokenType.BOOL,
    TokenType.VOID,
)

STMT_SYNC_TYPES = (
    TokenType.SEMI_COLON,
    TokenType.RCURLYEBR,
    TokenType.DEF,
    TokenType.LET,
    TokenType.IF,
    TokenType.WHILE,
    TokenType.DO,
    TokenType.LOOP,
    TokenType.RETURN,
)

EXPR_START_TYPES = (
    TokenType.ID,
    TokenType.LEN,
    TokenType.NUMBER,
    TokenType.STRING,
    TokenType.MSTRING,
    TokenType.LPAREN,
    TokenType.LSQUAREBR,
    TokenType.PLUS,
    TokenType.MINUS,
    TokenType.NOT,
)


@dataclass
class ParseError:
    """خطای نحوی همراه با موقعیت دقیق و نام تابع دربرگیرنده."""

    message: str
    line: int
    column: int
    function_name: Optional[str] = None

    def __str__(self) -> str:
        prefix = f"function '{self.function_name}': " if self.function_name else ""
        return f"Syntax Error at Line {self.line}, Column {self.column}:\n{prefix}{self.message}"


class Parser:
    """تحلیلگر نحوی Teslang با ترکیب Recursive Descent و اولویت عملگرها (Precedence Climbing)."""

    def __init__(self, tokens: list[Token]):
        self.tokens = list(tokens)
        if not self.tokens or self.tokens[-1].type != TokenType.EOF:
            if self.tokens:
                last = self.tokens[-1]
                eof_line, eof_col = last.line, last.column + len(last.value)
            else:
                eof_line, eof_col = 1, 1
            self.tokens.append(Token(TokenType.EOF, "", eof_line, eof_col))

        self.pos = 0
        self.errors: list[ParseError] = []
        self._function_stack: list[str] = []

    # --- متدهای کمکی حرکت و همگام‌سازی روی جریان توکن‌ها ---

    def is_at_end(self) -> bool:
        return self.peek().type == TokenType.EOF

    def peek(self, offset: int = 0) -> Token:
        target = self.pos + offset
        if target >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[target]

    def previous(self) -> Token:
        if self.pos == 0:
            return self.tokens[0]
        return self.tokens[self.pos - 1]

    def advance(self) -> Token:
        if not self.is_at_end():
            self.pos += 1
        return self.previous()

    def check(self, *types: TokenType) -> bool:
        return self.peek().type in types

    def match(self, *types: TokenType) -> Optional[Token]:
        if self.check(*types):
            return self.advance()
        return None

    def add_error(self, message: str, line: int, column: int) -> None:
        func_name = self._function_stack[-1] if self._function_stack else None
        self.errors.append(ParseError(message, line, column, func_name))

    def expect(self, token_type: TokenType, message: str) -> Optional[Token]:
        if self.check(token_type):
            return self.advance()
        tok = self.peek()
        self.add_error(message, tok.line, tok.column)
        return None

    def synchronize_stmt(self, force_advance_on_other: bool = True) -> None:
        """بازیابی Panic-Mode در سطح دستور با تضمین پیشرفت جریان توکن‌ها."""
        if self.is_at_end():
            return

        if force_advance_on_other and not self.check(*STMT_SYNC_TYPES):
            self.advance()

        while not self.is_at_end():
            if self.check(TokenType.SEMI_COLON):
                self.advance()
                return
            if self.check(*STMT_SYNC_TYPES):
                return
            self.advance()

    def synchronize_top_level(self) -> None:
        """بازیابی خطا در سطح برنامه تا شروع تابع بعدی."""
        if not self.is_at_end():
            self.advance()
        while not self.is_at_end() and not self.check(TokenType.DEF):
            self.advance()

    # --- نقطه ورود و قواعد سطح بالای برنامه ---

    def parse(self) -> Program:
        start_tok = self.peek()
        functions: list[FuncDecl] = []

        while not self.is_at_end():
            if self.check(TokenType.DEF):
                functions.append(self.parse_func_decl())
            else:
                tok = self.peek()
                self.add_error(
                    f"Expected top-level function declaration 'def', got '{tok.value or tok.type.value}'",
                    tok.line,
                    tok.column,
                )
                self.synchronize_top_level()

        return Program(start_tok.line, start_tok.column, functions)

    def parse_type(self) -> TypeNode:
        """خواندن نوع داده (۶ نوع مجاز یا شناسه جهت تشخیص تایپ جعلی در تحلیل معنایی)."""
        tok = self.peek()
        if self.check(*TYPE_TOKEN_TYPES, TokenType.ID):
            self.advance()
            return TypeNode(tok.line, tok.column, tok.value)

        self.add_error(
            f"Expected type name, got '{tok.value or tok.type.value}'",
            tok.line,
            tok.column,
        )
        return TypeNode(tok.line, tok.column, "<error>")

    def parse_func_decl(self) -> FuncDecl:
        def_tok = self.advance()  # مصرف def

        if self.check(TokenType.ID):
            name_tok = self.advance()
            func_name = name_tok.value
        else:
            tok = self.peek()
            self.add_error(
                f"Expected function name after 'def', got '{tok.value or tok.type.value}'",
                tok.line,
                tok.column,
            )
            func_name = "<anonymous>"
            if not self.check(TokenType.LPAREN, TokenType.EOF):
                self.advance()

        self._function_stack.append(func_name)
        try:
            self.expect(TokenType.LPAREN, f"Expected '(' after function name '{func_name}'")
            params = self._parse_param_list()
            self.expect(TokenType.RPAREN, "Expected ')' after parameter list")

            if not self.match(TokenType.ARROW):
                tok = self.peek()
                self.add_error(
                    f"Expected '->' before return type, got '{tok.value or tok.type.value}'",
                    tok.line,
                    tok.column,
                )
                # اگر اشتباهاً => یا : گذاشته شده باشد مصرفش می‌کنیم تا نوع خروجی از دست نرود
                if self.check(TokenType.FAT_ARROW, TokenType.COLON):
                    self.advance()

            return_type = self.parse_type()

            if arrow_tok := self.match(TokenType.FAT_ARROW):
                is_arrow = True
                ret_tok = self.expect(TokenType.RETURN, "Expected 'return' after '=>'")
                ret_line = ret_tok.line if ret_tok else arrow_tok.line
                ret_col = ret_tok.column if ret_tok else arrow_tok.column

                if self.match(TokenType.SEMI_COLON):
                    ret_stmt = ReturnStmt(ret_line, ret_col, value=None)
                else:
                    expr = self.parse_expr()
                    if not self.expect(TokenType.SEMI_COLON, "Expected ';' after single-line function return"):
                        self.synchronize_stmt()
                    ret_stmt = ReturnStmt(ret_line, ret_col, value=expr)

                body = Block(ret_line, ret_col, [ret_stmt])
            else:
                is_arrow = False
                body = self._parse_block_or_recover(
                    "Expected '{' or '=>' after function return type"
                )

            return FuncDecl(
                def_tok.line,
                def_tok.column,
                func_name,
                params,
                return_type,
                body,
                is_arrow=is_arrow,
            )
        finally:
            self._function_stack.pop()

    def _parse_param_list(self) -> list[Param]:
        params: list[Param] = []
        if self.check(TokenType.RPAREN, TokenType.ARROW, TokenType.LCURLYEBR, TokenType.EOF):
            return params

        while True:
            if self.check(TokenType.RPAREN):
                prev = self.previous()
                self.add_error("Trailing ',' in parameter list", prev.line, prev.column)
                break

            if not self.check(TokenType.ID):
                tok = self.peek()
                self.add_error(
                    f"Expected parameter name, got '{tok.value or tok.type.value}'",
                    tok.line,
                    tok.column,
                )
                while not self.is_at_end() and not self.check(
                    TokenType.COMMA,
                    TokenType.RPAREN,
                    TokenType.ARROW,
                    TokenType.LCURLYEBR,
                    TokenType.DEF,
                ):
                    self.advance()
                if self.match(TokenType.COMMA):
                    continue
                break

            param_tok = self.advance()
            if not self.match(TokenType.AS):
                tok = self.peek()
                self.add_error(
                    f"Expected 'as' after parameter '{param_tok.value}', got '{tok.value or tok.type.value}'",
                    tok.line,
                    tok.column,
                )
                if self.check(TokenType.COLON):
                    self.advance()

            param_type = self.parse_type()
            params.append(Param(param_tok.line, param_tok.column, param_tok.value, param_type))

            if self.match(TokenType.COMMA):
                continue
            if self.check(TokenType.RPAREN):
                break
            if self.check(TokenType.ARROW, TokenType.LCURLYEBR, TokenType.DEF, TokenType.EOF):
                break

            tok = self.peek()
            self.add_error(
                f"Expected ',' or ')' in parameter list, got '{tok.value or tok.type.value}'",
                tok.line,
                tok.column,
            )
            while not self.is_at_end() and not self.check(
                TokenType.COMMA,
                TokenType.RPAREN,
                TokenType.ARROW,
                TokenType.LCURLYEBR,
                TokenType.DEF,
            ):
                self.advance()
            if self.match(TokenType.COMMA):
                continue
            break

        return params

    # --- بلوک و دستورات ---

    def parse_block(self) -> Block:
        lbrace = self.expect(TokenType.LCURLYEBR, "Expected '{'")
        line = lbrace.line if lbrace else self.peek().line
        col = lbrace.column if lbrace else self.peek().column

        statements: list[Stmt] = []
        while not self.check(TokenType.RCURLYEBR) and not self.is_at_end():
            start_pos = self.pos
            statements.append(self.parse_stmt())
            if self.pos == start_pos:
                # تضمین پیشرفت برای جلوگیری از حلقه بی‌نهایت در هر حالت بازیابی
                self.advance()

        self.expect(TokenType.RCURLYEBR, "Expected '}' to close block")
        return Block(line, col, statements)

    def _parse_block_or_recover(self, error_message: str) -> Block:
        if self.check(TokenType.LCURLYEBR):
            return self.parse_block()

        tok = self.peek()
        self.add_error(error_message, tok.line, tok.column)

        # رد کردن توکن‌های سرگردان تا رسیدن به { یا مرز دستور/بلوک بعدی
        while not self.is_at_end() and not self.check(
            TokenType.LCURLYEBR,
            TokenType.ELSE,
            *STMT_SYNC_TYPES,
        ):
            self.advance()

        if self.check(TokenType.LCURLYEBR):
            return self.parse_block()

        return Block(tok.line, tok.column, [])

    def parse_stmt(self) -> Stmt:
        tok = self.peek()

        if tok.type == TokenType.DEF:
            return self.parse_func_decl()
        if tok.type == TokenType.LET:
            return self.parse_var_decl()
        if tok.type == TokenType.IF:
            return self.parse_if_stmt()
        if tok.type == TokenType.WHILE:
            return self.parse_while_stmt()
        if tok.type == TokenType.DO:
            return self.parse_do_while_stmt()
        if tok.type == TokenType.LOOP:
            return self.parse_loop_stmt()
        if tok.type == TokenType.LCURLYEBR:
            return self.parse_block()
        if tok.type == TokenType.RETURN:
            return self.parse_return_stmt()

        if tok.type in EXPR_START_TYPES:
            expr = self.parse_expr()
            if not self.expect(TokenType.SEMI_COLON, "Expected ';' after expression"):
                self.synchronize_stmt(force_advance_on_other=True)
            return ExprStmt(expr.line, expr.column, expr)

        self.add_error(
            f"Unexpected token '{tok.value or tok.type.value}' at start of statement",
            tok.line,
            tok.column,
        )
        self.advance()
        if tok.type != TokenType.SEMI_COLON:
            self.synchronize_stmt(force_advance_on_other=False)
        return ErrorStmt(tok.line, tok.column)

    def parse_var_decl(self) -> VarDecl | ErrorStmt:
        let_tok = self.advance()  # مصرف let

        if self.check(TokenType.ID):
            name_tok = self.advance()
            var_name = name_tok.value
        else:
            tok = self.peek()
            self.add_error(
                f"Expected variable name after 'let', got '{tok.value or tok.type.value}'",
                tok.line,
                tok.column,
            )
            self.synchronize_stmt(force_advance_on_other=False)
            return ErrorStmt(let_tok.line, let_tok.column)

        if not self.match(TokenType.COLON):
            tok = self.peek()
            self.add_error(
                f"Expected ':' after variable name '{var_name}', got '{tok.value or tok.type.value}'",
                tok.line,
                tok.column,
            )
            if self.check(TokenType.AS):
                self.advance()

        var_type = self.parse_type()
        initializer: Optional[Expr] = None

        if self.match(TokenType.EQ):
            initializer = self.parse_expr()

        if not self.expect(TokenType.SEMI_COLON, "Expected ';' after variable declaration"):
            self.synchronize_stmt(force_advance_on_other=True)

        return VarDecl(let_tok.line, let_tok.column, var_name, var_type, initializer)

    def parse_if_stmt(self) -> IfStmt:
        if_tok = self.advance()  # مصرف if
        self.expect(TokenType.LPAREN, "Expected '(' after 'if'")

        if self.check(TokenType.RPAREN):
            tok = self.peek()
            self.add_error("Expected condition expression inside 'if (...)'", tok.line, tok.column)
            condition: Expr = ErrorExpr(tok.line, tok.column)
        else:
            condition = self.parse_expr()

        self.expect(TokenType.RPAREN, "Expected ')' after 'if' condition")
        then_branch = self._parse_block_or_recover("Expected '{' after 'if (...)'")

        else_branch: Optional[Block] = None
        if self.match(TokenType.ELSE):
            else_branch = self._parse_block_or_recover("Expected '{' after 'else'")

        return IfStmt(if_tok.line, if_tok.column, condition, then_branch, else_branch)

    def parse_while_stmt(self) -> WhileStmt:
        while_tok = self.advance()  # مصرف while
        self.expect(TokenType.LPAREN, "Expected '(' after 'while'")

        if self.check(TokenType.RPAREN):
            tok = self.peek()
            self.add_error(
                "Expected condition expression inside 'while (...)'", tok.line, tok.column
            )
            condition: Expr = ErrorExpr(tok.line, tok.column)
        else:
            condition = self.parse_expr()

        self.expect(TokenType.RPAREN, "Expected ')' after 'while' condition")
        body = self._parse_block_or_recover("Expected '{' after 'while (...)'")

        return WhileStmt(while_tok.line, while_tok.column, condition, body)

    def parse_do_while_stmt(self) -> DoWhileStmt:
        do_tok = self.advance()  # مصرف do
        body = self._parse_block_or_recover("Expected '{' after 'do'")

        self.expect(TokenType.WHILE, "Expected 'while' after 'do' block")
        self.expect(TokenType.LPAREN, "Expected '(' after 'while'")

        if self.check(TokenType.RPAREN):
            tok = self.peek()
            self.add_error(
                "Expected condition expression inside 'do ... while (...)'",
                tok.line,
                tok.column,
            )
            condition: Expr = ErrorExpr(tok.line, tok.column)
        else:
            condition = self.parse_expr()

        self.expect(TokenType.RPAREN, "Expected ')' after 'while' condition")
        if not self.expect(TokenType.SEMI_COLON, "Expected ';' after 'do ... while (...)'"):
            self.synchronize_stmt(force_advance_on_other=True)

        return DoWhileStmt(do_tok.line, do_tok.column, body, condition)

    def parse_loop_stmt(self) -> LoopStmt:
        loop_tok = self.advance()  # مصرف loop
        self.expect(TokenType.LPAREN, "Expected '(' after 'loop'")

        if self.check(TokenType.ID):
            var_tok = self.advance()
            var_name = var_tok.value
            var_line, var_col = var_tok.line, var_tok.column
        else:
            tok = self.peek()
            self.add_error(
                f"Expected loop counter identifier, got '{tok.value or tok.type.value}'",
                tok.line,
                tok.column,
            )
            var_name = "<error>"
            var_line, var_col = tok.line, tok.column
            if not self.check(TokenType.FROM, TokenType.RPAREN, TokenType.LCURLYEBR, TokenType.EOF):
                self.advance()

        self.expect(TokenType.FROM, "Expected 'from' after loop counter")
        start_expr = self.parse_expr()
        self.expect(TokenType.TO, "Expected 'to' in loop range")
        end_expr = self.parse_expr()
        self.expect(TokenType.RPAREN, "Expected ')' after loop header")

        body = self._parse_block_or_recover("Expected '{' after 'loop (...)'")
        return LoopStmt(
            loop_tok.line,
            loop_tok.column,
            var_name,
            start_expr,
            end_expr,
            body,
            var_line=var_line,
            var_column=var_col,
        )

    def parse_return_stmt(self) -> ReturnStmt:
        ret_tok = self.advance()  # مصرف return
        if self.match(TokenType.SEMI_COLON):
            return ReturnStmt(ret_tok.line, ret_tok.column, value=None)

        value = self.parse_expr()
        if not self.expect(TokenType.SEMI_COLON, "Expected ';' after return statement"):
            self.synchronize_stmt(force_advance_on_other=True)

        return ReturnStmt(ret_tok.line, ret_tok.column, value=value)

    # --- عبارات با اولویت و شرکت‌پذیری دقیق ---

    def parse_expr(self) -> Expr:
        return self.parse_assignment()

    def parse_assignment(self) -> Expr:
        left = self.parse_ternary()

        if eq_tok := self.match(TokenType.EQ):
            right = self.parse_assignment()  # راست‌شرکت‌پذیر
            if isinstance(left, (Identifier, IndexExpr)):
                return AssignExpr(eq_tok.line, eq_tok.column, left, right)
            if not isinstance(left, ErrorExpr):
                self.add_error(
                    "Invalid assignment target; expected variable or array element",
                    left.line,
                    left.column,
                )
            return ErrorExpr(eq_tok.line, eq_tok.column)

        return left

    def parse_ternary(self) -> Expr:
        expr = self.parse_logical_or()

        if q_tok := self.match(TokenType.QUESTION):
            true_expr = self.parse_expr()
            self.expect(TokenType.COLON, "Expected ':' in ternary expression")
            false_expr = self.parse_ternary()  # راست‌شرکت‌پذیر
            return TernaryOp(q_tok.line, q_tok.column, expr, true_expr, false_expr)

        return expr

    def parse_logical_or(self) -> Expr:
        expr = self.parse_logical_and()
        while op := self.match(TokenType.OR):
            right = self.parse_logical_and()
            expr = BinaryOp(op.line, op.column, op.value, expr, right)
        return expr

    def parse_logical_and(self) -> Expr:
        expr = self.parse_equality()
        while op := self.match(TokenType.AND):
            right = self.parse_equality()
            expr = BinaryOp(op.line, op.column, op.value, expr, right)
        return expr

    def parse_equality(self) -> Expr:
        expr = self.parse_relational()
        while op := self.match(TokenType.EQ_EQ, TokenType.NOT_EQ):
            right = self.parse_relational()
            expr = BinaryOp(op.line, op.column, op.value, expr, right)
        return expr

    def parse_relational(self) -> Expr:
        expr = self.parse_additive()
        while op := self.match(
            TokenType.LESS_THAN,
            TokenType.LESS_EQ,
            TokenType.GREATER_THAN,
            TokenType.GREATER_EQ,
        ):
            right = self.parse_additive()
            expr = BinaryOp(op.line, op.column, op.value, expr, right)
        return expr

    def parse_additive(self) -> Expr:
        expr = self.parse_multiplicative()
        while op := self.match(TokenType.PLUS, TokenType.MINUS):
            right = self.parse_multiplicative()
            expr = BinaryOp(op.line, op.column, op.value, expr, right)
        return expr

    def parse_multiplicative(self) -> Expr:
        expr = self.parse_unary()
        while op := self.match(TokenType.MULT, TokenType.DIV):
            right = self.parse_unary()
            expr = BinaryOp(op.line, op.column, op.value, expr, right)
        return expr

    def parse_unary(self) -> Expr:
        if op := self.match(TokenType.NOT, TokenType.PLUS, TokenType.MINUS):
            operand = self.parse_unary()  # راست‌شرکت‌پذیر
            return UnaryOp(op.line, op.column, op.value, operand)
        return self.parse_postfix()

    def parse_postfix(self) -> Expr:
        expr = self.parse_primary()

        while True:
            if lbrack := self.match(TokenType.LSQUAREBR):
                if self.check(TokenType.RSQUAREBR):
                    tok = self.peek()
                    self.add_error(
                        "Expected index expression inside '[...]'", tok.line, tok.column
                    )
                    self.advance()
                    expr = IndexExpr(
                        lbrack.line,
                        lbrack.column,
                        expr,
                        ErrorExpr(tok.line, tok.column),
                    )
                else:
                    index = self.parse_expr()
                    self.expect(TokenType.RSQUAREBR, "Expected ']' after array index")
                    expr = IndexExpr(lbrack.line, lbrack.column, expr, index)
            elif lparen := self.match(TokenType.LPAREN):
                # فراخوانی مستقیم فقط روی ID(...) و LEN(...) مجاز است
                self.add_error(
                    "Invalid function call target; expected function identifier before '('",
                    lparen.line,
                    lparen.column,
                )
                self._parse_arg_list(TokenType.RPAREN)
                self.expect(TokenType.RPAREN, "Expected ')' after arguments")
                expr = ErrorExpr(lparen.line, lparen.column)
            else:
                break

        return expr

    def parse_primary(self) -> Expr:
        tok = self.peek()

        if tok.type == TokenType.NUMBER:
            self.advance()
            return IntLiteral(tok.line, tok.column, int(tok.value))

        if tok.type == TokenType.STRING:
            self.advance()
            return StringLiteral(tok.line, tok.column, tok.value)

        if tok.type == TokenType.MSTRING:
            self.advance()
            return MStringLiteral(tok.line, tok.column, tok.value)

        if tok.type == TokenType.ID:
            self.advance()
            if self.match(TokenType.LPAREN):
                args = self._parse_arg_list(TokenType.RPAREN)
                self.expect(TokenType.RPAREN, "Expected ')' after function arguments")
                return CallExpr(tok.line, tok.column, tok.value, args)
            return Identifier(tok.line, tok.column, tok.value)

        if tok.type == TokenType.LEN:
            self.advance()
            if self.match(TokenType.LPAREN):
                args = self._parse_arg_list(TokenType.RPAREN)
                self.expect(TokenType.RPAREN, "Expected ')' after 'length' arguments")
                return CallExpr(tok.line, tok.column, "length", args)
            next_tok = self.peek()
            self.add_error("Expected '(' after 'length'", next_tok.line, next_tok.column)
            return ErrorExpr(tok.line, tok.column)

        if tok.type == TokenType.LPAREN:
            self.advance()
            if self.check(TokenType.RPAREN):
                close_tok = self.peek()
                self.add_error(
                    "Expected expression inside '()'", close_tok.line, close_tok.column
                )
                self.advance()
                return ErrorExpr(tok.line, tok.column)
            inner = self.parse_expr()
            self.expect(TokenType.RPAREN, "Expected ')' after expression")
            return inner

        if tok.type == TokenType.LSQUAREBR:
            self.advance()
            elements = self._parse_arg_list(TokenType.RSQUAREBR)
            self.expect(TokenType.RSQUAREBR, "Expected ']' after array elements")
            return ArrayLiteral(tok.line, tok.column, elements)

        self.add_error(
            f"Expected expression, got '{tok.value or tok.type.value}'",
            tok.line,
            tok.column,
        )
        return ErrorExpr(tok.line, tok.column)

    def _parse_arg_list(self, closing: TokenType = TokenType.RPAREN) -> list[Expr]:
        args: list[Expr] = []
        if self.check(closing) or self.is_at_end():
            return args

        closing_char = ")" if closing == TokenType.RPAREN else "]"

        while True:
            if self.check(closing):
                prev = self.previous()
                self.add_error(f"Trailing ',' before '{closing_char}'", prev.line, prev.column)
                break

            before_pos = self.pos
            args.append(self.parse_expr())

            if self.pos == before_pos:
                if not self.check(
                    TokenType.COMMA,
                    closing,
                    TokenType.SEMI_COLON,
                    TokenType.RCURLYEBR,
                    TokenType.EOF,
                ):
                    self.advance()
                else:
                    break

            if self.match(TokenType.COMMA):
                continue
            if self.check(closing):
                break

            if not self.check(TokenType.SEMI_COLON, TokenType.RCURLYEBR, TokenType.EOF):
                tok = self.peek()
                self.add_error(
                    f"Expected ',' or '{closing_char}', got '{tok.value or tok.type.value}'",
                    tok.line,
                    tok.column,
                )
                while not self.is_at_end() and not self.check(
                    TokenType.COMMA,
                    closing,
                    TokenType.SEMI_COLON,
                    TokenType.RCURLYEBR,
                ):
                    self.advance()
                if self.match(TokenType.COMMA):
                    continue
            break

        return args
