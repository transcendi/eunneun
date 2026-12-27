"""읽기. 앞말의 끝소리와 읽은 자리를 구한다. 조사와 설정은 모른다."""

from __future__ import annotations

from ._hangul import hangul_final
from ._types import NONE, OTHER, RIEUL, UNREADABLE, Grade, Source, Verdict

# 끝소리 → 판정 값. 한글로 끝나지 않으면(UNKNOWN) 읽지 못한 것이다.
_HANGUL: tuple[Verdict, ...] = (
    (NONE, Grade.CERTAIN, Source.HANGUL),
    (RIEUL, Grade.CERTAIN, Source.HANGUL),
    (OTHER, Grade.CERTAIN, Source.HANGUL),
    UNREADABLE,
)


def read(word: str) -> tuple[Verdict, int]:
    """(판정 값, 읽은 자리의 끝)을 돌려준다. 지금은 한글로 끝나는 앞말만 읽는다."""
    return _HANGUL[hangul_final(word)], len(word)


def last_chunk(word: str, end: int) -> str:
    """`end`에서 끝나는 끝 덩어리. 마지막 공백 뒤 부분이다. 콜백에 넘길 때만 구한다."""
    start = end
    while start and not word[start - 1].isspace():
        start -= 1
    return word[start:end]
