"""Запись вычисленных значений в формат TOML."""


def inline_value(value):
    """Записывает значение в одну строку (для массивов и вложенных данных)."""
    if isinstance(value, dict):
        if not value:
            return "{}"
        pairs = ", ".join(
            f"{key} = {inline_value(item)}" for key, item in value.items()
        )
        return "{ " + pairs + " }"
    if isinstance(value, list):
        return "[" + ", ".join(inline_value(item) for item in value) + "]"
    return str(value)


def split_table(table):
    """Делит таблицу на обычные значения и вложенные таблицы."""
    plain, nested = [], []
    for key, item in table.items():
        (nested if isinstance(item, dict) else plain).append((key, item))
    return plain, nested


def needs_header(path, plain, nested):
    """Нужен ли заголовок [a.b]: у таблицы есть значения или она пуста."""
    return bool(path) and (bool(plain) or not nested)


def write_table(table, path, lines):
    """Дописывает в lines таблицу: сначала значения, затем подтаблицы.

    Промежуточные таблицы без собственных значений TOML создаёт сам,
    поэтому их заголовки не выводятся.
    """
    plain, nested = split_table(table)
    if needs_header(path, plain, nested):
        if lines:
            lines.append("")
        lines.append("[" + ".".join(path) + "]")
    for key, item in plain:
        lines.append(f"{key} = {inline_value(item)}")
    for key, item in nested:
        write_table(item, path + [key], lines)


def dumps(root):
    """Возвращает текст TOML для корневого словаря root."""
    lines = []
    write_table(root, [], lines)
    return "\n".join(lines) + "\n" if lines else ""
