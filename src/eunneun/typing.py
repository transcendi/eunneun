"""타입 힌트에 쓰는 이름. `from eunneun.typing import Resolver`처럼 직접 불러온다.

임포트 시간 때문에 `import eunneun`은 이 모듈을 불러오지 않는다.
"""

from collections.abc import Callable
from decimal import Decimal
from fractions import Fraction
from typing import Literal, TypeAlias

from ._josa import JosaForms
from ._types import Batchim, Judgment

__all__ = [
    "BothStyle",
    "CommonJosa",
    "JosaNotation",
    "Reading",
    "Resolver",
    "UnknownAction",
    "UnknownCallback",
    "Word",
]

Word: TypeAlias = str | int | float | Decimal | Fraction
"""앞말. bool은 정적으로는 막지 못하고 실행할 때 `WordTypeError`다."""

Reading: TypeAlias = str | Batchim
"""한글로 끝나는 발음이나 끝소리."""

CommonJosa: TypeAlias = Literal[
    "은/는",
    "이/가",
    "을/를",
    "과/와",
    "으로/로",
    "아/야",
    "으로서/로서",
    "으로써/로써",
    "으로부터/로부터",
    "으로는/로는",
    "으론/론",
    "과는/와는",
    "은커녕/는커녕",
    "이나/나",
    "이나마/나마",
    "이든/든",
    "이든지/든지",
    "이란/란",
    "이랑/랑",
    "이며/며",
    "이고/고",
    "이라/라",
    "이라고/라고",
    "이라는/라는",
    "이라도/라도",
    "이라면/라면",
    "이라서/라서",
    "이면/면",
    "이니까/니까",
    "이지만/지만",
    "이야말로/야말로",
    "이다/다",
    "이야/야",
    "이에요/예요",
    "이었다/였다",
    "이네요/네요",
    "이죠/죠",
    "이여/여",
    "이시여/시여",
]
"""편집기 자동 완성에 띄울, 자주 쓰는 표기. 늘어날 수 있다. 이 밖의 표기도 `str`로 받는다."""

JosaNotation: TypeAlias = CommonJosa | str | tuple[str, str]
"""조사 표기. 문자열이나 (받침형, 무받침형) 튜플이다."""

BothStyle: TypeAlias = Literal["은(는)", "(은)는", "는(은)", "(는)은", "은/는"]
"""두 형태를 함께 적는 형식."""

UnknownAction: TypeAlias = Literal["both", "with_batchim", "without_batchim", "raise"]
"""앞말을 읽지 못했을 때의 동작. 콜백은 `UnknownCallback`이다."""

UnknownCallback: TypeAlias = Callable[[str, JosaForms, Judgment], str]
"""(앞말, 조사의 형태, 판정) → 붙일 문자열."""

Resolver: TypeAlias = Callable[[str], Reading | None]
"""끝 덩어리 → 발음. 모르면 None."""
