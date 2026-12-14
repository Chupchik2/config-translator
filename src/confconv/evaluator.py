"""Вычисление констант и построение значений конфигурации."""
from confconv.ast_nodes import Array, ConstRef, Definition, Number, Pair
from confconv.errors import ConfigError

MAX_INTEGER = 2 ** 63 - 1
MAX_DIGITS = len(str(MAX_INTEGER))
ROOT_PLACE = "на верхнем уровне"
TABLE_PLACE = "в этом словаре"


def number_value(node):
    """Возвращает значение числа; число вне диапазона TOML — ошибка."""
    too_long = len(node.text) > MAX_DIGITS
    if too_long or int(node.text) > MAX_INTEGER:
        raise ConfigError(
            f"число слишком велико для TOML (максимум {MAX_INTEGER})",
            *node.position,
        )
    return int(node.text)


def lookup(node, constants):
    """Подставляет значение константы; необъявленная константа — ошибка."""
    if node.name not in constants:
        raise ConfigError(
            f"константа '{node.name}' не объявлена "
            "(объявление должно стоять выше по тексту)",
            *node.position,
        )
    return constants[node.name]


def add_pair(table, pair, constants, place):
    """Добавляет вычисленную пару в table; дубликат ключа — ошибка."""
    if pair.name in table:
        raise ConfigError(
            f"ключ '{pair.name}' уже определён {place}", *pair.position
        )
    table[pair.name] = value_of(pair.value, constants)


def table_value(node, constants):
    """Строит словарь Python из узла Table."""
    result = {}
    for pair in node.pairs:
        add_pair(result, pair, constants, TABLE_PLACE)
    return result


def value_of(node, constants):
    """Вычисляет значение узла: число, ссылку, массив или словарь."""
    if isinstance(node, Number):
        return number_value(node)
    if isinstance(node, ConstRef):
        return lookup(node, constants)
    if isinstance(node, Array):
        return [value_of(item, constants) for item in node.items]
    return table_value(node, constants)


def define(definition, constants):
    """Запоминает константу; повторное объявление — ошибка."""
    if definition.name in constants:
        raise ConfigError(
            f"константа '{definition.name}' уже объявлена",
            *definition.position,
        )
    constants[definition.name] = value_of(definition.value, constants)


def evaluate(program):
    """Вычисляет программу и возвращает корневой словарь Python.

    Объявления выполняются по порядку; пары и словари верхнего уровня
    объединяются в один корневой словарь.
    """
    constants = {}
    root = {}
    for item in program.items:
        if isinstance(item, Definition):
            define(item, constants)
        elif isinstance(item, Pair):
            add_pair(root, item, constants, ROOT_PLACE)
        else:
            for pair in item.pairs:
                add_pair(root, pair, constants, ROOT_PLACE)
    return root
