"""호환 문자, 범위 밖 문자(R10, R11)."""

import pytest

from eunneun import Final, Grade, Judgment, Source, attach, judge

UNKNOWN = Judgment(Final.UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)


@pytest.mark.parametrize(
    ("word", "same_as"),
    [
        ("１２３", "123"),
        ("１，０００", "1,000"),
        ("－３．０", "-3.0"),
        ("5３", "53"),
        ("𝟏𝟎", "10"),
        ("①", "1"),
        ("⑩", "10"),
        ("㉟", "35"),
        ("⒈", "1"),
        ("⑴", "1"),
        ("제①", "제1"),
        ("５０％", "50%"),
        ("㉮", "가"),
        ("㉯", "나 "),  # 대명사 불규칙은 글자가 정확히 '나'일 때만이다
        ("㈎", "가"),
        ("사과⑴", "사과"),
        ("Ｃ＃", "C#"),
        ("ＡＰＩ", "API"),
        ("ⓐ", "a"),
        ("㎾", "kW"),
    ],
)
def test_expanded_characters(word: str, same_as: str) -> None:
    assert judge(word) == judge(same_as)
    # 출력에는 원문을 그대로 쓴다
    assert attach(word, "은/는").startswith(word)


@pytest.mark.parametrize(
    ("word", "final", "grade"),
    [
        # 단위 문자는 숫자가 없어도 단위 표로 읽는다
        ("㎏", Final.OTHER, Grade.ESTIMATED),
        ("㎎", Final.OTHER, Grade.ESTIMATED),
        ("㎞", Final.NONE, Grade.CERTAIN),
        ("㎝", Final.NONE, Grade.CERTAIN),
        ("㎖", Final.NONE, Grade.CERTAIN),
        ("㏄", Final.NONE, Grade.CERTAIN),
        ("㎡", Final.NONE, Grade.CERTAIN),
        ("㎢", Final.NONE, Grade.CERTAIN),
        ("㎥", Final.NONE, Grade.CERTAIN),
        ("℃", Final.NONE, Grade.CERTAIN),
        ("℉", Final.NONE, Grade.CERTAIN),
        ("84㎡", Final.NONE, Grade.CERTAIN),
        ("10㎏", Final.OTHER, Grade.ESTIMATED),
    ],
)
def test_unit_characters(word: str, final: Final, grade: Grade) -> None:
    assert judge(word) == Judgment(final, grade, Source.NUMBER)


@pytest.mark.parametrize(
    "word",
    [
        *(
            "大韓民國",
            "山",
            "東京",
            "さくら",
            "トヨタ",
            "ﾄﾖﾀ",
            "ラーメン",
            "人々",
            "α",
            "Ω",
            "Москва",
        ),
        *("สวัสดี", "नमस्ते", "שלום", "مرحبا", "ⴰ", "𠮷", "㊗", "㍿", "㏠", "ª", "ß"),
        *("café", "cafe\u0301", "Beyoncé", "Nguyễn", "Zürich", "Malmö", "İstanbul", "Ｃａｆé"),
        *("Ⅲ", "ⅳ", "Ⅻ", "½", "x²", "CO₂", "ﬁ"),
        *("⺀", "⼀", "々", "ー", "〆"),
    ],
    ids=ascii,
)
def test_other_scripts_are_not_read(word: str) -> None:
    for form in (word, f"「{word}」", f"사과 {word}", f"{word}(사과)", f"{word}!"):
        assert judge(form) == UNKNOWN
        assert attach(form, "은/는") == form + "은(는)"
