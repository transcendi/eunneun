"""타입 테스트. mypy와 pyright의 엄격 모드가 검사하고 실행하지는 않는다(I4, Y7).

`# type: ignore`를 단 줄은 오류가 나야 한다. 오류가 없으면 두 검사기 모두 실패한다.
"""

# pyright: reportUnnecessaryTypeIgnoreComment=true

from collections.abc import Callable
from decimal import Decimal
from fractions import Fraction

from typing_extensions import assert_type

import eunneun
from eunneun import Batchim, Eunneun, Grade, JosaForms, Judgment, Source, attach, judge, pick
from eunneun.typing import (
    BothStyle,
    CommonJosa,
    JosaNotation,
    Reading,
    Resolver,
    UnknownAction,
    UnknownCallback,
    Word,
)

# 앞말
assert_type(pick("책", "은/는"), str)
assert_type(attach(3, "은/는"), str)
assert_type(attach(2.5, "은/는"), str)
assert_type(attach(Decimal("1.5"), "은/는"), str)
assert_type(attach(Fraction(1, 2), "은/는"), str)
attach(None, "은/는")  # type: ignore[arg-type]
attach(b"x", "은/는")  # type: ignore[arg-type]

# 조사: 자주 쓰는 표기, 임의의 문자열, 튜플
some_josa: str = "이나마/나마"
assert_type(attach("책", "관/완"), str)
assert_type(attach("책", some_josa), str)
assert_type(attach("책", ("관", "완")), str)
assert_type(attach("책", "은"), str)
assert_type(attach("책", some_josa if some_josa else ("관", "완")), str)
for listed_josa in ("은/는", "관/완", ("관", "완")):
    assert_type(attach("책", listed_josa), str)
attach("책", None)  # type: ignore[arg-type]
attach("책", ("은", "는", "을"))  # type: ignore[arg-type]


def with_common_josa(josa: CommonJosa) -> str:
    return pick("책", josa)


with_common_josa("은/는")
with_common_josa("관/완")  # type: ignore[arg-type]


# 이 라이브러리를 감싸는 함수
def wrap(word: Word, josa: JosaNotation, reading: Reading | None = None) -> str:
    return attach(word, josa, reading=reading)


def make(resolver: Resolver, action: UnknownAction | UnknownCallback, style: BothStyle) -> Eunneun:
    return Eunneun(resolver=resolver, on_unknown=action, both_style=style)


assert_type(wrap(3, "은/는", Batchim.OTHER), str)
assert_type(wrap("책", ("관", "완")), str)
wrap(None, "은/는")  # type: ignore[arg-type]
wrap("책", 3)  # type: ignore[arg-type]
assert_type(make({"google": "구글"}.get, "raise", "은/는"), Eunneun)
make(len, "raise", "은/는")  # type: ignore[arg-type]
make({"google": "구글"}.get, "ignore", "은/는")  # type: ignore[arg-type]
make({"google": "구글"}.get, "raise", "을(를)")  # type: ignore[arg-type]

# 함수를 값으로 넘길 때
attach_function: Callable[[str, str], str] = attach
attach_method: Callable[[str, str], str] = Eunneun().attach

# 발음
assert_type(pick("MP3", "은/는", reading="엠피스리"), str)
assert_type(pick("MP3", "은/는", reading=Batchim.NONE), str)
assert_type(judge("MP3", reading="엠피스리"), Judgment)
pick("MP3", "은/는", reading=3)  # type: ignore[arg-type]
pick("MP3", "은/는", "엠피스리")  # type: ignore[call-arg]

# 판정 결과
judgment = judge("나")
assert_type(judgment.batchim, Batchim)
assert_type(judgment.grade, Grade)
assert_type(judgment.source, Source)
assert_type(judgment.irregular, str | None)
judgment.batchim = Batchim.NONE  # type: ignore[misc]


# 참·거짓으로 쓰는 것은 pyright만 찾는다
def has_batchim(word: str) -> bool:
    if judge(word).batchim:  # pyright: ignore[reportGeneralTypeIssues]
        return True
    return judge(word).batchim not in (Batchim.NONE, Batchim.UNKNOWN)


# 문장 포맷
assert_type(eunneun.format("{name:은} {:,:을}", 1000, name="책"), str)
assert_type(eunneun.format("{self:은} {template:은}", self="책", template="사과"), str)
eunneun.format(None)  # type: ignore[arg-type]
eunneun.format(template="책")  # type: ignore[call-arg]


# 설정
def on_unknown(word: str, forms: JosaForms, judgment: Judgment) -> str:
    assert_type(forms.with_batchim, str)
    assert_type(forms.without_batchim, str)
    assert_type(forms.after_rieul, str)
    assert_type(forms.both, str)
    _ = forms.last  # type: ignore[attr-defined]
    return forms.both


def on_unknown_with_a_tuple(word: str, forms: tuple[str, str, str], judgment: Judgment) -> str:
    return forms[0]


def resolver(chunk: str) -> str | Batchim | None:
    return None


ko = Eunneun(
    estimate=False,
    irregular=False,
    on_unknown=on_unknown,
    both_style="은/는",
    readings={"google": "구글", "slack": Batchim.OTHER},
    resolver=resolver,
    attribute_access=False,
)
Eunneun(on_unknown=on_unknown_with_a_tuple)  # type: ignore[arg-type]
assert_type(ko.pick("책", "은/는"), str)
assert_type(ko.attach("책", "은/는"), str)
assert_type(ko.judge("책"), Judgment)
assert_type(ko.format("{:은}", "책"), str)
only_strings: dict[str, str] = {"google": "구글"}
Eunneun(readings=only_strings, resolver=only_strings.get, on_unknown="raise")
Eunneun(readings=[("google", "구글")])  # type: ignore[arg-type]
Eunneun(on_unknown="ignore")  # type: ignore[arg-type]
Eunneun(both_style="을(를)")  # type: ignore[arg-type]
Eunneun(estimate="false")  # type: ignore[arg-type]
Eunneun(irregular=0)  # type: ignore[arg-type]
Eunneun(attribute_access="no")  # type: ignore[arg-type]
Eunneun(False)  # type: ignore[call-arg]

# 예외가 싣는 입력
assert_type(eunneun.UnknownWordError("", "Google", "은/는").word, str)
assert_type(eunneun.ReadingError("", "slack", "slack").word, object)
assert_type(eunneun.ReadingError("", "slack", "slack").reading, object)
_ = eunneun.ReadingError("").josa  # type: ignore[attr-defined]
