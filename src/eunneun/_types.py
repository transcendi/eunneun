"""판정 타입. 앞말을 읽는 방법과 조사는 모른다."""

from __future__ import annotations

from enum import Enum

TYPE_CHECKING = False
if TYPE_CHECKING:
    from typing import TypeAlias


class Final(Enum):
    """앞말의 끝소리."""

    NONE = "none"
    """받침 없음"""
    RIEUL = "rieul"
    """ㄹ 받침"""
    OTHER = "other"
    """ㄹ이 아닌 받침"""
    UNKNOWN = "unknown"
    """모름"""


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
# 값은 Final에 적은 순서와 같다.
NONE, RIEUL, OTHER, UNKNOWN = range(4)
FINALS = tuple(Final)

# 내부 판정 값: (끝소리 정수, 등급, 근거). 공개 타입인 Judgment는 judge가 부를 때만 만든다.
Verdict: TypeAlias = "tuple[int, Grade, Source]"

UNREADABLE: Verdict = (UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)


class Judgment:
    """앞말 하나의 판정 결과. 바뀌지 않는 값이다."""

    __slots__ = ("_final", "_grade", "_irregular", "_source")
    __match_args__ = ("final", "grade", "source", "irregular")

    # 임포트 시간 때문에 dataclasses를 쓰지 않는다
    def __init__(
        self, final: Final, grade: Grade, source: Source, irregular: str | None = None
    ) -> None:
        self._final = final
        self._grade = grade
        self._source = source
        self._irregular = irregular

    @property
    def final(self) -> Final:
        """끝소리."""
        return self._final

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

    def _fields(self) -> tuple[Final, Grade, Source, str | None]:
        return self._final, self._grade, self._source, self._irregular

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Judgment):
            return NotImplemented
        return self._fields() == other._fields()

    def __hash__(self) -> int:
        return hash(self._fields())

    def __repr__(self) -> str:
        return (
            f"Judgment(final={self._final}, grade={self._grade}, "
            f"source={self._source}, irregular={self._irregular!r})"
        )
