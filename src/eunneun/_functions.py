"""모듈 수준 함수. 기본 설정 인스턴스의 같은 이름의 메서드에 그대로 넘긴다.

바운드 메서드를 그대로 내보내지 않는다. 함수에 속성을 붙이거나 인자의 수를 세는 곳(Django의
`register.filter`)에서 쓸 수 없고, 타입 검사기가 타입을 추론에 맡기게 된다. 시그니처와 docstring은
메서드와 같게 적는다.
"""

from __future__ import annotations

from ._core import Eunneun

TYPE_CHECKING = False
if TYPE_CHECKING:
    from ._types import Judgment
    from .typing import JosaNotation, Reading, Word

_default = Eunneun()


def pick(word: Word, josa: JosaNotation, *, reading: Reading | None = None) -> str:
    """앞말에 맞는 조사만 돌려준다. 대명사 불규칙에서도 규칙형(`가`)이다."""
    return _default.pick(word, josa, reading=reading)


def attach(word: Word, josa: JosaNotation, *, reading: Reading | None = None) -> str:
    """앞말에 조사를 붙인다. `나`·`저`·`너`·`누구` + 이/가에서만 앞말이 바뀐다."""
    return _default.attach(word, josa, reading=reading)


def judge(word: Word, *, reading: Reading | None = None) -> Judgment:
    """앞말의 끝소리와 그것을 어떻게 알았는지를 돌려준다.

    `irregular`와 `on_unknown`은 결과에 영향을 주지 않는다. `resolver`를 부르는 조건은 `pick`과
    같고, `resolver`가 발음을 돌려주면 그 발음의 판정이다. 돌려주지 않으면 `estimate`를 꺼도
    추정한 끝소리와 등급을 그대로 알려 준다.
    """
    return _default.judge(word, reading=reading)


def format(template: str, /, *args: object, **kwargs: object) -> str:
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
    return _default.format(template, *args, **kwargs)
