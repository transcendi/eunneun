"""건너뛰기와 감싼 덩어리(R7 ~ R9, R12)."""

import sys
import unicodedata

import pytest

from eunneun import Batchim, Grade, Judgment, Source, attach, judge
from eunneun._skipping import is_silent

BASES = {"사과": Batchim.NONE, "책": Batchim.OTHER, "물": Batchim.RIEUL}


def hangul(batchim: Batchim) -> Judgment:
    return Judgment(batchim, Grade.CERTAIN, Source.HANGUL)


UNKNOWN = Judgment(Batchim.UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)

# {}가 앞말이다
WRAPPERS = [
    # 따옴표와 괄호류
    *("'{}'", '"{}"', "‘{}’", "“{}”", "„{}“", "«{}»", "「{}」", "『{}』", "｢{}｣"),
    *("〈{}〉", "《{}》", "【{}】", "〔{}〕", "<{}>", "＜{}＞", "({})", "（{}）", "[{}]", "［{}］"),
    *("(({}))", "[({})]", "'({})'", "({}", "{})", "[{}", "{}]", "{}}", "{}>", "{}<", "{}("),
    # HTML 태그
    *("<b>{}</b>", "<em><b>{}</b></em>", '<span class="x">{}</span>', "<a href='/x?a=1'>{}</a>"),
    *('<a title="a > b">{}</a>', "<0>{}</0>", "{}<br>", "{}<br/>", "{}<!-- 메모 -->", "<b>{}"),
    # 마크다운
    *("*{}*", "**{}**", "***{}***", "_{}_", "__{}__", "`{}`", "```{}```", "~~{}~~", "||{}||"),
    *("[{}](https://a.example)", "[{}](https://a.example/a_(b))", "[**{}**](/x)", "## {}"),
    # 문장부호
    *("{}.", "{}!", "{}?", "{}…", "{}...", "{}?!", "{},", "{}:", "{};", "{}·", "{}~", "{}/", "{}-"),
    *("{}、", "{}。", "{}！", "{}：", "{} —", "{}〜", "{}～", "{}∼", "{}^^", "{} :)", "※ {}"),
    # 공백과 보이지 않는 글자
    *("{} ", " {} ", "{}\n", "{}\r\n", "{}\t", "{}\u00a0", "{}\u3000", "{}\u2009", "{}\x00"),
    *("{}\u200b", "{}\u200d", "{}\u2060", "{}\ufeff", "{}\u00ad", "{}\u034f", "{}\ufe0f"),
    *("\u202a{}\u202c", "\u2068{}\u2069", "\u200f{}\u200f"),
    # 이모지와 그림 기호
    *("{}🍎", "{} 🍎", "🍎{}🍎", "{}❤️", "{}👍🏽", "{}👨‍👩‍👧", "{}🇰🇷", "{}☎", "{}✔", "{}➡️", "{}◾"),
    *("{}★", "{}※", "{}→", "{}⇒", "{}▶", "{}●", "{}™", "{}®", "{}©", "{}℠", "{}\u2800"),
]


@pytest.mark.parametrize("wrapper", WRAPPERS, ids=ascii)
def test_wrapping_does_not_change_the_josa(wrapper: str) -> None:
    for base, batchim in BASES.items():
        word = wrapper.replace("{}", base, 1)
        assert judge(word) == hangul(batchim), word
        # 출력에는 원문을 그대로 쓴다
        josa = "으로" if batchim is Batchim.OTHER else "로"
        assert attach(word, "으로/로") == word + josa


@pytest.mark.parametrize(
    ("word", "batchim"),
    [
        # 뒤에 붙은 괄호는 읽지 않는다
        ("사과(책)", Batchim.NONE),
        ("책(사과)", Batchim.OTHER),
        ("책 (사과)", Batchim.OTHER),
        ("책（사과）", Batchim.OTHER),
        ("책[사과]", Batchim.OTHER),
        ("책［사과］", Batchim.OTHER),
        ("책(apple)(사과)", Batchim.OTHER),
        ("책(사과)[사과] (사과)!", Batchim.OTHER),
        ("책[사과](물)", Batchim.OTHER),
        ("책[사과](예: 물)", Batchim.OTHER),
        ("책[1](2)", Batchim.OTHER),
        ("책 []", Batchim.OTHER),
        ("책 [🍎]", Batchim.OTHER),
        ("책(사과(물))", Batchim.OTHER),
        ("책(사과[물)", Batchim.OTHER),
        ("책(사과]물)", Batchim.OTHER),
        ("책(3)", Batchim.OTHER),
        ("책(kg)", Batchim.OTHER),
        ("책(㎡)", Batchim.OTHER),
        ("책(:)", Batchim.OTHER),
        ("책()", Batchim.OTHER),
        # 앞에 붙은 괄호
        ("(주)삼성", Batchim.OTHER),
        ("(주)카카오", Batchim.NONE),
        ("(사과)책", Batchim.OTHER),
        ("삼성(주)", Batchim.OTHER),
        ("㈜카카오", Batchim.NONE),
        ("삼성㈜", Batchim.OTHER),
        ("삼성 ㈜!", Batchim.OTHER),
        # 남는 것이 없으면 가장 앞쪽 덩어리의 안을 읽는다
        ("(책)(사과)", Batchim.OTHER),
        ("[책](사과)", Batchim.OTHER),
        ("'(책)' (사과)", Batchim.OTHER),
        ("((책)(사과))", Batchim.OTHER),
        ("(책(사과))", Batchim.OTHER),
        ("<Java 책>", Batchim.OTHER),
        ("(주)", Batchim.NONE),
        ("㈜", Batchim.NONE),
        ("('㈜')", Batchim.NONE),
        # 짝이 없는 괄호는 낱글자로 건너뛴다
        ("1) 책", Batchim.OTHER),
        ("책)", Batchim.OTHER),
        ("책))]", Batchim.OTHER),
        ("(사과] 책)", Batchim.OTHER),
        # 낫표와 겹화살괄호는 덩어리가 아니다. 안의 말이 조사 바로 앞의 말이다
        ("영화 《책》", Batchim.OTHER),
        ("영화 「책」", Batchim.OTHER),
        ("영화 <책>", Batchim.OTHER),
        ("영화 <Java 책>", Batchim.OTHER),
        ("1 < 2 책>", Batchim.OTHER),
        ("<b>사과</b> 책>", Batchim.OTHER),
        ("사과 -> 책", Batchim.OTHER),
        # 태그의 안은 읽지 않는다
        ("책<br>", Batchim.OTHER),
        ('책<img alt="사과">', Batchim.OTHER),
        ('책<img alt="사과 > 배">', Batchim.OTHER),
        ("책<!-- 사과 -->", Batchim.OTHER),
    ],
)
def test_groups(word: str, batchim: Batchim) -> None:
    assert judge(word) == hangul(batchim)


@pytest.mark.parametrize(
    ("word", "batchim"),
    [
        # 화면에 보이는 글은 대괄호 안이다
        ("사과 [책](https://a.example)", Batchim.OTHER),
        ("사과[책](https://a.example/a_(b))", Batchim.OTHER),
        ("사과 [책](/x) (물)!", Batchim.OTHER),
        ("사과 [책](#물)", Batchim.OTHER),
        ("사과 [책](page.html)", Batchim.OTHER),
        ('사과 [책](/x "물")', Batchim.OTHER),
        ("사과 [**책**(도서)](/x)", Batchim.OTHER),
        ("사과 [(주)책](/x)", Batchim.OTHER),
        ("[사과](/x) [책](/y)", Batchim.OTHER),
        # 이미지와 글이 없는 링크는 읽을 것이 없으므로 건너뛴다
        ("책 ![사과](a.png)", Batchim.OTHER),
        ("책 [](/x)", Batchim.OTHER),
        ("책 [🍎](/x)", Batchim.OTHER),
    ],
)
def test_markdown_link_is_read_by_its_text(word: str, batchim: Batchim) -> None:
    assert judge(word) == hangul(batchim)


@pytest.mark.parametrize(
    "word",
    [
        *(
            "공지 [사과]",
            "책 [도서]",
            "책 [1]",
            "책 ［도서］",
            "책\n[도서]",
            "책\u00a0[도서]",
            "2024 [책]",
        ),
        *("책 [도서].", "책 [도서](구매)", "책 [도서] (구매)", "책 (도서) [구매]", "[공지] [사과]"),
        *("㈜ [사과]", "[공지 [사과]]", "책 [사과][1]"),
        # 공백과 대괄호 사이에 따옴표나 강조 기호가 끼어도 같다
        *('공지 "[사과]"', "책 '[도서]'", "공지 “[사과]”", "공지 **[사과]**", "공지 <[사과]>"),
    ],
    ids=ascii,
)
def test_square_brackets_after_a_space_are_ambiguous(word: str) -> None:
    # 앞의 말에 붙인 설명인지 따로 읽는 말인지 알 수 없다
    assert judge(word) == UNKNOWN


@pytest.mark.parametrize(
    "word",
    [
        *("[책]", " [책]", "- [책]", ":) [책]", "\n[책]!", "책[사과]"),
        *('"[책]"', '책"[사과]"', "책.[사과]"),
    ],
)
def test_square_brackets_that_are_not_ambiguous(word: str) -> None:
    assert judge(word) == hangul(Batchim.OTHER)


@pytest.mark.parametrize(
    "word",
    [
        # 닫는 태그가 없는 여는 태그 꼴은 홑화살괄호로 감싼 제목일 수 있다
        *("영화 <Titanic>", "영화<Titanic>", "책 <b>", "책<span>", "영화 <Titanic> (1997)"),
        *("영화 '<Titanic>'", "(책) <Titanic>", "책 <b><i>"),
    ],
)
def test_opening_tag_after_a_word_is_ambiguous(word: str) -> None:
    assert judge(word) == UNKNOWN


@pytest.mark.parametrize(
    "word",
    [
        # 닫는 태그가 뒤에 있거나 속성이 있으면 태그다
        *("책<i></i>", '책 <i class="icon"></i>', "책<b> </b>", '책<span class="x">', "<b>책</b>"),
        *("<p><b>책</b></p>", "<b>(책)</b>", "책<br>", "책<BR>", "책<hr/>", "책</b>", "<b></b>책"),
    ],
)
def test_html_tags_are_skipped(word: str) -> None:
    assert judge(word) == hangul(Batchim.OTHER)


@pytest.mark.parametrize(
    "word",
    [
        *("", " ", "\n", "\u200b", "🍎", "🍎🍎", "...", "???", "-", "—", "''", '"', "**", "``"),
        *(
            "()",
            "( )",
            "(())",
            "()()",
            "[]()",
            "(!)",
            "[...]",
            "<>",
            "( 🍎 )",
            ")",
            "(",
            ")(",
            "][",
        ),
        # 읽는 기호만 있는 것
        *("%", "#", "+", "&", "$", "₩", "@", "=", "°", "%%", "(%)", "'$'", "- + -", "％"),
        # 치환되지 않은 플레이스홀더
        *("{name}", "{{x}}", "${x}", "{}", "{0}", "{사과}", "안녕 {name}", "사과{x}", "[{name}]"),
        *("{name}!", "'{name}'", "({name}) ", "{name:>10}", "{a[0]}", "{a(b)}", "｛x｝"),
    ],
    ids=ascii,
)
def test_nothing_to_read(word: str) -> None:
    assert judge(word) == UNKNOWN
    assert attach(word, "은/는") == word + "은(는)"


@pytest.mark.parametrize(
    "word",
    [
        # 조사 바로 앞의 글자가 결정한다. 읽지 못하는 글자를 지우고 앞의 한글을 읽지 않는다
        *("사과 大韓", "사과 α", "사과é", "사과 café", "사과 Zürich"),
        # 소리 내어 읽지만 읽는 법을 정하지 않은 기호
        *("사과@", "사과=", "사과×", "사과∞", "사과≠", "사과′", "사과♭", "사과₹", "==사과=="),
        # 개인용 영역, 대체 문자, 짝이 깨진 서로게이트는 무엇인지 알 수 없다
        *("사과\ue000", "사과\ufffd", "사과\ufffc", "사과\ud800", "사과\u0378"),
        # 결합 부호는 앞 글자의 일부다
        *("사과\u0301", "1\ufe0f\u20e3"),
        # 보이지 않지만 글자인 것
        *("사과\u3164", "사과\u115f"),
    ],
    ids=ascii,
)
def test_letters_that_are_not_skipped(word: str) -> None:
    assert judge(word) == UNKNOWN


def test_every_character_is_classified_by_its_category() -> None:
    # 글자와 숫자는 건너뛰지 않고, 공백과 문장부호는 읽는 기호로 정한 것만 빼고 건너뛴다
    kept: set[str] = set()
    for code in range(sys.maxunicode + 1):
        char = chr(code)
        kind = unicodedata.category(char)
        silent = is_silent(char)
        if kind[0] in "LN" or kind in ("Sc", "Cs", "Co"):
            assert not silent, hex(code)
        elif (kind[0] in "ZP" or kind in ("Cc", "Cf", "Sk")) and not silent:
            kept.add(unicodedata.normalize("NFKC", char)[0])
    assert kept == set("#%&@)]}‰‱′")


def test_newer_emoji_is_skipped_on_every_python() -> None:
    # 유니코드 14 ~ 17의 이모지. Python 3.10의 표에는 없다
    for emoji in "\U0001fae0\U0001fae8\U0001fae9\U0001face":
        assert judge("책" + emoji) == hangul(Batchim.OTHER)
