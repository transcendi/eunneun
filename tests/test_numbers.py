"""숫자, 단위, 읽는 기호(R3)와 영문 토큰의 경계(R11)."""

import unicodedata
from decimal import Decimal

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from eunneun import Batchim, Eunneun, Grade, Judgment, Source, attach, format, judge, pick
from eunneun._english import english_start
from eunneun._numbers import SQUARED_UNITS, UNITS

UNKNOWN = Judgment(Batchim.UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)


def batchim_of(reading: str) -> Batchim:
    """구현과 다른 방법(NFD 분해 결과)으로 구한 끝소리."""
    jamo = unicodedata.normalize("NFD", reading[-1])
    if len(jamo) == 2:
        return Batchim.NONE
    return Batchim.RIEUL if jamo[2] == "\u11af" else Batchim.OTHER


def certain(reading: str) -> Judgment:
    return Judgment(batchim_of(reading), Grade.CERTAIN, Source.NUMBER)


def estimated(reading: str, source: Source = Source.NUMBER) -> Judgment:
    return Judgment(batchim_of(reading), Grade.ESTIMATED, source)


# ── 숫자 ────────────────────────────────────────────────────────────────────


def in_korean(number: int) -> str:
    """정수를 한자어 수사로 다 읽은 글. 끝소리만 구하는 구현과 견주려고 전부 읽는다."""
    if number == 0:
        return "영"
    parts: list[str] = []
    for unit in ["", *"만억조경해자양구간정재극"]:
        number, group = divmod(number, 10000)
        text = ""
        for place, name in enumerate(["", "십", "백", "천"]):
            digit = group // 10**place % 10
            if digit:
                text = ("" if digit == 1 and name else "영일이삼사오육칠팔구"[digit]) + name + text
        if text:
            parts.append(text + unit)
    return "".join(reversed(parts))


def test_the_oracle() -> None:
    assert in_korean(2024) == "이천이십사"
    assert in_korean(10**8 + 10**4) == "일억일만"
    assert in_korean(10**13) == "십조"


def _with_zeros(number: int, zeros: int) -> int:
    return int(f"{number}{'0' * zeros}")


# 0으로 끝나는 수가 충분히 나오도록 0을 덧붙인다
INTEGERS = st.builds(_with_zeros, st.integers(0, 10**20), st.integers(0, 31))


@given(INTEGERS)
@example(0)
@example(10**51)
def test_integers(number: int) -> None:
    expected = certain(in_korean(number))
    assert judge(number) == judge(str(number)) == judge(f"-{number}") == expected
    assert judge(f"{number:,}") == expected
    assert judge(f"모두 {number:,}") == expected


@given(st.integers(0, 10**9), st.text("0123456789", min_size=1, max_size=8))
def test_decimals(whole: int, fraction: str) -> None:
    # 소수점 아래는 한 자리씩 읽는다
    expected = certain("영일이삼사오육칠팔구"[int(fraction[-1])])
    assert judge(f"{whole:,}.{fraction}") == judge(Decimal(f"{whole}.{fraction}")) == expected
    if 1900 <= whole <= 2099 and len(fraction) == 2 and 1 <= int(fraction) <= 12:
        expected = UNKNOWN  # 연.월일 수 있다
    assert judge(f"{whole}.{fraction}") == expected


@pytest.mark.parametrize("text", ["2024.12", "1900.01", "2099.10", "책 2024.12.", "(2024.12)"])
def test_year_and_month_with_a_point_is_not_read(text: str) -> None:
    # 연월이면 "십이월", 소수면 "일이"다
    assert judge(text) == UNKNOWN


@pytest.mark.parametrize(
    ("text", "reading"),
    [
        *(("12.24", "사"), ("5.18", "팔"), ("3.14", "사"), ("2024.5", "오"), ("2024.13", "삼")),
        *(("2024.00", "영"), ("2024.012", "이"), ("1899.12", "이"), ("2100.12", "이")),
        *(("2,024.12", "이"), ("12024.12", "이")),
    ],
)
def test_decimals_that_are_not_a_year_and_month(text: str, reading: str) -> None:
    assert judge(text) == certain(reading)


@pytest.mark.parametrize(
    ("word", "reading"),
    [
        *(
            ("1.2.3", "삼"),
            ("192.168.0.1", "일"),
            ("1.2.0", "영"),
            ("10.15.7", "칠"),
            ("0.0.1", "일"),
        ),
        *(("버전 1.2.3", "삼"), ("(1.2.3)", "삼"), ("<b>1.2</b>.3", "삼"), ("2024.13.1", "일")),
        ("Apple, 1.2.3", "삼"),
    ],
)
def test_version_number_that_ends_with_one_digit_is_estimated(word: str, reading: str) -> None:
    # 한 자리씩 읽는 것이 보통이지만 이름처럼 달리 읽을 때가 있다
    assert judge(word) == estimated(reading)


def test_a_number_value_is_never_a_year_and_month() -> None:
    for value in (2024.12, Decimal("2024.12"), Decimal("2024.10")):
        reading = "일이" if str(value).endswith("2") else "일영"
        assert judge(value) == certain(reading)
        for josa in ("은/는", "으로/로"):
            attached = attach(value, josa)
            assert attached == f"{value}{pick(value, josa)}" != attach(str(value), josa)
            assert format("{:" + josa + "}", value) == attached
            assert format("{:.2f:" + josa + "}", value) == attached
            assert format("{:" + josa + "}", str(value)) == attach(str(value), josa)
    assert format("{:.2f:은}", 2024.1234) == "2024.12는"
    # 통화 기호 뒤나 영문 뒤에서는 연월로 보지 않는다
    assert judge("$2024.12") == estimated("달러")
    assert judge("Ubuntu 2024.12") == estimated("이", Source.ALNUM)


@pytest.mark.parametrize(
    ("word", "reading"),
    [
        ("20", "이십"),
        ("1000000000000", "일조"),
        ("2.0", "이점영"),
        ("-3", "마이너스삼"),
        ("+3", "플러스삼"),
        ("\u22123", "마이너스삼"),
        # 하이픈으로 이어졌거나 0으로 시작하면 한 자리씩 읽는다
        ("010-1234-5678", "팔"),
        ("+82-10-1234-5670", "공"),
        ("1588-1000000000000", "공"),
        ("13-1", "십삼다시일"),
        ("3-32", "삼다시삼십이"),
        ("123-45", "오"),
        ("1588-1234", "사"),
        ("02-12-3456", "육"),
        ("2024-13-24", "사"),
        ("007", "공공칠"),
        ("01000000000000", "공"),
        # 앞의 문장부호와 한글은 숫자를 읽는 법을 바꾸지 않는다
        ("아이폰 15", "십오"),
        ("아이폰15", "십오"),
        ("점수:30", "삼십"),
        ("사과...3", "삼"),
        ("서울,3", "삼"),
        ("12월 25", "이십오"),
        ("ㄱ 3", "삼"),
        ("2012312", "이"),  # 점이 없으면 연.월의 꼴이 아니다
        # 띄어 썼지만 날짜의 꼴이 아니다
        ("사과를 샀다. 3", "삼"),
        ("2024. 13", "십삼"),
        ("13. 24", "이십사"),
        ("1,000. 5", "오"),
        ("2024 - 13", "십삼"),
        ("10 - 3.14", "사"),
        ("좌표 3 -1", "마이너스일"),
        ("2024 12 24", "이십사"),
        # 띄어 쓴 연산 기호와 범위 표시는 뒤의 수를 그대로 읽는다
        ("2 + 3", "삼"),
        ("2 × 3", "삼"),
        ("2 * 3", "삼"),
        # 양쪽을 띄어 쓴 `**`가 거듭제곱일 수 없거나 한쪽만 띄어 쓴 강조 기호이다
        *(("사과 ** 3", "삼"), ("** 3 **", "삼"), ("2 **3**", "삼"), ("**2** 3", "삼")),
        *(("5^^(웃음)", "오"), ("5(2)", "오")),
        ("6 ÷ 3", "삼"),
        ("2 = 3", "삼"),
        ("10 ~ 20", "이십"),
        ("사과 / 3", "삼"),
        ("점수 : 30", "삼십"),
        # 시각의 꼴이 아니면 콜론 뒤의 수를 그대로 읽는다
        ("2024: 100", "백"),
        ("Q1: 100", "백"),
        ("1 : 1000", "천"),
        ("1: 10,000", "만"),
        ("3 : 2", "이"),
        ("10 : 60", "육십"),
        ("100 : 30", "삼십"),
        # 웃는 표정과 첨자가 아닌 태그
        ("사과 ^^ 3", "삼"),
        # 태그나 강조 기호로 나뉜 숫자
        ("<b>3</b>.14", "사"),
        ("**1**,000", "천"),
        ("<b>010</b>-1234-5670", "공"),
        ("1<b>2</b>", "이"),
        ("사과<b>3</b>", "삼"),
        ("사과<B>3</B>", "삼"),
        ("사과<BR>3", "삼"),
        ("사과<sup>1</sup> 3", "삼"),
        ("<a href='" + "a" * 200 + "'>3</a>", "삼"),
        ("<summary>3</summary>", "삼"),
        ("(주)3", "삼"),
        ("★3", "삼"),
        ("⭐️ 3", "삼"),
        ("Apple, 3", "삼"),
        ("'3'", "삼"),
        ('"키 27"', "이십칠"),
        ("“키 27”", "이십칠"),
        ("”27”", "이십칠"),
        ("(3)", "삼"),
        ("3.", "삼"),
        ("3(사과)", "삼"),
    ],
)
def test_forms_that_are_read_for_sure(word: str, reading: str) -> None:
    assert judge(word) == certain(reading)


@pytest.mark.parametrize(
    "word",
    [
        *("5^(2)", "10^(-3)", "5 ^(2)", "5 ^ (2)", "$5^(2)"),
        # 띄어 쓴 거듭제곱 연산자
        *("2 ** 3", "x ** 2", "2 ** -3", "**2** ** **3**", "<b>2</b> ** 3", "α ** 2"),
        # 구분자에 따라 읽는 순서가 바뀐다
        *("1/2", "1 1/2", "12/24", "10:30", "3:2", "10~20", "2^3", "1+1", "1\u20442", "½", "5½"),
        *(
            "1 / 2",
            "1/ 2",
            "1 /2",
            "10 : 31",
            "10: 31",
            "10 : 31 : 05",
            "9 : 00",
            "10 : 59",
            "1 \u2044 2",
            "1 ／ 2",
        ),
        *("책 1 / 2.", "(1 / 2)", "2024 / 12 / 24"),
        # 지수와 첨자, 각주. 숫자가 앞말의 끝이 아니거나 "제곱"으로 읽는다
        *("x^2", "5m^2", "10^-2", "x ^ 2", "x^**2**", "사과^2", "5<sup>2</sup>", "H<sub>2</sub>"),
        *("사과<sup>1</sup>", "10<sup>-2</sup>", "x<SUP>2</SUP>", "사과<sup><b>1</b></sup>"),
        '사과<sup title="주석">1</sup>',
        *('사과<sup class="n">1</sup>', "사과<sup id='" + "a" * 200 + "'>1</sup>", "x＾2"),
        *("3\u22121", "3×4", "2024.12.24", "1_000", "1--2", "(2)3"),
        # 끝 묶음이 두 자리 이상인 버전 번호는 읽는 법이 갈리고, 날짜의 꼴이면 날짜일 수 있다
        *("1.2.10", "3.12.15", "10.0.0.255", "24.1.3", "2024.1.3", "1..3", "1.2.3-4", "₩1.2.3"),
        *("1.2.3/4", "1,000.2.3"),
        # 날짜는 월과 일을 붙여 읽는다
        *("2024-12-24", "2024-12", "2024-1-3", "24-12-24", "2024-12-21"),
        *("2024. 12. 24.", "2024. 12. 24", "2024. 12.", "2024.  1.  3.", "24. 12. 24."),
        *(
            "2024.12. 24.",
            "2024. 12.24",
            "2024 - 12 - 24",
            "2024 - 12",
            "2024 \u2013 12 \u2013 24",
            "2024- 12",
        ),
        *("2024. 12. 24.(화)", "(2024. 12. 24.)", "1. 2024. 12. 24.", "12. 24. ~ 25.", "24.~25."),
        # 연도 없이 적은 월-일일 수 있다
        *("12-24", "3-2", "3-1", "1-31", "03-02", "10-20", "책 12-24"),
        *("12. 24.", "12 - 24", "3. 5", "책 12. 24."),
        # 올바른 세 자리 묶음이 아니다
        *("1,23", "1,2,3", "1000,000", "0,123", "1,,000", "1,000-2,000"),
        # 지수 표기
        *("1e3", "1E+3", "1e-07", "1.5e+20"),
        # 단위 표를 벗어난다
        *("1" + "0" * 52, "1" * 101),
        # 위 첨자와 로마 숫자, 다른 문자의 숫자
        *("5²", "²", "Ⅲ", "ⅲ", "Ⅲ3", "²3", "٣", "三", "〇", "❶"),
        # 강조 기호나 따옴표, 태그로 나뉘어도 이어진 숫자다
        *(
            "<b>2024</b>-12-24",
            "**2024**.12",
            "**1**/2",
            "<b>10</b>:30",
            "<b>1</b> / <b>2</b>",
            "2**3",
            "3)5",
            "1__2",
            "13\u201320",
            "²-3",
            "٣.3",
        ),
        # 짝이 없는 따옴표는 인치나 피트, 분, 초일 수 있다
        *('27"', "5'", "키 5'10\"", "27”", "5’", "5′", "5″"),
    ],
)
def test_forms_that_are_not_read(word: str) -> None:
    assert judge(word) == UNKNOWN


# ── 단위와 기호 ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("3m", certain("미터")),
        ("5km", certain("킬로미터")),
        ("5 km", certain("킬로미터")),
        ("1,000.5km", certain("킬로미터")),
        ("10-20km", certain("킬로미터")),
        ("1/2m", certain("미터")),
        ("180cm", certain("센티미터")),
        ("500ml", certain("밀리리터")),
        ("2ℓ", certain("리터")),
        ("2000cc", certain("시시")),
        ("300kcal", certain("칼로리")),
        ("아이폰 6mm", certain("밀리미터")),
        ("iPad 5mm", certain("밀리미터")),
        ("25℃", certain("도")),
        ("25°C", certain("도")),
        ("25 °F", certain("도")),
        # 읽는 법에 따라 끝소리가 갈린다
        ("10kg", estimated("킬로그램")),
        ("10 kg", estimated("킬로그램")),
        ("５ｋｇ", estimated("킬로그램")),
        ("500mg", estimated("밀리그램")),
        ("5g", estimated("그램")),
        ("5t", estimated("톤")),
        # 공백은 여러 개여도 된다
        ("5  km", certain("킬로미터")),
        ("10 \t kg", estimated("킬로그램")),
        # 표준 표기나 관용으로 대문자를 쓰는 단위
        ("500mL", certain("밀리리터")),
        ("5Km", certain("킬로미터")),
        ("300Kcal", certain("킬로칼로리")),
        ("300KCAL", certain("칼로리")),
        ("10KG", estimated("킬로그램")),
        ("10 Kg", estimated("킬로그램")),
        ("500MG", estimated("밀리그램")),
        ("5KM", estimated("킬로미터")),
        ("30CM", estimated("센티미터")),
        ("6MM", estimated("밀리미터")),
        ("2L", estimated("리터")),
        ("500ML", estimated("밀리리터")),
        ("5dL", estimated("데시리터")),
        ("5dl", estimated("데시리터")),
        ("60dB", estimated("데시벨")),
        ("60㏈", estimated("데시벨")),
        ("1013hPa", estimated("헥토파스칼")),
        ("24MPa", estimated("메가파스칼")),
        ("101.3 kPa", estimated("킬로파스칼")),
        ("3nm", estimated("나노미터")),
        ("10um", estimated("마이크로미터")),
        ("3sec", estimated("초")),
    ],
)
def test_units(word: str, expected: Judgment) -> None:
    assert judge(word) == expected


@pytest.mark.parametrize(
    "word",
    [
        # 뜻이 갈리는 표기와 표에 없는 단위
        *("3M", "5M", "5G", "2T", "16px", "5in"),
        *("3D", "10GB", "60Hz", "1080p", "100km/h", "5pkg"),
        *("3 mm m", "5²m"),
        # 숫자 뒤가 아니다
        *("m", "kg", "높이m", "x5m", "A5m", "F-16m", "No.5m", "5é m"),
        *("L", "KG", "KM", "dB", "sec", "XL", "사이즈 L", "A5L"),
        # 통화 기호가 앞에 있으면 백만(m)일 수 있다
        *("$10m", "$ 10m", "₹10m"),
    ],
)
def test_letters_that_are_not_a_unit_are_an_english_token(word: str) -> None:
    # 단위 표로 읽지 않는다. 영어 토큰의 규칙으로 추정한다
    judgment = judge(word)
    assert judgment.grade is Grade.ESTIMATED
    assert judgment.source in (Source.ENGLISH, Source.ACRONYM)


MARKED_UP = [
    *("<b>{}</b>", "<B>{}</B>", '<span class="x">{}</span>', "**{}**", "*{}*"),
    *("<b><i>{}</i></b>", "**<b>{}</b>**"),
]


@pytest.mark.parametrize("wrapper", MARKED_UP)
@pytest.mark.parametrize(
    ("number", "unit"),
    [
        *(
            ("10", "km"),
            ("10", " km"),
            ("1,000.5", "kg"),
            ("5", "\nm"),
            ("25", "°C"),
            ("25", " °C"),
        ),
        *(("50", "%"), ("50", " %"), ("0.5", "‰"), ("45", "°"), ("100", "$"), ("1,000", "₩")),
        # 단위로 읽지 않는 꼴도 같다
        *(
            ("A5", "m"),
            ("$10", "m"),
            ("5²", "m"),
            ("5", "M"),
            ("5", "px"),
            ("(5)", "m"),
            ("5.", "m"),
        ),
        *(
            ("C", "#"),
            ("C", "++"),
            ("디즈니", "+"),
            ("C", " #"),
            ("사과", "%"),
            ("n", "%"),
            ("(5)", "%"),
        ),
    ],
)
def test_marking_up_the_parts_does_not_change_a_unit(wrapper: str, number: str, unit: str) -> None:
    alone = judge(number + unit)
    space = unit[: len(unit) - len(unit.lstrip())]
    marked_unit = space + wrapper.replace("{}", unit.lstrip())
    assert judge(wrapper.replace("{}", number) + unit) == alone
    if space or "*" not in wrapper:  # 숫자나 글자 바로 뒤의 `*`는 곱하기일 수 있다
        assert judge(number + marked_unit) == alone
        assert judge(wrapper.replace("{}", number) + marked_unit) == alone


@pytest.mark.parametrize(
    ("word", "same"),
    [
        # 숫자 앞의 글자나 통화 기호를 따로 감싸도 단위가 아니다
        *(("A<b>5</b>m", "A5m"), ("$<b>10</b>m", "$10m"), ("**$** 10m", "$ 10m")),
        *(("<b>iPad</b> 5mm", "iPad 5mm"), ("iPad <b>5</b>mm", "iPad 5mm")),
        *(("5k<b>m</b>", "xkm"), ("25°<b>C</b>", "25°C"), ("1<b>0</b> km", "10 km")),
        *(("size_5cm", "5cm"), ("size_<b>5</b>cm", "5cm")),
        ("₩<b>1,000</b>", "₩1,000"),
        ("**₩**1,000", "₩1,000"),
        ("<b>$</b> <i>100</i>", "$ 100"),
    ],
)
def test_marked_up_text_around_a_unit(word: str, same: str) -> None:
    assert judge(word) == judge(same)


@pytest.mark.parametrize(
    "word",
    [
        *(
            "3 * m",
            "3*m",
            "F = 3 * m",
            "3**m",
            "3 ** m",
            "2 * l",
            "10*L",
            "3 * g",
            "2*3*m",
            "2*3 * m",
        ),
        *(
            "**F = 3*m**",
            "**F = 3 *m**",
            "*F = 3*m*",
            "(a+b)*3*m",
            "*3 * m",
            "2*m*(x)",
            "x²*3*m",
            "a * 3* m",
        ),
    ],
)
def test_a_variable_after_a_multiplication_sign_is_not_a_unit(word: str) -> None:
    # 짝이 있는 `*`만 강조 기호다
    judgment = judge(word)
    assert judgment.source is Source.ACRONYM
    assert judgment.batchim is judge(word.removesuffix("(x)").rstrip("*")[-1]).batchim


@pytest.mark.parametrize(
    ("word", "same"),
    [
        *(("총**10** km", "10 km"), ("**약 10** km", "10 km"), ("***10*** km", "10 km")),
        *(("**<b>10</b>** km", "10 km"), ("<b>**10**</b> km", "10 km"), ("(**10** km)", "10 km")),
        *(("**무게 10** kg", "10 kg"), ("10 **<b>km</b>**", "10 km"), ("**10** **km**", "10 km")),
        *(
            ("**10**km", "10km"),
            ("**25** **°C**", "25 °C"),
            ("10 **km**(킬로미터)", "10 km"),
            ("**10** % (약)", "10%"),
        ),
        ("[**10** km](https://a.example)", "10 km"),
    ],
)
def test_paired_asterisks_around_a_unit(word: str, same: str) -> None:
    assert judge(word) == judge(same)


@pytest.mark.parametrize(
    "word",
    [
        # 따옴표나 백틱으로 감싼 글자는 그 글자를 가리키는 말일 때가 많다
        *("Python 3 `m`", '버튼 2 "m"', "3 'l'", "키 1 “m”", "'10' km", "10 `km`", "~~10~~ km"),
        # `_`는 낱말을 잇는다
        *("10_m", "size_10_m", "10 _km_", "__10__ km"),
        # 인치나 피트일 수 있다
        *('27"m', "6'm", "6’ m", '27"cm', '1"m"'),
    ],
)
def test_letters_after_a_quote_or_an_underscore_are_not_a_unit(word: str) -> None:
    assert judge(word).source is Source.ACRONYM


def test_degree_sign_apart_from_the_letter_is_not_a_unit() -> None:
    assert judge("25 ° C") == judge("25° C") == estimated("시", Source.ACRONYM)


@pytest.mark.parametrize("word", ['27"%', "'50'%", "`50`%", "50 `%`", "50_%", "'C'++", "사과_%"])
def test_symbols_after_a_quote_or_an_underscore_are_not_read(word: str) -> None:
    assert judge(word) == UNKNOWN


def test_digit_after_a_unit_letter_is_a_number_after_letters() -> None:
    assert judge("84m2") == estimated("투", Source.ALNUM)


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("50%", certain("퍼센트")),
        ("99.9%", certain("퍼센트")),
        ("50 %", certain("퍼센트")),
        ("5~6%", certain("퍼센트")),
        ("수십%", certain("퍼센트")),
        ("５０％", certain("퍼센트")),
        ("0.5‰", certain("퍼밀")),
        ("45°", certain("도")),
        # '불'로도 읽는다
        ("100$", estimated("달러")),
        ("1,000₩", certain("원")),
        ("$100", estimated("달러")),
        ("$ 100", estimated("달러")),
        ("-$100", estimated("달러")),
        ("$-100", estimated("달러")),
        # 띄어 쓴 줄표는 부호가 아니다
        ("₩ -2", certain("원")),
        ("₩ - 2", certain("이")),
        ("US$100", estimated("달러")),
        ("**$**100", estimated("달러")),
        ("<b>$</b>100", estimated("달러")),
        ("$<b>12</b>.50", estimated("달러")),
        ("<b>₩</b> 1,000", certain("원")),
        ("C# 3", estimated("삼")),
        ("가격은 $1,000.50", estimated("달러")),
        ("₩1,000", certain("원")),
        ("￦１，０００", certain("원")),
        ("€5", certain("유로")),
        ("£5", certain("파운드")),
        ("¥500", certain("엔")),
        ("50¢", certain("센트")),
        # 숫자 앞의 #은 '넘버'로 읽고 숫자를 영어로 읽기도 한다
        ("#1", estimated("일")),
        ("책 #1", estimated("일")),
        ("# 3", estimated("삼")),
        ("#20", estimated("이십")),
        # 앞의 숫자에 붙은 기호인지 뒤의 숫자에 붙은 기호인지 알 수 없다
        ("100$ 200", UNKNOWN),
        ("₹100", UNKNOWN),
        # 영문 뒤의 읽는 기호
        ("C++", estimated("플러스", Source.ALNUM)),
        ("A+", estimated("플러스", Source.ALNUM)),
        ("C#", estimated("샵", Source.ALNUM)),
        ("n%", estimated("퍼센트", Source.ALNUM)),
        ("US$", estimated("달러", Source.ALNUM)),
        # 이름에 붙는 기호는 한글이나 숫자 뒤에서도 읽지 않을 때가 있다
        ("디즈니+", estimated("플러스", Source.ALNUM)),
        ("1++", estimated("플러스", Source.ALNUM)),
        ("Ｃ＋＋", estimated("플러스", Source.ALNUM)),
        # 떨어져 있으면 이름에 붙은 기호가 아니다
        ("사과 +", UNKNOWN),
        ("C #", UNKNOWN),
    ],
)
def test_symbols(word: str, expected: Judgment) -> None:
    assert judge(word) == expected


def test_grade_follows_the_readings_in_the_table() -> None:
    estimates = {unit for unit, verdict in UNITS.items() if verdict[1] is Grade.ESTIMATED}
    assert UNITS.keys() - estimates == {
        *("m", "cm", "mm", "km", "Km", "l", "ml", "mL", "cc", "cal", "kcal", "Kcal", "KCAL"),
        *("°C", "°F"),
    }
    assert all(verdict[1] is Grade.CERTAIN for verdict in SQUARED_UNITS.values())
    # 같은 단위의 두 표기는 판정이 같다
    assert UNITS["mL"] == UNITS["ml"] and UNITS["dL"] == UNITS["dl"]
    # 숫자 뒤에서도 단위가 아닌 뜻으로 흔히 쓰는 표기는 두지 않는다(3M, 5G)
    assert not UNITS.keys() & {"M", "G", "T", "px", "in"}


@pytest.mark.parametrize(
    "word", ["3.\n5", "- 3\n- 5", "3 -\n5", "1 /\n5", "10 :\n05", "3.\r\n5", "3. \n 5", "3.\u20285"]
)
def test_a_number_is_not_joined_across_lines(word: str) -> None:
    assert judge(word) == certain("오")


@pytest.mark.parametrize(
    "word",
    [
        # 범위의 앞이 연-월-일, 월-일, 연-월이거나 일 뒤에 점이나 요일이 있다
        *("2024. 12. 24.(화) ~ 25.(수)", "2024. 12. 24 ~ 25", "2024. 12. 24. ~ 25.", "24.(화)~25."),
        *("2024-12-24 ~ 25", "2024.12.24 ~ 25", "2024/12/24 ~ 25", "12/24 ~ 25", "12-24 ~ 25"),
        *("24.12.24 ~ 25", "12.24. ~ 25", "2024.12. ~ 25"),
        # 앞에 ASCII가 아닌 숫자가 붙어도 연.월은 연.월이다
        *("❶2024.12 ~ 25", "²2024.12 ~ 25", "⓵2024.12 ~ 25", "٣2024.12 ~ 25", "❶2024.11 ~ 3"),
        *("12. 24 ~ 25", "2024. 11 ~ 12", "2024.11 ~ 12", "24. ~ 25", "2024-12-24 \u223c 25"),
        *(
            "2024.12.24 ~ 12.26",
            "2024. 12. 24. - 25.",
            "2024-12-24 - 25",
            "행사 1. 2024. 12. 24 ~ 25",
        ),
        *("2024-12-24(화) ~ 25(수)", "2024-12-24 \u301c 25", "2024-12-24 ～ 25"),
    ],
)
def test_the_end_of_a_range_of_dates_is_not_read(word: str) -> None:
    assert judge(word) == UNKNOWN


@pytest.mark.parametrize(
    ("word", "reading"),
    [
        *(("3 ~ 5", "오"), ("10 ~ 20", "이십"), ("1,000 ~ 2,000", "이천"), ("1.5 ~ 2", "이")),
        *(("3.5 ~ 4.5", "오"), ("12.24 ~ 25", "오"), ("2024 ~ 25", "오"), ("3 \u301c 5", "오")),
        *(("010-1234-5678 ~ 9", "구"), ("1.2.3 ~ 4", "사"), ("5. ~ 100", "백"), ("5. ~ 32", "이")),
        *(
            ("12/24 ~ 100", "백"),
            ("2024-12-24 ~ 32", "이"),
            ("점수 3 5 ~ 7", "칠"),
            ("100 - 50", "오십"),
        ),
        *(("2024-12-24 -1", "일"), ("10.10.10.5 ~ 9", "구")),
        *(("사과(도서) ~ 3", "삼"), ("요금(월) - 30", "삼십"), ("2024. 12. 24.\n~ 25", "오")),
        # 줄표는 뺄셈일 수 있다. 월/일이면 틀린다(docs/unresolved.md에 적었다).
        # 요일 글자로 끝나는 괄호 뒤라도 날이 될 수 없는 수면 날짜가 아니다
        *(("12/24 - 25", "오"), ("요금(평일) ~ 100", "백")),
        # 앞의 글이 남았거나 없는 것, 점을 잇달아 적은 것
        *(("가격 1.5 ~ 2", "이"), (") ~ 3", "삼"), ("1..2 ~ 3", "삼"), ("2024..12 ~ 3", "삼")),
    ],
)
def test_the_end_of_other_ranges_is_read_for_sure(word: str, reading: str) -> None:
    assert judge(word) == certain(reading)


@pytest.mark.parametrize(
    ("word", "reading"),
    [
        ("24.<br>1,000", "천"),
        ("3.<BR/>5", "오"),
        ("12<br />24", "이십사"),
        ("2024-12-24<br>~ 25", "오"),
        # 태그 안쪽에서 줄을 바꾼 것
        ("3. <b>\n5</b>", "오"),
    ],
)
def test_a_number_is_not_joined_across_a_br_tag(word: str, reading: str) -> None:
    assert judge(word) == certain(reading)


def test_uppercase_tag_with_an_attribute_is_a_tag() -> None:
    assert judge('MP<A HREF="/x">3</A>') == judge("MP<Mark class=x>3</Mark>") == judge("MP3")


def test_tags_that_only_start_like_br_or_sup() -> None:
    assert judge("12. <breadcrumb>24</breadcrumb>") == judge("12. 24") == UNKNOWN
    assert judge("사과<support>3</support>") == judge("사과3") == certain("삼")


def test_format_does_not_join_numbers_across_lines() -> None:
    assert format("- {}\n- {:은}", 3, 5) == "- 3\n- 5는"
    assert format("총 {}.\n{:은} 남았다", 10, 5) == "총 10.\n5는 남았다"


@pytest.mark.parametrize("tag", ["<SUP>", "<sup\tclass='a'>", "<sub\nid='x'>", "<Sup class='a'>"])
def test_a_number_in_a_script_tag_is_not_read(tag: str) -> None:
    for before in ("5", "x", "사과"):
        assert judge(f"{before}{tag}2</sup>") == UNKNOWN


def test_date_with_a_space_on_both_sides_of_the_point() -> None:
    assert judge("2024 . 12 . 24") == judge("12 . 24") == UNKNOWN


def test_label_with_a_colon_before_a_number() -> None:
    assert format("Q1: {:은}", 100) == "Q1: 100은"


CURRENCY_ENTITIES = [
    *(("&pound;", "£"), ("&euro;", "€"), ("&yen;", "¥"), ("&dollar;", "$"), ("&#36;", "$")),
    *(("&#8361;", "₩"), ("&#x20A9;", "₩"), ("&#8364;", "€"), ("&#xffe6;", "￦"), ("&#8377;", "₹")),
]


@pytest.mark.parametrize(("entity", "symbol"), CURRENCY_ENTITIES)
@pytest.mark.parametrize(
    "form",
    [
        *("{}100", "{} 1,000", "<b>{}</b>100", "{}-100", "가격 {}5.50", "({}100)", "{}10m"),
        *("100{}", "1,000 {}", "<b>100</b>{}", "US{}", "{}", "사과 {}", "{}책", "공지{}[사과]"),
    ],
)
def test_currency_entity_is_read_like_its_symbol(form: str, entity: str, symbol: str) -> None:
    assert judge(form.replace("{}", entity)) == judge(form.replace("{}", symbol))


def test_currency_entity_stays_in_the_chunk() -> None:
    # 콜백에는 기호를 직접 적었을 때처럼 엔티티가 붙은 낱말을 넘긴다
    asked: list[str] = []
    ko = Eunneun(resolver=asked.append)
    for word in ("책 £東京", "책 &pound;東京", "책 &quot;東京"):
        ko.judge(word)
    assert asked == ["£東京", "&pound;東京", "東京"]


def test_currency_entities_before_a_number() -> None:
    assert attach("&pound;50", "은/는") == "&pound;50는"
    assert attach("&#8361;1,000", "은/는") == "&#8361;1,000은"
    assert judge("50&cent;") == certain("센트")


@pytest.mark.parametrize(
    "word",
    [
        *("&curren;100", "caf&eacute;3", "caf&eacute; 3", "&Omega; 3", "&unknown;3", "A&amp;3"),
        *("<b>&alpha;</b> 3", "&#233; 3", "&#44032;3"),
    ],
)
def test_number_after_an_unknown_entity_is_not_read(word: str) -> None:
    assert judge(word) == UNKNOWN


@pytest.mark.parametrize(
    ("word", "same"),
    [("AT&T; 3", "AT&T, 3"), ("책; 3", "책, 3"), ("&; 3", "3"), ("&amp;책 3", "책 3")],
)
def test_number_after_a_semicolon_that_is_not_an_entity(word: str, same: str) -> None:
    assert judge(word) == judge(same) != UNKNOWN


@pytest.mark.parametrize("tag", ['<a title="사과">', "<a href='/물' title='책'>", "<!-- 사과 -->"])
@pytest.mark.parametrize(
    "form",
    ["MP{}3", "2024. 12. {}24.", "A{}5</a>m", "${}10", "사과{}3", "사과 MP {}3", "{}3", "10{} km"],
)
def test_hangul_in_a_tag_before_a_number_is_not_read(form: str, tag: str) -> None:
    assert judge(form.replace("{}", tag)) == judge(form.replace("{}", "<a>"))


def test_greater_than_sign_after_a_tag_is_not_the_end_of_a_tag() -> None:
    assert judge("<b>MP</b> 사과 > 3") == judge("사과 > 3") == certain("삼")
    assert judge("<b>2</b> x > 3") == judge("x > 3") == estimated("삼", Source.ALNUM)


def test_number_after_letters_and_a_number_in_brackets_is_estimated() -> None:
    for word in ("Level (1) 3", "f(2) 3", "Level (2024) 3"):
        assert judge(word) == estimated("삼", Source.ALNUM)
    for word in ("사과(1) 3", "(1) 3", "1) 3", "Level (1), 3"):
        assert judge(word) == certain("삼")


def test_josa_after_a_unit() -> None:
    assert attach("10kg", "으로/로") == "10kg으로"
    assert attach("100%", "이에요/예요") == "100%예요"
    assert attach("₩1,000", "을/를") == "₩1,000을"
    assert attach("0.5‰", "으로/로") == "0.5‰로"


# ── 영문 토큰의 경계 ────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "token"),
    [
        ("Galaxy", "Galaxy"),
        ("삼성 Galaxy", "Galaxy"),
        ("한글English", "English"),
        ("\u1100\u1161T", "T"),  # NFD '가' 뒤
        ("São Paulo", "Paulo"),
        ("東京Tower", "Tower"),
        ("Node.js", "js"),
        ("Wi-Fi", "Fi"),
        ("10kg", "kg"),
        ("α-beta", "beta"),
        # ASCII가 아닌 로마자나 결합 부호와 한 낱말이면 영어로 읽지 않는다
        ("Nguyễn", None),
        ("Zürich", None),
        ("Pokémon", None),
        ("Poke\u0301mon", None),
        ("αbeta", None),
        # 너무 길어서 시작을 알 수 없다
        ("a" * 120, None),
    ],
)
def test_english_token(text: str, token: str | None) -> None:
    start = english_start(text)
    assert (text[start:] if start >= 0 else None) == token
