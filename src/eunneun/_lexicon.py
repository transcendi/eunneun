"""예외 사전. 철자 규칙이 틀리는 말의 발음을 패키지 안의 데이터 파일에서 읽는다.

파일은 처음 쓸 때 한 번 읽는다. 임포트할 때는 읽지 않는다. 규칙은 모른다.
"""

from __future__ import annotations

from os.path import dirname, join

from ._hangul import hangul_final
from ._types import Grade, Source, Verdict

# 한 줄에 낱말, 한글 발음, 메모를 공백으로 띄워 적는다. #으로 시작하는 줄은 설명이다
PATH = join(dirname(__file__), "lexicon.txt")

# (대문자가 든 키 → 판정, 소문자 키 → 판정). 읽기 전에는 None이다
_tables: tuple[dict[str, Verdict], dict[str, Verdict]] | None = None


def read_entries() -> list[tuple[str, str, str]]:
    """사전 파일의 (낱말, 발음, 메모) 목록."""
    entries: list[tuple[str, str, str]] = []
    with open(PATH, encoding="utf-8") as file:
        for line in file:
            if line.strip() and not line.startswith("#"):
                word, reading, *memo = line.split(None, 2)
                entries.append((word, reading, memo[0].strip() if memo else ""))
    return entries


def _load() -> tuple[dict[str, Verdict], dict[str, Verdict]]:
    global _tables
    exact: dict[str, Verdict] = {}
    folded: dict[str, Verdict] = {}
    for word, reading, _ in read_entries():
        table = folded if word == word.lower() else exact
        table[word] = (hangul_final(reading), Grade.CERTAIN, Source.DICTIONARY)
    # 여러 스레드가 함께 처음 읽어도 같은 내용이 만들어진다. 다 만든 뒤에 한 번에 바꾼다
    _tables = exact, folded
    return _tables


def lookup(token: str, low: str) -> Verdict | None:
    """영어 토큰의 판정. `low`는 소문자로 바꾼 토큰이다. 사전에 없으면 None.

    소문자로 적은 키는 대소문자를 가리지 않고 맞추고, 대문자가 든 키는 그대로일 때만 맞춘다
    (`IT`와 `it`, `GET`과 `get`).
    """
    exact, folded = _tables or _load()
    if token != low:
        found = exact.get(token)
        if found is not None:
            return found
    return folded.get(low)
