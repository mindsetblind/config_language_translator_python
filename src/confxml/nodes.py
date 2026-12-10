"""Узлы абстрактного синтаксического дерева конфигурации."""

from dataclasses import dataclass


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
