"""예외 계층."""

from __future__ import annotations


class EunneunError(Exception):
    """이 패키지가 내는 예외의 상위 클래스."""


class JosaNotationError(EunneunError, ValueError):
    """알아볼 수 없는 조사 표기. `josa`에 입력이 들어 있다."""

    # 기본값은 pickle이 메시지만으로 예외를 다시 만들 수 있게 하려고 둔다
    def __init__(self, message: str, josa: object = None) -> None:
        super().__init__(message)
        self.josa = josa


class ForewordTypeError(EunneunError, TypeError):
    """앞말이 문자열도 수도 아니다."""


class ReadingError(EunneunError, ValueError):
    """주입한 발음을 읽을 수 없다."""


class TemplateError(EunneunError, ValueError):
    """포맷 문자열의 조사 자리 문법 오류."""


class UnknownForewordError(EunneunError):
    """`on_unknown="raise"`일 때 앞말을 읽지 못했다. `word`와 `josa`에 입력이 들어 있다."""

    def __init__(self, message: str, word: str = "", josa: object = None) -> None:
        super().__init__(message)
        self.word = word
        self.josa = josa
