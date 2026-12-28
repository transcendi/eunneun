"""용례를 거르고 나누고 채점하는 도구. 지어낸 항목으로 검사한다. 용례의 낱말은 쓰지 않는다."""

import zipfile
from pathlib import Path

import kornorms_judge
import kornorms_split
import pytest


def row(no: int, korean: str, source: str, lang: str = "영어") -> dict[str, str]:
    return {"no": str(no), "korean": korean, "source": source, "lang": lang}


def test_filter_keeps_single_english_words_written_in_hangul() -> None:
    rows = [
        row(1, "가나", "Gana"),
        row(2, "다라", "Dara", "프랑스어"),  # 영어가 아니다
        row(3, "마바 사", "Maba Sa"),  # 한 단어가 아니다
        row(4, "마바(사)", "Maba"),  # 한글만으로 된 표기가 아니다
        row(5, "가나", "Mana"),  # 첫소리가 철자와 맞지 않는다. 영어식으로 읽은 표기가 아니다
        row(6, "나다/나더", "Nada"),  # 허용되는 다른 표기
        row(7, "에이비시", "ABC"),  # 대문자 약어는 첫소리를 보지 않는다
        row(8, "가나", "gana"),  # 표기가 같은 항목은 하나만 남긴다
    ]
    items = kornorms_split.filter_rows("place", rows, set())
    assert [(item["id"], item["word"], item["reading"], item["alt"]) for item in items] == [
        ("00031", "Gana", "가나", None),
        ("00036", "Nada", "나다", "나더"),
        ("00037", "ABC", "에이비시", None),
    ]
    assert [item["abbr"] for item in items] == [False, False, True]


def test_filter_keeps_the_seen_item_among_the_same_words() -> None:
    rows = [row(1, "가나", "Gana"), row(2, "가너", "gana")]
    assert [x["id"] for x in kornorms_split.filter_rows("place", rows, {"00032"})] == ["00032"]


def test_filter_reads_a_person_by_the_family_name() -> None:
    rows = [
        row(1, "가나, 다라", "Gana, Dara"),
        row(2, "다라 마바", "Dara Maba(Dara Mabason)"),
        row(3, "사아", "Saa: Some Acronym Again"),
    ]
    people = kornorms_split.filter_rows("person", rows, set())
    assert [(item["word"], item["reading"]) for item in people] == [("Gana", "가나")]
    # 일반 용어는 쌍점 앞의 약어만 쓴다
    terms = kornorms_split.filter_rows("term", rows[2:], set())
    assert [(item["word"], item["abbr"]) for item in terms] == [("Saa", True)]


def test_split_is_fixed_by_the_seed() -> None:
    ids = [f"0003{n}" for n in range(1500)]
    folds, dev = kornorms_split.split_ids("person", ids)
    assert kornorms_split.split_ids("person", list(reversed(ids))) == (folds, dev)
    assert list(folds) == ["person-1", "person-2", "person-3"]
    assert [len(fold) for fold in folds.values()] == [400, 400, 400]
    assert len(dev) == 300
    assert sorted([*dev, *(i for fold in folds.values() for i in fold)]) == sorted(ids)
    # 유형마다 따로 섞는다
    assert kornorms_split.split_ids("place", ids)[0]["place-1"] != folds["person-1"]


def test_split_puts_every_term_in_one_fold() -> None:
    folds, dev = kornorms_split.split_ids("term", ["00031", "00032"])
    assert (sorted(folds["term"]), dev) == (["00031", "00032"], [])


def test_split_needs_enough_items() -> None:
    with pytest.raises(SystemExit):
        kornorms_split.split_ids("person", [f"0003{n}" for n in range(1199)])


def test_read_rows_reads_shared_and_inline_strings(tmp_path: Path) -> None:
    namespace = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    strings = ["번호", "구분", "한글 표기", "원어 표기", "언어명", "가나", "영어"]
    shared = "".join(f"<si><t>{text}</t></si>" for text in strings)
    header = "".join(f'<c t="s"><v>{i}</v></c>' for i in range(5))
    body = (
        '<c><v>7</v></c><c t="inlineStr"><is><t>인명</t></is></c><c t="s"><v>5</v></c>'
        '<c t="inlineStr"><is><t> Gana\n</t></is></c><c t="s"><v>6</v></c>'
    )
    path = tmp_path / "rows.xlsx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("xl/sharedStrings.xml", f"<sst {namespace}>{shared}</sst>")
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f"<worksheet {namespace}><sheetData><row>{header}</row><row>{body}</row>"
            "</sheetData></worksheet>",
        )
    assert kornorms_split.read_rows(path) == [
        {"no": "7", "korean": "가나", "source": "Gana", "lang": "영어"}
    ]


@pytest.mark.parametrize(
    ("kind", "word", "reading", "alt", "expected"),
    [
        ("term", "책", "책", None, "맞음"),
        ("term", "책", "사과", None, "틀림"),
        ("term", "책", "사과", "책", "맞음"),
        ("term", "물", "책", None, "틀림"),  # 으로/로에서만 갈린다
        ("term", "東京", "도쿄", None, "고르지 않음"),
        # 지명의 한글 표기에 덧붙은 '섬'은 떼고 본다
        ("place", "사과", "사과섬", None, "맞음"),
        ("person", "사과", "사과섬", None, "틀림"),
    ],
)
def test_judge_scores_like_the_v2_scorer(
    kind: str, word: str, reading: str, alt: str | None, expected: str
) -> None:
    item = {"word": word, "reading": reading, "alt": alt}
    assert kornorms_judge.verdict(kind, item) == expected
