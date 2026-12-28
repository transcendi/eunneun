"""발음 주입. 호출하는 쪽이 준 발음과 낱말 → 발음 사전을 판정 값으로 바꾼다."""

from __future__ import annotations

from unicodedata import category, normalize

from ._errors import ReadingError, describe, shorten
from ._hangul import hangul_batchim, is_jamo
from ._reading import read
from ._skipping import LOOKBACK, MAX_NUMBER
from ._types import BATCHIMS, UNKNOWN, Batchim, Grade, Source, Verdict

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Mapping

# 글자 하나에 붙은 것으로 보는 결합 부호의 상한. 유니코드의 Stream-Safe Text Format(UAX #15)과 같다
_MAX_MARKS = 30

# 숫자 사이에 끼어 수, 날짜, 번호를 잇는 글자
_NUMBER_SEPARATORS = ".,-/:"

_CODES = {batchim: code for code, batchim in enumerate(BATCHIMS)}


def verdict_from(reading: object, source: Source, word: str) -> Verdict:
    """발음(한글로 끝나는 문자열이나 Batchim)을 확실 등급의 판정 값으로 바꾼다.

    `word`는 발음이 가리키는 낱말이다. 오류에만 쓴다.
    """
    if isinstance(reading, Batchim):
        code = _CODES[reading]
    elif isinstance(reading, str):
        code = hangul_batchim(reading)
    else:
        code = UNKNOWN
    if code == UNKNOWN:
        shown = shorten(reading) if isinstance(reading, Batchim) else describe(reading)
        raise ReadingError(
            f"{shorten(word)}의 발음을 읽을 수 없다: {shown}. "
            "발음은 한글 음절로 끝나는 문자열이거나 UNKNOWN이 아닌 Batchim이어야 한다",
            word,
            reading,
        )
    return code, Grade.CERTAIN, source


class ReadingTable:
    """낱말 → 발음 사전. 만들 때 복사하고 그 뒤로 바뀌지 않는다.

    키는 여러 낱말이어도 된다(`Galaxy S24`). 소문자로만 적은 키는 대소문자를 가리지 않고 맞추고,
    대문자가 든 키는 그대로일 때만 맞춘다. 키와 앞말의 정규화 꼴(NFC와 NFD)은 달라도 된다.
    """

    __slots__ = ("_count", "_exact", "_folded", "_lengths", "reach")

    def __init__(self, readings: Mapping[str, str | Batchim]) -> None:
        self._exact: dict[str, Verdict] = {}
        self._folded: dict[str, Verdict] = {}
        for word, reading in readings.items():
            _check_key(word)
            table = self._folded if word == word.lower() else self._exact
            table[word] = verdict_from(reading, Source.READINGS, word)
        self._count = len(self._exact) + len(self._folded)
        # 호출마다 앞말을 정규화하지 않도록 키를 두 꼴로 넣는다. 두 꼴을 다 등록했으면 그대로 둔다
        for table in (self._exact, self._folded):
            for word, verdict in [*table.items()]:
                table.setdefault(normalize("NFC", word), verdict)
                table.setdefault(normalize("NFD", word), verdict)
        # 끝 글자가 다른 키는 맞을 수 없으므로 끝 글자마다 키의 길이를 모은다. 가장 긴 키가 이기도록
        # 긴 것부터 본다. 끝 글자는 대소문자를 가리지 않게 `casefold`한 것이다(`Σ`와 `ς`도 같아진다)
        lengths: dict[str, set[int]] = {}
        for word in (*self._exact, *self._folded):
            # 'İ'(U+0130)는 소문자로 바꾸면 두 글자가 되는 유일한 글자라서 앞말이 키보다 짧다
            shortest = len(word.replace("i\u0307", "\u0130"))
            sizes = lengths.setdefault(word[-1].casefold()[-1], set())
            sizes.update(range(shortest, len(word) + 1))
        self._lengths = {last: sorted(sizes, reverse=True) for last, sizes in lengths.items()}
        # 키를 맞추는 데 쓰는 글의 길이. 더 긴 앞말은 끝에서 이만큼만 잘라도 결과가 같다
        self.reach = LOOKBACK + max((sizes[0] for sizes in self._lengths.values()), default=0)

    def __len__(self) -> int:
        """등록한 낱말의 수."""
        return self._count

    def find(self, word: str, end: int) -> Verdict | None:
        """`word[:end]`가 키로 끝나고 그 앞이 낱말 경계이면 그 판정 값."""
        # 한 글자의 `casefold`는 `ς`와 `Σ`도 같게 만든다
        lengths = self._lengths.get(word[end - 1].casefold()[-1]) if end else None
        if lengths is None:
            return None
        for length in lengths:
            start = end - length
            if start < 0:
                continue
            key = word[start:end]
            found = self._exact.get(key) or self._folded.get(key.lower())
            # 경계를 보는 것이 사전을 찾는 것보다 느리다
            if found is not None and (
                not start
                or (_is_boundary(word, start) and not self._is_other_unit(word, start, key))
            ):
                return found
        return None

    def _is_other_unit(self, word: str, start: int, key: str) -> bool:
        """숫자 바로 뒤의 한 글자가 등록한 키와 대소문자가 다른가. `5g`와 `5G`는 다른 말이다."""
        return (
            word[start - 1].isdecimal()
            and key not in self._folded
            and key not in self._exact
            and len(normalize("NFC", key)) == 1
        )


def _check_key(word: object) -> None:
    if not isinstance(word, str) or not word:
        raise ReadingError(
            f"발음 사전의 키는 비어 있지 않은 문자열이어야 한다: {describe(word)}", word
        )
    # 건너뛰기를 마친 자리에 맞추므로 건너뛰는 글자로 끝나는 키는 맞을 수 없다. 조용히 받아 두지
    # 않는다
    if word != word.strip():
        raise ReadingError(f"발음 사전의 키 앞뒤에는 공백을 넣을 수 없다: {shorten(word)}", word)
    if read(word)[1] != len(word):
        raise ReadingError(
            f"발음 사전의 키는 끝의 문장부호와 괄호를 빼고 적어야 한다: {shorten(word)}", word
        )


def _is_boundary(word: str, start: int) -> bool:
    """`word[start]`의 앞이 낱말 경계인가.

    글자나 숫자가 아닌 것이 끼면 경계다. 한글과 한글이 아닌 글자 사이(`삼성Galaxy`), 수와 그 뒤의
    단위 사이(`10kg`)도 경계다. 영문과 숫자가 섞인 이름의 안(`MP3`의 `3`, `M2M`의 끝 `M`)과 수의
    중간(`2.7`의 `7`)은 경계가 아니다.
    """
    before, after = letter_at(word, start - 1), letter_at(word, start)
    if not (before and after):
        return not (
            after.isdecimal()
            and start > 1
            and word[start - 1] in _NUMBER_SEPARATORS
            and word[start - 2].isdecimal()
        )
    if before.isdecimal() and after.isalpha() and not _is_hangul(after):
        return _is_number(word, start)
    return _is_hangul(before) != _is_hangul(after)


def _is_number(word: str, end: int) -> bool:
    """`end`에서 끝나는 숫자가 수인가. 앞에 영문이 붙어 있으면(`MP3`) 이름의 일부다."""
    start, floor = end, max(end - MAX_NUMBER, 0)
    while start > floor and word[start - 1].isdecimal():
        start -= 1
    if start and start == floor:
        return False  # 수로 읽는 길이의 상한을 넘었다
    before = letter_at(word, start - 1)
    return not before or _is_hangul(before)


def letter_at(text: str, index: int) -> str:
    """`text[index]`의 글자나 숫자. 글자가 아니거나 `index`가 음수면 빈 문자열이다.

    결합 부호는 앞 글자의 일부이므로 그 글자를 본다. NFD로 들어온 `é`는 `e`이고, 이형 선택자가 붙은
    이모지(`❤️`)는 글자가 아니다.
    """
    char, is_emoji = "", False
    for i in range(index, max(index - _MAX_MARKS, 0) - 1, -1):
        char = text[i]
        if category(char)[0] != "M":
            # ℹ는 범주가 글자지만 이형 선택자가 붙으면 이모지다
            return char if char.isalnum() and not (is_emoji and char == "ℹ") else ""
        if char == "\u20e3":
            return ""  # 숫자를 이모지로 만드는 네모(1️⃣)
        is_emoji = is_emoji or char == "\ufe0f"
    # 부호가 상한보다 길게 이어지면 글자로 본다. 처음까지 부호뿐이면 붙을 글자가 없다
    return char if index > _MAX_MARKS else ""


def _is_hangul(char: str) -> bool:
    return "가" <= char <= "힣" or is_jamo(char)
