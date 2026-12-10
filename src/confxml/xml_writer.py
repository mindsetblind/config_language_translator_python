"""Формирование XML-документа из вычисленных значений."""

import xml.etree.ElementTree as ET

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
        element = ET.Element("string")
        element.text = value
    elif isinstance(value, (int, float)):
        element = ET.Element("number")
        element.text = _format_number(value)
    elif isinstance(value, list):
        element = ET.Element("array")
        element.extend(build_element(item) for item in value)
    elif isinstance(value, dict):
        element = ET.Element("dict")
        for key, item in value.items():
            entry = ET.SubElement(element, "entry", key=key)
            entry.append(build_element(item))
    else:
        raise TypeError(f"неподдерживаемый тип значения: {value!r}")
    return element


def to_xml(values):
    """Сериализует значения верхнего уровня в XML-текст с корнем config."""
    root = ET.Element("config")
    root.extend(build_element(value) for value in values)
    ET.indent(root, space=INDENT)
    return XML_HEADER + ET.tostring(root, encoding="unicode") + "\n"
