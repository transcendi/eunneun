"""판정 타입. 앞말을 읽는 방법과 조사는 모른다."""

from __future__ import annotations

from enum import Enum

TYPE_CHECKING = False
if TYPE_CHECKING:
    from typing import NoReturn, TypeAlias


class Batchim(Enum):
    """앞말의 끝소리."""

    NONE = "none"
    """받침 없음"""
    RIEUL = "rieul"
    """ㄹ 받침"""
    OTHER = "other"
    """ㄹ이 아닌 받침"""
    UNKNOWN = "unknown"
    """모름"""

    def __bool__(self) -> NoReturn:
        # 두지 않으면 NONE과 UNKNOWN도 참이라서 `if judge(word).batchim:`이 조용히 틀린다
        raise TypeError(
            "받침이 있는지는 참·거짓으로 볼 수 없다. Batchim.NONE이나 Batchim.UNKNOWN과 비교한다"
        )


class Grade(Enum):
    """끝소리를 얼마나 믿을 수 있는지."""

    CERTAIN = "certain"
    ESTIMATED = "estimated"
    UNKNOWN = "unknown"


class Source(Enum):
    """끝소리를 어떻게 알았는지."""

    HANGUL = "hangul"
    NUMBER = "number"
    DICTIONARY = "dictionary"
    GIVEN = "given"
    RESOLVER = "resolver"
    ENGLISH = "english"
    ACRONYM = "acronym"
    ALNUM = "alnum"
    UNREADABLE = "unreadable"


# 패키지 안에서는 끝소리를 정수로 다룬다. 조사의 형태를 튜플에서 바로 꺼내기 위해서다.
# 값은 Batchim에 적은 순서와 같다.
NONE, RIEUL, OTHER, UNKNOWN = range(4)
BATCHIMS = tuple(Batchim)

# 내부 판정 값: (끝소리 정수, 등급, 근거). 공개 타입인 Judgment는 judge가 부를 때만 만든다.
Verdict: TypeAlias = "tuple[int, Grade, Source]"

UNREADABLE: Verdict = (UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)


class Judgment:
    """앞말 하나의 판정 결과. 바뀌지 않는 값이다."""

    __slots__ = ("_batchim", "_grade", "_irregular", "_source")
    __match_args__ = ("batchim", "grade", "source", "irregular")

    # 임포트 시간 때문에 dataclasses를 쓰지 않는다
    def __init__(
        self, batchim: Batchim, grade: Grade, source: Source, irregular: str | None = None
    ) -> None:
        self._batchim = batchim
        self._grade = grade
        self._source = source
        self._irregular = irregular

    @property
    def batchim(self) -> Batchim:
        """끝소리."""
        return self._batchim

    @property
    def grade(self) -> Grade:
        """등급."""
        return self._grade

    @property
    def source(self) -> Source:
        """근거."""
        return self._source

    @property
    def irregular(self) -> str | None:
        """이/가가 붙을 때의 불규칙형 전체(`내가`). 해당하지 않으면 None."""
        return self._irregular

    def _fields(self) -> tuple[Batchim, Grade, Source, str | None]:
        return self._batchim, self._grade, self._source, self._irregular

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Judgment):
            return NotImplemented
        return self._fields() == other._fields()

    def __hash__(self) -> int:
        return hash(self._fields())

    def __repr__(self) -> str:
        return (
            f"Judgment(batchim={self._batchim}, grade={self._grade}, "
            f"source={self._source}, irregular={self._irregular!r})"
        )
