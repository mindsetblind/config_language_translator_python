"""Синтаксический разбор учебного языка с помощью Lark."""

from pathlib import Path

from lark import Lark, Transformer, v_args
from lark.exceptions import (
    UnexpectedCharacters,
    UnexpectedEOF,
    UnexpectedInput,
    UnexpectedToken,
)

from .errors import ConfigSyntaxError
from .nodes import (
    ArrayNode,
    Decl,
    DictNode,
    ExprNode,
    ExprToken,
    Literal,
    Pair,
)

_GRAMMAR_PATH = Path(__file__).with_name("grammar.lark")
_LARK = Lark(
    _GRAMMAR_PATH.read_text(encoding="utf-8"),
    parser="lalr",
    lexer="basic",
    propagate_positions=True,
)


class _AstBuilder(Transformer):
    """Преобразует дерево разбора Lark в узлы из модуля ``nodes``."""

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
    return _AstBuilder().transform(tree)
