"""Полный конвейер трансляции: текст -> дерево -> значения -> XML."""

from .evaluator import evaluate_program
from .parser import parse
from .xml_writer import to_xml


def translate(text):
    """Переводит текст на учебном языке в XML-документ."""
    return to_xml(evaluate_program(parse(text)))
