"""앞말을 읽지 못했을 때의 동작(U1, U2, U4)."""

import copy
import pickle
from collections import ChainMap, OrderedDict
from types import MappingProxyType
from typing import Any, get_args

import pytest

from eunneun import (
    Batchim,
    Eunneun,
    Grade,
    JosaForms,
    Judgment,
    Source,
    UnknownWordError,
    attach,
    pick,
)
from eunneun._core import _UNKNOWN_ACTIONS  # pyright: ignore[reportPrivateUsage]
from eunneun._josa import BOTH_STYLES
from eunneun.typing import BothStyle, CommonJosa, UnknownAction

UNKNOWN = Judgment(Batchim.UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)


def test_default_writes_both_forms() -> None:
    assert pick("東京", "은/는") == "은(는)"
    assert attach("東京", "은/는") == "東京은(는)"
    assert attach("東京", "으로/로") == "東京(으)로"
    assert attach("東京", "이라고/라고") == "東京(이)라고"
    assert attach("", "을/를") == "을(를)"


@pytest.mark.parametrize(
    ("both_style", "topic", "direction", "quote"),
    [
        ("은(는)", "은(는)", "(으)로", "(이)라고"),
        ("(은)는", "(은)는", "(으)로", "(이)라고"),
        ("는(은)", "는(은)", "(으)로", "(이)라고"),
        ("(는)은", "(는)은", "(으)로", "(이)라고"),
        ("은/는", "은/는", "으로/로", "이라고/라고"),
    ],
)
def test_both_style(both_style: str, topic: str, direction: str, quote: str) -> None:
    ko = Eunneun(both_style=both_style)  # type: ignore[arg-type]
    for josa, expected in (("은/는", topic), ("으로/로", direction), ("이라고/라고", quote)):
        assert ko.pick("東京", josa) == expected
        assert ko.attach("東京", josa) == "東京" + expected
        # 읽을 수 있는 앞말에는 형식이 영향을 주지 않는다
        assert ko.attach("책", josa) == attach("책", josa)


@pytest.mark.parametrize(
    ("action", "topic", "direction"),
    [("with_batchim", "은", "으로"), ("without_batchim", "는", "로")],
)
def test_fixed_form(action: str, topic: str, direction: str) -> None:
    ko = Eunneun(on_unknown=action)  # type: ignore[arg-type]
    assert ko.pick("東京", "은/는") == topic
    assert ko.attach("東京", "은/는") == "東京" + topic
    assert ko.attach("東京", "으로/로") == "東京" + direction
    assert ko.attach("물", "으로/로") == "물로"
    assert ko.judge("東京") == UNKNOWN


def test_raise() -> None:
    ko = Eunneun(on_unknown="raise")
    for function in (ko.pick, ko.attach):
        with pytest.raises(UnknownWordError) as caught:
            function("東京", "은/는")
        assert (caught.value.word, caught.value.josa) == ("東京", "은/는")
    assert ko.attach("책", "은/는") == "책은"
    # 판정을 묻는 것은 오류가 아니다
    assert ko.judge("東京") == UNKNOWN


def test_callback_receives_word_forms_and_judgment() -> None:
    calls: list[tuple[str, JosaForms, Judgment]] = []

    def on_unknown(word: str, forms: JosaForms, judgment: Judgment) -> str:
        calls.append((word, forms, judgment))
        return " 쪽" + forms.with_batchim

    ko = Eunneun(on_unknown=on_unknown)
    assert ko.pick("삼성 東京", "으로/로") == " 쪽으로"
    assert ko.attach("삼성 東京", "으로/로") == "삼성 東京 쪽으로"
    # 앞말은 전체다
    forms = JosaForms(with_batchim="으로", without_batchim="로", after_rieul="로", both="(으)로")
    assert calls == [("삼성 東京", forms, UNKNOWN)] * 2
    assert isinstance(calls[0][1], JosaForms)
    assert ko.attach("책", "은/는") == "책은"
    assert ko.attach("東京", "에서") == "東京에서"
    assert len(calls) == 2


@pytest.mark.parametrize("both_style", BOTH_STYLES)
def test_callback_can_return_what_is_written_by_default(both_style: BothStyle) -> None:
    # 로그만 남기고 forms.both를 돌려주면 콜백이 없을 때와 같다
    default = Eunneun(both_style=both_style)
    ko = Eunneun(both_style=both_style, on_unknown=lambda word, forms, judgment: forms.both)
    pairs = [*get_args(CommonJosa), "은커녕", "으로부터", ("관", "완"), "에서"]
    for josa in pairs:
        for word in ("東京", "", "<b>東京</b>"):
            assert ko.pick(word, josa) == default.pick(word, josa)
            assert ko.attach(word, josa) == default.attach(word, josa)
        if isinstance(josa, str):
            template = "{:" + josa + "} {~:" + josa + "}"
            assert ko.format(template, "東京") == default.format(template, "東京")


def test_forms_are_a_named_tuple() -> None:
    forms = JosaForms("은", "는", "은", "은(는)")
    assert forms._fields == ("with_batchim", "without_batchim", "after_rieul", "both")
    assert repr(forms) == (
        "JosaForms(with_batchim='은', without_batchim='는', after_rieul='은', both='은(는)')"
    )
    assert copy.copy(forms) == forms == pickle.loads(pickle.dumps(forms))
    with pytest.raises(AttributeError):
        forms.memo = ""  # type: ignore[attr-defined]


def test_callback_exception_is_not_caught() -> None:
    def on_unknown(word: str, forms: JosaForms, judgment: Judgment) -> str:
        raise LookupError(word)

    with pytest.raises(LookupError, match="東京"):
        Eunneun(on_unknown=on_unknown).attach("東京", "은/는")


def test_callback_must_return_a_string() -> None:
    ko = Eunneun(on_unknown=lambda word, forms, judgment: None)  # type: ignore[arg-type, return-value]
    with pytest.raises(TypeError, match="on_unknown"):
        ko.pick("東京", "은/는")


@pytest.mark.parametrize(
    "options",
    [{"on_unknown": "ignore"}, {"on_unknown": None}, {"both_style": "을(를)"}],
    ids=str,
)
def test_unknown_option_value(options: dict[str, object]) -> None:
    with pytest.raises(ValueError, match=next(iter(options))):
        Eunneun(**options)  # type: ignore[arg-type]


@pytest.mark.parametrize("option", ["estimate", "irregular", "attribute_access"])
@pytest.mark.parametrize("value", ["false", "False", "", 0, 1, None, []], ids=repr)
def test_switch_must_be_a_bool(option: str, value: Any) -> None:
    # 환경 변수의 "false"를 참으로 받으면 끈 줄 알았던 것이 켜져 있다
    options: dict[str, Any] = {option: value}
    with pytest.raises(TypeError, match=f"^{option}는 True나 False여야 한다: ") as caught:
        Eunneun(**options)
    assert type(caught.value) is TypeError
    assert type(value).__name__ in str(caught.value)
    for switch in (True, False):
        options[option] = switch
        assert Eunneun(**options).attach("책", "은/는") == "책은"


def test_option_values_match_the_types() -> None:
    # 임포트할 때 typing을 부르지 않으려고 실행할 때 쓰는 목록과 타입을 따로 적는다
    assert get_args(UnknownAction) == _UNKNOWN_ACTIONS
    assert get_args(BothStyle) == BOTH_STYLES


@pytest.mark.parametrize(
    "readings",
    [[("a", "에이")], (("a", "에이"),), "구글", {"구글"}, 3, [], (), "", 0, False],
    ids=repr,
)
def test_readings_must_be_a_mapping(readings: Any) -> None:
    # 비어 있어도 매핑이 아니면 오류다
    with pytest.raises(TypeError, match="readings는 낱말 → 발음 매핑이거나 None"):
        Eunneun(readings=readings)


def test_items_alone_do_not_make_a_mapping() -> None:
    class Rows:
        def __len__(self) -> int:
            return 1

        def items(self) -> list[tuple[str, str]]:
            return [("東京", "도쿄")]

    rows: Any = Rows()
    with pytest.raises(TypeError, match="Rows 타입"):
        Eunneun(readings=rows)


def test_any_mapping_can_be_readings() -> None:
    for readings in (
        MappingProxyType({"東京": "도쿄"}),
        ChainMap({"東京": "도쿄"}, {"a": "에이"}),
        OrderedDict({"東京": "도쿄"}),
    ):
        assert Eunneun(readings=readings).attach("東京", "은/는") == "東京는"
    empty: dict[str, str] = {}
    for nothing in (None, empty, MappingProxyType(empty)):
        assert Eunneun(readings=nothing).attach("東京", "은/는") == "東京은(는)"


def test_resolver_must_be_callable() -> None:
    with pytest.raises(TypeError, match="resolver"):
        Eunneun(resolver="구글")  # type: ignore[arg-type]
