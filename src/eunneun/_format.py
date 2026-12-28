"""문장 포맷. 포맷 문자열을 글자 조각과 필드로 나눠 이어 붙이고 조사 자리마다 인스턴스에 묻는다.

앞말을 읽는 방법은 모른다. 임포트 시간 때문에 `Eunneun.format`을 처음 부를 때 불러온다.
"""

from __future__ import annotations

from string import Formatter
from unicodedata import normalize

from ._errors import TemplateError, WordTypeError, shorten, shorten_text
from ._josa import looks_like_josa, resolve_josa

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import TypeAlias

    from ._josa import Josa

    # (앞의 글, 조사, 포맷한 값, 포맷하기 전의 값) → 이어 붙일 글. 값이 없는 조사 자리(`{~:은}`)면
    # 포맷한 값이 None이다
    Attach: TypeAlias = Callable[[str, Josa, str | None, object], str]

# 값 없이 조사 자리만 적는 필드의 이름(`{~:은}`)
_SITE = "~"

# 문서화된 메서드 넷(parse, get_field, convert_field, format_field)만 쓴다. 상태가 없다
_FORMATTER = Formatter()


def render(
    template: str,
    args: tuple[object, ...],
    kwargs: Mapping[str, object],
    attach: Attach,
    reach: int,
    attribute_access: bool,
) -> str:
    """포맷 문자열을 조립한다.

    조사 자리에서는 그때까지 조립한 글의 끝에서 `reach`자까지만 `attach`에 넘긴다. 자리마다 글
    전체를 다시 이어 붙이지 않는다.
    """
    fields = _Fields(args, kwargs, attribute_access)
    parts: list[str] = []
    # 앞 조사 자리까지 조립한 글의 끝부분과, 거기까지 넣은 조각의 수
    before, seen = "", 0
    for literal, name, spec, conversion in _FORMATTER.parse(template):
        if literal:
            parts.append(literal)
        if name is None:
            continue
        spec = spec or ""
        standard, notation = _split_spec(spec)
        is_site = _first_name(name) == _SITE
        if is_site and (name != _SITE or conversion or standard or not notation):
            raise TemplateError(
                f"'{{~}}'에는 '{{~:은}}'처럼 조사만 적는다: {_source(name, conversion, spec)}"
            )
        if not notation:
            parts.append(fields.format(name, conversion, spec))
            continue
        josa = resolve_josa(notation)
        value: object = None
        text: str | None = None
        if not is_site:
            value = fields.find(name)
            if value is None or isinstance(value, bool):
                raise WordTypeError(
                    "조사를 붙일 값은 None이나 bool이 아니어야 한다: "
                    f"{_source(name, conversion, spec)}의 값 {value!r}"
                )
            value = _FORMATTER.convert_field(value, conversion)
            text = fields.apply(value, standard, (name, conversion, spec))
        before = (before + "".join(parts[seen:]))[-reach:]
        seen = len(parts)
        parts.append(attach(before, josa, text, value))
    return "".join(parts)


class _Fields:
    """인자에서 값을 찾아 포맷한다. 동작과 오류가 `str.format`과 같다.

    조사를 잘못 적어서 난 것으로 보이는 오류만 `TemplateError`로 바꾼다. `attribute_access`가
    거짓이면 속성·인덱스 접근도 `TemplateError`다.
    """

    __slots__ = ("_args", "_attribute_access", "_automatic", "_count", "_kwargs")

    def __init__(
        self, args: tuple[object, ...], kwargs: Mapping[str, object], attribute_access: bool
    ) -> None:
        self._args = args
        self._kwargs = kwargs
        self._attribute_access = attribute_access
        self._count = 0  # 자동 번호
        self._automatic: bool | None = None  # 첫 번호가 나오면 정해진다

    def find(self, name: str) -> object:
        """필드 이름(`0`, `name`, `user.name`, `a[0]`, 빈 문자열)이 가리키는 값."""
        first = _first_name(name)
        # 본문의 필드와 스펙 안의 중첩 필드가 모두 여기를 지난다. 값을 찾기 전에 막는다
        if not self._attribute_access and first != name:
            raise TemplateError(
                "attribute_access=False이면 필드에 속성이나 인덱스 접근을 적을 수 없다: "
                f"{shorten(name)}"
            )
        if not first or first.isdecimal():
            name = self._numbered(name, automatic=not first)
        try:
            value, _ = _FORMATTER.get_field(name, self._args, self._kwargs)
        except IndexError:
            first = _first_name(name)
            if first.isdecimal() and int(first) >= len(self._args):
                raise IndexError(
                    f"Replacement index {int(first)} out of range for positional args tuple"
                ) from None
            raise
        except KeyError as error:
            if _looks_like_site(name):
                raise TemplateError(
                    f"값이 없는 조사 자리는 공백 없이 '{{~:은}}'처럼 적는다: {shorten(name)}"
                ) from error
            raise
        return value

    def _numbered(self, name: str, *, automatic: bool) -> str:
        if self._automatic is None:
            self._automatic = automatic
        elif self._automatic != automatic:
            # str.format과 같은 메시지다
            kinds = "automatic field numbering", "manual field specification"
            before, after = kinds if self._automatic else reversed(kinds)
            raise ValueError(f"cannot switch from {before} to {after}")
        if not automatic:
            return name
        self._count += 1
        return f"{self._count - 1}{name}"

    def format(self, name: str, conversion: str | None, spec: str, depth: int = 1) -> str:
        """값을 찾아 변환과 표준 포맷 스펙을 적용한 문자열."""
        value = _FORMATTER.convert_field(self.find(name), conversion)
        return self.apply(value, spec, (name, conversion, spec), depth)

    def apply(
        self, value: object, standard: str, field: tuple[str, str | None, str], depth: int = 1
    ) -> str:
        """표준 포맷 스펙을 적용한 문자열. `field`는 오류에 적을 필드의 이름, 변환, 스펙이다."""
        filled = self.expand(standard, depth)
        try:
            text: str = _FORMATTER.format_field(value, filled)
        except ValueError as error:
            if not _has_hangul_text(standard):
                raise
            # 조사를 잘못 적은 것일 가능성이 크다
            raise TemplateError(
                f"포맷 스펙으로 값을 포맷할 수 없다: {_source(*field)} "
                f"({shorten_text(str(error))}). 조사를 적은 것이면 마지막 콜론 뒤에 공백 없이 "
                "적는다('{name:은}', '{price:,:은}'). 그 밖의 한글은 필드 밖 본문에 적는다"
            ) from error
        return text

    def expand(self, spec: str, depth: int = 1) -> str:
        """스펙 안의 중첩 필드(`{x:>{width}}`)를 채운다. 중첩 필드의 스펙에는 더 넣을 수 없다."""
        if "{" not in spec:
            return spec
        if not depth:
            raise ValueError("Max string recursion exceeded")
        parts: list[str] = []
        for literal, name, inner, conversion in _FORMATTER.parse(spec):
            parts.append(literal)
            if name is None:
                continue
            inner = inner or ""
            if _first_name(name) == _SITE or _split_spec(inner)[1]:
                raise TemplateError(
                    "포맷 스펙 안의 필드에는 조사를 적을 수 없다: "
                    f"{_source(name, conversion, inner)}"
                )
            parts.append(self.format(name, conversion, inner, depth - 1))
        return "".join(parts)


def _split_spec(spec: str) -> tuple[str, str]:
    """포맷 스펙을 (표준 포맷 스펙, 조사 표기)로 나눈다. 조사가 없으면 조사 표기는 빈 문자열이다.

    중첩 필드를 채우기 전의 스펙을 본다. 값으로 들어온 글자는 조사로 해석하지 않는다.
    """
    standard, _, last = spec.rpartition(":")
    return (standard, last) if looks_like_josa(last) else (spec, "")


def _has_hangul_text(spec: str) -> bool:
    """적은 그대로의 스펙에 한글 음절이 있는가. 중첩 필드의 이름(`{x:>{너비}}`)은 보지 않는다."""
    if spec.isascii():
        return False
    return any(
        "가" <= char <= "힣"
        for literal, *_ in _FORMATTER.parse(spec)
        for char in normalize("NFC", literal)
    )


def _looks_like_site(name: str) -> bool:
    """값이 없는 조사 자리(`{~:은}`)를 잘못 적은 이름인가(`{~은}`, `{ ~:은}`)."""
    mark, notation = name.strip()[:1], name.strip()[1:].strip()
    return mark == _SITE and (not notation or looks_like_josa(notation))


def _first_name(name: str) -> str:
    """필드 이름에서 속성·인덱스 접근을 뺀 앞부분. `user.name` → `user`."""
    return name.partition(".")[0].partition("[")[0]


def _source(name: str, conversion: str | None, spec: str) -> str:
    """오류 메시지에 넣을 필드의 원문."""
    return shorten(
        "{" + name + (f"!{conversion}" if conversion else "") + (f":{spec}" if spec else "") + "}"
    )
