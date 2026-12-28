"""타입 테스트. mypy와 pyright의 엄격 모드가 검사하고 실행하지는 않는다(I4, Y7).

`# type: ignore`를 단 줄은 오류가 나야 한다. 오류가 없으면 두 검사기 모두 실패한다.
"""

# pyright: reportUnnecessaryTypeIgnoreComment=true

from collections.abc import Callable
from decimal import Decimal
from fractions import Fraction

from typing_extensions import assert_type

import eunneun
from eunneun import Batchim, Eunneun, Grade, Judgment, Source, attach, judge, pick
from eunneun._typing import CommonJosa

# 앞말
assert_type(pick("책", "은/는"), str)
assert_type(attach(3, "은/는"), str)
assert_type(attach(2.5, "은/는"), str)
assert_type(attach(Decimal("1.5"), "은/는"), str)
assert_type(attach(Fraction(1, 2), "은/는"), str)
attach(None, "은/는")  # type: ignore[call-overload]
attach(b"x", "은/는")  # type: ignore[call-overload]

# 조사: 자주 쓰는 표기, 임의의 문자열, 튜플
some_josa: str = "이나마/나마"
assert_type(attach("책", "관/완"), str)
assert_type(attach("책", some_josa), str)
assert_type(attach("책", ("관", "완")), str)
assert_type(attach("책", "은"), str)
assert_type(attach("책", some_josa if some_josa else ("관", "완")), str)
for listed_josa in ("은/는", "관/완", ("관", "완")):
    assert_type(attach("책", listed_josa), str)
attach("책", None)  # type: ignore[call-overload]
attach("책", ("은", "는", "을"))  # type: ignore[arg-type]


def with_common_josa(josa: CommonJosa) -> str:
    return pick("책", josa)


with_common_josa("은/는")
with_common_josa("관/완")  # type: ignore[arg-type]
# 함수를 값으로 넘길 때
attach_function: Callable[[str, str], str] = attach
attach_method: Callable[[str, str], str] = Eunneun().attach

# 발음
assert_type(pick("MP3", "은/는", reading="엠피스리"), str)
assert_type(pick("MP3", "은/는", reading=Batchim.NONE), str)
assert_type(judge("MP3", reading="엠피스리"), Judgment)
pick("MP3", "은/는", reading=3)  # type: ignore[call-overload]
pick("MP3", "은/는", "엠피스리")  # type: ignore[call-overload]

# 판정 결과
judgment = judge("나")
assert_type(judgment.batchim, Batchim)
assert_type(judgment.grade, Grade)
assert_type(judgment.source, Source)
assert_type(judgment.irregular, str | None)
judgment.batchim = Batchim.NONE  # type: ignore[misc]


# 문장 포맷
assert_type(eunneun.format("{name:은} {:,:을}", 1000, name="책"), str)
assert_type(eunneun.format("{self:은} {template:은}", self="책", template="사과"), str)
eunneun.format(None)  # type: ignore[arg-type]
eunneun.format(template="책")  # type: ignore[call-arg]


# 설정
def on_unknown(word: str, forms: tuple[str, str, str], judgment: Judgment) -> str:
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
)
assert_type(ko.pick("책", "은/는"), str)
assert_type(ko.attach("책", "은/는"), str)
assert_type(ko.judge("책"), Judgment)
assert_type(ko.format("{:은}", "책"), str)
only_strings: dict[str, str] = {"google": "구글"}
Eunneun(readings=only_strings, resolver=only_strings.get, on_unknown="raise")
Eunneun(on_unknown="ignore")  # type: ignore[arg-type]
Eunneun(both_style="을(를)")  # type: ignore[arg-type]
Eunneun(False)  # type: ignore[call-arg]

# 예외가 싣는 입력
assert_type(eunneun.UnknownForewordError("", "Google", "은/는").word, str)
