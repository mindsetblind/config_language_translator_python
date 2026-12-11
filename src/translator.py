"""Транслятор учебного конфигурационного языка (вариант 29) в XML.

Конвейер: текст --(Lark)--> дерево разбора --> узлы AST
--> вычисленные значения --> XML-документ в стандартном выводе.

Запуск: ``python src/translator.py -i <файл>``.
"""

import argparse
import operator
import sys
from dataclasses import dataclass
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, indent, tostring

from lark import Lark, Transformer, v_args
from lark.exceptions import (
    UnexpectedCharacters,
    UnexpectedEOF,
    UnexpectedInput,
    UnexpectedToken,
)


class ConfigError(Exception):
    """Базовая ошибка трансляции конфигурации."""


class ConfigSyntaxError(ConfigError):
    """Синтаксическая ошибка во входном тексте."""


class ConfigEvalError(ConfigError):
    """Ошибка вычисления на этапе трансляции (константы, выражения)."""


@dataclass(frozen=True)
class Literal:
    """Числовой или строковый литерал."""

    value: object


@dataclass(frozen=True)
class ArrayNode:
    """Массив ``<< значение, ... >>``."""

    items: tuple


@dataclass(frozen=True)
class Pair:
    """Элемент словаря ``имя : значение``."""

    name: str
    value: object
    line: int


@dataclass(frozen=True)
class DictNode:
    """Словарь ``$[ имя : значение, ... ]``."""

    pairs: tuple


@dataclass(frozen=True)
class ExprToken:
    """Элемент постфиксного выражения: ссылка, операция или функция."""

    kind: str
    value: str


@dataclass(frozen=True)
class ExprNode:
    """Постфиксное константное выражение ``#{ ... }``."""

    tokens: tuple
    line: int


@dataclass(frozen=True)
class Decl:
    """Объявление константы ``def имя := значение``."""

    name: str
    value: object
    line: int


_GRAMMAR_PATH = Path(__file__).with_name("grammar.lark")
_LARK = Lark(
    _GRAMMAR_PATH.read_text(encoding="utf-8"),
    parser="lalr",
    lexer="basic",
    propagate_positions=True,
)


class AstBuilder(Transformer):
    """Преобразует дерево разбора Lark в узлы AST."""

    def start(self, children):
        """Возвращает список объявлений и значений верхнего уровня."""
        return list(children)

    def number(self, children):
        """Строит числовой литерал."""
        return Literal(int(children[0]))

    def string(self, children):
        """Строит строковый литерал, отбрасывая кавычки."""
        return Literal(str(children[0])[1:-1])

    def array(self, children):
        """Строит массив."""
        return ArrayNode(tuple(children))

    def dict(self, children):
        """Строит словарь."""
        return DictNode(tuple(children))

    @v_args(meta=True)
    def pair(self, meta, children):
        """Строит элемент словаря."""
        name, value = children
        return Pair(str(name), value, meta.line)

    @v_args(meta=True)
    def decl(self, meta, children):
        """Строит объявление константы."""
        name, value = children
        return Decl(str(name), value, meta.line)

    @v_args(meta=True)
    def expr(self, meta, children):
        """Строит постфиксное выражение."""
        return ExprNode(tuple(children), meta.line)

    def ref(self, children):
        """Ссылка на константу внутри выражения."""
        return ExprToken("ref", str(children[0]))

    def op(self, children):
        """Арифметическая операция внутри выражения."""
        return ExprToken("op", str(children[0]))

    def f_chr(self, _children):
        """Вызов функции chr()."""
        return ExprToken("func", "chr")

    def f_concat(self, _children):
        """Вызов функции concat()."""
        return ExprToken("func", "concat")


def _terminal_text(name):
    """Возвращает человекочитаемое представление терминала грамматики."""
    if name == "$END":
        return "конец текста"
    try:
        return repr(_LARK.get_terminal(name).pattern.value)
    except KeyError:
        return name


def _describe(error, text):
    """Формирует понятное сообщение о синтаксической ошибке."""
    where = f"строка {error.line}, столбец {error.column}"
    if isinstance(error, UnexpectedCharacters):
        what = f"недопустимый символ {error.char!r}"
    elif isinstance(error, UnexpectedEOF):
        what = "неожиданный конец входного текста"
    elif isinstance(error, UnexpectedToken):
        found = _terminal_text(error.token.type)
        if error.token.type != "$END":
            found = repr(str(error.token))
        names = error.accepts or error.expected
        expected = ", ".join(sorted(map(_terminal_text, names)))
        what = f"неожиданно {found}, ожидалось: {expected}"
    else:
        what = "синтаксическая ошибка"
    context = error.get_context(text).rstrip()
    return f"{where}: {what}\n{context}"


def parse(text):
    """Разбирает текст и возвращает список узлов верхнего уровня.

    Синтаксические ошибки превращаются в ``ConfigSyntaxError``.
    """
    try:
        tree = _LARK.parse(text)
    except UnexpectedInput as error:
        raise ConfigSyntaxError(_describe(error, text)) from None
    return AstBuilder().transform(tree)


BINARY_ARITY = 2
UNARY_ARITY = 1
SINGLE_RESULT = 1
ZERO = 0
MIN_CODE_POINT = 0
MAX_CODE_POINT = 0x10FFFF


def _divide(left, right):
    """Деление: целое, если делится нацело, иначе дробное."""
    if right == ZERO:
        raise ZeroDivisionError
    if isinstance(left, int) and isinstance(right, int):
        quotient, remainder = divmod(left, right)
        if remainder == ZERO:
            return quotient
    return left / right


OPERATIONS = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "/": _divide,
}


def _is_number(value):
    """Проверяет, что значение является числом."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _fail(line, message):
    """Возбуждает ошибку вычисления с номером строки."""
    raise ConfigEvalError(f"строка {line}: {message}")


def _pop(stack, count, what, line):
    """Снимает ``count`` операндов со стека в порядке их записи."""
    if len(stack) < count:
        _fail(line, f"недостаточно операндов для {what!r}")
    operands = stack[-count:]
    del stack[-count:]
    return operands


def apply_operation(symbol, stack, line):
    """Выполняет арифметическую операцию над двумя верхними операндами."""
    left, right = _pop(stack, BINARY_ARITY, symbol, line)
    if not (_is_number(left) and _is_number(right)):
        _fail(line, f"операция {symbol!r} применима только к числам")
    try:
        stack.append(OPERATIONS[symbol](left, right))
    except ZeroDivisionError:
        _fail(line, "деление на ноль")


def _chr(stack, line):
    """Функция chr(): код символа -> строка из одного символа."""
    (code,) = _pop(stack, UNARY_ARITY, "chr", line)
    if not isinstance(code, int) or isinstance(code, bool):
        _fail(line, "chr() ожидает целое число")
    if not MIN_CODE_POINT <= code <= MAX_CODE_POINT:
        _fail(line, f"chr(): недопустимый код символа {code}")
    stack.append(chr(code))


def _concat(stack, line):
    """Функция concat(): склейка строк/чисел или массивов."""
    left, right = _pop(stack, BINARY_ARITY, "concat", line)
    if isinstance(left, list) and isinstance(right, list):
        stack.append(left + right)
        return
    scalars = (str, int, float)
    if isinstance(left, scalars) and isinstance(right, scalars):
        stack.append(f"{left}{right}")
        return
    _fail(line, "concat() ожидает две строки/числа или два массива")


FUNCTIONS = {"chr": _chr, "concat": _concat}


class Evaluator:
    """Вычисляет программу: объявляет константы и строит значения."""

    def __init__(self):
        """Создаёт вычислитель с пустой таблицей констант."""
        self.constants = {}

    def run(self, items):
        """Обрабатывает элементы верхнего уровня, возвращает значения."""
        results = []
        for item in items:
            if isinstance(item, Decl):
                self.declare(item)
            else:
                results.append(self.evaluate(item))
        return results

    def declare(self, decl):
        """Объявляет константу; повторное объявление запрещено."""
        if decl.name in self.constants:
            _fail(decl.line, f"константа {decl.name!r} уже объявлена")
        self.constants[decl.name] = self.evaluate(decl.value)

    def evaluate(self, node):
        """Вычисляет значение узла дерева."""
        if isinstance(node, Literal):
            return node.value
        if isinstance(node, ArrayNode):
            return [self.evaluate(item) for item in node.items]
        if isinstance(node, DictNode):
            return self._evaluate_dict(node)
        if isinstance(node, ExprNode):
            return self._evaluate_expr(node)
        raise TypeError(f"неизвестный узел: {node!r}")

    def _evaluate_dict(self, node):
        """Вычисляет словарь, проверяя уникальность ключей."""
        result = {}
        for pair in node.pairs:
            if pair.name in result:
                _fail(pair.line, f"повторяющийся ключ {pair.name!r}")
            result[pair.name] = self.evaluate(pair.value)
        return result

    def _evaluate_expr(self, node):
        """Вычисляет постфиксное выражение на стеке."""
        stack = []
        for token in node.tokens:
            self._step(stack, token, node.line)
        if len(stack) != SINGLE_RESULT:
            _fail(
                node.line,
                f"выражение должно давать одно значение, "
                f"получено {len(stack)}",
            )
        return stack[ZERO]

    def _step(self, stack, token, line):
        """Обрабатывает один элемент постфиксного выражения."""
        if isinstance(token, Literal):
            stack.append(token.value)
        elif token.kind == "ref":
            stack.append(self._lookup(token.value, line))
        elif token.kind == "op":
            apply_operation(token.value, stack, line)
        else:
            FUNCTIONS[token.value](stack, line)

    def _lookup(self, name, line):
        """Возвращает значение объявленной ранее константы."""
        if name not in self.constants:
            _fail(line, f"константа {name!r} не объявлена")
        return self.constants[name]


def evaluate_program(items):
    """Вычисляет список узлов верхнего уровня."""
    return Evaluator().run(items)


XML_HEADER = '<?xml version="1.0" encoding="UTF-8"?>\n'
INDENT = "  "


def _format_number(value):
    """Возвращает текстовое представление числа."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def build_element(value):
    """Строит XML-элемент для значения любого типа."""
    if isinstance(value, str):
        element = Element("string")
        element.text = value
    elif isinstance(value, (int, float)):
        element = Element("number")
        element.text = _format_number(value)
    elif isinstance(value, list):
        element = Element("array")
        element.extend(build_element(item) for item in value)
    elif isinstance(value, dict):
        element = Element("dict")
        for key, item in value.items():
            entry = SubElement(element, "entry", key=key)
            entry.append(build_element(item))
    else:
        raise TypeError(f"неподдерживаемый тип значения: {value!r}")
    return element


def to_xml(values):
    """Сериализует значения верхнего уровня в XML-текст с корнем config."""
    root = Element("config")
    root.extend(build_element(value) for value in values)
    indent(root, space=INDENT)
    return XML_HEADER + tostring(root, encoding="unicode") + "\n"


def load(text):
    """Разбирает и вычисляет текст, возвращает значения верхнего уровня."""
    return evaluate_program(parse(text))


def translate(text):
    """Переводит текст на учебном языке в XML-документ."""
    return to_xml(load(text))


EXIT_OK = 0
EXIT_ERROR = 1


def build_arg_parser():
    """Создаёт разборщик аргументов командной строки."""
    parser = argparse.ArgumentParser(
        prog="translator.py",
        description=(
            "Перевод учебного конфигурационного языка (вариант 29) в XML. "
            "Результат выводится в стандартный вывод."
        ),
    )
    parser.add_argument(
        "-i",
        "--input",
        required=True,
        help="путь к входному файлу на учебном конфигурационном языке",
    )
    return parser


def main(argv=None):
    """Точка входа: читает файл, транслирует, печатает XML."""
    args = build_arg_parser().parse_args(argv)
    try:
        text = Path(args.input).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        print(f"ошибка: не удалось прочитать {args.input}: {error}",
              file=sys.stderr)
        return EXIT_ERROR
    try:
        result = translate(text)
    except ConfigError as error:
        print(f"ошибка: {error}", file=sys.stderr)
        return EXIT_ERROR
    sys.stdout.write(result)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
