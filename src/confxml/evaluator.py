"""Вычисление значений и константных выражений на этапе трансляции."""

import operator

from .errors import ConfigEvalError
from .nodes import ArrayNode, Decl, DictNode, ExprNode, Literal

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
