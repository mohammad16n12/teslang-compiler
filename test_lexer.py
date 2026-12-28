import unittest

from lexer import Lexer, LexicalError
from tokens import Token, TokenType


class TestTeslangLexer(unittest.TestCase):
    def test_sample_program_positions_and_nested_comment(self):
        code = (
            "def sum(numlist as array) -> int\n"
            "{\n"
            "    let result : int = 0;\n"
            "    loop (i from 0 to length(numlist))\n"
            "    {\n"
            "        /* this is\n"
            "        /* a nested */\n"
            "        Comment */\n"
            "        if (i < 5)\n"
            "        {\n"
            "            result = result + numlist[i];\n"
            "        }\n"
            "    }\n"
            "    return result;\n"
            "}\n"
        )
        tokens = Lexer(code).tokenize()

        self.assertEqual(tokens[0], Token(TokenType.DEF, "def", 1, 1))
        self.assertEqual(tokens[7], Token(TokenType.ARROW, "->", 1, 27))
        self.assertEqual(tokens[8], Token(TokenType.INT, "int", 1, 30))

        # اولین توکن بعد از کامنت تودرتو باید if در خط ۹ ستون ۹ باشد
        if_token = next(t for t in tokens if t.type == TokenType.IF)
        self.assertEqual(if_token, Token(TokenType.IF, "if", 9, 9))

        self.assertEqual(tokens[-1], Token(TokenType.RCURLYEBR, "}", 15, 1))

    def test_deep_nested_and_tricky_comments(self):
        code = "a /* level1 /* level2 /* level3 */ level2 */ level1 */ b /*/ still comment */ c"
        tokens = Lexer(code).tokenize()
        self.assertEqual([t.value for t in tokens], ["a", "b", "c"])
        self.assertEqual([t.type for t in tokens], [TokenType.ID] * 3)

    def test_strings_and_multiline_strings(self):
        code = (
            'let s: text = "hello \\"world\\"";\n'
            "let s2: text = 'it\\'s ok';\n"
            'let m: mtext = """line1\nline2""";\n'
            "let x: int = 42;"
        )
        tokens = Lexer(code).tokenize()

        str_tokens = [t for t in tokens if t.type == TokenType.STRING]
        mstr_tokens = [t for t in tokens if t.type == TokenType.MSTRING]

        self.assertEqual(str_tokens[0].value, '"hello \\"world\\""')
        self.assertEqual(str_tokens[1].value, "'it\\'s ok'")
        self.assertEqual(mstr_tokens[0], Token(TokenType.MSTRING, '"""line1\nline2"""', 3, 16))

        # خط ۴ به خاطر \n داخل mtext و \n بعد از ; به خط ۵ می‌رود
        last_let = [t for t in tokens if t.type == TokenType.LET][-1]
        self.assertEqual((last_let.line, last_let.column), (5, 1))

    def test_all_operators_maximal_munch(self):
        code = "-> => == != >= <= || && + - * / = < > ! ? :"
        tokens = Lexer(code).tokenize()
        expected_types = [
            TokenType.ARROW,
            TokenType.FAT_ARROW,
            TokenType.EQ_EQ,
            TokenType.NOT_EQ,
            TokenType.GREATER_EQ,
            TokenType.LESS_EQ,
            TokenType.OR,
            TokenType.AND,
            TokenType.PLUS,
            TokenType.MINUS,
            TokenType.MULT,
            TokenType.DIV,
            TokenType.EQ,
            TokenType.LESS_THAN,
            TokenType.GREATER_THAN,
            TokenType.NOT,
            TokenType.QUESTION,
            TokenType.COLON,
        ]
        self.assertEqual([t.type for t in tokens], expected_types)

    def test_all_keywords_delimiters_and_identifier_boundaries(self):
        code = (
            "def as let if else while do loop from to return length "
            "int array text mtext bool void "
            "integer iffy length2 _return IF Def "
            "; , ( ) { } [ ] "
            "1-2 === ->- =>="
        )
        tokens = Lexer(code).tokenize()
        expected_types = [
            TokenType.DEF,
            TokenType.AS,
            TokenType.LET,
            TokenType.IF,
            TokenType.ELSE,
            TokenType.WHILE,
            TokenType.DO,
            TokenType.LOOP,
            TokenType.FROM,
            TokenType.TO,
            TokenType.RETURN,
            TokenType.LEN,
            TokenType.INT,
            TokenType.ARRAY,
            TokenType.TEXT,
            TokenType.MTEXT,
            TokenType.BOOL,
            TokenType.VOID,
            TokenType.ID,
            TokenType.ID,
            TokenType.ID,
            TokenType.ID,
            TokenType.ID,
            TokenType.ID,
            TokenType.SEMI_COLON,
            TokenType.COMMA,
            TokenType.LPAREN,
            TokenType.RPAREN,
            TokenType.LCURLYEBR,
            TokenType.RCURLYEBR,
            TokenType.LSQUAREBR,
            TokenType.RSQUAREBR,
            TokenType.NUMBER,
            TokenType.MINUS,
            TokenType.NUMBER,
            TokenType.EQ_EQ,
            TokenType.EQ,
            TokenType.ARROW,
            TokenType.MINUS,
            TokenType.FAT_ARROW,
            TokenType.EQ,
        ]
        self.assertEqual([t.type for t in tokens], expected_types)

    def test_empty_literals_comments_and_crlf(self):
        code = '""\r\n\'\'\r"""""" /**/ /* eof */'
        tokens = Lexer(code).tokenize()
        self.assertEqual(
            tokens,
            [
                Token(TokenType.STRING, '""', 1, 1),
                Token(TokenType.STRING, "''", 2, 1),
                Token(TokenType.MSTRING, '""""""', 3, 1),
            ],
        )

        # بررسی خالی بودن ورودی و بازگشت EOF از next_token
        empty_lexer = Lexer("/* only comment */")
        self.assertEqual(empty_lexer.tokenize(), [])
        eof_token = Lexer("x").next_token()
        self.assertEqual(eof_token, Token(TokenType.ID, "x", 1, 1))
        lexer = Lexer("")
        self.assertEqual(lexer.next_token(), Token(TokenType.EOF, "", 1, 1))

    def test_lexical_errors(self):
        # کامنت بازمانده
        with self.assertRaises(LexicalError) as ctx1:
            Lexer("/* outer /* inner */").tokenize()
        self.assertEqual((ctx1.exception.line, ctx1.exception.column), (1, 1))

        # رشته بسته‌نشده
        with self.assertRaises(LexicalError):
            Lexer('let a: text = "unclosed\n').tokenize()

        # بک‌اسلش پیش از پایان خط یا EOF در رشته تک‌خطی
        with self.assertRaises(LexicalError):
            Lexer('let a: text = "bad\\\n"').tokenize()
        with self.assertRaises(LexicalError):
            Lexer('let a: text = "bad\\').tokenize()

        # رشته چندخطی بسته‌نشده
        with self.assertRaises(LexicalError):
            Lexer('let m: mtext = """no end').tokenize()

        # عملگر منطقی ناقص (& یا | تکی)
        with self.assertRaises(LexicalError) as ctx_amp:
            Lexer("a & b").tokenize()
        self.assertEqual((ctx_amp.exception.line, ctx_amp.exception.column), (1, 3))

        with self.assertRaises(LexicalError) as ctx_pipe:
            Lexer("a | b").tokenize()
        self.assertEqual((ctx_pipe.exception.line, ctx_pipe.exception.column), (1, 3))

        # کاراکتر غیرمجاز و ارقام غیرASCII
        with self.assertRaises(LexicalError) as ctx2:
            Lexer("let @x: int;").tokenize()
        self.assertEqual((ctx2.exception.line, ctx2.exception.column), (1, 5))

        with self.assertRaises(LexicalError) as ctx_unicode:
            Lexer("let x: int = ۱۲;").tokenize()
        self.assertEqual((ctx_unicode.exception.line, ctx_unicode.exception.column), (1, 14))


if __name__ == "__main__":
    unittest.main()
