"""인스턴스. 설정을 들고 읽기와 조사를 잇는다. 발음 주입과 모를 때의 동작은 여기에서만 적용한다."""

from __future__ import annotations

from ._dictionary import ReadingTable, verdict_from
from ._errors import ForewordTypeError, UnknownForewordError
from ._josa import BOTH_STYLES, Josa, irregular_subject, resolve_josa
from ._reading import last_chunk, read
from ._types import FINALS, UNKNOWN, UNREADABLE, Grade, Judgment, Source, Verdict

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import overload

    from ._typing import (
        BothStyle,
        CommonJosa,
        Reading,
        Resolver,
        UnknownAction,
        UnknownCallback,
        Word,
    )

_UNKNOWN_ACTIONS = ("both", "with_final", "without_final", "raise")


class Eunneun:
    """설정을 담은 인스턴스. 만든 뒤에 바뀌지 않는다.

    - `estimate`: 거짓이면 추정 등급으로 읽은 앞말을 모름과 똑같이 다룬다.
    - `irregular`: 거짓이면 `내가`·`제가`·`네가`·`누가`로 바꾸지 않는다.
    - `on_unknown`: 앞말을 읽지 못했을 때의 동작. `"both"`(두 형태를 함께), `"with_final"`(받침형),
      `"without_final"`(무받침형), `"raise"`(`UnknownForewordError`)나 콜백이다. 콜백은 앞말,
      조사의 세 형태 `(받침 뒤, 받침 없는 말 뒤, ㄹ 뒤)`, 판정을 받아 붙일 문자열을 돌려준다.
    - `both_style`: 두 형태를 함께 적는 형식.
    - `readings`: 낱말 → 발음 사전. 키는 여러 낱말이어도 되고, 앞말에서 끝의 문장부호와 괄호를 뺀
      자리에 맞춘다. 값은 한글로 끝나는 문자열이나 `Final`이다.
    - `resolver`: 앞말을 읽지 못했을 때 끝 덩어리(끝의 문장부호와 괄호를 뺀 마지막 낱말)를 받아
      발음이나 `Final`을 돌려주는 콜백. 모르면 `None`을 돌려준다. 읽을 것이 없거나 어디를
      읽을지 알 수 없으면(`공지 [Java]`) 부르지 않는다.
    """

    __slots__ = ("_both_style", "_estimate", "_irregular", "_on_unknown", "_readings", "_resolver")

    def __init__(
        self,
        *,
        estimate: bool = True,
        irregular: bool = True,
        on_unknown: UnknownAction | UnknownCallback = "both",
        both_style: BothStyle = "은(는)",
        readings: Mapping[str, Reading] | None = None,
        resolver: Resolver | None = None,
    ) -> None:
        if not callable(on_unknown) and on_unknown not in _UNKNOWN_ACTIONS:
            raise ValueError(
                f"on_unknown은 {_UNKNOWN_ACTIONS} 중 하나나 콜백이어야 한다: {on_unknown!r}"
            )
        if both_style not in BOTH_STYLES:
            raise ValueError(f"both_style은 {BOTH_STYLES} 중 하나여야 한다: {both_style!r}")
        if resolver is not None and not callable(resolver):
            raise TypeError(f"resolver는 콜백이거나 None이어야 한다: {resolver!r}")
        self._estimate = estimate
        self._irregular = irregular
        self._on_unknown = on_unknown
        self._both_style = both_style
        self._readings = ReadingTable(readings) if readings else None
        self._resolver = resolver

    if TYPE_CHECKING:

        @overload
        def pick(self, word: Word, josa: CommonJosa, *, reading: Reading | None = None) -> str: ...
        @overload
        def pick(
            self, word: Word, josa: str | tuple[str, str], *, reading: Reading | None = None
        ) -> str: ...

    def pick(
        self, word: Word, josa: str | tuple[str, str], *, reading: Reading | None = None
    ) -> str:
        """앞말에 맞는 조사만 돌려준다. 대명사 불규칙에서도 규칙형(`가`)이다."""
        resolved = resolve_josa(josa)
        if isinstance(word, str):
            return self._choose(word, resolved, reading)
        text = _number_to_text(word)
        return self._choose(text, resolved, reading, _is_not_a_number(text))

    if TYPE_CHECKING:

        @overload
        def attach(
            self, word: Word, josa: CommonJosa, *, reading: Reading | None = None
        ) -> str: ...
        @overload
        def attach(
            self, word: Word, josa: str | tuple[str, str], *, reading: Reading | None = None
        ) -> str: ...

    def attach(
        self, word: Word, josa: str | tuple[str, str], *, reading: Reading | None = None
    ) -> str:
        """앞말에 조사를 붙인다. `나`·`저`·`너`·`누구` + 이/가에서만 앞말이 바뀐다."""
        resolved = resolve_josa(josa)
        if isinstance(word, str):
            text = word
            form = self._choose(text, resolved, reading)
        else:
            text = _number_to_text(word)
            return text + self._choose(text, resolved, reading, _is_not_a_number(text))
        if resolved.is_subject and self._irregular:
            irregular = irregular_subject(text)
            if irregular is not None:
                return irregular
        return text + form

    def judge(self, word: Word, *, reading: Reading | None = None) -> Judgment:
        """앞말의 끝소리와 그것을 어떻게 알았는지를 돌려준다.

        `irregular`와 `on_unknown`은 결과에 영향을 주지 않는다. `estimate`를 꺼도 추정한 끝소리와
        등급을 그대로 알려 준다.
        """
        if isinstance(word, str):
            return _to_judgment(word, self._judge(word, reading))
        text = _number_to_text(word)
        return _to_judgment(text, self._judge(text, reading, _is_not_a_number(text)))

    def _judge(self, word: str, reading: Reading | None, unreadable: bool = False) -> Verdict:
        """세 공개 함수가 함께 쓰는 판정. 순서는 reading → readings → 읽기 → resolver다.

        `unreadable`은 수로 받은 앞말이 `nan`, `inf`, 지수 표기일 때 참이다. 글자로 읽지 않는다.
        """
        if reading is not None:
            return verdict_from(reading, Source.GIVEN)
        if unreadable:
            return UNREADABLE
        verdict, end = read(word)
        if self._readings is not None:
            found = self._readings.find(word, end)
            if found is not None:
                return found
        if self._resolver is not None and not self._is_usable(verdict):
            chunk = last_chunk(word, end)
            answer = self._resolver(chunk) if chunk else None
            if answer is not None:
                return verdict_from(answer, Source.RESOLVER)
        return verdict

    def _is_usable(self, verdict: Verdict) -> bool:
        return verdict[0] != UNKNOWN and (self._estimate or verdict[1] is not Grade.ESTIMATED)

    def _choose(
        self, word: str, josa: Josa, reading: Reading | None, unreadable: bool = False
    ) -> str:
        if josa.invariant:
            return josa.with_final
        verdict = self._judge(word, reading, unreadable)
        if self._is_usable(verdict):
            return josa.forms[verdict[0]]
        return self._choose_unknown(word, josa, verdict)

    def _choose_unknown(self, word: str, josa: Josa, verdict: Verdict) -> str:
        action = self._on_unknown
        if callable(action):
            without_final, after_rieul, with_final = josa.forms
            forms = (with_final, without_final, after_rieul)
            return _checked_form(action(word, forms, _to_judgment(word, verdict)))
        if action == "both":
            return josa.both[self._both_style]
        if action == "with_final":
            return josa.with_final
        if action == "without_final":
            return josa.without_final
        raise UnknownForewordError(
            f"앞말의 끝소리를 알 수 없다: {word!r} + {josa.notation!r}", word, josa.notation
        )


def _checked_form(form: object) -> str:
    if not isinstance(form, str):
        raise TypeError(f"on_unknown 콜백은 문자열을 돌려줘야 한다: {form!r}")
    return form


def _to_judgment(word: str, verdict: Verdict) -> Judgment:
    final, grade, source = verdict
    return Judgment(FINALS[final], grade, source, irregular_subject(word))


def _is_not_a_number(text: str) -> bool:
    """수를 바꾼 문자열에 글자가 있는가(`nan`, `inf`, `1e+16`). 영어처럼 읽으면 안 된다."""
    return not text.isascii() or any(char.isalpha() for char in text)


def _number_to_text(word: object) -> str:
    """문자열이 아닌 앞말을 문자열로 바꾼다. 수가 아니면 `ForewordTypeError`."""
    if isinstance(word, (int, float)) and not isinstance(word, bool):
        return str(word)
    # 이 둘은 불러오는 데 시간이 걸려서 필요할 때만 불러온다
    from decimal import Decimal
    from fractions import Fraction

    if isinstance(word, (Decimal, Fraction)):
        return str(word)
    raise ForewordTypeError(f"앞말은 문자열이나 수여야 한다: {type(word).__name__} 값 {word!r}")
