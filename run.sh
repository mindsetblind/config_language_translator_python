#!/bin/sh
# Запуск транслятора учебного конфигурационного языка (вариант 29).
#   ./run.sh setup               - создать .venv и установить зависимости
#   ./run.sh run -i <file.conf>  - перевести файл в XML (stdout)
#   ./run.sh test                - запустить тесты
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
VENV="$ROOT/.venv"
PY="$VENV/bin/python"
[ -x "$PY" ] || PY=python3
export PYTHONPATH="$ROOT/src"
cmd="$1"
[ $# -gt 0 ] && shift
case "$cmd" in
    setup) python3 -m venv "$VENV"
           "$VENV/bin/pip" install -r "$ROOT/requirements.txt" ;;
    run)   exec "$PY" "$ROOT/src/translator.py" "$@" ;;
    test)  exec "$PY" -m unittest discover -s "$ROOT/tests" -v ;;
    *)     echo "usage: $0 {setup|run|test} [args...]" >&2; exit 2 ;;
esac
