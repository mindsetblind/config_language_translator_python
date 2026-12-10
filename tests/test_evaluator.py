"""Тесты констант и постфиксных выражений #{ ... }."""

import unittest

from translator import ConfigEvalError, ConfigSyntaxError, parse
from translator import load as run


def run_one(text):
    """Возвращает единственное значение верхнего уровня."""
    (value,) = run(text)
    return value


class DeclarationTests(unittest.TestCase):
    """Объявление констант def имя := значение."""

    def test_declaration_not_emitted(self):
        """Объявление само по себе не попадает в результат."""
        self.assertEqual(run("def x := 5"), [])

    def test_reference(self):
        """Константа подставляется выражением #{имя}."""
        self.assertEqual(run_one("def x := 5 #{x}"), 5)

    def test_any_value_type(self):
        """Константой может быть строка, массив или словарь."""
        text = ('def s := "a" def a := << 1 >> def d := $[ k : 2 ] '
                "<< #{s}, #{a}, #{d} >>")
        self.assertEqual(run_one(text), ["a", [1], {"k": 2}])

    def test_constant_from_constant(self):
        """Константа может вычисляться через ранее объявленную."""
        self.assertEqual(run_one("def a := 2 def b := #{a 3 *} #{b}"), 6)

    def test_reference_in_nested_value(self):
        """Ссылка внутри вложенных структур."""
        text = "def p := 80 $[ srv : << $[ port : #{p} ] >> ]"
        self.assertEqual(run_one(text), {"srv": [{"port": 80}]})

    def test_undefined(self):
        """Ссылка на необъявленную константу."""
        with self.assertRaises(ConfigEvalError) as ctx:
            run("#{nope}")
        self.assertIn("не объявлена", str(ctx.exception))

    def test_use_before_declaration(self):
        """Константу нельзя использовать до объявления."""
        with self.assertRaises(ConfigEvalError):
            run("#{x} def x := 1")

    def test_redeclaration(self):
        """Повторное объявление запрещено."""
        with self.assertRaises(ConfigEvalError) as ctx:
            run("def x := 1\ndef x := 2")
        self.assertIn("строка 2", str(ctx.exception))

    def test_missing_assign(self):
        """Без := — синтаксическая ошибка."""
        with self.assertRaises(ConfigSyntaxError):
            parse("def x 5")

    def test_keyword_is_not_a_name(self):
        """Имя def зарезервировано, а defx — обычное имя."""
        self.assertEqual(run_one("def defx := 1 #{defx}"), 1)
        with self.assertRaises(ConfigSyntaxError):
            parse("def def := 1")


class ArithmeticTests(unittest.TestCase):
    """Сложение, вычитание, умножение, деление."""

    def test_add(self):
        """Сложение."""
        self.assertEqual(run_one("#{2 3 +}"), 5)

    def test_sub(self):
        """Вычитание может дать ноль и отрицательное число."""
        self.assertEqual(run_one("#{2 3 -}"), -1)
        self.assertEqual(run_one("#{3 3 -}"), 0)

    def test_mul(self):
        """Умножение."""
        self.assertEqual(run_one("#{6 7 *}"), 42)

    def test_div_exact(self):
        """Деление нацело даёт целое."""
        self.assertEqual(run_one("#{8 2 /}"), 4)

    def test_div_fraction(self):
        """Деление с остатком даёт дробное."""
        self.assertEqual(run_one("#{7 2 /}"), 3.5)

    def test_div_by_zero(self):
        """Деление на ноль."""
        with self.assertRaises(ConfigEvalError) as ctx:
            run("#{1 2 2 - /}")
        self.assertIn("деление на ноль", str(ctx.exception))

    def test_postfix_order(self):
        """(10 - 4) * (2 + 3) в постфиксной записи."""
        self.assertEqual(run_one("#{10 4 - 2 3 + *}"), 30)

    def test_with_constant(self):
        """Пример из задания: #{имя 1 +}."""
        self.assertEqual(run_one("def n := 9 #{n 1 +}"), 10)

    def test_string_operand_rejected(self):
        """Арифметика над строками запрещена."""
        with self.assertRaises(ConfigEvalError):
            run('#{"a" 1 +}')

    def test_underflow(self):
        """Не хватает операндов."""
        with self.assertRaises(ConfigEvalError) as ctx:
            run("#{1 +}")
        self.assertIn("недостаточно операндов", str(ctx.exception))

    def test_extra_values(self):
        """На стеке осталось больше одного значения."""
        with self.assertRaises(ConfigEvalError):
            run("#{1 2}")

    def test_empty_expression(self):
        """Пустое выражение."""
        with self.assertRaises(ConfigEvalError):
            run("#{}")

    def test_unclosed_expression(self):
        """Незакрытое выражение."""
        with self.assertRaises(ConfigSyntaxError):
            parse("#{1 2 +")


class FunctionTests(unittest.TestCase):
    """Функции chr() и concat()."""

    def test_chr(self):
        """Код символа в строку."""
        self.assertEqual(run_one("#{65 chr}"), "A")

    def test_chr_of_expression(self):
        """chr() от результата арифметики."""
        self.assertEqual(run_one("#{100 3 + chr}"), "g")

    def test_chr_non_integer(self):
        """chr() от строки — ошибка."""
        with self.assertRaises(ConfigEvalError):
            run('#{"a" chr}')

    def test_chr_out_of_range(self):
        """chr() от отрицательного числа — ошибка."""
        with self.assertRaises(ConfigEvalError):
            run("#{1 2 - chr}")

    def test_concat_strings(self):
        """Склейка строк."""
        self.assertEqual(run_one('#{"ab" "cd" concat}'), "abcd")

    def test_concat_number(self):
        """Число при склейке превращается в текст."""
        self.assertEqual(run_one('#{"v" 2 concat}'), "v2")

    def test_concat_arrays(self):
        """Склейка массивов."""
        text = "def a := << 1 >> def b := << 2, 3 >> #{a b concat}"
        self.assertEqual(run_one(text), [1, 2, 3])

    def test_concat_mixed_rejected(self):
        """Строку и массив склеить нельзя."""
        with self.assertRaises(ConfigEvalError):
            run('def a := << 1 >> #{a "x" concat}')

    def test_nested_functions(self):
        """Вложенные вызовы: concat(chr(72), chr(105))."""
        self.assertEqual(run_one("#{72 chr 105 chr concat}"), "Hi")

    def test_function_name_reserved(self):
        """chr нельзя использовать как имя константы."""
        with self.assertRaises(ConfigSyntaxError):
            parse("def chr := 1")

    def test_function_prefix_is_name(self):
        """chrome — обычное имя, не функция chr."""
        self.assertEqual(run_one("def chrome := 3 #{chrome}"), 3)


if __name__ == "__main__":
    unittest.main()
