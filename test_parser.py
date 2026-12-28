from pathlib import Path
import unittest

from ast_nodes import (
    ArrayLiteral,
    AssignExpr,
    BinaryOp,
    Block,
    CallExpr,
    DoWhileStmt,
    ErrorExpr,
    ExprStmt,
    FuncDecl,
    Identifier,
    IfStmt,
    IndexExpr,
    IntLiteral,
    LoopStmt,
    MStringLiteral,
    ReturnStmt,
    StringLiteral,
    TernaryOp,
    UnaryOp,
    VarDecl,
    WhileStmt,
)
from lexer import Lexer
from parser import Parser


PROJECT_DIR = Path(__file__).resolve().parent


def parse_code(source: str):
    tokens = Lexer(source).tokenize()
    parser = Parser(tokens)
    program = parser.parse()
    return program, parser.errors


class TestTeslangParser(unittest.TestCase):
    def test_sample_tes_and_sample_phase2_tes(self):
        sample_src = (PROJECT_DIR / "sample.tes").read_text(encoding="utf-8")
        prog1, errs1 = parse_code(sample_src)
        self.assertEqual(errs1, [])
        self.assertEqual(len(prog1.functions), 1)
        sum_fn = prog1.functions[0]
        self.assertEqual(sum_fn.name, "sum")
        self.assertEqual(sum_fn.return_type.name, "int")
        loop_stmt = sum_fn.body.statements[1]
        self.assertIsInstance(loop_stmt, LoopStmt)
        self.assertIsInstance(loop_stmt.end, CallExpr)
        self.assertEqual(loop_stmt.end.callee, "length")

        phase2_src = (PROJECT_DIR / "sample_phase2.tes").read_text(encoding="utf-8")
        prog2, errs2 = parse_code(phase2_src)
        self.assertEqual(errs2, [])
        self.assertEqual([fn.name for fn in prog2.functions], ["find", "main"])
        fake_var = prog2.functions[0].body.statements[2]
        self.assertIsInstance(fake_var, VarDecl)
        self.assertEqual(fake_var.var_type.name, "float")

        # A[0] = 1; در تابع main
        assign_elem = prog2.functions[1].body.statements[3]
        self.assertIsInstance(assign_elem, ExprStmt)
        self.assertIsInstance(assign_elem.expr, AssignExpr)
        self.assertIsInstance(assign_elem.expr.target, IndexExpr)

    def test_official_spec_examples(self):
        code = """
        def sum2(a as int, b as int) -> int
        {
            let result : int = 0;
            result = a + b;
            return result;
        }

        def sumArr(numList as array) -> int
        {
            let result : int = 0;
            loop (i from 0 to length(numList))
            {
                result = result + numList[i];
            }
            return result;
        }

        def fact(n as int) -> int
        {
            if (n < 2)
            {
                return 1;
            }
            return n * fact(n - 1);
        }

        def sumArrow(a as int, b as int) -> int => return a + b;
        """
        program, errors = parse_code(code)
        self.assertEqual(errors, [])
        self.assertEqual(
            [fn.name for fn in program.functions],
            ["sum2", "sumArr", "fact", "sumArrow"],
        )
        self.assertFalse(program.functions[0].is_arrow)
        self.assertTrue(program.functions[3].is_arrow)
        self.assertEqual(len(program.functions[3].body.statements), 1)
        self.assertIsInstance(program.functions[3].body.statements[0], ReturnStmt)

    def test_operator_precedence_and_associativity(self):
        code = """
        def prec(arr as array, a as int, b as int, c as int, d as int, e as int, flag as bool) -> void
        {
            let r1 : int = 1 + 2 * 3;
            let r2 : int = 1 - 2 - 3;
            let r3 : int = -arr[0];
            let r4 : bool = !!flag;
            a = b = 1;
            let r5 : int = (a < b) ? 1 : (c < d) ? 2 : 3;
            let r6 : bool = a < b || c == d && e + 1 > 2;
        }
        """
        program, errors = parse_code(code)
        self.assertEqual(errors, [])
        stmts = program.functions[0].body.statements

        # 1 + (2 * 3)
        r1 = stmts[0].initializer
        self.assertIsInstance(r1, BinaryOp)
        self.assertEqual(r1.operator, "+")
        self.assertIsInstance(r1.right, BinaryOp)
        self.assertEqual(r1.right.operator, "*")

        # (1 - 2) - 3
        r2 = stmts[1].initializer
        self.assertIsInstance(r2, BinaryOp)
        self.assertEqual(r2.operator, "-")
        self.assertIsInstance(r2.left, BinaryOp)
        self.assertEqual(r2.left.operator, "-")

        # -(arr[0])
        r3 = stmts[2].initializer
        self.assertIsInstance(r3, UnaryOp)
        self.assertEqual(r3.operator, "-")
        self.assertIsInstance(r3.operand, IndexExpr)

        # !(!flag)
        r4 = stmts[3].initializer
        self.assertIsInstance(r4, UnaryOp)
        self.assertIsInstance(r4.operand, UnaryOp)

        # a = (b = 1)
        assign = stmts[4].expr
        self.assertIsInstance(assign, AssignExpr)
        self.assertIsInstance(assign.value, AssignExpr)

        # (a < b) ? 1 : ((c < d) ? 2 : 3)
        r5 = stmts[5].initializer
        self.assertIsInstance(r5, TernaryOp)
        self.assertIsInstance(r5.false_expr, TernaryOp)

        # (a < b) || ((c == d) && ((e + 1) > 2))
        r6 = stmts[6].initializer
        self.assertIsInstance(r6, BinaryOp)
        self.assertEqual(r6.operator, "||")
        self.assertIsInstance(r6.right, BinaryOp)
        self.assertEqual(r6.right.operator, "&&")
        self.assertIsInstance(r6.right.left, BinaryOp)
        self.assertEqual(r6.right.left.operator, "==")
        self.assertIsInstance(r6.right.right, BinaryOp)
        self.assertEqual(r6.right.right.operator, ">")

    def test_special_constructs_and_fake_types_in_all_positions(self):
        code = '''
        def test(p as float, M as array) -> customRet
        {
            def inner() -> void => return;
            let f : badType = 1;
            let s : text = "hi";
            let ms : mtext = """line1
line2""";
            let arr : array = [1, 2, length(M)];
            {
                let nested_var : int = 0;
            }
            if (1 < 2) {
                while (1 > 2) {
                    M[0][1] = 42;
                }
            } else {
                do {
                    return;
                } while (1 < 2);
            }
            loop (k from 0 to length(arr)) {
                inner();
            }
        }
        '''
        program, errors = parse_code(code)
        self.assertEqual(errors, [])
        fn = program.functions[0]
        self.assertEqual(fn.params[0].param_type.name, "float")
        self.assertEqual(fn.return_type.name, "customRet")

        stmts = fn.body.statements
        self.assertIsInstance(stmts[0], FuncDecl)
        self.assertTrue(stmts[0].is_arrow)
        self.assertIsNone(stmts[0].body.statements[0].value)

        self.assertIsInstance(stmts[1], VarDecl)
        self.assertEqual(stmts[1].var_type.name, "badType")
        self.assertIsInstance(stmts[2].initializer, StringLiteral)
        self.assertIsInstance(stmts[3].initializer, MStringLiteral)
        self.assertIsInstance(stmts[4].initializer, ArrayLiteral)
        self.assertIsInstance(stmts[4].initializer.elements[2], CallExpr)
        self.assertEqual(stmts[4].initializer.elements[2].callee, "length")

        # بلوک مستقل
        self.assertIsInstance(stmts[5], Block)

        # if / else با while / do-while و M[0][1] = 42
        if_stmt = stmts[6]
        self.assertIsInstance(if_stmt, IfStmt)
        while_stmt = if_stmt.then_branch.statements[0]
        self.assertIsInstance(while_stmt, WhileStmt)
        assign_2d = while_stmt.body.statements[0].expr
        self.assertIsInstance(assign_2d, AssignExpr)
        self.assertIsInstance(assign_2d.target, IndexExpr)
        self.assertIsInstance(assign_2d.target.array, IndexExpr)

        do_while_stmt = if_stmt.else_branch.statements[0]
        self.assertIsInstance(do_while_stmt, DoWhileStmt)
        self.assertIsNone(do_while_stmt.body.statements[0].value)

    def test_syntax_errors_and_panic_mode_recovery(self):
        code = """
        let globalVar : int = 10;

        def broken(a as int) -> int
        {
            let x : int = 5
            let y : int = 10;
            1 + 2 = 3;
            (1 + 2)(4, 5);
            arr[0](1);
            let z : int = length + 1;
            return y;
        }

        def unclosed() -> void {
            let k : int = (1 + 2;
        """
        program, errors = parse_code(code)
        # باید خطاها جمع‌آوری شوند و پارسر بدون حلقه بی‌نهایت به بقیه توابع برسد
        self.assertGreaterEqual(len(errors), 7)
        self.assertEqual([fn.name for fn in program.functions], ["broken", "unclosed"])

        broken_stmts = program.functions[0].body.statements
        # با وجود نبود ; پس از x و خطاهای 1+2=3 و فراخوانی‌های نامعتبر، y و return y باید بازیابی شوند
        self.assertTrue(
            any(isinstance(s, VarDecl) and s.name == "y" for s in broken_stmts)
        )
        self.assertTrue(
            any(
                isinstance(s, ExprStmt) and isinstance(s.expr, ErrorExpr)
                for s in broken_stmts
            )
        )
        self.assertIsInstance(broken_stmts[-1], ReturnStmt)


if __name__ == "__main__":
    unittest.main()
