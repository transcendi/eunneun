"""긴 입력에서도 호출 한 번이 하는 일에 상한이 있다(Q1, E7).

시간 검사는 자릿수가 틀어진 회귀만 잡도록 느슨하게 둔다. 개발 기계에서 긴 앞말은 1 ms, 긴 조사
표기는 5 ms 안에 끝난다. 표기의 해석이 길이의 제곱에 비례하면 몇 초가 걸린다.
"""

import time
from collections.abc import Callable

import pytest
from hypothesis import given
from hypothesis import strategies as st

from eunneun import Batchim, Eunneun, Grade, JosaNotationError, attach, format, judge
from eunneun import _skipping as skipping
from eunneun._skipping import (
    LOOKBACK,
    _follows_space,  # pyright: ignore[reportPrivateUsage]
    _is_blank,  # pyright: ignore[reportPrivateUsage]
)

SIZE = 100_000
LIMIT_SECONDS = 0.05

LONG_WORDS = {
    "한글 토큰": "가" * SIZE,
    "조합형 한글 토큰": "\u1100\u1161" * (SIZE // 2),
    "영문 토큰": "a" * SIZE,
    "숫자 토큰": "1" * SIZE,
    "0으로 끝나는 숫자": "1" + "0" * SIZE,
    "쉼표 묶음": "1" + ",000" * (SIZE // 4),
    "하이픈 묶음": "1-" * (SIZE // 2) + "1",
    "전각 숫자": "１" * SIZE,
    "한자": "漢" * SIZE,
    "낱자모": "ㅋ" * SIZE,
    "결합 부호": "a" + "\u0301" * SIZE,
    "겹친 괄호": "(" * (SIZE // 2) + "책" + ")" * (SIZE // 2),
    "종류를 섞어 겹친 괄호": "([{" * (SIZE // 6) + "책" + "}])" * (SIZE // 6),
    "어긋나게 겹친 괄호": "([{" * (SIZE // 6) + "책" + ")]}" * (SIZE // 6),
    "짝 없는 닫는 괄호": "책" + ")" * SIZE,
    "짝 없는 닫는 괄호의 반복": "책)" * (SIZE // 2),
    "짝 없는 여는 괄호": "책" + "(" * SIZE,
    "빈 괄호": "책" + "()" * (SIZE // 2),
    "링크": "[책](/x)" * (SIZE // 7),
    "글이 없는 링크": "책" + "[](/x)" * (SIZE // 6),
    "겹친 링크": "[" * (SIZE // 6) + "책" + "](/x)" * (SIZE // 6),
    "공백 뒤의 대괄호": "책" + " []" * (SIZE // 3),
    "태그": "책" + "<b>" * (SIZE // 3),
    "긴 태그": "책<a " + "x" * SIZE + ">",
    "닫는 화살괄호": "책" + ">" * SIZE,
    "화살괄호 쌍": "책" + "<>" * (SIZE // 2),
    "공백": "책" + " " * SIZE,
    "공백 엔티티": "책" + "&nbsp;" * (SIZE // 6),
    "세미콜론": "&" + ";" * SIZE,
    "따옴표 엔티티와 숫자": "&#39" + ";" * SIZE + "5&#34;",
    "문장부호": "책" + "…" * SIZE,
    "이모지": "책" + "🍎" * SIZE,
    "폭 없는 공백": "책" + "\u200b" * SIZE,
    "호환 괄호 문자": "책" + "㈜" * SIZE,
    "읽는 기호": "A" + "+" * SIZE,
    "플레이스홀더": "{" * (SIZE // 2) + "x" + "}" * (SIZE // 2),
    "짝 없는 따옴표": "가 " * (SIZE // 2) + '5"',
}
# 상한 바로 안쪽이라 끝까지 훑는 입력
FULL_SCANS = {
    "겹친 괄호": "(" * (LOOKBACK // 2 - 1) + "책" + ")" * (LOOKBACK // 2 - 1),
    "짝 없는 닫는 괄호": ")]}" * (LOOKBACK // 3),
    "닫는 화살괄호 앞의 여는 화살괄호": "<" + ">" * (LOOKBACK - 1),
    "이모지": "🍎" * LOOKBACK,
    "전각 대괄호 쌍": "［］" * (LOOKBACK // 2),
    "공백 뒤에 겹친 대괄호": " [" * (LOOKBACK // 3) + "책" + "]" * (LOOKBACK // 3),
    "이모지 뒤에 겹친 대괄호": " 🍎[" * (LOOKBACK // 4) + "책" + "]" * (LOOKBACK // 4),
}
# 글자 수에 맞춰 늘리는 입력. 이어지거나 겹친 괄호가 같은 글자를 함께 지나친다
SCALED: dict[str, Callable[[int], str]] = {
    "전각 대괄호 쌍": lambda n: "［］" * (n // 2),
    "공백 뒤의 전각 대괄호 쌍": lambda n: " ［］" * (n // 3),
    "공백 뒤에 겹친 대괄호": lambda n: " [" * (n // 3) + "책" + "]" * (n // 3),
    "이모지 뒤에 겹친 대괄호": lambda n: " 🍎[" * (n // 4) + "책" + "]" * (n // 4),
    "겹친 링크": lambda n: "[" * (n // 6) + "🍎" * (n // 6) + "](/)" * (n // 6),
    "이모지": lambda n: "🍎" * n,
}


def best_seconds(call: Callable[[], object], times: int = 1) -> float:
    """다섯 번 잰 것 중 가장 빠른 호출당 시간."""
    results: list[float] = []
    for _ in range(5):
        start = time.perf_counter()
        for _ in range(times):
            call()
        results.append((time.perf_counter() - start) / times)
    return min(results)


@pytest.mark.parametrize(
    "word",
    [*LONG_WORDS.values(), *FULL_SCANS.values()],
    ids=[*LONG_WORDS, *(f"상한까지: {name}" for name in FULL_SCANS)],
)
def test_long_input_ends_in_time(word: str) -> None:
    ko = Eunneun(readings={"galaxy s24": "갤럭시"}, resolver=lambda chunk: None)
    for instance in (Eunneun(), ko):
        assert instance.attach(word, "은/는").startswith(word)
        assert best_seconds(lambda ko=instance: ko.attach(word, "은/는")) < LIMIT_SECONDS  # type: ignore[misc]


def test_length_of_a_hangul_word_does_not_matter() -> None:
    long_word = "가" * 10_000
    for josa in ("은/는", "이/가"):
        short = best_seconds(lambda josa=josa: attach("사과", josa), 2000)  # type: ignore[misc]
        long = best_seconds(lambda josa=josa: attach(long_word, josa), 2000)  # type: ignore[misc]
        assert long < short * 10


@pytest.mark.parametrize(
    "notation",
    ["(은)" + "가" * SIZE, "까지로" * (SIZE // 3), "은/" + "는" * SIZE],
    ids=["괄호", "이어 적은 조사", "쌍"],
)
def test_long_notation_ends_in_time(notation: str) -> None:
    template = f"{{:{notation}}}"

    def call() -> None:
        with pytest.raises(JosaNotationError):
            attach("책", notation)
        with pytest.raises(JosaNotationError):
            format(template, "책")

    assert best_seconds(call) < LIMIT_SECONDS


@pytest.mark.parametrize("word", ["사과", "Google", "2024", "'책(도서)'", "東京"])
def test_time_of_a_short_call(word: str) -> None:
    # 합격선(한글 1 µs, 그 밖 3 µs)은 릴리스 판정에서 잰다
    assert best_seconds(lambda: attach(word, "은/는"), 1000) < 100e-6


@pytest.mark.parametrize("build", SCALED.values(), ids=SCALED)
def test_work_inside_the_limit_is_linear(
    build: Callable[[int], str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # 시간 대신 글자를 분류한 횟수를 센다. 괄호마다 같은 글자를 다시 훑으면 네 배로 는다
    calls = 0
    is_silent = skipping.is_silent

    def counted(char: str) -> bool:
        nonlocal calls
        calls += 1
        return is_silent(char)

    monkeypatch.setattr(skipping, "is_silent", counted)
    counts: list[int] = []
    for size in (LOOKBACK // 4, LOOKBACK // 2, LOOKBACK - 4):
        calls = 0
        judge(build(size))
        counts.append(calls)
    assert 0 < counts[1] <= counts[0] * 2.2
    assert counts[2] <= counts[1] * 2.2
    assert counts[2] <= 4 * LOOKBACK


# 훑은 자리의 기록이 한 자리라도 어긋나면 결과가 틀리거나 끝나지 않는다. 기록을 함께 쓰는 여러 번의
# 호출이 기록 없이 훑은 것과 같은지, 기록이 언제나 한 방향으로 나아가는지 본다
SCANNED = st.text(st.sampled_from("［］🍎' \u200b.;a책("), min_size=1, max_size=12)


@given(word=SCANNED, data=st.data())
def test_recorded_blanks_are_exact(word: str, data: st.DataObject) -> None:
    blanks: dict[int, int] = {}
    for _ in range(4):
        start = data.draw(st.integers(0, len(word)))
        end = data.draw(st.integers(start, len(word)))
        expected = all(skipping.is_silent(char) for char in word[start:end])
        assert _is_blank(word, start, end, blanks) == expected
        for i, j in blanks.items():
            assert i < j <= len(word)
            assert all(skipping.is_silent(char) for char in word[i:j])
        if start < end and skipping.is_silent(word[start]):
            assert start in blanks


def test_recorded_skips_do_not_reach_outside_the_group() -> None:
    passed: dict[int, int] = {}
    assert _follows_space(" 🍎🍎[", 3, 0, passed)
    # 같은 자리를 덩어리의 안에서 다시 보면 덩어리의 처음에서 멈춘다
    assert not _follows_space(" 🍎🍎[", 3, 2, passed)


@given(word=SCANNED, data=st.data())
def test_recorded_skips_before_a_bracket_are_exact(word: str, data: st.DataObject) -> None:
    passed: dict[int, int] = {}
    limit = 0
    for _ in range(4):
        # 덩어리의 안으로 들어가면서 볼 수 있는 처음 자리는 뒤로만 간다
        limit = data.draw(st.integers(limit, len(word)))
        opening = data.draw(st.integers(limit, len(word)))
        fresh = _follows_space(word, opening, limit, {})
        assert _follows_space(word, opening, limit, passed) == fresh
        before = word[opening - 1 : opening] if opening > limit else " "
        if skipping.is_silent(before) and before not in " .;":
            assert opening in passed
        for i, j in passed.items():
            assert 0 <= j < i
            assert all(skipping.is_silent(x) and x not in " .;" for x in word[j:i])


# ── 상한 ────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("filler", [" ", ".", "🍎", "\u200b"], ids=ascii)
def test_skipping_stops_at_the_limit(filler: str) -> None:
    assert judge("책" + filler * (LOOKBACK - 1)).batchim is Batchim.OTHER
    assert judge("책" + filler * LOOKBACK).batchim is Batchim.UNKNOWN


@pytest.mark.parametrize(("opening", "closing"), [("(", ")"), ("[", "]"), ('<a x="', '">')])
def test_matching_stops_at_the_limit(opening: str, closing: str) -> None:
    inside = LOOKBACK - len(opening) - len(closing)
    assert judge(f"책{opening}{'x' * (inside - 1)}{closing}").batchim is Batchim.OTHER
    assert judge(f"책{opening}{'x' * inside}{closing}").batchim is Batchim.UNKNOWN


def test_unmatched_bracket_is_skipped_only_when_the_whole_word_was_seen() -> None:
    assert judge("가" * (LOOKBACK - 2) + "책)").batchim is Batchim.OTHER
    # 상한보다 앞에 짝이 있을지 알 수 없다
    assert judge("가" * LOOKBACK + "책)").batchim is Batchim.UNKNOWN


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("MP", "3</a>"),
        ("2024. 12. ", "24.</a>"),
        ("$", "10</a>"),
        ("$", "10</a>m"),
        ("$ ", "10</a>m"),
        ("A", "5</a>m"),
    ],
)
def test_number_after_a_tag_at_the_limit_is_never_certain(before: str, after: str) -> None:
    # 태그가 상한에 걸리면 숫자 앞의 글자가 보이지 않는다
    for size in range(LOOKBACK - 40, LOOKBACK + 20):
        tag = '<a href="' + "u" * (size - 11) + '">'
        assert len(tag) == size
        assert judge(before + tag + after).grade is not Grade.CERTAIN, size
        if size + len(after) <= LOOKBACK:
            assert judge(tag + after.removesuffix("m")).grade is Grade.CERTAIN


@pytest.mark.parametrize(
    "word",
    [
        *(
            "사과" + " " * 200 + "10 km",
            "10" + " " * 200 + "km",
            "10<b title='" + "x" * 1000 + "'>km</b>",
        ),
        "$<b title='" + "x" * 1000 + "'>10</b>m",
    ],
    ids=["숫자 앞", "단위 앞", "단위 앞의 태그", "숫자 앞의 태그"],
)
def test_unit_is_not_read_as_a_word_when_the_text_before_it_was_cut(word: str) -> None:
    assert judge(word).batchim is Batchim.UNKNOWN


@pytest.mark.parametrize("word", ["MP" + "★" * 200 + "3", "\uffff3", "é" + "\u200b" * 200 + "a"])
def test_nothing_is_read_when_the_text_before_it_was_cut(word: str) -> None:
    assert judge(word).batchim is Batchim.UNKNOWN


def test_greater_than_sign_in_a_long_text_is_not_a_tag() -> None:
    assert judge("가 " * LOOKBACK + "5 > 3") == judge("5 > 3")
    assert judge("가 " * LOOKBACK + "사과>3") == judge("사과>3")


def test_tags_in_a_long_text_do_not_make_reading_slow() -> None:
    # 숫자 앞의 태그를 보려고 넓힌 글도 가까운 한글까지만 푼다
    body = "오늘 <b>서울</b>에서 회의가 있었고 여러 사람이 의견을 나눴다. " * 30
    for end in ("총 <b>3</b>", "Google", "<b>5</b>km", "50%"):
        assert judge(body + end) == judge("가 " + end)
        short = best_seconds(lambda end=end: judge("가 " + end), 200)  # type: ignore[misc]
        long = best_seconds(lambda end=end: judge(body + end), 200)  # type: ignore[misc]
        assert long < short * 5


@pytest.mark.parametrize(
    ("before", "after"),
    [("MP", "3</a>"), ("2024. 12. ", "24.</a>"), ("$", "10</a>"), ("$", "10</a>m"), ("", "3</a>")],
)
def test_hangul_in_a_tag_cut_by_the_limit(before: str, after: str) -> None:
    for tag in ('<a title="{}">', "<a title='{}' class=x>", "<!-- {} -->"):
        word = before + tag.replace("{}", "사과" * LOOKBACK) + after
        assert judge(word).batchim is Batchim.UNKNOWN


def test_tag_with_bare_hangul_in_a_long_text() -> None:
    # 따옴표 없는 한글은 태그의 속성으로 보지 않는다. 글이 길어도 같다
    word = "<a href=/물>10"
    assert judge("가 " * LOOKBACK + word) == judge(word)


def test_text_before_the_limit_is_not_seen() -> None:
    sentence = "문장이 길어도 조사 바로 앞만 본다. " * 100
    assert len(sentence) > LOOKBACK
    for word, batchim in (
        ("책", Batchim.OTHER),
        ("책(도서)", Batchim.OTHER),
        ("'2024'", Batchim.NONE),
    ):
        assert judge(sentence + word).batchim is batchim


def test_resolver_is_not_asked_about_a_chunk_longer_than_the_limit() -> None:
    asked: list[int] = []
    ko = Eunneun(resolver=lambda chunk: asked.append(len(chunk)))
    ko.judge("a" * LOOKBACK)
    ko.judge("a" * (LOOKBACK + 1))
    ko.judge("Java" + " " * LOOKBACK)
    assert asked == [LOOKBACK]


# ── 문장 포맷 ───────────────────────────────────────────────────────────────

SITES = 5_000


@pytest.mark.parametrize(
    "word",
    [*LONG_WORDS.values(), *FULL_SCANS.values()],
    ids=[*LONG_WORDS, *(f"상한까지: {name}" for name in FULL_SCANS)],
)
def test_long_value_in_a_sentence(word: str) -> None:
    attached = attach(word, "은/는")
    assert format("{:은/는}", word) == format("{}{~:은/는}", word) == attached
    assert best_seconds(lambda: format("{0:은/는} {0}{~:은/는}", word)) < LIMIT_SECONDS


@pytest.mark.parametrize(
    ("template", "expected"),
    [
        ("{0:은} {1:을} ", "책은 사과를 "),
        ("{0}님{~:은} ", "책님은 "),
        ("{2:은} ", "東京은(는) "),
        ("책{~:은}{~:은}", "책은은"),
        ("{4.real:은}{3[0]:,:을}", "3은1,000을"),
        ("{1}", "사과"),
        ("{{", "{"),
    ],
)
def test_thousands_of_fields(template: str, expected: str) -> None:
    arguments = ("책", "사과", "東京", [1000], 3)
    assert format(template * SITES, *arguments) == expected * SITES
    assert best_seconds(lambda: format(template * SITES, *arguments)) < 10 * LIMIT_SECONDS


def test_every_site_scans_to_the_limit() -> None:
    # 자리마다 상한까지 훑는 값. 자리 수에만 비례한다
    value = ")]}" * (LOOKBACK // 3)
    seconds = best_seconds(lambda: format("{0:은}" * 500, value))
    assert seconds < 10 * LIMIT_SECONDS


def test_length_of_the_text_before_a_site_does_not_matter() -> None:
    # 자리마다 조립된 글 전체를 다시 이어 붙이면 앞의 글 길이만큼 느려진다
    template = "{0}" + "{1:은} " * SITES
    short = best_seconds(lambda: format(template, "", "책"))
    long = best_seconds(lambda: format(template, "가" * 20 * SIZE, "책"))
    assert long < short * 3


@pytest.mark.parametrize(
    "readings", [None, {"a" * 3 * LOOKBACK: "에이"}, {"b": "비"}], ids=["없음", "긴 키", "짧은 키"]
)
@pytest.mark.parametrize("before", ["", "x", "가", " "], ids=repr)
@pytest.mark.parametrize("size", [LOOKBACK - 1, LOOKBACK, LOOKBACK + 1, 3 * LOOKBACK])
def test_end_of_the_text_is_enough_to_read(
    size: int, before: str, readings: dict[str, str] | None
) -> None:
    # 건너뛰기와 끝 덩어리가 모두 상한에 걸치는 글. 끝만 잘라 읽어도 전체를 읽은 것과 같아야 한다
    asked: list[str] = []
    ko = Eunneun(readings=readings, resolver=asked.append)
    for skipped in ("", "." * (LOOKBACK - 2), "." * (LOOKBACK - 1), "." * LOOKBACK, ")" * 10):
        for chunk in ("a" * size, "漢" * size):
            text = before + chunk + skipped
            asked.clear()
            form = ko.pick(text, "은/는")
            by_pick = list(asked)
            asked.clear()
            assert ko.format("{}{~:은/는}", text) == text + form
            assert asked == by_pick
