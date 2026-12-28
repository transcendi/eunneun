"""영어 단어, 약어, 영문 뒤 숫자의 끝소리. 철자로 추정하므로 등급은 추정이다.

예외 사전에 있는 말만 확실 등급이다. 규칙은 외래어 표기 용례와 2판 세트의 영어 항목에서 끝 철자마다
끝소리를 세어 정했다. 낱말 하나를 맞히려고 조건을 더하지 않는다. 그런 말은 예외 사전에 둔다.
"""

from __future__ import annotations

from unicodedata import category

from ._hangul import is_jamo
from ._lexicon import lookup
from ._skipping import CUT, WINDOW
from ._types import NONE, OTHER, RIEUL, UNREADABLE, Grade, Source, Verdict

_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_CONSONANTS = "bcdfghjklmnpqrstvwxz"  # y는 모음으로 센다(sky, gym)
_VOWELS = "aeiou"


def _verdicts(source: Source) -> tuple[Verdict, Verdict, Verdict]:
    return (
        (NONE, Grade.ESTIMATED, source),
        (RIEUL, Grade.ESTIMATED, source),
        (OTHER, Grade.ESTIMATED, source),
    )


_ENGLISH = _verdicts(Source.ENGLISH)
_ACRONYM = _verdicts(Source.ACRONYM)
_ALNUM = _verdicts(Source.ALNUM)

# 글자 이름의 끝소리. 받침이 있는 것은 엘, 엠, 엔, 알뿐이다. R은 '알'로 읽는다
_LETTER_BATCHIMS = {**dict.fromkeys(_CONSONANTS + "aeiouy", NONE), "l": RIEUL, "r": RIEUL}
_LETTER_BATCHIMS.update(m=OTHER, n=OTHER)
# 영어로 읽은 숫자의 끝소리: 제로 원 투 스리 포 파이브 식스 세븐 에이트 나인
_DIGIT_BATCHIMS = (NONE, OTHER, NONE, NONE, NONE, NONE, NONE, OTHER, NONE, OTHER)


def english_start(text: str) -> int:
    """글 끝에 있는 영어 토큰(이어진 ASCII 영문)의 시작.

    ASCII가 아닌 로마자나 결합 부호와 한 낱말이면(`Nguyễn`) 영어로 읽지 않는다. -1이다.
    토큰이 너무 길어서 시작을 알 수 없을 때도 -1이다.
    """
    start = len(text.rstrip(_LETTERS))
    before = text[start - 1 : start]
    if not before:
        return start if len(text) < WINDOW else -1
    if before == CUT:
        return -1
    if before.isascii() or is_jamo(before):
        return start
    return -1 if category(before) in ("Lu", "Ll", "Lt", "Lm", "Mn", "Mc", "Me") else start


def read_english(token: str, is_part: bool = False) -> Verdict:
    """ASCII 영문으로만 된 토큰의 판정.

    예외 사전, 대소문자 꼴, 글자 이름, 철자 규칙의 순서로 본다. `is_part`는 태그나 강조 기호로 나뉜
    낱말의 뒷부분(`<b>tool</b>kit`)이라는 뜻이다. 사전의 발음은 홀로 쓰는 낱말의 것이라 쓰지 않는다.
    """
    low = token.lower()
    if not is_part:
        found = lookup(token, low)
        if found is not None:
            return found
    if token != low and not token.isupper():
        # 대소문자가 섞인 토큰은 마지막 조각을 본다(MySQL → SQL, iPhone → Phone, tvN → N)
        token = _last_piece(token)
        low = token.lower()
    if _is_spelled_out(token, low):
        return _ACRONYM[_LETTER_BATCHIMS[low[-1]]]
    return _ENGLISH[_word_batchim(low)]


def read_after_letters(lead: str, number: str, batchim: int) -> Verdict:
    """영문 뒤의 숫자(`MP3`, `F-16`, `Level 3`).

    `lead`는 숫자와 구분자를 뺀 앞의 글, `number`는 숫자 토큰, `batchim`은 한국어로 읽은 끝소리다.
    한 자리는 영어로(스리), 두 자리 이상과 소수는 한국어로(십육) 읽는다. 어느 쪽으로도 읽는 꼴이라
    등급은 추정이다.
    """
    last = lead[-1:]
    if not (last.isascii() and last.isalpha()):
        return UNREADABLE  # 한자, 그리스 문자, 풀지 않은 숫자(Ⅲ) 뒤의 숫자는 읽는 법을 알 수 없다
    start = english_start(lead)
    if start < 0:
        return UNREADABLE
    if lead[start:] in ("e", "E") and lead[start - 1 : start].isdigit():
        return UNREADABLE  # 지수 표기(1e3)
    if len(number) == 1:
        batchim = _DIGIT_BATCHIMS[int(number)]
    return _ALNUM[batchim]


def _last_piece(token: str) -> str:
    """대소문자가 섞인 토큰의 마지막 조각. 끝의 대문자 묶음이거나 마지막 대문자부터 끝까지다."""
    tail = token.rstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    if len(tail) < len(token):
        return token[len(tail) :]
    return token[max(len(token.rstrip("abcdefghijklmnopqrstuvwxyz")) - 1, 0) :]


def _is_spelled_out(token: str, low: str) -> bool:
    """글자 이름으로 읽는 토큰인가.

    모음 글자가 없으면 글자로 읽는다(HTML, css). 전부 대문자인 토큰은 세 글자 이하이거나
    자음 + R로 끝날 때 글자로 읽는다(API, GDPR). 그보다 긴 대문자 토큰은 대문자로 쓴 단어로 본다
    (NAVER, USER, NASA).
    """
    if not low.rstrip(_CONSONANTS):
        return True
    if token.isupper():
        return len(token) <= 3 or (low[-1] == "r" and low[-2] not in _VOWELS)
    return False


def _word_batchim(word: str) -> int:
    """소문자로 바꾼 영어 단어의 끝소리. 끝 글자와 그 앞의 몇 글자만 본다."""
    last = word[-1]
    if last == "l":
        return RIEUL
    if last in "mn":
        return OTHER
    before = word[-2:-1]
    if last == "e":
        return _silent_e_batchim(word, before)
    if last == "g":
        # 모음 + ng는 ㅇ 받침이다(string). y도 모음으로 센다. 그 밖의 g는 '그'다(blog)
        return OTHER if before == "n" and word[-3:-2] in ("a", "e", "i", "o", "u", "y") else NONE
    if last == "b":
        return OTHER if before == "m" else NONE  # comb는 '콤', 그 밖의 b는 '브'다(hub)
    if last in "ptkc":
        return _stop_batchim(word, last, before)
    return NONE


def _silent_e_batchim(word: str, before: str) -> int:
    """e로 끝나는 단어. e는 소리 나지 않고 그 앞의 글자가 정한다."""
    if len(word) < 3:
        return NONE  # me, be
    if before == "l":
        return RIEUL
    if before in "mn":
        return OTHER
    third = word[-3:-2]
    if before == "b" and third == "m":
        return OTHER  # mbe는 mb와 같다
    if before == "t" and third == "t" and word[-4:-3] in _VOWELS and len(word) > 3:
        return OTHER  # 모음 + tte는 ㅅ 받침이다(cigarette, roulette)
    return NONE


def _stop_batchim(word: str, last: str, before: str) -> int:
    """p, t, k, c로 끝나는 단어.

    모음 글자 하나 뒤에서는 받침이다(tip, chat, click, music). 자음 뒤(test, link)나 모음 글자
    둘 뒤(week, suit)에서는 '트', '크'처럼 읽어서 받침이 없다.
    """
    # 겹친 글자와 ck는 한 글자로 본다(app, butt, Slack)
    at = -3 if before == last or (last == "k" and before == "c") else -2
    vowel = word[at : at + 1]
    if vowel not in _VOWELS or not vowel:
        return NONE
    earlier = word[at - 1 : at]
    if earlier not in _VOWELS or not earlier:
        return OTHER
    # 모음 글자가 둘이어도 받침으로 읽는 꼴: 따로 소리 나는 ia·io(zodiac, patriot), ook(book),
    # foot(barefoot)
    if earlier == "i" and vowel in "ao":
        return OTHER
    if earlier == "o" and vowel == "o" and (last == "k" or word.endswith("foot")):
        return OTHER
    return NONE
