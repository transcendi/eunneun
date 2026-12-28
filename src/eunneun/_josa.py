"""조사 모델. 표기를 해석해 형태를 정하고 병기 표기를 만든다. 앞말을 읽는 방법은 모른다."""

from __future__ import annotations

from collections import namedtuple
from functools import lru_cache
from unicodedata import normalize

from ._errors import JosaNotationError, describe, shorten_text
from ._hangul import hangul_batchim
from ._types import NONE, OTHER

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Iterable
    from typing import NamedTuple, NoReturn, TypeAlias, TypeGuard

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

# 조사 표기 하나의 길이 상한(글자 수). 여러 조사를 이어 적은 쌍도 30자를 넘지 않고, NFD로 적으면
# 한 음절이 세 글자까지 늘어난다. 괄호 표기의 해석은 길이의 제곱에 비례하므로 상한이 필요하다
MAX_NOTATION = 100

# ── 한 형태 표기의 내장 목록 ────────────────────────────────────────────────
# 확실한 것만 둔다. 여기에 있거나 아래 '이어 적은 조사'의 표에 맞는 한 형태만 받고, 아니면 오류다.

# 형태가 바뀌지 않는 조사
INVARIANT_FORMS = (
    # 2판 벡터의 불변 조사
    *("에", "에서", "도", "만", "의", "까지", "부터", "에게", "한테", "께서", "처럼", "보다"),
    *("마다", "조차"),
    # tossi가 불변으로 등록한 조사
    *("께", "뿐", "밖에", "같이", "마저", "마냥", "커녕"),
    # 그 밖에 표준어에서 형태가 하나뿐인 조사
    *("만큼", "대로", "하고", "치고", "더러", "보고", "에다", "에다가"),
    # '이' 뒤에 'ㅂ니다'가 붙어 받침과 상관없이 같은 서술격 조사
    *("입니다", "입니까", "입니다만"),
    # 불변 조사에 'ㄴ'이 붙어 줄어든 꼴
    *("에선", "에겐", "한텐", "께선", "까진", "부턴", "보단"),
)

# '이'가 빠진 꼴. 앞에 '이'를 붙이면 받침형이 된다
_DROPPED_I_FORMS = (
    *("여", "시여", "나", "나마", "란", "든", "든지", "랑", "며", "고", "야말로", "라도"),
    *("다", "라", "라고", "라는", "라서", "라면", "면", "니까", "지만", "네요", "죠"),
    *("거나", "라며", "라고는"),
)

# 무받침형 → 받침형
WITHOUT_BATCHIM_FORMS = {
    **{form: "이" + form for form in _DROPPED_I_FORMS},
    "예요": "이에요",
    "였다": "이었다",
}

# 줄어드는 쌍의 받침형 가운데 한 형태로 받는 것. 이어폰처럼 조사가 아닌 낱말이 있어서 열거한다
_CONTRACTED_FORMS = frozenset(
    (
        *("이에요", "이에여", "이에용"),
        *("이어", "이어서", "이어야", "이어도", "이어요", "이어라"),
        *("이었다", "이었고", "이었지만", "이었는데", "이었으며", "이었으나", "이었으면"),
        *("이었으니", "이었으니까", "이었습니다", "이었습니까", "이었습니다만"),
        *("이었어", "이었어요", "이었어도"),
        *("이었던", "이었을", "이었음", "이었지", "이었죠", "이었네", "이었네요", "이었거나"),
    )
)

# 한 형태로 받는 조사와 그 쌍. 뒤에 다른 조사를 이어 적을 수 있는지는 아래 `_TAILS`가 정한다
SINGLE_FORMS: tuple[tuple[str, Pair], ...] = (
    *((form, (form, form)) for form in INVARIANT_FORMS),
    *(
        (form, pair)
        for pair in (*_BASIC_PAIRS, ("으로", "로"), ("으론", "론"))
        for form in pair
        if form != "야"  # AMBIGUOUS_FORMS에 있다
    ),
    *(
        (form, (with_batchim, without_batchim))
        for without_batchim, with_batchim in WITHOUT_BATCHIM_FORMS.items()
        for form in (with_batchim, without_batchim)
    ),
    *(
        (form, (form, b + form[len(a) :]))
        for a, b in _CONTRACTED_PAIRS
        for form in _CONTRACTED_FORMS
        if form.startswith(a)
    ),
    ("이야", ("이야", "야")),
)
_HEADS = dict(SINGLE_FORMS)

# ── 이어 적은 조사(에서는, 로부터, 까지도) ──────────────────────────────────
# 앞 조각마다 뒤에 올 수 있는 조각을 적는다. 조각마다 다시 이 표를 본다(에서 + 부터 + 는).
# 흔히 이어 적는 것만 둔다. 빠진 것은 쌍이나 튜플로 적을 수 있지만, 잘못 받은 것은 오류 없이 틀린다.

_ENDINGS = ("도", "의", "요", "입니다", "입니까", "입니다만")
_AFTER_CASE = (
    *("는", *_ENDINGS),
    *("까지", "부터", "만", "마저", "조차", "밖에", "처럼", "보다", "만큼"),
)
_TAILS: dict[str, tuple[str, ...]] = {
    # 받침에 따라 형태가 바뀌는 조사
    **dict.fromkeys(("은", "는"), ("커녕", "요")),
    **dict.fromkeys(("을", "를"), ("요",)),
    **dict.fromkeys(("과", "와"), _AFTER_CASE),
    **dict.fromkeys(("으로", "로"), (*_AFTER_CASE, "서", "써", "나", "라도", "든", "든지", "선")),
    # 자리를 나타내는 조사. '서'와 '써'는 으로/로, 에게, 한테 뒤에만 온다
    **dict.fromkeys(("께", "께서", "서", "써"), _AFTER_CASE),
    "에서": (*_AFTER_CASE, "야"),
    "에": (*_AFTER_CASE, "나", "라도"),
    **dict.fromkeys(("에게", "한테"), (*_AFTER_CASE, "서", "로")),
    # 뜻을 더하는 조사
    **dict.fromkeys(("하고", "치고", "더러", "보고"), ("는", "도", "만", "요")),
    **dict.fromkeys(("마저", "조차", "밖에", "마다", "같이"), _ENDINGS),
    "보다": (*_ENDINGS, "야"),
    "대로": (*_ENDINGS, "만"),
    "만": (*_ENDINGS, "으론"),
    "뿐": (*_ENDINGS, "만"),
    "까지": (*_ENDINGS, "만", "밖에", "야"),
    **dict.fromkeys(("부터", "만큼", "처럼"), (*_ENDINGS, "만", "밖에")),
    "도": ("요",),
    # '이'가 붙거나 빠지는 조사. 한 형태로는 '이'가 붙은 꼴만 받는다
    "이라고": ("는", "도", "만", "까지", "요"),
    "이랑": ("은", "도", "만", "요"),
    **dict.fromkeys(("이고", "이면", "이라면", "이라서", "이니까", "이지만", "이든지"), ("요",)),
}
# 받침에 따라 바뀌는 조사가 앞 조각에 맞는 형태로 붙는 자리(만은, 까지가, 뿐이다)
_TOPIC = (("은", "는"),)
_ANY_PAIR = (
    *(("은", "는"), ("이", "가"), ("을", "를"), ("과", "와"), ("으로", "로")),
    *(
        (with_batchim, without_batchim)
        for without_batchim, with_batchim in WITHOUT_BATCHIM_FORMS.items()
        # 여와 시여는 부르는 말에만 붙고, 나머지 셋은 앞말에 바로 붙는 꼴만 받는다
        if without_batchim not in ("여", "시여", "거나", "라며", "라고는")
    ),
)
_AGREEING_TAILS: dict[str, tuple[Pair, ...]] = {
    **dict.fromkeys(("마저", "조차", "밖에", "마다", "같이", "보다", "대로", "처럼"), _TOPIC),
    **dict.fromkeys(("만", "뿐", "까지", "부터", "만큼", "에서", "에게", "한테"), _ANY_PAIR),
}

# 두 조사에 걸쳐서 받지 않는 한 형태 → 대신 적을 표기
AMBIGUOUS_FORMS = {
    "야": "'아/야'(부르는 말) 또는 '이야/야'(서술)",
}
# '에' + '요'가 아니라 '이에요/예요'를 잘못 적었을 가능성이 큰 첫 두 음절
MISTAKEN_PREFIXES = ("에요", "에여", "에용")


if TYPE_CHECKING:

    class _Forms(NamedTuple):
        """`JosaForms`의 필드."""

        with_batchim: str
        """받침 뒤에 오는 형태(`은`, `으로`)."""
        without_batchim: str
        """받침 없는 말 뒤에 오는 형태(`는`, `로`)."""
        after_rieul: str
        """ㄹ 받침 뒤에 오는 형태(`은`, `로`)."""
        both: str
        """두 형태를 함께 적은 표기(`은(는)`, `(으)로`). 인스턴스의 `both_style`을 따른다."""

else:
    # 임포트 시간 때문에 실행할 때는 typing.NamedTuple을 쓰지 않는다
    _Forms = namedtuple("_Forms", ("with_batchim", "without_batchim", "after_rieul", "both"))


class JosaForms(_Forms):
    """조사의 형태. `on_unknown` 콜백이 두 번째 인자로 받는다.

    - `with_batchim`: 받침 뒤에 오는 형태(`은`, `으로`)
    - `without_batchim`: 받침 없는 말 뒤에 오는 형태(`는`, `로`)
    - `after_rieul`: ㄹ 받침 뒤에 오는 형태(`은`, `로`)
    - `both`: 두 형태를 함께 적은 표기(`은(는)`, `(으)로`). 인스턴스의 `both_style`을 따른다
    """

    __slots__ = ()


class Josa:
    """조사 하나. 형태 셋과 병기 표기를 들고 있다. 만든 뒤에 바꾸지 않는다."""

    __slots__ = ("both", "forms", "invariant", "is_subject", "notation")

    def __init__(self, notation: object, with_batchim: str, without_batchim: str) -> None:
        self.notation = notation
        # ㄹ 뒤에서는 받침형이 '으'로 시작하는 조사만 무받침형을 쓴다
        after_rieul = without_batchim if with_batchim.startswith("으") else with_batchim
        # 끝소리 정수(NONE, RIEUL, OTHER)로 바로 꺼낸다
        self.forms = (without_batchim, after_rieul, with_batchim)
        self.invariant = with_batchim == without_batchim
        self.is_subject = with_batchim == "이" and without_batchim == "가"
        self.both = _both_forms(with_batchim, without_batchim)

    @property
    def with_batchim(self) -> str:
        return self.forms[OTHER]

    @property
    def without_batchim(self) -> str:
        return self.forms[NONE]


def irregular_subject(word: str) -> str | None:
    """이/가가 붙을 때 앞말까지 바뀌는 대명사면 그 전체(`내가`)."""
    # 긴 앞말은 해시를 구하는 데에도 길이만큼 시간이 든다. 가장 긴 키가 NFD로 적은 '누구'다
    return _IRREGULAR_SUBJECTS.get(word) if len(word) <= 4 else None


def _both_forms(with_batchim: str, without_batchim: str) -> dict[str, str]:
    """병기 형식 → 병기 표기. 조사마다 적어 두지 않고 두 형태에서 계산한다."""
    if with_batchim == without_batchim:
        return dict.fromkeys(BOTH_STYLES, with_batchim)
    slash = f"{with_batchim}/{without_batchim}"
    short, long = sorted((with_batchim, without_batchim), key=len)
    if long.endswith(short):
        optional = f"({long[: -len(short)]}){short}"
        return {**dict.fromkeys(BOTH_STYLES, optional), "은/는": slash}
    size = 0
    while with_batchim[-size - 1] == without_batchim[-size - 1]:
        size += 1
    cut = -size or None
    a, b, tail = with_batchim[:cut], without_batchim[:cut], with_batchim[len(with_batchim) - size :]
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
        with_batchim, without_batchim = josa
        return _parse_tuple(str.__str__(with_batchim), str.__str__(without_batchim))
    raise _not_a_form_pair(josa)


def _is_string_pair(josa: object) -> TypeGuard[Pair]:
    return (
        _is_tuple(josa) and len(josa) == 2 and isinstance(josa[0], str) and isinstance(josa[1], str)
    )


def _is_tuple(value: object) -> TypeGuard[tuple[object, ...]]:
    return isinstance(value, tuple)


def _not_a_form_pair(josa: object) -> JosaNotationError:
    found = describe(josa)
    if _is_tuple(josa):
        if len(josa) == 2:
            found = shorten_text(f"({describe(josa[0])}, {describe(josa[1])})")
        else:
            found = f"값이 {len(josa)}개인 {found}"
    return JosaNotationError(
        f"조사는 문자열이나 한글로 적은 (받침형, 무받침형) 튜플이어야 한다: {found}", josa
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


def _check_length(notation: object, *forms: str) -> None:
    size = max(map(len, forms))
    if size > MAX_NOTATION:
        # 긴 입력을 메시지에 그대로 싣지 않는다. 입력은 예외의 `josa`에 있다
        raise JosaNotationError(
            f"조사 표기가 너무 길다: {size}자. {MAX_NOTATION}자까지 받는다", notation
        )


@lru_cache(maxsize=256)
def _parse_tuple(with_batchim: str, without_batchim: str) -> Josa:
    notation = (with_batchim, without_batchim)
    _check_length(notation, *notation)
    # NFD로 들어온 표기는 합쳐서 해석한다
    with_batchim, without_batchim = (
        normalize("NFC", with_batchim),
        normalize("NFC", without_batchim),
    )
    if not (_is_hangul(with_batchim) and _is_hangul(without_batchim)):
        raise _not_a_form_pair(notation)
    # 규칙이 방향을 모르는 쌍은 적은 순서대로 받는다
    if _orient(with_batchim, without_batchim) == (without_batchim, with_batchim):
        if without_batchim == "이" + with_batchim:
            # 순서만 바꾸면 맞춤법에 어긋나는 쌍이다(에요, 이에요)
            instead = _correct_copula(with_batchim)
            if instead is not None:
                raise _rejected(notation, instead)
        raise JosaNotationError(
            f"튜플의 순서가 반대다: {notation!r}. "
            f"(받침형, 무받침형) 순서로 적는다: {notation[::-1]!r}",
            notation,
        )
    return Josa(notation, with_batchim, without_batchim)


@lru_cache(maxsize=256)
def _parse(notation: str) -> Josa:
    _check_length(notation, notation)
    composed = normalize("NFC", notation)
    if _is_hangul(composed):
        pair = _from_single(notation, composed)
    elif "/" in composed:
        pair = _from_slash(notation, composed)
    else:
        pair = _from_parentheses(notation, composed)
    with_batchim, without_batchim = pair
    if with_batchim == "이" + without_batchim:
        instead = _correct_copula(without_batchim)
        if instead is not None:
            raise _rejected(notation, instead)
    return Josa(notation, with_batchim, without_batchim)


def _from_slash(notation: str, composed: str) -> Pair:
    """`A/B`."""
    first, _, second = composed.partition("/")
    if not (_is_hangul(first) and _is_hangul(second)):
        raise _unreadable(notation)
    return _orient(first, second) or _raise_undirected(notation)


def _from_parentheses(notation: str, composed: str) -> Pair:
    """`A(B)`, `(A)B`와 뒤에 같은 글자가 이어진 꼴(`은(는)커녕`, `(은)는커녕`)."""
    first, _, rest = composed.partition("(")
    second, closed, tail = rest.partition(")")
    if not (closed and _is_hangul(second) and _is_hangul(first + tail)):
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
        "pick과 attach에는 (받침형, 무받침형) 튜플로 넘긴다. 포맷 문자열에는 적을 수 없으므로 "
        "attach로 붙인 글을 값으로 넘긴다",
        notation,
    )


def _orient(a: str, b: str) -> Pair | None:
    """두 형태의 순서와 상관없이 (받침형, 무받침형)을 돌려준다. 규칙으로 알 수 없으면 None."""
    if _is_pair(a, b):
        return a, b
    if _is_pair(b, a):
        return b, a
    return None


def _is_pair(with_batchim: str, without_batchim: str) -> bool:
    if with_batchim == "으" + without_batchim:
        return without_batchim.startswith(_RO)
    return with_batchim == "이" + without_batchim or any(
        with_batchim.startswith(a)
        and without_batchim.startswith(b)
        and with_batchim[len(a) :] == without_batchim[len(b) :]
        for a, b in (*_BASIC_PAIRS, *_CONTRACTED_PAIRS)
    )


def _from_single(notation: str, form: str) -> Pair:
    """한 형태만 적은 표기. 내장 목록에 있거나 알려진 조사를 이어 적은 꼴만 받는다."""
    if form in AMBIGUOUS_FORMS:
        raise _rejected(notation, AMBIGUOUS_FORMS[form])
    if form.startswith(MISTAKEN_PREFIXES):
        raise _rejected(notation, f"'이{form}/예{form[1:]}'")
    pair = _from_known_form(form)
    if pair is not None:
        return pair
    if form.startswith("이"):
        # 이예요, 이였다처럼 잘못 적은 꼴이면 맞는 표기를 알려 준다. 이어폰은 잘못 적은 꼴이 아니다
        instead = _correct_copula(form[1:])
        if instead is not None and not instead.startswith(f"'{form}/"):
            raise _rejected(notation, instead)
    raise JosaNotationError(
        f"한 형태만으로는 알 수 없는 조사 표기다: {notation!r}. '이라고/라고'처럼 "
        "'받침형/무받침형' 쌍으로 적는다. 형태가 하나뿐인 조사는 pick과 attach에는 같은 것을 둘 "
        "담은 튜플로 넘기고, 포맷 문자열에는 필드 밖 본문에 그대로 적는다",
        notation,
    )


def _from_known_form(form: str) -> Pair | None:
    """한 형태로 받는 조사와 그 뒤에 이어 적은 조사에서 구한 쌍. 알려진 꼴이 아니면 None."""
    for size in range(len(form), 0, -1):
        head, tail = form[:size], form[size:]
        if head in _HEADS and _is_tail(head, tail):
            with_batchim, without_batchim = _HEADS[head]
            return with_batchim + tail, without_batchim + tail
    # 이름 뒤의 '이'(영숙이에게)
    if form.startswith("이") and _is_josa_chain(form[1:], INVARIANT_FORMS):
        return form, form[1:]
    return None


def _is_josa_chain(form: str, heads: Iterable[str]) -> bool:
    """`heads` 중 하나로 시작하고 나머지가 알려진 조사를 이어 적은 꼴인가."""
    return any(form.startswith(head) and _is_tail(head, form[len(head) :]) for head in heads)


def _is_tail(piece: str, tail: str) -> bool:
    """`piece` 뒤에 `tail`을 이어 적을 수 있는가. 빈 문자열이면 참이다."""
    if not tail:
        return True
    if _is_josa_chain(tail, _TAILS.get(piece, ())):
        return True
    without_batchim = hangul_batchim(piece) == NONE
    # 앞 조각의 받침에 맞는 형태만 온다(만은, 까지는). ㄹ로 끝나는 조각은 없다
    return _is_josa_chain(tail, [pair[without_batchim] for pair in _AGREEING_TAILS.get(piece, ())])


def _correct_copula(rest: str) -> str | None:
    """'이' + rest / rest로 붙이면 맞춤법에 어긋나는 쌍(이에요/에요, 이였다/였다)의 맞는 표기."""
    if rest.startswith("입니"):
        return f"'{rest}'"
    if rest.startswith((*MISTAKEN_PREFIXES, "예")):
        a, b = "이에", "예"
    elif rest.startswith("어") or (rest.startswith("여") and len(rest) > 1):
        a, b = "이어", "여"
    elif rest.startswith(("었", "였")):
        a, b = "이었", "였"
    else:
        return None
    return f"'{a}{rest[1:]}/{b}{rest[1:]}'"


def _rejected(notation: object, instead: str) -> JosaNotationError:
    return JosaNotationError(
        f"받지 않는 조사 표기다: {notation!r}. 대신 이렇게 적는다: {instead}", notation
    )
