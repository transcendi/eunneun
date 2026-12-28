"""앞말의 타입과 예외(I3, Y3)."""

import copy
import pickle
import subprocess
import sys
from decimal import Decimal
from fractions import Fraction

import pytest

import eunneun
from eunneun import (
    Batchim,
    Eunneun,
    EunneunError,
    Grade,
    JosaNotationError,
    Judgment,
    ReadingError,
    Source,
    TemplateError,
    UnknownWordError,
    WordTypeError,
    attach,
    judge,
    pick,
)


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        (3, "3은"),
        (-1, "-1은"),
        (4, "4는"),
        (0, "0은"),
        (10**12, "1000000000000는"),
        (2.0, "2.0은"),
        (2.5, "2.5는"),
        (Decimal("1.50"), "1.50은"),
        (Decimal("-1234.5"), "-1234.5는"),
        # 확실하게 읽는 꼴이 아니다
        (Fraction(1, 2), "1/2은(는)"),
        (1e16, "1e+16은(는)"),
        (1.5e-07, "1.5e-07은(는)"),
        (Decimal("1E+3"), "1E+3은(는)"),
    ],
    ids=repr,
)
def test_numbers_are_read_as_their_str(
    word: int | float | Decimal | Fraction, expected: str
) -> None:
    assert attach(word, "은/는") == expected
    assert judge(word) == judge(str(word))
    assert attach(word, "에서") == f"{word}에서"
    assert attach(word, "은/는", reading="삼") == f"{word}은"


@pytest.mark.parametrize(
    "word",
    [float("nan"), float("inf"), float("-inf"), 1e16, Decimal("NaN"), Decimal("-Infinity")],
    ids=repr,
)
def test_numbers_without_digits_are_not_read_as_english(
    word: float | Decimal,
) -> None:
    # 문자열 "nan"은 영어 낱말이지만 수 nan은 읽을 것이 없다
    unknown = Judgment(Batchim.UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)
    assert judge(word) == unknown
    assert attach(word, "은/는") == f"{word}은(는)"
    assert pick(word, "으로/로") == "(으)로"
    assert attach(word, "에서") == f"{word}에서"
    assert attach(word, "은/는", reading="무한대") == f"{word}는"
    # 추정을 꺼도, 콜백이 있어도 같다
    asked: list[str] = []
    ko = Eunneun(estimate=False, resolver=asked.append, readings={"nan": "난", "inf": "인프"})
    assert ko.attach(word, "은/는") == f"{word}은(는)"
    assert asked == []


def test_nan_as_a_string_is_an_english_word() -> None:
    assert judge("nan").source is Source.ENGLISH
    assert judge("inf").source is Source.ENGLISH


@pytest.mark.parametrize("word", [None, True, False, b"x", ["책"], ("책",), object, 1j], ids=repr)
def test_wrong_type(word: object) -> None:
    for call in (
        lambda: pick(word, "은/는"),  # type: ignore[arg-type]
        lambda: attach(word, "은/는"),  # type: ignore[arg-type]
        lambda: attach(word, "에서"),  # type: ignore[arg-type]
        lambda: judge(word),  # type: ignore[arg-type]
        lambda: judge(word, reading="책"),  # type: ignore[arg-type]
    ):
        with pytest.raises(WordTypeError):
            call()


def test_str_subclass_keeps_its_text() -> None:
    class Name(str):
        __slots__ = ()

    assert attach(Name("책"), Name("은/는")) == "책은"
    assert type(pick("책", Name("에서"))) is str


@pytest.mark.parametrize(
    ("error", "builtin"),
    [
        (JosaNotationError, ValueError),
        (WordTypeError, TypeError),
        (ReadingError, ValueError),
        (TemplateError, ValueError),
        (UnknownWordError, Exception),
    ],
)
def test_hierarchy(error: type[Exception], builtin: type[Exception]) -> None:
    assert issubclass(error, EunneunError)
    assert issubclass(error, builtin)


def test_errors_survive_pickling() -> None:
    # 다른 프로세스로 넘어가도 입력을 잃지 않는다
    with pytest.raises(JosaNotationError) as notation:
        attach("책", "관/완")
    with pytest.raises(UnknownWordError) as unknown:
        Eunneun(on_unknown="raise").attach("東京", "은/는")
    with pytest.raises(ReadingError) as reading:
        attach("책", "은/는", reading="book")
    for error, attributes in [
        (notation.value, {"josa": "관/완"}),
        (unknown.value, {"word": "東京", "josa": "은/는"}),
        (reading.value, {"word": "책", "reading": "book"}),
    ]:
        for copied in (pickle.loads(pickle.dumps(error)), copy.copy(error), copy.deepcopy(error)):
            assert type(copied) is type(error)
            assert (str(copied), vars(copied)) == (str(error), attributes)


CHECKS = """
from eunneun import *
ko = Eunneun(on_unknown="raise")
for expected, call in [
    (JosaNotationError, lambda: attach("책", "")),
    (JosaNotationError, lambda: attach("책", "야")),
    (JosaNotationError, lambda: attach("책", None)),
    (JosaNotationError, lambda: attach("책", ("은", ""))),
    (WordTypeError, lambda: attach(None, "은/는")),
    (WordTypeError, lambda: judge(True)),
    (ReadingError, lambda: attach("책", "은/는", reading="book")),
    (ReadingError, lambda: Eunneun(readings={"book": "book"})),
    (ReadingError, lambda: Eunneun(resolver=lambda chunk: "book").judge("東京")),
    (UnknownWordError, lambda: ko.attach("東京", "은/는")),
    (ValueError, lambda: Eunneun(on_unknown="x")),
    (ValueError, lambda: Eunneun(both_style="x")),
    (TypeError, lambda: Eunneun(resolver="x")),
]:
    try:
        result = call()
    except expected:
        continue
    raise SystemExit(f"{expected.__name__}가 나지 않았다: {result!r}")
print("ok", __debug__)
"""


@pytest.mark.parametrize("flags", [[], ["-O"], ["-OO"]], ids=str)
def test_same_errors_when_asserts_are_stripped(flags: list[str]) -> None:
    result = subprocess.run(
        [sys.executable, *flags, "-W", "error", "-X", "utf8", "-c", CHECKS],
        capture_output=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["ok", str(not flags)]


def test_source_has_no_assert_statement() -> None:
    import ast
    from pathlib import Path

    for path in Path(eunneun.__file__).parent.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        assert not [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Assert)], path
