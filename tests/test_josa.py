"""조사 표기와 조사 모델(J1 ~ J4, R2)."""

import json
import unicodedata
from pathlib import Path
from typing import get_args

import pytest

from eunneun import Batchim, Eunneun, JosaNotationError, attach, pick
from eunneun._josa import (
    AMBIGUOUS_FORMS,
    BOTH_STYLES,
    INVARIANT_FORMS,
    MAX_NOTATION,
    SINGLE_FORMS,
    WITHOUT_BATCHIM_FORMS,
    _parse,  # pyright: ignore[reportPrivateUsage]
    _parse_tuple,  # pyright: ignore[reportPrivateUsage]
    resolve_josa,
)
from eunneun.typing import CommonJosa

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
# 이름 뒤의 '이' + 가/는(영숙이가). 이/가나 은/는과 헷갈리므로 쌍으로 적을 때만 받는다
ONLY_AS_PAIRS = ("이가", "이는")


def forms(josa: str | tuple[str, str]) -> tuple[str, str, str]:
    """(받침 뒤, 받침 없는 말 뒤, ㄹ 뒤)."""
    return (
        pick("", josa, reading=Batchim.OTHER),
        pick("", josa, reading=Batchim.NONE),
        pick("", josa, reading=Batchim.RIEUL),
    )


# ── 격자: 모든 조사를 끝소리 넷과 빈 앞말에 붙인다 ──────────────────────────


@pytest.mark.parametrize("pair", PAIRS, ids="/".join)
def test_pair_grid(pair: tuple[str, str, str]) -> None:
    with_batchim, without_batchim, after_rieul = pair
    josa = f"{with_batchim}/{without_batchim}"
    assert forms(josa) == pair
    assert attach("책", josa) == "책" + with_batchim
    assert attach("사과", josa) == "사과" + without_batchim
    assert attach("물", josa) == "물" + after_rieul
    for unreadable in ("東京", "{name}", "", "🍎"):
        both = attach(unreadable, josa).removeprefix(unreadable)
        assert both == pick(unreadable, josa)
        assert both.replace("(", "").replace(")", "") != both


@pytest.mark.parametrize("josa", INVARIANT_FORMS)
@pytest.mark.parametrize("action", ["both", "with_batchim", "without_batchim", "raise"])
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
def test_with_batchim_form_alone(pair: tuple[str, str, str]) -> None:
    if pair[0] in ONLY_AS_PAIRS:
        with pytest.raises(JosaNotationError):
            resolve_josa(pair[0])
    else:
        assert forms(pair[0]) == pair


@pytest.mark.parametrize("without_batchim", WITHOUT_BATCHIM_FORMS)
def test_without_batchim_form_alone(without_batchim: str) -> None:
    with_batchim = WITHOUT_BATCHIM_FORMS[without_batchim]
    assert forms(without_batchim) == (with_batchim, without_batchim, with_batchim)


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
        ("이에게", ("이에게", "에게", "이에게")),
        ("이한테는", ("이한테는", "한테는", "이한테는")),
        # 알려진 조사를 이어 적은 꼴
        ("은요", ("은요", "는요", "은요")),
        ("과도", ("과도", "와도", "과도")),
        ("로서", ("으로서", "로서", "로서")),
        ("으로써", ("으로써", "로써", "로써")),
        ("로부터는", ("으로부터는", "로부터는", "로부터는")),
        ("으로라도", ("으로라도", "로라도", "로라도")),
        ("으론", ("으론", "론", "론")),
        ("이라고까지", ("이라고까지", "라고까지", "이라고까지")),
        ("이었습니다만", ("이었습니다만", "였습니다만", "이었습니다만")),
        # 불변 조사 뒤에 글자가 이어진 꼴
        ("에서는", ("에서는", "에서는", "에서는")),
        ("까지도", ("까지도", "까지도", "까지도")),
        ("에게서", ("에게서", "에게서", "에게서")),
        ("만으로는", ("만으로는", "만으로는", "만으로는")),
        ("입니다만", ("입니다만", "입니다만", "입니다만")),
        ("에서부터는", ("에서부터는", "에서부터는", "에서부터는")),
        ("에게로", ("에게로", "에게로", "에게로")),
        ("에선", ("에선", "에선", "에선")),
        ("에다가", ("에다가", "에다가", "에다가")),
        # 뒤에 이어 적는 조사는 앞 조각의 받침에 맞는 형태다
        ("만은", ("만은", "만은", "만은")),
        ("까지가", ("까지가", "까지가", "까지가")),
        ("뿐이다", ("뿐이다", "뿐이다", "뿐이다")),
        ("만으론", ("만으론", "만으론", "만으론")),
        ("에서야", ("에서야", "에서야", "에서야")),
        ("까지야", ("까지야", "까지야", "까지야")),
        ("보다야", ("보다야", "보다야", "보다야")),
        ("대로만", ("대로만", "대로만", "대로만")),
        ("로든", ("으로든", "로든", "로든")),
        ("으로든", ("으로든", "로든", "로든")),
        ("로든지", ("으로든지", "로든지", "로든지")),
        ("으로든지", ("으로든지", "로든지", "로든지")),
        ("로선", ("으로선", "로선", "로선")),
        ("으로선", ("으로선", "로선", "로선")),
        ("거나", ("이거나", "거나", "이거나")),
        ("이거나", ("이거나", "거나", "이거나")),
        ("라며", ("이라며", "라며", "이라며")),
        ("이라며", ("이라며", "라며", "이라며")),
        ("라고는", ("이라고는", "라고는", "이라고는")),
        ("만이라도", ("만이라도", "만이라도", "만이라도")),
    ],
)
def test_one_form(form: str, expected: tuple[str, str, str]) -> None:
    assert forms(form) == expected


def test_joined_josa_after_each_batchim() -> None:
    expected = {
        "로든": "책으로든 사과로든 물로든",
        "로든지": "책으로든지 사과로든지 물로든지",
        "으로든지": "책으로든지 사과로든지 물로든지",
        "로선": "책으로선 사과로선 물로선",
        "만으론": "책만으론 사과만으론 물만으론",
        "에서야": "책에서야 사과에서야 물에서야",
        "까지야": "책까지야 사과까지야 물까지야",
        "보다야": "책보다야 사과보다야 물보다야",
        "대로만": "책대로만 사과대로만 물대로만",
        "거나": "책이거나 사과거나 물이거나",
        "라며": "책이라며 사과라며 물이라며",
        "라고는": "책이라고는 사과라고는 물이라고는",
    }
    for josa, text in expected.items():
        assert " ".join(attach(word, josa) for word in ("책", "사과", "물")) == text
        assert Eunneun().format(f"{{:{josa}}} {{:{josa}}} {{:{josa}}}", "책", "사과", "물") == text


def test_rieul_rule_looks_at_the_form_not_the_name() -> None:
    # 튜플로 준 처음 보는 조사도 받침형이 '으'로 시작하면 ㄹ 뒤에서 무받침형을 쓴다
    assert forms(("으시", "시")) == ("으시", "시", "시")
    assert forms(("관", "완")) == ("관", "완", "관")


def test_tuple_can_name_any_pair() -> None:
    assert attach("책", ("관", "완")) == "책관"
    assert attach("사과", ("관", "완")) == "사과완"
    assert attach("東京", ("관", "완")) == "東京관(완)"
    # 막은 표기도 튜플로는 넘길 수 있다. 두 형태가 같으면 불변 조사다
    assert attach("Google", ("에요", "에요")) == "Google에요"


# ── 받지 않는 표기 ──────────────────────────────────────────────────────────

# 조사로 시작하지만 조사가 아닌 낱말과, 앞 조각의 받침에 맞지 않게 이어 적은 꼴
NOT_JOSA = [
    *("은행", "은하", "은서", "는개", "이름", "이유", "이가격", "이어폰", "이어달리기", "이었가격"),
    *("가격", "을지로", "과자", "과학", "과일", "와인", "아이", "로마", "로봇", "으로봇", "론리"),
    *(
        "에어컨",
        "에러",
        "도서",
        "도시",
        "도로",
        "만화",
        "만두",
        "의자",
        "의사",
        "부터미널",
        "보고서",
    ),
    *("까지은", "만는", "뿐가", "에서은", "만라도", "까지이다", "이라고라고", "이나무"),
    # 이름 뒤의 '이'에 받침에 따라 바뀌는 조사가 붙은 꼴
    *("이가", "이는", "이를", "이와", "이로"),
]


@pytest.mark.parametrize("form", NOT_JOSA)
def test_word_that_starts_like_a_josa(form: str) -> None:
    ko = Eunneun()
    for function, arguments in (
        (attach, ("사과", form)),
        (pick, ("책", form)),
        (ko.format, ("{:" + form + "}", "사과")),
    ):
        with pytest.raises(JosaNotationError, match="쌍으로 적는다") as caught:
            function(*arguments)
        assert caught.value.josa == form


def test_pairs_and_tuples_are_still_read_by_rule() -> None:
    # 한 형태로 받지 않는 글도 쌍이나 튜플로 적으면 받는다
    assert attach("사과", "은행/는행") == "사과는행"
    assert attach("사과", "이름/름") == "사과름"
    assert attach("사과", "(이)라며") == "사과라며"
    assert attach("사과", "이가/가") == "사과가"
    assert attach("사과", ("에설랑", "에설랑")) == "사과에설랑"


@pytest.mark.parametrize("filler", ["가", "은", "요", "까지로", ")", "(은)", "/", "\u1100"])
def test_notation_length_is_limited(filler: str) -> None:
    for start in ("", "(은)", "은(는)", "은/는"):
        longest = (start + filler * MAX_NOTATION)[:MAX_NOTATION]
        with pytest.raises(JosaNotationError) as caught:
            resolve_josa(longest + "가")
        assert "너무 길다" in str(caught.value)
        # 긴 입력은 메시지가 아니라 속성에만 싣는다
        assert len(str(caught.value)) < 100
        assert caught.value.josa == longest + "가"
        try:
            resolve_josa(longest)
        except JosaNotationError as error:
            assert "너무 길다" not in str(error)


def test_length_limit_is_100() -> None:
    # 문서에 적은 숫자다. MAX_NOTATION을 바꾸면 여기와 문서도 함께 바꾼다
    longest = "(은)는" + "가" * 96
    assert len(longest) == 100
    assert forms(longest) == ("은" + "가" * 96, "는" + "가" * 96, "은" + "가" * 96)
    assert forms(("가" * 100, "나" * 100)) == ("가" * 100, "나" * 100, "가" * 100)
    for longer in (longest + "가", ("가" * 101, "나"), ("가", "나" * 101)):
        with pytest.raises(JosaNotationError, match=r"너무 길다: 101자\. 100자까지"):
            resolve_josa(longer)


def test_length_limit_applies_to_tuples_and_format() -> None:
    longest = "가" * MAX_NOTATION
    assert forms((longest, "가")) == (longest, "가", longest)
    for pair in ((longest + "가", "가"), ("가", longest + "가")):
        with pytest.raises(JosaNotationError, match="너무 길다") as caught:
            resolve_josa(pair)
        assert caught.value.josa == pair
    with pytest.raises(JosaNotationError, match="너무 길다"):
        Eunneun().format("{:(은)" + longest + "}", "책")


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
        "라고도",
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
                function(word, josa)  # type: ignore[arg-type]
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


def test_message_works_for_functions_and_templates() -> None:
    # 포맷 문자열에는 튜플을 적을 수 없다. 두 경로에서 할 일을 다 알려 준다
    for form in ("까지서", "관/완"):
        with pytest.raises(JosaNotationError) as by_function:
            attach("책", form)
        with pytest.raises(JosaNotationError) as by_format:
            Eunneun().format("{:" + form + "}", "책")
        assert str(by_function.value) == str(by_format.value)
        assert "튜플" in str(by_format.value)
        assert "포맷 문자열에는" in str(by_format.value)
    # 메시지대로 하면 된다
    assert attach("책", ("까지서", "까지서")) == "책까지서"
    assert Eunneun().format("{}까지서", "책") == "책까지서"
    assert Eunneun().format("{}", attach("책", ("관", "완"))) == "책관"


# ── 내장 목록 ───────────────────────────────────────────────────────────────


def test_built_in_lists_do_not_overlap() -> None:
    lists = (INVARIANT_FORMS, tuple(WITHOUT_BATCHIM_FORMS), tuple(AMBIGUOUS_FORMS))
    everything = [form for forms_ in lists for form in forms_]
    assert len(everything) == len(set(everything))


def test_a_single_form_belongs_to_one_pair() -> None:
    pairs: dict[str, tuple[str, str]] = {}
    for form, pair in SINGLE_FORMS:
        assert pairs.setdefault(form, pair) == pair, form
        assert form in pair
    # 두 쌍에 걸치는 형태는 받지 않고 어느 쌍인지 적게 한다
    assert not pairs.keys() & AMBIGUOUS_FORMS.keys()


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
    # 벡터에는 없지만 흔해서 목록에 둔 것
    without_forms |= {"거나", "라며", "라고는"}
    assert without_forms == by_rule | set(WITHOUT_BATCHIM_FORMS) | set(AMBIGUOUS_FORMS)


def test_completion_list_is_every_josa_in_the_vectors() -> None:
    # 편집기 자동 완성에 뜨는 표기(I4). 전부 `받침형/무받침형`으로 적고 실제로 받는다
    listed: tuple[str, ...] = get_args(CommonJosa)
    assert sorted(listed) == sorted(f"{a}/{b}" for a, b, _ in COVERAGE)
    for notation in listed:
        josa = resolve_josa(notation)
        assert f"{josa.with_batchim}/{josa.without_batchim}" == notation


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


# ── 튜플의 순서 ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("pair", PAIRS, ids="/".join)
def test_reversed_tuple_is_an_error(pair: tuple[str, str, str]) -> None:
    with_batchim, without_batchim, _ = pair
    right, reversed_ = (with_batchim, without_batchim), (without_batchim, with_batchim)
    assert forms(right) == pair
    for word in ("책", "사과", "東京"):
        for function in (pick, attach):
            with pytest.raises(JosaNotationError) as caught:
                function(word, reversed_)
            assert caught.value.josa == reversed_
            assert repr(reversed_) in str(caught.value)
            assert repr(right) in str(caught.value)
    # 문자열은 순서와 상관없이 받는다
    assert attach("책", "/".join(reversed_)) == attach("책", right)


@pytest.mark.parametrize(
    ("josa", "instead"),
    [
        (("에요", "이에요"), "이에요/예요"),
        (("예요", "이예요"), "이에요/예요"),
        (("에용", "이에용"), "이에용/예용"),
        (("예용", "이예용"), "이에용/예용"),
        (("에여", "이에여"), "이에여/예여"),
        (("어서", "이어서"), "이어서/여서"),
        (("여서", "이여서"), "이어서/여서"),
        (("어도", "이어도"), "이어도/여도"),
        (("여도", "이여도"), "이어도/여도"),
        (("어요", "이어요"), "이어요/여요"),
        (("여요", "이여요"), "이어요/여요"),
        (("었다", "이었다"), "이었다/였다"),
        (("였다", "이였다"), "이었다/였다"),
        (("었고", "이었고"), "이었고/였고"),
        (("였고", "이였고"), "이었고/였고"),
        (("었어요", "이었어요"), "이었어요/였어요"),
        (("였어요", "이였어요"), "이었어요/였어요"),
        (("입니다", "이입니다"), "입니다"),
    ],
)
def test_reversed_tuple_of_a_misspelled_copula(josa: tuple[str, str], instead: str) -> None:
    # 순서만 바꾸면 `사과에요`가 된다. 문자열로 적었을 때와 같은 표기를 알려 준다
    with pytest.raises(JosaNotationError, match=f"대신 이렇게 적는다: '{instead}'$") as caught:
        attach("사과", josa)
    assert caught.value.josa == josa
    # 안내한 대로 적으면 된다. 마지막 조각이 무받침형이다
    assert attach("사과", instead) == "사과" + instead.rpartition("/")[2]


def test_reversed_tuple_in_nfd_is_an_error() -> None:
    josa = (unicodedata.normalize("NFD", "는"), unicodedata.normalize("NFD", "은"))
    with pytest.raises(JosaNotationError, match="순서가 반대다") as caught:
        attach("책", josa)
    assert caught.value.josa == josa
    assert attach("책", (josa[1], josa[0])) == "책은"


@pytest.mark.parametrize(
    ("josa", "after_batchim", "after_vowel"),
    [
        # 규칙이 방향을 모르는 쌍은 적은 순서를 따른다
        (("관", "완"), "책관", "사과완"),
        (("완", "관"), "책완", "사과관"),
        # 형태가 하나뿐인 조사
        (("토록", "토록"), "책토록", "사과토록"),
        (("이", "이"), "책이", "사과이"),
        # 문자열로는 맞춤법 때문에 막지만 순서는 맞다
        (("이에요", "에요"), "책이에요", "사과에요"),
        (("이였다", "였다"), "책이였다", "사과였다"),
    ],
)
def test_tuple_in_the_written_order(
    josa: tuple[str, str], after_batchim: str, after_vowel: str
) -> None:
    assert (attach("책", josa), attach("사과", josa)) == (after_batchim, after_vowel)


def test_notation_cache_is_bounded() -> None:
    # 표기를 계속 바꿔 넘겨도 메모리가 늘지 않는다
    for cache in (_parse, _parse_tuple):
        maxsize = cache.cache_info().maxsize
        assert maxsize is not None
        for i in range(maxsize + 10):
            resolve_josa("은{0}/는{0}".format(chr(ord("가") + i)))
            resolve_josa(("은", chr(ord("가") + i)))
        assert cache.cache_info().currsize == maxsize
