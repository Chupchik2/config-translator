"""Тесты командной строки: вывод, коды возврата, сообщения об ошибках."""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from confconv.cli import EXIT_ERROR, EXIT_OK, main

SRC = Path(__file__).resolve().parent.parent / "src"


class CliTest(unittest.TestCase):
    """Запуск main с временными файлами."""

    def run_cli(self, content, raw=False):
        """Записывает content в файл, запускает main, возвращает результат."""
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.conf"
            if raw:
                path.write_bytes(content)
            else:
                path.write_text(content, encoding="utf-8")
            with contextlib.redirect_stdout(out):
                with contextlib.redirect_stderr(err):
                    code = main(["--input", str(path)])
        return code, out.getvalue(), err.getvalue()

    def test_success(self):
        """Результат попадает в стандартный вывод, код 0."""
        code, out, err = self.run_cli("def n = 3; a = ^(n) b = [ 1 2 ]")
        self.assertEqual((code, out, err), (EXIT_OK, "a = 3\nb = [1, 2]\n", ""))

    def test_short_option(self):
        """Короткий ключ -i."""
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.conf"
            path.write_text("a = 1", encoding="utf-8")
            with contextlib.redirect_stdout(out):
                code = main(["-i", str(path)])
        self.assertEqual((code, out.getvalue()), (EXIT_OK, "a = 1\n"))

    def test_bom_and_crlf(self):
        """Файл с BOM и переводами строк Windows."""
        data = "\ufeffa = 1\r\nb = 2\r\n".encode("utf-8")
        code, out, _ = self.run_cli(data, raw=True)
        self.assertEqual((code, out), (EXIT_OK, "a = 1\nb = 2\n"))

    def test_syntax_error(self):
        """Синтаксическая ошибка: сообщение с позицией и указателем."""
        code, out, err = self.run_cli("a = 1\nb = [ 2 }\n")
        self.assertEqual((code, out), (EXIT_ERROR, ""))
        self.assertIn("Ошибка (строка 2, столбец 9)", err)
        self.assertIn("b = [ 2 }", err)
        self.assertIn("^", err)

    def test_semantic_error(self):
        """Семантическая ошибка: ничего не печатается в stdout."""
        code, out, err = self.run_cli("a = ^(nope)")
        self.assertEqual((code, out), (EXIT_ERROR, ""))
        self.assertIn("'nope' не объявлена", err)

    def test_no_partial_output(self):
        """При ошибке в конце файла вывод не печатается вовсе."""
        code, out, _ = self.run_cli("a = 1\nb = 2\nc = ")
        self.assertEqual((code, out), (EXIT_ERROR, ""))

    def test_missing_file(self):
        """Несуществующий файл."""
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = main(["--input", "/no/such/file.conf"])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("не удалось прочитать", err.getvalue())

    def test_directory(self):
        """Вместо файла указан каталог."""
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stderr(err):
                code = main(["--input", tmp])
        self.assertEqual(code, EXIT_ERROR)

    def test_invalid_utf8(self):
        """Файл не в UTF-8."""
        code, out, err = self.run_cli(b"a = \xff\xfe", raw=True)
        self.assertEqual((code, out), (EXIT_ERROR, ""))
        self.assertIn("не удалось прочитать", err)

    def test_missing_argument(self):
        """Без --input argparse завершает работу с кодом 2."""
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as caught:
                main([])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--input", err.getvalue())


class SubprocessTest(unittest.TestCase):
    """Запуск как python -m confconv в отдельном процессе."""

    def run_module(self, content):
        """Запускает модуль на файле с content; возвращает процесс."""
        env = dict(os.environ, PYTHONPATH=str(SRC), PYTHONIOENCODING="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.conf"
            path.write_text(content, encoding="utf-8")
            return subprocess.run(
                [sys.executable, "-m", "confconv", "--input", str(path)],
                capture_output=True, text=True, encoding="utf-8", env=env,
                check=False,
            )

    def test_success(self):
        """Успешный запуск."""
        done = self.run_module("a = { b = [ 1 2 ] }")
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stdout, "[a]\nb = [1, 2]\n")

    def test_failure(self):
        """Ошибка: код 1, сообщение в stderr, пустой stdout."""
        done = self.run_module("a = 0")
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stdout, "")
        self.assertIn("Ошибка (строка 1, столбец 5)", done.stderr)


if __name__ == "__main__":
    unittest.main()
