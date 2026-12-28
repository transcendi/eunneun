"""숫자, 단위, 읽는 기호의 끝소리. 숫자는 한자어 수사로 읽는다. 전각·호환 문자를 푼 글을 받는다."""

from __future__ import annotations

from unicodedata import category

from ._english import read_after_letters
from ._hangul import hangul_final, is_jamo
from ._skipping import MAX_NUMBER, is_silent
from ._types import UNKNOWN, UNREADABLE, Grade, Source, Verdict

# ── 발음 표 ─────────────────────────────────────────────────────────────────
# 흔히 읽는 법을 전부 적는다. 끝소리가 모두 같으면 확실, 갈리면 추정이고 첫 번째 것으로 읽는다.


def _table(readings: dict[str, tuple[str, ...]]) -> dict[str, Verdict]:
    table: dict[str, Verdict] = {}
    for symbol, names in readings.items():
        finals = [hangul_final(name) for name in names]
        grade = Grade.CERTAIN if len(set(finals)) == 1 else Grade.ESTIMATED
        table[symbol] = (finals[0], grade, Source.NUMBER)
    return table


# 숫자 뒤에 붙는 영문 단위. 대문자가 든 단위(L, GB)는 영어 토큰이라 여기에 두지 않는다
UNITS = _table(
    {
        "m": ("미터",),
        "cm": ("센티미터", "센티"),
        "mm": ("밀리미터", "밀리"),
        "km": ("킬로미터", "킬로"),
        "g": ("그램", "지"),  # 5g은 이동 통신 세대이기도 하다
        "mg": ("밀리그램", "밀리"),
        "kg": ("킬로그램", "킬로"),
        "t": ("톤", "티"),  # 5t는 두께이기도 하다
        "l": ("리터",),
        "ml": ("밀리리터", "밀리"),
        "cc": ("시시",),
        "cal": ("칼로리",),
        "kcal": ("킬로칼로리", "칼로리"),
        "°C": ("도", "도 씨"),
        "°F": ("도", "도 에프"),
    }
)
# 한 글자로 된 호환 단위 문자(㎡)를 풀었을 때만 쓰는 단위. ASCII로 적은 m2는 영문+숫자다
SQUARED_UNITS = _table(
    {
        "m2": ("제곱미터", "평방미터"),
        "cm2": ("제곱센티미터", "제곱센티"),
        "mm2": ("제곱밀리미터", "제곱밀리"),
        "km2": ("제곱킬로미터", "제곱킬로"),
        "m3": ("세제곱미터", "입방미터"),
        "cm3": ("세제곱센티미터", "시시"),
    }
)
# 숫자 뒤에 붙는 기호
_UNIT_SYMBOLS = _table(
    {
        "%": ("퍼센트", "프로"),
        "‰": ("퍼밀", "프로밀"),
        "°": ("도",),
        "$": ("달러", "불"),
        "₩": ("원",),
        "€": ("유로",),
        "£": ("파운드",),
        "¥": ("엔", "위안"),
        "¢": ("센트",),
    }
)
# 숫자 앞에 적고 뒤에서 읽는 기호($100 → 백 달러)
_PREFIX_SYMBOLS = frozenset("$₩€£¥")
# 이름에 붙는 기호. 읽지 않거나 달리 읽을 때가 있어서 언제나 추정이다
_NAME_SYMBOLS: dict[str, Verdict] = {
    symbol: (hangul_final(name), Grade.ESTIMATED, Source.ALNUM)
    for symbol, name in {"+": "플러스", "#": "샵", "&": "앤드"}.items()
}
SYMBOLS = frozenset((*_UNIT_SYMBOLS, *_NAME_SYMBOLS))

# ── 숫자 ────────────────────────────────────────────────────────────────────

DIGITS = "0123456789"
_NUMBER_CHARS = DIGITS + ",.+-"
# 자리 이름의 끝소리: 영 일 이 삼 사 오 육 칠 팔 구
_DIGIT_FINALS = tuple(hangul_final(name) for name in "영일이삼사오육칠팔구")
# 끝에 붙은 0의 개수 → 마지막에 읽는 단위의 끝소리. 만부터는 네 자리마다 바뀐다
_ZERO_FINALS = tuple(
    hangul_final(name)
    for name in "영십백천" + "".join(unit * 4 for unit in "만억조경해자양구간정재극")
)


def read_number(text: str, is_number: bool = False) -> Verdict:
    """숫자로 끝나는 글. `is_number`는 수 타입의 값일 때 참이다. 연.월(`2024.12`)로 보지 않는다."""
    before = text.rstrip(_NUMBER_CHARS)
    number = text[len(before) :].lstrip(",.+-")
    if len(number) > MAX_NUMBER:
        return UNREADABLE
    final = _number_final(number)
    if final == UNKNOWN:
        return UNREADABLE
    before = text[: len(text) - len(number)]
    letters = _letters_end(before)
    if letters >= 0:
        return read_after_letters(before[:letters], number, final)
    if before:
        lead, gap = _split_gap(before)
        if gap.count("^") == 1 or _continues_number(lead, gap, number):
            return UNREADABLE  # 지수와 첨자(x^2)거나 앞의 숫자와 이어진다
    plain = final, Grade.CERTAIN, Source.NUMBER
    verdict = _read_after(before, plain)
    if verdict is plain and not is_number and _is_year_month(number):
        return UNREADABLE
    return verdict


def _number_final(number: str) -> int:
    """숫자로 시작하고 끝나는 토큰의 끝소리. 아래에 적은 꼴이 아니면 UNKNOWN이다."""
    by_digit = _DIGIT_FINALS[int(number[-1])]
    if "-" in number:
        # 하이픈으로 이어진 묶음(전화번호)은 한 자리씩 읽는다
        groups = number.split("-")
        if not all(group.isdigit() for group in groups) or _is_date(groups):
            return UNKNOWN
        return by_digit
    whole, point, fraction = number.partition(".")
    if "," in whole:
        head, *groups = whole.split(",")
        if len(head) > 3 or head[0] == "0" or any(len(group) != 3 for group in groups):
            return UNKNOWN
        whole = whole.replace(",", "")
    if not whole.isdigit() or (point and not fraction.isdigit()):
        return UNKNOWN
    if point or whole[0] == "0":
        # 소수점 아래와 0으로 시작하는 숫자도 한 자리씩 읽는다
        return by_digit
    zeros = len(whole) - len(whole.rstrip("0"))
    if not zeros:
        return by_digit
    return _ZERO_FINALS[zeros] if zeros < len(_ZERO_FINALS) else UNKNOWN


def _is_date(groups: list[str]) -> bool:
    """날짜의 꼴(연-월, 연-월-일, 월-일)인가. '이십사일'처럼 붙여 읽으면 끝소리가 달라진다."""
    year, month, *days = groups
    if not days and len(year) <= 2 and len(month) <= 2:
        # 연도 없이 적은 월-일일 수 있다(12-24). 범위나 번호와 꼴이 같아서 어느 쪽인지 알 수 없다
        return 1 <= int(year) <= 12 and 1 <= int(month) <= 31
    if len(year) != 4 and not (len(year) == 2 and days):
        return False
    if len(days) > 1 or any(len(group) > 2 for group in (month, *days)):
        return False
    return 1 <= int(month) <= 12 and all(1 <= int(day) <= 31 for day in days)


def _is_year_month(number: str) -> bool:
    """소수가 아니라 연.월일 수 있는 꼴(`2024.12`)인가. 1900 ~ 2099년의 두 자리 월만 본다."""
    return (
        len(number) == 7
        and number[4] == "."
        and number[:2] in ("19", "20")
        and "01" <= number[5:] <= "12"
    )


def _split_gap(before: str) -> tuple[str, str]:
    """숫자 앞의 글을 (글자나 숫자로 끝나는 글, 그 뒤에 낀 기호와 공백)으로 나눈다.

    이어진 공백은 하나로 줄이고, 하이픈과 대시는 전부 `-`로 적는다. HTML 태그는 빼는데, 첨자의 여는
    태그(`<sup>`, `<sub>`)는 `^`로 적는다.
    """
    gap = ""
    while before and not before[-1].isalnum():
        char = before[-1]
        if char.isspace():
            before = before.rstrip()
            gap = " " + gap
            continue
        if char == ">":
            opening = before.rfind("<")
            tag = before[opening + 1 : -1] if opening >= 0 else ""
            if _is_tag(tag):
                before = before[:opening]
                if tag[:3].lower() in ("sup", "sub") and not tag[3:4].isalpha():
                    gap = "^" + gap
                continue
        before = before[:-1]
        gap = ("-" if category(char) == "Pd" else char) + gap
    return before, gap


def _is_tag(content: str) -> bool:
    """`<`와 `>` 사이가 HTML 태그나 주석인가."""
    first = content[:1]
    return first in ("/", "!") or (first.isascii() and first.isalpha())


def _continues_number(lead: str, gap: str, number: str) -> bool:
    """앞의 숫자와 이어서 읽는 꼴인가. 띄어 쓴 분수(`1 / 2`), 시각(`10 : 31`), 날짜(`12. 24`)다.

    띄어 쓴 연산 기호(`2 + 3`)와 범위 표시(`10 ~ 20`)는 뒤의 수를 그대로 읽으므로 넣지 않는다.
    """
    previous = lead[len(lead.rstrip(DIGITS)) :]
    if not previous:
        return False
    if gap.rstrip()[-1:] in tuple("/:\u2044\u2215\u2236"):
        return True
    # 바로 앞의 숫자와 월-일이나 연-월의 꼴이면 그 앞의 연도는 볼 것 없이 날짜다
    if gap in (". ", " . "):
        return _is_date([previous, *number.split(".")])
    if gap in ("- ", " - "):
        return _is_date([previous, number])
    # 날짜의 범위(12. 24. ~ 25)
    return gap in (".~", ". ~", ".~ ", ". ~ ") and len(number) <= 2


def _letters_end(before: str) -> int:
    """숫자 앞의 글에서 한글이 아닌 글자가 끝나는 자리. 그런 글자 뒤의 숫자가 아니면 -1이다.

    숫자 바로 앞이나 공백·`.`·`-`·`_`·`+` 하나를 둔 앞을 본다(`MP3`, `Level 3`, `No.1`, `F-16`).
    """
    if _is_foreign(before[-1:]):
        return len(before)
    if not (before[-1:].isspace() or before[-1:] in tuple(".-_+")):
        return -1
    if before[-2:-1] == "." and before[-1:].isspace():
        # 점을 찍고 띄어 쓴 꼴(No. 1)
        return len(before) - 2 if _is_foreign(before[-3:-2]) else -1
    return len(before) - 1 if _is_foreign(before[-2:-1]) else -1


def _is_foreign(char: str) -> bool:
    """한글이 아닌 글자나 결합 부호, 풀지 않은 숫자(`Ⅲ`, `²`)인가."""
    if char.isascii():
        return char.isalpha()
    if "가" <= char <= "힣" or is_jamo(char):
        return False
    # 이 Python의 유니코드 표에 없는 글자(Cn)도 글자로 본다
    kind = category(char)[0]
    return kind in "LMN" or (kind == "C" and not is_silent(char))


def _read_after(before: str, number: Verdict) -> Verdict:
    """숫자 앞의 기호까지 본 판정. 통화 기호면 기호를 읽고, 다른 숫자에 이어진 꼴이면 모름이다."""
    lead = before.rstrip("+-")
    if lead[-1:].isspace():
        lead = lead[:-1]
    symbol, previous = lead[-1:], lead[-2:-1]
    if symbol in _PREFIX_SYMBOLS:
        return UNREADABLE if previous.isdigit() else _UNIT_SYMBOLS[symbol]
    if symbol and category(symbol) == "Sc":
        return UNREADABLE
    if symbol == "#":
        return number[0], Grade.ESTIMATED, number[2]  # '넘버원'으로도 읽는다
    # 1/2, 10:30, 1.2.3처럼 확실하게 읽는 꼴로 열거하지 않은 것
    joined = before[-1:] and not (before[-1:].isalnum() or before[-1:].isspace())
    return UNREADABLE if joined and before[-2:-1].isdigit() else number


# ── 단위와 기호 ─────────────────────────────────────────────────────────────


def read_unit(before: str, unit: str) -> Verdict | None:
    """숫자 바로 뒤나 공백 하나 뒤의 영문 단위. 그런 꼴이 아니면 None."""
    if before[-1:] == "°":
        before, unit = before[:-1], "°" + unit
    verdict = UNITS.get(unit)
    if verdict is None:
        return None
    if before[-1:].isspace():
        before = before[:-1]
    head = before.rstrip(_NUMBER_CHARS)
    if head == before or not before[-1:].isdigit():
        return None
    # A5m, $10m의 m은 단위가 아니다
    lead = head.rstrip()[-1:]
    if _is_foreign(head[-1:]) or (lead and category(lead) == "Sc"):
        return None
    return verdict


def read_symbol(text: str) -> Verdict:
    """읽는 기호로 끝나는 글. 기호 앞에 글자나 숫자가 없으면 기호만 있는 것이라 읽지 않는다."""
    symbol = text[-1]
    before = text.rstrip(symbol)
    verdict = _NAME_SYMBOLS.get(symbol)
    if verdict is None:
        verdict = _UNIT_SYMBOLS[symbol]
        if before[-1:].isspace():
            before = before[:-1]
        if _is_foreign(before[-1:]):
            verdict = verdict[0], Grade.ESTIMATED, Source.ALNUM
    return verdict if before[-1:].isalnum() else UNREADABLE
