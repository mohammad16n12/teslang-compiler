from pathlib import Path
import subprocess
import sys
import unittest

from lexer import Lexer
from parser import Parser
from semantic import SemanticAnalyzer


PROJECT_DIR = Path(__file__).resolve().parent


def analyze_code(source: str):
    tokens = Lexer(source).tokenize()
    parser = Parser(tokens)
    program = parser.parse()
    analyzer = SemanticAnalyzer()
    semantic_errors = analyzer.analyze(program)
    return parser.errors, semantic_errors


class TestTeslangSemantic(unittest.TestCase):
    def test_valid_programs_and_official_examples_have_zero_errors(self):
        sample_src = (PROJECT_DIR / "sample.tes").read_text(encoding="utf-8")
        p_errs, s_errs = analyze_code(sample_src)
        self.assertEqual(p_errs, [])
        self.assertEqual(s_errs, [])

        spec_code = """
        def sum2(a as int, b as int) -> int
        {
            let result : int = 0;
            result = a + b;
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

        def testFunc1(a as int) -> int
        {
            def testFunc2() -> int
            {
                return a + 10;
            }
            return testFunc2();
        }
        """
        p_errs2, s_errs2 = analyze_code(spec_code)
        self.assertEqual(p_errs2, [])
        self.assertEqual(s_errs2, [])

    def test_sample_phase2_extracts_exact_errors_without_cascading(self):
        phase2_src = (PROJECT_DIR / "sample_phase2.tes").read_text(encoding="utf-8")
        p_errs, s_errs = analyze_code(phase2_src)
        self.assertEqual(p_errs, [])
        self.assertEqual(len(s_errs), 11)

        rendered = "\n".join(str(err) for err in s_errs)
        expected_fragments = [
            "function 'find': wrong type 'float' found. types must be one of the following 'int', 'array', 'text', 'mtext', 'bool', 'void'.",
            "function 'find': variable 'k' is used before being assigned.",
            "function 'find': variable 'x' is not defined.",
            "function 'main': cannot assign value of type 'array' to variable 'A' of type 'int'.",
            "function 'main': variable 'A' expected to be of type 'array' but it is 'int' instead.",
            "function 'main': call to 'find' expected argument 'A' to be of type 'array', but got 'int' instead.",
            "function 'main': function 'find' expects 2 arguments but got 1.",
            "function 'main': wrong return type. expected 'void' but got 'int'.",
        ]
        for fragment in expected_fragments:
            self.assertIn(fragment, rendered)

        # مطمئن می‌شویم خطای کاذب مقداردهی‌نشده برای A یا f تولید نشده است
        self.assertNotIn("variable 'A' is used before being assigned", rendered)
        self.assertNotIn("variable 'f' is used before being assigned", rendered)

    def test_forward_calls_nested_functions_scoping_and_redeclarations(self):
        valid_forward_and_shadow = """
        def main() -> int
        {
            let i : int = 2;
            let res : int = helper(i);
            loop (i from i to 5)
            {
                let x : int = i;
                res = res + x;
            }
            {
                let i : text = "shadowed";
                print(i);
            }
            return res + i;
        }

        def helper(n as int) -> int
        {
            if (n <= 0)
            {
                return 0;
            }
            return n + helper(n - 1);
        }
        """
        p_errs, s_errs = analyze_code(valid_forward_and_shadow)
        self.assertEqual(p_errs, [])
        self.assertEqual(s_errs, [])

        bad_scopes = """
        def print(x as int) -> void {}
        def foo(a as int, a as int) -> int
        {
            let a : int = 1;
            let b : int = 2;
            let b : text = "dup";
            def inner() -> int
            {
                return 5;
            }
        }
        def foo() -> void {}
        """
        p_errs2, s_errs2 = analyze_code(bad_scopes)
        self.assertEqual(p_errs2, [])
        msgs = [e.message for e in s_errs2]
        self.assertTrue(any("cannot redefine built-in function 'print'" in m for m in msgs))
        self.assertTrue(any("parameter 'a' is already defined" in m for m in msgs))
        self.assertTrue(any("variable 'a' is already defined" in m for m in msgs))
        self.assertTrue(any("variable 'b' is already defined" in m for m in msgs))
        # تابع داخلی return دارد اما تابع بیرونی foo هنوز فاقد return است
        self.assertTrue(any("not all control paths return a value" in m for m in msgs))
        self.assertTrue(any("function 'foo' is already defined" in m for m in msgs))

    def test_void_restrictions_fake_types_and_definite_returns(self):
        code = """
        def badVoid(p as void) -> void
        {
            let v : void;
            let f : float = 1;
            let z : int = f + 2;
            v = 1;
            return 1;
        }

        def nonVoidEmptyRet() -> int
        {
            return;
        }

        def voidEmptyRet() -> void
        {
            return;
        }

        def voidInExpr() -> void
        {
            let x : int = print(1);
            let arr : array = [print(2)];
            print(print(3));
        }

        def incompleteIf(a as int) -> int
        {
            if (a > 0)
            {
                return 1;
            }
        }

        def partialIfElse(a as int) -> int
        {
            if (a > 0)
            {
                return 1;
            }
            else
            {
                let k : int = 2;
            }
        }

        def completeIfElse(a as int) -> int
        {
            if (a > 0)
            {
                return 1;
            }
            else
            {
                return 2;
            }
        }

        def whileNoGuarantee() -> int
        {
            while (1 < 2)
            {
                return 1;
            }
        }

        def doWhileGuarantee() -> int
        {
            do
            {
                return 1;
            } while (1 < 2);
        }
        """
        p_errs, s_errs = analyze_code(code)
        self.assertEqual(p_errs, [])

        by_func: dict[str, list[str]] = {}
        for err in s_errs:
            by_func.setdefault(err.function_name or "", []).append(err.message)

        # badVoid: 3 خطا (پارامتر void، متغیر void، float، و return 1 در void -> 4 خطا؛ ولی روی f یا v خطای آبشاری ندارد)
        self.assertEqual(len(by_func["badVoid"]), 4)
        self.assertTrue(any("parameter 'p' cannot have type 'void'" in m for m in by_func["badVoid"]))
        self.assertTrue(any("variable 'v' cannot have type 'void'" in m for m in by_func["badVoid"]))
        self.assertTrue(any("wrong type 'float' found" in m for m in by_func["badVoid"]))
        self.assertTrue(any("wrong return type. expected 'void' but got 'int'" in m for m in by_func["badVoid"]))

        self.assertTrue(
            any("wrong return type. expected 'int' but got 'void'" in m for m in by_func["nonVoidEmptyRet"])
        )
        self.assertNotIn("voidEmptyRet", by_func)
        self.assertEqual(len(by_func["voidInExpr"]), 3)
        self.assertIn("incompleteIf", by_func)
        self.assertIn("partialIfElse", by_func)
        self.assertNotIn("completeIfElse", by_func)
        self.assertIn("whileNoGuarantee", by_func)
        self.assertNotIn("doWhileGuarantee", by_func)

    def test_initialization_tracking_and_control_flow(self):
        code = """
        def initCases(cond as bool) -> int
        {
            let x : int = x;
            let arr : array;
            arr[0] = 1;

            let oneBranch : int;
            if (cond)
            {
                oneBranch = 10;
            }
            let useOne : int = oneBranch;

            let bothBranches : int;
            if (cond)
            {
                bothBranches = 1;
            }
            else
            {
                bothBranches = 2;
            }
            let useBoth : int = bothBranches;

            let inWhile : int;
            while (cond)
            {
                inWhile = 5;
            }
            let useWhile : int = inWhile;

            let inDo : int;
            do
            {
                inDo = 7;
            } while (inDo < 10);

            return useBoth + inDo;
        }

        def badLoopBounds() -> void
        {
            loop (i from "a" to 1 < 2)
            {
                print(i);
            }
        }
        """
        p_errs, s_errs = analyze_code(code)
        self.assertEqual(p_errs, [])

        msgs = [(e.function_name, e.line, e.message) for e in s_errs]
        # x در let x = x تعریف‌نشده است
        self.assertTrue(any(fn == "initCases" and "variable 'x' is not defined" in m for fn, _, m in msgs))
        # arr مقداردهی نشده قبل از arr[0] = 1
        self.assertTrue(any(fn == "initCases" and "variable 'arr' is used before being assigned" in m for fn, _, m in msgs))
        # oneBranch و inWhile نباید مقداردهی‌شده محسوب شوند
        self.assertTrue(any("variable 'oneBranch' is used before being assigned" in m for _, _, m in msgs))
        self.assertTrue(any("variable 'inWhile' is used before being assigned" in m for _, _, m in msgs))
        # bothBranches و inDo حتماً مقداردهی شده‌اند
        self.assertFalse(any("bothBranches" in m for _, _, m in msgs))
        self.assertFalse(any("inDo" in m for _, _, m in msgs))
        # خطای کران‌های loop
        self.assertEqual(len([1 for fn, _, _ in msgs if fn == "badLoopBounds"]), 2)

    def test_builtins_arrays_operators_and_literals(self):
        valid = """
        def ok(arr as array) -> void
        {
            let a : int = scan();
            let b : array = list(a);
            let n : int = length(b);
            let s : text = "hello";
            let ms : mtext = \"\"\"multi
line\"\"\";
            let c : bool = (a < n) && !(a == 0) || ("x" != s);
            let t : int = c ? arr[0] : 5;
            b[0] = t + arr[1];
            print(s);
            print(t);
            print(c);
            print(arr[0]);
            exit(0);
        }
        """
        p_errs, s_errs = analyze_code(valid)
        self.assertEqual(p_errs, [])
        self.assertEqual(s_errs, [])

        invalid = """
        def bad(arr as array, s as text, ms as mtext) -> void
        {
            let f : int = 1;
            f(2);
            unknownFn();
            print(ms);
            print(arr);
            print();
            print(1, 2);
            scan(1);
            list("no");
            length(123);
            exit("done");

            let badArrLit : array = [missingItem];
            let badIdx : int = arr["0"];
            let badNonArr : int = s[0];
            arr[0] = print(1);

            let e1 : bool = 1 == "a";
            let e2 : bool = arr == arr;
            let e3 : bool = ms != ms;
            let e4 : bool = "a" < "b";
            let e5 : bool = 1 && 2;
            let e6 : bool = !1;
            let e7 : int = -"hi";
            let e8 : int = 1 + "2";
            let e9 : int = (1) ? 2 : 3;
            let e10 : int = (1 < 2) ? 2 : "3";
            let mBad : text = ms;
        }
        """
        p_errs2, s_errs2 = analyze_code(invalid)
        self.assertEqual(p_errs2, [])
        msgs = [e.message for e in s_errs2]
        expected = [
            "'f' is a variable, not a function.",
            "function 'unknownFn' is not defined.",
            "call to 'print' expected argument 'value' to be of type 'text', 'int' or 'bool', but got 'mtext' instead.",
            "call to 'print' expected argument 'value' to be of type 'text', 'int' or 'bool', but got 'array' instead.",
            "function 'print' expects 1 argument but got 0.",
            "function 'print' expects 1 argument but got 2.",
            "function 'scan' expects 0 arguments but got 1.",
            "call to 'list' expected argument 'n' to be of type 'int', but got 'text' instead.",
            "call to 'length' expected argument 'arr' to be of type 'array', but got 'int' instead.",
            "call to 'exit' expected argument 'n' to be of type 'int', but got 'text' instead.",
            "variable 'missingItem' is not defined.",
            "array index must be of type 'int', but got 'text' instead.",
            "variable 's' expected to be of type 'array' but it is 'text' instead.",
            "cannot assign value of type 'void' to array element.",
            "operator '==' requires compatible operands of type 'int', 'bool', or 'text', got 'int' and 'text'.",
            "operator '==' requires compatible operands of type 'int', 'bool', or 'text', got 'array' and 'array'.",
            "operator '!=' requires compatible operands of type 'int', 'bool', or 'text', got 'mtext' and 'mtext'.",
            "operator '<' requires operands of type 'int', got 'text' and 'text'.",
            "operator '&&' requires operands of type 'bool', got 'int' and 'int'.",
            "operator '!' requires operand of type 'bool', but got 'int' instead.",
            "unary '-' requires operand of type 'int', but got 'text' instead.",
            "operator '+' requires operands of type 'int', got 'int' and 'text'.",
            "ternary condition must be of type 'bool', but got 'int' instead.",
            "ternary branches must have compatible types, got 'int' and 'text'.",
            "cannot initialize variable 'mBad' of type 'text' with value of type 'mtext'.",
        ]
        for expected_msg in expected:
            self.assertIn(expected_msg, msgs)

    def test_cli_integration_main_py(self):
        def run_cli(args, stdin_text):
            return subprocess.run(
                [sys.executable, str(PROJECT_DIR / "main.py"), *args],
                input=stdin_text,
                text=True,
                capture_output=True,
                cwd=PROJECT_DIR,
            )

        sample_src = (PROJECT_DIR / "sample.tes").read_text(encoding="utf-8")
        phase2_src = (PROJECT_DIR / "sample_phase2.tes").read_text(encoding="utf-8")

        # 1. --tokens روی sample.tes
        res_tok = run_cli(["--tokens"], sample_src)
        self.assertEqual(res_tok.returncode, 0)
        self.assertIn("DEF", res_tok.stdout)
        self.assertIn("RCURLYEBR", res_tok.stdout)

        # 2. حالت پیش‌فرض روی sample.tes
        res_ok = run_cli([], sample_src)
        self.assertEqual(res_ok.returncode, 0)
        self.assertIn("No syntax or semantic errors found.", res_ok.stdout)
        self.assertEqual(res_ok.stderr, "")

        # 3. حالت پیش‌فرض روی sample_phase2.tes
        res_p2 = run_cli([], phase2_src)
        self.assertEqual(res_p2.returncode, 1)
        self.assertEqual(res_p2.stdout, "")
        self.assertIn("wrong type 'float' found", res_p2.stderr)
        self.assertIn("wrong return type. expected 'void' but got 'int'", res_p2.stderr)

        # 4. خطای لغوی
        res_lex = run_cli([], "def main() -> void { let @x : int = 1; }")
        self.assertEqual(res_lex.returncode, 1)
        self.assertIn("Lexical Error", res_lex.stderr)

        # 5. ترکیب خطای نحوی و معنایی در یک اجرا
        combo_src = 'def f() -> int {\n    1 + 2 = 3;\n    return "bad";\n}\n'
        res_combo = run_cli([], combo_src)
        self.assertEqual(res_combo.returncode, 1)
        self.assertIn("Syntax Error at Line 2", res_combo.stderr)
        self.assertIn("Error at Line 3", res_combo.stderr)
        self.assertIn("wrong return type. expected 'int' but got 'text'", res_combo.stderr)


if __name__ == "__main__":
    unittest.main()
