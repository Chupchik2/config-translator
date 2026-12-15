"""Интерфейс командной строки: чтение файла, вывод TOML в stdout."""
import argparse
import sys

from confconv.errors import ConfigError, format_error
from confconv.translator import translate

EXIT_OK = 0
EXIT_ERROR = 1


def build_parser():
    """Создаёт разборщик аргументов командной строки."""
    parser = argparse.ArgumentParser(
        prog="confconv",
        description="Транслятор учебного конфигурационного языка в TOML. "
                    "Результат печатается в стандартный вывод.",
    )
    parser.add_argument(
        "-i", "--input", required=True,
        help="путь к входному файлу с текстом на учебном языке",
    )
    return parser


def read_source(path):
    """Читает входной файл в UTF-8 (BOM допускается)."""
    with open(path, encoding="utf-8-sig") as stream:
        return stream.read()


def print_error(text):
    """Печатает сообщение в stderr, заменяя символы, которых нет в кодировке."""
    encoding = sys.stderr.encoding or "utf-8"
    safe = text.encode(encoding, errors="replace").decode(encoding)
    print(safe, file=sys.stderr)


def main(argv=None):
    """Запускает трансляцию и возвращает код завершения.

    0 — успех, 1 — ошибка в файле или в тексте, 2 — неверные аргументы.
    """
    args = build_parser().parse_args(argv)
    try:
        source = read_source(args.input)
    except (OSError, UnicodeDecodeError) as err:
        print_error(f"Ошибка: не удалось прочитать '{args.input}': {err}")
        return EXIT_ERROR
    try:
        result = translate(source)
    except ConfigError as err:
        print_error(format_error(err, source))
        return EXIT_ERROR
    sys.stdout.write(result)
    return EXIT_OK
