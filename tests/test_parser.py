"""Тесты синтаксического разбора: все конструкции языка и ошибки."""
import unittest

from confconv.ast_nodes import (
    Array,
    ConstRef,
    Definition,
    Number,
    Pair,
    Program,
    Table,
)
from confconv.errors import ConfigError
from confconv.parser import parse


def shape_value(node):
    """Упрощённое представление значения (число, ссылка, массив, словарь)."""
    if isinstance(node, Number):
        return int(node.text)
    if isinstance(node, ConstRef):
        return ("ref", node.name)
    if isinstance(node, Array):
        return [shape(item) for item in node.items]
    if isinstance(node, Table):
        return {"table": [shape(pair) for pair in node.pairs]}
    raise AssertionError(f"неизвестный узел {node!r}")


def shape(node):
    """Упрощённое представление дерева без позиций, удобное для сравнения."""
    if isinstance(node, Program):
        return [shape(item) for item in node.items]
    if isinstance(node, Pair):
        return (node.name, shape(node.value))
    if isinstance(node, Definition):
        return ("def", node.name, shape(node.value))
    return shape_value(node)


def shape_of(text):
    """Разбирает текст и возвращает упрощённое дерево."""
    return shape(parse(text))


def error_of(text):
    """Разбирает текст, который должен быть неверным; возвращает ошибку."""
    try:
        parse(text)
    except ConfigError as err:
        return err
    raise AssertionError(f"ошибка не обнаружена в {text!r}")


class NumbersTest(unittest.TestCase):
    """Числа [1-9][0-9]*."""

    def test_valid_numbers(self):
        """Допустимые записи чисел."""
        for text in ("1", "9", "10", "42", "1000000", "123456789012"):
            with self.subTest(text=text):
                self.assertEqual(shape_of(f"a = {text}"), [("a", int(text))])

    def test_invalid_numbers(self):
        """Ноль, ведущие нули, знак и дробная часть недопустимы."""
        for text in ("0", "00", "05", "-1", "+1", "1.5", ".5", "1e3"):
            with self.subTest(text=text):
                error_of(f"a = {text}")

    def test_zero_message(self):
        """Для нуля даётся подсказка."""
        err = error_of("a = 0")
        self.assertIn("нуля", err.message)
        self.assertEqual((err.line, err.column), (1, 5))


class NamesTest(unittest.TestCase):
    """Имена [a-z]+."""

    def test_valid_names(self):
        """Строчные латинские буквы, в том числе начинающиеся с def."""
        for name in ("a", "abc", "zzzz", "default", "definition", "undef"):
            with self.subTest(name=name):
                self.assertEqual(shape_of(f"{name} = 1"), [(name, 1)])

    def test_invalid_names(self):
        """Заглавные буквы, цифры, подчёркивание, кириллица."""
        for name in ("A", "Ab", "a1", "a_b", "имя", "a-b", "1a"):
            with self.subTest(name=name):
                error_of(f"{name} = 1")

    def test_uppercase_hint(self):
        """Сообщение про заглавную букву подсказывает допустимые символы."""
        self.assertIn("a-z", error_of("A = 1").message)


class ArraysTest(unittest.TestCase):
    """Массивы [ значение значение ... ]."""

    def test_empty_and_flat(self):
        """Пустой и плоский массивы."""
        self.assertEqual(shape_of("a = [ ]"), [("a", [])])
        self.assertEqual(shape_of("a = []"), [("a", [])])
        self.assertEqual(shape_of("a = [ 1 2 3 ]"), [("a", [1, 2, 3])])

    def test_separators(self):
        """Разделители: любые пробельные символы, в том числе переносы."""
        self.assertEqual(shape_of("a = [1\n2\t3  4]"), [("a", [1, 2, 3, 4])])

    def test_nested(self):
        """Вложенные массивы и смешанные значения."""
        text = "a = [ [ 1 2 ] [ ] [ [ 3 ] ] { b = 4 } ^(c) 5 ]"
        expected = [("a", [[1, 2], [], [[3]], {"table": [("b", 4)]},
                           ("ref", "c"), 5])]
        self.assertEqual(shape_of(text), expected)

    def test_errors(self):
        """Запятые, незакрытая скобка, лишняя скобка."""
        for text in ("a = [ 1, 2 ]", "a = [ 1 2", "a = 1 ]", "a = [ 1 ] ]",
                     "a = [ , ]", "a = [ b ]"):
            with self.subTest(text=text):
                error_of(text)


class TablesTest(unittest.TestCase):
    """Словари { имя = значение ... }."""

    def test_empty_and_flat(self):
        """Пустой словарь и словарь с парами, в том числе в строках."""
        self.assertEqual(shape_of("a = { }"), [("a", {"table": []})])
        text = "a = {\n  b = 1\n  c = 2\n  d = [ 3 ]\n}"
        expected = [("a", {"table": [("b", 1), ("c", 2), ("d", [3])]})]
        self.assertEqual(shape_of(text), expected)

    def test_one_line(self):
        """Пары разделяются пробелами, в одной строке."""
        self.assertEqual(shape_of("a = { b = 1 c = 2 }"),
                         [("a", {"table": [("b", 1), ("c", 2)]})])

    def test_nested(self):
        """Словари в словарях и в массивах."""
        text = "a = { b = { c = { d = 1 } } e = [ { f = 2 } { } ] }"
        deep = {"table": [("c", {"table": [("d", 1)]})]}
        expected = [("a", {"table": [
            ("b", deep),
            ("e", [{"table": [("f", 2)]}, {"table": []}]),
        ]})]
        self.assertEqual(shape_of(text), expected)

    def test_errors(self):
        """Запятая, точка с запятой, двоеточие, нет значения, нет скобки."""
        for text in ("a = { b = 1, c = 2 }", "a = { b = 1; }", "a = { b : 1 }",
                     "a = { b = }", "a = { b = 1", "a = { b }", "a = { 1 }",
                     "a = { = 1 }"):
            with self.subTest(text=text):
                error_of(text)


class DefinitionsTest(unittest.TestCase):
    """Объявления констант def имя = значение;"""

    def test_values(self):
        """Числа, массивы, словари и ссылки в значении."""
        text = "def n = 5; def l = [ 1 2 ]; def t = { a = 1 }; def r = ^(n);"
        expected = [
            ("def", "n", 5),
            ("def", "l", [1, 2]),
            ("def", "t", {"table": [("a", 1)]}),
            ("def", "r", ("ref", "n")),
        ]
        self.assertEqual(shape_of(text), expected)

    def test_layout(self):
        """Объявление можно разбить по строкам."""
        text = "def\n  size\n  =\n  [ 1\n 2 ]\n;"
        self.assertEqual(shape_of(text), [("def", "size", [1, 2])])

    def test_errors(self):
        """Нет точки с запятой, нет знака равенства, зарезервированное слово."""
        for text in ("def a = 1", "def a 1;", "def = 1;", "def def = 1;",
                     "def A = 1;", "def a = ;", "def a = 1 2;", "def;"):
            with self.subTest(text=text):
                error_of(text)

    def test_def_is_reserved(self):
        """Слово def нельзя использовать как имя ключа."""
        error_of("def = 1")
        error_of("a = { def = 1 }")

    def test_semicolon_message(self):
        """Сообщение о пропущенной точке с запятой."""
        err = error_of("def a = 1")
        self.assertIn("конец файла", err.message)
        self.assertIn("';'", err.message)


class ConstRefTest(unittest.TestCase):
    """Вычисление констант ^(имя)."""

    def test_positions(self):
        """Ссылка допустима везде, где допустимо значение."""
        text = "a = ^(x) b = [ ^(y) ^(z) ] c = { d = ^(w) }"
        expected = [
            ("a", ("ref", "x")),
            ("b", [("ref", "y"), ("ref", "z")]),
            ("c", {"table": [("d", ("ref", "w"))]}),
        ]
        self.assertEqual(shape_of(text), expected)

    def test_adjacent(self):
        """Ссылки подряд без пробелов."""
        self.assertEqual(shape_of("a = [^(x)^(y)]"),
                         [("a", [[("ref", "x"), ("ref", "y")]][0])])

    def test_invalid_forms(self):
        """Неверные записи ссылок."""
        for text in ("a = ^x", "a = ^(", "a = ^()", "a = ^(X)", "a = ^(a b)",
                     "a = ^(1)", "a = ^ (x)", "a = ^( x )", "a = (x)",
                     "a = $(x)"):
            with self.subTest(text=text):
                error_of(text)

    def test_hint(self):
        """Подсказка о правильной записи."""
        self.assertIn("^(имя)", error_of("a = ^x").message)


class CommentsTest(unittest.TestCase):
    """Многострочные комментарии |# ... #|."""

    def test_single_and_multi_line(self):
        """Комментарий в одну и в несколько строк."""
        self.assertEqual(shape_of("|# просто #| a = 1"), [("a", 1)])
        self.assertEqual(shape_of("|#\nмного\nстрок\n#|\na = 1"),
                         [("a", 1)])

    def test_everywhere(self):
        """Комментарий допустим между любыми токенами."""
        text = ("def |#1#| x |#2#| = |#3#| [ |#4#| 1 |#5#| ] |#6#| ; "
                "t |#7#| = |#8#| { |#9#| a = 1 |#10#| } |#11#|")
        expected = [("def", "x", [1]), ("t", {"table": [("a", 1)]})]
        self.assertEqual(shape_of(text), expected)

    def test_adjacent_to_tokens(self):
        """Комментарий вплотную к токенам разделяет их."""
        self.assertEqual(shape_of("a=[1|#x#|2]"), [("a", [1, 2])])

    def test_empty_and_special(self):
        """Пустой комментарий, символы внутри комментария."""
        self.assertEqual(shape_of("|##| a = 1"), [("a", 1)])
        self.assertEqual(shape_of("|# | # |# { [ ^( ) = ; #| a = 1"),
                         [("a", 1)])

    def test_several(self):
        """Несколько комментариев подряд."""
        self.assertEqual(shape_of("|#a#||#b#| |#c#|a = 1|#d#|"), [("a", 1)])

    def test_only_comments(self):
        """Файл из одних комментариев — пустая программа."""
        self.assertEqual(shape_of("|# ничего #|\n|# тут #|\n"), [])

    def test_not_nested(self):
        """Вложенные комментарии не поддерживаются: первый #| закрывает."""
        err = error_of("|# a |# b #| c #| x = 1")
        self.assertEqual((err.line, err.column), (1, 16))

    def test_unclosed(self):
        """Комментарий без закрытия: ошибка с позицией начала."""
        err = error_of("a = 1\n  |# не закрыт\nb = 2")
        self.assertIn("незакрытый комментарий", err.message)
        self.assertEqual((err.line, err.column), (2, 3))

    def test_unclosed_overlap(self):
        """Строка |#| не является закрытым комментарием."""
        self.assertIn("незакрытый", error_of("|#|").message)

    def test_stray_close(self):
        """Закрывающий маркер без открывающего недопустим."""
        error_of("a = 1 #| b = 2")

    def test_other_comment_styles(self):
        """Однострочные комментарии других стилей не поддерживаются."""
        for text in ("a = 1 # c", "a = 1 // c", "a = 1 -- c", "a = 1 ; c"):
            with self.subTest(text=text):
                error_of(text)


class ProgramTest(unittest.TestCase):
    """Верхний уровень документа."""

    def test_empty(self):
        """Пустой файл и пробелы."""
        self.assertEqual(shape_of(""), [])
        self.assertEqual(shape_of("  \n\t\n"), [])

    def test_bare_pairs(self):
        """Пары на верхнем уровне без скобок."""
        self.assertEqual(shape_of("a = 1\nb = [ 2 ]"),
                         [("a", 1), ("b", [2])])

    def test_braced_table(self):
        """Корневой словарь в фигурных скобках."""
        self.assertEqual(shape_of("{ a = 1 b = 2 }"),
                         [{"table": [("a", 1), ("b", 2)]}])

    def test_mixture(self):
        """Объявления, пары и словари в любом порядке."""
        text = "def x = 1; a = ^(x) { b = 2 } def y = 3; c = ^(y)"
        expected = [
            ("def", "x", 1),
            ("a", ("ref", "x")),
            {"table": [("b", 2)]},
            ("def", "y", 3),
            ("c", ("ref", "y")),
        ]
        self.assertEqual(shape_of(text), expected)

    def test_line_endings(self):
        """Переводы строк Windows и табуляция."""
        text = "def x = 1;\r\n{\r\n\ta = ^(x)\r\n}\r\n"
        expected = [("def", "x", 1), {"table": [("a", ("ref", "x"))]}]
        self.assertEqual(shape_of(text), expected)

    def test_stray_tokens(self):
        """Лишние токены на верхнем уровне."""
        for text in ("1", "[ 1 ]", "}", "]", ";", "=", "a", "a =", "= 1"):
            with self.subTest(text=text):
                error_of(text)


class PositionsTest(unittest.TestCase):
    """Позиции в дереве и в сообщениях об ошибках."""

    def test_node_positions(self):
        """Позиции пары, числа и ссылки (строка, столбец с единицы)."""
        program = parse("def x = 1;\na = ^(x)\n  b = 22")
        definition, first, second = program.items
        self.assertEqual(tuple(definition.position), (1, 5))
        self.assertEqual(tuple(first.position), (2, 1))
        self.assertEqual(tuple(first.value.position), (2, 5))
        self.assertEqual(tuple(second.position), (3, 3))
        self.assertEqual(tuple(second.value.position), (3, 7))

    def test_error_positions(self):
        """Позиции ошибок на разных строках."""
        err = error_of("a = 1\nb = [ 2\n  3 ]\nc = ]")
        self.assertEqual((err.line, err.column), (4, 5))
        err = error_of("a = 1\nb")
        self.assertEqual((err.line, err.column), (2, 2))

    def test_end_of_file_message(self):
        """Конец файла внутри конструкции."""
        err = error_of("a = [ 1")
        self.assertIn("конец файла", err.message)
        self.assertIn("']'", err.message)


if __name__ == "__main__":
    unittest.main()
