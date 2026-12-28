"""조사 모델. 표기를 해석해 형태를 정하고 병기 표기를 만든다. 앞말을 읽는 방법은 모른다."""

from __future__ import annotations

from functools import lru_cache
from unicodedata import normalize

from ._errors import JosaNotationError
from ._types import NONE, OTHER

TYPE_CHECKING = False
if TYPE_CHECKING:
    from typing import NoReturn, TypeAlias, TypeGuard

# (받침형, 무받침형)
Pair: TypeAlias = "tuple[str, str]"

BOTH_STYLES = ("은(는)", "(은)는", "는(은)", "(는)은", "은/는")

# 앞말 전체가 정확히 이 낱말이고 조사가 이/가일 때의 불규칙형. NFD로 들어온 앞말도 같은 낱말이다.
_IRREGULAR_SUBJECTS = {
    "나": "내가",
    "저": "제가",
    "너": "네가",
    "누구": "누가",
    "\u1102\u1161": "내가",
    "\u110c\u1165": "제가",
    "\u1102\u1165": "네가",
    "\u1102\u116e\u1100\u116e": "누가",
}

# ── 쌍의 방향을 정하는 규칙 ─────────────────────────────────────────────────

# 기본 쌍 (받침형, 무받침형). 뒤에 같은 글자가 이어져도 된다(은커녕/는커녕, 과는/와는).
_BASIC_PAIRS = (("은", "는"), ("이", "가"), ("을", "를"), ("과", "와"), ("아", "야"))
# '이'가 뒤 모음과 합쳐져 줄어드는 쌍 (이에요/예요, 이어서/여서, 이었다/였다)
_CONTRACTED_PAIRS = (("이에", "예"), ("이어", "여"), ("이었", "였"))
# '으'가 붙거나 빠지는 조사의 첫 음절. 론은 로 + ㄴ이다
_RO = ("로", "론")

# ── 한 형태 표기의 내장 목록 ────────────────────────────────────────────────
# 확실한 것만 둔다. 여기에 없는 한 형태는 규칙으로 알 수 있을 때만 받고, 아니면 오류다.

# 형태가 바뀌지 않는 조사
INVARIANT_FORMS = (
    # 2판 벡터의 불변 조사
    *("에", "에서", "도", "만", "의", "까지", "부터", "에게", "한테", "께서", "처럼", "보다"),
    *("마다", "조차"),
    # tossi가 불변으로 등록한 조사
    *("께", "뿐", "밖에", "같이", "마저", "마냥", "커녕"),
    # 그 밖에 표준어에서 형태가 하나뿐인 조사
    *("만큼", "대로", "하고", "치고", "더러", "보고"),
    # '이' 뒤에 'ㅂ니다'가 붙어 받침과 상관없이 같은 서술격 조사
    *("입니다", "입니까"),
)

# '이'가 빠진 꼴. 앞에 '이'를 붙이면 받침형이 된다
_DROPPED_I_FORMS = (
    *("여", "시여", "나", "나마", "란", "든", "든지", "랑", "며", "고", "야말로", "라도"),
    *("다", "라", "라고", "라는", "라서", "라면", "면", "니까", "지만", "네요", "죠"),
)

# 무받침형 → 받침형
WITHOUT_FINAL_FORMS = {
    **{form: "이" + form for form in _DROPPED_I_FORMS},
    "예요": "이에요",
    "였다": "이었다",
}

# 두 조사에 걸쳐서 받지 않는 한 형태 → 대신 적을 표기
AMBIGUOUS_FORMS = {
    "야": "'아/야'(부르는 말) 또는 '이야/야'(서술)",
}
# '에' + '요'가 아니라 '이에요/예요'를 잘못 적었을 가능성이 큰 첫 두 음절
MISTAKEN_PREFIXES = ("에요", "에여", "에용")


class Josa:
    """조사 하나. 형태 셋과 병기 표기를 들고 있다. 만든 뒤에 바꾸지 않는다."""

    __slots__ = ("both", "forms", "invariant", "is_subject", "notation")

    def __init__(self, notation: object, with_final: str, without_final: str) -> None:
        self.notation = notation
        # ㄹ 뒤에서는 받침형이 '으'로 시작하는 조사만 무받침형을 쓴다
        after_rieul = without_final if with_final.startswith("으") else with_final
        # 끝소리 정수(NONE, RIEUL, OTHER)로 바로 꺼낸다
        self.forms = (without_final, after_rieul, with_final)
        self.invariant = with_final == without_final
        self.is_subject = with_final == "이" and without_final == "가"
        self.both = _both_forms(with_final, without_final)

    @property
    def with_final(self) -> str:
        return self.forms[OTHER]

    @property
    def without_final(self) -> str:
        return self.forms[NONE]


def irregular_subject(word: str) -> str | None:
    """이/가가 붙을 때 앞말까지 바뀌는 대명사면 그 전체(`내가`)."""
    # 긴 앞말은 해시를 구하는 데에도 길이만큼 시간이 든다. 가장 긴 키가 NFD로 적은 '누구'다
    return _IRREGULAR_SUBJECTS.get(word) if len(word) <= 4 else None


def _both_forms(with_final: str, without_final: str) -> dict[str, str]:
    """병기 형식 → 병기 표기. 조사마다 적어 두지 않고 두 형태에서 계산한다."""
    if with_final == without_final:
        return dict.fromkeys(BOTH_STYLES, with_final)
    slash = f"{with_final}/{without_final}"
    short, long = sorted((with_final, without_final), key=len)
    if long.endswith(short):
        optional = f"({long[: -len(short)]}){short}"
        return {**dict.fromkeys(BOTH_STYLES, optional), "은/는": slash}
    size = 0
    while with_final[-size - 1] == without_final[-size - 1]:
        size += 1
    cut = -size or None
    a, b, tail = with_final[:cut], without_final[:cut], with_final[len(with_final) - size :]
    return {
        "은(는)": f"{a}({b}){tail}",
        "(은)는": f"({a}){b}{tail}",
        "는(은)": f"{b}({a}){tail}",
        "(는)은": f"({b}){a}{tail}",
        "은/는": slash,
    }


def resolve_josa(josa: object) -> Josa:
    """조사 표기(문자열 또는 (받침형, 무받침형) 튜플)를 해석한다. 해석 결과는 캐시한다."""
    if isinstance(josa, str):
        # str의 하위 클래스(문자열 열거형 등)는 내용만 쓴다
        return _parse(josa if type(josa) is str else str.__str__(josa))
    if _is_string_pair(josa):
        with_final, without_final = josa
        return _parse_tuple(str.__str__(with_final), str.__str__(without_final))
    raise _not_a_form_pair(josa)


def _is_string_pair(josa: object) -> TypeGuard[Pair]:
    return (
        _is_tuple(josa) and len(josa) == 2 and isinstance(josa[0], str) and isinstance(josa[1], str)
    )


def _is_tuple(value: object) -> TypeGuard[tuple[object, ...]]:
    return isinstance(value, tuple)


def _not_a_form_pair(josa: object) -> JosaNotationError:
    return JosaNotationError(
        f"조사는 문자열이나 한글로 적은 (받침형, 무받침형) 튜플이어야 한다: {josa!r}", josa
    )


def _is_hangul(form: str) -> bool:
    """한글 음절로만 이루어진, 비어 있지 않은 문자열인가."""
    return form != "" and all("가" <= char <= "힣" for char in form)


def looks_like_josa(text: str) -> bool:
    """포맷 스펙에 적은 글이 조사 표기의 꼴인가. 한글 음절과 `/`, `(`, `)`로만 이루어져 있다."""
    if text.isascii():
        return False
    letters = normalize("NFC", text).replace("/", "").replace("(", "").replace(")", "")
    return _is_hangul(letters)


@lru_cache(maxsize=256)
def _parse_tuple(with_final: str, without_final: str) -> Josa:
    notation = (with_final, without_final)
    # NFD로 들어온 표기는 합쳐서 해석한다
    with_final, without_final = normalize("NFC", with_final), normalize("NFC", without_final)
    if not (_is_hangul(with_final) and _is_hangul(without_final)):
        raise _not_a_form_pair(notation)
    return Josa(notation, with_final, without_final)


@lru_cache(maxsize=256)
def _parse(notation: str) -> Josa:
    composed = normalize("NFC", notation)
    if _is_hangul(composed):
        pair = _from_single(notation, composed)
    elif "/" in composed:
        pair = _from_slash(notation, composed)
    else:
        pair = _from_parentheses(notation, composed)
    with_final, without_final = pair
    if with_final == "이" + without_final:
        _reject_misspelled_copula(notation, without_final)
    return Josa(notation, with_final, without_final)


def _from_slash(notation: str, composed: str) -> Pair:
    """`A/B`."""
    first, _, second = composed.partition("/")
    if not (_is_hangul(first) and _is_hangul(second)):
        raise _unreadable(notation)
    return _orient(first, second) or _raise_undirected(notation)


def _from_parentheses(notation: str, composed: str) -> Pair:
    """`A(B)`, `(A)B`와 뒤에 같은 글자가 이어진 꼴(`은(는)커녕`, `(은)는커녕`)."""
    first, opened, rest = composed.partition("(")
    second, closed, tail = rest.partition(")")
    if not (opened and closed and _is_hangul(second) and _is_hangul(first + tail)):
        raise _unreadable(notation)
    if first:
        return _orient(first + tail, second + tail) or _raise_undirected(notation)
    # (은)는커녕은 은커녕/는커녕이다. 괄호 안의 형태와 짝이 되는 글자 수를 모르므로
    # 긴 것부터 맞춰 본다
    for size in range(len(tail), 0, -1):
        pair = _orient(second + tail[size:], tail)
        if pair is not None:
            return pair
    # (이)라고는 앞의 '이'가 붙거나 빠지는 표기다
    return _orient(second + tail, tail) or _raise_undirected(notation)


def _unreadable(notation: str) -> JosaNotationError:
    return JosaNotationError(
        f"조사 표기를 알아볼 수 없다: {notation!r}. "
        "'은/는', '은(는)', '(으)로', '은'처럼 한글 음절로 적는다",
        notation,
    )


def _raise_undirected(notation: str) -> NoReturn:
    raise JosaNotationError(
        f"어느 쪽이 받침형인지 알 수 없는 조사 표기다: {notation!r}. "
        "(받침형, 무받침형) 튜플로 넘긴다",
        notation,
    )


def _orient(a: str, b: str) -> Pair | None:
    """두 형태의 순서와 상관없이 (받침형, 무받침형)을 돌려준다. 규칙으로 알 수 없으면 None."""
    if _is_pair(a, b):
        return a, b
    if _is_pair(b, a):
        return b, a
    return None


def _is_pair(with_final: str, without_final: str) -> bool:
    if with_final == "으" + without_final:
        return without_final.startswith(_RO)
    return with_final == "이" + without_final or any(
        with_final.startswith(a)
        and without_final.startswith(b)
        and with_final[len(a) :] == without_final[len(b) :]
        for a, b in (*_BASIC_PAIRS, *_CONTRACTED_PAIRS)
    )


def _from_single(notation: str, form: str) -> Pair:
    """한 형태만 적은 표기. 내장 목록의 정확한 일치를 먼저 보고 그다음 규칙을 본다."""
    if form in INVARIANT_FORMS:
        return form, form
    if form in WITHOUT_FINAL_FORMS:
        return WITHOUT_FINAL_FORMS[form], form
    if form in AMBIGUOUS_FORMS:
        raise _rejected(notation, AMBIGUOUS_FORMS[form])
    pair = _from_single_by_rule(form)
    if pair is not None:
        return pair
    if form.startswith(MISTAKEN_PREFIXES):
        raise _rejected(notation, f"'이{form}/예{form[1:]}'")
    if form.startswith(INVARIANT_FORMS):
        # 불변 조사 뒤에 글자가 이어진 꼴 (에서는, 까지도)
        return form, form
    raise JosaNotationError(
        f"한 형태만으로는 알 수 없는 조사 표기다: {notation!r}. "
        "'이라고/라고'처럼 '받침형/무받침형' 쌍으로 적는다",
        notation,
    )


def _from_single_by_rule(form: str) -> Pair | None:
    first, rest = form[0], form[1:]
    if first == "이" and rest:
        for a, b in _CONTRACTED_PAIRS:
            # '이에'는 '이에요'일 때만 줄어든다. '이에게'는 이름 뒤의 '이' + '에게'다
            if form.startswith(a) and (a != "이에" or rest.startswith(MISTAKEN_PREFIXES)):
                return form, b + form[len(a) :]
        return form, rest
    if first == "으" and rest.startswith(_RO):
        return form, rest
    if first in _RO:
        return "으" + form, form
    if rest and first in ("가", "아"):
        # 이/가와 아/야 뒤에는 다른 글자가 붙지 않는다. '아니다'를 아/야로 읽지 않는다
        return None
    for a, b in _BASIC_PAIRS:
        if first in (a, b):
            return a + rest, b + rest
    return None


def _reject_misspelled_copula(notation: str, rest: str) -> None:
    """'이' + rest / rest로 붙이면 맞춤법에 어긋나는 쌍(이에요/에요, 이였다/였다)을 막는다."""
    if rest.startswith("입니"):
        raise _rejected(notation, f"'{rest}'")
    if rest.startswith((*MISTAKEN_PREFIXES, "예")):
        a, b = "이에", "예"
    elif rest.startswith("어") or (rest.startswith("여") and len(rest) > 1):
        a, b = "이어", "여"
    elif rest.startswith(("었", "였")):
        a, b = "이었", "였"
    else:
        return
    raise _rejected(notation, f"'{a}{rest[1:]}/{b}{rest[1:]}'")


def _rejected(notation: str, instead: str) -> JosaNotationError:
    return JosaNotationError(
        f"받지 않는 조사 표기다: {notation!r}. 대신 이렇게 적는다: {instead}", notation
    )
