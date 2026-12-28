"""대명사 불규칙(J5)."""

import unicodedata
from typing import Any

import pytest

from eunneun import Eunneun, attach, format, judge, pick

IRREGULAR = {"나": "내가", "저": "제가", "너": "네가", "누구": "누가"}


@pytest.mark.parametrize("word", IRREGULAR)
@pytest.mark.parametrize("josa", ["이/가", "가/이", "이(가)", "(이)가", "이", "가", ("이", "가")])
def test_attach_changes_the_pronoun(word: str, josa: str | tuple[str, str]) -> None:
    assert attach(word, josa) == IRREGULAR[word]
    assert attach(unicodedata.normalize("NFD", word), josa) == IRREGULAR[word]


@pytest.mark.parametrize("word", IRREGULAR)
def test_pick_returns_the_regular_form_and_judge_tells(word: str) -> None:
    assert pick(word, "이/가") == "가"
    assert judge(word).irregular == IRREGULAR[word]


@pytest.mark.parametrize(
    ("word", "josa", "expected"),
    [
        # 앞말 전체가 정확히 대명사가 아니면 규칙형이다
        ("'나", "이/가", "'나가"),
        ("누구누구", "이/가", "누구누구가"),
        (" 나", "이/가", " 나가"),
        ("그리고 나", "이/가", "그리고 나가"),
        ("하나", "이/가", "하나가"),
        ("너희", "이/가", "너희가"),
        # 이/가가 아닌 조사
        ("나", "이라고/라고", "나라고"),
        ("나", "은/는", "나는"),
        ("나", "을/를", "나를"),
        ("나", "이나/나", "나나"),
        ("너", "이야말로/야말로", "너야말로"),
        ("나", "에게", "나에게"),
        ("저", "의", "저의"),
        ("누구", "이가/가", "누구가"),
    ],
)
def test_regular_otherwise(word: str, josa: str, expected: str) -> None:
    assert attach(word, josa) == expected


@pytest.mark.parametrize("word", ["'나'", "나(본인)", "나 ", "나."])
def test_wrapped_pronoun_is_not_changed(word: str) -> None:
    assert attach(word, "이/가") == word + "가"
    assert judge(word).irregular is None


def test_option_turns_it_off() -> None:
    ko = Eunneun(irregular=False)
    for word, irregular in IRREGULAR.items():
        assert ko.attach(word, "이/가") == word + "가"
        # judge는 설정과 상관없이 불규칙형이 있다는 것을 알려 준다
        assert ko.judge(word).irregular == irregular


def test_number_written_as_a_pronoun() -> None:
    # 붙이기, 포맷, 판정이 같은 글을 본다
    class Name(int):
        def __str__(self) -> str:
            return "나"

    word: Any = Name(1)
    assert attach(word, "이/가") == format("{!s:이}", word) == judge(word).irregular == "내가"
    assert Eunneun(irregular=False).attach(word, "이/가").startswith("나")


def test_reading_does_not_change_the_rule() -> None:
    # 불규칙은 발음이 아니라 앞말의 글자로 정한다
    assert attach("나", "이/가", reading="나") == "내가"
    assert attach("NA", "이/가", reading="나") == "NA가"
