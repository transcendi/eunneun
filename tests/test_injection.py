"""발음 주입(P1 ~ P3)과 판정 순서(플랜 5.7절), 추정 끄기의 경로(U3)."""

import pytest

from eunneun import Eunneun, Final, Grade, Judgment, ReadingError, Source, attach, judge, pick
from eunneun._types import NONE, UNREADABLE, Verdict

BAD_READINGS = ["", "google", "구글!", "구글 ", "ㄱ", "\u11a8", "3", Final.UNKNOWN, 3, b"x", True]


# ── reading ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("reading", "final"),
    [
        ("엠피스리", Final.NONE),
        ("구글", Final.RIEUL),
        ("슬랙", Final.OTHER),
        ("\u1109\u1173\u11af", Final.RIEUL),  # NFD '슬'
        ("Google 구글", Final.RIEUL),
        (Final.NONE, Final.NONE),
        (Final.RIEUL, Final.RIEUL),
        (Final.OTHER, Final.OTHER),
    ],
)
def test_reading_decides(reading: str | Final, final: Final) -> None:
    assert judge("x", reading=reading) == Judgment(final, Grade.CERTAIN, Source.GIVEN)
    topic = "는" if final is Final.NONE else "은"
    direction = "으로" if final is Final.OTHER else "로"
    # 출력에는 앞말을 그대로 쓴다
    for word in ("x", "", "책", "사과 ", 3):
        assert pick(word, "은/는", reading=reading) == topic
        assert attach(word, "으로/로", reading=reading) == f"{word}{direction}"


@pytest.mark.parametrize("reading", BAD_READINGS, ids=ascii)
def test_unreadable_reading(reading: object) -> None:
    for call in (
        lambda: pick("책", "은/는", reading=reading),  # type: ignore[call-overload]
        lambda: attach("책", "은/는", reading=reading),  # type: ignore[call-overload]
        lambda: attach("나", "이/가", reading=reading),  # type: ignore[call-overload]
        lambda: judge("책", reading=reading),  # type: ignore[arg-type]
    ):
        with pytest.raises(ReadingError):
            call()


def test_reading_is_not_asked_for_an_invariant_josa() -> None:
    # 불변 조사는 판정 순서를 타지 않는다
    assert attach("Google", "에서", reading="google") == "Google에서"


# ── readings ────────────────────────────────────────────────────────────────

READINGS: dict[str, str | Final] = {
    "google": "구글",
    "IT": "아이티",
    "it": "잇",
    "GET": Final.OTHER,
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
    ("word", "final"),
    [
        # 소문자 키는 대소문자를 가리지 않는다
        ("google", Final.RIEUL),
        ("Google", Final.RIEUL),
        ("GOOGLE", Final.RIEUL),
        # 대문자가 든 키는 그대로일 때만 맞고, 같은 길이면 소문자 키보다 먼저다
        ("IT", Final.NONE),
        ("it", Final.OTHER),
        ("It", Final.OTHER),
        ("GET", Final.OTHER),
        ("get", None),
        ("Get", None),
        # 여러 낱말로 된 키
        ("Galaxy S24", Final.NONE),
        ("삼성 Galaxy S24", Final.NONE),
        ("삼성Galaxy S24", Final.NONE),
        ("MyGalaxy S24", None),
        ("Galaxy  S24", None),
        ("S24", None),
        ("Nike Air Max 97", Final.RIEUL),
        ("Nike air max 97", Final.NONE),
        # 키 앞의 공백은 낱말 경계다
        ("삼성 Google", Final.RIEUL),
        ("Google\tPro", Final.NONE),
        ("Google Play", None),
        ("Google ", None),
        # 낱말 경계
        ("한글Google", Final.RIEUL),
        ("my-google", Final.RIEUL),
        ("(google", Final.RIEUL),
        ("mygoogle", None),
        ("3google", None),
        ("\u0065\u0301google", None),  # NFD 'é' 뒤
        ("ASP.NET", Final.OTHER),
        ("C++", Final.RIEUL),
        ("Objective-C++", Final.RIEUL),
        # 가장 긴 키가 이긴다. 긴 키의 경계가 맞지 않으면 짧은 키를 본다
        ("maxpro", Final.OTHER),
        ("max-pro", Final.NONE),
        ("xmaxpro", None),
    ],
)
def test_readings(word: str, final: Final | None) -> None:
    ko = Eunneun(readings=READINGS)
    judgment = ko.judge(word)
    if final is None:
        assert judgment.source is Source.UNREADABLE
    else:
        assert judgment == Judgment(final, Grade.CERTAIN, Source.DICTIONARY)
        assert ko.attach(word, "으로/로") == word + ("으로" if final is Final.OTHER else "로")


def test_readings_come_before_reading_hangul() -> None:
    ko = Eunneun(readings={"값": "가"})
    assert ko.judge("값") == Judgment(Final.NONE, Grade.CERTAIN, Source.DICTIONARY)
    # 한글 사이는 낱말 경계가 아니다
    assert ko.judge("대푯값").source is Source.HANGUL
    assert judge("값").source is Source.HANGUL


def test_readings_are_copied() -> None:
    readings = {"google": "구글"}
    ko = Eunneun(readings=readings)
    readings["google"] = "구그"
    readings["slack"] = "슬랙"
    assert ko.judge("google").final is Final.RIEUL
    assert ko.judge("slack").final is Final.UNKNOWN


@pytest.mark.parametrize("reading", BAD_READINGS, ids=ascii)
def test_unreadable_value_is_an_error_when_created(reading: object) -> None:
    with pytest.raises(ReadingError):
        Eunneun(readings={"google": reading})  # type: ignore[dict-item]


@pytest.mark.parametrize("word", ["", " ", " google", "google\n", "삼성 Galaxy ", 3, None])
def test_key_that_can_never_match_is_an_error(word: object) -> None:
    with pytest.raises(ReadingError):
        Eunneun(readings={word: "구글"})  # type: ignore[dict-item]


# ── resolver ────────────────────────────────────────────────────────────────


def test_resolver_receives_the_last_chunk() -> None:
    answers: dict[str, str | Final] = {"Galaxy": "갤럭시", "S24": Final.NONE, "Slack": "슬랙"}
    asked: list[str] = []

    def resolver(chunk: str) -> str | Final | None:
        asked.append(chunk)
        return answers.get(chunk)

    ko = Eunneun(resolver=resolver)
    assert ko.attach("삼성 Galaxy", "은/는") == "삼성 Galaxy는"
    assert ko.pick("S24", "은/는") == "는"
    assert ko.judge("Slack") == Judgment(Final.OTHER, Grade.CERTAIN, Source.RESOLVER)
    # None은 모른다는 답이다. on_unknown으로 간다
    assert ko.attach("Kubernetes", "은/는") == "Kubernetes은(는)"
    assert ko.judge("Kubernetes") == Judgment(Final.UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)
    assert asked == ["Galaxy", "S24", "Slack", "Kubernetes", "Kubernetes"]


def test_resolver_is_called_only_when_unknown() -> None:
    def resolver(chunk: str) -> str:
        raise AssertionError(chunk)

    ko = Eunneun(resolver=resolver, readings={"google": "구글"})
    assert ko.attach("책", "은/는") == "책은"
    assert ko.attach("Google", "은/는") == "Google은"
    assert ko.attach("Slack", "은/는", reading="슬랙") == "Slack은"
    assert ko.attach("Slack", "에서") == "Slack에서"
    # 끝 덩어리가 비어 있으면 물을 것이 없다
    for word in ("", " ", "Slack ", "Slack\n"):
        assert ko.attach(word, "은/는") == word + "은(는)"


@pytest.mark.parametrize("answer", BAD_READINGS, ids=ascii)
def test_unreadable_answer(answer: object) -> None:
    ko = Eunneun(resolver=lambda chunk: answer)  # type: ignore[arg-type, return-value]
    for call in (lambda: ko.attach("Slack", "은/는"), lambda: ko.judge("Slack")):
        with pytest.raises(ReadingError):
            call()


def test_resolver_exception_is_not_caught() -> None:
    def resolver(chunk: str) -> str:
        raise TimeoutError(chunk)

    with pytest.raises(TimeoutError, match="Slack"):
        Eunneun(resolver=resolver).attach("Slack", "은/는")


# ── 추정 끄기 ───────────────────────────────────────────────────────────────
# 추정 등급을 내는 읽기는 단계 3에서 생긴다. 여기서는 읽기를 바꿔 끼워 인스턴스 쪽 경로만 본다.

ESTIMATED: Verdict = (NONE, Grade.ESTIMATED, Source.ENGLISH)


@pytest.fixture
def estimating_reader(monkeypatch: pytest.MonkeyPatch) -> None:
    def read(word: str) -> tuple[Verdict, int]:
        return (ESTIMATED if word else UNREADABLE), len(word)

    monkeypatch.setattr("eunneun._core.read", read)


@pytest.mark.usefixtures("estimating_reader")
def test_estimates_are_used_by_default() -> None:
    def resolver(chunk: str) -> str:
        raise AssertionError(chunk)

    assert Eunneun(resolver=resolver).attach("Java", "은/는") == "Java는"


@pytest.mark.usefixtures("estimating_reader")
def test_estimates_can_be_treated_as_unknown() -> None:
    ko = Eunneun(estimate=False)
    assert ko.pick("Java", "은/는") == "은(는)"
    assert ko.attach("Java", "은/는") == "Java은(는)"
    assert Eunneun(estimate=False, on_unknown="with_final").attach("Java", "은/는") == "Java은"
    # judge는 추정한 결과를 그대로 알려 준다
    assert ko.judge("Java") == Judgment(Final.NONE, Grade.ESTIMATED, Source.ENGLISH)


@pytest.mark.usefixtures("estimating_reader")
def test_resolver_is_asked_when_estimates_are_off() -> None:
    ko = Eunneun(estimate=False, resolver={"Java": "자바", "Slack": "슬랙"}.get)
    assert ko.attach("Slack", "은/는") == "Slack은"
    assert ko.judge("Slack") == Judgment(Final.OTHER, Grade.CERTAIN, Source.RESOLVER)
    # 콜백도 모르면 추정은 추정으로 남고 붙일 때는 모름이다
    assert ko.judge("Go").grade is Grade.ESTIMATED
    assert ko.attach("Go", "은/는") == "Go은(는)"
