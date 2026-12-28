"""발음 주입(P1 ~ P3)과 판정 순서(플랜 5.7절), 추정 끄기의 경로(U3)."""

from collections.abc import Callable
from typing import Any, Literal
from unicodedata import normalize

import pytest

from eunneun import (
    Batchim,
    Eunneun,
    Grade,
    JosaForms,
    Judgment,
    ReadingError,
    Source,
    attach,
    judge,
    pick,
)

BAD_READINGS = ["", "google", "구글!", "구글 ", "ㄱ", "\u11a8", "3", Batchim.UNKNOWN, 3, b"x", True]


# ── reading ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("reading", "batchim"),
    [
        ("엠피스리", Batchim.NONE),
        ("구글", Batchim.RIEUL),
        ("슬랙", Batchim.OTHER),
        ("\u1109\u1173\u11af", Batchim.RIEUL),  # NFD '슬'
        ("Google 구글", Batchim.RIEUL),
        (Batchim.NONE, Batchim.NONE),
        (Batchim.RIEUL, Batchim.RIEUL),
        (Batchim.OTHER, Batchim.OTHER),
    ],
)
def test_reading_decides(reading: str | Batchim, batchim: Batchim) -> None:
    assert judge("x", reading=reading) == Judgment(batchim, Grade.CERTAIN, Source.GIVEN)
    topic = "는" if batchim is Batchim.NONE else "은"
    direction = "으로" if batchim is Batchim.OTHER else "로"
    # 출력에는 앞말을 그대로 쓴다
    for word in ("x", "", "책", "사과 ", 3):
        assert pick(word, "은/는", reading=reading) == topic
        assert attach(word, "으로/로", reading=reading) == f"{word}{direction}"


@pytest.mark.parametrize("reading", BAD_READINGS, ids=ascii)
def test_unreadable_reading(reading: object) -> None:
    for call in (
        lambda: pick("책", "은/는", reading=reading),  # type: ignore[arg-type]
        lambda: attach("책", "은/는", reading=reading),  # type: ignore[arg-type]
        lambda: attach("나", "이/가", reading=reading),  # type: ignore[arg-type]
        lambda: judge("책", reading=reading),  # type: ignore[arg-type]
    ):
        with pytest.raises(ReadingError):
            call()


def test_reading_is_not_asked_for_an_invariant_josa() -> None:
    # 불변 조사는 판정 순서를 타지 않는다
    assert attach("Google", "에서", reading="google") == "Google에서"


# ── readings ────────────────────────────────────────────────────────────────

READINGS: dict[str, str | Batchim] = {
    "google": "구글",
    "IT": "아이티",
    "it": "잇",
    "GET": Batchim.OTHER,
    "pro": "프로",
    "maxpro": "맥스프롬",
    "c++": "시플플",
    ".net": "닷넷",
    "값": "갑",
    "galaxy s24": "갤럭시 에스이십사",
    "Air Max 97": "에어맥스 구칠",
    "97": "구십칠이",
}


@pytest.mark.parametrize(
    ("word", "batchim"),
    [
        # 소문자 키는 대소문자를 가리지 않는다
        ("google", Batchim.RIEUL),
        ("Google", Batchim.RIEUL),
        ("GOOGLE", Batchim.RIEUL),
        # 대문자가 든 키는 그대로일 때만 맞고, 같은 길이면 소문자 키보다 먼저다
        ("IT", Batchim.NONE),
        ("it", Batchim.OTHER),
        ("It", Batchim.OTHER),
        ("GET", Batchim.OTHER),
        ("get", None),
        ("Get", None),
        # 여러 낱말로 된 키
        ("Galaxy S24", Batchim.NONE),
        ("삼성 Galaxy S24", Batchim.NONE),
        ("삼성Galaxy S24", Batchim.NONE),
        ("MyGalaxy S24", None),
        ("Galaxy  S24", None),
        ("S24", None),
        ("Nike Air Max 97", Batchim.RIEUL),
        ("Nike air max 97", Batchim.NONE),
        # 키 앞의 공백은 낱말 경계다
        ("삼성 Google", Batchim.RIEUL),
        ("Google\tPro", Batchim.NONE),
        ("Google Play", None),
        # 건너뛰기를 마친 자리에 맞춘다
        ("Google ", Batchim.RIEUL),
        ("'Google'", Batchim.RIEUL),
        ("Google(검색)", Batchim.RIEUL),
        ("[Google](https://a.example)", Batchim.RIEUL),
        ("<b>Galaxy S24</b>!", Batchim.NONE),
        ("(Galaxy S24)", Batchim.NONE),
        ("Galaxy (S24)", None),
        # 낱말 경계
        ("한글Google", Batchim.RIEUL),
        ("my-google", Batchim.RIEUL),
        ("(google", Batchim.RIEUL),
        ("mygoogle", None),
        ("3google", Batchim.RIEUL),
        ("MP3google", None),
        ("Air Max 197", None),
        ("\u0065\u0301google", None),  # NFD 'é' 뒤
        # 이형 선택자가 붙은 이모지는 글자가 아니다
        ("❤\ufe0fGoogle", Batchim.RIEUL),
        ("⚠\ufe0fgoogle", Batchim.RIEUL),
        ("ℹ\ufe0fgoogle", Batchim.RIEUL),
        ("1\ufe0f\u20e3google", Batchim.RIEUL),
        ("🍎Google", Batchim.RIEUL),
        ("\ufe0fgoogle", Batchim.RIEUL),
        ("가\u0301google", Batchim.RIEUL),
        ("e\ufe0fgoogle", None),
        ("e" + "\u0301" * 29 + "google", None),
        ("e" + "\u0301" * 1000 + "google", None),
        ("ASP.NET", Batchim.OTHER),
        ("C++", Batchim.RIEUL),
        ("Objective-C++", Batchim.RIEUL),
        # 가장 긴 키가 이긴다. 긴 키의 경계가 맞지 않으면 짧은 키를 본다
        ("maxpro", Batchim.OTHER),
        ("max-pro", Batchim.NONE),
        ("xmaxpro", None),
    ],
)
def test_readings(word: str, batchim: Batchim | None) -> None:
    ko = Eunneun(readings=READINGS)
    judgment = ko.judge(word)
    if batchim is None:
        # 키가 맞지 않으면 사전 없이 읽은 결과다
        assert judgment == judge(word)
        assert judgment.source is not Source.READINGS
    else:
        assert judgment == Judgment(batchim, Grade.CERTAIN, Source.READINGS)
        assert ko.attach(word, "으로/로") == word + ("으로" if batchim is Batchim.OTHER else "로")


@pytest.mark.parametrize(
    ("key", "word", "found"),
    [
        # 수의 중간에는 맞지 않는다
        ("7", "2.7", False),
        ("7", "1,7", False),
        ("7", "010-1234-7", False),
        ("7", "1/7", False),
        ("7", "10:7", False),
        ("7", "107", False),
        ("007", "10,007", False),
        ("7세대", "2.7세대", False),
        ("7", "온도 2.7", False),
        # 수가 아닌 것과 이어진 숫자에는 맞는다
        ("7", "7", True),
        ("7", "-7", True),
        ("7", "No.7", True),
        ("7", "윈도우 7", True),
        ("7", "윈도우7", True),
        ("7", "Windows-7", True),
        ("7", "1, 7", True),
        ("2.7", "2.7", True),
        ("2.7", "파이썬 2.7", True),
        ("Galaxy S24", "2025.Galaxy S24", True),
        # 숫자 바로 뒤의 단위
        ("kg", "10kg", True),
        ("kg", "10 kg", True),
        ("kg", "10.5kg", True),
        ("kg", "무게 1,000KG", True),
        ("µm", "5µm", True),
        ("5g", "2.5g", False),
        ("5g", "LTE/5G", True),
        ("g", "10g", True),
        ("m", "1.5m", True),
        ("m", "길이5m", True),
        ("kg", "No.5kg", True),
        # 한 글자는 대소문자에 따라 다른 말이다. 숫자 뒤에서는 등록한 그대로일 때만 맞는다
        ("g", "5G", False),
        ("g", "LTE/5G", False),
        ("g", "갤럭시 5G", False),
        ("G", "5G", True),
        ("G", "5g", False),
        ("m", "3M", False),
        ("l", "2L", False),
        ("e", "Wi-Fi 6E", False),
        ("é", "5É", False),
        ("é", "5E\u0301", False),
        ("g", "5 G", True),
        ("gb", "5GB", True),
        # 영문이 앞에 붙은 숫자는 수가 아니라 이름의 일부다
        ("g", "MP3g", False),
        ("m", "M2M", False),
        ("m", "A5m", False),
        ("l", "S2L", False),
        ("b", "B2B", False),
        ("kg", "A10kg", False),
        ("kg", "é10kg", False),
        ("kg", "7" * 200 + "kg", False),
        ("사과", "MP3사과", True),
        # 영문 뒤의 숫자와 영문은 낱말의 일부다
        ("3", "MP3", False),
        ("kg", "pkg", False),
    ],
)
def test_word_boundary_next_to_a_digit(key: str, word: str, found: bool) -> None:
    ko = Eunneun(readings={key: "발음"})
    assert (ko.judge(word).source is Source.READINGS) is found
    if not found:
        assert ko.judge(word) == judge(word)


@pytest.mark.parametrize("key", ["café", "Pokémon Café", "삼성 갤럭시", "값", "Ångström"])
@pytest.mark.parametrize("key_form", ["NFC", "NFD"])
@pytest.mark.parametrize("word_form", ["NFC", "NFD"])
def test_readings_do_not_depend_on_the_normalization_form(
    key: str, key_form: Literal["NFC", "NFD"], word_form: Literal["NFC", "NFD"]
) -> None:
    ko = Eunneun(readings={normalize(key_form, key): Batchim.RIEUL})
    found = Judgment(Batchim.RIEUL, Grade.CERTAIN, Source.READINGS)
    words = [key, f"<b>{key}</b>!", f"새 {key}", *([key.upper()] if key.islower() else [])]
    for word in words:
        assert ko.judge(normalize(word_form, word)) == found
        assert ko.format("{:으로}", normalize(word_form, word)).endswith("로")


def test_key_given_in_both_normalization_forms_keeps_both_readings() -> None:
    # 등록한 낱말의 수도 준 대로다
    composed, decomposed = "caf\u00e9", "cafe\u0301"
    for keys in ((composed, decomposed), (decomposed, composed)):
        ko = Eunneun(readings=dict(zip(keys, ("카페", "카펫"), strict=True)))
        assert [ko.pick(key, "은/는") for key in keys] == ["는", "은"]
        assert repr(ko) == "Eunneun(readings=<2개>)"
    assert repr(Eunneun(readings={composed: "카페"})) == "Eunneun(readings=<1개>)"


@pytest.mark.parametrize("word", ["\u0130stanbul", "I\u0307stanbul", "i\u0307stanbul"])
def test_letter_that_grows_when_lowercased(word: str) -> None:
    # İ는 소문자로 바꾸면 두 글자가 되는 유일한 글자다. 다른 키가 있는지에 따라 달라지지 않는다
    key = "\u0130stanbul".lower()
    for others in ({}, {"istanbul": "이스탄불"}):
        ko = Eunneun(readings={key: "이스탄부", **others})
        assert ko.judge(word) == Judgment(Batchim.NONE, Grade.CERTAIN, Source.READINGS)


@pytest.mark.parametrize(
    ("key", "word"),
    [
        ("google", "GOOGLE"),
        ("οδος", "ΟΔΟΣ"),  # Σ는 낱말 끝에서 ς가 된다
        ("straße", "STRAẞE"),
        ("gauß", "GAUẞ"),
        ("\u0130".lower(), "\u0130"),
        ("\u0130\u0130".lower(), "\u0130i\u0307"),
        ("5k", "5\u212a"),  # 켈빈 기호
        ("ΟΔΟΣ", "ΟΔΟΣ"),
    ],
)
def test_last_letter_in_another_case(key: str, word: str) -> None:
    # 끝 글자로 키를 추리므로, 소문자로 바꾸면 모양이나 길이가 달라지는 글자를 본다. 다른 키가
    # 있어도 결과가 같다
    others = {"a": "가", "ab": "각", "x" * 30: "가"}
    for readings in ({key: "발"}, {key: "발", **others}):
        ko = Eunneun(readings=readings)
        for text in (word, f"새 {word}", f"<b>{word}</b>"):
            assert ko.judge(text).source is Source.READINGS, text
        assert ko.judge(word + "z").source is not Source.READINGS


def test_shorter_key_is_used_when_the_longer_one_starts_inside_a_word() -> None:
    ko = Eunneun(readings={"air pro": "가", "pro": "발", "o": "각"})
    assert ko.pick("air pro", "으로/로") == ko.pick("chair-pro", "으로/로") == "로"
    assert [ko.judge(word).batchim for word in ("air pro", "chair pro", "pr-o", "macpro x")] == [
        Batchim.NONE,
        Batchim.RIEUL,
        Batchim.OTHER,
        judge("macpro x").batchim,
    ]


def test_readings_come_before_reading_hangul() -> None:
    ko = Eunneun(readings={"값": "가"})
    assert ko.judge("값") == Judgment(Batchim.NONE, Grade.CERTAIN, Source.READINGS)
    # 한글 사이는 낱말 경계가 아니다
    assert ko.judge("대푯값").source is Source.HANGUL
    assert judge("값").source is Source.HANGUL


def test_readings_are_copied() -> None:
    readings = {"google": "구글"}
    ko = Eunneun(readings=readings)
    readings["google"] = "구그"
    readings["slack"] = "슬랙"
    assert ko.judge("google").batchim is Batchim.RIEUL
    assert ko.judge("slack").source is Source.ENGLISH


@pytest.mark.parametrize("reading", BAD_READINGS, ids=ascii)
def test_unreadable_value_is_an_error_when_created(reading: object) -> None:
    with pytest.raises(ReadingError):
        Eunneun(readings={"google": reading})  # type: ignore[dict-item]


@pytest.mark.parametrize("word", ["", " ", " google", "google\n", "삼성 Galaxy ", 3, None])
def test_key_that_can_never_match_is_an_error(word: object) -> None:
    with pytest.raises(ReadingError):
        Eunneun(readings={word: "구글"})  # type: ignore[dict-item]


@pytest.mark.parametrize("word", ["Yahoo!", "Apple(사과)", "'Java'", "<b>", "🍎", "Java\u200b"])
def test_key_ending_with_a_skipped_letter_is_an_error(word: str) -> None:
    with pytest.raises(ReadingError, match="빼고 적어야"):
        Eunneun(readings={word: "야후"})


def test_key_can_end_with_a_symbol_that_is_read() -> None:
    ko = Eunneun(readings={"c#": "시샵", "Disney+": "디즈니플러스", "{name}": "이름", "50%": "반"})
    assert ko.judge("C#").source is Source.READINGS
    assert ko.judge("Disney+").source is Source.READINGS
    assert ko.attach("{name}", "은/는") == "{name}은"
    assert ko.attach("전체의 50%", "은/는") == "전체의 50%은"
    assert ko.attach("150%", "은/는") == "150%는"


# ── resolver ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("word", "chunk"),
    [
        ("Galaxy", "Galaxy"),
        ("삼성 Galaxy", "Galaxy"),
        ("한글English", "한글English"),
        # 끝의 건너뛰는 글자와 괄호는 빠진다
        ("Slack ", "Slack"),
        ("Slack\n", "Slack"),
        ("Slack!!", "Slack"),
        ("Slack(메신저)", "Slack"),
        ("Slack (메신저) (업무용)", "Slack"),
        ("(주)LG", "LG"),
        # 감싼 글자는 앞쪽에서도 빠진다
        ("'Java'", "Java"),
        ("“Java”", "Java"),
        ("『Java』", "Java"),
        ("**Java**", "Java"),
        ("__Java__", "Java"),
        ("~~Java~~", "Java"),
        ("`Java`", "Java"),
        ("<Java>", "Java"),
        ("<b>Java</b>", "Java"),
        ("[Java](https://a.example)", "Java"),
        ("사과 [Java](https://a.example)", "Java"),
        ("🍎Java🍎", "Java"),
        ("\u202aJava\u202c", "Java"),
        ("❤\ufe0fJava", "Java"),
        ("&quot;Java&quot;", "Java"),
        ("사과&nbsp;Java&nbsp;", "Java"),
        ("caf&eacute;", "caf&eacute;"),
        # 낱말 안의 문장부호는 남는다
        ("Node.js", "Node.js"),
        ("Wi-Fi", "Wi-Fi"),
        ("Wi\u2011Fi", "Wi\u2011Fi"),
        ("user_name", "user_name"),
        ("AT&T", "AT&T"),
        ("Levi’s", "Levi’s"),
        ("user@example.com", "user@example.com"),
        (".env", ".env"),
        ("No.1", "No.1"),
        ("1/2", "1/2"),
        ("ＡＢ－Ｃ", "ＡＢ－Ｃ"),
        # 읽지 않는 글자도 콜백에는 넘긴다
        ("大韓民國", "大韓民國"),
        ("Beyoncé", "Beyoncé"),
        ("Beyonce\u0301", "Beyonce\u0301"),
        ("ㅋㅋ", "ㅋㅋ"),
        ("안녕 {name}.", "{name}"),
        # 물을 것이 없다
        ("", None),
        (" ", None),
        ("...", None),
        ("()", None),
        ("🍎", None),
        # 어디를 읽을지 알 수 없다
        ("공지 [Java]", None),
    ],
)
def test_resolver_receives_the_last_token(word: str, chunk: str | None) -> None:
    # 추정으로 읽는 영어도 콜백에 넘어가도록 추정을 끈다
    asked: list[str] = []
    ko = Eunneun(estimate=False, resolver=lambda chunk: asked.append(chunk))
    assert ko.attach(word, "은/는") == word + "은(는)"
    assert asked == ([] if chunk is None else [chunk])


def test_resolver_answers() -> None:
    answers: dict[str, str | Batchim] = {"Galaxy": "갤럭시", "S24": Batchim.NONE, "Slack": "슬랙"}
    asked: list[str] = []

    def resolver(chunk: str) -> str | Batchim | None:
        asked.append(chunk)
        return answers.get(chunk)

    ko = Eunneun(estimate=False, resolver=resolver)
    assert ko.attach("삼성 Galaxy", "은/는") == "삼성 Galaxy는"
    assert ko.pick("S24", "은/는") == "는"
    assert ko.judge("Slack") == Judgment(Batchim.OTHER, Grade.CERTAIN, Source.RESOLVER)
    # None은 모른다는 답이다. on_unknown으로 간다. judge는 추정한 결과를 그대로 알려 준다
    assert ko.attach("Kubernetes", "은/는") == "Kubernetes은(는)"
    assert ko.judge("Kubernetes") == Judgment(Batchim.NONE, Grade.ESTIMATED, Source.ENGLISH)
    assert ko.judge("東京") == Judgment(Batchim.UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)
    assert asked == ["Galaxy", "S24", "Slack", "Kubernetes", "Kubernetes", "東京"]


def test_resolver_is_called_only_when_unknown() -> None:
    def resolver(chunk: str) -> str:
        raise AssertionError(chunk)

    ko = Eunneun(resolver=resolver, readings={"google": "구글"})
    assert ko.attach("책", "은/는") == "책은"
    assert ko.attach("Google", "은/는") == "Google은"
    assert ko.attach("Slack", "은/는", reading="슬랙") == "Slack은"
    assert ko.attach("Slack", "에서") == "Slack에서"
    # 숫자와 추정으로 읽은 말, 예외 사전에 있는 말도 묻지 않는다
    assert ko.attach("2024", "은/는") == "2024는"
    assert ko.attach("10kg", "은/는") == "10kg은"
    assert ko.attach("Slack", "은/는") == "Slack은"
    assert ko.attach("MP3", "은/는") == "MP3는"
    assert ko.attach("type", "은/는") == "type은"


@pytest.mark.parametrize("answer", BAD_READINGS, ids=ascii)
def test_unreadable_answer(answer: object) -> None:
    ko = Eunneun(resolver=lambda chunk: answer)  # type: ignore[arg-type, return-value]
    for call in (lambda: ko.attach("東京", "은/는"), lambda: ko.judge("東京")):
        with pytest.raises(ReadingError):
            call()


def test_resolver_exception_is_not_caught() -> None:
    def resolver(chunk: str) -> str:
        raise TimeoutError(chunk)

    with pytest.raises(TimeoutError, match="東京"):
        Eunneun(resolver=resolver).attach("東京", "은/는")


# ── 발음을 읽을 수 없을 때 어느 낱말인지 ─────────────────────────────────────


@pytest.mark.parametrize("reading", ["book", "", Batchim.UNKNOWN, 3], ids=ascii)
def test_reading_error_carries_the_word_and_the_reading(reading: Any) -> None:
    ko = Eunneun(resolver=lambda chunk: reading)
    calls: list[tuple[object, Callable[[], object]]] = [
        # 호출한 앞말
        ("책", lambda: attach("책", "은/는", reading=reading)),
        ("일본 東京!", lambda: judge("일본 東京!", reading=reading)),
        ("3", lambda: pick(3, "은/는", reading=reading)),
        # 사전의 키
        ("b", lambda: Eunneun(readings={"a": "가", "b": reading, "c": "다"})),
        # resolver에 넘긴 낱말
        ("東京", lambda: ko.attach("일본 東京!", "은/는")),
        ("東京", lambda: ko.judge("(東京)")),
        ("東京", lambda: ko.format("일본 {}({}){~:은}", "東京", "도시")),
    ]
    for word, call in calls:
        with pytest.raises(ReadingError) as caught:
            call()
        assert (caught.value.word, caught.value.reading) == (word, reading)
        shown = "int 타입" if reading == 3 else repr(reading)
        assert str(caught.value).startswith(f"{word!r}의 발음을 읽을 수 없다: {shown}. ")


@pytest.mark.parametrize(
    ("word", "shown"),
    [
        ("", "''"),
        (" google", "' google'"),
        ("Yahoo!", "'Yahoo!'"),
        (3, "int 타입"),
        (None, "None"),
    ],
)
def test_reading_error_carries_the_key_that_can_never_match(word: Any, shown: str) -> None:
    with pytest.raises(ReadingError) as caught:
        Eunneun(readings={"a": "가", word: "구글"})
    assert (caught.value.word, caught.value.reading) == (word, None)
    assert str(caught.value).endswith(f": {shown}")


# ── 추정 끄기 ───────────────────────────────────────────────────────────────


def test_estimates_are_used_by_default() -> None:
    assert attach("10kg", "은/는") == "10kg은"
    assert attach("C++", "은/는") == "C++는"


def test_estimates_can_be_treated_as_unknown() -> None:
    ko = Eunneun(estimate=False)
    assert ko.pick("10kg", "은/는") == "은(는)"
    assert ko.attach("10kg", "은/는") == "10kg은(는)"
    assert Eunneun(estimate=False, on_unknown="without_batchim").attach("10kg", "은/는") == "10kg는"
    # 확실 등급은 그대로다
    assert ko.attach("10km", "은/는") == "10km는"
    # judge는 추정한 결과를 그대로 알려 준다
    assert ko.judge("10kg") == Judgment(Batchim.OTHER, Grade.ESTIMATED, Source.NUMBER)


def test_on_unknown_receives_the_estimate_when_estimates_are_off() -> None:
    judgments: list[Judgment] = []

    def on_unknown(word: str, forms: JosaForms, judgment: Judgment) -> str:
        judgments.append(judgment)
        return forms.with_batchim

    assert Eunneun(estimate=False, on_unknown=on_unknown).attach("C#", "은/는") == "C#은"
    assert judgments == [Judgment(Batchim.OTHER, Grade.ESTIMATED, Source.ALNUM)]


def test_resolver_is_asked_when_estimates_are_off() -> None:
    ko = Eunneun(estimate=False, resolver={"10kg": "십 킬로", "C#": "시샵"}.get)
    assert ko.attach("10kg", "은/는") == "10kg는"
    assert ko.judge("무게 10kg") == Judgment(Batchim.NONE, Grade.CERTAIN, Source.RESOLVER)
    # 콜백도 모르면 추정은 추정으로 남고 붙일 때는 모름이다
    assert ko.judge("C++").grade is Grade.ESTIMATED
    assert ko.attach("C++", "은/는") == "C++은(는)"
