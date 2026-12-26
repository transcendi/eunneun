"""한글 읽기. 11,172음절을 NFC와 NFD로 전부 본다(R1)."""

import unicodedata
from typing import Literal

import pytest

from eunneun import Final, Grade, Judgment, Source, attach, judge, pick

SYLLABLES = [chr(code) for code in range(ord("가"), ord("힣") + 1)]


def expected_final(syllable: str) -> Final:
    """구현과 다른 방법(NFD 분해 결과)으로 구한 끝소리."""
    jamo = unicodedata.normalize("NFD", syllable)
    if len(jamo) == 2:
        return Final.NONE
    return Final.RIEUL if unicodedata.name(jamo[2]) == "HANGUL JONGSEONG RIEUL" else Final.OTHER


@pytest.mark.parametrize("form", ["NFC", "NFD"])
def test_every_syllable(form: Literal["NFC", "NFD"]) -> None:
    assert len(SYLLABLES) == 11172
    for syllable in SYLLABLES:
        word = unicodedata.normalize(form, syllable)
        final = expected_final(syllable)
        # 앞에 '가'를 붙여 불규칙 대명사와 겹치지 않게 한다
        judgment = judge("가" + word)
        assert judgment == Judgment(final, Grade.CERTAIN, Source.HANGUL), syllable
        assert judge(word).final is final, syllable
        assert pick(word, "은/는") == ("는" if final is Final.NONE else "은"), syllable
        assert pick(word, "으로/로") == ("으로" if final is Final.OTHER else "로"), syllable
        assert attach(word, "을/를") == word + ("를" if final is Final.NONE else "을"), syllable


def test_precomposed_syllable_followed_by_conjoining_final() -> None:
    # '가' + 받침 자모는 정규화하면 한 음절('각')이다
    for index in range(1, 28):
        jongseong = chr(0x11A7 + index)
        composed = unicodedata.normalize("NFC", "가" + jongseong)
        assert len(composed) == 1
        assert judge("가" + jongseong).final is expected_final(composed)


@pytest.mark.parametrize(
    "word",
    [
        "\u1100",  # 초성만
        "\u1161",  # 중성만
        "\u11a8",  # 종성만
        "가\u1161",  # 음절 뒤의 중성
        "각\u11a8",  # 받침이 이미 있다
        "\u1161\u11a8",  # 초성이 없다
        "a\u11a8",
        "\u115f\u1161",  # 초성 채움 문자
        "\u1140\u1161",  # 옛한글 초성
        "\u1100\u1176",  # 옛한글 중성
        "가\u11c3",  # 옛한글 종성
        "ㄱ",  # 낱자모는 단계 2에서 읽는다
        "\uabff",  # 한글 음절 바로 앞
        "\ud7a4",  # 한글 음절 바로 뒤
        "🍎",
        "가\ufe0f",
    ],
)
def test_not_a_complete_syllable_is_unknown(word: str) -> None:
    # 한글 음절 범위를 검사하지 않고 나머지만 구하는 구현은 여기서 틀린 답을 낸다
    assert judge(word) == Judgment(Final.UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)


@pytest.mark.parametrize(
    "word", ["", " ", "책 ", "사과(apple)", "책.", "Google", "3", "漢字", "{name}"]
)
def test_words_not_ending_in_hangul_are_unknown(word: str) -> None:
    assert judge(word).final is Final.UNKNOWN
    assert attach(word, "은/는") == word + "은(는)"


def test_only_the_last_syllable_decides() -> None:
    assert attach("삼성 갤럭시", "이/가") == "삼성 갤럭시가"
    assert attach("3월", "으로/로") == "3월로"
    assert attach("MP3 플레이어", "을/를") == "MP3 플레이어를"
