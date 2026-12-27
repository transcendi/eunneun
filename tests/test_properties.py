"""임의의 입력에서 지켜져야 하는 성질(R12, I1, I2, J2, U3)."""

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from eunneun import Eunneun, Final, Grade, Judgment, Source, judge
from eunneun._josa import INVARIANT_FORMS, WITHOUT_FINAL_FORMS

# 한글과 자모, 영문, 숫자, 기호가 충분히 섞이도록 임의의 문자와 함께 뽑는다
CHARACTERS = st.one_of(
    st.characters(),
    st.characters(min_codepoint=0xAC00, max_codepoint=0xD7A3),
    st.characters(min_codepoint=0x1100, max_codepoint=0x11FF),
    st.sampled_from("나저너누구 가각갈abzABZ0123456789.,-()[]{}<>/'\"!?%$#+&*_~`:\u200b\n"),
    st.sampled_from("ㄱㅋㅏ①⑩⑴㈜㉠㎏㎡℃１０Ａ％（）［］｛｝ⅢX²½éñ漢かα°₩€×→★🍎❤\ufe0f\u0301\u20e3"),
)
WORDS = st.text(CHARACTERS, max_size=12)
JOSA = st.sampled_from(
    ["은/는", "이/가", "을/를", "과/와", "아/야", "으로/로", "이에요/예요", "은커녕/는커녕", "론"]
    + [f"{a}/{b}" for b, a in WITHOUT_FINAL_FORMS.items()]
)
INSTANCES = {
    "default": Eunneun(),
    "no_estimate": Eunneun(estimate=False),
    "regular": Eunneun(irregular=False),
    "slash": Eunneun(both_style="은/는"),
    "with_final": Eunneun(on_unknown="with_final"),
    "readings": Eunneun(readings={"a": "에이", "Z": "제트", "3": "셋"}),
    "resolver": Eunneun(resolver=lambda chunk: "답" if chunk.isascii() else None),
}
IRREGULAR = ("나", "저", "너", "누구")

everywhere = pytest.mark.parametrize("ko", INSTANCES.values(), ids=INSTANCES)
# 느린 CI 기계에서 시간 때문에 실패하지 않게 한다
no_deadline = settings(deadline=None)


@everywhere
@no_deadline
@given(word=WORDS, josa=JOSA)
@example(word="", josa="은/는")
@example(word="나", josa="이/가")
def test_attach_is_word_plus_pick(ko: Eunneun, word: str, josa: str) -> None:
    form = ko.pick(word, josa)
    attached = ko.attach(word, josa)
    if ko is not INSTANCES["regular"] and josa == "이/가" and ko.judge(word).irregular:
        assert attached == ko.judge(word).irregular
        assert form == "가"
    else:
        assert attached == word + form


@everywhere
@no_deadline
@given(word=WORDS, josa=st.sampled_from(INVARIANT_FORMS))
def test_invariant_josa_is_always_attached_as_is(ko: Eunneun, word: str, josa: str) -> None:
    assert ko.attach(word, josa) == word + josa


@everywhere
@no_deadline
@given(word=WORDS)
def test_judgment_is_consistent(ko: Eunneun, word: str) -> None:
    judgment = ko.judge(word)
    assert ko.judge(word) == judgment
    unknown = judgment.final is Final.UNKNOWN
    assert unknown == (judgment.grade is Grade.UNKNOWN) == (judgment.source is Source.UNREADABLE)
    if judgment.grade is Grade.ESTIMATED:
        # judge는 추정한 것을 그대로 알려 주고, 추정을 끈 인스턴스는 붙일 때 모름으로 다룬다
        unknown_topic = INSTANCES["no_estimate"].pick("", "은/는")
        assert INSTANCES["no_estimate"].pick(word, "은/는") == unknown_topic
        assert INSTANCES["default"].pick(word, "은/는") != unknown_topic


@no_deadline
@given(word=WORDS, josa=JOSA)
def test_form_follows_the_judgment(word: str, josa: str) -> None:
    ko = INSTANCES["default"]
    judgment = ko.judge(word)
    if judgment.final is Final.UNKNOWN:
        assert ko.pick(word, josa) == ko.pick("", josa)
    else:
        assert ko.pick(word, josa) == ko.pick("", josa, reading=judgment.final)


@no_deadline
@given(prefix=WORDS, word=WORDS.filter(lambda word: word[-1:].isalnum()))
@example(prefix="", word="1/2")
@example(prefix="MP", word="3")
def test_only_the_end_of_the_word_matters(prefix: str, word: str) -> None:
    # 글자나 숫자로 끝나면 건너뛸 것이 없다. 한글과 공백 앞에는 무엇이 와도 끝소리가 같다
    ko = INSTANCES["readings"]
    alone, after = ko.judge(word), ko.judge(f"{prefix}가 {word}")
    assert (after.final, after.grade, after.source) == (alone.final, alone.grade, alone.source)


# 확실하게 읽는 앞말. 한글로 끝나거나 숫자다
SYLLABLES = st.characters(min_codepoint=0xAC00, max_codepoint=0xD7A3)
READABLE = st.one_of(
    st.tuples(WORDS, SYLLABLES).map("".join),
    st.integers().map(str),
    st.decimals(allow_nan=False, allow_infinity=False, places=2).map(str),
)
WRAPPERS = st.sampled_from(
    [
        *("'{}'", '"{}"', "“{}”", "「{}」", "《{}》", "**{}**", "__{}__", "`{}`", "<b>{}</b>"),
        *(
            "{} ",
            "{}\n",
            "{}\u200b",
            "{}!",
            "{}…",
            "{}🍎",
            "{}❤\ufe0f",
            '<span class="x">{}</span>',
        ),
        *("{}(괄호)", "{} (apple)", "{}(1)[2]", "{}（３）", "{}㈜", "{}<br>"),
    ]
)


@no_deadline
@given(word=READABLE, wrappers=st.lists(WRAPPERS, max_size=4))
@example(word="27", wrappers=['"{}"'])
def test_wrapping_does_not_change_the_judgment(word: str, wrappers: list[str]) -> None:
    alone = judge(word)
    assert alone.grade is Grade.CERTAIN
    wrapped = word
    for wrapper in wrappers:
        wrapped = wrapper.replace("{}", wrapped)
    after = judge(wrapped)
    assert (after.final, after.grade, after.source) == (alone.final, alone.grade, alone.source)


@no_deadline
@given(word=READABLE)
def test_whole_word_in_brackets_is_read_inside(word: str) -> None:
    # 안에 괄호가 있으면 짝이 달라질 수 있다
    word = word.translate(dict.fromkeys(map(ord, "()[]{}<>（）［］｛｝")))
    for wrapped in (
        f"({word})",
        f"[{word}]",
        f"（{word}）",
        f"[{word}](https://a.example)",
        f"([{word}])",
    ):
        assert judge(wrapped).final is judge(word).final


@no_deadline
@given(word=WORDS, reading=st.sampled_from([Final.NONE, Final.RIEUL, Final.OTHER]))
def test_given_reading_always_wins(word: str, reading: Final) -> None:
    for ko in INSTANCES.values():
        judgment = ko.judge(word, reading=reading)
        irregular = ko.judge(word).irregular
        assert judgment == Judgment(reading, Grade.CERTAIN, Source.GIVEN, irregular)


@no_deadline
@given(
    josa=st.text(st.one_of(st.characters(), st.sampled_from("은는이가으로에요야/()")), max_size=6)
)
def test_any_notation_is_either_understood_or_a_notation_error(josa: str) -> None:
    from eunneun import JosaNotationError

    try:
        forms = {INSTANCES["default"].pick("", josa, reading=x) for x in (Final.NONE, Final.OTHER)}
    except JosaNotationError as error:
        assert error.josa == josa
    else:
        # 받은 표기에서 나오는 형태는 한글뿐이다
        assert all("가" <= char <= "힣" for form in forms for char in form)
