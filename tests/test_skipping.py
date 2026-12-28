"""건너뛰기와 감싼 덩어리(R7 ~ R9, R12)."""

import sys
import unicodedata

import pytest

from eunneun import Batchim, Grade, Judgment, Source, attach, judge
from eunneun._skipping import MAX_ENTITY, is_silent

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
    # HTML 엔티티로 적은 따옴표, 공백, 문장부호
    *("&quot;{}&quot;", "&#39;{}&#39;", "&#x27;{}&#X27;", "&#34;{}&#34;", "&apos;{}&apos;"),
    *("&ldquo;{}&rdquo;", "&#8216;{}&#8217;", "{}&nbsp;", "{}&#160;", "{}&nbsp;&nbsp;"),
    *("<b>{}</b>&nbsp;", "{}&nbsp;(kg)", "{}(kg)&nbsp;", "{}&copy;", "{}&#127822;", "{}&hellip;"),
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
        # 낱말이 여럿이거나 기호가 들어도 같다. 첫 낱말이 HTML 요소의 이름과 같아도 제목일 수 있다
        *("책 <Big Fish>", "책 <The Old Man>", "책 <A Star Is Born>", "책 <Time Machine>"),
        *("책 <Source Code>", "책 <Link>", "책 <Video Controls>", "책 <wide open>", "책 <b loop>"),
        *("책 <Spider-Man>", "책 <AC/DC>", "책 <Ocean's 11>", "책 <Rock 'n' Roll>", "책 <Up!>"),
        *("책 <E=mc2>", "책 <The E=mc2>", "책 <You = Me>", "책 <A = B>"),
        *("책<Big\nFish>", "책 <Big Fish> (2003)", "책 <Meet @ Home>", "책 <a:b>"),
    ],
    ids=ascii,
)
def test_opening_tag_after_a_word_is_ambiguous(word: str) -> None:
    assert judge(word) == UNKNOWN


@pytest.mark.parametrize(
    "word",
    [
        # 닫는 태그가 뒤에 있거나 속성이 있으면 태그다
        *("책<i></i>", '책 <i class="icon"></i>', "책<b> </b>", '책<span class="x">', "<b>책</b>"),
        *("<p><b>책</b></p>", "<b>(책)</b>", "책<br>", "책<BR>", "책<hr/>", "책</b>", "<b></b>책"),
        *("책 <a href=/x>", "책<a href='x y'>", '책<a href = "x">', "책<td width=10 height=20>"),
        *("책<A HREF='x'>", '책<my-tag data-x="1">', "책<br />", "책<br clear=all>", "책<x-y />"),
        *("책 <input disabled>", "책 <video controls loop>", '책 <input disabled value="x">'),
        *('책<a\nhref="x">', "책<option selected>", "책 <big a></big>", "책<line x1=0 y1=0>"),
    ],
    ids=ascii,
)
def test_html_tags_are_skipped(word: str) -> None:
    assert judge(word) == hangul(Batchim.OTHER)


@pytest.mark.parametrize(
    "word",
    [
        *("책 <a@b.example>", "책<a@b.example>", '"책" <a@b.example>', "책 <a@b.example>."),
        *("책 <https://a.example>", "책 <https://a.example/x_(y)?q=1>", "책 <mailto:a@b.example>"),
        # 숫자로 시작하거나 한글이 든 주소도 같다
        *("책 <1234@b.example>", "책 <https://a.example/사과>", "책 <홍길동@b.example>"),
        *("책 <https://a.example?q=사과>", "책 <https://a.example#사과>"),
        *("책 <http://localhost:80/>", "책 <MAILTO:a@b.example?subject=x>"),
        *("책(도서) <a@b.example>", "(책) <a@b.example>", "책 <a@b.example> <c@d.example>"),
    ],
)
def test_address_in_angle_brackets_is_skipped(word: str) -> None:
    # 주소는 제목일 수 없다. 메일의 `이름 <주소>`와 마크다운의 자동 링크다
    assert judge(word) == hangul(Batchim.OTHER)


def test_address_in_angle_brackets_is_read_when_nothing_is_before_it() -> None:
    for address in ("a@b.com", "https://b.com", "mailto:a@b.com", "https://b.com/"):
        assert judge(f"<{address}>") == judge(address)
        assert judge(address).grade is Grade.ESTIMATED


@pytest.mark.parametrize(
    ("word", "batchim"),
    [
        # Slack의 링크(`<주소|글>`)는 글만 보인다
        ("사과 <https://a.example|책>", Batchim.OTHER),
        ("책 <https://a.example|사과>", Batchim.NONE),
        ("책 <https://a.example/x|물>", Batchim.RIEUL),
        ("책 <mailto:a@b.example|사과>", Batchim.NONE),
        ("책 <a@b.example|사과>", Batchim.NONE),
        ("안녕 <@U123|사과>", Batchim.NONE),
        # 한글로 끝나는 `@` 제목. `@` 뒤가 도메인이 아니다
        ("이벤트 <커피@홈>", Batchim.OTHER),
        ("공연 <책@서버>", Batchim.NONE),
        ("책 <a@사과>", Batchim.NONE),
        ("책 <a@b.사과>", Batchim.NONE),
        ("책 <mailto:사과>", Batchim.NONE),
        # URL이 아니다
        ("책 <C://사과>", Batchim.NONE),
        ("책 <://사과>", Batchim.NONE),
        ("책 <문서://a.example/사과>", Batchim.NONE),
        ("책 <https://a.example 사과>", Batchim.NONE),
        ("책 <a@b.example 사과>", Batchim.NONE),
        ("책 <http:사과>", Batchim.NONE),
        ("책 <3://a.example/사과>", Batchim.NONE),
        ("책 <물@b.example/사과>", Batchim.NONE),
        ("책 <mailto:a@b.example?subject=사과>", Batchim.NONE),
    ],
)
def test_korean_text_in_angle_brackets_is_read(word: str, batchim: Batchim) -> None:
    assert judge(word) == hangul(batchim)


@pytest.mark.parametrize(
    "inside",
    [
        *("Meet@Home", "root@localhost", "M@STER", "a@b.", "a@b.example|Kim", "mailto:Kim"),
        *("https://a.example|book", "https://a.example|Big Fish"),
    ],
)
def test_english_in_angle_brackets_that_is_not_an_address_is_ambiguous(inside: str) -> None:
    assert judge(f"책 <{inside}>") == UNKNOWN


@pytest.mark.parametrize("word", ["안녕 <@U123>", "공지 [책] <a@b.example>", "<b>a@b.com>"])
def test_angle_brackets_that_are_not_skipped_as_an_address(word: str) -> None:
    # 부르는 말(`<@U123>`)은 소리 내어 읽는다. 띄어 쓴 대괄호는 주소가 뒤에 있어도 알 수 없다
    assert judge(word) != hangul(Batchim.OTHER)


@pytest.mark.parametrize("address", ["https://a.example", "mailto:a@b.example", "a@b.example/x"])
def test_link_in_angle_brackets_is_read_by_its_text(address: str) -> None:
    assert judge(f"영화 <[물]({address})>") == hangul(Batchim.RIEUL)


@pytest.mark.parametrize("title", ["Big Fish", "Time Machine", "Spider-Man", "Apollo 13", "AC/DC"])
def test_title_in_angle_brackets_is_read_when_nothing_is_before_it(title: str) -> None:
    assert judge(f"<{title}>") == judge(title)
    assert judge(title).grade is Grade.ESTIMATED


@pytest.mark.parametrize(
    "word",
    [
        # 소리 나는 글자이거나 무엇인지 모르는 엔티티
        *("책&amp;", "책&eacute;", "책&alpha;", "책&#44032;", "책&#xAC00;", "책&#37;", "책&#49;"),
        *("책&times;", "책&#8243;", "책&#769;", "책&unknown;", "책&frac12;", "책&#128;", "책&#0;"),
        *("책&#x110000;", "책&#99999999999999999999;", "caf&eacute;", "책&amp;&nbsp;"),
        # 화살괄호와 여는 괄호는 짝을 찾지 않으므로 읽지 않는다
        *("&lt;책&gt;", "책&lt;", "책&#60;", "영화 &lt;Titanic&gt;", "책&#40;"),
        # 엔티티로 적은 공백 뒤의 대괄호도 앞의 말에 붙인 설명인지 알 수 없다
        *("공지&nbsp;[사과]", "공지&#160;[사과]", "공지 &quot;[사과]&quot;"),
        "공지&nbsp;&#39;[사과]&#39;",
        # 엔티티로 적은 인치와 피트 표시
        *("27&quot;", "6&#39;", "&nbsp;27&#34;", "5&rdquo;"),
        *("&nbsp;", "&quot;&quot;", "&nbsp; &nbsp;", "(&nbsp;)"),
    ],
)
def test_html_entities_that_are_not_read(word: str) -> None:
    assert judge(word) == UNKNOWN


@pytest.mark.parametrize(
    ("word", "same"),
    [
        # 엔티티가 아니면 세미콜론만 건너뛴다
        *(("AT&T;", "AT&T"), ("Q&A;", "Q&A"), ("R&D;", "R&D"), ("#39;", "#39"), ("Java;", "Java")),
        *(("A &B C;", "A &B C"), ("&#zz;", "zz"), ("&#;책;", "책"), ("&;책;", "책")),
        ("&" + "a" * 40 + ";", "a" * 40),
        # 숫자와 영어도 감싼 것과 같다
        *(("&quot;27&quot;", "27"), ("&#39;27&#39;", "27"), ("&ldquo;27&rdquo;", "27")),
        *(("5&nbsp;km", "5 km"), ("Level&nbsp;3", "Level 3"), ("&#39;$100&#39;", "'$100'")),
        *(("27&nbsp;", "27"), ("&quot;Google&quot;", "Google"), ("&#39;10kg&#39;", "10kg")),
        ("책.&quot;[사과]&quot;", "책"),
    ],
)
def test_html_entities_do_not_change_the_reading(word: str, same: str) -> None:
    assert judge(word) == judge(same)
    assert judge(word).batchim is not Batchim.UNKNOWN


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


@pytest.mark.parametrize(
    ("word", "same"),
    [
        # 영문 뒤의 숫자
        *(("MP&nbsp;3", "MP 3"), ("<b>MP</b>&nbsp;3", "MP 3"), ("&quot;MP3&quot;", "MP3")),
        *(("&quot;MP&quot;3", "MP3"), ("Score:&nbsp;3", "Score: 3"), ("Apple&hellip;3", "Apple…3")),
        # 숫자 뒤의 단위와 앞의 통화 기호
        *(("5&nbsp;&nbsp;km", "5 km"), ("10&nbsp;KG", "10 KG"), ("$&nbsp;100", "$ 100")),
        # 날짜, 분수, 시각, 지수, 버전 번호
        *(("2024.&nbsp;12.&nbsp;24.", "2024. 12. 24."), ("&#39;2024.12&#39;", "2024.12")),
        *(("1&nbsp;/&nbsp;2", "1 / 2"), ("10&nbsp;:&nbsp;31", "10 : 31"), ("12&ndash;24", "12–24")),
        *(("x^2&nbsp;", "x^2"), ("5<sup>2</sup>&nbsp;", "5²"), ("v1.2.3&nbsp;", "v1.2.3")),
        # 주소는 숫자 앞에 있어도 없는 것과 같다
        *(("책 <a@b.example>3", "책 3"), ("MP<a@b.example>3", "MP3")),
    ],
)
def test_entities_around_a_number_are_read_like_their_characters(word: str, same: str) -> None:
    assert judge(word) == judge(same)


def test_number_after_a_title_in_angle_brackets_is_estimated() -> None:
    # 제목에 이어서 영어로 읽을 수도 있다(<Big Fish>3)
    for word in ("책 <Big Fish>3", "영화 <Titanic> 3"):
        assert judge(word).grade is Grade.ESTIMATED


def test_entity_is_looked_for_up_to_the_longest_name() -> None:
    # 31자는 가장 긴 이름이다. 엔티티로 보면 모름이고, 넘으면 `;`만 건너뛰고 이름을 영어로 읽는다
    longest = "CounterClockwiseContourIntegral"
    assert len(longest) == MAX_ENTITY - 1 == 31
    assert judge(f"책&{longest};") == UNKNOWN
    assert judge(f"책&{'a' * (MAX_ENTITY - 1)};") == UNKNOWN
    assert judge(f"책&{'a' * MAX_ENTITY};") == judge("a" * MAX_ENTITY) != UNKNOWN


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


@pytest.mark.parametrize("code", [0x1FBCB, 0x1FBD0, 0x1FBEF, 0x1FBFA, 0x1FBFF], ids=hex)
def test_newer_pictographs_are_skipped_on_every_python(code: int) -> None:
    # 유니코드 16 ~ 17에서 정해진 옛 컴퓨터의 그림 기호와 아직 정해지지 않은 자리. Python 3.13까지의
    # 표에는 없다
    assert judge("책" + chr(code)) == hangul(Batchim.OTHER)
    assert judge(chr(code)) == UNKNOWN


def test_digits_among_the_pictographs_are_read() -> None:
    assert judge("책\U0001fbf3") == judge("책3")
