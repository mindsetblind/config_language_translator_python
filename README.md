# Транслятор учебного конфигурационного языка в XML (вариант 29)

## 1. Общее описание

Инструмент командной строки `confxml` переводит текст на учебном
конфигурационном языке в XML. Входной файл задаётся ключом `-i/--input`,
результат выводится в стандартный вывод. Синтаксические ошибки и ошибки
вычисления выводятся в стандартный поток ошибок с номером строки (и
столбца), код завершения при ошибке — `1`.

Реализация написана на Python 3. Синтаксический разбор выполняется
специализированным инструментом — библиотекой
[Lark](https://github.com/lark-parser/lark) (LALR(1)-парсер по грамматике
из файла [`src/confxml/grammar.lark`](src/confxml/grammar.lark)).

Конвейер трансляции:

```
текст --(Lark)--> дерево разбора --(Transformer)--> AST
      --(Evaluator)--> значения Python --(ElementTree)--> XML
```

## 2. Синтаксис языка

| Конструкция | Синтаксис | Пример |
|---|---|---|
| Число | `[1-9][0-9]*` | `8080` |
| Строка | `"Это строка"` (любые символы, кроме `"`) | `"localhost"` |
| Массив | `<< значение, значение, ... >>` | `<< 1, "a", << 2 >> >>` |
| Словарь | `$[ имя : значение, ... ]` | `$[ host : "a", port : 80 ]` |
| Имя | `[_a-z]+` | `max_size` |
| Объявление константы | `def имя := значение` | `def port := 80` |
| Константное выражение | `#{ ... }` (постфиксная форма) | `#{port 1 +}` |

Значением может быть число, строка, массив, словарь или константное
выражение; массивы и словари могут быть вложены друг в друга на любую
глубину. После последнего элемента массива/словаря допускается запятая.
Пробелы, табуляции и переводы строк игнорируются. Слова `def`, `chr`,
`concat` зарезервированы и не могут быть именами.

Программа — последовательность объявлений констант и значений. Каждое
значение верхнего уровня становится дочерним элементом корня `<config>`;
объявления констант в результат не попадают.

### Константы и выражения

Константа объявляется конструкцией `def имя := значение` и доступна
только после объявления. Повторное объявление — ошибка.

Выражение `#{ ... }` вычисляется на этапе трансляции на стеке
(обратная польская запись). Операнды: числа, строки, имена констант.

| Операция | Действие | Пример | Результат |
|---|---|---|---|
| `+` | сложение | `#{2 3 +}` | `5` |
| `-` | вычитание | `#{2 3 -}` | `-1` |
| `*` | умножение | `#{6 7 *}` | `42` |
| `/` | деление (целое, если делится нацело) | `#{7 2 /}` | `3.5` |
| `chr` | код символа → строка | `#{65 chr}` | `"A"` |
| `concat` | склейка строк/чисел или двух массивов | `#{"v" 2 concat}` | `"v2"` |

Ссылка на константу — это выражение из одного имени: `#{имя}`.
Выражение должно оставить на стеке ровно одно значение.

### Обнаруживаемые ошибки

* недопустимый символ, неожиданная лексема или конец текста (с указанием
  строки, столбца и ожидаемых лексем);
* обращение к необъявленной константе, повторное объявление константы;
* повторяющийся ключ словаря;
* нехватка операндов, лишние значения на стеке, пустое выражение;
* арифметика над нечисловыми значениями, деление на ноль;
* `chr()` от не целого числа или недопустимого кода;
* `concat()` от несовместимых значений.

## 3. Формат XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<config>
  <number>5</number>
  <string>текст</string>
  <array>
    <number>1</number>
  </array>
  <dict>
    <entry key="имя">
      <number>2</number>
    </entry>
  </dict>
</config>
```

Специальные символы XML в строках экранируются автоматически.

## 4. Структура проекта

```
src/confxml/
  grammar.lark   грамматика языка для Lark
  parser.py      разбор текста, построение AST, сообщения об ошибках
  nodes.py       классы узлов AST
  evaluator.py   константы и постфиксные выражения
  xml_writer.py  построение XML
  translator.py  функция translate(text) -> XML
  cli.py         интерфейс командной строки
  __main__.py    запуск через python -m confxml
tests/           модульные тесты (unittest)
examples/        примеры конфигураций
run.sh           установка, запуск и тесты
```

### Основные функции

| Функция | Назначение |
|---|---|
| `parser.parse(text)` | разбирает текст, возвращает список узлов AST или бросает `ConfigSyntaxError` |
| `evaluator.evaluate_program(items)` | объявляет константы, вычисляет выражения, возвращает значения или бросает `ConfigEvalError` |
| `xml_writer.to_xml(values)` | сериализует значения в XML-документ |
| `translator.translate(text)` | полный конвейер: текст → XML |
| `cli.main(argv)` | разбор ключей, чтение файла, вывод результата; возвращает код завершения |

### Ключи командной строки

| Ключ | Описание |
|---|---|
| `-i`, `--input` | путь к входному файлу (обязательный) |
| `-h`, `--help` | справка |

## 5. Сборка и запуск тестов

Требуется Python 3.9+.

```bash
./run.sh setup
```

Создаёт виртуальное окружение `.venv` и устанавливает зависимости из
`requirements.txt` (Lark).

```bash
./run.sh run -i examples/web_server.conf
```

```bash
./run.sh test
```

Без скрипта:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
PYTHONPATH=src .venv/bin/python -m confxml -i examples/game_level.conf
```

```bash
.venv/bin/python -m unittest discover -s tests -t . -v
```

Тесты покрывают все конструкции языка (в том числе вложенные массивы и
словари, константы внутри структур, вложенные вызовы функций), ошибки
разбора и вычисления, XML-вывод, CLI и примеры из `examples/`.

## 6. Примеры использования

### Пример 1. Конфигурация веб-сервера

[`examples/web_server.conf`](examples/web_server.conf):

```
def base_port := 8000
def workers := 4
def domain := "example.org"
def static_types := << "css", "js", "png" >>
def media_types := << "mp4", "webm" >>

$[
  server : $[
    name : #{"www." domain concat},
    port : #{base_port 80 +},
    admin_port : #{base_port 443 +},
    workers : #{workers},
    threads : #{workers 8 *},
    queue : #{workers 8 * 2 /},
  ],
  upstreams : <<
    $[ host : "10.0.0.11", port : #{base_port 1 +}, weight : 3 ],
    $[ host : "10.0.0.12", port : #{base_port 2 +}, weight : 1 ],
  >>,
  cache : $[
    extensions : #{static_types media_types concat},
    ttl_minutes : #{24 60 *},
  ],
  log_prefix : #{91 chr "access" concat 93 chr concat},
]
```

Фрагмент результата `./run.sh run -i examples/web_server.conf`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<config>
  <dict>
    <entry key="server">
      <dict>
        <entry key="name">
          <string>www.example.org</string>
        </entry>
        <entry key="port">
          <number>8080</number>
        </entry>
        ...
    <entry key="cache">
      <dict>
        <entry key="extensions">
          <array>
            <string>css</string>
            <string>js</string>
            <string>png</string>
            <string>mp4</string>
            <string>webm</string>
          </array>
        </entry>
        <entry key="ttl_minutes">
          <number>1440</number>
        </entry>
      </dict>
    </entry>
    <entry key="log_prefix">
      <string>[access]</string>
    </entry>
  </dict>
</config>
```

### Пример 2. Уровень компьютерной игры

[`examples/game_level.conf`](examples/game_level.conf):

```
def width := 64
def height := 48
def lives := 3
def hero := "Rex"

$[
  level : $[
    title : #{"Cave " 2 concat},
    size : << #{width}, #{height} >>,
    cells : #{width height *},
    center : << #{width 2 /}, #{height 2 /} >>,
  ],
  player : $[
    name : #{hero},
    lives : #{lives},
    grade : #{64 lives + chr},
    inventory : << "torch", "rope", $[ item : "key", count : 2 ] >>,
  ],
  enemies : <<
    $[ kind : "bat", hp : 10, speed : #{3 2 /} ],
    $[ kind : "golem", hp : #{10 lives * 5 -}, speed : 1 ],
  >>,
]
```

Здесь `cells` = 3072, `center` = `<< 32, 24 >>`, `grade` = `"C"`,
скорость летучей мыши = 1.5, здоровье голема = 25.

### Сообщения об ошибках

```
$ ./run.sh run -i bad.conf          # в словаре пропущена запятая
ошибка: строка 3, столбец 3: неожиданно 'b', ожидалось: ',', ']'
  b : 2
  ^
```

```
$ ./run.sh run -i bad2.conf         # #{n missing +}
ошибка: строка 2: константа 'missing' не объявлена
```
