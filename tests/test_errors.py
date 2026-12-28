"""앞말의 타입과 예외(I3, Y3)."""

import copy
import pickle
import subprocess
import sys
from collections import UserString
from collections.abc import Callable
from decimal import Decimal
from fractions import Fraction
from typing import Any, cast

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
from eunneun._skipping import LOOKBACK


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


# ── 메시지 ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("word", "message"),
    [
        (None, "앞말은 문자열이나 수여야 한다: None"),
        (True, "앞말은 문자열이나 수여야 한다: bool(True)"),
        (b"abc", "앞말은 문자열이나 수여야 한다: bytes 타입. decode()로 문자열로 바꿔 넘긴다"),
        (
            UserString("책"),
            "앞말은 문자열이나 수여야 한다: UserString 타입. "
            "지연 번역 문자열처럼 글을 나타내는 객체면 str()로 바꿔 넘긴다",
        ),
    ],
    ids=repr,
)
def test_message_of_a_wrong_type(word: Any, message: str) -> None:
    for call in (lambda: attach(word, "은/는"), lambda: pick(word, "에서"), lambda: judge(word)):
        with pytest.raises(WordTypeError) as caught:
            call()
        assert str(caught.value) == message


def test_message_of_a_wrong_type_has_no_value() -> None:
    class User:
        def __repr__(self) -> str:
            return "User(token='tok-999')"

    for word in (User(), [User()], {"token": "tok-999"}, b"tok-999"):
        with pytest.raises(WordTypeError) as caught:
            attach(word, "은/는")  # type: ignore[arg-type]
        assert "tok-999" not in str(caught.value) + repr(caught.value)


class Secret:
    """`repr`을 부르면 실패하는 객체."""

    def __repr__(self) -> str:
        raise AssertionError("메시지에 넣으려고 repr을 불렀다")


MISPLACED: list[tuple[Callable[[Any], object], type[Exception], str]] = [
    # 앞말과 조사의 순서를 바꿔 넘겼다
    (lambda value: attach("은/는", value), JosaNotationError, "Secret 타입"),
    (lambda value: attach("책", (value, "는")), JosaNotationError, "(Secret 타입, '는')"),
    (
        lambda value: attach("책", cast(Any, (value, value, value))),
        JosaNotationError,
        "값이 3개인 tuple 타입",
    ),
    (lambda value: attach("책", cast(Any, [value])), JosaNotationError, "list 타입"),
    (lambda value: attach("책", ("a", "b")), JosaNotationError, "('a', 'b')"),
    (lambda value: attach("책", "은/는", reading=value), ReadingError, "Secret 타입"),
    (lambda value: Eunneun(resolver=lambda _: value).judge("東"), ReadingError, "Secret 타입"),
    (lambda value: Eunneun(readings={"a": value}), ReadingError, "Secret 타입"),
    (lambda value: Eunneun(readings={value: "가"}), ReadingError, "Secret 타입"),
    (lambda value: Eunneun(readings=value), TypeError, "Secret 타입"),
    (lambda value: Eunneun(resolver=value), TypeError, "Secret 타입"),
    (lambda value: Eunneun(on_unknown=value), ValueError, "Secret 타입"),
    (lambda value: Eunneun(both_style=value), ValueError, "Secret 타입"),
    (
        lambda value: Eunneun(on_unknown=lambda w, f, j: value).pick("東", "은"),
        TypeError,
        "Secret 타입",
    ),
]


def test_message_shows_only_the_type_of_a_misplaced_object() -> None:
    value = Secret()
    for call, error, shown in MISPLACED:
        with pytest.raises(error) as caught:
            call(value)
        assert f": {shown}" in str(caught.value)
    # 원문은 전처럼 예외의 속성에 있다
    with pytest.raises(JosaNotationError) as notation:
        attach("은/는", cast(Any, value))
    assert notation.value.josa is value


def test_message_of_an_unknown_word_tells_how_to_give_the_reading() -> None:
    ko = Eunneun(on_unknown="raise")
    calls: list[Callable[[], str]] = [
        lambda: ko.attach("東京", "은/는"),
        lambda: ko.pick("東京", "은/는"),
        lambda: ko.format("{:은/는}", "東京"),
    ]
    for call in calls:
        with pytest.raises(UnknownWordError) as caught:
            call()
        assert str(caught.value) == (
            "앞말의 끝소리를 알 수 없다: '東京' + '은/는'. 발음을 알면 pick과 attach의 reading이나 "
            "Eunneun의 readings, resolver로 알려 준다"
        )


HUGE = 1_000_000
LONG = "漢" * HUGE
RAISING = Eunneun(on_unknown="raise")


@pytest.mark.parametrize(
    ("call", "attributes"),
    [
        (lambda: RAISING.attach(LONG, "은/는"), {"word": LONG, "josa": "은/는"}),
        (lambda: RAISING.pick(LONG, "은/는"), {"word": LONG, "josa": "은/는"}),
        (lambda: RAISING.format("{:은}", LONG), {"word": LONG, "josa": "은"}),
        (lambda: RAISING.format("{}{~:은}", LONG), {"word": LONG[-LOOKBACK:], "josa": "은"}),
        (lambda: attach(b"x" * HUGE, "은/는"), {}),  # type: ignore[arg-type]
        (lambda: attach(["x"] * HUGE, "은/는"), {}),  # type: ignore[arg-type]
        (lambda: attach("책", "은/는", reading=LONG), {"word": "책", "reading": LONG}),
        (lambda: attach(LONG, "은/는", reading="x"), {"word": LONG, "reading": "x"}),
        (
            lambda: attach("책", "은/는", reading=b"x" * HUGE),  # type: ignore[arg-type]
            {"word": "책", "reading": b"x" * HUGE},
        ),
        (lambda: Eunneun(readings={"a": LONG}), {"word": "a", "reading": LONG}),
        (lambda: Eunneun(readings={LONG: "x"}), {"word": LONG, "reading": "x"}),
        (lambda: Eunneun(readings={LONG + " ": "가"}), {"word": LONG + " ", "reading": None}),
        (lambda: Eunneun(readings={LONG + "!": "가"}), {"word": LONG + "!", "reading": None}),
        (
            lambda: Eunneun(resolver=lambda chunk: LONG).attach("東", "은/는"),
            {"word": "東", "reading": LONG},
        ),
        (lambda: attach("책", LONG), {"josa": LONG}),
        (lambda: attach("책", ["x"] * HUGE), {"josa": ["x"] * HUGE}),  # type: ignore[arg-type]
        (
            lambda: attach("책", (LONG, 3)),  # type: ignore[arg-type]
            {"josa": (LONG, 3)},
        ),
        (lambda: eunneun.format("{~:" + LONG + "}"), {}),
        (lambda: eunneun.format("{" + LONG + ":은}", **{LONG: None}), {}),
        (lambda: eunneun.format("{0:{" + LONG + ":은}}", 1), {}),
        (lambda: eunneun.format("{0:" + LONG + "은,}", "책"), {}),
        (lambda: eunneun.format("{~" + "은" * HUGE + "}"), {}),
        (lambda: Eunneun(attribute_access=False).format("{x." + LONG + "}", x=1), {}),
    ],
)
def test_long_input_is_shortened_only_in_the_message(
    call: Callable[[], object], attributes: dict[str, object]
) -> None:
    with pytest.raises(EunneunError) as caught:
        call()
    assert len(str(caught.value)) < 600
    # 값을 비교하는 메시지가 100만 자가 되지 않도록 결과만 본다
    same = vars(caught.value) == attributes
    assert same


def test_shortened_value_keeps_both_ends() -> None:
    # 200자까지는 그대로 싣는다
    for size, shown in ((200, "'" + "漢" * 199 + "字'"), (201, f"'{'漢' * 99}...{'漢' * 98}字'")):
        with pytest.raises(UnknownWordError) as caught:
            RAISING.attach("漢" * (size - 1) + "字", "은/는")
        assert f": {shown} + '은/는'." in str(caught.value)


def test_end_of_a_very_long_word_is_kept() -> None:
    # 조사는 앞말의 끝이 정하므로 끝 100자가 보여야 한다. repr의 따옴표가 한 자를 차지한다
    start, end = "處" * 99, "京" * 99
    word = start + "漢" * 1000 + end
    with pytest.raises(UnknownWordError) as caught:
        RAISING.attach(word, "은/는")
    assert f": '{start}...{end}' + '은/는'." in str(caught.value)


def test_long_option_value_is_shortened() -> None:
    options: list[dict[str, Any]] = [
        {"on_unknown": LONG},
        {"both_style": LONG},
        {"resolver": LONG},
    ]
    for option in options:
        with pytest.raises((TypeError, ValueError), match=next(iter(option))) as caught:
            Eunneun(**option)
        assert len(str(caught.value)) < 500
    with pytest.raises(TypeError, match="on_unknown") as caught:
        Eunneun(on_unknown=lambda word, forms, judgment: [LONG]).pick("東", "은/는")  # type: ignore[arg-type, return-value]
    assert len(str(caught.value)) < 500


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
    (TypeError, lambda: Eunneun(readings=[("x", "엑스")])),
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
