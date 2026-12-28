"""공개 API의 모양. 판정 결과와 인스턴스는 바뀌지 않는 값이다(I1, I5, Y5, Y6)."""

import copy
import pickle

import pytest

import eunneun
from eunneun import Eunneun, Final, Grade, Judgment, Source, attach, judge, pick


def test_public_names() -> None:
    assert sorted(eunneun.__all__) == [
        "Eunneun",
        "EunneunError",
        "Final",
        "ForewordTypeError",
        "Grade",
        "JosaNotationError",
        "Judgment",
        "ReadingError",
        "Source",
        "TemplateError",
        "UnknownForewordError",
        "attach",
        "format",
        "judge",
        "pick",
    ]
    public = {name for name in vars(eunneun) if not name.startswith("_")}
    assert public == set(eunneun.__all__)


def test_enum_members() -> None:
    assert [x.name for x in Final] == ["NONE", "RIEUL", "OTHER", "UNKNOWN"]
    assert [x.name for x in Grade] == ["CERTAIN", "ESTIMATED", "UNKNOWN"]
    assert {x.name for x in Source} == {
        *("HANGUL", "NUMBER", "DICTIONARY", "GIVEN", "RESOLVER"),
        *("ENGLISH", "ACRONYM", "ALNUM", "UNREADABLE"),
    }


def test_judgment_is_an_immutable_value() -> None:
    judgment = judge("나")
    assert judgment == Judgment(Final.NONE, Grade.CERTAIN, Source.HANGUL, "내가")
    assert judgment != Judgment(Final.NONE, Grade.CERTAIN, Source.HANGUL)
    assert judgment != (Final.NONE, Grade.CERTAIN, Source.HANGUL, "내가")
    assert len({judgment, judge("나")}) == 1
    for name in ("final", "grade", "source", "irregular", "memo"):
        with pytest.raises(AttributeError):
            setattr(judgment, name, None)
    with pytest.raises(AttributeError):
        del judgment.final  # pyright: ignore[reportAttributeAccessIssue]
    assert copy.copy(judgment) == judgment == pickle.loads(pickle.dumps(judgment))
    assert repr(judgment) == (
        "Judgment(final=Final.NONE, grade=Grade.CERTAIN, source=Source.HANGUL, irregular='내가')"
    )


def test_judgment_can_be_matched() -> None:
    match judge("물"):
        case Judgment(final=Final.RIEUL, grade=grade):
            assert grade is Grade.CERTAIN
        case other:
            pytest.fail(repr(other))


def test_instance_does_not_change() -> None:
    ko = Eunneun()
    for name in ("estimate", "irregular", "on_unknown", "both_style", "readings", "resolver"):
        with pytest.raises(AttributeError):
            setattr(ko, name, None)


def test_instances_do_not_share_settings() -> None:
    ko = Eunneun(on_unknown="with_final", readings={"google": "구그"}, irregular=False)
    assert ko.attach("Google", "은/는") == "Google는"
    assert ko.attach("東京", "은/는") == "東京은"
    assert attach("Google", "은/는") == "Google은"
    assert attach("東京", "은/는") == "東京은(는)"
    assert Eunneun().attach("나", "이/가") == attach("나", "이/가") == "내가"


def test_module_functions_are_methods_of_the_default_instance() -> None:
    words = ("책", "물", "사과", "나", "Google", "東京", "", 3)
    ko = Eunneun()
    for word in words:
        assert judge(word) == ko.judge(word)
        for josa in ("은/는", "이/가", "으로/로", "에서"):
            assert pick(word, josa) == ko.pick(word, josa)
            assert attach(word, josa) == ko.attach(word, josa)
