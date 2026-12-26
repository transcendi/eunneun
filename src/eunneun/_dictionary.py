"""발음 주입. 호출하는 쪽이 준 발음과 낱말 → 발음 사전을 판정 값으로 바꾼다."""

from __future__ import annotations

from unicodedata import category

from ._errors import ReadingError
from ._reading import hangul_final
from ._types import FINALS, UNKNOWN, Final, Grade, Source, Verdict

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Mapping

_CODES = {final: code for code, final in enumerate(FINALS)}


def verdict_from(reading: object, source: Source) -> Verdict:
    """발음(한글로 끝나는 문자열이나 Final)을 확실 등급의 판정 값으로 바꾼다."""
    if isinstance(reading, Final):
        code = _CODES[reading]
    elif isinstance(reading, str):
        code = hangul_final(reading)
    else:
        code = UNKNOWN
    if code == UNKNOWN:
        raise ReadingError(
            f"발음은 한글 음절로 끝나는 문자열이거나 UNKNOWN이 아닌 Final이어야 한다: {reading!r}"
        )
    return code, Grade.CERTAIN, source


class ReadingTable:
    """낱말 → 발음 사전. 만들 때 복사하고 그 뒤로 바뀌지 않는다.

    소문자로만 적은 키는 대소문자를 가리지 않고 맞추고, 대문자가 든 키는 그대로일 때만 맞춘다.
    """

    __slots__ = ("_exact", "_folded", "_lengths")

    def __init__(self, readings: Mapping[str, str | Final]) -> None:
        self._exact: dict[str, Verdict] = {}
        self._folded: dict[str, Verdict] = {}
        for word, reading in readings.items():
            _check_key(word)
            table = self._folded if word == word.lower() else self._exact
            table[word] = verdict_from(reading, Source.DICTIONARY)
        # 가장 긴 키가 이기도록 긴 것부터 본다
        self._lengths = sorted({len(word) for word in (*self._exact, *self._folded)}, reverse=True)

    def find(self, chunk: str) -> Verdict | None:
        """끝 덩어리가 키로 끝나고 그 앞이 낱말 경계이면 그 판정 값."""
        size = len(chunk)
        for length in self._lengths:
            if length > size:
                continue
            start = size - length
            if start and not _is_boundary(chunk[start - 1], chunk[start]):
                continue
            word = chunk[start:]
            found = self._exact.get(word) or self._folded.get(word.lower())
            if found is not None:
                return found
        return None


def _check_key(word: object) -> None:
    if not isinstance(word, str) or not word:
        raise ReadingError(f"발음 사전의 키는 비어 있지 않은 문자열이어야 한다: {word!r}")
    if any(char.isspace() for char in word):
        # 끝 덩어리에는 공백이 없다. 맞을 수 없는 키를 조용히 받아 두지 않는다
        raise ReadingError(
            f"발음 사전의 키에는 공백을 넣을 수 없다. 마지막 낱말만 적는다: {word!r}"
        )


def _is_boundary(before: str, after: str) -> bool:
    """두 글자 사이가 낱말 경계인가.

    글자나 숫자가 아닌 것이 끼면 경계다. 한글과 한글이 아닌 글자 사이도 경계다(`삼성Galaxy`).
    영문과 숫자 사이는 경계가 아니다(`MP3`의 `3`).
    """
    if not (_is_letter(before) and _is_letter(after)):
        return True
    return _is_hangul(before) != _is_hangul(after)


def _is_letter(char: str) -> bool:
    # 결합 부호는 앞 글자의 일부다. `é`가 NFD로 들어와도 뒤 글자와 한 낱말이다
    return char.isalnum() or category(char).startswith("M")


def _is_hangul(char: str) -> bool:
    return "가" <= char <= "힣" or "\u1100" <= char <= "\u11ff" or "\u3131" <= char <= "\u318e"
