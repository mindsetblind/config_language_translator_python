"""Интерфейс командной строки транслятора."""

import argparse
import sys
from pathlib import Path

from .errors import ConfigError
from .translator import translate

EXIT_OK = 0
EXIT_ERROR = 1


def build_arg_parser():
    """Создаёт разборщик аргументов командной строки."""
    parser = argparse.ArgumentParser(
        prog="confxml",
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
