from tokens import (
    KEYWORDS,
    ONE_CHAR_TOKENS,
    TWO_CHAR_TOKENS,
    Token,
    TokenType,
)


class LexicalError(Exception):
    """خطای لغوی همراه با شماره سطر و ستون دقیق."""

    def __init__(self, message: str, line: int, column: int):
        super().__init__(f"Lexical Error at Line {line}, Column {column}: {message}")
        self.line = line
        self.column = column


class Lexer:
    def __init__(self, source: str):
        # یکسان‌سازی پایان خطوط تا شمارش سطر و ستون در سیستم‌عامل‌های مختلف دقیق بماند
        self.source = source.replace("\r\n", "\n").replace("\r", "\n")
        self.length = len(self.source)
        self.pos = 0
        self.line = 1
        self.column = 1

    # --- متدهای پایه حرکت روی متن ---

    def is_at_end(self) -> bool:
        return self.pos >= self.length

    def peek(self, offset: int = 0) -> str:
        target = self.pos + offset
        if target >= self.length:
            return ""
        return self.source[target]

    def advance(self) -> str:
        if self.is_at_end():
            return ""

        char = self.source[self.pos]
        self.pos += 1

        if char == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1

        return char

    # --- متدهای کمکی تشخیص کاراکترهای مجاز ASCII ---

    @staticmethod
    def is_ident_start(char: str) -> bool:
        return ("a" <= char <= "z") or ("A" <= char <= "Z") or char == "_"

    @staticmethod
    def is_ident_part(char: str) -> bool:
        return Lexer.is_ident_start(char) or ("0" <= char <= "9")

    @staticmethod
    def is_digit(char: str) -> bool:
        return "0" <= char <= "9"

    # --- رد کردن فضای خالی و کامنت‌های تودرتو ---

    def skip_whitespace_and_comments(self) -> None:
        while not self.is_at_end():
            char = self.peek()

            if char in (" ", "\t", "\n"):
                self.advance()
            elif char == "/" and self.peek(1) == "*":
                self.skip_nested_comment()
            else:
                break

    def skip_nested_comment(self) -> None:
        start_line, start_col = self.line, self.column

        # مصرف /* ابتدایی
        self.advance()
        self.advance()
        depth = 1

        while depth > 0 and not self.is_at_end():
            if self.peek() == "/" and self.peek(1) == "*":
                self.advance()
                self.advance()
                depth += 1
            elif self.peek() == "*" and self.peek(1) == "/":
                self.advance()
                self.advance()
                depth -= 1
            else:
                self.advance()

        if depth > 0:
            raise LexicalError("Unterminated comment block", start_line, start_col)

    # --- متدهای خواندن توکن‌ها ---

    def read_identifier_or_keyword(self) -> Token:
        start_line, start_col = self.line, self.column
        chars = []

        while not self.is_at_end() and self.is_ident_part(self.peek()):
            chars.append(self.advance())

        lexeme = "".join(chars)
        token_type = KEYWORDS.get(lexeme, TokenType.ID)
        return Token(token_type, lexeme, start_line, start_col)

    def read_number(self) -> Token:
        start_line, start_col = self.line, self.column
        chars = []

        while not self.is_at_end() and self.is_digit(self.peek()):
            chars.append(self.advance())

        return Token(TokenType.NUMBER, "".join(chars), start_line, start_col)

    def read_multiline_string(self) -> Token:
        start_line, start_col = self.line, self.column
        # مصرف """ ابتدایی
        chars = [self.advance(), self.advance(), self.advance()]

        while not self.is_at_end():
            if self.peek() == "\\" and self.peek(1) != "":
                chars.append(self.advance())
                chars.append(self.advance())
            elif (
                self.peek() == '"'
                and self.peek(1) == '"'
                and self.peek(2) == '"'
            ):
                chars.append(self.advance())
                chars.append(self.advance())
                chars.append(self.advance())
                return Token(TokenType.MSTRING, "".join(chars), start_line, start_col)
            else:
                chars.append(self.advance())

        raise LexicalError("Unterminated multi-line string", start_line, start_col)

    def read_string(self) -> Token:
        start_line, start_col = self.line, self.column
        quote = self.advance()
        chars = [quote]

        while not self.is_at_end():
            char = self.peek()

            if char == "\n":
                raise LexicalError("Unterminated string literal", start_line, start_col)

            if char == "\\":
                chars.append(self.advance())
                if self.is_at_end() or self.peek() == "\n":
                    raise LexicalError("Unterminated string literal", start_line, start_col)
                chars.append(self.advance())
            elif char == quote:
                chars.append(self.advance())
                return Token(TokenType.STRING, "".join(chars), start_line, start_col)
            else:
                chars.append(self.advance())

        raise LexicalError("Unterminated string literal", start_line, start_col)

    # --- تولید توکن بعدی و کل لیست توکن‌ها ---

    def next_token(self) -> Token:
        self.skip_whitespace_and_comments()

        if self.is_at_end():
            return Token(TokenType.EOF, "", self.line, self.column)

        start_line, start_col = self.line, self.column
        char = self.peek()

        # ۱. رشته چندخطی (باید قبل از رشته تک‌خطی چک شود)
        if char == '"' and self.peek(1) == '"' and self.peek(2) == '"':
            return self.read_multiline_string()

        # ۲. رشته معمولی با " یا '
        if char in ('"', "'"):
            return self.read_string()

        # ۳. شناسه یا کلمه کلیدی
        if self.is_ident_start(char):
            return self.read_identifier_or_keyword()

        # ۴. عدد صحیح
        if self.is_digit(char):
            return self.read_number()

        # ۵. عملگرهای دوکاراکتری (Maximal Munch)
        two_chars = char + self.peek(1)
        if two_chars in TWO_CHAR_TOKENS:
            self.advance()
            self.advance()
            return Token(TWO_CHAR_TOKENS[two_chars], two_chars, start_line, start_col)

        # ۶. عملگرها و جداکننده‌های تک‌کاراکتری
        if char in ONE_CHAR_TOKENS:
            self.advance()
            return Token(ONE_CHAR_TOKENS[char], char, start_line, start_col)

        # ۷. کاراکتر غیرمجاز
        raise LexicalError(f"Unexpected character: {char!r}", start_line, start_col)

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        while True:
            token = self.next_token()
            if token.type == TokenType.EOF:
                break
            tokens.append(token)
        return tokens
