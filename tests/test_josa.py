"""조사 표기와 조사 모델(J1 ~ J4, R2)."""

import json
import unicodedata
from pathlib import Path

import pytest

from eunneun import Eunneun, Final, JosaNotationError, _josa, attach, pick
from eunneun._josa import (
    AMBIGUOUS_FORMS,
    BOTH_STYLES,
    INVARIANT_FORMS,
    WITHOUT_FINAL_FORMS,
    resolve_josa,
)

CASES = json.loads(
    (Path(__file__).parent.parent / "vectors" / "v2" / "cases.json").read_text(encoding="utf-8")
)
COVERAGE: list[tuple[str, str, str]] = [
    (case["with"], case["without"], case["rieul"]) for case in CASES["coverage"]
]
PAIRS = [
    *COVERAGE,
    ("은요", "는요", "은요"),
    ("과의", "와의", "과의"),
    ("으로까지", "로까지", "로까지"),
    ("이라고는", "라고는", "이라고는"),
    ("이가", "가", "이가"),
    ("이는", "는", "이는"),
    ("이에게", "에게", "이에게"),
    ("이어서", "여서", "이어서"),
    ("이었습니다", "였습니다", "이었습니다"),
]


def forms(josa: str | tuple[str, str]) -> tuple[str, str, str]:
    """(받침 뒤, 받침 없는 말 뒤, ㄹ 뒤)."""
    return (
        pick("", josa, reading=Final.OTHER),
        pick("", josa, reading=Final.NONE),
        pick("", josa, reading=Final.RIEUL),
    )


# ── 격자: 모든 조사를 끝소리 넷과 빈 앞말에 붙인다 ──────────────────────────


@pytest.mark.parametrize("pair", PAIRS, ids="/".join)
def test_pair_grid(pair: tuple[str, str, str]) -> None:
    with_final, without_final, after_rieul = pair
    josa = f"{with_final}/{without_final}"
    assert forms(josa) == pair
    assert attach("책", josa) == "책" + with_final
    assert attach("사과", josa) == "사과" + without_final
    assert attach("물", josa) == "물" + after_rieul
    for unreadable in ("Google", "{name}", "", "🍎"):
        both = attach(unreadable, josa).removeprefix(unreadable)
        assert both == pick(unreadable, josa)
        assert both.replace("(", "").replace(")", "") != both


@pytest.mark.parametrize("josa", INVARIANT_FORMS)
@pytest.mark.parametrize("action", ["both", "with_final", "without_final", "raise"])
def test_invariant_grid(josa: str, action: str) -> None:
    ko = Eunneun(on_unknown=action)  # type: ignore[arg-type]
    for word in ("사과", "책", "물", "Google", "2024", "", " ", "🍎", "大韓民國"):
        assert ko.attach(word, josa) == word + josa
        assert ko.pick(word, josa) == josa


# ── 받는 표기 ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize("pair", PAIRS, ids="/".join)
def test_every_two_form_notation_means_the_same(pair: tuple[str, str, str]) -> None:
    a, b, _ = pair
    for notation in (f"{a}/{b}", f"{b}/{a}", f"{a}({b})", f"{b}({a})", f"({a}){b}", f"({b}){a}"):
        assert forms(notation) == pair, notation
    assert forms((a, b)) == pair
    if a.endswith(b) and a != "이가":  # (이)가는 이/가다
        assert forms(f"({a.removesuffix(b)}){b}") == pair


@pytest.mark.parametrize("style", BOTH_STYLES)
@pytest.mark.parametrize("pair", PAIRS, ids="/".join)
def test_both_forms_are_read_back(pair: tuple[str, str, str], style: str) -> None:
    # 병기로 내보낸 표기를 다시 조사로 넘기면 같은 조사다
    both = resolve_josa(f"{pair[0]}/{pair[1]}").both[style]
    if both != "(이)가" or pair[0] == "이":  # 이가/가의 병기는 이/가의 병기와 글자가 같다
        assert forms(both) == pair
        assert resolve_josa(both).both == resolve_josa(pair[0] + "/" + pair[1]).both


@pytest.mark.parametrize(
    ("notation", "expected"),
    [
        ("은(는)커녕", ("은커녕", "는커녕", "은커녕")),
        ("(은)는커녕", ("은커녕", "는커녕", "은커녕")),
        ("는(은)커녕", ("은커녕", "는커녕", "은커녕")),
        ("(는)은커녕", ("은커녕", "는커녕", "은커녕")),
        ("이에(예)요", ("이에요", "예요", "이에요")),
        ("(이에)예요", ("이에요", "예요", "이에요")),
        ("(예)이에요", ("이에요", "예요", "이에요")),
        ("(이었)였습니다", ("이었습니다", "였습니다", "이었습니다")),
        ("(와)과의", ("과의", "와의", "과의")),
        # 괄호 안이 붙거나 빠지는 표기
        ("(이)라고는", ("이라고는", "라고는", "이라고는")),
        ("(으)로부터의", ("으로부터의", "로부터의", "로부터의")),
    ],
)
def test_letters_after_the_parentheses(notation: str, expected: tuple[str, str, str]) -> None:
    assert forms(notation) == expected


@pytest.mark.parametrize(
    "josa", ["은", "은/는", "은(는)커녕", "(으)로", "에서는", ("관", "완")], ids=str
)
def test_nfd_notation_is_composed(josa: str | tuple[str, str]) -> None:
    def nfd(text: str) -> str:
        return unicodedata.normalize("NFD", text)

    decomposed = nfd(josa) if isinstance(josa, str) else (nfd(josa[0]), nfd(josa[1]))
    assert decomposed != josa
    # 형태와 병기 표기는 합친 글자로 나온다
    assert forms(decomposed) == forms(josa)
    assert pick("", decomposed) == pick("", josa)


def test_error_keeps_the_notation_as_given() -> None:
    for josa in ("야", "관/완", "이였다", "으면"):
        decomposed = unicodedata.normalize("NFD", josa)
        with pytest.raises(JosaNotationError) as caught:
            pick("", decomposed)
        assert caught.value.josa == decomposed


@pytest.mark.parametrize("pair", PAIRS, ids="/".join)
def test_with_final_form_alone(pair: tuple[str, str, str]) -> None:
    assert forms(pair[0]) == pair


@pytest.mark.parametrize("without_final", WITHOUT_FINAL_FORMS)
def test_without_final_form_alone(without_final: str) -> None:
    with_final = WITHOUT_FINAL_FORMS[without_final]
    assert forms(without_final) == (with_final, without_final, with_final)


@pytest.mark.parametrize(
    ("form", "expected"),
    [
        ("은", ("은", "는", "은")),
        ("는", ("은", "는", "은")),
        ("이", ("이", "가", "이")),
        ("가", ("이", "가", "이")),
        ("을", ("을", "를", "을")),
        ("를", ("을", "를", "을")),
        ("과", ("과", "와", "과")),
        ("와", ("과", "와", "과")),
        ("아", ("아", "야", "아")),
        ("으로", ("으로", "로", "로")),
        ("로", ("으로", "로", "로")),
        ("론", ("으론", "론", "론")),
        ("로부터의", ("으로부터의", "로부터의", "로부터의")),
        ("는커녕", ("은커녕", "는커녕", "은커녕")),
        ("와는", ("과는", "와는", "과는")),
        ("이에요", ("이에요", "예요", "이에요")),
        ("이어야", ("이어야", "여야", "이어야")),
        # 이름 뒤의 '이'
        ("이가", ("이가", "가", "이가")),
        ("이에게", ("이에게", "에게", "이에게")),
        # 불변 조사 뒤에 글자가 이어진 꼴
        ("에서는", ("에서는", "에서는", "에서는")),
        ("까지도", ("까지도", "까지도", "까지도")),
        ("에게서", ("에게서", "에게서", "에게서")),
        ("만으로는", ("만으로는", "만으로는", "만으로는")),
        ("입니다만", ("입니다만", "입니다만", "입니다만")),
    ],
)
def test_one_form(form: str, expected: tuple[str, str, str]) -> None:
    assert forms(form) == expected


def test_rieul_rule_looks_at_the_form_not_the_name() -> None:
    # 튜플로 준 처음 보는 조사도 받침형이 '으'로 시작하면 ㄹ 뒤에서 무받침형을 쓴다
    assert forms(("으시", "시")) == ("으시", "시", "시")
    assert forms(("관", "완")) == ("관", "완", "관")


def test_tuple_can_name_any_pair() -> None:
    assert attach("책", ("관", "완")) == "책관"
    assert attach("사과", ("관", "완")) == "사과완"
    assert attach("Google", ("관", "완")) == "Google관(완)"
    # 막은 표기도 튜플로는 넘길 수 있다. 두 형태가 같으면 불변 조사다
    assert attach("Google", ("에요", "에요")) == "Google에요"


# ── 받지 않는 표기 ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "josa",
    [
        "",
        " ",
        " 은",
        "은 ",
        "is",
        "undefined",
        "!",
        "ㄴ",
        "/",
        "은/",
        "/는",
        "()",
        "(이)",
        "은()",
        "(은/는)",
        "[을/를]",
        "은/는/을",
        "은(는)커녕(은)",
        "은(는)커녕!",
        "(은)",
        "은(는",
        "은)는",
        "\u110b\u1173",  # NFD로 적은 '으'
        ("\u11ab", "는"),  # 합쳐도 음절이 되지 않는 자모
        "관/완",
        "은/은",
        "은/를",
        "은커녕/는",
        "이/는",
        "으면/면",
        "으/로",
        "으",
        "으면",
        "가는",
        "아니다",
        "라고는",
        "였습니다",
        "어요",
        "요",
        "들",
        ("은",),
        ("은", "는", "을"),
        ("은", ""),
        ("은", 3),
        ("eun", "neun"),
        None,
        3,
        ["은", "는"],
        b"eun",
    ],
)
def test_unknown_notation(josa: object) -> None:
    for word in ("사과", "Google", ""):
        for function in (pick, attach):
            with pytest.raises(JosaNotationError) as caught:
                function(word, josa)  # type: ignore[call-overload]
            assert caught.value.josa == josa


@pytest.mark.parametrize(
    ("josa", "instead"),
    [
        ("야", "이야/야"),
        ("야", "아/야"),
        ("에요", "이에요/예요"),
        ("에여", "이에여/예여"),
        ("에요라고", "이에요라고/예요라고"),
        ("이예요", "이에요/예요"),
        ("이였다", "이었다/였다"),
        ("이여서", "이어서/여서"),
        ("이에요/에요", "이에요/예요"),
        ("이예요/예요", "이에요/예요"),
        ("(이)에요", "이에요/예요"),
        ("(이)예요", "이에요/예요"),
        ("(이)었다", "이었다/였다"),
        ("이였다/였다", "이었다/였다"),
        ("이어서/어서", "이어서/여서"),
        ("이여서/여서", "이어서/여서"),
        ("(이)입니다", "입니다"),
    ],
)
def test_misleading_notation_says_what_to_write(josa: str, instead: str) -> None:
    with pytest.raises(JosaNotationError, match=f"'{instead}'"):
        attach("책", josa)


# ── 내장 목록 ───────────────────────────────────────────────────────────────


def test_built_in_lists_do_not_overlap() -> None:
    lists = (INVARIANT_FORMS, tuple(WITHOUT_FINAL_FORMS), tuple(AMBIGUOUS_FORMS))
    everything = [form for forms_ in lists for form in forms_]
    assert len(everything) == len(set(everything))


def test_built_in_lists_cover_the_vectors() -> None:
    assert set(CASES["invariant"]) <= set(INVARIANT_FORMS)
    by_rule = {
        "는",
        "가",
        "를",
        "와",
        "로",
        "로서",
        "로써",
        "로부터",
        "로는",
        "론",
        "는커녕",
        "와는",
    }
    without_forms = {without for _, without, _ in COVERAGE}
    assert without_forms == by_rule | set(WITHOUT_FINAL_FORMS) | set(AMBIGUOUS_FORMS)


# ── 병기 표기 ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("josa", "expected"),
    [
        ("은/는", ("은(는)", "(은)는", "는(은)", "(는)은", "은/는")),
        ("이/가", ("이(가)", "(이)가", "가(이)", "(가)이", "이/가")),
        ("으로/로", ("(으)로", "(으)로", "(으)로", "(으)로", "으로/로")),
        ("으로부터", ("(으)로부터",) * 4 + ("으로부터/로부터",)),
        ("이라고/라고", ("(이)라고",) * 4 + ("이라고/라고",)),
        ("이여/여", ("(이)여",) * 4 + ("이여/여",)),
        ("이가/가", ("(이)가",) * 4 + ("이가/가",)),
        (
            "은커녕/는커녕",
            ("은(는)커녕", "(은)는커녕", "는(은)커녕", "(는)은커녕", "은커녕/는커녕"),
        ),
        ("이에요/예요", ("이에(예)요", "(이에)예요", "예(이에)요", "(예)이에요", "이에요/예요")),
        ("이었다/였다", ("이었(였)다", "(이었)였다", "였(이었)다", "(였)이었다", "이었다/였다")),
    ],
)
def test_both_forms(josa: str, expected: tuple[str, ...]) -> None:
    assert tuple(resolve_josa(josa).both[style] for style in BOTH_STYLES) == expected


def test_notation_cache_is_bounded() -> None:
    # 표기를 계속 바꿔 넘겨도 메모리가 늘지 않는다
    for cache in (_josa._parse, _josa._parse_tuple):  # pyright: ignore[reportPrivateUsage]
        maxsize = cache.cache_info().maxsize
        assert maxsize is not None
        for i in range(maxsize + 10):
            resolve_josa("은" + chr(ord("가") + i))
            resolve_josa(("은", chr(ord("가") + i)))
        assert cache.cache_info().currsize == maxsize
