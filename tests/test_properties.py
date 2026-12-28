"""임의의 입력에서 지켜져야 하는 성질(R12, I1, I2, J2, U3, U4, S2, S3)."""

from collections.abc import Callable
from decimal import Decimal
from fractions import Fraction
from unicodedata import normalize

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from eunneun import Batchim, Eunneun, Grade, Judgment, Source, TemplateError, judge
from eunneun._josa import INVARIANT_FORMS, WITHOUT_BATCHIM_FORMS
from eunneun._lexicon import read_entries

# 한글과 자모, 영문, 숫자, 기호가 충분히 섞이도록 임의의 문자와 함께 뽑는다
CHARACTERS = st.one_of(
    st.characters(),
    st.characters(min_codepoint=0xAC00, max_codepoint=0xD7A3),
    st.characters(min_codepoint=0x1100, max_codepoint=0x11FF),
    st.sampled_from("나저너누구 가각갈abzABZ0123456789.,-()[]{}<>/'\"!?%$#+&*_~`:\u200b\n"),
    st.sampled_from("abcegiklmnoprstuyABCEGIKLMNOPRSTUY"),
    st.sampled_from("ㄱㅋㅏ①⑩⑴㈜㉠㎏㎡℃１０Ａ％（）［］｛｝ⅢX²½éñ漢かα°₩€×→★🍎❤\ufe0f\u0301\u20e3"),
)
WORDS = st.text(CHARACTERS, max_size=12)
JOSA = st.sampled_from(
    ["은/는", "이/가", "을/를", "과/와", "아/야", "으로/로", "이에요/예요", "은커녕/는커녕", "론"]
    + [f"{a}/{b}" for b, a in WITHOUT_BATCHIM_FORMS.items()]
)
INSTANCES = {
    "default": Eunneun(),
    "no_estimate": Eunneun(estimate=False),
    "regular": Eunneun(irregular=False),
    "slash": Eunneun(both_style="은/는"),
    "with_batchim": Eunneun(on_unknown="with_batchim"),
    "readings": Eunneun(readings={"a": "에이", "Z": "제트", "3": "셋"}),
    "resolver": Eunneun(resolver=lambda chunk: "답" if chunk.isascii() else None),
    "no_estimate_resolver": Eunneun(estimate=False, resolver=lambda chunk: "답"),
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
    unknown = judgment.batchim is Batchim.UNKNOWN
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
    if judgment.batchim is Batchim.UNKNOWN:
        assert ko.pick(word, josa) == ko.pick("", josa)
    else:
        assert ko.pick(word, josa) == ko.pick("", josa, reading=judgment.batchim)


@no_deadline
@given(prefix=WORDS, word=WORDS.filter(lambda word: word[-1:].isalnum()))
@example(prefix="", word="1/2")
@example(prefix="MP", word="3")
def test_only_the_end_of_the_word_matters(prefix: str, word: str) -> None:
    # 글자나 숫자로 끝나면 건너뛸 것이 없다. 한글과 공백 앞에는 무엇이 와도 끝소리가 같다
    ko = INSTANCES["readings"]
    alone, after = ko.judge(word), ko.judge(f"{prefix}가 {word}")
    assert (after.batchim, after.grade, after.source) == (alone.batchim, alone.grade, alone.source)


# 확실하게 읽는 앞말. 한글로 끝나거나 숫자다
SYLLABLES = st.characters(min_codepoint=0xAC00, max_codepoint=0xD7A3)
READABLE = st.one_of(
    st.tuples(WORDS, SYLLABLES).map("".join),
    st.integers().map(str),
    # 연.월일 수 있는 꼴(2024.12)은 읽지 않는다
    st.decimals(allow_nan=False, allow_infinity=False, places=2)
    .filter(lambda number: not 1900 <= abs(number) < 2100)
    .map(str),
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
    assert (after.batchim, after.grade, after.source) == (alone.batchim, alone.grade, alone.source)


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
        assert judge(wrapped).batchim is judge(word).batchim


@no_deadline
@given(word=WORDS, reading=st.sampled_from([Batchim.NONE, Batchim.RIEUL, Batchim.OTHER]))
def test_given_reading_always_wins(word: str, reading: Batchim) -> None:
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
        forms = {
            INSTANCES["default"].pick("", josa, reading=x) for x in (Batchim.NONE, Batchim.OTHER)
        }
    except JosaNotationError as error:
        assert error.josa == josa
    else:
        # 받은 표기에서 나오는 형태는 한글뿐이다
        assert all("가" <= char <= "힣" for form in forms for char in form)


# ── 영어 ────────────────────────────────────────────────────────────────────

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
# 규칙이 보는 끝 철자가 고루 나오도록 임의의 영문 뒤에 흔한 끝 철자를 붙인다
ENDINGS = ["", "l", "le", "me", "ne", "ng", "ck", "tt", "tte", "ook", "iot", "mb", "R", "OS", "S"]
TOKENS = st.builds(
    str.__add__, st.text(st.sampled_from(LETTERS), max_size=8), st.sampled_from(ENDINGS)
).filter(bool)
LEXICON = {word for word, _, _ in read_entries()}
# 영문 한 자리 뒤에서 영어로 읽은 숫자의 끝소리
ENGLISH_DIGITS = ["제로", "원", "투", "스리", "포", "파이브", "식스", "세븐", "에이트", "나인"]


@no_deadline
@given(token=TOKENS)
@example(token="type")
@example(token="GET")
def test_english_token_is_estimated_unless_it_is_in_the_lexicon(token: str) -> None:
    judgment = judge(token)
    assert judgment.batchim is not Batchim.UNKNOWN
    unknown_topic = INSTANCES["no_estimate"].pick("", "은/는")
    if token in LEXICON or token.lower() in LEXICON:
        assert (judgment.grade, judgment.source) == (Grade.CERTAIN, Source.DICTIONARY)
        assert INSTANCES["no_estimate"].pick(token, "은/는") != unknown_topic
    else:
        assert judgment.grade is Grade.ESTIMATED
        assert judgment.source in (Source.ENGLISH, Source.ACRONYM)
        # 추정을 끄면 고르지 않는다
        assert INSTANCES["no_estimate"].pick(token, "은/는") == unknown_topic


@no_deadline
@given(token=TOKENS)
def test_case_of_the_first_letter_does_not_matter_for_a_word(token: str) -> None:
    # 소문자 낱말과 첫 글자만 대문자로 쓴 낱말은 같은 말이다
    lower = token.lower()
    if {lower, lower.capitalize()} & LEXICON:
        return
    assert judge(lower).batchim is judge(lower.capitalize()).batchim


@no_deadline
@given(
    token=TOKENS,
    number=st.integers(0, 10**7),
    separator=st.sampled_from(["", " ", "-", ".", "_", ". "]),
)
@example(token="e", number=3, separator="-")
def test_number_after_letters_is_never_certain(token: str, number: int, separator: str) -> None:
    judgment = judge(f"{token}{separator}{number}")
    assert (judgment.grade, judgment.source) == (Grade.ESTIMATED, Source.ALNUM)
    if number < 10:
        assert judgment.batchim is judge(ENGLISH_DIGITS[number]).batchim
    else:
        assert judgment.batchim is judge(number).batchim


INLINE = st.sampled_from(
    ["{}", "<b>{}</b>", "**{}**", "'{}'", "“{}”", "`{}`", '<span class="x">{}</span>', "~~{}~~"]
)


@no_deadline
@given(
    token=TOKENS,
    number=st.integers(0, 10**7).map(str),
    separator=st.sampled_from(["", " ", "  ", "-", " - ", ".", "/", "! ", ", ", ": "]),
    around_token=INLINE,
    around_number=INLINE,
)
def test_marking_up_the_parts_does_not_change_a_number_after_letters(
    token: str, number: str, separator: str, around_token: str, around_number: str
) -> None:
    written = around_token.replace("{}", token) + separator + around_number.replace("{}", number)
    assert judge(written) == judge(token + separator + number)


@no_deadline
@given(token=TOKENS, syllable=SYLLABLES)
def test_hangul_after_english_decides(token: str, syllable: str) -> None:
    expected = Judgment(judge("가" + syllable).batchim, Grade.CERTAIN, Source.HANGUL)
    assert judge(token + syllable) == judge(f"{token} {syllable}") == expected


ENGLISH = st.one_of(
    TOKENS,
    st.tuples(TOKENS, st.sampled_from(["", " ", "-"]), st.integers(0, 999).map(str)).map("".join),
    st.tuples(SYLLABLES, st.just(" "), TOKENS).map("".join),
)


@no_deadline
@given(word=ENGLISH, wrappers=st.lists(WRAPPERS, max_size=4))
def test_wrapping_does_not_change_the_reading_of_english(word: str, wrappers: list[str]) -> None:
    alone = judge(word)
    wrapped = word
    for wrapper in wrappers:
        wrapped = wrapper.replace("{}", wrapped)
    assert judge(wrapped) == alone


ENTITIES = {
    **{"&quot;": '"', "&#39;": "'", "&#x27;": "'", "&ldquo;": "“", "&#8221;": "”"},
    **{"&nbsp;": "\u00a0", "&#160;": "\u00a0", "&hellip;": "…", "&#127822;": "🍎"},
}
PIECES = st.sampled_from(
    (
        *("책", "Google", "3", "27", "km", "[도서]", "(책)", "<b>", "</b>", " ", "2024.", "12."),
        *("MP", "^", "/", ":", "~", "-", "$", "<Big Fish>", "<a@b.com>"),
    )
)


@no_deadline
@given(pieces=st.lists(st.one_of(PIECES, st.sampled_from(list(ENTITIES))), max_size=6))
def test_silent_entity_is_read_like_its_character(pieces: list[str]) -> None:
    written = "".join(ENTITIES.get(piece, piece) for piece in pieces)
    assert judge("".join(pieces)) == judge(written)


@no_deadline
@given(word=ENGLISH, josa=JOSA)
def test_estimates_are_never_attached_when_turned_off(word: str, josa: str) -> None:
    ko = INSTANCES["no_estimate"]
    if judge(word).grade is not Grade.CERTAIN:
        assert ko.attach(word, josa) == word + ko.pick("", josa)
    # 콜백이 있으면 추정한 말도 콜백에 묻는다
    asked = INSTANCES["no_estimate_resolver"].judge(word)
    assert asked.grade is Grade.CERTAIN
    assert asked.source in (Source.RESOLVER, Source.DICTIONARY, Source.HANGUL, Source.NUMBER)


# ── 문장 포맷 ───────────────────────────────────────────────────────────────

NUMBERS = st.one_of(st.integers(), st.floats(), st.decimals(), st.fractions())


@everywhere
@no_deadline
@given(word=st.one_of(WORDS, NUMBERS), josa=st.one_of(JOSA, st.sampled_from(INVARIANT_FORMS)))
@example(word="나", josa="이/가")
@example(word="", josa="은/는")
def test_format_gives_the_same_result_as_attach(
    ko: Eunneun, word: str | int | float | Decimal | Fraction, josa: str
) -> None:
    attached = ko.attach(word, josa)
    assert ko.format("{:" + josa + "}", word) == attached
    assert ko.format("{word:" + josa + "}!", word=word) == attached + "!"
    if isinstance(word, str):
        assert ko.format("{}{~:" + josa + "}", word) == word + ko.pick(word, josa)


@everywhere
@no_deadline
@given(values=st.lists(WORDS, min_size=1, max_size=4), josa=JOSA)
@example(values=["\u110c\u1165"], josa="이/가")
def test_josa_follows_the_text_assembled_so_far(ko: Eunneun, values: list[str], josa: str) -> None:
    text = "".join(values)
    template = "{}" * len(values)
    assert ko.format(template + "{~:" + josa + "}", *values) == text + ko.pick(text, josa)
    # 대명사 불규칙은 조합형(NFD)으로 적은 값에도 적용한다
    if normalize("NFC", values[-1]) not in IRREGULAR or josa != "이/가":
        template = "{}" * (len(values) - 1) + "{:" + josa + "}"
        assert ko.format(template, *values) == text + ko.pick(text, josa)


@no_deadline
@given(value=st.text(st.sampled_from("{}~:0은는/()이가[]! a"), max_size=10), text=WORDS)
def test_text_and_values_are_kept(value: str, text: str) -> None:
    ko = INSTANCES["default"]
    literal = text.replace("{", "{{").replace("}", "}}")
    assert ko.format(literal + "{}" + literal, value) == text + value + text
    assert ko.format(literal + "{}{~:에서}" + literal, value) == f"{text}{value}에서{text}"


# 조사가 없는 포맷 문자열. 올바른 것과 잘못된 것이 섞여 나온다
FIELDS = st.builds(
    "".join,
    st.tuples(
        st.sampled_from(["{", "{", "{", "{{", ""]),
        st.sampled_from(["", "", "0", "1", "9", "x", "missing", " "]),
        st.sampled_from(["", "", "", ".real", ".missing", "[0]", "[k]", "[", ".", "[]"]),
        st.sampled_from(["", "", "", "!r", "!s", "!a", "!z", "!"]),
        st.sampled_from(
            [
                "",
                ":",
                ":>5",
                ":,",
                ":,.2f",
                ":가>3",
                ":x",
                ":{}",
                ":>{0}",
                ":{x:{0}}",
                ":,은",
                ": 은",
            ]
        ),
        st.sampled_from(["}", "}", "}", "}}", ""]),
    ),
)
TEMPLATES = st.lists(st.one_of(FIELDS, FIELDS, st.sampled_from(["책", " ", "은"])), max_size=4)
SPEC_ERROR = "포맷 스펙으로 값을 포맷할 수 없다: "
VALUES = st.sampled_from([0, 3, 12345, 2.5, "책", "가나", True, None, ["a"], {"k": "v"}, "}", ">4"])


@settings(deadline=None, max_examples=500)
@given(pieces=TEMPLATES, args=st.lists(VALUES, max_size=3), x=VALUES)
@example(pieces=["{.real}", "{[0]}"], args=[3, "책"], x=None)
@example(pieces=["{0:가>3", "책", "{0}", "}"], args=[3], x=None)
@example(pieces=["{0:,은}"], args=["책"], x=None)
def test_template_without_josa_behaves_like_str_format(
    pieces: list[str], args: list[object], x: object
) -> None:
    template = "".join(pieces)

    def outcome(function: Callable[..., str]) -> str | tuple[type[Exception], str]:
        try:
            return function(template, *args, x=x)
        except Exception as error:
            return type(error), str(error)

    ours, standard = outcome(INSTANCES["default"].format), outcome(str.format)
    if isinstance(ours, tuple) and ours[0] is TemplateError:
        # 한글이 든 스펙으로 포맷하지 못했을 때만 다르다. 원래 오류의 메시지는 그대로 들어 있다
        assert isinstance(standard, tuple) and standard[0] is ValueError
        field, _, rest = ours[1].removeprefix(SPEC_ERROR).partition(f" ({standard[1]}). ")
        assert rest
        spec = field.partition(":")[2]
        assert any("가" <= char <= "힣" for char in spec)
    else:
        assert ours == standard
