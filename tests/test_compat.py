"""호환 문자, 낱자모, 범위 밖 문자(R10, R11)."""

import pytest

from eunneun import Batchim, Grade, Judgment, Source, attach, judge

UNKNOWN = Judgment(Batchim.UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)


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
        ("ﬁ", "fi"),
        ("Ｇｏｏｇｌｅ", "Google"),
        ("ＭＰ３", "MP3"),
    ],
)
def test_expanded_characters(word: str, same_as: str) -> None:
    assert judge(word) == judge(same_as)
    # 출력에는 원문을 그대로 쓴다
    assert attach(word, "은/는").startswith(word)


@pytest.mark.parametrize(
    ("word", "batchim", "grade"),
    [
        # 단위 문자는 숫자가 없어도 단위 표로 읽는다
        ("㎏", Batchim.OTHER, Grade.ESTIMATED),
        ("㎎", Batchim.OTHER, Grade.ESTIMATED),
        ("㎞", Batchim.NONE, Grade.CERTAIN),
        ("㎝", Batchim.NONE, Grade.CERTAIN),
        ("㎖", Batchim.NONE, Grade.CERTAIN),
        ("㏄", Batchim.NONE, Grade.CERTAIN),
        ("㎡", Batchim.NONE, Grade.CERTAIN),
        ("㎢", Batchim.NONE, Grade.CERTAIN),
        ("㎥", Batchim.NONE, Grade.CERTAIN),
        ("℃", Batchim.NONE, Grade.CERTAIN),
        ("℉", Batchim.NONE, Grade.CERTAIN),
        ("84㎡", Batchim.NONE, Grade.CERTAIN),
        ("10㎏", Batchim.OTHER, Grade.ESTIMATED),
    ],
)
def test_unit_characters(word: str, batchim: Batchim, grade: Grade) -> None:
    assert judge(word) == Judgment(batchim, grade, Source.NUMBER)


NAMES = {
    **dict(
        zip("ㄱㄴㄷㄹㅁㅂㅅ", ["기역", "니은", "디귿", "리을", "미음", "비읍", "시옷"], strict=True)
    ),
    **dict(
        zip("ㅇㅈㅊㅋㅌㅍㅎ", ["이응", "지읒", "치읓", "키읔", "티읕", "피읖", "히읗"], strict=True)
    ),
    **dict(zip("ㄲㄸㅃㅆㅉ", ["쌍기역", "쌍디귿", "쌍비읍", "쌍시옷", "쌍지읒"], strict=True)),
    **dict(zip("ㄳㄵㄶㄺㄻㄼ", ["시옷", "지읒", "히읗", "기역", "미음", "비읍"], strict=True)),
    **dict(zip("ㄽㄾㄿㅀㅄ", ["시옷", "티읕", "피읖", "히읗", "시옷"], strict=True)),
    **dict(zip("ㅏㅑㅓㅕㅗㅛㅜㅠㅡㅣ", "아야어여오요우유으이", strict=True)),
    **dict(zip("ㅐㅒㅔㅖㅘㅙㅚㅝㅞㅟㅢ", "애얘에예와왜외워웨위의", strict=True)),
    **dict(zip("㉠㉡㉢㉣㉭", ["기역", "니은", "디귿", "리을", "히읗"], strict=True)),
}


def test_every_letter_name_is_covered() -> None:
    assert {chr(code) for code in range(0x3131, 0x3164)} <= set(NAMES)


@pytest.mark.parametrize("jamo", NAMES)
def test_single_jamo_is_read_by_its_name(jamo: str) -> None:
    batchim = judge("가" + NAMES[jamo]).batchim
    for word in (jamo, f"'{jamo}'", f"자음 {jamo}", f"{jamo}!", f"ㄱ, {jamo}"):
        assert judge(word) == Judgment(batchim, Grade.CERTAIN, Source.HANGUL)


@pytest.mark.parametrize(
    "word",
    [
        # 이어지거나 다른 글자에 붙어 있다
        *(
            "ㅋㅋ",
            "ㅋㅋㅋ!",
            "ㄱㄴ",
            "사과ㅋ",
            "사과ㅠㅠ",
            "ㅇㅇ",
            "Aㄱ",
            "1ㄱ",
            "보기㉠",
            "가\u11a8ㄱ",
        ),
        # 옛한글 자모, 채움 문자, 음절이 되지 않은 조합형 자모
        *("ㆍ", "ㅿ", "ㆆ", "\u3164", "\uffa0", "\u1100", "\u1161", "\u11a8", "'\u1100'"),
    ],
    ids=ascii,
)
def test_jamo_that_is_not_read(word: str) -> None:
    assert judge(word) == UNKNOWN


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
        *("Ⅲ", "ⅳ", "Ⅻ", "½", "x²", "CO₂", "Ⅲ3", "α3", "東京 3"),
        *("⺀", "⼀", "々", "ー", "〆"),
    ],
    ids=ascii,
)
def test_other_scripts_are_not_read(word: str) -> None:
    for form in (word, f"「{word}」", f"사과 {word}", f"{word}(사과)", f"{word}!"):
        assert judge(form) == UNKNOWN
        assert attach(form, "은/는") == form + "은(는)"
