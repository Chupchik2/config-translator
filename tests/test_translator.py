"""Сквозные тесты трансляции, в том числе на случайных программах."""
import random
import string
import tomllib
import unittest

from confconv.errors import ConfigError
from confconv.evaluator import MAX_INTEGER
from confconv.translator import translate

SEPARATORS = (" ", "  ", "\n", "\t", "\r\n", " |# комментарий #| ", "|##|")
RANDOM_RUNS = 300
MAX_DEPTH = 4
MAX_ITEMS = 4
NAME_LENGTH = 4
PAIRS = 3000


def name_for(index):
    """Уникальное имя из строчных букв для номера index (система по 26)."""
    letters = []
    index += 1
    while index:
        index, rest = divmod(index - 1, len(string.ascii_lowercase))
        letters.append(string.ascii_lowercase[rest])
    return "".join(reversed(letters))


def random_name(rng):
    """Случайное допустимое имя (не зарезервированное слово def)."""
    while True:
        length = rng.randint(1, NAME_LENGTH)
        name = "".join(rng.choice(string.ascii_lowercase)
                       for _ in range(length))
        if name != "def":
            return name


def random_value(rng, depth):
    """Случайное значение: число, массив или словарь."""
    kind = rng.choice(("int", "list", "dict")) if depth else "int"
    if kind == "int":
        return rng.choice((1, 9, 10, rng.randint(1, 10 ** 6), MAX_INTEGER))
    if kind == "list":
        count = rng.randint(0, MAX_ITEMS)
        return [random_value(rng, depth - 1) for _ in range(count)]
    return random_table(rng, depth - 1)


def random_table(rng, depth):
    """Случайный словарь с уникальными ключами."""
    result = {}
    for _ in range(rng.randint(0, MAX_ITEMS)):
        result[random_name(rng)] = random_value(rng, depth)
    return result


def render(value, rng):
    """Записывает значение на учебном языке со случайными разделителями."""
    sep = rng.choice(SEPARATORS)
    if isinstance(value, dict):
        return "{" + sep + render_pairs(value, rng) + sep + "}"
    if isinstance(value, list):
        items = sep.join(render(item, rng) for item in value)
        return "[" + sep + items + sep + "]"
    return str(value)


def render_pairs(table, rng):
    """Записывает пары имя = значение через случайные разделители."""
    sep = rng.choice(SEPARATORS)
    return sep.join(f"{key} = {render(item, rng)}"
                    for key, item in table.items())


class EndToEndTest(unittest.TestCase):
    """Трансляция целых документов."""

    def test_all_constructs(self):
        """Документ со всеми конструкциями языка."""
        text = (
            "|# описание\n   сервера #|\n"
            "def port = 8080;\n"
            "def ip = [ 192 168 1 10 ];\n"
            "def limits = { cpu = 4 ram = 16 };\n"
            "{\n"
            "  port = ^(port)\n"
            "  address = ^(ip)\n"
            "  workers = { count = 8 limits = ^(limits) }\n"
            "  weights = [ 1 [ 2 3 ] { w = 4 } ]\n"
            "}\n"
        )
        expected = {
            "port": 8080,
            "address": [192, 168, 1, 10],
            "workers": {"count": 8, "limits": {"cpu": 4, "ram": 16}},
            "weights": [1, [2, 3], {"w": 4}],
        }
        self.assertEqual(tomllib.loads(translate(text)), expected)

    def test_exact_output(self):
        """Точный текст результата."""
        text = "a = 1 b = [ 2 3 ] c = { d = 4 e = { f = 5 } }"
        expected = ("a = 1\nb = [2, 3]\n\n[c]\nd = 4\n\n[c.e]\nf = 5\n")
        self.assertEqual(translate(text), expected)

    def test_empty_document(self):
        """Пустой документ и документ из комментариев."""
        self.assertEqual(translate(""), "")
        self.assertEqual(translate("|# только комментарий #|"), "")

    def test_errors_are_config_errors(self):
        """Все виды ошибок — ConfigError с позицией."""
        for text in ("a = ", "a = 0", "a = ^(x)", "a = 1 a = 2",
                     "|# open", "def x = 1; def x = 2;"):
            with self.subTest(text=text):
                with self.assertRaises(ConfigError) as caught:
                    translate(text)
                self.assertIsNotNone(caught.exception.line)

    def test_deep_nesting_inside_limit(self):
        """Умеренная вложенность работает."""
        depth = 100
        text = "a = " + "[ " * depth + "1" + " ]" * depth
        value = tomllib.loads(translate(text))["a"]
        for _ in range(depth - 1):
            value = value[0]
        self.assertEqual(value, [1])

    def test_deep_nesting_beyond_limit(self):
        """Чрезмерная вложенность — понятная ошибка, а не падение."""
        depth = 100000
        text = "a = " + "[ " * depth + "1" + " ]" * depth
        with self.assertRaises(ConfigError) as caught:
            translate(text)
        self.assertIn("вложенность", caught.exception.message)

    def test_many_items(self):
        """Много пар с уникальными именами и длинный массив."""
        pairs = " ".join(f"x{name_for(index)} = 1"
                         for index in range(PAIRS))
        self.assertEqual(len(tomllib.loads(translate(pairs))), PAIRS)
        big = "a = [ " + " ".join("7" for _ in range(PAIRS)) + " ]"
        self.assertEqual(len(tomllib.loads(translate(big))["a"]), PAIRS)


class RandomTest(unittest.TestCase):
    """Случайные программы: результат читается tomllib и равен исходному."""

    def test_random_documents(self):
        """Случайные вложенные структуры в разных формах записи."""
        rng = random.Random(2026)
        for run in range(RANDOM_RUNS):
            table = random_table(rng, MAX_DEPTH)
            body = render_pairs(table, rng)
            braced = rng.choice((True, False))
            text = "{ " + body + " }" if braced else body
            with self.subTest(run=run, text=text):
                self.assertEqual(tomllib.loads(translate(text)), table)

    def test_random_constants(self):
        """Любое значение, вынесенное в константу, подставляется без потерь."""
        rng = random.Random(7)
        for run in range(RANDOM_RUNS):
            value = random_value(rng, MAX_DEPTH)
            text = f"def c = {render(value, rng)}; r = ^(c) s = [ ^(c) ]"
            with self.subTest(run=run, text=text):
                result = tomllib.loads(translate(text))
                self.assertEqual(result, {"r": value, "s": [value]})


if __name__ == "__main__":
    unittest.main()
