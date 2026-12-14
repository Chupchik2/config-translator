"""Узлы синтаксического дерева учебного конфигурационного языка."""
from dataclasses import dataclass
from typing import NamedTuple, Tuple


class Position(NamedTuple):
    """Позиция в исходном тексте: строка и столбец, считая с единицы."""

    line: int
    column: int


@dataclass(frozen=True)
class Number:
    """Число: запись хранится как текст, значение вычисляется позже."""

    text: str
    position: Position


@dataclass(frozen=True)
class ConstRef:
    """Вычисление константы на этапе трансляции: ^(имя)."""

    name: str
    position: Position


@dataclass(frozen=True)
class Array:
    """Массив значений."""

    items: Tuple


@dataclass(frozen=True)
class Pair:
    """Пара имя = значение внутри словаря или на верхнем уровне."""

    name: str
    value: object
    position: Position


@dataclass(frozen=True)
class Table:
    """Словарь: последовательность пар."""

    pairs: Tuple


@dataclass(frozen=True)
class Definition:
    """Объявление константы: def имя = значение;"""

    name: str
    value: object
    position: Position


@dataclass(frozen=True)
class Program:
    """Весь документ: объявления, пары и словари верхнего уровня."""

    items: Tuple
