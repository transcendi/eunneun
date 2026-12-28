"""읽기. 앞말의 끝소리와 읽은 자리를 구한다. 조사와 설정은 모른다.

한글로 끝나는 앞말은 바로 답한다. 그 밖에는 건너뛰기가 정한 자리의 글자로 읽는 방법을 고른다.
"""

from __future__ import annotations

from unicodedata import category, decomposition, normalize

from ._english import LETTERS, english_start, read_english
from ._hangul import hangul_batchim, is_jamo
from ._numbers import (
    DIGITS,
    SQUARED_UNITS,
    SYMBOLS,
    UNITS,
    read_number,
    read_symbol,
    read_unit,
)
from ._skipping import (
    CUT,
    LOOKBACK,
    MAX_ENTITY,
    WINDOW,
    enclosed,
    find_end,
    find_entity,
    is_silent,
    is_split_word,
    is_tag,
)
from ._types import NONE, OTHER, RIEUL, UNKNOWN, UNREADABLE, Grade, Source, Verdict

# 끝소리 → 판정 값. 한글로 끝나지 않으면(UNKNOWN) 읽지 못한 것이다.
_HANGUL: tuple[Verdict, ...] = (
    (NONE, Grade.CERTAIN, Source.HANGUL),
    (RIEUL, Grade.CERTAIN, Source.HANGUL),
    (OTHER, Grade.CERTAIN, Source.HANGUL),
    UNREADABLE,
)

_ASCII = "".join(map(chr, range(128)))
# 풀지 않는 글자의 분해 종류. 위·아래 첨자(5²)와 분수(½)는 풀면 읽는 법이 달라진다
_NOT_EXPANDED = ("<super>", "<sub>", "<fraction>")
# 읽는 데 쓰는 글의 길이. 더 긴 앞말은 끝에서 이만큼만 잘라서 읽어도 결과가 같다. 읽을 자리를 찾아
# LOOKBACK까지 되돌아보고, 거기서 끝 덩어리를 찾아 다시 그만큼 되돌아본다
REACH = 2 * LOOKBACK
# 낱말 안에 낄 수 있는 태그와 강조 기호의 끝 글자
_MARKUP_ENDS = frozenset(">*")
# 닫는 따옴표 → 여는 따옴표
_QUOTES = {'"': '"', "'": "'", "”": "“", "’": "‘"}
# 숫자 바로 뒤에서 지수(`5^(2)`, `5 ^ (2)`)나 인치 표시(`27"`, `27&quot;`)가 시작되는 글자
_AFTER_NUMBER = frozenset((" ", "^", "&", *_QUOTES))
# 끝 덩어리를 끊는 ASCII 글자
_CHUNK_BREAKS = frozenset((*map(chr, range(0x21)), "\x7f", *'()[]<>"*`|'))


def read(word: str, is_number: bool = False) -> tuple[Verdict, int]:
    """(판정 값, 읽은 자리의 끝)을 돌려준다. 읽을 자리가 없으면 끝은 0이다.

    `is_number`는 앞말이 수 타입의 값이거나 그 값으로 끝날 때 참이다. 참이면 연.월일 수 있는 꼴
    (`2024.12`)도 소수로 읽는다.
    """
    batchim = hangul_batchim(word)
    if batchim != UNKNOWN:
        return _HANGUL[batchim], len(word)
    start, end = find_end(word)
    return (_read_at(word, start, end, is_number) if end else UNREADABLE), end


def last_chunk(word: str, end: int) -> str:
    """`end`에서 끝나는 끝 덩어리. 콜백에 넘길 때만 구한다.

    공백, 괄호, 따옴표처럼 건너뛰는 글자에서 끊는다. 낱말 안에 쓰는 문장부호(`Node.js`,
    `Wi-Fi`)에서는 끊지 않는다. 되돌아보는 상한보다 길면 낱말로 보지 않고 빈 문자열을 돌려준다.
    """
    if not end:
        return ""
    start, floor = end - 1, max(end - LOOKBACK, 0)
    while start > floor and not _breaks_chunk(word[start - 1]):
        if word[start - 1] == ";" and is_silent(find_entity(word, start - 1, 0)[1]):
            break  # 엔티티로 적은 따옴표와 공백(`&quot;東京&quot;`)
        start -= 1
    if start and start == floor:
        return ""
    while start < end - 1 and (word[start] in "'_~" or category(word[start])[0] == "M"):
        start += 1
    return word[start:end]


def _breaks_chunk(char: str) -> bool:
    if not char.isascii():
        plain = normalize("NFKC", char)
        if len(plain) > 1 or not plain.isascii():
            return char != "’" and category(char) not in ("Pd", "Mn") and is_silent(char)
        char = plain
    return char in _CHUNK_BREAKS


# ── 덩어리 분류 ─────────────────────────────────────────────────────────────


def _read_at(word: str, start: int, end: int, is_number: bool) -> Verdict:
    """`word[start:end]`의 끝 글자가 정하는 판정. 끝 글자는 건너뛰는 글자가 아니다."""
    char = word[end - 1]
    begin = max(start, end - WINDOW)
    text = word[begin:end]
    if begin > start and ">" in text:
        # 숫자 앞의 태그를 건너뛰려면 태그의 처음과 그 앞의 글자까지 있어야 한다
        begin = max(start, end - LOOKBACK)
        text = word[begin:end]
    if ";" in text:
        text = _expand_entities(text)
    if not char.isascii():
        verdict = _read_as_it_is(char, text)
        if verdict is not None:
            return verdict
        text = enclosed(char) or text
    is_ascii = text.isascii()
    if begin > start:
        text = CUT + text
    if not is_ascii:
        text = _expand(text).rstrip(".,")  # '⒈'은 풀면 '1.'이다
    last = text[-1]
    if last in DIGITS:
        may_differ = end < len(word) and word[end] in _AFTER_NUMBER
        if may_differ and (_has_exponent(word, end) or _has_inch_mark(word, start, end)):
            return UNREADABLE
        return read_number(text, is_number)
    if last in LETTERS:
        return _read_letters(text, word, start, end)
    if last in SYMBOLS:
        return read_symbol(text, word, start, end)
    # 풀어서 한글이 된 글자(㉮)가 아니면 읽지 않는 문자다
    return _HANGUL[hangul_batchim(text)]


def _has_exponent(word: str, end: int) -> bool:
    """숫자 바로 뒤에 괄호로 감싼 지수가 있는가(`5^(2)`, `5 ^ (2)`). `^^(웃음)`은 표정이다."""
    return word[end : end + 4].replace(" ", "")[:2] == "^("


def _has_inch_mark(word: str, start: int, end: int) -> bool:
    """숫자 바로 뒤에 짝이 없는 따옴표가 있는가. 인치나 피트로 읽을 수 있다(`27"`, `27&quot;`)."""
    mark = word[end : end + 1]
    if mark == "&":
        mark = _expand_entities(word[end : end + MAX_ENTITY + 1])[:1]
    if mark not in _QUOTES:
        return False
    before = _expand_entities(word[max(start, end - LOOKBACK) : end])
    return mark not in before and _QUOTES[mark] not in before


def _read_letters(text: str, word: str, start: int, end: int) -> Verdict:
    """영문으로 끝나는 글. 숫자 뒤의 단위가 아니면 영어 단어나 약어로 읽는다.

    `text`는 `word[start:end]`의 끝부분을 읽기 좋게 푼 글이다.
    """
    at = english_start(text)
    if at < 0:
        return UNREADABLE
    token = text[at:]
    verdict = read_unit(text[:at], token, word, start, end) or read_english(token)
    # 태그나 강조 기호로 나뉜 낱말의 뒷부분은 홀로 쓰는 낱말이 아니다(`<b>tool</b>kit`). 사전에 있는
    # 말일 때만 달라지므로 그때만 살핀다
    if (
        at > 0
        and text[at - 1] in _MARKUP_ENDS
        and verdict[2] is Source.DICTIONARY
        and is_split_word(word, start, end - len(token), end)
    ):
        return read_english(token, is_part=True)
    return verdict


# ── ASCII와 한글 음절이 아닌 글자 ───────────────────────────────────────────


def _read_as_it_is(char: str, text: str) -> Verdict | None:
    """풀어 쓰지 않고 정하는 판정(한글, 낱자모, `㎏` 같은 단위 문자). 풀어서 봐야 하면 None."""
    batchim = hangul_batchim(text)
    if batchim != UNKNOWN:
        return _HANGUL[batchim]
    plain = normalize("NFKC", char)
    if is_jamo(plain):
        if "\u1100" <= char <= "\u11ff":
            return UNREADABLE  # 음절이 되지 않은 조합형 자모
        before = text[-2:-1]
        alone = not before or not (before.isalnum() or category(before)[0] == "M")
        return _HANGUL[_jamo_name_batchim(plain)] if alone else UNREADABLE
    kind = decomposition(char)
    if kind.startswith("<square>") or char in "℃℉":
        return UNITS.get(plain) or SQUARED_UNITS.get(plain)
    # 풀리지 않고 읽는 기호도 아닌 글자(한자 등)는 더 볼 것이 없다
    return None if kind or char in SYMBOLS else UNREADABLE


def _jamo_name_batchim(jamo: str) -> int:
    """낱자모 이름(기역, 리을, 아)의 끝소리. 옛한글 자모는 UNKNOWN. 호환 자모를 푼 꼴로 받는다."""
    if "\u1161" <= jamo <= "\u1175":
        return NONE
    if jamo == "\u1105":
        return RIEUL
    # 홑자음과 쌍자음, 겹받침(ㅀ과 ㅄ은 초성 쪽 코드로 풀린다)
    if "\u1100" <= jamo <= "\u1112" or "\u11a8" <= jamo <= "\u11c2" or jamo in "\u111a\u1121":
        return OTHER
    return UNKNOWN


def _expand(text: str) -> str:
    """전각·호환 문자를 한 글자씩 풀고 보이지 않는 글자를 뺀 글. 판정에만 쓴다.

    마지막 한글보다 앞에 있는 글자는 판정에 쓰이지 않으므로 거기까지만 남긴다. 태그의 속성에 든
    한글(`MP<a title="사과">3</a>`)은 세지 않고, 그 태그를 통째로 지나친다.
    """
    if text[-1].isascii():
        at = len(text.rstrip(_ASCII)) - 1
        if at >= 0 and "가" <= text[at] <= "힣" and _tag_around(text, at) < 0:
            return text[at:]
    parts: list[str] = []  # 뒤에서부터 모은다
    at = len(text)
    while at:
        at -= 1
        char = text[at]
        if char.isascii():
            parts.append(char)
        elif "가" <= char <= "힣":
            opening = _tag_around(text, at)
            if opening < 0:
                parts.append(char)
                break
            parts.append(text[opening : at + 1])
            at = opening
        elif "！" <= char <= "～":
            parts.append(chr(ord(char) - 0xFEE0))  # 전각 ASCII
        elif char in SYMBOLS:
            parts.append(char)
        elif not _is_invisible(char):
            parts.append(_expand_char(char))
    return "".join(reversed(parts))


def _tag_around(text: str, at: int) -> int:
    """한글 `text[at]`이 태그의 속성 안에 있으면 그 태그의 `<`, 아니면 -1.

    태그의 처음이 잘려서 보이지 않으면 0이다. 태그의 한글은 따옴표나 주석 안에만 있다.
    """
    close = text.find(">", at)
    if close < 0 or text.find("<", at, close) >= 0:
        return -1
    opening = text.rfind("<", 0, at)
    if opening >= 0:
        return opening if is_tag(text[opening + 1 : close]) else -1
    if text[0] == CUT and any(mark in text[at:close] for mark in ('"', "'", "--")):
        return 0
    return -1


def _expand_entities(text: str) -> str:
    """건너뛰거나 통화 기호를 뜻하는 HTML 엔티티를 그 글자로 바꾼 글. 판정에만 쓴다.

    `5&nbsp;km`는 `5 km`, `&pound;50`은 `£50`이 된다. 그 밖의 엔티티(`&eacute;`)는 그대로 둔다.
    """
    close = text.find(";")
    while close >= 0:
        opening, meaning = find_entity(text, close, 0)
        if meaning:
            text = text[:opening] + meaning + text[close + 1 :]
            close = opening
        close = text.find(";", close + 1)
    return text


def _is_invisible(char: str) -> bool:
    return char in "™℠®©" or (category(char) in ("Cf", "Mn") and is_silent(char))


def _expand_char(char: str) -> str:
    kind = decomposition(char)
    # 풀면 읽는 법이 달라지는 글자(로마 숫자, 첨자, 분수)와 낱자모는 그대로 둔다
    if kind.startswith(_NOT_EXPANDED) or category(char) == "Nl" or is_jamo(char):
        return char
    return normalize("NFKC", char) if kind else char
