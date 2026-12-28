"""건너뛰기. 앞말의 끝에서 소리 나지 않는 글자와 감싼 덩어리를 지나 읽을 자리를 찾는다."""

from __future__ import annotations

from unicodedata import category, normalize

# 앞말의 끝에서 되돌아보는 거리의 상한(글자 수). 넘으면 읽지 않는다. 병기 괄호, 태그의 속성,
# 마크다운 링크의 주소가 이 안에 들어오면 된다. 한 번의 호출이 하는 일의 상한이기도 하다
LOOKBACK = 1000
# 숫자 토큰 길이의 상한. 단위 표의 끝(극, 10의 48제곱)에 쉼표를 넣어 적어도 70자를 넘지 않는다
MAX_NUMBER = 100
# 끝 글자를 읽을 때 보는 글의 길이. 숫자 토큰의 상한에 단위와 앞 글자를 볼 여유를 더한 것이다.
# 영어 토큰도 이보다 길면 읽지 않는다
WINDOW = MAX_NUMBER + 20
# 앞을 잘라 낸 글의 맨 앞에 두는 글자. 그 자리에 무엇이 있었는지 모른다는 뜻이다. 글자로 쓰지 않는
# 코드포인트다
CUT = "\uffff"

# ── 글자의 종류 ─────────────────────────────────────────────────────────────

# 건너뛰는 ASCII 글자. 공백과 제어 문자, 문장부호, 따옴표, 마크다운 기호, 짝이 없는 여는 괄호다.
# 여기에 없는 기호(% # + & $ @ =)는 소리 내어 읽으므로 건너뛰지 않는다
_SILENT_ASCII = frozenset(
    [*map(chr, range(0x21)), "\x7f", *"!?.,:;-/\\", *"\"'", *"*_~`|^", *"([{<"]
)
# 범주로는 문장부호나 기호지만 소리 내어 읽는 글자. 발음 표에 없으면 모름이다
_SPOKEN = frozenset("°‰‱′″‴⁗♭")
# NFKC로 풀면 글자가 되지만 소리 내지 않는 표시
_SILENT_LETTERLIKE = frozenset("™℠")
# 공백(Z), 폭 없는 문자와 방향 제어 문자(Cf), 제어 문자(Cc), 문장부호(P), 악센트 기호(Sk)
_SILENT_CATEGORIES = frozenset(
    ("Zs", "Zl", "Zp", "Cc", "Cf", "Pc", "Pd", "Ps", "Pe", "Pi", "Pf", "Po", "Sk")
)
# 이모지와 그림 기호(So)가 있는 범위. 그 밖의 So는 다른 문자의 글자(부수, 티베트 문자 등)다
_PICTOGRAPHS = ((0xA0, 0xFF), (0x2100, 0x2BFF), (0x3000, 0x33FF), (0x1F000, 0x1FBFF))
# 수학 기호(Sm) 가운데 그림으로 쓰는 화살표와 도형. 나머지(× ∞ 등)는 읽는 기호다
_SHAPES = ((0x2190, 0x21FF), (0x25A0, 0x25FF), (0x27F0, 0x27FF), (0x2900, 0x297F))
# 이형 선택자와 폭 없는 결합 문자(CGJ). 그 밖의 결합 부호는 앞 글자의 일부다
_INVISIBLE_MARKS = ((0x034F, 0x034F), (0x180B, 0x180F), (0xFE00, 0xFE0F), (0xE0100, 0xE01EF))

_OPENING = {"(": ")", "[": "]", "{": "}", "（": ")", "［": "]", "｛": "}"}
_BRACKETS = frozenset("()[]{}")
_CLOSING = {")": ")", "]": "]", "}": "}", "）": ")", "］": "]", "｝": "}"}

# 이름만 적어도 HTML 태그로 보는 요소. 닫는 태그가 없는 요소 가운데 제목이나 낱말로도 쓰는 이름
# (link, source, track 등)은 뺀다
_BARE_ELEMENTS = frozenset(("br", "hr", "img", "wbr"))
# 값 없이 적는 속성과 그것을 쓰는 요소(`<input disabled>`). 소문자로 적은 것만 태그로 본다
_BOOLEAN_ATTRIBUTES = frozenset(
    (
        *("allowfullscreen", "async", "autofocus", "autoplay", "checked", "controls", "default"),
        *("defer", "disabled", "loop", "multiple", "muted", "novalidate", "open", "playsinline"),
        *("readonly", "required", "reversed", "selected"),
    )
)
_ELEMENTS_WITH_BOOLEAN = frozenset(
    (
        *("audio", "button", "details", "dialog", "fieldset", "form", "iframe", "input", "ol"),
        *("optgroup", "option", "script", "select", "textarea", "track", "video"),
    )
)
# 낱말의 일부를 감싸 글자 모양만 바꾸는 요소. 줄이나 칸을 나누는 요소(br, td, li 등)와 지운 글을
# 나타내는 요소(del, s, strike)는 아니다
_INLINE_ELEMENTS = frozenset(
    (
        *("a", "abbr", "b", "cite", "code", "dfn", "em", "font", "i", "ins", "kbd", "mark", "q"),
        *("small", "span", "strong", "sub", "sup", "tt", "u", "var", "wbr"),
    )
)

# HTML 엔티티의 `&`부터 `;` 앞까지의 길이 상한. 가장 긴 이름이 31자다
MAX_ENTITY = 32
# 건너뛰는 이름 있는 엔티티 → 뜻하는 글자. 따옴표, 공백, 문장부호, 상표 표시다
_SILENT_ENTITIES = {
    **{"quot": '"', "apos": "'", "lsquo": "‘", "rsquo": "’", "ldquo": "“", "rdquo": "”"},
    **{"sbquo": "‚", "bdquo": "„", "laquo": "«", "raquo": "»", "lsaquo": "‹", "rsaquo": "›"},
    **{"nbsp": "\u00a0", "ensp": "\u2002", "emsp": "\u2003", "thinsp": "\u2009"},
    **{"zwnj": "\u200c", "zwj": "\u200d", "lrm": "\u200e", "rlm": "\u200f", "shy": "\u00ad"},
    **{"hellip": "…", "middot": "·", "bull": "•", "ndash": "–", "mdash": "—"},
    **{"copy": "©", "reg": "®", "trade": "™"},
}
# 통화 기호를 뜻하는 이름 있는 엔티티. 건너뛰지 않지만 기호를 직접 적은 것처럼 읽는다
_CURRENCY_ENTITIES = {"cent": "¢", "dollar": "$", "euro": "€", "pound": "£", "yen": "¥"}

# 읽을 자리가 없다. 읽을 것이 없거나 상한을 넘었다
_NOWHERE = (0, 0)


def is_silent(char: str) -> bool:
    """소리 나지 않아서 건너뛰는 글자인가. 기준은 유니코드 범주이고 읽는 기호는 예외로 둔다."""
    if char.isascii():
        return char in _SILENT_ASCII
    if char in _SILENT_LETTERLIKE:
        return True
    if char in _SPOKEN:
        return False
    kind = category(char)
    if kind[0] == "M":
        return _is_in(char, _INVISIBLE_MARKS)
    if kind == "Cn":
        # 이 Python의 유니코드 표보다 새로운 이모지와 그림 기호. 버전마다 결과가 달라지지 않게 한다
        return _is_in(char, ((0x1F000, 0x1FBFF),))
    if kind not in _SILENT_CATEGORIES and kind not in ("So", "Sm"):
        return False
    plain = normalize("NFKC", char)
    if plain.isascii():
        # 전각·호환 기호는 풀어서 본다. '！'는 건너뛰고 '％'는 읽는다
        return all(x in _SILENT_ASCII or x in ")]}>" for x in plain)
    if kind == "So":
        return plain == char and _is_in(char, _PICTOGRAPHS)
    if kind == "Sm":
        return char == "∼" or _is_in(char, _SHAPES)
    return True


def _is_in(char: str, ranges: tuple[tuple[int, int], ...]) -> bool:
    code = ord(char)
    return any(first <= code <= last for first, last in ranges)


def enclosed(char: str) -> str:
    """풀면 괄호로 감싼 글이 되는 한 글자(`㈜`, `⑴`)의 괄호 안. 아니면 빈 문자열."""
    if char.isascii() or "가" <= char <= "힣":
        return ""
    plain = normalize("NFKC", char)
    return plain[1:-1] if plain[0] == "(" and plain[-1] == ")" else ""


# ── 읽을 자리 찾기 ──────────────────────────────────────────────────────────


# 한 번의 호출이 훑은 자리의 기록(괄호의 짝, 건너뛰는 글자, 괄호 앞에서 지나친 글자). 겹치거나
# 이어진 괄호마다 같은 글자를 다시 훑지 않는다
_Records = tuple[dict[int, int], dict[int, int], dict[int, int]]


def find_end(word: str) -> tuple[int, int]:
    """읽을 글의 범위 `(시작, 끝)`. 읽을 글자는 `word[끝 - 1]`이다. 읽을 자리가 없으면 `(0, 0)`.

    닫는 괄호와 태그는 짝을 찾아 통째로 건너뛴다. 건너뛰고 남는 것이 없으면 가장 앞쪽 덩어리의 안을
    같은 방법으로 본다. 시작은 앞말의 처음이거나 들어간 덩어리의 처음이다.

    HTML 엔티티는 따옴표와 공백처럼 소리 나지 않는 글자를 뜻할 때만 건너뛴다(`&quot;책&quot;`).

    마크다운 링크는 건너뛰지 않고 대괄호 안을 본다. 공백 뒤의 대괄호는 앞의 말에 붙인 설명인지
    (`책 [도서]`) 따로 읽는 말인지(`공지 [사과]`) 알 수 없으므로, 앞에 다른 말이 있으면 읽지 않는다.
    태그라는 표시가 없는 여는 태그 꼴(`영화 <Titanic>`)도 홑화살괄호로 감싼 제목일 수 있어서 같다.
    주소(`홍길동 <a@b.com>`)는 제목일 수 없으므로 건너뛴다.
    """
    last = word[-1:]
    if last.isascii() and last.isalnum():
        return 0, len(word)  # 건너뛸 것이 없다
    start, end = 0, len(word)
    floor = max(end - LOOKBACK, 0)
    records: _Records = {}, {}, {}
    while True:
        end, inside = _skip(word, start, end, floor, records)
        if end > start:
            return start, end
        if inside == _NOWHERE:
            return _NOWHERE
        start, end = inside


def _skip(
    word: str, start: int, end: int, floor: int, records: _Records
) -> tuple[int, tuple[int, int]]:
    """덩어리 `word[start:end]`의 끝에서 소리 나지 않는 것을 건너뛴다.

    (멈춘 자리, 안을 읽을 덩어리)를 돌려준다. 읽을 글자가 있으면 그 바로 뒤에서 멈춘다. 다
    건너뛰었으면 멈춘 자리가 `start`이고 가장 앞쪽 덩어리의 범위를 함께 준다. 그런 덩어리가 없거나
    어느 쪽을 읽을지 알 수 없으면 `(start, _NOWHERE)`다.
    """
    inside = _NOWHERE
    unsure = False  # 공백 뒤의 대괄호나 제목일 수 있는 여는 태그 꼴을 건너뛰었다
    limit = max(start, floor)
    while end > limit:
        char = word[end - 1]
        if char.isalnum():
            silent = False
        elif char == ">" or char in _CLOSING:
            if char == ">":
                opening = _open_tag(word, end - 1, start, limit)
            else:
                opening = _open_bracket(word, end - 1, floor, records[0])
            if opening is None:
                return start, _NOWHERE
            if opening < start:
                end -= 1  # 짝이 없으면 낱글자로 건너뛴다
                continue
            if unsure:
                return start, _NOWHERE
            if char == ">":
                # 태그의 안은 읽지 않는다. 주소와 제목일 수 있는 꼴만 덩어리로 본다
                if _is_group(word, opening, end - 1):
                    inside = opening + 1, end - 1
                    unsure = not _is_address(word[opening + 1 : end - 1])
            elif _CLOSING[char] == "}":
                return end, _NOWHERE  # 치환되지 않은 플레이스홀더. 남겨 두고 읽지 않는다
            else:
                if char == ")" and opening > start and word[opening - 1] == "]":
                    text = _link_text(word, opening, end - 1, start, floor, records)
                    if text is None:
                        return start, _NOWHERE
                    if text >= 0:
                        return start, (text + 1, opening - 1)
                inside = opening + 1, end - 1
                unsure = _CLOSING[char] == "]" and _is_apart(word, opening, end - 1, limit, records)
            end = opening
            continue
        else:
            # 엔티티의 이름은 ASCII다. `책;`에서는 찾지 않는다
            if char == ";" and word[end - 2 : end - 1].isascii():
                entity, meaning = find_entity(word, end - 1, start)
                if entity >= 0:
                    if not is_silent(meaning):
                        # 소리 나거나 무엇인지 모르는 엔티티. 남겨 두고 읽지 않는다
                        return (start if unsure else end), _NOWHERE
                    end = entity
                    continue
            silent = is_silent(char)
        if not silent:
            if unsure:
                return start, _NOWHERE
            if end - start == 1 or not enclosed(char):
                return end, _NOWHERE
            inside = end - 1, end
        end -= 1
    # 상한에 닿았으면 앞에 무엇이 더 있는지 모른다
    return start, inside if end == start else _NOWHERE


# 짝을 찾는 세 함수는 여는 쪽의 자리를 돌려준다. 짝이 없으면 -1, 상한 안에서 알 수 없으면 None이다


def _open_bracket(word: str, close: int, floor: int, pairs: dict[int, int]) -> int | None:
    """닫는 괄호의 짝.

    지나가며 찾은 안쪽 괄호의 짝도 `pairs`에 남긴다. 같은 자리를 두 번 훑지 않는다.
    """
    if close in pairs:
        return pairs[close]
    waiting = [close]
    counts = {")": 0, "]": 0, "}": 0}
    counts[_CLOSING[word[close]]] = 1
    for i in range(close - 1, floor - 1, -1):
        char = word[i]
        if char in _CLOSING:
            waiting.append(i)
            counts[_CLOSING[char]] += 1
        elif char in _OPENING and counts[_OPENING[char]]:
            # 종류가 다른 닫는 괄호가 사이에 있으면 그것은 짝이 없는 괄호다
            while True:
                last = waiting.pop()
                kind = _CLOSING[word[last]]
                counts[kind] -= 1
                if kind == _OPENING[char]:
                    pairs[last] = i
                    break
                pairs[last] = -1
            if not waiting:
                return i
    if floor:
        return None
    pairs.update(dict.fromkeys(waiting, -1))
    return -1


def _link_text(
    word: str, opening: int, close: int, start: int, floor: int, records: _Records
) -> int | None:
    """`](주소)`로 끝나는 글의 `[`. 마크다운 링크(`[글](주소)`)가 아니면 -1이다."""
    pairs, blanks, _ = records
    text = _open_bracket(word, opening - 1, floor, pairs)
    if text is None or (text >= start and _is_link(word, text, opening, close, blanks)):
        return text
    return -1


def _is_link(word: str, text: int, opening: int, close: int, blanks: dict[int, int]) -> bool:
    """`[글](주소)`인가. `text`는 `[`, `opening`은 `(`, `close`는 `)`의 자리다.

    `서울[수도](대한민국)`처럼 괄호 안이 주소의 꼴이 아니면 이어서 붙인 설명이다.
    이미지(`![글](주소)`)와 읽을 글이 없는 링크도 아니다.
    """
    if word[text] != "[" or word[text - 1 : text] == "!":
        return False
    address, _, title = word[opening + 1 : close].strip().partition(" ")
    if not any(char in "/#:.?" for char in address) or title.strip()[:1] not in ("", '"', "'"):
        return False
    return not _is_blank(word, text + 1, opening - 1, blanks)


def find_entity(word: str, close: int, start: int) -> tuple[int, str]:
    """`word[close]`의 `;`로 끝나는 HTML 엔티티의 (`&`의 자리, 뜻하는 글자).

    `start`보다 앞은 보지 않는다. 엔티티의 꼴이 아니면(`AT&T;`) 자리가 -1이다. 글자는 건너뛰는
    글자와 통화 기호만 알려 준다. 그 밖의 엔티티(`&eacute;`, `&amp;`)면 빈 문자열이다.
    """
    opening = word.rfind("&", max(start, close - MAX_ENTITY), close)
    if opening < 0:
        return -1, ""
    name = word[opening + 1 : close]
    if name[:1] == "#":
        code = _entity_code(name[1:])
        return (opening, _known_char(code)) if code >= 0 else (-1, "")
    # 한 글자 이름은 없다. `R&D;`는 약어다
    if len(name) < 2 or not (name.isascii() and name.isalnum() and name[0].isalpha()):
        return -1, ""
    return opening, _SILENT_ENTITIES.get(name) or _CURRENCY_ENTITIES.get(name, "")


def _entity_code(digits: str) -> int:
    """`&#39;`나 `&#x27;`의 코드포인트. 수가 아니면 -1이다."""
    base = 10
    if digits[:1] in ("x", "X"):
        digits, base = digits[1:], 16
    try:
        return int(digits, base) if digits.isascii() and digits.isalnum() else -1
    except ValueError:
        return -1


def _known_char(code: int) -> str:
    """코드포인트의 글자가 건너뛰는 글자나 통화 기호이면 그 글자, 아니면 빈 문자열.

    짝을 찾아야 하는 여는 괄호와, 브라우저가 다른 글자로 바꾸는 코드(0, 0x80 ~ 0x9F)도 뺀다.
    """
    if not 0 < code < 0x80 and not 0xA0 <= code <= 0x10FFFF:
        return ""
    char = chr(code)
    if category(char) == "Sc":
        return char
    return char if is_silent(char) and char not in _OPENING and char != "<" else ""


def _is_blank(word: str, start: int, end: int, blanks: dict[int, int]) -> bool:
    """`word[start:end]`가 모두 건너뛰는 글자인가.

    `blanks[i] = j`는 `word[i:j]`가 모두 건너뛰는 글자라는 뜻이다. 훑은 자리마다 남긴다.
    """
    at = start
    while at < end and (at in blanks or is_silent(word[at])):
        at = blanks.get(at, at + 1)
    if start not in blanks:
        blanks.update(dict.fromkeys(range(start, at), at))
    return at >= end


def _is_apart(word: str, opening: int, close: int, limit: int, records: _Records) -> bool:
    """앞의 말과 띄어 쓴 대괄호(`공지 [사과]`)인가. 안에 읽을 것이 없으면(`책 [🍎]`) 아니다."""
    _, blanks, passed = records
    return _follows_space(word, opening, limit, passed) and not _is_blank(
        word, opening + 1, close, blanks
    )


def _follows_space(word: str, opening: int, limit: int, passed: dict[int, int]) -> bool:
    """여는 괄호가 공백 뒤에 있는가. 사이에 낀 따옴표와 강조 기호는 지나친다(`공지 "[사과]"`).

    문장부호는 지나치지 않는다. `![글](주소)`의 느낌표는 이미지 표시다. `passed[i] = j`는
    `word[j:i]`를 모두 지나친다는 뜻이다. 훑은 자리마다 남긴다.
    """
    at = opening
    while at > limit:
        if at in passed:
            at = passed[at]
            continue
        previous, before = _char_before(word, at, limit)
        if before.isspace() or before in "!?.,:;-/\\" or not is_silent(before):
            break
        at = previous
    if opening not in passed:
        passed.update(dict.fromkeys(range(at + 1, opening + 1), at))
    at = max(at, limit)  # 더 앞까지 지나친 기록이 있어도 덩어리의 처음을 넘지 않는다
    return _char_before(word, at, limit)[1].isspace()


def _char_before(word: str, at: int, limit: int) -> tuple[int, str]:
    """`word[:at]`의 끝 글자와 그 자리. 건너뛰는 엔티티(`&nbsp;`)는 그것이 뜻하는 글자로 본다."""
    if word[at - 1 : at] == ";":
        entity, meaning = find_entity(word, at - 1, limit)
        if meaning:
            return entity, meaning
    return at - 1, word[at - 1 : at]


def _open_tag(word: str, close: int, start: int, limit: int) -> int | None:
    """`>`로 끝나는 HTML 태그나 주석, 화살괄호로 감싼 주소의 `<`. 아니면(`<사과>`, `->`) -1이다."""
    opening = word.rfind("<", limit, close)
    if opening < 0:
        return None if limit > start else -1
    content = word[opening + 1 : close]
    return opening if is_tag(content) or _is_address(content) else -1


def _is_address(content: str) -> bool:
    """화살괄호 안의 글이 메일 주소나 URL인가(메일의 `이름 <주소>`, 마크다운의 자동 링크).

    `<커피@홈>`처럼 `@` 뒤가 도메인이 아니면 제목이고, 앞이 비면 부르는 말(`<@U123>`)이다. Slack의
    링크(`<주소|글>`)는 글을 보여 주므로 주소로 보지 않는다.
    """
    if "@" not in content and "://" not in content:
        return False
    if content.split() != [content] or "|" in content or ">" in content:
        return False
    scheme, found, host = content.partition("://")
    if found:
        for mark in "/?#":
            host = host.partition(mark)[0]
        named = scheme.isascii() and scheme.isalnum() and scheme[0].isalpha()
        return named and host.isascii() and host[:1].isalnum()
    name, _, domain = content.partition("@")
    # 링크(`[글](mailto:…)`)와 플레이스홀더(`{name}@…`)는 주소가 아니다
    if not name or not domain.isascii() or not _BRACKETS.isdisjoint(content):
        return False
    if name.lower().startswith("mailto:"):
        domain = domain.partition("?")[0]
    labels = domain.split(".")
    return (
        len(labels) > 1
        and all(label.replace("-", "").isalnum() for label in labels)
        and labels[-1].isalpha()
    )


def is_split_word(word: str, start: int, at: int, end: int) -> bool:
    """영문 `word[at:end]`가 태그나 강조 기호로 나뉜 낱말의 뒷부분인가(`<b>tool</b>kit`).

    `at`에서 `WINDOW`까지만 되돌아본다. 강조 기호는 `*`만 보고, 짝이 없으면 곱하기로 본다. 낱말 안의
    `_`는 마크다운에서도 강조가 아니고(`user_type`), `~`로 감싼 것은 지운 글이다(`~~old~~type`).
    """
    floor = max(start, at - WINDOW)
    i = at
    while i > floor:
        char = word[i - 1]
        if char == ">":
            opening = _open_tag(word, i - 1, floor, floor)
            if opening is None or opening < 0:
                return False
            name = word[opening + 1 : i - 1].strip("/").split(None, 1)[:1]
            if not name or name[0].lower() not in _INLINE_ELEMENTS:
                return False
            i = opening
        elif char == "*":
            opening = i - 1
            while opening > floor and word[opening - 1] == "*":
                opening -= 1
            mark = word[opening:i]
            if mark not in word[floor:opening] and mark not in word[end : end + WINDOW]:
                return False
            i = opening
        else:
            return i < at and char.isascii() and char.isalpha()
    return False


def _is_group(word: str, opening: int, close: int) -> bool:
    """`<`와 `>` 사이가 태그가 아니라 화살괄호로 감싼 제목(`<Titanic>`, `<Big Fish>`)이나 주소인가.

    닫는 태그와 주석, `/`로 끝나는 태그, 속성이 있는 태그, 뒤에 닫는 태그가 있는 여는 태그,
    `<br>`처럼 홀로 쓰는 요소는 HTML 태그로 본다. 첫 낱말이 요소의 이름인지는 보지 않는다.
    `<Time Machine>`과 `<A Star Is Born>`은 제목이다.
    """
    if word[opening + 1] in "/!":
        return False
    if word[close - 1] == "/":
        return _is_address(word[opening + 1 : close])  # `<https://a.example/>`
    name, *attributes = word[opening + 1 : close].split(None, 1)
    if attributes:
        if _is_attributes(name, attributes[0]):
            return False
    elif name.lower() in _BARE_ELEMENTS:
        return False
    return word.find("</" + name, close) < 0


def _is_attributes(name: str, text: str) -> bool:
    """요소 이름 뒤의 글이 태그의 속성인가. 값이 있으면 첫 속성만 본다.

    따옴표로 감싼 값(`title="x"`)이나 소문자 이름에 붙여 적은 값(`width=10`)이 있거나, 값 없이 적는
    속성뿐이어야 한다.
    """
    before, equals, value = text.partition("=")
    if not equals:
        return name in _ELEMENTS_WITH_BOOLEAN and _BOOLEAN_ATTRIBUTES.issuperset(text.split())
    if value.lstrip()[:1] in ('"', "'"):
        return True
    return before[-1:].isalnum() and before.split()[-1].islower() and not value[:1].isspace()


def is_tag(content: str) -> bool:
    """`<`와 `>` 사이가 HTML 태그나 주석의 꼴인가. 영어 제목(`<Titanic>`)도 여는 태그의 꼴이다."""
    first = content[:1]
    if first not in ("/", "!"):
        if not (first.isascii() and first.isalpha()):
            return False
        if not content.isascii() and '"' not in content and "'" not in content:
            return False  # <iPhone 케이스>는 제목이다. 태그의 한글은 속성의 따옴표 안에만 있다
    # 앞의 '>'가 따옴표 안이 아니면 태그는 거기서 이미 끝났다
    before, closed, _ = content.partition(">")
    return not closed or before.count('"') % 2 == 1 or before.count("'") % 2 == 1
