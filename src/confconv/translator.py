"""Полный конвейер трансляции: разбор, вычисление, запись в TOML."""
from confconv.errors import ConfigError
from confconv.evaluator import evaluate
from confconv.parser import parse
from confconv.toml_writer import dumps


def translate(text):
    """Транслирует текст на учебном языке в текст TOML.

    При синтаксической или семантической ошибке бросает ConfigError.
    """
    try:
        return dumps(evaluate(parse(text)))
    except RecursionError as err:
        raise ConfigError("слишком глубокая вложенность конструкций") from err
