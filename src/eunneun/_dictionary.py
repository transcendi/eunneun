"""발음 주입. 호출하는 쪽이 준 발음과 낱말 → 발음 사전을 판정 값으로 바꾼다."""

from __future__ import annotations

from unicodedata import category

from ._errors import ReadingError
from ._hangul import hangul_final, is_jamo
from ._reading import read
from ._skipping import LOOKBACK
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

    키는 여러 낱말이어도 된다(`Galaxy S24`). 소문자로만 적은 키는 대소문자를 가리지 않고 맞추고,
    대문자가 든 키는 그대로일 때만 맞춘다.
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

    @property
    def reach(self) -> int:
        """키를 맞추는 데 쓰는 글의 길이. 더 긴 앞말은 끝에서 이만큼만 잘라도 결과가 같다."""
        return LOOKBACK + self._lengths[0]

    def find(self, word: str, end: int) -> Verdict | None:
        """`word[:end]`가 키로 끝나고 그 앞이 낱말 경계이면 그 판정 값."""
        for length in self._lengths:
            start = end - length
            if start < 0 or (start and not _is_boundary(word[start - 1], word[start])):
                continue
            key = word[start:end]
            found = self._exact.get(key) or self._folded.get(key.lower())
            if found is not None:
                return found
        return None


def _check_key(word: object) -> None:
    if not isinstance(word, str) or not word:
        raise ReadingError(f"발음 사전의 키는 비어 있지 않은 문자열이어야 한다: {word!r}")
    # 건너뛰기를 마친 자리에 맞추므로 건너뛰는 글자로 끝나는 키는 맞을 수 없다. 조용히 받아 두지
    # 않는다
    if word != word.strip():
        raise ReadingError(f"발음 사전의 키 앞뒤에는 공백을 넣을 수 없다: {word!r}")
    if read(word)[1] != len(word):
        raise ReadingError(f"발음 사전의 키는 끝의 문장부호와 괄호를 빼고 적어야 한다: {word!r}")


def _is_boundary(before: str, after: str) -> bool:
    """두 글자 사이가 낱말 경계인가.

    글자나 숫자가 아닌 것이 끼면 경계다. 한글과 한글이 아닌 글자 사이도 경계다(`삼성Galaxy`).
    영문과 숫자 사이는 경계가 아니다(`MP3`의 `3`).
    """
    if not (is_letter(before) and is_letter(after)):
        return True
    return _is_hangul(before) != _is_hangul(after)


def is_letter(char: str) -> bool:
    """글자나 숫자인가. 빈 문자열이면 거짓이다."""
    # 결합 부호는 앞 글자의 일부다. `é`가 NFD로 들어와도 뒤 글자와 한 낱말이다
    return char.isalnum() or (char != "" and category(char).startswith("M"))


def _is_hangul(char: str) -> bool:
    return "가" <= char <= "힣" or is_jamo(char)
