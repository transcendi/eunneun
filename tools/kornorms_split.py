"""받아 둔 용례를 거르고, 2판에서 본 표본·개발용 풀·검증 폴드로 나눈다.

    uv run python tools/kornorms_fetch.py     # 먼저 받는다
    uv run python tools/kornorms_split.py

건수만 출력한다. 낱말과 발음은 출력하지 않고 `.local/kornorms/` 아래에만 쓴다(커밋하지 않는다).

- `items.json`: 2판에서 본 표본 420건. `vectors/v2/build_cases.py`가 읽는 용례 캐시다.
- `dev.json`: 개발용 풀(인명, 지명). 규칙과 사전은 이것과 이미 본 세트만 보고 만든다.
  검증 폴드에 있는 낱말은 유형이 달라도 넣지 않는다.
- `folds/*.json.gz`: 검증 폴드. 릴리스 판정 때 kornorms_judge.py로만 읽는다. 열어 보지 않는다.

나누는 방법: 2판에서 본 420건을 뺀 나머지를 고정 seed로 섞는다. 인명과 지명은 앞에서부터 400건씩
검증 폴드 셋을 만들고 나머지가 개발용이다. 일반 용어는 안 본 것 전부가 검증 폴드 하나다.
나눈 결과(항목 ID)는 `vectors/kornorms/folds.json`에 적어 커밋한다. 이 파일이 있으면 다시 섞지 않고
적힌 ID대로 나눈다. 용례가 나중에 늘거나 줄어도 폴드가 바뀌지 않게 하기 위해서다.

거르는 조건은 2판 표본을 만들 때와 같다. 언어명에 '영어'가 있고, 원어 표기가 공백 없는 로마자 한
단어이며, 한글 표기가 한글만으로 된 항목이다. 인명은 성만 쓴다. 표기가 같은 항목은 하나만 남기는데,
2판에서 본 항목을 먼저 남긴다.
"""

from __future__ import annotations

import gzip
import json
import random
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / ".local" / "kornorms"
RAW = LOCAL / "raw"
FOLD_DIR = LOCAL / "folds"
SEEN_IDS = ROOT / "vectors" / "v2" / "kornorms_ids.json"
FOLDS = ROOT / "vectors" / "kornorms" / "folds.json"
# 2판 표본의 원본. 있으면 새로 거른 결과가 이것과 같은 낱말·발음인지 확인한다
SEEN_SAMPLE = ROOT / ".local" / "probe" / "v2" / "sources" / "kornorms_sample.json"

KINDS = ("term", "person", "place")
SEED = 20261228
FOLD_SIZE = 400
FOLD_COUNT = 3

Item = dict[str, Any]

# ── 엑셀 읽기 ───────────────────────────────────────────────────────────────

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_COLUMNS = {"번호": "no", "한글 표기": "korean", "원어 표기": "source", "언어명": "lang"}


def _cell_text(cell: ElementTree.Element, shared: list[str]) -> str:
    kind = cell.get("t")
    if kind == "inlineStr":
        return "".join(node.text or "" for node in cell.iter(_NS + "t"))
    value = cell.findtext(_NS + "v") or ""
    return shared[int(value)] if kind == "s" else value


def read_rows(path: Path) -> list[dict[str, str]]:
    """xlsx의 첫 시트를 머리 행의 이름으로 읽는다. 표준 라이브러리만 쓴다."""
    with zipfile.ZipFile(path) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            strings = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
            shared = [
                "".join(node.text or "" for node in item.iter(_NS + "t"))
                for item in strings.findall(_NS + "si")
            ]
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    table = [
        [_cell_text(cell, shared) for cell in row.findall(_NS + "c")]
        for row in sheet.iter(_NS + "row")
    ]
    header = table[0]
    missing = [name for name in _COLUMNS if name not in header]
    if missing:
        raise SystemExit(f"{path.name}: 머리 행에 없는 열 {missing}")
    index = {key: header.index(name) for name, key in _COLUMNS.items()}
    if any(len(row) != len(header) for row in table):
        raise SystemExit(f"{path.name}: 열 수가 머리 행과 다른 행이 있다")
    clean = re.compile(r"\s+")
    return [{key: clean.sub(" ", row[i]).strip() for key, i in index.items()} for row in table[1:]]


# ── 거르기 ──────────────────────────────────────────────────────────────────
# 조건은 2판 표본을 만든 거르기 스크립트와 같다

_CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
# 원어의 첫 글자 → 한글 표기의 첫소리로 올 수 있는 것. 영어식으로 읽은 표기만 남긴다
_INITIALS = {
    **dict.fromkeys("aeiouy", "ㅇ"),
    "w": "ㅇㄹ",
    "h": "ㅎㅇ",
    "b": "ㅂ",
    "c": "ㅋㅅㅊ",
    "d": "ㄷ",
    "f": "ㅍ",
    "g": "ㄱㅈ",
    "j": "ㅈㅇㅎ",
    "k": "ㅋㄴ",
    "l": "ㄹ",
    "m": "ㅁ",
    "n": "ㄴ",
    "p": "ㅍㅅㄴ",
    "q": "ㅋ",
    "r": "ㄹ",
    "s": "ㅅㅆㅈ",
    "t": "ㅌㅅㅊ",
    "v": "ㅂ",
    "x": "ㅈㅅㅇ",
    "z": "ㅈ",
}
_SOURCE = re.compile(r"^[A-Za-z][A-Za-z'’.\-]*$")
_PARENTHESES = re.compile(r"\(.*?\)")


def _is_hangul(text: str) -> bool:
    return bool(text) and all("가" <= char <= "힣" for char in text)


def _initial_matches(source: str, korean: str) -> bool:
    allowed = _INITIALS.get(source[0].lower())
    return allowed is not None and _CHOSEONG[(ord(korean[0]) - 0xAC00) // 588] in allowed


def filter_rows(kind: str, rows: list[dict[str, str]], seen: set[str]) -> list[Item]:
    items: list[Item] = []
    for row in rows:
        if "영어" not in row["lang"]:
            continue
        source, korean = row["source"], row["korean"]
        abbreviation = False
        if kind == "term" and ":" in source:
            source = source.split(":")[0].strip()
            abbreviation = True
        if kind == "person":
            korean = korean.split(",")[0].strip()
            source = _PARENTHESES.sub("", source).strip()
            if "," in source:
                source = source.split(",")[0].strip()
            else:
                source = source.split()[-1] if source.split() else ""
        if not _SOURCE.match(source):
            continue
        readings = [reading.strip() for reading in korean.split("/")]
        if not all(_is_hangul(reading) for reading in readings):
            continue
        spelled = source.isupper() and len(source) <= 6
        if not spelled and not _initial_matches(source, readings[0]):
            continue
        items.append(
            {
                "id": "0003" + row["no"],
                "word": source,
                "reading": readings[0],
                "alt": readings[1] if len(readings) > 1 else None,
                "abbr": spelled or abbreviation,
            }
        )
    # 표기가 같은 항목은 하나만 남긴다. 2판에서 본 항목이 먼저다
    items.sort(key=lambda item: item["id"] not in seen)
    kept: dict[str, Item] = {}
    for item in items:
        kept.setdefault(item["word"].lower(), item)
    return list(kept.values())


# ── 나누기 ──────────────────────────────────────────────────────────────────


def fold_names(kind: str) -> list[str]:
    return ["term"] if kind == "term" else [f"{kind}-{n}" for n in range(1, FOLD_COUNT + 1)]


def split_ids(kind: str, ids: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    """(검증 폴드별 ID, 개발용 ID). 정렬한 ID를 고정 seed로 섞어 앞에서부터 자른다."""
    ids = sorted(ids)
    random.Random(f"{SEED}:{kind}").shuffle(ids)
    if kind == "term":
        return {"term": ids}, []
    names = fold_names(kind)
    if len(ids) < FOLD_SIZE * len(names):
        raise SystemExit(f"{kind}: 검증 폴드 {len(names)}개를 채울 수 없다({len(ids)}건)")
    folds = {name: ids[i * FOLD_SIZE : (i + 1) * FOLD_SIZE] for i, name in enumerate(names)}
    return folds, ids[FOLD_SIZE * len(names) :]


def _check_seen_sample(kind: str, items: list[Item]) -> None:
    sample = json.loads(SEEN_SAMPLE.read_text(encoding="utf-8"))["items"][kind]
    fields = ("id", "word", "reading", "alt")
    same = sum(
        [got[f] for f in fields] == [want[f] for f in fields]
        for got, want in zip(items, sample, strict=True)
    )
    print(f"  2판 표본과 낱말·발음이 같은 항목 {same}/{len(sample)}")
    if same != len(sample):
        raise SystemExit(f"{kind}: 새로 거른 결과가 2판 표본과 다르다")


def _write_json(path: Path, data: object, *, compress: bool = False) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=0) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    if compress:
        # 검증 폴드는 검색이나 편집기에서 실수로 내용이 보이지 않도록 압축해 둔다
        path.write_bytes(gzip.compress(text.encode("utf-8"), mtime=0))
    else:
        path.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    seen_ids: dict[str, list[str]] = json.loads(SEEN_IDS.read_text(encoding="utf-8"))
    fixed: dict[str, Any] | None = None
    if FOLDS.exists():
        fixed = json.loads(FOLDS.read_text(encoding="utf-8"))
    by_id: dict[str, dict[str, Item]] = {}
    folds: dict[str, list[str]] = {}
    dev: dict[str, list[str]] = {}
    held: dict[str, list[str]] = {}
    for kind in KINDS:
        rows = read_rows(RAW / f"{kind}.xlsx")
        seen = seen_ids[f"kn_{kind}"]
        items = filter_rows(kind, rows, set(seen))
        by_id[kind] = {item["id"]: item for item in items}
        print(f"{kind}: 받은 항목 {len(rows)}, 거른 뒤 {len(items)}, 2판에서 본 표본 {len(seen)}")
        missing = [i for i in seen if i not in by_id[kind]]
        if missing:
            raise SystemExit(f"{kind}: 2판 표본의 항목 {len(missing)}건이 거른 결과에 없다")
        if SEEN_SAMPLE.exists():
            _check_seen_sample(kind, [by_id[kind][i] for i in seen])
        rest = [i for i in by_id[kind] if i not in set(seen)]
        if fixed is None:
            kind_folds, dev[kind] = split_ids(kind, rest)
        else:
            kind_folds = {name: fixed["folds"][name] for name in fold_names(kind)}
            dev[kind] = fixed["dev"].get(kind, [])
            held[kind] = fixed["held"].get(kind, [])
            placed = {i for ids in kind_folds.values() for i in ids} | {*dev[kind], *held[kind]}
            gone = len(placed - set(rest))
            print(f"  정의에 없는 새 항목 {len(set(rest) - placed)}, 사라진 항목 {gone}")
        folds.update(kind_folds)
    if fixed is None:
        # 검증 폴드의 낱말이 다른 유형의 개발용 풀에도 있으면(성이면서 지명인 말) 개발용에서 뺀다.
        # 개발용 풀을 읽는 것이 검증 폴드의 내용을 보는 일이 되지 않게 한다
        in_folds = {
            by_id[name.split("-")[0]][i]["word"].lower() for name, ids in folds.items() for i in ids
        }
        for kind, ids in dev.items():
            held[kind] = [i for i in ids if by_id[kind][i]["word"].lower() in in_folds]
            dev[kind] = [i for i in ids if by_id[kind][i]["word"].lower() not in in_folds]
    for name, ids in folds.items():
        pool = by_id[name.split("-")[0]]
        items = [pool[i] for i in ids if i in pool]
        _write_json(FOLD_DIR / f"{name}.json.gz", items, compress=True)
        print(f"검증 폴드 {name}: {len(ids)}")
    for kind in KINDS[1:]:
        print(
            f"개발용 풀 {kind}: {len(dev[kind])}, 검증 폴드와 낱말이 겹쳐 뺀 것 {len(held[kind])}"
        )
    seen_items = {kind: [by_id[kind][i] for i in seen_ids[f"kn_{kind}"]] for kind in KINDS}
    _write_json(LOCAL / "items.json", {"items": seen_items})
    _write_json(
        LOCAL / "dev.json",
        {kind: [by_id[kind][i] for i in dev[kind] if i in by_id[kind]] for kind in KINDS[1:]},
    )
    if fixed is None:
        definition = {
            "_doc": (
                "국립국어원 외래어 표기 용례(영어)를 나눈 결과. 항목 ID만 적는다. 낱말과 발음은 "
                "적지 않는다. tools/kornorms_split.py가 만든다. folds는 검증 폴드, dev는 개발용 "
                "풀, held는 검증 폴드와 낱말이 겹쳐 개발용에서 뺀 항목이다."
            ),
            "seed": SEED,
            "fold_size": FOLD_SIZE,
            "folds": folds,
            "dev": {kind: dev[kind] for kind in KINDS[1:]},
            "held": {kind: held[kind] for kind in KINDS[1:]},
        }
        _write_json(FOLDS, definition)
        print(f"{FOLDS.relative_to(ROOT)}를 만들었다(seed {SEED})")


if __name__ == "__main__":
    main()
