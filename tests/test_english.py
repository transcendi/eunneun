"""영어 단어, 약어, 영문 뒤 숫자(R4 ~ R6)와 예외 사전(E4, E5)."""

import unicodedata
from pathlib import Path

import pytest

from eunneun import Batchim, Eunneun, Grade, Judgment, Source, _lexicon_data, attach, judge
from eunneun import _lexicon as lexicon
from eunneun._english import _word_batchim  # pyright: ignore[reportPrivateUsage]
from eunneun._types import BATCHIMS

UNKNOWN = Judgment(Batchim.UNKNOWN, Grade.UNKNOWN, Source.UNREADABLE)


def batchim_of(reading: str) -> Batchim:
    """구현과 다른 방법(NFD 분해 결과)으로 구한 끝소리."""
    jamo = unicodedata.normalize("NFD", reading[-1])
    if len(jamo) == 2:
        return Batchim.NONE
    return Batchim.RIEUL if jamo[2] == "\u11af" else Batchim.OTHER


def estimated(reading: str, source: Source) -> Judgment:
    return Judgment(batchim_of(reading), Grade.ESTIMATED, source)


# ── 철자 규칙 ───────────────────────────────────────────────────────────────

# (규칙, 맞는 예, 틀리는 예). 틀리는 예는 규칙의 한계다. 그중 흔한 말은 예외 사전에 있다
RULES: list[tuple[str, dict[str, str], dict[str, str]]] = [
    (
        "l, le는 ㄹ",
        {"model": "모델", "tool": "툴", "file": "파일", "Google": "구글", "single": "싱글"},
        {"chile": "칠레", "finale": "피날레", "tamale": "타말레"},
    ),
    (
        "m, n, me, ne는 받침",
        {"team": "팀", "Python": "파이썬", "name": "네임", "online": "온라인", "column": "칼럼"},
        {"theme": "테마", "anime": "아니메", "acne": "애크니"},
    ),
    (
        "모음 + ng는 받침",
        {"string": "스트링", "Samsung": "삼성", "ping": "핑", "song": "송"},
        {},
    ),
    (
        "그 밖의 g는 받침 없음",
        {"blog": "블로그", "bug": "버그", "tag": "태그", "dialog": "다이얼로그"},
        {"big": "빅", "bag": "백", "jpeg": "제이펙"},
    ),
    (
        "b는 받침 없음, mb와 mbe는 받침",
        {"hub": "허브", "sub": "서브", "knob": "노브", "bomb": "봄", "thumb": "섬", "combe": "쿰"},
        {"web": "웹", "job": "잡", "club": "클럽", "scrub": "스크럽"},
    ),
    (
        "모음 하나 + p, t, k, c는 받침",
        {
            **{"tip": "팁", "step": "스텝", "app": "앱", "chat": "챗", "robot": "로봇"},
            **{"commit": "커밋", "market": "마켓", "click": "클릭", "Slack": "슬랙"},
            **{"music": "뮤직", "logic": "로직", "tok": "톡"},
        },
        {"bit": "비트", "kit": "키트", "ballet": "발레", "check": "체크", "chic": "시크"},
    ),
    (
        "자음 + p, t, k, c는 받침 없음",
        {"test": "테스트", "client": "클라이언트", "link": "링크", "task": "태스크"}
        | {"help": "헬프", "disc": "디스크", "script": "스크립트", "talk": "토크"},
        {"restaurant": "레스토랑", "croissant": "크루아상", "kakaotalk": "카카오톡"},
    ),
    (
        "모음 둘 + p, t, k, c는 받침 없음",
        {"week": "위크", "fruit": "프루트", "root": "루트", "loop": "루프", "boat": "보트"}
        | {"soak": "소크"},
        {"group": "그룹", "tweet": "트윗", "deep": "딥", "circuit": "서킷", "layout": "레이아웃"},
    ),
    (
        "ia, io + 닫는소리와 ook, foot은 받침",
        {"zodiac": "조디악", "patriot": "패트리엇", "book": "북", "look": "룩", "foot": "풋"}
        | {"barefoot": "베어풋"},
        {"spook": "스푸크"},
    ),
    (
        "e는 소리 나지 않고 받침 없음",
        {"code": "코드", "site": "사이트", "cake": "케이크", "pipe": "파이프", "page": "페이지"}
        | {"cache": "캐시", "love": "러브", "me": "미", "be": "비"},
        {"type": "타입", "europe": "유럽", "template": "템플릿", "chocolate": "초콜릿"},
    ),
    (
        "모음 + tte는 받침",
        {"cigarette": "시가렛", "roulette": "룰렛", "silhouette": "실루엣"},
        {"latte": "라테", "palette": "팔레트", "cassette": "카세트"},
    ),
    (
        "나머지는 받침 없음",
        {"class": "클래스", "box": "박스", "push": "푸시", "graph": "그래프", "card": "카드"}
        | {"server": "서버", "data": "데이터", "key": "키", "view": "뷰", "Java": "자바"},
        {"good": "굿", "ioniq": "아이오닉", "nasdaq": "나스닥"},
    ),
]
RULE_IDS = [rule for rule, _, _ in RULES]


@pytest.mark.parametrize(("rule", "right", "wrong"), RULES, ids=RULE_IDS)
def test_spelling_rule(rule: str, right: dict[str, str], wrong: dict[str, str]) -> None:
    for word, reading in right.items():
        assert judge(word) == estimated(reading, Source.ENGLISH), word
    for word, reading in wrong.items():
        # 규칙만으로는 틀린다
        assert BATCHIMS[_word_batchim(word.lower())] is not batchim_of(reading), word


def test_common_words_the_rules_get_wrong_are_in_the_lexicon() -> None:
    known = {word for word, _, _ in lexicon.read_entries()}
    for _, _, wrong in RULES:
        for word, reading in wrong.items():
            if word in known:
                expected = Judgment(batchim_of(reading), Grade.CERTAIN, Source.DICTIONARY)
                assert judge(word) == expected
            else:
                assert judge(word).grade is Grade.ESTIMATED


def test_examples_of_the_rules_do_not_overlap() -> None:
    words = [word for _, right, wrong in RULES for word in (*right, *wrong)]
    assert len(words) == len(set(words))


# ── 글자로 읽는 약어와 대문자로 쓴 단어 ─────────────────────────────────────


def test_letter_names() -> None:
    names = [
        *(
            "에이",
            "비",
            "시",
            "디",
            "이",
            "에프",
            "지",
            "에이치",
            "아이",
            "제이",
            "케이",
            "엘",
            "엠",
        ),
        *(
            "엔",
            "오",
            "피",
            "큐",
            "알",
            "에스",
            "티",
            "유",
            "브이",
            "더블유",
            "엑스",
            "와이",
            "제트",
        ),
    ]
    for letter, name in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", names, strict=True):
        assert judge(letter) == estimated(name, Source.ACRONYM), letter
        assert judge(letter.lower()).batchim is batchim_of(name), letter
        assert judge("X" + letter) == estimated(name, Source.ACRONYM), letter


@pytest.mark.parametrize(
    ("word", "reading"),
    [
        # 모음 글자가 없다
        ("HTML", "에이치티엠엘"),
        ("CSS", "시에스에스"),
        ("npm", "엔피엠"),
        ("css", "시에스에스"),
        ("js", "제이에스"),
        ("kr", "케이알"),
        ("JTBC", "제이티비시"),
        # 대문자 세 글자 이하
        ("API", "에이피아이"),
        ("URL", "유알엘"),
        ("AI", "에이아이"),
        ("IT", "아이티"),
        ("MIT", "엠아이티"),
        ("VIP", "브이아이피"),
        ("SEC", "에스이시"),
        ("UN", "유엔"),
        ("ATM", "에이티엠"),
        # 자음 + R
        ("PR", "피알"),
        ("OCR", "오시알"),
        ("GDPR", "지디피알"),
        ("ASMR", "에이에스엠알"),
    ],
)
def test_spelled_out(word: str, reading: str) -> None:
    assert judge(word) == estimated(reading, Source.ACRONYM)


@pytest.mark.parametrize(
    ("word", "reading"),
    [
        ("NAVER", "네이버"),
        ("USER", "유저"),
        ("ERROR", "에러"),
        ("STAR", "스타"),
        ("COLOR", "컬러"),
        ("HOME", "홈"),
        ("SALE", "세일"),
        ("APPLE", "애플"),
        ("NASA", "나사"),
        ("KAKAO", "카카오"),
        ("BEST", "베스트"),
        ("EVENT", "이벤트"),
        ("OPEN", "오픈"),
        ("SYSTEM", "시스템"),
        ("BASIC", "베이직"),
        ("JSON", "제이슨"),
    ],
)
def test_word_in_capitals(word: str, reading: str) -> None:
    assert judge(word) == estimated(reading, Source.ENGLISH)


@pytest.mark.parametrize(
    ("word", "reading"),
    [
        # 세 글자 이하의 대문자 토큰은 단어여도 글자로 읽는다. 흔한 것만 예외 사전에 있다
        ("CAP", "캡"),
        ("CAT", "캣"),
        # 모음 + R로 끝나는 세 글자는 단어일 수도 있다
        ("CAR", "카"),
        # 글자로 읽는 긴 약어가 모음 + 닫는소리로 끝나면 단어처럼 읽는다
        ("UNIT", "유엔아이티"),
    ],
)
def test_words_that_the_case_rule_gets_wrong(word: str, reading: str) -> None:
    judgment = judge(word)
    assert judgment.grade is Grade.ESTIMATED
    assert judgment.batchim is not batchim_of(reading)


@pytest.mark.parametrize(
    ("word", "reading", "source"),
    [
        # 끝의 대문자 묶음
        ("MySQL", "마이에스큐엘", Source.ACRONYM),
        ("NoSQL", "노에스큐엘", Source.ACRONYM),
        ("iOS", "아이오에스", Source.ACRONYM),
        ("macOS", "맥오에스", Source.ACRONYM),
        ("tvN", "티브이엔", Source.ACRONYM),
        ("SaaS", "사스", Source.ACRONYM),
        ("IoT", "아이오티", Source.ACRONYM),
        ("OpenAI", "오픈에이아이", Source.ACRONYM),
        # 마지막 대문자부터 끝까지
        ("iPhone", "아이폰", Source.ENGLISH),
        ("GitHub", "깃허브", Source.ENGLISH),
        ("YouTube", "유튜브", Source.ENGLISH),
        ("JavaScript", "자바스크립트", Source.ENGLISH),
        ("PayPal", "페이팔", Source.ENGLISH),
        ("MacBook", "맥북", Source.ENGLISH),
        ("eBay", "이베이", Source.ENGLISH),
        ("APIs", "에이피아이즈", Source.ENGLISH),
        # 첫 글자만 대문자면 토큰 전체가 한 조각이다
        ("Mac", "맥", Source.ENGLISH),
        ("Api", "에이피아이", Source.ENGLISH),
    ],
)
def test_mixed_case_is_read_by_its_last_piece(word: str, reading: str, source: Source) -> None:
    assert judge(word) == estimated(reading, source)


# ── 토큰의 경계와 건너뛰기 ──────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("word", "reading", "source"),
    [
        # 조사 바로 앞의 토큰이 결정한다(R9)
        ("삼성 Galaxy", "갤럭시", Source.ENGLISH),
        ("한글English", "잉글리시", Source.ENGLISH),
        ("카카오 T", "티", Source.ACRONYM),
        ("아이폰 15 Pro", "프로", Source.ENGLISH),
        ("東京Tower", "타워", Source.ENGLISH),
        ("São Paulo", "파울루", Source.ENGLISH),
        # 낱말 안의 문장부호 뒤가 토큰이다
        ("Node.js", "제이에스", Source.ACRONYM),
        ("index.html", "에이치티엠엘", Source.ACRONYM),
        ("example.com", "컴", Source.ENGLISH),
        ("user_name", "네임", Source.ENGLISH),
        ("my-app", "앱", Source.ENGLISH),
        ("Wi-Fi", "파이", Source.ENGLISH),
        ("A&B", "비", Source.ACRONYM),
        ("O'Neill", "닐", Source.ENGLISH),
        ("Levi’s", "에스", Source.ACRONYM),
        ("U.S.A.", "에이", Source.ACRONYM),
        # 숫자 뒤의 영문
        ("3D", "디", Source.ACRONYM),
        ("5G", "지", Source.ACRONYM),
        ("B2B", "비", Source.ACRONYM),
        ("i18n", "엔", Source.ACRONYM),
        ("3M", "엠", Source.ACRONYM),
        ("1080p", "피", Source.ACRONYM),
    ],
)
def test_last_token_decides(word: str, reading: str, source: Source) -> None:
    assert judge(word) == estimated(reading, source)


@pytest.mark.parametrize(
    "word",
    [
        # ASCII가 아닌 로마자나 결합 부호와 한 낱말이면 영어로 읽지 않는다(R11)
        *("Nguyễn", "Zürich", "Pokémon", "Poke\u0301mon", "café", "αbeta", "Ｃａｆé"),
        # 너무 길어서 시작을 알 수 없다
        "a" * 120,
    ],
    ids=ascii,
)
def test_tokens_that_are_not_english(word: str) -> None:
    assert judge(word) == UNKNOWN
    assert attach(word, "은/는") == word + "은(는)"


WRAPPERS = [
    *("'{}'", '"{}"', "‘{}’", "“{}”", "「{}」", "『{}』", "<{}>", "《{}》", "[{}]", "({})"),
    *("<b>{}</b>", '<span class="x">{}</span>', "**{}**", "__{}__", "`{}`"),
    *("[{}](https://a.example)", "{}🍎", "{} ", "{}\n", "{}\u200b", "{}.", "{}!", "{}…"),
    *("{}(자바)", "{} (언어)", "(주){}", "과일 [{}](https://a.example)", "{}™"),
]


@pytest.mark.parametrize("wrapper", WRAPPERS, ids=ascii)
def test_wrapping_does_not_change_the_reading(wrapper: str) -> None:
    for base in ("Java", "Slack", "Google", "API", "type", "MP3"):
        word = wrapper.replace("{}", base)
        assert judge(word) == judge(base), word
        assert attach(word, "으로/로") == word + attach(base, "으로/로").removeprefix(base)


@pytest.mark.parametrize(
    "word",
    ["영화 <Titanic>", "영화<Titanic>", "공지 [Java]", '공지 "[Java]"', "Java <b>", "{Java}"],
)
def test_ambiguous_forms_are_not_read(word: str) -> None:
    assert judge(word) == UNKNOWN


def test_title_in_angle_brackets_is_read_when_alone() -> None:
    assert judge("<Titanic>") == judge("'<Titanic>'") == judge("Titanic")


# ── 영문 뒤의 숫자 ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("word", "reading"),
    [
        # 한 자리는 영어로 읽는다
        ("MP3", "스리"),
        ("G7", "세븐"),
        ("T1", "원"),
        ("A4", "포"),
        ("CO2", "투"),
        ("PS5", "파이브"),
        ("K9", "나인"),
        ("V8", "에이트"),
        ("Wi-Fi 6", "식스"),
        ("Area 0", "제로"),
        # 공백, 점, 하이픈, 밑줄을 사이에 둔 꼴도 같다
        ("Level 3", "스리"),
        ("Level\u00a03", "스리"),
        ("No.1", "원"),
        ("No. 1", "원"),
        ("GPT-4", "포"),
        ("user_1", "원"),
        ("H2O 3", "스리"),
        # 두 자리 이상은 한국어로 읽는다
        ("x86", "팔십육"),
        ("S24", "이십사"),
        ("iPhone15", "십오"),
        ("iPhone 15", "십오"),
        ("ARM64", "육십사"),
        ("F-16", "십육"),
        ("COVID-19", "십구"),
        ("Windows 11", "십일"),
        ("Office 365", "삼백육십오"),
        ("Top 10", "십"),
        ("S&P 500", "오백"),
        ("삼성 Galaxy 24", "이십사"),
        ("AB-12-34", "사"),
        # 소수도 한국어로 읽는다
        ("Claude 3.5", "삼점오"),
        ("Web 2.0", "이점영"),
        ("PM2.5", "이점오"),
        # 끝 묶음이 한 자리인 버전 번호도 한국어로 읽는다
        ("v1.2.3", "삼"),
        ("Python 3.12.1", "일"),
        ("macOS 10.15.7", "칠"),
        # 풀어서 영문 뒤의 숫자가 되는 꼴
        ("ＭＰ３", "스리"),
        ("№1", "원"),
        ("MP\u200b3", "스리"),
        ("iPhone™ 15", "십오"),
        ("A①", "원"),
    ],
    ids=ascii,
)
def test_number_after_letters(word: str, reading: str) -> None:
    assert judge(word) == estimated(reading, Source.ALNUM)


@pytest.mark.parametrize(
    "word",
    [
        # 지수 표기
        *("1e3", "1E+3", "1e-07", "1.5e+20"),
        # ASCII가 아닌 글자 뒤의 숫자는 읽는 법을 알 수 없다
        "5² - 3",
        *("café 3", "cafe\u0301 3", "東京 3", "α3", "Ⅲ3", "²3", "Zürich 3"),
        "\u08703",  # Python 3.10의 유니코드 표에 없는 글자
        # 숫자의 꼴이 읽는 꼴이 아니다
        *("v1.2.10", "A-12-24", "AB 1/2", "Python 3.12.15", "v24.1.3"),
    ],
    ids=ascii,
)
def test_number_after_letters_that_is_not_read(word: str) -> None:
    assert judge(word) == UNKNOWN


@pytest.mark.parametrize(
    ("plain", "written"),
    [
        # 태그, 강조 기호, 따옴표, 보이지 않는 글자는 없는 것과 같다
        *(("MP3", word) for word in ("<b>MP</b>3", "MP<b>3</b>", "**MP**3", "MP**3**", "'MP'3")),
        *(("MP3", word) for word in ("“MP”3", "「MP」3", "`MP`3", "~~MP~~3", "||MP||3", "MP\x003")),
        *(("MP3", word) for word in ("<i><b>MP</b></i>3", "__MP__<b>3</b>", "MP<!-- x -->3")),
        ("MP3", '<a href="https://a.example/' + "a" * 200 + '1">MP</a>3'),
        ("MP3", 'MP<a href="https://a.example/' + "a" * 200 + '1">3</a>'),
        *(
            ("Level 3", word)
            for word in ("Level  3", "Level \t\n 3", "<b>Level</b> 3", "'Level' 3")
        ),
        *(("Level 3", word) for word in ("Level <b>3</b>", "**Level** 3", "Level\u3000\u00a03")),
        *(("MP3", word) for word in ("MP<B>3</B>", "<B>MP</B>3", "MP<SPAN>3</SPAN>", "MP<BR/>3")),
        ("F-16", "<b>F</b>-16"),
        ("No. 1", "<b>No</b>. 1"),
        ("1e3", "<b>1e</b>3"),
        ("café 3", "<b>café</b> 3"),
    ],
    ids=ascii,
)
def test_markup_between_letters_and_a_number_changes_nothing(plain: str, written: str) -> None:
    assert judge(written) == judge(plain)


@pytest.mark.parametrize("length", range(100, 131))
def test_the_length_of_a_tag_does_not_matter(length: int) -> None:
    # 끝 글자를 읽을 때 보는 글(120자)의 경계에 태그가 걸려도 앞의 글자를 놓치지 않는다
    for opening, closing in (('<a href="', '">'), ("<span style='", "'>")):
        tag = opening + "u" * (length - len(opening) - len(closing)) + closing
        assert len(tag) == length
        assert judge(f"MP{tag}3</a>") == judge(f"{tag}MP</a>3") == judge("MP3")
        assert judge(f"사과 {tag}3</a>") == judge("사과 3")
        for unread in (f"2024. 12. {tag}24.</a>", f"<b>10</b>:{tag}30</a>", f"1 / {tag}2</a>"):
            assert judge(unread) == UNKNOWN


@pytest.mark.parametrize(
    ("word", "reading"),
    [
        # 기호가 이름의 일부거나 이름과 번호를 잇는다. 영문 바로 뒤의 숫자와 같다
        *(
            ("Level - 3", "스리"),
            ("COVID \u2013 19", "십구"),
            ("HTTP/3", "스리"),
            ("C++ 3", "스리"),
        ),
        *(("C++17", "십칠"), ("Yahoo! 3", "스리"), ("Yahoo!3", "스리"), ("Disney+ 3", "스리")),
        # 어느 쪽으로도 읽을 수 있다. 한국어로 읽고 추정으로 둔다
        *(("A / 3", "삼"), ("x + 3", "삼"), ("x = 3", "삼"), ("Score: 3", "삼"), ("A & 3", "삼")),
        *(("² ~ 5", "오"), ("5² ~ 5", "오"), ("٣ ~ 5", "오")),
        *(("What? 3", "삼"), ("(Apple) 3", "삼"), ("Apple 🍎 3", "삼"), ("Apple -> 3", "삼")),
        *(("영화 <Titanic> 3", "삼"), ("<Big Fish> 3", "삼"), ("영화 <HER> 3", "삼")),
    ],
    ids=ascii,
)
def test_number_after_letters_and_a_mark_is_estimated(word: str, reading: str) -> None:
    assert judge(word) == estimated(reading, Source.ALNUM)


@pytest.mark.parametrize(
    "word", ["Apple, 3", "Apple,3", "Apple; 3", "Apple...3", "Apple… 3", "<b>Apple</b>, 3"]
)
def test_number_after_a_phrase_is_read_in_korean_for_sure(word: str) -> None:
    assert judge(word) == Judgment(Batchim.OTHER, Grade.CERTAIN, Source.NUMBER)


def test_number_after_hangul_is_read_in_korean_for_sure() -> None:
    assert judge("아이폰 15") == Judgment(Batchim.NONE, Grade.CERTAIN, Source.NUMBER)
    assert judge("갤럭시 3") == Judgment(Batchim.OTHER, Grade.CERTAIN, Source.NUMBER)
    assert judge("갤럭시 S3") == estimated("스리", Source.ALNUM)


def test_josa_after_english() -> None:
    assert attach("Google", "은/는") == "Google은"
    assert attach("Google", "으로/로") == "Google로"
    assert attach("Slack", "으로/로") == "Slack으로"
    assert attach("Java", "을/를") == "Java를"
    assert attach("MP3", "이에요/예요") == "MP3예요"
    assert attach("G7", "으로/로") == "G7으로"


# ── 추정 끄기 ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize("word", ["Google", "API", "MP3", "F-16", "NAVER", "iPhone", "삼성 Galaxy"])
def test_estimates_are_unknown_when_turned_off(word: str) -> None:
    ko = Eunneun(estimate=False)
    assert judge(word).grade is Grade.ESTIMATED
    assert ko.judge(word) == judge(word)
    assert ko.attach(word, "은/는") == word + "은(는)"
    assert ko.attach(word, "으로/로") == word + "(으)로"
    assert ko.attach(word, "에서") == word + "에서"


def test_lexicon_words_are_certain_even_when_estimates_are_off() -> None:
    ko = Eunneun(estimate=False)
    assert ko.attach("type", "은/는") == "type은"
    assert ko.attach("ballet", "을/를") == "ballet를"
    assert ko.attach("'GET'", "으로/로") == "'GET'으로"


# ── 예외 사전 ───────────────────────────────────────────────────────────────

ENTRIES = lexicon.read_entries()


def test_lexicon_has_entries_with_a_memo() -> None:
    assert len(ENTRIES) >= 25
    assert all(memo for _, _, memo in ENTRIES)


def test_lexicon_keys_are_unique_english_tokens() -> None:
    words = [word for word, _, _ in ENTRIES]
    assert len(words) == len(set(words))
    for word in words:
        assert word.isascii() and word.isalpha(), word


def test_lexicon_readings_are_hangul() -> None:
    for word, reading, _ in ENTRIES:
        assert reading and all("가" <= char <= "힣" for char in reading), word


@pytest.mark.parametrize(("word", "reading", "memo"), ENTRIES, ids=[word for word, _, _ in ENTRIES])
def test_lexicon_entry_is_needed(
    word: str, reading: str, memo: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    expected = Judgment(batchim_of(reading), Grade.CERTAIN, Source.DICTIONARY)
    assert judge(word) == expected
    # 사전 없이 읽으면 다른 끝소리가 나온다. 규칙이 맞히는 말은 사전에 두지 않는다
    empty: dict[str, object] = {}
    monkeypatch.setattr(lexicon, "_tables", (empty, empty))
    without = judge(word)
    assert without.grade is Grade.ESTIMATED
    assert without.batchim is not expected.batchim


def test_lowercase_key_matches_any_case() -> None:
    for word in ("type", "Type", "TYPE", "tYpE"):
        assert judge(word) == Judgment(Batchim.OTHER, Grade.CERTAIN, Source.DICTIONARY)


def test_key_with_capitals_matches_only_as_written() -> None:
    assert judge("GET") == Judgment(Batchim.OTHER, Grade.CERTAIN, Source.DICTIONARY)
    assert judge("get") == estimated("겟", Source.ENGLISH)
    assert judge("Get") == estimated("겟", Source.ENGLISH)
    assert judge("ZIP") == Judgment(Batchim.OTHER, Grade.CERTAIN, Source.DICTIONARY)
    assert judge("zip") == estimated("집", Source.ENGLISH)
    assert judge("NET") == Judgment(Batchim.OTHER, Grade.CERTAIN, Source.DICTIONARY)
    assert judge(".NET") == judge("ASP.NET") == judge("NET")
    # 글자로 읽는 대문자 꼴만 틀리고 나머지는 규칙이 맞힌다
    assert judge("AIR") == Judgment(Batchim.NONE, Grade.CERTAIN, Source.DICTIONARY)
    assert judge("air") == judge("Air") == estimated("에어", Source.ENGLISH)


def test_lexicon_matches_the_whole_token_only() -> None:
    # kit은 '키트'지만 toolkit은 '툴킷'이다. 토큰의 일부나 조각에는 맞추지 않는다
    assert judge("toolkit") == estimated("툴킷", Source.ENGLISH)
    assert judge("WebKit") == estimated("웹킷", Source.ENGLISH)
    assert judge("starter-kit").source is Source.DICTIONARY
    assert judge("subtype").source is Source.DICTIONARY
    assert judge("filetype").source is judge("MyType").source is Source.ENGLISH


@pytest.mark.parametrize(
    "word",
    [
        *("<b>tool</b>kit", "tool<b>kit</b>", "<b>tool</b><i>kit</i>", "<b><i>tool</i></b>kit"),
        *("**tool**kit", "tool**kit**", "*tool*kit", "***tool***kit"),
        *('<span class="hit">tool</span>kit!', "새 <b>tool</b>kit", "'**tool**kit'"),
        *("tool<wbr>kit", "**<b>tool</b>**kit"),
    ],
)
def test_lexicon_is_not_used_for_the_rest_of_a_split_word(word: str) -> None:
    # 화면에 보이는 낱말은 toolkit(툴킷)이다. kit(키트)의 발음을 쓰면 확실 등급으로 틀린다
    assert judge(word) == judge("toolkit")
    assert judge(word).grade is Grade.ESTIMATED


@pytest.mark.parametrize(
    "word",
    [
        # 낱말이 나뉘지 않았다
        *("<b>kit</b>", "**kit**", "<b>tool</b> kit", "**tool** **kit**", "<b>툴</b>kit"),
        *("2**kit**", "tool<Big Fish>kit"),
        # 줄이나 칸이 나뉜다
        *("tool<br>kit", "tool<br/>kit", "<td>tool</td><td>kit</td>", "tool<!-- x -->kit"),
        # 짝이 없는 기호와 낱말을 잇는 밑줄은 강조가 아니다
        *("tool*kit", "tool~kit", "tool_kit", "_tool_kit", "tool->kit"),
        *("tool-kit", "Tool Kit"),
        # 지운 글은 뒤의 낱말과 이어지지 않는다
        *("<del>tool</del>kit", "<del>tool</del><ins>kit</ins>", "<s>tool</s>kit", "~~tool~~kit"),
        *("<strike>tool</strike>kit", "~tool~kit", "<del><b>tool</b></del>kit"),
    ],
)
def test_lexicon_is_used_when_the_word_is_not_split(word: str) -> None:
    assert judge(word) == judge("kit")
    assert judge(word).grade is Grade.CERTAIN


@pytest.mark.parametrize(
    ("word", "reading"),
    [
        # 대소문자가 섞인 이름. 소문자 키가 토큰 전체에 맞는다
        *(("GitLab", "깃랩"), ("AirPods", "에어팟"), ("DataType", "데이터타입")),
        # 상표
        *(("LOTTE", "롯데"), ("Upbit", "업비트"), ("Hadoop", "하둡"), ("Montblanc", "몽블랑")),
        *(("Miele", "밀레"), ("Le Creuset", "르크루제"), ("Yves Saint Laurent", "이브 생로랑")),
        # 개발·업무 용어
        *(("healthcheck", "헬스체크"), ("Gigabit", "기가비트"), ("cgroup", "시그룹")),
        # 외래어와 지명
        *(("mascot", "마스코트"), ("Sauvignon Blanc", "소비뇽 블랑"), ("penne", "펜네")),
        *(("Brussels", "브뤼셀"), ("Phnom Penh", "프놈펜"), ("Beirut", "베이루트")),
        # 단어로 읽는 약어와 대문자 단어
        *(("LiDAR", "라이다"), ("FinFET", "핀펫"), ("JASDAQ", "자스닥")),
        *(("MacBook AIR", "맥북 에어"), ("WANNA ONE", "워너원"), ("NOR", "노어")),
        # out과 그 합성어
        *(("OUT", "아웃"), ("out", "아웃"), ("Out", "아웃"), ("opt-out", "옵트아웃")),
        *(("Fade Out", "페이드아웃"), ("callout", "콜아웃"), ("Rollout", "롤아웃")),
    ],
)
def test_lexicon_words_by_kind(word: str, reading: str) -> None:
    assert judge(word) == Judgment(batchim_of(reading), Grade.CERTAIN, Source.DICTIONARY)


def test_words_read_in_more_than_one_way_are_not_in_the_lexicon() -> None:
    # 갓/지오디, 긱/기그, 컷/커트, 갭/지에이피, 팝/피오피, 맵/엠에이피,
    # 데이터독/데이터도그, 핏비트/핏빗, 바오밥/바오바브
    for word in ("god", "gig", "CUT", "GAP", "K-POP", "MAP", "Datadog", "Fitbit", "baobab"):
        assert judge(word).grade is Grade.ESTIMATED, word


def test_same_word_can_differ_by_case(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "# 설명\n\nIT 아이티 글자\nit 잇 낱말\nPolish 폴리시\n"
    monkeypatch.setattr(_lexicon_data, "TEXT", text)
    monkeypatch.setattr(lexicon, "_tables", None)
    assert lexicon.read_entries() == [
        ("IT", "아이티", "글자"),
        ("it", "잇", "낱말"),
        ("Polish", "폴리시", ""),
    ]
    assert judge("IT") == Judgment(Batchim.NONE, Grade.CERTAIN, Source.DICTIONARY)
    assert judge("it") == judge("It") == Judgment(Batchim.OTHER, Grade.CERTAIN, Source.DICTIONARY)
    assert judge("Polish").source is Source.DICTIONARY
    assert judge("polish").source is Source.ENGLISH


def test_readings_of_the_instance_come_before_the_lexicon() -> None:
    ko = Eunneun(readings={"type": "타이프", "google": "구그"})
    assert ko.judge("type") == Judgment(Batchim.NONE, Grade.CERTAIN, Source.READINGS)
    assert judge("type").source is Source.DICTIONARY
    assert ko.judge("Google").batchim is Batchim.NONE
    assert judge("type").batchim is Batchim.OTHER


def test_reading_given_to_the_call_comes_first() -> None:
    assert judge("type", reading="타이프") == Judgment(Batchim.NONE, Grade.CERTAIN, Source.GIVEN)


def test_lexicon_text_is_the_lines_as_written() -> None:
    # 이스케이프나 따옴표가 없어 소스에 적힌 줄이 그대로 문자열이 된다. 설명 줄로 시작한다
    source = Path(_lexicon_data.__file__).read_bytes()
    assert b"\r" not in source and b"\\" not in source.replace(b'"""\\\n', b"", 1)
    text = _lexicon_data.TEXT
    assert text.startswith("#") and text.endswith("\n")
    assert text in source.decode("utf-8")
