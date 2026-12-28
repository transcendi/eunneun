"""숫자, 단위, 읽는 기호의 끝소리. 숫자는 한자어 수사로 읽는다. 전각·호환 문자를 푼 글을 받는다."""

from __future__ import annotations

from unicodedata import category

from ._english import read_after_letters
from ._hangul import hangul_batchim, is_jamo
from ._skipping import CUT, LOOKBACK, MAX_NUMBER, find_entity, is_silent, is_tag
from ._types import UNKNOWN, UNREADABLE, Grade, Source, Verdict

# ── 발음 표 ─────────────────────────────────────────────────────────────────
# 흔히 읽는 법을 전부 적는다. 끝소리가 모두 같으면 확실, 갈리면 추정이고 첫 번째 것으로 읽는다.


def _table(readings: dict[str, tuple[str, ...]]) -> dict[str, Verdict]:
    table: dict[str, Verdict] = {}
    for symbol, names in readings.items():
        batchims = [hangul_batchim(name) for name in names]
        grade = Grade.CERTAIN if len(set(batchims)) == 1 else Grade.ESTIMATED
        table[symbol] = (batchims[0], grade, Source.NUMBER)
    return table


# 숫자 뒤에 붙는 영문 단위. 적힌 그대로 맞춘다. 대문자가 든 것은 표준 표기(dB)와 흔히 쓰는 것(KG)만
# 두고, 글자로 읽을 때와 끝소리가 같은 것(GB, Hz)은 두지 않는다. M(3M, 백만), G(5G), T, px, in은
# 숫자 뒤에서도 뜻이나 읽는 법이 갈려서 영어 토큰으로 읽는다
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
        "dl": ("데시리터", "디엘"),
        "nm": ("나노미터", "나노", "엔엠"),
        "um": ("마이크로미터", "마이크론", "유엠"),
        "sec": ("초", "섹"),
        "cc": ("시시",),
        "cal": ("칼로리",),
        "kcal": ("킬로칼로리", "칼로리"),
        "mL": ("밀리리터", "밀리"),  # ml의 표준 표기다. ml과 같게 둔다
        "dL": ("데시리터", "디엘"),
        "L": ("리터", "엘"),
        "ML": ("밀리리터", "엠엘"),
        "Km": ("킬로미터", "킬로"),
        "KM": ("킬로미터", "케이엠"),
        "CM": ("센티미터", "시엠"),
        "MM": ("밀리미터", "엠엠"),
        "Kg": ("킬로그램", "킬로"),
        "KG": ("킬로그램", "킬로", "케이지"),
        "MG": ("밀리그램", "엠지"),
        "Kcal": ("킬로칼로리", "칼로리"),
        "KCAL": ("킬로칼로리", "칼로리"),
        "dB": ("데시벨", "디비"),
        "Pa": ("파스칼", "피에이"),
        "hPa": ("헥토파스칼", "에이치피에이"),
        "kPa": ("킬로파스칼", "케이피에이"),
        "MPa": ("메가파스칼", "엠피에이"),
        "GPa": ("기가파스칼", "지피에이"),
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
    symbol: (hangul_batchim(name), Grade.ESTIMATED, Source.ALNUM)
    for symbol, name in {"+": "플러스", "#": "샵", "&": "앤드"}.items()
}
SYMBOLS = frozenset((*_UNIT_SYMBOLS, *_NAME_SYMBOLS))

# 글에 흔히 쓰는 HTML 요소의 대문자 이름
_UPPERCASE_TAGS = frozenset(
    (
        *("A", "B", "BIG", "CODE", "DEL", "EM", "FONT", "I", "INS", "MARK", "S", "SMALL", "SPAN"),
        *("STRONG", "TT", "U", "BR", "DIV", "HR", "P", "H1", "H2", "H3", "H4", "H5", "H6"),
        *("DD", "DT", "LI", "OL", "UL", "TD", "TH", "TR"),
    )
)
# 띄어 쓴 두 수를 이어서 읽게 하는 기호. 분수, 시각, 날짜의 구분자다
_JOINING_MARKS = frozenset("/\u2044\u2215:\u2236.-")
_WEEKDAYS = frozenset("월화수목금토일")
# 숫자와 앞 글자 사이에 있어도 없는 것으로 보는 글자. 따옴표와 강조 기호, 제어 문자다
_WRAPPERS = frozenset((*"\"'*_`", *map(chr, range(0x20)), "\x7f"))
# ASCII 밖에서는 따옴표와 낫표, 겹화살괄호, 제어 문자의 범주로 본다
_WRAPPER_CATEGORIES = frozenset(("Pi", "Pf", "Ps", "Pe", "Cc"))

# ── 숫자 ────────────────────────────────────────────────────────────────────

DIGITS = "0123456789"
_DIGIT_SET = frozenset(DIGITS)  # 빈 문자열이 들지 않는다
_NUMBER_CHARS = DIGITS + ",.+-"
# 자리 이름의 끝소리: 영 일 이 삼 사 오 육 칠 팔 구
_DIGIT_BATCHIMS = tuple(hangul_batchim(name) for name in "영일이삼사오육칠팔구")
# 끝에 붙은 0의 개수 → 마지막에 읽는 단위의 끝소리. 만부터는 네 자리마다 바뀐다
_ZERO_BATCHIMS = tuple(
    hangul_batchim(name)
    for name in "영십백천" + "".join(unit * 4 for unit in "만억조경해자양구간정재극")
)


def read_number(text: str, is_number: bool = False) -> Verdict:
    """숫자로 끝나는 글. `is_number`는 수 타입의 값일 때 참이다. 연.월(`2024.12`)로 보지 않는다."""
    before = text.rstrip(_NUMBER_CHARS)
    number = text[len(before) :].lstrip(",.+-")
    if len(number) > MAX_NUMBER:
        return UNREADABLE
    batchim = _number_batchim(number)
    if batchim == UNKNOWN:
        return UNREADABLE
    # 점이 둘 이상이면 버전 번호다(1.2.3). 한 자리씩 읽는 것이 보통이지만 확실하지는 않다
    grade = Grade.ESTIMATED if number.count(".") > 1 else Grade.CERTAIN
    verdict = batchim, grade, Source.NUMBER
    before = text[: len(text) - len(number)]
    if before:
        after = _read_after(before, number, verdict, is_number)
        if after is not verdict:
            return after
    return UNREADABLE if not is_number and _is_year_month(number) else verdict


def _number_batchim(number: str) -> int:
    """숫자로 시작하고 끝나는 토큰의 끝소리. 아래에 적은 꼴이 아니면 UNKNOWN이다."""
    by_digit = _DIGIT_BATCHIMS[int(number[-1])]
    whole = number
    if not number.isdigit():
        if "-" in number:
            # 하이픈으로 이어진 묶음(전화번호)은 한 자리씩 읽는다
            groups = number.split("-")
            if not all(group.isdigit() for group in groups) or _is_date(groups):
                return UNKNOWN
            return by_digit
        whole, point, fraction = number.partition(".")
        if "." in fraction:
            # 버전 번호. 끝 묶음이 두 자리 이상이면 읽는 법이 갈린다(1.2.10)
            groups = number.split(".")
            if not all(group.isdigit() for group in groups) or _is_date(groups):
                return UNKNOWN
            return by_digit if len(groups[-1]) == 1 else UNKNOWN
        if "," in whole:
            written, whole = whole, whole.replace(",", "")
            if not whole.isdigit() or f"{int(whole):,}" != written:
                return UNKNOWN  # 세 자리씩 묶은 것이 아니다
        if not whole.isdigit() or (point and not fraction.isdigit()):
            return UNKNOWN
        if point:
            return by_digit  # 소수점 아래는 한 자리씩 읽는다
    if whole[0] == "0":
        return by_digit  # 0으로 시작하는 숫자도 한 자리씩 읽는다
    zeros = len(whole) - len(whole.rstrip("0"))
    if not zeros:
        return by_digit
    return _ZERO_BATCHIMS[zeros] if zeros < len(_ZERO_BATCHIMS) else UNKNOWN


def _is_date(groups: list[str]) -> bool:
    """날짜의 꼴(연-월, 연-월-일, 월-일)인가. '이십사일'처럼 붙여 읽으면 끝소리가 달라진다."""
    year, month, *days = groups
    if not days and len(year) <= 2 and len(month) <= 2:
        # 연도 없이 적은 월-일일 수 있다(12-24). 범위나 번호와 꼴이 같아서 어느 쪽인지 알 수 없다
        return 1 <= int(year) <= 12 and 1 <= int(month) <= 31
    if len(year) not in (2, 4) or len(days) > 1 or any(len(group) > 2 for group in (month, *days)):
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


def _read_after(before: str, number: str, verdict: Verdict, is_number: bool) -> Verdict:
    """숫자 앞의 글까지 본 판정. 앞의 글이 읽는 법을 바꾸지 않으면 `verdict`를 그대로 돌려준다."""
    if before[-1].isascii() and before[-1].isalpha():
        return read_after_letters(before, number, verdict[0])  # 가장 흔한 꼴(MP3)
    lead, gap = _split_gap(before)
    last, marks = lead[-1:], gap.strip()
    if last == CUT:
        return UNREADABLE
    if marks and (len(marks) > 1 or marks in "^;"):
        if marks.count("^") == 1:
            return UNREADABLE  # 지수와 첨자(x^2). 둘이면 웃는 표정(^^)이다
        if before[len(lead)] == ";" and find_entity(before, len(lead), 0)[0] >= 0:
            return UNREADABLE  # 무엇인지 모르는 엔티티(caf&eacute; 3). 앞의 글자를 알 수 없다
        if marks[:2] == "**" and last and not "가" <= last <= "힣":
            return UNREADABLE  # 거듭제곱 연산자(2 ** 3). 강조 기호이면 숫자에 붙여 쓴다
    if last.isdigit():
        if last in DIGITS and gap in (".", ",", "-") and gap in before[len(lead) :]:
            # 태그나 강조 기호로 나뉜 한 숫자(<b>3</b>.14). 이어 붙여 읽는다
            return read_number(lead + gap + number, is_number)
        # 1/2, 10:30처럼 확실하게 읽는 꼴로 열거하지 않은 것. 태그만 끼었으면 읽는 법이 같다
        joined = not (" " in gap or "\n" in gap) and (marks or before[-1] != ">")
        if joined or _continues_number(lead, gap, number) or _ends_date_range(lead, gap, number):
            return UNREADABLE
        if marks == ")" and _is_foreign(lead.rpartition("(")[0].rstrip()[-1:]):
            return verdict[0], Grade.ESTIMATED, Source.ALNUM  # Level (1) 3. 영문 뒤의 숫자다
        if last in DIGITS:
            return verdict
    if last in _WEEKDAYS and marks[:1] == ")" and marks[-1] == "~" and _is_day(number):
        return UNREADABLE  # 24.(화) ~ 25. 요일 앞의 한글까지만 남은 글이라 날짜는 보지 못한다
    if not last or "가" <= last <= "힣":
        return verdict
    is_currency = category(last) == "Sc"
    if not is_currency and last != "#" and not _is_foreign(last):
        return verdict
    if marks[-1:] in (",", ";") or marks[-2:] == "..":
        return verdict  # 끊어 읽는다(Apple, 3)
    if last == "#":
        return verdict[0], Grade.ESTIMATED, verdict[2]  # '넘버원'으로도 읽는다
    if is_currency:
        if gap.lstrip().strip("+-"):
            return verdict
        # 통화 기호 뒤의 숫자($100, $ 100, $-100)는 기호를 읽는다
        is_amount = verdict[1] is Grade.CERTAIN and not lead[-2:-1].isdigit()
        return _UNIT_SYMBOLS[last] if is_amount and last in _PREFIX_SYMBOLS else UNREADABLE
    # 이름과 번호를 잇거나 이름의 일부인 기호(Level - 3, HTTP/3, C++ 3, Yahoo! 3)
    if marks in ("", ".", "-") or (not gap[0].isspace() and marks in ("+", "++", "/", "!")):
        return read_after_letters(lead, number, verdict[0])
    return verdict[0], Grade.ESTIMATED, Source.ALNUM


def _split_gap(before: str) -> tuple[str, str]:
    """숫자 앞의 글을 (소리 나는 글자로 끝나는 글, 그 뒤에 낀 기호와 공백)으로 나눈다.

    따옴표, 강조 기호, HTML 태그는 뺀다. 첨자의 여는 태그(`<sup>`, `<sub>`)만 `^`로 적는다. 이어진
    공백은 하나로 줄이고, 줄바꿈과 `<br>`은 `\\n`으로 적는다. 하이픈과 대시는 전부 `-`로,
    물결표는 `~`로 적는다. 양쪽을 띄어 쓴 `**`는 강조 기호가 아니므로 남긴다.
    """
    gap = ""
    while before:
        char = before[-1]
        if char.isalnum() or char == "#":
            break
        if char.isspace():
            rest = before.rstrip()
            space = before[len(rest) :]
            has_break = gap[:1] == "\n" or (space != " " and space.splitlines() != [space])
            gap = ("\n" if has_break else " ") + gap.lstrip()
            before = rest
            continue
        if char == ">":
            opening = before.rfind("<")
            if _is_cut_tag(before, opening):
                return CUT, gap
            tag = before[opening + 1 : -1] if opening >= 0 else ""
            if _is_script(tag):
                gap = "^" + gap
                before = before[:opening]
                continue
            if _is_markup(tag):
                if tag[:2].lower() == "br" and not tag[2:3].isalpha():
                    gap = "\n" + gap.lstrip()
                before = before[:opening]
                continue
        if char.isascii():
            if char == "$":
                break
            before = before[:-1]
            if char not in _WRAPPERS:
                gap = char + gap
            elif char == "*" and gap[:1] == " " and before[-2:] == " *":
                gap = "**" + gap  # 띄어 쓴 거듭제곱 연산자(2 ** 3)
                before = before[:-1]
            continue
        kind = category(char)
        if kind == "Sc" or _is_foreign(char):
            break
        before = before[:-1]
        if kind not in _WRAPPER_CATEGORIES:
            gap = ("~" if char in "∼〜" else "-" if kind == "Pd" else char) + gap
    if len(gap) > 1:
        gap = gap.replace("~~", "").replace("||", "")  # 가린 글과 지운 글의 표시
    return before, gap


def _is_cut_tag(before: str, opening: int) -> bool:
    """`>`로 끝나는 `before`가 처음이 잘린 태그인가. `opening`은 `<`의 자리다."""
    return opening < 0 and before[0] == CUT and not before[-2].isspace()


def _is_script(content: str) -> bool:
    """`<`와 `>` 사이가 첨자의 여는 태그(`<sup>`, `<sub class="n">`)인가."""
    return content[:3].lower() in ("sup", "sub") and (len(content) == 3 or content[3].isspace())


def _is_markup(content: str) -> bool:
    """`<`와 `>` 사이가 제목이 아니라 숫자나 글자를 감싼 HTML 태그나 주석인가.

    건너뛰기의 `_is_group`과 달리 뒤에 닫는 태그가 있는지 보지 않는다. 숫자 앞의 글만 받으므로
    `MP<b>3</b>`의 `</b>`는 보이지 않는다. 대신 이름을 적은 모양으로 정한다. 대문자가 든 이름은
    홑화살괄호로 감싼 제목(`<Titanic>`)일 수 있어서, 글에 흔히 쓰는 요소의 이름을 전부 대문자로 적은
    것(`<B>`)만 태그로 본다.
    """
    if not is_tag(content):
        return False
    if content[0] in "/!" or "=" in content or content == content.lower():
        return True
    return content.rstrip(" /") in _UPPERCASE_TAGS


def _continues_number(lead: str, gap: str, number: str) -> bool:
    """앞의 숫자와 이어서 읽는 꼴인가. 띄어 쓴 분수(`1 / 2`), 시각(`10 : 31`), 날짜(`12. 24`)다.

    띄어 쓴 연산 기호(`2 + 3`)와 범위 표시(`10 ~ 20`)는 뒤의 수를 그대로 읽으므로 넣지 않는다.
    """
    mark = gap.rstrip()[-1:]
    if mark not in _JOINING_MARKS:
        return False
    previous = lead[len(lead.rstrip(DIGITS)) :]
    if not previous or "\n" in gap:
        return False  # 앞줄의 숫자와는 잇지 않는다
    if mark in ("/", "\u2044", "\u2215"):
        return True
    if mark in (":", "\u2236"):
        # 시각이 아니면 비율(3 : 2)이나 이름표(2024: 100)라 뒤의 수를 그대로 읽는다
        return len(previous) <= 2 and len(number) == 2 and number < "60"
    # 바로 앞의 숫자와 월-일이나 연-월의 꼴이면 그 앞의 연도는 볼 것 없이 날짜다
    if gap in (". ", " . "):
        return _is_date([previous, *number.split(".")])
    return gap in ("- ", " - ") and _is_date([previous, number])


def _is_day(number: str) -> bool:
    """날짜 범위의 끝에 적는 날(`25`)이나 월.일(`12.26`)인가."""
    if "." in number:
        return _is_date(number.split(".")[:3])
    return len(number) <= 2 and 1 <= int(number) <= 31


def _ends_date_range(lead: str, gap: str, number: str) -> bool:
    """날짜 범위의 끝(`2024-12-24 ~ 25`)인가. 날짜가 아닌 범위(`3 ~ 5`, `1.5 ~ 2`)는 아니다."""
    if lead[-1:] not in DIGITS:
        return False  # ASCII 숫자가 아니다(²)
    marks = gap.strip().replace(" ", "")
    if marks[-1:] == "-" and gap[-1] == "-":
        return False  # 부호다(-1)
    if marks not in ("~", ".~", "-", ".-") or "\n" in gap:
        return False
    if marks == "~" and lead.rstrip(DIGITS).rstrip()[-1:] not in ("/", ".", "-"):
        return False  # 앞이 수 하나다(3 ~ 5)
    if not _is_day(number):
        return False
    if marks == "~" and lead.isascii() and lead.replace(".", "", 1).isdigit():
        return _is_year_month(lead)  # 앞이 소수 하나다(1.5 ~ 2)
    written = lead[len(lead.rstrip(DIGITS + "./- ")) :]
    if " " in written:
        for mark in "./-":
            written = mark.join(part.strip() for part in written.split(mark))
    start = written.split()[-1]
    groups = start.replace("/", ".").replace("-", ".").strip(".").split(".")
    if "" in groups:
        return False
    if len(groups) > 2:
        # 앞에 번호가 붙은 날짜(1. 2024. 12. 24)는 끝의 셋만 본다. 네 자리 연도가 없으면 IP 주소다
        return _is_date(groups[-3:]) and (len(groups) == 3 or len(groups[-3]) == 4)
    if marks[-1] == "-":
        return False  # 뺄셈일 수 있다
    if len(groups) == 1:
        return marks == ".~"  # 24. ~ 25
    if marks == "~" and "." in start and lead.endswith(start):
        return _is_year_month(start)  # 붙여 쓴 점은 소수점이다
    return _is_date(groups)


def _is_foreign(char: str) -> bool:
    """한글이 아닌 글자나 결합 부호, 풀지 않은 숫자(`Ⅲ`, `²`)인가."""
    if char.isascii():
        return char.isalpha()
    if "가" <= char <= "힣" or is_jamo(char):
        return False
    # 이 Python의 유니코드 표에 없는 글자(Cn)도 글자로 본다
    kind = category(char)[0]
    return kind in "LMN" or (kind == "C" and not is_silent(char))


# ── 단위와 기호 ─────────────────────────────────────────────────────────────


def read_unit(before: str, unit: str, word: str, start: int, end: int) -> Verdict | None:
    """숫자 바로 뒤나 공백을 둔 뒤의 영문 단위. 그런 꼴이 아니면 None.

    `before`는 `word[start:end]`에서 단위를 뺀 글의 끝부분을 읽기 좋게 푼 것이다.

    숫자와 단위를 따로 감싼 태그와 강조 기호는 없는 것으로 본다(`<b>10</b> km`, `10 **km**`).
    """
    if unit not in UNITS and unit not in ("C", "F"):
        return None
    if before[-1:] not in _DIGIT_SET:
        before, has_space = _before_unit(before, word, start, end)
        if before[-1:] == "°" and not has_space:
            before, _ = _before_unit(before[:-1], word, start, end)
            unit = "°" + unit
        if before[-1:] == CUT:
            return UNREADABLE  # 글이 잘려서 숫자 뒤인지 알 수 없다
        if before[-1:] not in _DIGIT_SET:
            return None
    head = before.rstrip(_NUMBER_CHARS)
    if not head:
        return UNITS.get(unit)
    # A5m, $10m의 m은 단위가 아니다
    lead, gap = _split_gap(head)
    last = lead[-1:]
    if last and not gap.strip():
        # `_`는 강조가 아니라 낱말을 잇는 기호일 때가 많다(size_5cm)
        is_joined = not gap and "_" not in head[len(lead) :]
        if last == CUT:
            return UNREADABLE
        if category(last) == "Sc" or (is_joined and _is_foreign(last)):
            return None
    return UNITS.get(unit)


def _before_unit(before: str, word: str, start: int, end: int) -> tuple[str, bool]:
    """단위나 기호 앞의 글에서 끝의 공백, 태그, 짝이 있는 강조 기호를 뺀 것과 공백이 있었는지.

    따옴표와 백틱은 그 글자를 가리키는 말일 때가 많고(`버튼 2 "m"`), `_`는 낱말을 잇는 기호일 때가
    많아서(`10_m`) 빼지 않는다.
    """
    has_space = False
    at = end  # `word`에서 지금까지 본 `*`의 자리
    while before:
        char = before[-1]
        if char.isspace():
            before = before.rstrip()
            has_space = True
        elif char == "*":
            rest = before.rstrip("*")
            mark = before[len(rest) :]
            at = word.rfind(mark, max(start, end - LOOKBACK), at)
            if not _is_emphasis(word, start, at, end, mark):
                break
            before = rest
        elif char == ">":
            opening = before.rfind("<")
            if _is_cut_tag(before, opening):
                return CUT, has_space
            if opening < 0 or not _is_markup(before[opening + 1 : -1]):
                break
            if _is_script(before[opening + 1 : -1]):
                break
            before = before[:opening]
        else:
            break
    return before, has_space


def _is_emphasis(word: str, start: int, at: int, end: int, mark: str) -> bool:
    """단위 앞의 `*` 묶음(`word[at:]`)에 짝이 있는가. 없으면 곱하기다(`3 * m`).

    단위에 붙어서 단위 뒤에서 닫히거나(`10 **km**`), 숫자를 감싼 강조를 닫는다(`**10** km`).
    """
    if at < 0:
        return False
    # 단위와 닫는 짝 사이에는 태그만 낄 수 있다(**<b>km</b>**)
    inside, found, rest = word[end : end + LOOKBACK].partition(mark)
    is_closed = found and (not inside or (inside[0] == "<" and inside[-1] == ">"))
    if is_closed and rest[:1] not in ("*", "(", "[") and word[at:end].split() == [word[at:end]]:
        return _may_open(word, start, at)
    if at <= start or word[at - 1].isspace():
        return False
    opening = word.rfind(mark, max(start, end - LOOKBACK), at)
    return _may_open(word, start, opening) and not word[opening + len(mark)].isspace()


def _may_open(word: str, start: int, at: int) -> bool:
    """`word[at:]`이 강조를 여는 자리인가. 숫자, 영문, 닫는 괄호 바로 뒤면 곱하기다(`2*3*m`)."""
    if at <= start:
        return at == start
    previous = word[at - 1]
    return "가" <= previous <= "힣" or not (previous.isalnum() or previous in ")]*")


def read_symbol(text: str, word: str, start: int, end: int) -> Verdict:
    """읽는 기호로 끝나는 글. 기호 앞에 글자나 숫자가 없으면 기호만 있는 것이라 읽지 않는다.

    `text`는 `word[start:end]`의 끝부분을 읽기 좋게 푼 글이다. 기호와 그 앞의 글을 따로 감싼 태그와
    강조 기호는 없는 것으로 본다(`<b>50</b>%`).
    """
    symbol = text[-1]
    before, has_space = text.rstrip(symbol), False
    if not before[-1:].isalnum():
        before, has_space = _before_unit(before, word, start, end)
        if not before[-1:].isalnum():
            return UNREADABLE
    verdict = _NAME_SYMBOLS.get(symbol)
    if verdict is not None:
        return UNREADABLE if has_space else verdict
    verdict = _UNIT_SYMBOLS[symbol]
    return (verdict[0], Grade.ESTIMATED, Source.ALNUM) if _is_foreign(before[-1]) else verdict
