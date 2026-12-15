"""Тесты записи в TOML; результат проверяется стандартным tomllib."""
import tomllib
import unittest

from confconv.toml_writer import dumps, inline_value


def roundtrip(value):
    """Записывает value в TOML и читает обратно tomllib."""
    return tomllib.loads(dumps(value))


class InlineTest(unittest.TestCase):
    """Однострочная запись значений."""

    def test_forms(self):
        """Числа, массивы, словари и их сочетания."""
        self.assertEqual(inline_value(5), "5")
        self.assertEqual(inline_value([]), "[]")
        self.assertEqual(inline_value([1, 2]), "[1, 2]")
        self.assertEqual(inline_value({}), "{}")
        self.assertEqual(inline_value({"a": 1, "b": [2]}),
                         "{ a = 1, b = [2] }")
        self.assertEqual(inline_value([[1], {"a": {}}]), "[[1], { a = {} }]")


class DumpsTest(unittest.TestCase):
    """Структура документа."""

    def test_empty(self):
        """Пустой словарь даёт пустой вывод."""
        self.assertEqual(dumps({}), "")

    def test_flat(self):
        """Плоские значения."""
        self.assertEqual(dumps({"a": 1, "b": [2, 3]}), "a = 1\nb = [2, 3]\n")

    def test_tables(self):
        """Таблицы выводятся после значений, через пустую строку."""
        value = {"t": {"x": 1}, "a": 2, "u": {"y": 3}}
        expected = "a = 2\n\n[t]\nx = 1\n\n[u]\ny = 3\n"
        self.assertEqual(dumps(value), expected)
        self.assertEqual(roundtrip(value), value)

    def test_nested_tables(self):
        """Вложенные таблицы, в том числе без собственных значений."""
        value = {"a": {"b": {"c": 1}}, "d": {"e": 2, "f": {"g": 3}}}
        text = dumps(value)
        self.assertIn("[a.b]", text)
        self.assertNotIn("\n[a]\n", text)
        self.assertIn("[d]", text)
        self.assertIn("[d.f]", text)
        self.assertEqual(roundtrip(value), value)

    def test_empty_tables(self):
        """Пустые таблицы сохраняются."""
        value = {"a": {}, "b": {"c": {}}, "d": []}
        self.assertEqual(roundtrip(value), value)

    def test_tables_in_arrays(self):
        """Словари внутри смешанных массивов — встроенные таблицы."""
        value = {"a": [1, {"x": 1}], "b": [[1], [], [{}]], "c": [[{"d": 1}]]}
        self.assertEqual(roundtrip(value), value)
        self.assertIn("a = [1, { x = 1 }]", dumps(value))

    def test_array_of_tables(self):
        """Массив из одних словарей — массив таблиц [[имя]]."""
        value = {"a": [{"x": 1}, {"x": 2, "y": [3]}]}
        self.assertEqual(dumps(value),
                         "[[a]]\nx = 1\n\n[[a]]\nx = 2\ny = [3]\n")
        self.assertEqual(roundtrip(value), value)

    def test_array_of_tables_nested(self):
        """Таблицы и массивы таблиц внутри элементов массива таблиц."""
        value = {
            "p": 1,
            "a": [
                {"k": 1, "sub": {"s": 2}, "deep": [{"d": 3}, {}]},
                {},
                {"sub": {}, "list": [{"x": [{"y": 4}]}]},
            ],
        }
        text = dumps(value)
        self.assertIn("[[a]]", text)
        self.assertIn("[a.sub]", text)
        self.assertIn("[[a.deep]]", text)
        self.assertIn("[[a.list]]", text)
        self.assertEqual(roundtrip(value), value)

    def test_array_of_tables_inside_table(self):
        """Массив таблиц внутри обычной таблицы без собственных значений."""
        value = {"t": {"items": [{"n": 1}, {"n": 2}]}, "u": {"v": {"w": 1}}}
        text = dumps(value)
        self.assertNotIn("\n[t]\n", "\n" + text)
        self.assertIn("[[t.items]]", text)
        self.assertEqual(roundtrip(value), value)

    def test_empty_list_stays_value(self):
        """Пустой список — обычное значение, а не массив таблиц."""
        self.assertEqual(dumps({"a": []}), "a = []\n")

    def test_big_numbers(self):
        """Границы 64-битных целых."""
        value = {"a": 2 ** 63 - 1, "b": [1, 10 ** 18]}
        self.assertEqual(roundtrip(value), value)

    def test_key_order_inside_table(self):
        """Порядок значений внутри таблицы сохраняется."""
        text = dumps({"c": 1, "a": 2, "b": 3})
        self.assertEqual(text, "c = 1\na = 2\nb = 3\n")

    def test_ends_with_newline(self):
        """Вывод заканчивается переводом строки."""
        self.assertTrue(dumps({"a": 1}).endswith("\n"))
        self.assertFalse(dumps({"a": {"b": 1}}).endswith("\n\n"))


if __name__ == "__main__":
    unittest.main()
