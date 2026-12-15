"""Тесты примеров: трансляция совпадает с эталонным TOML."""
import tomllib
import unittest
from pathlib import Path

from confconv.translator import translate

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def read(name):
    """Читает файл из каталога примеров."""
    return (EXAMPLES / name).read_text(encoding="utf-8")


class ExamplesTest(unittest.TestCase):
    """Три примера из разных предметных областей."""

    def test_golden_files(self):
        """Результат совпадает с эталоном, а эталон — корректный TOML."""
        sources = sorted(EXAMPLES.glob("*.conf"))
        self.assertEqual(len(sources), 3)
        for source in sources:
            with self.subTest(example=source.name):
                golden = read(source.stem + ".toml")
                result = translate(source.read_text(encoding="utf-8"))
                self.assertEqual(result, golden)
                tomllib.loads(result)

    def test_server_values(self):
        """Веб-сервер: константы подставлены, вложенность сохранена."""
        data = tomllib.loads(translate(read("server.conf")))
        self.assertEqual(data["http"]["port"], 8080)
        self.assertEqual(data["http"]["address"], [192, 168, 1, 10])
        self.assertEqual(data["pool"]["workers"], data["ratelimit"]["burst"])
        self.assertEqual(data["pool"]["timeouts"]["idle"], 120)
        self.assertEqual([item["weight"] for item in data["upstreams"]],
                         [3, 1])

    def test_game_values(self):
        """Игра: константы-числа и константа-массив."""
        data = tomllib.loads(translate(read("game.conf")))
        self.assertEqual(data["warrior"]["hp"], 100)
        self.assertEqual(data["mage"]["mana"], 50)
        self.assertEqual(data["progression"]["xp"][-1], 2000)
        self.assertEqual(data["items"][1], {"id": 2, "damage": 40})

    def test_robot_values(self):
        """Робот: смешанный верхний уровень, константа внутри константы."""
        data = tomllib.loads(translate(read("robot.conf")))
        self.assertEqual(data["speed"], {"max": 250, "accel": 50})
        self.assertEqual(data["path"]["points"][0], [100, 200, 300])
        self.assertEqual(len(data["path"]["points"]), 3)
        self.assertEqual(data["joints"]["limits"][1], [120, 120])


if __name__ == "__main__":
    unittest.main()
