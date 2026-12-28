"""앞말에 맞는 한글 조사(은/는, 이/가, 을/를)를 고르는 라이브러리."""

from ._core import Eunneun
from ._errors import (
    EunneunError,
    ForewordTypeError,
    JosaNotationError,
    ReadingError,
    TemplateError,
    UnknownForewordError,
)
from ._types import Batchim, Grade, Judgment, Source

__all__ = [
    "Batchim",
    "Eunneun",
    "EunneunError",
    "ForewordTypeError",
    "Grade",
    "JosaNotationError",
    "Judgment",
    "ReadingError",
    "Source",
    "TemplateError",
    "UnknownForewordError",
    "attach",
    "format",
    "judge",
    "pick",
]

# 모듈 수준 함수는 기본 설정 인스턴스의 메서드다. 설정을 바꾸려면 `Eunneun`을 만든다
_default = Eunneun()
pick = _default.pick
attach = _default.attach
format = _default.format
judge = _default.judge
