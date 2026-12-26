"""읽기. 앞말의 끝소리와 끝 덩어리의 위치를 구한다. 조사와 설정은 모른다."""

from __future__ import annotations

from ._types import NONE, OTHER, RIEUL, UNKNOWN, UNREADABLE, Grade, Source, Verdict

# 받침 번호(0은 받침 없음, 8은 ㄹ) → 끝소리. 번호는 완성형과 조합형이 같다.
_FINAL_BY_JONGSEONG = tuple(
    NONE if index == 0 else RIEUL if index == 8 else OTHER for index in range(28)
)

# 끝소리 → 판정 값. 한글로 끝나지 않으면(UNKNOWN) 읽지 못한 것이다.
_HANGUL: tuple[Verdict, ...] = (
    (NONE, Grade.CERTAIN, Source.HANGUL),
    (RIEUL, Grade.CERTAIN, Source.HANGUL),
    (OTHER, Grade.CERTAIN, Source.HANGUL),
    UNREADABLE,
)


def hangul_final(text: str) -> int:
    """한글 음절(완성형 또는 조합형 자모)로 끝나면 그 끝소리, 아니면 UNKNOWN."""
    if not text:
        return UNKNOWN
    last = ord(text[-1])
    if 0xAC00 <= last <= 0xD7A3:
        return _FINAL_BY_JONGSEONG[(last - 0xAC00) % 28]
    if 0x1161 <= last <= 0x1175 or 0x11A8 <= last <= 0x11C2:
        return _conjoining_final(text, last)
    return UNKNOWN


def _conjoining_final(text: str, last: int) -> int:
    """조합형 자모(NFD)로 끝나는 문자열의 끝소리. 음절이 되지 않는 자모는 UNKNOWN."""
    if last <= 0x1175:
        return NONE if _ends_with_choseong(text[-2:-1]) else UNKNOWN
    # 받침 앞에는 조합형 초성 + 중성이나 받침 없는 완성형 음절이 온다
    before = text[-2:-1]
    if "\u1161" <= before <= "\u1175":
        complete = _ends_with_choseong(text[-3:-2])
    else:
        complete = "가" <= before <= "힣" and (ord(before) - 0xAC00) % 28 == 0
    return _FINAL_BY_JONGSEONG[last - 0x11A7] if complete else UNKNOWN


def _ends_with_choseong(char: str) -> bool:
    return "\u1100" <= char <= "\u1112"


def read(word: str) -> tuple[Verdict, int, int]:
    """(판정 값, 끝 덩어리의 시작, 끝 덩어리의 끝)을 돌려준다.

    끝 덩어리는 `word[시작:끝]`이다. 발음 사전과 콜백이 이 단위를 본다. 읽을 것이 없으면 비어 있다.
    지금은 앞말의 마지막 공백 뒤 부분이고, 한글로 끝나는 앞말만 읽는다.
    """
    start = end = len(word)
    while start and not word[start - 1].isspace():
        start -= 1
    return _HANGUL[hangul_final(word)], start, end
