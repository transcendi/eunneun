"""인스턴스. 설정을 들고 읽기와 조사를 잇는다. 발음 주입과 모를 때의 동작은 여기에서만 적용한다."""

from __future__ import annotations

from collections.abc import Mapping

from ._dictionary import ReadingTable, letter_at, verdict_from
from ._errors import UnknownWordError, WordTypeError, describe, shorten
from ._josa import BOTH_STYLES, Josa, JosaForms, irregular_subject, resolve_josa
from ._reading import REACH, last_chunk, read
from ._skipping import LOOKBACK
from ._types import BATCHIMS, UNKNOWN, UNREADABLE, Grade, Judgment, Source, Verdict

TYPE_CHECKING = False
if TYPE_CHECKING:
    from .typing import (
        BothStyle,
        JosaNotation,
        Reading,
        Resolver,
        UnknownAction,
        UnknownCallback,
        Word,
    )

_UNKNOWN_ACTIONS = ("both", "with_batchim", "without_batchim", "raise")


class Eunneun:
    """설정을 담은 인스턴스. 만든 뒤에 바뀌지 않는다.

    - `estimate`: 거짓이면 추정 등급으로 읽은 앞말을 모름과 똑같이 다룬다.
    - `irregular`: 거짓이면 `내가`·`제가`·`네가`·`누가`로 바꾸지 않는다.
    - `on_unknown`: 앞말을 읽지 못했을 때의 동작. `"both"`(두 형태를 함께),
      `"with_batchim"`(받침형), `"without_batchim"`(무받침형), `"raise"`(`UnknownWordError`)나
      콜백이다. 콜백은 앞말, 조사의 형태(`JosaForms`), 판정을 받아 붙일 문자열을 돌려준다.
      `forms.both`를 돌려주면 `"both"`와 같다.
    - `both_style`: 두 형태를 함께 적는 형식.
    - `readings`: 낱말 → 발음 사전. 키는 여러 낱말이어도 되고, 앞말에서 끝의 문장부호와 괄호를 뺀
      자리에 맞춘다. 값은 한글로 끝나는 문자열이나 `Batchim`이다.
    - `resolver`: 앞말을 읽지 못했을 때 끝 덩어리(끝의 문장부호와 괄호를 뺀 마지막 낱말)를 받아
      발음이나 `Batchim`을 돌려주는 콜백. 모르면 `None`을 돌려준다. 읽을 것이 없거나 어디를
      읽을지 알 수 없으면(`공지 [Java]`) 부르지 않는다.
    - `attribute_access`: 거짓이면 `format`의 포맷 문자열에서 값의 속성(`{user.name}`)과 인덱스
      (`{items[0]}`)에 접근할 수 없다. 외부에서 받은 번역 파일을 포맷 문자열로 쓸 때 끈다.
    """

    __slots__ = (
        "_attribute_access",
        "_both_style",
        "_estimate",
        "_irregular",
        "_on_unknown",
        "_readings",
        "_resolver",
    )

    def __init__(
        self,
        *,
        estimate: bool = True,
        irregular: bool = True,
        on_unknown: UnknownAction | UnknownCallback = "both",
        both_style: BothStyle = "은(는)",
        readings: Mapping[str, Reading] | None = None,
        resolver: Resolver | None = None,
        attribute_access: bool = True,
    ) -> None:
        if not callable(on_unknown) and on_unknown not in _UNKNOWN_ACTIONS:
            raise ValueError(
                f"on_unknown은 {_UNKNOWN_ACTIONS} 중 하나나 콜백이어야 한다: {describe(on_unknown)}"
            )
        if both_style not in BOTH_STYLES:
            raise ValueError(f"both_style은 {BOTH_STYLES} 중 하나여야 한다: {describe(both_style)}")
        if readings is not None and not _is_mapping(readings):
            raise TypeError(
                f"readings는 낱말 → 발음 매핑이거나 None이어야 한다: {describe(readings)}"
            )
        if resolver is not None and not callable(resolver):
            raise TypeError(f"resolver는 콜백이거나 None이어야 한다: {describe(resolver)}")
        _check_switch("estimate", estimate)
        _check_switch("irregular", irregular)
        _check_switch("attribute_access", attribute_access)
        self._estimate = estimate
        self._irregular = irregular
        self._on_unknown = on_unknown
        self._both_style = both_style
        self._readings = ReadingTable(readings) if readings else None
        self._resolver = resolver
        self._attribute_access = attribute_access

    def __repr__(self) -> str:
        """기본값과 다른 설정만 적는다. 발음 사전은 낱말의 수만, 콜백은 이름만 적는다."""
        options: list[str] = []
        if not self._estimate:
            options.append("estimate=False")
        if not self._irregular:
            options.append("irregular=False")
        if callable(self._on_unknown):
            options.append(f"on_unknown={_callback_name(self._on_unknown)}")
        elif self._on_unknown != "both":
            options.append(f"on_unknown={self._on_unknown!r}")
        if self._both_style != "은(는)":
            options.append(f"both_style={self._both_style!r}")
        if self._readings is not None:
            options.append(f"readings=<{len(self._readings)}개>")
        if self._resolver is not None:
            options.append(f"resolver={_callback_name(self._resolver)}")
        if not self._attribute_access:
            options.append("attribute_access=False")
        return f"{type(self).__name__}({', '.join(options)})"

    def pick(self, word: Word, josa: JosaNotation, *, reading: Reading | None = None) -> str:
        """앞말에 맞는 조사만 돌려준다. 대명사 불규칙에서도 규칙형(`가`)이다."""
        resolved = resolve_josa(josa)
        if isinstance(word, str):
            return self._choose(word, resolved, reading)
        text = _number_to_text(word)
        return self._choose(text, resolved, reading, _is_not_a_number(text), is_number=True)

    def attach(self, word: Word, josa: JosaNotation, *, reading: Reading | None = None) -> str:
        """앞말에 조사를 붙인다. `나`·`저`·`너`·`누구` + 이/가에서만 앞말이 바뀐다."""
        resolved = resolve_josa(josa)
        if isinstance(word, str):
            text = word
            form = self._choose(text, resolved, reading)
        else:
            text = _number_to_text(word)
            form = self._choose(text, resolved, reading, _is_not_a_number(text), is_number=True)
        if resolved.is_subject and self._irregular:
            irregular = irregular_subject(text)
            if irregular is not None:
                return irregular
        return text + form

    def judge(self, word: Word, *, reading: Reading | None = None) -> Judgment:
        """앞말의 끝소리와 그것을 어떻게 알았는지를 돌려준다.

        `irregular`와 `on_unknown`은 결과에 영향을 주지 않는다. `resolver`를 부르는 조건은 `pick`과
        같고, `resolver`가 발음을 돌려주면 그 발음의 판정이다. 돌려주지 않으면 `estimate`를 꺼도
        추정한 끝소리와 등급을 그대로 알려 준다.
        """
        if isinstance(word, str):
            return _to_judgment(word, self._judge(word, reading))
        text = _number_to_text(word)
        return _to_judgment(text, self._judge(text, reading, _is_not_a_number(text), True))

    def format(self, template: str, /, *args: object, **kwargs: object) -> str:
        """`str.format` 문법의 포맷 문자열을 채우고 조사를 붙인다.

        - `{name:은}`: 값을 넣고 조사를 붙인다. 표준 포맷 스펙이 있으면 그 뒤에 적는다
          (`{price:,:을}`).
        - `{~:은}`: 값 없이 조사만 붙인다. 값과 조사 사이에 글자가 있을 때 쓴다
          (`<b>{name}</b>{~:은}`).

        조사는 값이 아니라 그 자리까지 조립된 글에 맞춘다. 조사를 적지 않은 필드는 `str.format`과
        같다. 앞말을 읽지 못하면 `on_unknown` 콜백과 `UnknownWordError`는 포맷한 값을 앞말로
        받고, `{~:은}`에서는 조립된 글의 끝부분을 받는다.

        포맷 문자열은 `str.format`처럼 값의 속성을 따라가 비밀 값까지 읽을 수 있다. 외부에서 받은
        번역 파일처럼 믿을 수 없는 포맷 문자열은 `Eunneun(attribute_access=False)`의 `format`에
        넘기고, 값은 문자열과 수만 넘긴다. 그래도 넘긴 이름은 전부 쓸 수 있고, 폭과 정밀도로 큰
        문자열을 만들 수 있다.
        """
        from ._format import render

        reach = REACH if self._readings is None else max(REACH, self._readings.reach)
        return render(template, args, kwargs, self._attach_to_text, reach, self._attribute_access)

    def _attach_to_text(self, before: str, josa: Josa, text: str | None, value: object) -> str:
        """조립된 글 `before`에 이어 붙일 글. `text`는 `value`를 포맷한 글이다.

        값이 없는 조사 자리(`text`가 None)면 조사만, 아니면 포맷한 값과 조사다. 판정은 조립된 글로
        하고, 모를 때 콜백과 예외에는 포맷한 값이나 조립된 글의 끝부분을 앞말로 넘긴다.
        """
        if text is None:
            return self._choose(before, josa, None, reported_word=before[-LOOKBACK:])
        # 앞의 글이 글자로 끝나면 값이 앞말 전체가 아니다(`{a}{b:이}`에 안, 나 → 안나가)
        if josa.is_subject and self._irregular and not letter_at(before, len(before) - 1):
            irregular = irregular_subject(text)
            if irregular is not None:
                return irregular
        # attach가 글자로 읽지 않는 수는 여기에서도 읽지 않는다. 포맷한 글에 글자가 없으면
        # (`{x:,.0f}`) 읽는다. 정수는 str로 바꿔도 글자가 없다. 자릿수가 많으면 바꿀 때 오류가
        # 나므로(4,300자리 제한) 바꾸지 않는다
        is_number = unreadable = False
        if not isinstance(value, str):
            has_letters = _is_not_a_number(text)
            # 수 타입인지가 결과를 바꾸는 것은 글자나 소수점이 있을 때뿐이다
            is_number = (has_letters or "." in text) and _is_number(value)
            unreadable = (
                is_number
                and has_letters
                and not _is_written_as_int(value)
                and _is_not_a_number(str(value))
            )
        return text + self._choose(before + text, josa, None, unreadable, text, is_number)

    def _judge(
        self,
        word: str,
        reading: Reading | None,
        unreadable: bool = False,
        is_number: bool = False,
    ) -> Verdict:
        """공개 함수들이 함께 쓰는 판정. 순서는 reading → readings → 읽기 → resolver다.

        `unreadable`은 수로 받은 앞말이 `nan`, `inf`, 지수 표기일 때 참이다. 글자로 읽지 않는다.
        `is_number`는 앞말이 수로 받은 값이거나 그 값을 포맷한 글로 끝날 때 참이다.
        """
        if reading is not None:
            return verdict_from(reading, Source.GIVEN, word)
        if unreadable:
            return UNREADABLE
        verdict, end = read(word, is_number)
        if self._readings is not None:
            found = self._readings.find(word, end)
            if found is not None:
                return found
        if self._resolver is not None and not self._is_usable(verdict):
            chunk = last_chunk(word, end)
            answer = self._resolver(chunk) if chunk else None
            if answer is not None:
                return verdict_from(answer, Source.RESOLVER, chunk)
        return verdict

    def _is_usable(self, verdict: Verdict) -> bool:
        return verdict[0] != UNKNOWN and (self._estimate or verdict[1] is not Grade.ESTIMATED)

    def _choose(
        self,
        word: str,
        josa: Josa,
        reading: Reading | None,
        unreadable: bool = False,
        reported_word: str | None = None,
        is_number: bool = False,
    ) -> str:
        """`word`에 맞는 조사.

        `reported_word`는 모를 때 콜백과 예외에 넘길 앞말이다. 없으면 `word`를 넘긴다.
        """
        if josa.invariant:
            return josa.with_batchim
        verdict = self._judge(word, reading, unreadable, is_number)
        if self._is_usable(verdict):
            return josa.forms[verdict[0]]
        return self._choose_unknown(word if reported_word is None else reported_word, josa, verdict)

    def _choose_unknown(self, word: str, josa: Josa, verdict: Verdict) -> str:
        action = self._on_unknown
        if callable(action):
            without_batchim, after_rieul, with_batchim = josa.forms
            both = josa.both[self._both_style]
            forms = JosaForms(with_batchim, without_batchim, after_rieul, both)
            return _checked_form(action(word, forms, _to_judgment(word, verdict)))
        if action == "both":
            return josa.both[self._both_style]
        if action == "with_batchim":
            return josa.with_batchim
        if action == "without_batchim":
            return josa.without_batchim
        raise UnknownWordError(
            f"앞말의 끝소리를 알 수 없다: {shorten(word)} + {shorten(josa.notation)}. 발음을 알면 "
            "pick과 attach의 reading이나 Eunneun의 readings, resolver로 알려 준다",
            word,
            josa.notation,
        )


def _callback_name(callback: object) -> str:
    """`log_unknown`, `dict.get`, `<lambda>`. 이름이 없는 객체는 타입만 적는다(`<partial>`).

    객체의 `repr`은 길거나 비밀 값이 들어 있을 수 있어 부르지 않는다.
    """
    name = getattr(callback, "__qualname__", None)
    if not isinstance(name, str):
        return f"<{type(callback).__name__}>"
    return name.rpartition("<locals>.")[2]


def _is_mapping(value: object) -> bool:
    return isinstance(value, Mapping)


def _check_switch(name: str, value: object) -> None:
    # 설정 파일이나 환경 변수에서 온 "false"를 참으로 받지 않는다
    if not isinstance(value, bool):
        raise TypeError(
            f"{name}는 True나 False여야 한다: {type(value).__name__} 타입. "
            "설정 파일이나 환경 변수에서 읽은 값은 bool로 바꿔 넘긴다"
        )


def _checked_form(form: object) -> str:
    if not isinstance(form, str):
        raise TypeError(f"on_unknown 콜백은 문자열을 돌려줘야 한다: {describe(form)}")
    return form


def _to_judgment(word: str, verdict: Verdict) -> Judgment:
    batchim, grade, source = verdict
    return Judgment(BATCHIMS[batchim], grade, source, irregular_subject(word))


def _is_not_a_number(text: str) -> bool:
    """수를 바꾼 문자열에 글자가 있는가(`nan`, `inf`, `1e+16`). 영어처럼 읽으면 안 된다."""
    return not text.isascii() or any(char.isalpha() for char in text)


def _is_number(value: object) -> bool:
    if isinstance(value, (int, float)):
        return not isinstance(value, bool)
    # 이 둘은 불러오는 데 시간이 걸려서 필요할 때만 불러온다
    from decimal import Decimal
    from fractions import Fraction

    return isinstance(value, (Decimal, Fraction))


def _is_written_as_int(value: object) -> bool:
    """`str()`이 int와 같은 정수인가. `str`을 바꾼 하위 클래스(3.10의 `IntEnum`)는 아니다."""
    if not isinstance(value, int):
        return False
    kind = type(value)
    # int의 `__str__`은 `__repr__`을 부른다. 3.11부터 IntEnum의 `__str__`은 `int.__repr__`이다
    return kind.__str__ is int.__repr__ or (
        kind.__str__ is int.__str__ and kind.__repr__ is int.__repr__
    )


def _number_to_text(word: object) -> str:
    """문자열이 아닌 앞말을 문자열로 바꾼다. 수가 아니면 `WordTypeError`."""
    if _is_number(word):
        return str(word)
    # 잘못 넘긴 객체에 든 비밀 값이 로그에 남지 않도록 값은 싣지 않는다
    if word is None:
        found, advice = "None", ""
    elif isinstance(word, bool):
        found, advice = f"bool({word})", ""
    elif isinstance(word, (bytes, bytearray)):
        found, advice = f"{type(word).__name__} 타입", ". decode()로 문자열로 바꿔 넘긴다"
    else:
        found = f"{type(word).__name__} 타입"
        advice = ". 지연 번역 문자열처럼 글을 나타내는 객체면 str()로 바꿔 넘긴다"
    raise WordTypeError(f"앞말은 문자열이나 수여야 한다: {found}{advice}")
