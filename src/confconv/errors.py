"""Ошибки трансляции с указанием места в исходном тексте."""


class ConfigError(Exception):
    """Синтаксическая или семантическая ошибка в исходном тексте."""

    def __init__(self, message, line=None, column=None):
        """Сохраняет сообщение и позицию (строка и столбец с единицы)."""
        super().__init__(message)
        self.message = message
        self.line = line
        self.column = column


def _pointer(line_text, column):
    """Строит строку с указателем ^ под столбцом column."""
    before = line_text[:column - 1]
    prefix = "".join("\t" if char == "\t" else " " for char in before)
    return prefix + "^"


def format_error(error, source):
    """Возвращает сообщение об ошибке с фрагментом исходного текста."""
    if error.line is None:
        return f"Ошибка: {error.message}"
    head = (f"Ошибка (строка {error.line}, столбец {error.column}): "
            f"{error.message}")
    lines = source.splitlines()
    if error.line > len(lines):
        return head
    line_text = lines[error.line - 1]
    return "\n".join([head, "  " + line_text,
                      "  " + _pointer(line_text, error.column)])
