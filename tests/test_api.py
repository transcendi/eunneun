"""공개 API의 모양. 판정 결과와 인스턴스는 바뀌지 않는 값이다(I1, I5, Y5, Y6)."""

import copy
import inspect
import pickle
import re
from collections.abc import Callable
from functools import partial
from typing import Any

import pytest

import eunneun
import eunneun.typing
from eunneun import Batchim, Eunneun, Grade, JosaForms, Judgment, Source, attach, judge, pick


def test_public_names() -> None:
    assert sorted(eunneun.__all__) == [
        "Batchim",
        "Eunneun",
        "EunneunError",
        "Grade",
        "JosaForms",
        "JosaNotationError",
        "Judgment",
        "ReadingError",
        "Source",
        "TemplateError",
        "UnknownWordError",
        "WordTypeError",
        "attach",
        "format",
        "judge",
        "pick",
    ]
    # typing은 `eunneun.typing`을 불러온 프로세스에서만 속성으로 보인다
    public = {name for name in vars(eunneun) if not name.startswith("_")} - {"typing"}
    assert public == set(eunneun.__all__)


def test_public_type_names() -> None:
    assert sorted(eunneun.typing.__all__) == [
        "BothStyle",
        "CommonJosa",
        "JosaNotation",
        "Reading",
        "Resolver",
        "UnknownAction",
        "UnknownCallback",
        "Word",
    ]
    for name in eunneun.typing.__all__:
        assert hasattr(eunneun.typing, name), name


def test_enum_members() -> None:
    assert [x.name for x in Batchim] == ["NONE", "RIEUL", "OTHER", "UNKNOWN"]
    assert [x.name for x in Grade] == ["CERTAIN", "ESTIMATED", "UNKNOWN"]
    assert {x.name for x in Source} == {
        *("HANGUL", "NUMBER", "DICTIONARY", "GIVEN", "READINGS", "RESOLVER"),
        *("ENGLISH", "ACRONYM", "ALNUM", "UNREADABLE"),
    }


def names_in_help(kind: type) -> list[str]:
    return re.findall(r"^- `(\w+)`: ", inspect.getdoc(kind) or "", re.MULTILINE)


def test_every_member_and_field_is_described_in_help() -> None:
    # 값과 필드에 적은 문자열은 편집기만 보여 준다. help()에는 클래스의 docstring이 나온다
    for kind in (Batchim, Grade, Source):
        assert names_in_help(kind) == [member.name for member in kind]
    assert names_in_help(JosaForms) == list(JosaForms._fields)


def test_source_tells_who_gave_the_reading() -> None:
    ko = Eunneun(readings={"google": "구글"}, resolver={"東京": "도쿄"}.get)
    assert ko.judge("Google").source is Source.READINGS
    assert ko.judge("東京").source is Source.RESOLVER
    assert ko.judge("Google", reading="구글").source is Source.GIVEN
    assert ko.judge("type").source is Source.DICTIONARY


@pytest.mark.parametrize("batchim", Batchim)
def test_batchim_has_no_truth_value(batchim: Batchim) -> None:
    # NONE과 UNKNOWN도 참이 되면 `if judge(word).batchim:`이 조용히 틀린다
    uses: list[Callable[[], object]] = [
        lambda: bool(batchim),
        lambda: not batchim,  # pyright: ignore[reportGeneralTypeIssues]
        lambda: 1 if batchim else 0,  # pyright: ignore[reportGeneralTypeIssues]
        lambda: any([batchim]),
        lambda: list(filter(None, [batchim])),
    ]
    for use in uses:
        with pytest.raises(TypeError, match=r"Batchim\.NONE이나 Batchim\.UNKNOWN과 비교한다"):
            use()


@pytest.mark.parametrize("batchim", Batchim)
def test_batchim_is_an_ordinary_enum_otherwise(batchim: Batchim) -> None:
    others = [x for x in Batchim if x is not batchim]
    assert len(others) == 3
    assert batchim not in others
    assert batchim == Batchim(batchim.value) == Batchim[batchim.name]
    assert {batchim: 1}[batchim] == 1
    assert batchim is copy.copy(batchim) is copy.deepcopy(batchim)
    assert batchim is pickle.loads(pickle.dumps(batchim))
    assert (str(batchim), repr(batchim)) == (
        f"Batchim.{batchim.name}",
        f"<Batchim.{batchim.name}: {batchim.value!r}>",
    )
    match batchim:
        case Batchim.NONE | Batchim.UNKNOWN:
            assert batchim.name in ("NONE", "UNKNOWN")
        case Batchim.RIEUL | Batchim.OTHER:
            assert batchim.name in ("RIEUL", "OTHER")


def test_judgment_is_an_immutable_value() -> None:
    judgment = judge("나")
    assert judgment == Judgment(Batchim.NONE, Grade.CERTAIN, Source.HANGUL, "내가")
    assert judgment != Judgment(Batchim.NONE, Grade.CERTAIN, Source.HANGUL)
    assert judgment != (Batchim.NONE, Grade.CERTAIN, Source.HANGUL, "내가")
    assert len({judgment, judge("나")}) == 1
    for name in ("batchim", "grade", "source", "irregular", "memo"):
        with pytest.raises(AttributeError):
            setattr(judgment, name, None)
    with pytest.raises(AttributeError):
        del judgment.batchim  # pyright: ignore[reportAttributeAccessIssue]
    assert copy.copy(judgment) == judgment == pickle.loads(pickle.dumps(judgment))
    assert repr(judgment) == (
        "Judgment(batchim=Batchim.NONE, grade=Grade.CERTAIN, "
        "source=Source.HANGUL, irregular='내가')"
    )


def test_judgment_can_be_matched() -> None:
    match judge("물"):
        case Judgment(batchim=Batchim.RIEUL, grade=grade):
            assert grade is Grade.CERTAIN
        case other:
            pytest.fail(repr(other))


def test_judgment_can_be_matched_by_position() -> None:
    # 패턴에 적는 순서도 공개한 모양이다
    match judge("나"):
        case Judgment(Batchim.NONE, Grade.CERTAIN, Source.HANGUL, "내가"):
            pass
        case other:
            pytest.fail(repr(other))
    match judge("Google"):
        case Judgment(batchim, grade, source, irregular):
            assert (batchim, grade) == (Batchim.RIEUL, Grade.ESTIMATED)
            assert (source, irregular) == (Source.ENGLISH, None)


def test_instance_does_not_change() -> None:
    ko = Eunneun()
    for name in inspect.signature(Eunneun).parameters:
        with pytest.raises(AttributeError):
            setattr(ko, name, None)


def log_unknown(word: str, forms: JosaForms, judgment: Judgment) -> str:
    return forms.both


class Client:
    def __repr__(self) -> str:
        return "Client(token='tok-999')"

    def __call__(self, chunk: str) -> str | None:
        return None

    def lookup(self, chunk: str) -> str | None:
        return None


REPRS: list[tuple[dict[str, Any], str]] = [
    ({}, ""),
    # 기본값과 같은 설정은 적지 않는다
    ({"estimate": True, "on_unknown": "both", "both_style": "은(는)", "readings": {}}, ""),
    ({"estimate": False}, "estimate=False"),
    ({"irregular": False}, "irregular=False"),
    ({"on_unknown": "raise"}, "on_unknown='raise'"),
    ({"both_style": "은/는"}, "both_style='은/는'"),
    ({"readings": {"google": "구글", "IT": "아이티", "東京": "도쿄"}}, "readings=<3개>"),
    ({"attribute_access": False}, "attribute_access=False"),
    ({"on_unknown": "raise", "estimate": False}, "estimate=False, on_unknown='raise'"),
    # 콜백은 이름만 적는다. 이름이 없는 객체의 repr에는 비밀 값이 있을 수 있다
    ({"on_unknown": log_unknown}, "on_unknown=log_unknown"),
    ({"on_unknown": lambda: "?"}, "on_unknown=<lambda>"),
    ({"resolver": {"a": "에이"}.get}, "resolver=dict.get"),
    ({"resolver": Client().lookup}, "resolver=Client.lookup"),
    ({"resolver": Client()}, "resolver=<Client>"),
    ({"resolver": partial(Client().lookup)}, "resolver=<partial>"),
]


@pytest.mark.parametrize(("options", "expected"), REPRS, ids=str)
def test_repr_shows_the_changed_settings(options: dict[str, Any], expected: str) -> None:
    assert repr(Eunneun(**options)) == f"Eunneun({expected})"


def test_repr_shows_every_option_and_the_local_name() -> None:
    def resolver(chunk: str) -> None:
        return None

    ko = Eunneun(
        estimate=False,
        irregular=False,
        on_unknown="with_batchim",
        both_style="(은)는",
        readings={"a": "에이"},
        resolver=resolver,
        attribute_access=False,
    )
    assert repr(ko) == (
        "Eunneun(estimate=False, irregular=False, on_unknown='with_batchim', both_style='(은)는', "
        "readings=<1개>, resolver=resolver, attribute_access=False)"
    )
    # 옵션을 더하면 repr에도 더한다
    for name in inspect.signature(Eunneun).parameters:
        assert f"{name}=" in repr(ko)


def test_instances_do_not_share_settings() -> None:
    ko = Eunneun(on_unknown="with_batchim", readings={"google": "구그"}, irregular=False)
    assert ko.attach("Google", "은/는") == "Google는"
    assert ko.attach("東京", "은/는") == "東京은"
    assert attach("Google", "은/는") == "Google은"
    assert attach("東京", "은/는") == "東京은(는)"
    assert Eunneun().attach("나", "이/가") == attach("나", "이/가") == "내가"


def test_module_functions_use_the_default_settings() -> None:
    words = ("책", "물", "사과", "나", "Google", "東京", "", 3)
    ko = Eunneun()
    for word in words:
        assert judge(word) == ko.judge(word)
        assert judge(word, reading="구글") == ko.judge(word, reading="구글")
        assert eunneun.format("{:은} {x:이}", word, x=word) == ko.format(
            "{:은} {x:이}", word, x=word
        )
        for josa in ("은/는", "이/가", "으로/로", "에서"):
            assert pick(word, josa) == ko.pick(word, josa)
            assert attach(word, josa) == ko.attach(word, josa)
            assert pick(word, josa, reading="구글") == ko.pick(word, josa, reading="구글")
            assert attach(word, josa, reading="구글") == ko.attach(word, josa, reading="구글")


@pytest.mark.parametrize("name", ["attach", "format", "judge", "pick"])
def test_module_functions_match_the_methods(name: str) -> None:
    # 메서드에 넘기기만 하는 함수라 시그니처와 docstring을 두 곳에 적는다
    function, method = getattr(eunneun, name), getattr(Eunneun, name)
    assert inspect.isfunction(function)
    assert (function.__name__, function.__qualname__) == (name, name)
    assert inspect.signature(function) == inspect.signature(getattr(Eunneun(), name))
    assert inspect.getdoc(function) == inspect.getdoc(method)
