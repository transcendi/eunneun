#!/usr/bin/env python3
"""공통 테스트 세트 2판(cases.json)을 만든다.

    python3 build_cases.py [--cache 용례캐시.json] [--out 출력.json]

용례(kn_term, kn_person, kn_place)의 낱말과 발음은 저장소에 두지 않는다. 용례 캐시가 있는지에 따라 구성이 다르다.
- 캐시가 없으면 용례를 뺀 716개 구성을 만들어 이 파일 옆의 cases.json에 쓴다. 커밋하는 파일이다.
- 캐시가 있으면 kornorms_ids.json의 항목을 더한 1,136개 구성을 만들어 .local/ 아래에 쓴다. 커밋하지 않는다.
캐시의 기본 위치는 저장소의 .local/kornorms/items.json이고, 형식은 {"items": {"term" | "person" | "place": [{id, word, reading, alt}]}}다.

1판(../v1/cases.json)에서 드러난 약점을 반영한다.
- 영어 단어: 한 사람이 고른 149개 외에, 국립국어원 외래어 표기 용례에서 무작위로 뽑은 420개를 따로 둔다.
- 괄호·따옴표·마크업: 손으로 고른 목록 대신 "앞말 5개 x 감싸는 방식 24개"의 조합으로 만든다. 감싸도 조사가 그대로인지(불변성)를 본다.
- 괄호 병기: 괄호 안팎의 끝소리가 엇갈리는 것만 모은다.
- 대문자로 쓴 단어, 글자 낭독 약어 중 "모음+자음"으로 끝나는 것, 조 단위 숫자, 한글과 영문·숫자가 섞인 앞말을 더한다.
- 문장 단위 항목(sentence)을 더한다. 템플릿·문장 API가 있는 라이브러리만 대상이다.

행 형식: [분류, 입력, 기대 발음, 허용되는 다른 발음 또는 null, 메모, 메타]
"""
import argparse
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
LOCAL = os.path.join(HERE, "..", "..", ".local", "kornorms")
KINDS = (("term", "kn_term"), ("person", "kn_person"), ("place", "kn_place"))

parser = argparse.ArgumentParser()
parser.add_argument("--cache", help="용례 캐시 파일. 주면 반드시 있어야 한다")
parser.add_argument("--out", help="출력 파일")
args = parser.parse_args()
cache = args.cache
if cache is None and os.path.exists(os.path.join(LOCAL, "items.json")):
    cache = os.path.join(LOCAL, "items.json")

with open(os.path.join(HERE, "..", "v1", "cases.json"), encoding="utf-8") as f:
    V1 = json.load(f)

# 유형별 용례 항목. 캐시가 더 큰 모음이어도 kornorms_ids.json의 항목을 그 순서대로 쓴다.
KN = {cat: [] for _, cat in KINDS}
if cache is not None:
    with open(os.path.join(HERE, "kornorms_ids.json"), encoding="utf-8") as f:
        ids = json.load(f)
    with open(cache, encoding="utf-8") as f:
        cached = json.load(f)["items"]
    for kind, cat in KINDS:
        by_id = {it["id"]: it for it in cached[kind]}
        missing = [i for i in ids[cat] if i not in by_id]
        if missing:
            raise SystemExit("용례 캐시에 없는 %s 항목 %d개: %s ..." % (kind, len(missing), ", ".join(missing[:5])))
        KN[cat] = [by_id[i] for i in ids[cat]]

words = []


def add(cat, word, reading, alt=None, note="", **meta):
    words.append([cat, word, reading, alt, note, meta])


# ── 1판에서 그대로 가져오는 것 ──────────────────────────────────────────────
R_ALT = {"PR": "피아르", "HR": "에이치아르", "QR": "큐아르", "R": "아르"}  # 용례집의 R 표기는 '아르', 관용은 '알'
for cat, word, reading, alt, note in V1["words"]:
    if cat == "wrap":
        continue  # 2판에서는 조합으로 다시 만든다
    if cat == "acronym" and word in R_ALT:
        alt = R_ALT[word]
    add(cat, word, reading, alt, note, src="v1")

# ── 숫자 ────────────────────────────────────────────────────────────────────
for w, r, a, n in [
    ("5000000000000", "오조", None, "조 단위: 0으로 끝나지만 받침 없음"),
    ("10000000000000", "십조", None, ""),
    ("1,000,000,000,000", "일조", None, "쉼표가 든 조 단위"),
    ("2,000,000,000,000", "이조", None, "마지막 덩어리(000)만 읽으면 오답"),
    ("100000000000000000000", "일해", None, "해 단위"),
    ("1,234", "천이백삼십사", None, ""),
    ("1.0", "일점영", None, ""),
    ("-3", "마이너스삼", None, ""),
    ("02-123-4567", "공이일이삼사오육칠", None, ""),
    ("99.9%", "구십구점구퍼센트", "구십구점구프로", ""),
]:
    add("number", w, r, a, n, src="v2")

# ── 약어 (글자 낭독) ─────────────────────────────────────────────────────────
for w, r, a in [
    ("IT", "아이티", None), ("MIT", "엠아이티", None), ("VIP", "브이아이피", None), ("SEC", "에스이시", None),
    ("BLE", "비엘이", None), ("OCR", "오시알", "오시아르"), ("OKR", "오케이알", "오케이아르"),
    ("CTR", "시티알", "시티아르"), ("GDPR", "지디피알", "지디피아르"), ("UN", "유엔", None), ("EU", "이유", None),
    ("IP", "아이피", None), ("OK", "오케이", None), ("PM", "피엠", None), ("FBI", "에프비아이", None),
    ("CIA", "시아이에이", None), ("HP", "에이치피", None), ("KT", "케이티", None), ("SK", "에스케이", None),
    ("LG", "엘지", None), ("KB", "케이비", None), ("NH", "엔에이치", None), ("CJ", "시제이", None),
    ("GS", "지에스", None), ("BMW", "비엠더블유", None), ("KBS", "케이비에스", None), ("MBC", "엠비시", None),
    ("JTBC", "제이티비시", None), ("tvN", "티브이엔", None), ("BTS", "비티에스", None), ("ATM", "에이티엠", None),
    ("PPT", "피피티", None), ("CCTV", "시시티브이", None), ("SUV", "에스유브이", None), ("DB", "디비", None),
    ("UI", "유아이", None), ("OS", "오에스", None), ("ID", "아이디", None), ("PC", "피시", None),
    ("GPS", "지피에스", None), ("SNS", "에스엔에스", None), ("DNA", "디엔에이", None), ("NFT", "엔에프티", None),
    ("ETF", "이티에프", None), ("IPO", "아이피오", None), ("GDP", "지디피", None), ("CPU", "시피유", None),
    ("SSD", "에스에스디", None), ("OTT", "오티티", None), ("HTTP", "에이치티티피", None),
]:
    add("acronym", w, r, a, "글자 낭독", src="v2")
for w, r, a in [
    ("LAN", "랜", None), ("SIM", "심", None), ("PIN", "핀", None), ("ROM", "롬", None), ("GIF", "지프", "기프"),
    ("UNICEF", "유니세프", None), ("NATO", "나토", None), ("KOSPI", "코스피", None), ("KOTRA", "코트라", None),
    ("POSCO", "포스코", None), ("ASEAN", "아세안", None), ("COBOL", "코볼", None), ("AJAX", "에이잭스", None),
    ("BIOS", "바이오스", None), ("DOS", "도스", None), ("WASM", "와즘", None), ("TOML", "토믈", None),
    ("GUI", "구이", "지유아이"), ("OAuth", "오오스", None), ("NoSQL", "노에스큐엘", None), ("macOS", "맥오에스", None),
    ("UNESCO", "유네스코", None), ("KAIST", "카이스트", None), ("POSTECH", "포스텍", None), ("SCUBA", "스쿠버", None),
]:
    add("acronym", w, r, a, "단어처럼 읽는 약어", src="v2")

# ── 대문자로 쓴 단어 ─────────────────────────────────────────────────────────
for w, r in [
    ("NAVER", "네이버"), ("USER", "유저"), ("ERROR", "에러"), ("KAKAO", "카카오"), ("SAMSUNG", "삼성"),
    ("HYUNDAI", "현대"), ("COUPANG", "쿠팡"), ("APPLE", "애플"), ("GOOGLE", "구글"), ("NULL", "널"),
    ("TRUE", "트루"), ("FALSE", "폴스"), ("POST", "포스트"), ("GET", "겟"), ("PUT", "풋"), ("DELETE", "딜리트"),
    ("SELECT", "셀렉트"), ("ADMIN", "어드민"), ("ROOT", "루트"), ("HOME", "홈"), ("ENTER", "엔터"),
    ("SHIFT", "시프트"), ("TODO", "투두"), ("README", "리드미"), ("LICENSE", "라이선스"), ("DEBUG", "디버그"),
    ("INFO", "인포"), ("FATAL", "페이털"), ("MASTER", "마스터"), ("SERVER", "서버"), ("ORDER", "오더"),
    ("MEMBER", "멤버"), ("NUMBER", "넘버"), ("COLOR", "컬러"), ("FILTER", "필터"), ("CENTER", "센터"),
    ("MANAGER", "매니저"), ("LEADER", "리더"), ("PARTNER", "파트너"), ("OWNER", "오너"), ("SELLER", "셀러"),
    ("DOLLAR", "달러"), ("STAR", "스타"), ("HOTEL", "호텔"), ("MODEL", "모델"), ("ITEM", "아이템"),
    ("SYSTEM", "시스템"), ("PLAN", "플랜"), ("OPEN", "오픈"), ("TOKEN", "토큰"), ("SALE", "세일"),
    ("EVENT", "이벤트"), ("NEW", "뉴"), ("BEST", "베스트"), ("HOT", "핫"), ("FREE", "프리"), ("SMART", "스마트"),
    ("PREMIUM", "프리미엄"), ("PRO", "프로"), ("MAX", "맥스"), ("PLUS", "플러스"), ("MINI", "미니"),
    ("LITE", "라이트"), ("ULTRA", "울트라"), ("NIKE", "나이키"), ("ADIDAS", "아디다스"), ("ZARA", "자라"),
    ("SONY", "소니"), ("TOYOTA", "도요타"), ("TESLA", "테슬라"), ("NETFLIX", "넷플릭스"), ("YOUTUBE", "유튜브"),
    ("TOSS", "토스"),
]:
    add("caps", w, r, None, "", src="v2")

# ── 한글과 영문·숫자가 섞인 앞말 ─────────────────────────────────────────────
for w, r, a, n in [
    ("삼성 Galaxy", "삼성갤럭시", None, "한글 뒤 영문"), ("한글English", "한글잉글리시", None, ""),
    ("카카오 T", "카카오티", None, ""), ("네이버 Pay", "네이버페이", None, ""), ("쿠팡 Wow", "쿠팡와우", None, ""),
    ("현대 IONIQ", "현대아이오닉", None, ""), ("기아 EV6", "기아이브이식스", "기아이브이육", ""),
    ("갤럭시 S24", "갤럭시에스이십사", None, ""), ("아이폰 15 Pro", "아이폰십오프로", None, ""),
    ("배민 B마트", "배민비마트", None, "영문 뒤 한글"), ("LG 그램", "엘지그램", None, ""),
    ("SK텔레콤", "에스케이텔레콤", None, ""), ("KT 위즈", "케이티위즈", None, ""), ("K리그", "케이리그", None, ""),
    ("T머니", "티머니", None, ""), ("e스포츠", "이스포츠", None, ""), ("A동", "에이동", None, ""),
    ("B형", "비형", None, ""), ("CEO님", "시이오님", None, ""), ("MP3 플레이어", "엠피스리플레이어", None, ""),
    ("3D 프린터", "스리디프린터", None, ""), ("USB 메모리", "유에스비메모리", None, ""),
    ("LED 조명", "엘이디조명", None, ""), ("AI 스피커", "에이아이스피커", None, ""), ("iOS 앱", "아이오에스앱", None, ""),
    ("v2 버전", "브이투버전", None, ""), ("Wi-Fi 공유기", "와이파이공유기", None, ""),
    ("5월", "오월", None, "숫자 뒤 한글 단위: 숫자와 단위의 끝소리가 다름"), ("2024년", "이천이십사년", None, ""),
    ("2층", "이층", None, ""), ("1위", "일위", None, ""), ("3시", "세시", None, ""), ("10개", "열개", None, ""),
    ("6명", "여섯명", None, ""), ("7일", "칠일", None, ""), ("100원", "백원", None, ""),
]:
    add("hangul_mix", w, r, a, n, src="v2")

# ── 괄호 병기: 안팎의 끝소리가 엇갈리는 것 ───────────────────────────────────
for w, r, n in [
    ("사과(apple)", "사과", ""), ("사과(과일)", "사과", ""), ("책(도서)", "책", ""), ("도서(책)", "도서", ""),
    ("물(water)", "물", ""), ("물(H2O)", "물", ""), ("영희(가명)", "영희", ""), ("철수(가명)", "철수", ""),
    ("Apple(사과)", "애플", ""), ("Slack(메신저)", "슬랙", ""), ("Google(검색)", "구글", "ㄹ과 그 밖: (으)로만 다름"),
    ("삼성(주)", "삼성", ""), ("홍길동(남, 30세)", "홍길동", ""), ("사과(3)", "사과", ""), ("책(2)", "책", ""),
    ("운영(prod)", "운영", ""), ("개발(dev)", "개발", ""), ("무게(kg)", "무게", ""), ("비율(%)", "비율", ""),
    ("책 (도서)", "책", "괄호 앞 공백"), ("사과 (과일)", "사과", ""), ("사과（과일）", "사과", "전각 괄호"),
    ("책（도서）", "책", ""), ("사과[과일]", "사과", "대괄호"), ("책[도서]", "책", ""),
    ("사과(apple)(과일)", "사과", "괄호 연속"), ("책(book)(도서)", "책", ""), ("서울(Seoul)", "서울", "안팎이 같음"),
    ("(주)삼성", "삼성", "앞 괄호"), ("(주)카카오", "카카오", ""),
]:
    add("paren", w, r, None, n, src="v2")

# ── 감싸기 불변성: 앞말 x 감싸는 방식 ────────────────────────────────────────
BASES = [("사과", "사과"), ("책", "책"), ("물", "물"), ("Java", "자바"), ("Slack", "슬랙")]
WRAPPERS = [
    ("'{}'", "작은따옴표"), ('"{}"', "큰따옴표"), ("‘{}’", "둥근 작은따옴표"), ("“{}”", "둥근 큰따옴표"),
    ("「{}」", "낫표"), ("『{}』", "겹낫표"), ("<{}>", "홑화살괄호"), ("《{}》", "겹화살괄호"), ("[{}]", "대괄호"),
    ("({})", "소괄호 전체"), ("<b>{}</b>", "HTML b"), ("<em>{}</em>", "HTML em"),
    ('<span class="x">{}</span>', "HTML span"), ("**{}**", "마크다운 굵게"), ("__{}__", "마크다운 밑줄"),
    ("`{}`", "마크다운 코드"), ("[{}](https://a.example)", "마크다운 링크"), ("{}🍎", "이모지"), ("{} ", "끝 공백"),
    ("{}\n", "끝 개행"), ("{}\u200b", "폭 없는 공백"), ("{}.", "마침표"), ("{}!", "느낌표"), ("{}…", "말줄임표"),
]
for base, reading in BASES:
    add("wrap", base, reading, None, "감싸지 않은 원형", src="v2", base=base, wrapper="(원형)")
    for pat, label in WRAPPERS:
        add("wrap", pat.replace("{}", base), reading, None, label, src="v2", base=base, wrapper=label)

# ── 기호 포함 ────────────────────────────────────────────────────────────────
for w, r, a in [
    ("A+", "에이플러스", None), ("AT&T", "에이티앤티", None), ("R&B", "알앤비", None),
    ("user_name", "유저네임", None), ("my-app", "마이앱", None), ("v1.2.3", "브이일점이점삼", None),
    ("index.html", "인덱스닷에이치티엠엘", None), ("main.py", "메인닷파이", None),
    ("100%", "백퍼센트", "백프로"), ("₩1,000", "천원", None), ("€5", "오유로", None),
]:
    add("symbol", w, r, a, "", src="v2")

# ── 국립국어원 외래어 표기 용례 (손으로 고르지 않은 영어) ──────────────────
for kind, cat in KINDS:
    for it in KN[cat]:
        reading, note = it["reading"], ""
        if kind == "place" and reading.endswith("섬") and not it["word"].lower().endswith("m"):
            # 용례의 한글 표기가 '섬'을 덧붙인 것. 원어만 읽으면 '섬'이 없다.
            reading, note = reading[:-1], "용례의 한글 표기 '%s'에서 덧붙은 '섬'을 뺌" % it["reading"]
        add(cat, it["word"], reading, it["alt"], note, src="kornorms:" + it["id"])

# 정답 없는 입력은 맨 뒤로
words.sort(key=lambda r: r[0] == "undefined")

# ── 조사 종류, 불변 조사, 불규칙, 표기 ───────────────────────────────────────
coverage = V1["coverage"] + [{"key": "이라/라", "with": "이라", "without": "라", "rieul": "이라"}]

notation = [
    # 단일 형태는 "적힌 형태와 반대가 답"인 앞말로만 본다. 그대로 이어 붙여서는 통과하지 못한다.
    {"word": "사과", "spec": "은", "expect": "사과는"}, {"word": "책", "spec": "는", "expect": "책은"},
    {"word": "책", "spec": "가", "expect": "책이"}, {"word": "사과", "spec": "이", "expect": "사과가"},
    {"word": "책", "spec": "로", "expect": "책으로"}, {"word": "물", "spec": "으로", "expect": "물로"},
    {"word": "책", "spec": "라고", "expect": "책이라고"}, {"word": "사과", "spec": "이라고", "expect": "사과라고"},
    {"word": "사과", "spec": "은/는", "expect": "사과는"}, {"word": "책", "spec": "은/는", "expect": "책은"},
    {"word": "사과", "spec": "는/은", "expect": "사과는"}, {"word": "책", "spec": "는/은", "expect": "책은"},
    {"word": "사과", "spec": "은(는)", "expect": "사과는"}, {"word": "책", "spec": "은(는)", "expect": "책은"},
    {"word": "사과", "spec": "(은)는", "expect": "사과는"}, {"word": "책", "spec": "(은)는", "expect": "책은"},
    {"word": "사과", "spec": "는(은)", "expect": "사과는"}, {"word": "책", "spec": "는(은)", "expect": "책은"},
    {"word": "사과", "spec": "이/가", "expect": "사과가"}, {"word": "책", "spec": "(이)가", "expect": "책이"},
    {"word": "사과", "spec": "이(가)", "expect": "사과가"}, {"word": "책", "spec": "가/이", "expect": "책이"},
    {"word": "사과", "spec": "과/와", "expect": "사과와"}, {"word": "책", "spec": "와/과", "expect": "책과"},
    {"word": "사과", "spec": "과(와)", "expect": "사과와"}, {"word": "책", "spec": "와(과)", "expect": "책과"},
    {"word": "책", "spec": "(으)로", "expect": "책으로"}, {"word": "물", "spec": "(으)로", "expect": "물로"},
    {"word": "책", "spec": "으로/로", "expect": "책으로"}, {"word": "물", "spec": "로/으로", "expect": "물로"},
    {"word": "사과", "spec": "(이)라고", "expect": "사과라고"}, {"word": "책", "spec": "(이)라고", "expect": "책이라고"},
]

# ── 문장 단위 ────────────────────────────────────────────────────────────────
# segments: ["t", 글자 그대로], ["v", 값], ["j", "받침형/무받침형"]. expect: 전체 출력이 같아야 한다.
# group: 같은 group의 항목은 전부 맞아야 맞은 것으로 센다. 한 형태만 적거나 한쪽으로 찍는 구현이
#        받침이 엇갈리는 짝 중 한쪽만 우연히 통과하는 것을 막는다.
S = []
_g = [0]


def sent(kind, segments, expect, note="", group=None):
    S.append({"id": len(S), "kind": kind, "segments": segments, "expect": expect, "note": note, "group": group})


def pair(kind, a, b, note=""):
    _g[0] += 1
    for segments, expect in (a, b):
        sent(kind, segments, expect, note, group=_g[0])


V, T, J = (lambda x: ["v", x]), (lambda x: ["t", x]), (lambda x: ["j", x])

# 기본: 값 바로 뒤의 조사
pair("basic", ([V("사과"), J("은/는"), T(" 맛있다")], "사과는 맛있다"), ([V("책"), J("은/는"), T(" 맛있다")], "책은 맛있다"))
pair("basic", ([V("책"), J("을/를"), T(" 샀다")], "책을 샀다"), ([V("사과"), J("을/를"), T(" 샀다")], "사과를 샀다"))
pair("basic", ([V("물"), J("으로/로"), T(" 씻었다")], "물로 씻었다"), ([V("책"), J("으로/로"), T(" 덮었다")], "책으로 덮었다"), "ㄹ 받침")
sent("basic", [V("철수"), J("이/가"), T(" "), V("영희"), J("을/를"), T(" 만났다")], "철수가 영희를 만났다", "값 둘")
sent("basic", [T("오늘 "), V("책"), J("과/와"), T(" "), V("사과"), J("을/를"), T(" 샀다")], "오늘 책과 사과를 샀다", "값 둘")

# 복합: 서술격 조사 활용형, 조사 뒤 조사
pair("compound", ([V("책"), J("이라고/라고"), T(" 했다")], "책이라고 했다"), ([V("사과"), J("이라고/라고"), T(" 했다")], "사과라고 했다"), "서술격 조사 활용형")
pair("compound", ([V("책"), J("과/와"), T("는 다르다")], "책과는 다르다"), ([V("사과"), J("과/와"), T("는 다르다")], "사과와는 다르다"), "조사 뒤 조사")
pair("compound", ([V("사과"), J("은/는"), T("요")], "사과는요"), ([V("책"), J("은/는"), T("요")], "책은요"), "조사 뒤 보조사")
pair("compound", ([V("물"), J("으로/로"), T("부터")], "물로부터"), ([V("책"), J("으로/로"), T("부터")], "책으로부터"))

# 조사가 아닌 글자: 조사를 자동 감지하는 템플릿이 고치면 안 되는 것
pair("no_josa", ([V("책"), T("가격")], "책가격"), ([V("사과"), T("가격")], "사과가격"))
pair("no_josa", ([V("우리"), T("은행")], "우리은행"), ([V("신한"), T("은행")], "신한은행"))
pair("no_josa", ([V("회원"), T("로그인")], "회원로그인"), ([V("사과"), T("로그인")], "사과로그인"))
pair("no_josa", ([V("사과"), T("아파트")], "사과아파트"), ([V("책"), T("아파트")], "책아파트"))
pair("no_josa", ([V("사과"), T("와인")], "사과와인"), ([V("책"), T("와인")], "책와인"))
pair("no_josa", ([V("책"), T("이름")], "책이름"), ([V("사과"), T("이름")], "사과이름"))
pair("no_josa", ([V(5), T("이상")], "5이상"), ([V(3), T("이상")], "3이상"), "숫자 값")
pair("no_josa", ([V(3), T("시 30분")], "3시 30분"), ([V(2), T("시 30분")], "2시 30분"), "숫자 값")

# 값과 조사 사이에 글자: 앞말은 값이 아니라 조립된 문자열의 끝이다
pair("boundary", ([V("사과"), T("님"), J("은/는")], "사과님은"), ([V("책"), T("상자"), J("이/가")], "책상자가"), "값과 조사 사이에 한글")
pair("boundary", ([T("<b>"), V("책"), T("</b>"), J("은/는")], "<b>책</b>은"), ([T("<b>"), V("사과"), T("</b>"), J("은/는")], "<b>사과</b>는"), "값과 조사 사이에 태그")
pair("boundary", ([T("'"), V("사과"), T("'"), J("을/를")], "'사과'를"), ([T("'"), V("책"), T("'"), J("을/를")], "'책'을"), "값과 조사 사이에 따옴표")
pair("boundary", ([V("책"), T(" "), V("사과"), J("은/는")], "책 사과는"), ([V("사과"), T(" "), V("책"), J("은/는")], "사과 책은"), "앞말은 조사 바로 앞의 값")

# 한글이 아닌 값
pair("reading", ([V("Google"), J("을/를"), T(" 검색했다")], "Google을 검색했다"), ([V("Java"), J("을/를"), T(" 배웠다")], "Java를 배웠다"), "영어 값")
pair("reading", ([V("20"), J("이/가"), T(" 넘는다")], "20이 넘는다"), ([V("15"), J("이/가"), T(" 넘는다")], "15가 넘는다"), "숫자 문자열")
pair("type", ([V(3), J("이/가"), T(" 남았다")], "3이 남았다"), ([V(2), J("이/가"), T(" 남았다")], "2가 남았다"), "값이 문자열이 아니라 숫자")
pair("type", ([V(7), J("으로/로"), T(" 나눈다")], "7로 나눈다"), ([V(6), J("으로/로"), T(" 나눈다")], "6으로 나눈다"), "숫자 타입, ㄹ")

# 본문 보존: 템플릿에 적힌 글자를 바꾸면 안 된다
sent("keep", [T("가격(부가세 포함)은 "), V("사과"), J("이/가"), T(" 1000원")], "가격(부가세 포함)은 사과가 1000원", "본문의 괄호는 마커가 아님")
sent("keep", [T("배열[0|1] "), V("책"), J("을/를"), T(" 읽는다")], "배열[0|1] 책을 읽는다", "본문의 대괄호")
sent("keep", [T("결제되었습니다. "), V("책"), J("을/를"), T("  확인하세요")], "결제되었습니다. 책을  확인하세요", "본문의 표현과 연속 공백")
sent("keep", [V("  책"), J("은/는"), T("\n다음 줄")], "  책은\n다음 줄", "앞 공백과 개행")

# 값 보존: 값 안에 마커처럼 보이는 글자가 있어도 값은 그대로 남아야 한다. 조사는 뒤의 값 "님"에 붙는다
for v in ["버그(은)는", "버그[[이]]", "버그#{을}", "버그[을/를]", "버그[은|는]", "버그[를*]", "버그{을}", "테헤란(이란)",
          "어린이(가)", "{name}", "A(이)가 B", "목록[0|1]"]:
    sent("value", [V(v), T(" "), V("님"), J("이/가"), T(" 고쳤다")], v + " 님이 고쳤다", "값 안에 마커처럼 보이는 글자")

# 값 안의 태그·따옴표·기호: 이스케이프하지 않고, 건너뛰어 읽어야 한다
pair("markup", ([V("<b>책</b>"), J("을/를"), T(" 읽었다")], "<b>책</b>을 읽었다"), ([V("<b>사과</b>"), J("을/를"), T(" 먹었다")], "<b>사과</b>를 먹었다"), "값이 HTML")
pair("markup", ([V("'사과'"), J("은/는"), T(" 맛있다")], "'사과'는 맛있다"), ([V("'책'"), J("은/는"), T(" 두껍다")], "'책'은 두껍다"), "값에 따옴표")
pair("markup", ([V("R&D"), J("이/가"), T(" 중요하다")], "R&D가 중요하다"), ([V("A&M"), J("이/가"), T(" 유명하다")], "A&M이 유명하다"), "값에 &")

cases = {
    "_doc": "조사 라이브러리 공통 테스트 세트 2판. build_cases.py가 만든다. 직접 고치지 않는다.",
    "version": 2,
    "pairs": V1["pairs"],
    "words": words,
    "coverage_words": V1["coverage_words"],
    "coverage": coverage,
    "invariant": V1["invariant"],
    "invariant_words": ["사과", "책", "물", "Google", "2024"],
    "irregular": V1["irregular"],
    "notation": notation,
    "sentence": S,
}
out = args.out
if out is None:
    out = os.path.join(HERE, "cases.json") if cache is None else os.path.join(LOCAL, "cases_v2_full.json")
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
with open(out, "w", encoding="utf-8", newline="\n") as f:
    json.dump(cases, f, ensure_ascii=False, indent=0)

from collections import Counter  # noqa: E402

cnt = Counter(r[0] for r in words)
print(sum(v for k, v in cnt.items() if k != "undefined"), dict(cnt), "sentence", len(S), "notation", len(notation))
for r in words:
    for x in (r[2], r[3]):
        if x is not None and not all(0xAC00 <= ord(c) <= 0xD7A3 for c in x):
            raise SystemExit("발음은 한글만: %r" % r)
