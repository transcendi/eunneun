"""예외 계층과 메시지에 넣을 값의 표기."""

from __future__ import annotations

# 메시지에 싣는 값의 최대 길이. 내장 `int()`의 오류 메시지가 입력을 200자까지 싣는 것과 같다
_MAX_SHOWN = 200


def shorten(value: object) -> str:
    """메시지에 넣을 값의 `repr`. 길면 가운데를 `...`으로 줄인다.

    앞말에 맞는 조사는 끝이 정하므로 끝도 남긴다. 줄이지 않은 값은 예외의 속성에 둔다.
    """
    if isinstance(value, str) and len(value) > _MAX_SHOWN:
        # 긴 글 전체의 repr을 만들지 않는다. 이어 붙인 글도 상한보다 길어서 아래에서 가운데가 빠진다
        value = value[:_MAX_SHOWN] + value[-_MAX_SHOWN:]
    return shorten_text(repr(value))


def describe(value: object) -> str:
    """메시지에 넣을, 호출하는 쪽이 넘긴 값의 표기. 문자열이 아니면 타입만 적는다.

    자리를 바꿔 넘긴 객체에 든 비밀 값이 로그에 남지 않도록 객체의 `repr`은 부르지 않는다.
    """
    if value is None:
        return "None"
    if isinstance(value, str):
        return shorten(str.__str__(value))
    return f"{type(value).__name__} 타입"


def shorten_text(text: str) -> str:
    """메시지에 그대로 넣을 글. 길면 가운데를 `...`으로 줄인다."""
    if len(text) <= _MAX_SHOWN + 2:  # repr이 붙이는 따옴표 둘
        return text
    return f"{text[: _MAX_SHOWN // 2]}...{text[-_MAX_SHOWN // 2 :]}"


class EunneunError(Exception):
    """이 패키지가 내는 예외의 상위 클래스."""


class JosaNotationError(EunneunError, ValueError):
    """알아볼 수 없는 조사 표기나 순서를 뒤집은 튜플. `josa`에 입력이 들어 있다."""

    # 기본값은 pickle이 메시지만으로 예외를 다시 만들 수 있게 하려고 둔다
    def __init__(self, message: str, josa: object = None) -> None:
        super().__init__(message)
        self.josa = josa


class WordTypeError(EunneunError, TypeError):
    """앞말이 문자열도 수도 아니다. 메시지에는 타입만 적고 값은 싣지 않는다."""


class ReadingError(EunneunError, ValueError):
    """주입한 발음을 읽을 수 없다. `word`에 낱말이, `reading`에 그 발음이 들어 있다.

    낱말은 `reading`으로 주었으면 앞말, `readings`면 사전의 키, `resolver`면 콜백에 넘긴 낱말이다.
    사전의 키가 잘못됐으면 `word`가 그 키이고 `reading`은 None이다.
    """

    def __init__(self, message: str, word: object = None, reading: object = None) -> None:
        super().__init__(message)
        self.word = word
        self.reading = reading


class TemplateError(EunneunError, ValueError):
    """포맷 문자열에 조사를 잘못 적었다."""


class UnknownWordError(EunneunError):
    """`on_unknown="raise"`일 때 앞말을 읽지 못했다. `word`와 `josa`에 입력이 들어 있다."""

    def __init__(self, message: str, word: str = "", josa: object = None) -> None:
        super().__init__(message)
        self.word = word
        self.josa = josa
