"""Тесты вычисления констант и построения значений."""
import unittest

from confconv.errors import ConfigError
from confconv.evaluator import MAX_INTEGER, evaluate
from confconv.parser import parse


def run(text):
    """Разбирает и вычисляет текст; возвращает корневой словарь."""
    return evaluate(parse(text))


def error_of(text):
    """Вычисляет текст, который должен быть неверным; возвращает ошибку."""
    try:
        run(text)
    except ConfigError as err:
        return err
    raise AssertionError(f"ошибка не обнаружена в {text!r}")


class ValuesTest(unittest.TestCase):
    """Значения без констант."""

    def test_scalars_and_containers(self):
        """Число, массив, словарь, вложенность."""
        text = "n = 7 l = [ 1 [ 2 3 ] { a = 4 } ] t = { u = { v = 5 } }"
        expected = {
            "n": 7,
            "l": [1, [2, 3], {"a": 4}],
            "t": {"u": {"v": 5}},
        }
        self.assertEqual(run(text), expected)

    def test_empty_containers(self):
        """Пустые массив и словарь, пустая программа."""
        self.assertEqual(run("a = [ ] b = { }"), {"a": [], "b": {}})
        self.assertEqual(run(""), {})

    def test_order_is_kept(self):
        """Порядок ключей совпадает с порядком в тексте."""
        self.assertEqual(list(run("c = 1 a = 2 b = 3")), ["c", "a", "b"])

    def test_number_range(self):
        """Границы диапазона чисел TOML."""
        self.assertEqual(run(f"a = {MAX_INTEGER}"), {"a": MAX_INTEGER})
        for text in (f"a = {MAX_INTEGER + 1}", "a = " + "9" * 5000):
            with self.subTest(length=len(text)):
                err = error_of(text)
                self.assertIn("слишком велико", err.message)
                self.assertEqual((err.line, err.column), (1, 5))


class ConstantsTest(unittest.TestCase):
    """Объявление и вычисление констант."""

    def test_number_constant(self):
        """Константа-число."""
        self.assertEqual(run("def n = 5; a = ^(n)"), {"a": 5})

    def test_array_and_table_constants(self):
        """Константы-массив и -словарь подставляются целиком."""
        text = "def l = [ 1 2 ]; def t = { x = 3 }; a = ^(l) b = ^(t)"
        self.assertEqual(run(text), {"a": [1, 2], "b": {"x": 3}})

    def test_reference_in_containers(self):
        """Ссылки внутри массивов, словарей и вложенных структур."""
        text = ("def n = 2; a = [ ^(n) [ ^(n) ] ] "
                "b = { c = ^(n) d = { e = [ ^(n) ] } }")
        expected = {
            "a": [2, [2]],
            "b": {"c": 2, "d": {"e": [2]}},
        }
        self.assertEqual(run(text), expected)

    def test_constant_from_constant(self):
        """Константа может использовать ранее объявленные."""
        text = ("def a = 1; def b = [ ^(a) ^(a) ]; "
                "def c = { k = ^(b) }; r = ^(c)")
        self.assertEqual(run(text), {"r": {"k": [1, 1]}})

    def test_used_many_times(self):
        """Одна константа в нескольких местах."""
        text = "def n = 9; a = ^(n) b = ^(n) c = [ ^(n) ^(n) ]"
        self.assertEqual(run(text), {"a": 9, "b": 9, "c": [9, 9]})

    def test_separate_namespaces(self):
        """Имена констант и ключей не конфликтуют."""
        self.assertEqual(run("def a = 1; a = 2"), {"a": 2})
        self.assertEqual(run("a = 2 def a = 1; b = ^(a)"), {"a": 2, "b": 1})

    def test_declaration_between_pairs(self):
        """Объявления могут стоять между парами."""
        text = "a = 1 def x = 5; b = ^(x) def y = 6; c = ^(y)"
        self.assertEqual(run(text), {"a": 1, "b": 5, "c": 6})

    def test_undefined(self):
        """Ссылка на необъявленную и на объявленную позже константу."""
        err = error_of("a = ^(x)")
        self.assertIn("'x' не объявлена", err.message)
        self.assertEqual((err.line, err.column), (1, 5))
        self.assertIn("не объявлена", error_of("a = ^(x) def x = 1;").message)

    def test_undefined_in_nested_places(self):
        """Необъявленная константа в глубине структур."""
        for text in ("a = [ [ ^(q) ] ]", "a = { b = { c = ^(q) } }",
                     "def z = [ ^(q) ];"):
            with self.subTest(text=text):
                self.assertIn("'q'", error_of(text).message)

    def test_self_reference(self):
        """Константа не может ссылаться на саму себя."""
        self.assertIn("'a'", error_of("def a = ^(a);").message)

    def test_redefinition(self):
        """Повторное объявление константы."""
        err = error_of("def a = 1;\ndef a = 2;")
        self.assertIn("уже объявлена", err.message)
        self.assertEqual((err.line, err.column), (2, 5))


class KeysTest(unittest.TestCase):
    """Дубликаты ключей и объединение верхнего уровня."""

    def test_duplicate_in_table(self):
        """Дубликат внутри словаря."""
        err = error_of("a = { b = 1 b = 2 }")
        self.assertIn("'b' уже определён в этом словаре", err.message)
        self.assertEqual((err.line, err.column), (1, 13))

    def test_duplicate_at_root(self):
        """Дубликат на верхнем уровне."""
        err = error_of("a = 1\na = 2")
        self.assertIn("на верхнем уровне", err.message)
        self.assertEqual((err.line, err.column), (2, 1))

    def test_same_key_in_different_tables(self):
        """Один ключ в разных словарях допустим."""
        text = "a = { k = 1 } b = { k = 2 } c = [ { k = 3 } { k = 4 } ]"
        self.assertEqual(run(text)["c"], [{"k": 3}, {"k": 4}])

    def test_root_merge(self):
        """Пары и словари верхнего уровня объединяются."""
        text = "a = 1 { b = 2 } c = 3 { d = 4 e = 5 }"
        self.assertEqual(run(text), {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5})

    def test_duplicate_across_root_tables(self):
        """Дубликат между двумя словарями верхнего уровня."""
        err = error_of("{ a = 1 } { a = 2 }")
        self.assertIn("на верхнем уровне", err.message)

    def test_duplicate_from_constant_value(self):
        """Ключ из словаря-константы не конфликтует с ключами снаружи."""
        text = "def t = { a = 1 }; a = ^(t) b = ^(t)"
        self.assertEqual(run(text), {"a": {"a": 1}, "b": {"a": 1}})


if __name__ == "__main__":
    unittest.main()
