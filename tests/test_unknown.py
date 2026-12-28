"""앞말을 읽지 못했을 때의 동작(U1, U2, U4)."""

from typing import get_args

import pytest

from eunneun import (
    Batchim,
    Eunneun,
    Grade,
    Judgment,
    Source,
    UnknownForewordError,
    attach,
    pick,
)
from eunneun._core import _UNKNOWN_ACTIONS  # pyright: ignore[reportPrivateUsage]
from eunneun._josa import BOTH_STYLES
from eunneun._typing import BothStyle, UnknownAction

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
        with pytest.raises(UnknownForewordError) as caught:
            function("東京", "은/는")
        assert (caught.value.word, caught.value.josa) == ("東京", "은/는")
    assert ko.attach("책", "은/는") == "책은"
    # 판정을 묻는 것은 오류가 아니다
    assert ko.judge("東京") == UNKNOWN


def test_callback_receives_word_forms_and_judgment() -> None:
    calls: list[tuple[str, tuple[str, str, str], Judgment]] = []

    def on_unknown(word: str, forms: tuple[str, str, str], judgment: Judgment) -> str:
        calls.append((word, forms, judgment))
        return " 쪽" + forms[0]

    ko = Eunneun(on_unknown=on_unknown)
    assert ko.pick("삼성 東京", "으로/로") == " 쪽으로"
    assert ko.attach("삼성 東京", "으로/로") == "삼성 東京 쪽으로"
    # 앞말은 전체이고 형태는 (받침 뒤, 받침 없는 말 뒤, ㄹ 뒤) 순서다
    assert calls == [("삼성 東京", ("으로", "로", "로"), UNKNOWN)] * 2
    assert ko.attach("책", "은/는") == "책은"
    assert ko.attach("東京", "에서") == "東京에서"
    assert len(calls) == 2


def test_callback_exception_is_not_caught() -> None:
    def on_unknown(word: str, forms: tuple[str, str, str], judgment: Judgment) -> str:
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


def test_option_values_match_the_types() -> None:
    # 임포트할 때 typing을 부르지 않으려고 실행할 때 쓰는 목록과 타입을 따로 적는다
    assert get_args(UnknownAction) == _UNKNOWN_ACTIONS
    assert get_args(BothStyle) == BOTH_STYLES


def test_resolver_must_be_callable() -> None:
    with pytest.raises(TypeError, match="resolver"):
        Eunneun(resolver="구글")  # type: ignore[arg-type]
