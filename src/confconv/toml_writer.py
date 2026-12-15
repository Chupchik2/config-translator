"""Запись вычисленных значений в формат TOML.

Обычные значения и массивы без словарей записываются как ``ключ = значение``,
вложенные словари как секции ``[a.b]``, а массивы, состоящие только из
словарей, как массивы таблиц ``[[a.b]]``. Остальные сочетания (например,
массив из чисел и словарей) записываются встроенными таблицами в одной строке.
"""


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


def is_table_array(value):
    """Непустой список, все элементы которого словари."""
    return (isinstance(value, list) and bool(value)
            and all(isinstance(item, dict) for item in value))


def split_table(table):
    """Делит таблицу на обычные значения, подтаблицы и массивы таблиц."""
    plain, tables, arrays = [], [], []
    for key, item in table.items():
        if isinstance(item, dict):
            tables.append((key, item))
        elif is_table_array(item):
            arrays.append((key, item))
        else:
            plain.append((key, item))
    return plain, tables, arrays


def start_section(lines, header):
    """Добавляет заголовок секции, отделяя его пустой строкой."""
    if lines:
        lines.append("")
    lines.append(header)


def write_body(table, path, lines):
    """Дописывает содержимое таблицы: значения, подтаблицы, массивы таблиц."""
    plain, tables, arrays = split_table(table)
    for key, item in plain:
        lines.append(f"{key} = {inline_value(item)}")
    for key, item in tables:
        write_table(item, path + [key], lines)
    for key, items in arrays:
        for element in items:
            start_section(lines, "[[" + ".".join(path + [key]) + "]]")
            write_body(element, path + [key], lines)


def write_table(table, path, lines):
    """Дописывает секцию [a.b] и её содержимое.

    Заголовок нужен таблице с собственными значениями или пустой; для
    промежуточных таблиц его создаёт сам TOML.
    """
    plain, tables, arrays = split_table(table)
    if plain or not (tables or arrays):
        start_section(lines, "[" + ".".join(path) + "]")
    write_body(table, path, lines)


def dumps(root):
    """Возвращает текст TOML для корневого словаря root."""
    lines = []
    write_body(root, [], lines)
    return "\n".join(lines) + "\n" if lines else ""
