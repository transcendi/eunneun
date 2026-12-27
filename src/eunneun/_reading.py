"""읽기. 앞말의 끝소리와 읽은 자리를 구한다. 조사와 설정은 모른다.

한글로 끝나는 앞말은 바로 답한다. 그 밖에는 건너뛰기가 정한 자리의 글자를 읽는다.
"""

from __future__ import annotations

from unicodedata import category, normalize

from ._hangul import hangul_final
from ._skipping import LOOKBACK, enclosed, find_end, is_silent
from ._types import NONE, OTHER, RIEUL, UNKNOWN, UNREADABLE, Grade, Source, Verdict

# 끝소리 → 판정 값. 한글로 끝나지 않으면(UNKNOWN) 읽지 못한 것이다.
_HANGUL: tuple[Verdict, ...] = (
    (NONE, Grade.CERTAIN, Source.HANGUL),
    (RIEUL, Grade.CERTAIN, Source.HANGUL),
    (OTHER, Grade.CERTAIN, Source.HANGUL),
    UNREADABLE,
)

# 끝 덩어리를 끊는 ASCII 글자
_CHUNK_BREAKS = frozenset((*map(chr, range(0x21)), "\x7f", *'()[]<>"*`|'))


def read(word: str) -> tuple[Verdict, int]:
    """(판정 값, 읽은 자리의 끝)을 돌려준다. 읽을 자리가 없으면 끝은 0이다."""
    final = hangul_final(word)
    if final != UNKNOWN:
        return _HANGUL[final], len(word)
    start, end = find_end(word)
    return (_read_at(word, start, end) if end else UNREADABLE), end


def last_chunk(word: str, end: int) -> str:
    """`end`에서 끝나는 끝 덩어리. 콜백에 넘길 때만 구한다.

    공백, 괄호, 따옴표처럼 건너뛰는 글자에서 끊는다. 낱말 안에 쓰는 문장부호(`Node.js`,
    `Wi-Fi`)에서는 끊지 않는다. 되돌아보는 상한보다 길면 낱말로 보지 않고 빈 문자열을 돌려준다.
    """
    if not end:
        return ""
    start, floor = end - 1, max(end - LOOKBACK, 0)
    while start > floor and not _breaks_chunk(word[start - 1]):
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


def _read_at(word: str, start: int, end: int) -> Verdict:
    """`word[start:end]`의 끝 글자가 정하는 판정. 지금은 한글로 끝날 때만 읽는다."""
    # 조합형 음절은 자모 세 글자까지다
    return _HANGUL[hangul_final(enclosed(word[end - 1]) or word[max(start, end - 3) : end])]
