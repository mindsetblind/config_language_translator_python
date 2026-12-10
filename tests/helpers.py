"""Вспомогательные функции для тестов."""

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from confxml.evaluator import evaluate_program  # noqa: E402
from confxml.parser import parse  # noqa: E402


def run(text):
    """Разбирает и вычисляет текст, возвращает значения верхнего уровня."""
    return evaluate_program(parse(text))


def run_one(text):
    """Возвращает единственное значение верхнего уровня."""
    (value,) = run(text)
    return value
