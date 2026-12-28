"""문장 포맷(S1 ~ S5, J5, I3, U4)."""

import subprocess
import sys
import unicodedata
from collections import UserString
from datetime import datetime, time
from decimal import Decimal
from enum import Enum, IntEnum
from fractions import Fraction
from typing import Any

import pytest

import eunneun
from eunneun import (
    Batchim,
    Eunneun,
    Grade,
    JosaForms,
    JosaNotationError,
    Judgment,
    Source,
    TemplateError,
    UnknownWordError,
    WordTypeError,
    attach,
)
from eunneun._skipping import LOOKBACK

ko = Eunneun()


def field(josa: str, name: str = "", spec: str = "") -> str:
    """조사를 적은 필드 하나."""
    return "{" + name + ":" + (f"{spec}:" if spec else "") + josa + "}"


class User:
    def __init__(self, name: object) -> None:
        self.name = name


class Clock:
    """한글이 든 시각 스펙을 받는 값. Windows의 `strftime`은 로캘에 따라 한글에서 오류를 낸다."""

    def __format__(self, spec: str) -> str:
        return spec.replace("%H", "10").replace("%M", "30")


# ── 문법 ────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("template", "args", "kwargs", "expected"),
    [
        # 값 + 조사
        ("{name:은} {item:을} 샀다", (), {"name": "철수", "item": "책"}, "철수는 책을 샀다"),
        ("{:은} {:을} 샀습니다", ("영희", "사과"), {}, "영희는 사과를 샀습니다"),
        ("{1:은} {0:을}", ("사과", "책"), {}, "책은 사과를"),
        # 조사 표기는 pick, attach와 같다
        ("{0:은/는} {0:는/은} {0:은(는)} {0:(은)는}", ("책",), {}, "책은 책은 책은 책은"),
        ("{0:으로} {0:(으)로} {0:이라고} {0:(이)라고}", ("물",), {}, "물로 물로 물이라고 물이라고"),
        ("{0:에서} {0:이에요/예요}", ("사과",), {}, "사과에서 사과예요"),
        # 표준 포맷 스펙 + 조사
        ("{price:,:을} 냈다", (), {"price": 12000}, "12,000을 냈다"),
        ("{:.1f:이}", (2.04,), {}, "2.0이"),
        ("{t:%Y:은}", (), {"t": datetime(2024, 5, 1)}, "2024는"),
        ("{t:%H시 %M분:이} {t:%H:%M분:은}", (), {"t": Clock()}, "10시 30분이 10:30분은"),
        ("[{:>4:은}] [{:가<3:을}]", ("책", "물"), {}, "[   책은] [물가가를]"),
        # 값 없이 조사 자리만
        ("<b>{}</b>{~:은} {}님{~:이}", ("사과", "책"), {}, "<b>사과</b>는 책님이"),
        ("새 공지 <{}|{}>{~:이}", ("https://a.example", "책"), {}, "새 공지 <https://a.example|책>이"),
        ("사과{~:은}", (), {}, "사과는"),
        # 조사 없음
        ("{} {n:,} {t:%H:%M}", ("책",), {"n": 1000, "t": time(9, 5)}, "책 1,000 09:05"),
        ("본문뿐이다", (), {}, "본문뿐이다"),
        ("", (), {}, ""),
        # 변환, 속성·인덱스 접근, 자동 번호, 이스케이프
        ("{!r:은} {!s:을} {!a:이}", ("책", 3, "x"), {}, "'책'은 3을 'x'가"),
        ("{0.name:은} {user.name:을}", (User("철수"),), {"user": User("책")}, "철수는 책을"),
        ("{a[0]:을} {a[1]:을} {d[k]:이}", (), {"a": ["책", 2], "d": {"k": "물"}}, "책을 2를 물이"),
        ("{.name:은} {[1]:을}", (User("철수"), ["", "책"]), {}, "철수는 책을"),
        ("{{{:은}}} {{name:은}}", ("책",), {}, "{책은} {name:은}"),
        # 중첩 필드
        ("{:>{}:은}|{:을}", ("책", 3, "물"), {}, "  책은|물을"),
        ("{x:{fill}>{width}:은}", (), {"x": "책", "fill": "*", "width": 3}, "**책은"),
        # 인자 이름이 메서드의 매개변수와 겹쳐도 된다
        ("{self:은} {template:은}", (), {"self": "책", "template": "사과"}, "책은 사과는"),
    ],
)  # fmt: skip
def test_grammar(
    template: str, args: tuple[object, ...], kwargs: dict[str, object], expected: str
) -> None:
    assert ko.format(template, *args, **kwargs) == expected
    assert eunneun.format(template, *args, **kwargs) == expected


def test_notation_in_nfd() -> None:
    for notation in ("은", "은/는", "(은)는", "은(는)"):
        spec = unicodedata.normalize("NFD", notation)
        assert spec != notation
        assert ko.format(field(spec) + " " + field(spec, spec=">3"), "책", "사과") == "책은  사과는"


# ── 스펙이 조사인가 ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "notation", ["야", "마", "가격", "은/", "은/는/을", "(은", "은()", "관/완"]
)
def test_spec_that_looks_like_josa_but_is_not(notation: str) -> None:
    for template in (f"{{:{notation}}}", f"{{:>5:{notation}}}", f"{{~:{notation}}}"):
        with pytest.raises(JosaNotationError) as caught:
            ko.format(template, "책")
        assert caught.value.josa == notation


@pytest.mark.parametrize(
    "spec",
    # 한글 음절이 없다
    ["ㄱ", "/", "()", "/)", ":", ",:", "漢"],
)
def test_any_other_spec_is_a_standard_spec(spec: str) -> None:
    for value in ("책", 3, datetime(2024, 5, 1)):
        assert outcome(ko.format, f"{{:{spec}}}", value) == outcome(
            str.format, f"{{:{spec}}}", value
        )


@pytest.mark.parametrize(
    "spec",
    # 한글 음절과 '/', '(', ')' 밖의 글자가 있다
    [
        "가>5",
        " 은",
        "은 ",
        "은,",
        "은는3",
        "이 아니라",
        "은:",
        ",은",
        ">10을",
        unicodedata.normalize("NFD", ",은"),
    ],
)
def test_other_spec_with_hangul_is_a_standard_spec_with_a_hint(spec: str) -> None:
    template = f"{{0:{spec}}}"
    for value in ("책", 3, Clock()):
        try:
            expected = str.format(template, value)
        except ValueError as error:
            with pytest.raises(TemplateError) as caught:
                ko.format(template, value)
            message = str(caught.value)
            assert repr(template) in message
            assert f"({error})" in message
            assert "마지막 콜론 뒤에 공백 없이 적는다('{name:은}', '{price:,:은}')" in message
            assert type(caught.value.__cause__) is ValueError
        else:
            assert ko.format(template, value) == expected


def test_message_of_a_misplaced_josa() -> None:
    with pytest.raises(TemplateError) as caught:
        ko.format("{price:,은} 냈다", price=3)
    assert str(caught.value) == (
        "포맷 스펙으로 값을 포맷할 수 없다: '{price:,은}' (Cannot specify ',' with '\\xc740'.). "
        "조사를 적은 것이면 마지막 콜론 뒤에 공백 없이 적는다('{name:은}', '{price:,:은}'). "
        "그 밖의 한글은 필드 밖 본문에 적는다"
    )
    # 안내한 대로 적으면 된다
    assert ko.format("{price:,:은} 냈다", price=3) == "3은 냈다"


def test_standard_spec_before_a_josa_gets_the_same_hint() -> None:
    for template in ("{price:,원:을}", "{price!s:,원:을}", "{price: 원:을}"):
        with pytest.raises(TemplateError) as caught:
            ko.format(template, price=3)
        assert repr(template) in str(caught.value)
        assert type(caught.value.__cause__) is ValueError
    # 한글이 없는 스펙의 오류는 str.format과 같다
    for spec in (",d,", "ㄱ", "y"):
        assert outcome(ko.format, f"{{:{spec}:을}}", 3) == outcome(str.format, f"{{:{spec}}}", 3)
        assert outcome(ko.format, f"{{:{spec}:을}}", 3)[0] is ValueError


def test_hangul_in_a_nested_field_gets_no_hint() -> None:
    # 중첩 필드의 이름이나 값에 한글이 있는 것은 조사를 잘못 적은 것이 아니다
    for template, values in (
        ("{x:>{너비}}", {"x": 3, "너비": "?"}),
        ("{x:{y}}", {"x": 3, "y": "은"}),
        ("{x:,{y}}", {"x": 3, "y": "은"}),
    ):
        ours = outcome(ko.format, template, **values)
        assert ours == outcome(str.format, template, **values)
        assert ours[0] is ValueError
        assert outcome(ko.format, template[:-1] + ":을}", **values) == ours
    with pytest.raises(TemplateError, match="마지막 콜론"):
        ko.format("{x:>{y}은}", x=3, y=5)


def test_error_raised_by_the_value_is_kept_as_the_cause() -> None:
    class Picky:
        def __format__(self, spec: str) -> str:
            raise UnicodeError("한글을 받지 않는다") if spec else TypeError(spec)

    with pytest.raises(TemplateError, match="한글을 받지 않는다") as caught:
        ko.format("{:%H시}", Picky())
    assert type(caught.value.__cause__) is UnicodeError
    # ValueError가 아니면 바꾸지 않는다
    with pytest.raises(TypeError):
        ko.format("{:, 은}", None)


def test_time_spec_ending_with_hangul_after_a_colon_looks_like_josa() -> None:
    # 마지막 콜론 뒤가 한글뿐이면 조사로 본다. %가 있으면 표준 스펙이다
    assert ko.format("{:%H:%M분}", Clock()) == "10:30분"
    assert ko.format("{:%H시:은}", Clock()) == "10시는"
    with pytest.raises(JosaNotationError):
        ko.format("{:%H:시}", Clock())


def test_notation_error_comes_before_looking_up_the_value() -> None:
    with pytest.raises(JosaNotationError):
        ko.format("{missing:야}")


# ── 속성·인덱스 접근 막기 ───────────────────────────────────────────────────


class Watched:
    """속성·인덱스 접근을 기록하는 값."""

    def __init__(self) -> None:
        self.touched: list[object] = []

    def __getattr__(self, name: str) -> object:
        self.touched.append(name)
        return "비밀"

    def __getitem__(self, key: object) -> object:
        self.touched.append(key)
        return "비밀"


@pytest.mark.parametrize(
    "template",
    [
        *(
            "{0.a}",
            "{0[0]}",
            "{0[a]}",
            "{x.a}",
            "{x[0]}",
            "{.a}",
            "{[0]}",
            "{0.a.b[c]}",
            "{x[a.b]}",
        ),
        *("{0.a:은}", "{0[0]:은}", "{x.a:>5:은}", "{.a:은}", "{[0]:은}", "{x.a!r:은}", "{x[a]!s}"),
        # 스펙 안의 중첩 필드
        *("{1:{0.a}}", "{1:>{x[0]}}", "{1:>{x.a}:은}", "{:{.a}}", "{1:{x.a!r}}", "{1:{x.a:{0}}}"),
        # 앞의 필드는 괜찮고 뒤의 필드만 접근한다
        "{1:은} {y:을} {x.a}",
        "{x.__class__}",
        "{x.__init__.__globals__[SECRET]:은}",
    ],
)
def test_attribute_access_can_be_turned_off(template: str) -> None:
    x = Watched()
    with pytest.raises(TemplateError, match="속성이나 인덱스 접근"):
        Eunneun(attribute_access=False).format(template, x, 3, x=x, y="책")
    assert x.touched == []


def test_nothing_else_changes_when_attribute_access_is_off() -> None:
    safe = Eunneun(attribute_access=False)
    for template in (
        "{0:은} {0} {0!r:을} {x:>{y}:이} {~:은} {{0.a}} a.b[0]",
        "{:은} {:,:을}",
        "{x:.2} {x:가>3}",
    ):
        assert safe.format(template, "책", 3, x="물", y=5) == ko.format(
            template, "책", 3, x="물", y=5
        )
    # 값과 이름에 든 점과 대괄호는 접근이 아니다
    assert safe.format("{0:은} {a]:을}", "{x.y}", **{"a]": "b.c[0]"}) == ko.format(
        "{0:은} {a]:을}", "{x.y}", **{"a]": "b.c[0]"}
    )
    # 없는 이름의 오류도 같다
    for template in ("{missing}", "{9}", "{0}{}", "{0:{1:{2}}}"):
        assert outcome(safe.format, template, 1, 2, 3) == outcome(str.format, template, 1, 2, 3)


def test_attribute_access_is_allowed_by_default() -> None:
    for instance in (Eunneun(), Eunneun(attribute_access=True)):
        assert instance.format("{0.name:은} {x[0]:을}", User("철수"), x=["책"]) == "철수는 책을"


# ── 조사 자리 {~:은} ────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "template",
    [
        "{~}",
        "{~:}",
        "{~!r}",
        "{~!s:은}",
        "{~:>5}",
        "{~:,:은}",
        "{~.name:은}",
        "{~[0]:은}",
        "{~:{x}}",
    ],
)
def test_josa_site_takes_only_josa(template: str) -> None:
    with pytest.raises(TemplateError, match="~"):
        ko.format("책" + template, x="은", **{"~": "값"})


def test_josa_site_does_not_use_the_arguments() -> None:
    assert ko.format("책{~:은}", **{"~": "사과"}) == "책은"
    # 자동 번호를 쓰지 않고, 직접 번호와 함께 써도 된다
    assert ko.format("{}님{~:은} {}{~:을}", "책", "물") == "책님은 물을"
    assert ko.format("{1}{~:은} {0}{~:을}", "책", "사과") == "사과는 책을"


def test_name_that_looks_like_a_number_is_an_ordinary_name() -> None:
    # str.format은 십진수 숫자만 번호로 본다. 첨자와 동그라미 숫자는 이름이다
    assert ko.format("{²:은} {:을}", "사과", **{"²": "책"}) == "책은 사과를"


def test_name_that_starts_with_the_mark_is_an_ordinary_name() -> None:
    assert ko.format("{~x:은}", **{"~x": "책"}) == "책은"
    with pytest.raises(KeyError):
        ko.format("{~x:은}")
    assert ko.format("{~은}{ ~:은}", **{"~은": "가", " ~": "책"}) == "가책은"


@pytest.mark.parametrize(
    "template", ["{~은}", "{~은/는}", "{ ~:은}", "{~ :은}", "{~ 은}", "{ ~}", "{:>{~은}}"]
)
def test_josa_site_with_a_wrong_name(template: str) -> None:
    with pytest.raises(TemplateError, match=r"공백 없이 '\{~:은\}'처럼 적는다") as caught:
        ko.format("책" + template, "사과")
    assert type(caught.value.__cause__) is KeyError


# ── 앞말은 조립된 글이다(S3) ────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("template", "args", "expected"),
    [
        # 값이 비었거나 건너뛰는 글자뿐이면 그 앞의 글이 정한다
        ("책{:은}", ("",), "책은"),
        ("사과{:은}", ("",), "사과는"),
        ("사과{:은}", ("!!",), "사과!!는"),
        ("{} {:은}", ("책", "🍎"), "책 🍎은"),
        ("책{:은}", ("(도서)",), "책(도서)은"),
        # 앞의 글이 읽는 법을 정하기도 한다
        ("MP{:은}", (3,), "MP3는"),
        ("{}{:은}", (1, 0), "10은"),
        ("{}{:은}", ("1", "000000000000"), "1000000000000는"),
        ("({}){~:은}", ("책",), "(책)은"),
        ("사과({}){~:은}", ("책",), "사과(책)는"),
        # 먼저 붙인 조사도 조립된 글이다
        ("{:에서}{~:은}", ("서울",), "서울에서는"),
        # 읽을 것이 없다
        ("{~:은}", (), "은(는)"),
        ("{:은}", ("",), "은(는)"),
        ("{:으로}", ("...",), "...(으)로"),
        ("{:에서}", ("",), "에서"),
    ],
)
def test_word_is_the_assembled_text(template: str, args: tuple[object, ...], expected: str) -> None:
    assert ko.format(template, *args) == expected


def test_dictionary_keys_of_different_lengths() -> None:
    # 글의 끝만 잘라 읽어도 가장 긴 키까지 볼 수 있어야 한다
    longest = "a" * (2 * LOOKBACK) + " end"
    instance = Eunneun(readings={"b": "비", longest: "끝", "end": "엔드"})
    for text, form in (("x " + longest, "은"), ("x end", "는"), ("x b", "는")):
        skipped = "." * (LOOKBACK - 1)
        assert instance.pick(text + skipped, "은/는") == form
        assert instance.format("{}{~:은}", text + skipped) == text + skipped + form
        assert instance.format("{:은}", text + skipped) == text + skipped + form


def test_values_are_not_interpreted_again() -> None:
    for value in ("{0:은}", "{~:은}", "}}", "은/는", "책{", "(은)는"):
        assert ko.format("{0} {0:은}", value) == f"{value} {attach(value, '은/는')}"
    # 스펙을 값으로 넘겨도 조사로 읽지 않는다
    for spec in ("은", ",:을", "{~:은}"):
        assert outcome(ko.format, "{0:{1}}", 1000, spec) == outcome(
            str.format, "{0:{1}}", 1000, spec
        )
        assert outcome(ko.format, "{0:{1}}", 1000, spec)[0] is ValueError


@pytest.mark.parametrize("template", ["{0:{1:은}}", "{0:>{~:은}}", "{0:{~}}", "{0:>{1:은}:을}"])
def test_josa_in_a_nested_field(template: str) -> None:
    with pytest.raises(TemplateError):
        ko.format(template, "책", 5)


# ── 대명사 불규칙(J5) ───────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("word", "expected"), [("나", "내가"), ("저", "제가"), ("너", "네가"), ("누구", "누가")]
)
def test_irregular_pronoun(word: str, expected: str) -> None:
    for josa in ("이", "가", "이/가", "이(가)", "(이)가"):
        assert ko.format(field(josa), word) == expected
        assert ko.format(f"오늘 '{field(josa)} 간다", word) == f"오늘 '{expected} 간다"
    assert ko.format("{0.name:이}", User(word)) == expected
    assert ko.format("{:이}", unicodedata.normalize("NFD", word)) == expected
    # 조사 자리만 적은 곳, 값이 정확히 대명사가 아닌 곳, 다른 조사에는 적용하지 않는다
    assert ko.format("{}{~:이}", word) == word + "가"
    assert ko.format(word + "{~:이}") == word + "가"
    assert ko.format(word + "{:이}", "") == word + "가"
    assert ko.format("{:이}", f"'{word}'") == f"'{word}'가"
    assert ko.format("{!r:이}", word) == f"'{word}'가"
    assert ko.format("{:>5:이}", word) == word.rjust(5) + "가"
    assert ko.format("{:이라고}", word) == word + "라고"
    assert ko.format("{:은}", word) == word + "는"
    assert Eunneun(irregular=False).format("{:이}", word) == word + "가"


@pytest.mark.parametrize("josa", ["이", "이/가"])
def test_pronoun_must_be_the_whole_word(josa: str) -> None:
    template = "{a}" + field(josa, "b")
    # 앞의 글이 글자나 숫자로 끝나면 값은 낱말의 일부다
    for before in (
        "안",
        "김",
        "안".encode().decode(),
        "A",
        "3",
        "é",
        "e\u0301",
        "\u110b\u1161",
        "漢",
    ):
        assert ko.format(template, a=before, b="나") == before + "나가"
        assert ko.format(before + field(josa), "너") == before + "너가"
    # 공백이나 문장부호로 끝나거나 맨 앞이면 값이 앞말 전체다
    for before in ("", " ", "오늘 ", "'", "(", "<b>", "안,", "안-", "안\n", "🍎", "\u200b"):
        assert ko.format(template, a=before, b="나") == before + "내가"
        assert ko.format(before + field(josa), "너") == before + "네가"
    # 이형 선택자(U+FE0F)는 결합 부호지만 앞의 이모지까지 글자가 아니다
    for emoji in ("❤\ufe0f", "⚠\ufe0f", "✔\ufe0f", "☎\ufe0f", "ℹ\ufe0f", "1\ufe0f\u20e3", "👍🏽"):
        for word, irregular in (("나", "내가"), ("저", "제가"), ("너", "네가"), ("누구", "누가")):
            assert ko.format(template, a=emoji, b=word) == emoji + irregular
            assert ko.format(emoji + field(josa) + " 좋아", word) == f"{emoji}{irregular} 좋아"
            assert ko.format("안" + emoji + field(josa), word) == f"안{emoji}{irregular}"
    # 글자에 붙은 결합 부호는 여럿이어도 글자의 일부다
    for marks in ("\u0301\u0323", "\ufe0f", "\u0301" * 29, "\u0301" * 5000):
        assert ko.format(template, a="e" + marks, b="나") == "e" + marks + "나가"
    # 앞의 필드가 붙인 조사도 앞의 글이다
    assert ko.format("{:은}{:이}", "책", "나") == "책은나가"


# ── 값의 타입(I3, E6) ───────────────────────────────────────────────────────


@pytest.mark.parametrize("value", [None, True, False])
def test_value_that_cannot_take_josa(value: object) -> None:
    for template in ("{0:은}", "{0:에서}", "{0:>5:은}", "{0!s:은}", "{1.name:은}"):
        with pytest.raises(WordTypeError, match=repr(value)):
            ko.format(template, value, User(value))
    # 조사를 적지 않으면 str.format과 같다
    assert ko.format("{0} {0!r}", value) == f"{value} {value!r}"


class Color(Enum):
    RED = "빨강"

    def __format__(self, spec: str) -> str:
        return format(self.value, spec)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (3, "3은"),
        (-2.5, "-2.5는"),
        (Decimal("1.50"), "1.50은"),
        (Fraction(1, 2), "1/2은(는)"),
        (10**12, "1000000000000는"),
        # 지연 번역 문자열처럼 str이 아닌 객체
        (UserString("사과"), "사과는"),
        (Color.RED, "빨강은"),
        (["책", "사과"], "['책', '사과']는"),
    ],
    ids=repr,
)
def test_other_values_are_read_as_formatted(value: object, expected: str) -> None:
    assert ko.format("{:은}", value) == expected


@pytest.mark.parametrize(
    "value",
    [float("nan"), float("-inf"), Decimal("NaN"), Decimal("Infinity"), 1e16, Decimal("1E+3")],
    ids=repr,
)
def test_numbers_with_letters_are_not_read_as_english(value: float | Decimal) -> None:
    asked: list[str] = []
    for instance in (ko, Eunneun(resolver=asked.append, readings={"nan": "난"})):
        assert instance.format("{:은}", value) == instance.attach(value, "은/는")
        assert instance.format("{:은}", value) == f"{value}은(는)"
        assert instance.format("오늘 {:>12:은}", value) == f"오늘 {str(value).rjust(12)}은(는)"
    assert asked == []


def test_integer_with_too_many_digits_for_str() -> None:
    # Python은 4,300자리가 넘는 정수를 str로 바꾸지 않는다. 16진수로 적는 데에는 제한이 없다
    for value in ((1 << 20000) - 1, -(1 << 20000)):
        text = f"{value:x}"
        assert ko.format("{:x:은}", value) == attach(text, "은/는")
        assert ko.format("{:x}{~:은}", value) == attach(text, "은/는")
    assert ko.format("{:x:은}", (1 << 20000) + 10) == attach("0a", "은/는").replace(
        "0a", f"{(1 << 20000) + 10:x}"
    )


def test_letters_from_the_format_spec_do_not_make_a_number_unreadable() -> None:
    # 채움 글자는 수가 아니라 스펙에서 왔다. 조립된 글을 그대로 읽는다
    assert ko.format("{:원<5:은}", 3.14) == "3.14원은"
    assert ko.format("{:개<5:은}", Decimal("3.14")) == "3.14개는"
    assert ko.format("{:원<4:은}", float("nan")) == "nan원은(는)"


class Plain(int):
    pass


class Shown(int):
    def __str__(self) -> str:
        return "Shown"


class Represented(int):
    def __repr__(self) -> str:
        return "Represented"


class Bits(IntEnum):
    HUGE = (1 << 20000) + 10
    SMALL = 255


def test_int_subclass_with_too_many_digits_for_str() -> None:
    text = "1" + "0" * 4999 + "a"
    # str()이 int의 것 그대로면 int와 같다
    assert ko.format("{:x:은}", Plain(Bits.HUGE)) == attach(text, "은/는") == text + "는"
    # 하위 클래스가 str을 바꿨으면 attach가 읽는 글을 따른다. IntEnum은 3.11에서 int와 같아졌다
    for value in (Bits.HUGE, Bits.SMALL):
        form = "는" if str(Bits.SMALL) == "255" else "은(는)"
        assert ko.format("{:x:은}", value) == f"{value:x}" + form
    for shown in (Shown(255), Represented(255)):
        assert attach(shown, "은/는") == f"{shown}은(는)"
        assert ko.format("{:x:은}", shown) == "ff은(는)"
    assert ko.format("{:d:은}", Shown(3)) == "3은"


def test_number_is_read_as_formatted() -> None:
    assert ko.format("{:,.0f:은}", 1e16) == "10,000,000,000,000,000은"
    assert ko.format("{:%:은}", 0.5) == "50.000000%는"
    assert ko.format("{:x:은}", 255) == attach("ff", "은/는")
    # 문자열로 바꾸면 영어 낱말이다
    assert ko.format("{!s:은}", float("nan")) == attach("nan", "은/는") == "nan은"


# ── str.format과 같은 곳 ────────────────────────────────────────────────────


def outcome(function: Any, *args: object, **kwargs: object) -> tuple[object, str]:
    try:
        return str, function(*args, **kwargs)
    except Exception as error:
        return type(error), str(error)


@pytest.mark.parametrize(
    "template",
    [
        *("{0}{}", "{}{0}", "{:은}{0:은}", "{0:은}{:은}", "{3}", "{}{}{}{}", "{missing}", "{0[9]}"),
        *("{0.missing}", "{", "}", "{0", "{0!", "{0!z}", "{0!rr}", "{0.}", "{0[]}", "{0[a]b}"),
        *("{0:{1:{2}}}", "{0:{1:{2}}:은}", "{0:{", "{0:}}", "{9999999999999999999999}", "{ 0}"),
        *("{.missing}", "{[0]}", "{[0]}{0}", "{0:{}}", "{:{0}}", "{１}", "{-1}", "{0:>{1}}"),
        # 숫자처럼 보이지만 번호가 아닌 이름
        *("{²}", "{①}", "{²}{}", "{²:은}"),
    ],
)
def test_errors_of_str_format(template: str) -> None:
    ours = outcome(ko.format, template, ["책"], 2, 3)
    standard = outcome(str.format, template.replace(":은}", "}"), ["책"], 2, 3)
    assert ours == standard


@pytest.mark.parametrize(
    ("template", "error"),
    [("{name:은}", KeyError), ("{:은}", IndexError), ("{5:은}", IndexError), ("{:은", ValueError)],
)
def test_missing_arguments(template: str, error: type[Exception]) -> None:
    with pytest.raises(error):
        ko.format(template)


def test_result_is_a_plain_string() -> None:
    class Name(str):
        __slots__ = ()

    for template in ("{}", "{:은}", "{~:은}", "책"):
        assert type(ko.format(Name(template), Name("책"))) is str


def test_template_must_be_a_string() -> None:
    for template in (None, b"{}", 3):
        with pytest.raises(TypeError):
            ko.format(template)  # type: ignore[arg-type]


# ── 모를 때와 발음 주입. 어느 경로로 불러도 같다(U4, E16) ───────────────────

UNKNOWN = Judgment(Batchim.UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)


def describe(word: str, forms: JosaForms, judgment: Judgment) -> str:
    return f"<{word}|{forms}|{judgment}>"


@pytest.mark.parametrize("josa", ["은/는", "으로/로", "이라고/라고", "이/가", "에서"])
@pytest.mark.parametrize(
    "word", ["東京", "", "책", "물", "Google", "10kg", "type", "나", "공지 [책]"]
)
@pytest.mark.parametrize(
    "options",
    [
        {},
        *({"both_style": style} for style in ("은(는)", "(은)는", "는(은)", "(는)은", "은/는")),
        {"on_unknown": "with_batchim"},
        {"on_unknown": "without_batchim"},
        {"on_unknown": "raise"},
        {"on_unknown": describe},
        {"estimate": False},
        {"estimate": False, "on_unknown": "raise"},
        {"irregular": False},
        {"readings": {"東京": "도쿄", "google": "구그", "책": "북"}},
        {"resolver": {"東京": "동경"}.get},
        {"estimate": False, "resolver": {"Google": "구글", "東京": Batchim.RIEUL}.get},
    ],
    ids=str,
)  # fmt: skip
def test_same_result_on_every_path(options: dict[str, Any], word: str, josa: str) -> None:
    instance = Eunneun(**options)
    attached = outcome(instance.attach, word, josa)
    assert outcome(instance.format, field(josa), word) == attached
    assert outcome(instance.format, field(josa, spec="s"), word) == attached
    kind, form = outcome(instance.pick, word, josa)
    # 조사 자리에서는 조립된 글이 앞말이다
    expected = word + form if kind is str else form
    assert outcome(instance.format, "{}" + field(josa, "~"), word) == (kind, expected)


def test_callback_receives_the_formatted_value() -> None:
    calls: list[tuple[str, JosaForms, Judgment]] = []

    def on_unknown(word: str, forms: JosaForms, judgment: Judgment) -> str:
        calls.append((word, forms, judgment))
        return "?"

    instance = Eunneun(on_unknown=on_unknown)
    assert instance.format("오늘 {:>4:은} {}!{~:으로}", "東京", "漢字") == "오늘   東京? 漢字!?"
    assert calls == [
        ("  東京", JosaForms("은", "는", "은", "은(는)"), UNKNOWN),
        ("오늘   東京? 漢字!", JosaForms("으로", "로", "로", "(으)로"), UNKNOWN),
    ]


def test_josa_site_passes_the_end_of_the_text() -> None:
    words: list[str] = []

    def on_unknown(word: str, forms: JosaForms, judgment: Judgment) -> str:
        words.append(word)
        return forms.with_batchim

    instance = Eunneun(on_unknown=on_unknown)
    text = "가" * LOOKBACK + "東京"
    instance.format("{}{~:은}", text)
    instance.format("{:은}", text)
    assert words == [text[-LOOKBACK:], text]


def test_empty_value_is_passed_as_it_is() -> None:
    # 앞의 글에 읽을 것이 없고 값이 비어 있어도 앞말은 값이다
    words: list[str] = []

    def on_unknown(word: str, forms: JosaForms, judgment: Judgment) -> str:
        words.append(word)
        return "?"

    assert Eunneun(on_unknown=on_unknown).format("東京{:은}", "") == "東京?"
    assert words == [""]
    with pytest.raises(UnknownWordError) as caught:
        Eunneun(on_unknown="raise").format("東京{:은}", "")
    assert (caught.value.word, caught.value.josa) == ("", "은")


def test_error_carries_the_formatted_value_and_notation() -> None:
    instance = Eunneun(on_unknown="raise")
    with pytest.raises(UnknownWordError) as caught:
        instance.format("오늘 {:은}", "東京")
    assert (caught.value.word, caught.value.josa) == ("東京", "은")
    with pytest.raises(UnknownWordError) as caught:
        instance.format("<b>{}</b>{~:은/는}", "東京")
    assert (caught.value.word, caught.value.josa) == ("<b>東京</b>", "은/는")


def test_readings_and_resolver_see_the_assembled_text() -> None:
    instance = Eunneun(readings={"Galaxy S24": "갤럭시 에스이십사", "東京": "도쿄"})
    assert instance.format("{} S{:을}", "Galaxy", 24) == "Galaxy S24를"
    assert instance.format("{}({}){~:은}", "東京", "수도") == "東京(수도)는"
    chunks: list[str] = []
    instance = Eunneun(resolver=chunks.append)
    instance.format("오늘 東{:은}", "京")
    instance.format("{}!{~:은}", "漢字")
    instance.format("漢字{:은}", "")
    # 읽을 것이 없으면 묻지 않는다
    instance.format("{:은}{~:은}", "")
    assert chunks == ["東京", "漢字", "漢字"]


# ── 최적화 실행과 임포트 ────────────────────────────────────────────────────

CHECKS = """
import eunneun
from eunneun import *
checks = [
    (WordTypeError, "{:은}", None),
    (WordTypeError, "{:은}", True),
    (JosaNotationError, "{:야}", "책"),
    (TemplateError, "{~}", "책"),
    (TemplateError, "{:{~:은}}", "책"),
    (KeyError, "{name:은}", "책"),
    (IndexError, "{1:은}", "책"),
]
for expected, template, value in checks:
    try:
        result = eunneun.format(template, value)
    except expected:
        continue
    raise SystemExit(f"{expected.__name__}가 나지 않았다: {result!r}")
print("ok")
"""


@pytest.mark.parametrize("flags", [[], ["-O"], ["-OO"]], ids=str)
def test_same_errors_when_asserts_are_stripped(flags: list[str]) -> None:
    result = subprocess.run(
        [sys.executable, *flags, "-W", "error", "-X", "utf8", "-c", CHECKS],
        capture_output=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok"
