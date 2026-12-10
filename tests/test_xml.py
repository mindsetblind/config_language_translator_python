"""Тесты XML-вывода и интерфейса командной строки."""

import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tests.helpers import SRC  # noqa: F401
from confxml.cli import EXIT_ERROR, EXIT_OK, main
from confxml.translator import translate
from confxml.xml_writer import to_xml

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class XmlWriterTests(unittest.TestCase):
    """Преобразование значений в XML."""

    def test_header_and_root(self):
        """Документ начинается с заголовка и имеет корень config."""
        text = to_xml([])
        self.assertTrue(text.startswith('<?xml version="1.0"'))
        self.assertEqual(ET.fromstring(text).tag, "config")

    def test_scalars(self):
        """Числа и строки."""
        root = ET.fromstring(to_xml([5, "hi", 2.5]))
        self.assertEqual([(e.tag, e.text) for e in root],
                         [("number", "5"), ("string", "hi"),
                          ("number", "2.5")])

    def test_escaping(self):
        """Спецсимволы XML экранируются."""
        text = to_xml(["<a & b>"])
        self.assertIn("&lt;a &amp; b&gt;", text)
        self.assertEqual(ET.fromstring(text)[0].text, "<a & b>")

    def test_nested_structure(self):
        """Словарь с массивом внутри."""
        root = ET.fromstring(to_xml([{"list": [1, {"x": "y"}]}]))
        entry = root.find("dict/entry")
        self.assertEqual(entry.get("key"), "list")
        array = entry.find("array")
        self.assertEqual(array[0].text, "1")
        self.assertEqual(array.find("dict/entry").get("key"), "x")

    def test_translate_pipeline(self):
        """Полная трансляция текста."""
        root = ET.fromstring(translate("def a := 2 $[ b : #{a a *} ]"))
        self.assertEqual(root.find("dict/entry/number").text, "4")


class CliTests(unittest.TestCase):
    """Запуск через main()."""

    def _run(self, path):
        """Запускает CLI, возвращает код, stdout и stderr."""
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--input", str(path)])
        return code, out.getvalue(), err.getvalue()

    def _write(self, text):
        """Создаёт временный входной файл."""
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".conf", delete=False, encoding="utf-8")
        with handle:
            handle.write(text)
        self.addCleanup(Path(handle.name).unlink)
        return handle.name

    def test_success(self):
        """Корректный файл печатается в stdout."""
        code, out, err = self._run(self._write('$[ a : "b" ]'))
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(err, "")
        self.assertEqual(ET.fromstring(out).find("dict/entry").get("key"),
                         "a")

    def test_syntax_error(self):
        """Синтаксическая ошибка: сообщение в stderr, код 1."""
        code, out, err = self._run(self._write("<< 1 2 >>"))
        self.assertEqual(code, EXIT_ERROR)
        self.assertEqual(out, "")
        self.assertIn("ошибка", err)

    def test_eval_error(self):
        """Ошибка вычисления: сообщение в stderr, код 1."""
        code, _, err = self._run(self._write("#{x}"))
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("не объявлена", err)

    def test_missing_file(self):
        """Несуществующий файл."""
        code, _, err = self._run("/nonexistent/file.conf")
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("не удалось прочитать", err)

    def test_input_required(self):
        """Без ключа --input argparse завершает работу."""
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                main([])


class ExampleTests(unittest.TestCase):
    """Примеры конфигураций из каталога examples транслируются."""

    def test_examples(self):
        """Каждый пример даёт корректный XML."""
        files = sorted(EXAMPLES.glob("*.conf"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(example=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertEqual(ET.fromstring(translate(text)).tag,
                                 "config")


if __name__ == "__main__":
    unittest.main()
