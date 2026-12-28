"""한글 음절의 끝소리."""

from __future__ import annotations

from ._types import NONE, OTHER, RIEUL, UNKNOWN

# 받침 번호(0은 받침 없음, 8은 ㄹ) → 끝소리. 번호는 완성형과 조합형이 같다.
_BATCHIM_BY_JONGSEONG = tuple(
    NONE if index == 0 else RIEUL if index == 8 else OTHER for index in range(28)
)


def hangul_batchim(text: str) -> int:
    """한글 음절(완성형 또는 조합형 자모)로 끝나면 그 끝소리, 아니면 UNKNOWN."""
    if not text:
        return UNKNOWN
    last = ord(text[-1])
    if 0xAC00 <= last <= 0xD7A3:
        return _BATCHIM_BY_JONGSEONG[(last - 0xAC00) % 28]
    if 0x1161 <= last <= 0x1175 or 0x11A8 <= last <= 0x11C2:
        return _conjoining_batchim(text, last)
    return UNKNOWN


def _conjoining_batchim(text: str, last: int) -> int:
    """조합형 자모(NFD)로 끝나는 문자열의 끝소리. 음절이 되지 않는 자모는 UNKNOWN."""
    if last <= 0x1175:
        return NONE if _ends_with_choseong(text[-2:-1]) else UNKNOWN
    # 받침 앞에는 조합형 초성 + 중성이나 받침 없는 완성형 음절이 온다
    before = text[-2:-1]
    if "\u1161" <= before <= "\u1175":
        complete = _ends_with_choseong(text[-3:-2])
    else:
        complete = "가" <= before <= "힣" and (ord(before) - 0xAC00) % 28 == 0
    return _BATCHIM_BY_JONGSEONG[last - 0x11A7] if complete else UNKNOWN


def _ends_with_choseong(char: str) -> bool:
    return "\u1100" <= char <= "\u1112"


def is_jamo(char: str) -> bool:
    """조합형 자모나 낱자모(호환 자모)인가."""
    return "\u1100" <= char <= "\u11ff" or "\u3131" <= char <= "\u318e"
