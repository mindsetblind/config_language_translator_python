"""Тесты синтаксиса: литералы, массивы, словари, вложенность, ошибки."""

import unittest

from translator import ConfigSyntaxError, parse
from translator import load as run


def run_one(text):
    """Возвращает единственное значение верхнего уровня."""
    (value,) = run(text)
    return value


class NumberTests(unittest.TestCase):
    """Числа: [1-9][0-9]*."""

    def test_single_digit(self):
        """Однозначное число."""
        self.assertEqual(run_one("7"), 7)

    def test_multi_digit(self):
        """Многозначное число с нулями внутри."""
        self.assertEqual(run_one("1050"), 1050)

    def test_zero_rejected(self):
        """Ноль не подходит под шаблон чисел."""
        with self.assertRaises(ConfigSyntaxError):
            parse("0")

    def test_leading_zero_rejected(self):
        """Ведущий ноль запрещён."""
        with self.assertRaises(ConfigSyntaxError):
            parse("012")

    def test_sign_rejected(self):
        """Знак перед числом не допускается."""
        with self.assertRaises(ConfigSyntaxError):
            parse("-5")


class StringTests(unittest.TestCase):
    """Строки в двойных кавычках."""

    def test_simple(self):
        """Обычная строка."""
        self.assertEqual(run_one('"Это строка"'), "Это строка")

    def test_empty(self):
        """Пустая строка."""
        self.assertEqual(run_one('""'), "")

    def test_special_chars(self):
        """Внутри строки допустимы любые символы, кроме кавычки."""
        self.assertEqual(run_one('"a, b: <<c>> $[d]"'), "a, b: <<c>> $[d]")

    def test_multiline(self):
        """Строка может содержать перевод строки."""
        self.assertEqual(run_one('"a\nb"'), "a\nb")

    def test_unterminated(self):
        """Незакрытая строка — ошибка."""
        with self.assertRaises(ConfigSyntaxError):
            parse('"abc')


class ArrayTests(unittest.TestCase):
    """Массивы << значение, ... >>."""

    def test_empty(self):
        """Пустой массив."""
        self.assertEqual(run_one("<< >>"), [])

    def test_values(self):
        """Массив разнотипных значений."""
        self.assertEqual(run_one('<< 1, "a", 3 >>'), [1, "a", 3])

    def test_trailing_comma(self):
        """Завершающая запятая допускается."""
        self.assertEqual(run_one("<< 1, 2, >>"), [1, 2])

    def test_nested_arrays(self):
        """Массивы внутри массивов."""
        self.assertEqual(run_one("<< << 1 >>, << << 2 >> >> >>"),
                         [[1], [[2]]])

    def test_array_of_dicts(self):
        """Словари внутри массива."""
        self.assertEqual(run_one("<< $[ a : 1 ], $[] >>"), [{"a": 1}, {}])

    def test_missing_comma(self):
        """Элементы без запятой — ошибка."""
        with self.assertRaises(ConfigSyntaxError):
            parse("<< 1 2 >>")

    def test_unclosed(self):
        """Незакрытый массив — ошибка."""
        with self.assertRaises(ConfigSyntaxError):
            parse("<< 1, 2")

    def test_double_comma(self):
        """Две запятые подряд — ошибка."""
        with self.assertRaises(ConfigSyntaxError):
            parse("<< 1,, 2 >>")


class DictTests(unittest.TestCase):
    """Словари $[ имя : значение, ... ]."""

    def test_empty(self):
        """Пустой словарь."""
        self.assertEqual(run_one("$[ ]"), {})

    def test_entries(self):
        """Ключи сохраняют порядок объявления."""
        value = run_one('$[ host : "localhost", port : 8080, ]')
        self.assertEqual(list(value.items()),
                         [("host", "localhost"), ("port", 8080)])

    def test_underscore_names(self):
        """Имена из строчных букв и подчёркиваний."""
        self.assertEqual(run_one("$[ _max_size : 1 ]"), {"_max_size": 1})

    def test_nested(self):
        """Словари и массивы внутри словаря."""
        value = run_one("$[ a : $[ b : $[ c : << 1, $[ d : 2 ] >> ] ] ]")
        self.assertEqual(value, {"a": {"b": {"c": [1, {"d": 2}]}}})

    def test_uppercase_name_rejected(self):
        """Заглавные буквы в именах запрещены."""
        with self.assertRaises(ConfigSyntaxError):
            parse("$[ Name : 1 ]")

    def test_digit_in_name_rejected(self):
        """Цифры в именах запрещены."""
        with self.assertRaises(ConfigSyntaxError):
            parse("$[ a1 : 1 ]")

    def test_missing_colon(self):
        """Пропущенное двоеточие — ошибка."""
        with self.assertRaises(ConfigSyntaxError):
            parse("$[ a 1 ]")

    def test_missing_value(self):
        """Пропущенное значение — ошибка."""
        with self.assertRaises(ConfigSyntaxError):
            parse("$[ a : ]")


class ProgramTests(unittest.TestCase):
    """Структура программы и сообщения об ошибках."""

    def test_empty_program(self):
        """Пустой текст даёт пустой список значений."""
        self.assertEqual(run(""), [])

    def test_several_top_level_values(self):
        """Несколько значений верхнего уровня."""
        self.assertEqual(run('1 "a" << >>'), [1, "a", []])

    def test_whitespace_ignored(self):
        """Пробелы, табуляции и переводы строк игнорируются."""
        self.assertEqual(run_one("\n\t$[\n a\t:\n 1 ,\n]\n"), {"a": 1})

    def test_error_position(self):
        """Сообщение содержит номер строки и столбца."""
        with self.assertRaises(ConfigSyntaxError) as ctx:
            parse("$[\n  a : 1\n  b : 2\n]")
        self.assertIn("строка 3, столбец 3", str(ctx.exception))

    def test_error_expected_tokens(self):
        """Сообщение перечисляет ожидаемые лексемы."""
        with self.assertRaises(ConfigSyntaxError) as ctx:
            parse("<< 1 2 >>")
        self.assertIn("ожидалось", str(ctx.exception))

    def test_unexpected_end(self):
        """Неожиданный конец текста."""
        with self.assertRaises(ConfigSyntaxError) as ctx:
            parse("$[ a : 1")
        self.assertIn("конец текста", str(ctx.exception))

    def test_unknown_character(self):
        """Недопустимый символ."""
        with self.assertRaises(ConfigSyntaxError) as ctx:
            parse("<< 1, @ >>")
        self.assertIn("недопустимый символ", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
