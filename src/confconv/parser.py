"""Разбор текста на учебном языке с помощью библиотеки lark."""
from lark import Lark, Transformer
from lark.exceptions import UnexpectedCharacters, UnexpectedToken

from confconv.ast_nodes import (
    Array,
    ConstRef,
    Definition,
    Number,
    Pair,
    Position,
    Program,
    Table,
)
from confconv.errors import ConfigError

GRAMMAR = r"""
start: item*
?item: definition | pair | table
definition: DEF NAME "=" value ";"
pair: NAME "=" value
table: "{" pair* "}"
?value: NUMBER -> number
      | array
      | table
      | CONST_REF -> const_ref
array: "[" value* "]"

DEF.2: /def(?![a-z])/
NUMBER: /[1-9][0-9]*/
NAME: /[a-z]+/
CONST_REF: /\^\([a-z]+\)/
COMMENT: /\|#[\s\S]*?#\|/

%import common.WS
%ignore WS
%ignore COMMENT
"""

COMMENT_OPEN = "|#"
COMMENT_CLOSE = "#|"
CONST_REF_BORDER = 2
END_OF_FILE = "$END"
VALUE_STARTERS = frozenset({"NUMBER", "LSQB", "LBRACE", "CONST_REF"})
TERMINAL_TITLES = {
    "DEF": "def",
    "NAME": "имя",
    "NUMBER": "число",
    "CONST_REF": "^(имя)",
    "EQUAL": "'='",
    "SEMICOLON": "';'",
    "LBRACE": "'{'",
    "RBRACE": "'}'",
    "LSQB": "'['",
    "RSQB": "']'",
    END_OF_FILE: "конец файла",
}


def position_of(token):
    """Возвращает Position токена lark."""
    return Position(token.line, token.column)


class AstBuilder(Transformer):
    """Строит синтаксическое дерево прямо во время разбора."""

    def start(self, items):
        """Весь документ."""
        return Program(tuple(items))

    def definition(self, items):
        """Объявление константы: первый элемент — слово def."""
        _, name, value = items
        return Definition(str(name), value, position_of(name))

    def pair(self, items):
        """Пара имя = значение."""
        name, value = items
        return Pair(str(name), value, position_of(name))

    def table(self, pairs):
        """Словарь."""
        return Table(tuple(pairs))

    def array(self, values):
        """Массив."""
        return Array(tuple(values))

    def number(self, items):
        """Число."""
        (token,) = items
        return Number(str(token), position_of(token))

    def const_ref(self, items):
        """Ссылка на константу: из ^(имя) берётся имя."""
        (token,) = items
        name = str(token)[CONST_REF_BORDER:-1]
        return ConstRef(name, position_of(token))


PARSER = Lark(
    GRAMMAR, parser="lalr", lexer="basic", transformer=AstBuilder()
)


def line_column(text, index):
    """Переводит смещение index в номер строки и столбца (с единицы)."""
    line = text.count("\n", 0, index) + 1
    column = index - (text.rfind("\n", 0, index) + 1) + 1
    return line, column


def find_from(text, fragment, start):
    """Возвращает индекс fragment в text начиная с start или None."""
    try:
        return text.index(fragment, start)
    except ValueError:
        return None


def check_comments(text):
    """Бросает ConfigError, если есть комментарий без закрывающего #|."""
    start = 0
    while True:
        opened = find_from(text, COMMENT_OPEN, start)
        if opened is None:
            return
        closed = find_from(text, COMMENT_CLOSE, opened + len(COMMENT_OPEN))
        if closed is None:
            line, column = line_column(text, opened)
            raise ConfigError(
                "незакрытый комментарий: ожидалось '#|'", line, column
            )
        start = closed + len(COMMENT_CLOSE)


def char_message(char):
    """Сообщение о недопустимом символе с подсказкой."""
    if char == "0":
        return "число не может начинаться с нуля (допустимо [1-9][0-9]*)"
    if char == "^":
        return "ссылка на константу записывается как ^(имя)"
    if char.isalpha():
        return (f"недопустимый символ {char!r}: имена состоят "
                "из строчных латинских букв a-z")
    return f"недопустимый символ {char!r}"


def describe_expected(names):
    """Перечисляет ожидаемые элементы по-русски."""
    rest = set(names)
    titles = []
    if VALUE_STARTERS <= rest:
        titles.append("значение")
        rest -= VALUE_STARTERS
    titles.extend(sorted(TERMINAL_TITLES.get(name, name) for name in rest))
    return ", ".join(titles)


def token_error(err, text):
    """Преобразует ошибку lark о неожиданном токене в ConfigError."""
    token = err.token
    if token.type == END_OF_FILE:
        found = "неожиданный конец файла"
        line, column = line_column(text, len(text))
    else:
        found = f"неожиданный элемент '{token.value}'"
        line, column = token.line, token.column
    expected = describe_expected(err.interactive_parser.accepts())
    return ConfigError(f"{found}, ожидалось: {expected}", line, column)


def parse(text):
    """Разбирает text и возвращает Program; при ошибке бросает ConfigError."""
    check_comments(text)
    try:
        return PARSER.parse(text)
    except UnexpectedCharacters as err:
        raise ConfigError(char_message(err.char), err.line,
                          err.column) from err
    except UnexpectedToken as err:
        raise token_error(err, text) from err
