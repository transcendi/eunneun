"""2판 벡터의 결과가 커밋한 기준 파일보다 나빠지지 않았는지 검사한다.

기준 파일을 다시 만드는 명령은 `uv run python tools/snapshot_v2.py --update`다.
"""

from typing import Any

import pytest
import snapshot_v2
from snapshot_v2 import SETTINGS, Item, Outcome, build_items, compare

CASES = snapshot_v2.load_cases()


@pytest.fixture(scope="module")
def scored() -> dict[str, dict[str, Any]]:
    return {setting: snapshot_v2.score_setting(setting, CASES) for setting in SETTINGS}


def test_no_item_is_worse_than_baseline(scored: dict[str, dict[str, Any]]) -> None:
    problems = compare(snapshot_v2.read_baseline(), build_items(scored, CASES))
    assert not problems, "\n".join(problems)


def test_nothing_is_wrong_without_estimates(scored: dict[str, dict[str, Any]]) -> None:
    total = scored["no_estimate"]["total"]
    assert (total["fail"], total["other"], total["error"]) == (0, 0, 0)


def test_every_item_passes_when_the_reading_is_given(scored: dict[str, dict[str, Any]]) -> None:
    result = scored["given_reading"]
    assert result["n"] == 716
    assert result["total"]["pass"] == 716


@pytest.mark.parametrize(("cat", "count"), [("hangul", 18), ("number", 49)])
@pytest.mark.parametrize("setting", SETTINGS)
def test_categories_that_are_all_right(
    scored: dict[str, dict[str, Any]], setting: str, cat: str, count: int
) -> None:
    # 추정을 끄면 읽는 법이 갈리는 $100(달러, 불)과 10kg(킬로그램, 킬로)만 병기로 바뀐다
    rows = [x for x in scored[setting]["words"] if x["cat"] == cat]
    wrong = [x["word"] for x in rows if x["verdict"] not in ("pass", "pass_alt")]
    assert len(rows) == count
    assert wrong == (["$100", "10kg"] if (setting, cat) == ("no_estimate", "number") else [])


def test_wrapping_does_not_change_the_josa(scored: dict[str, dict[str, Any]]) -> None:
    for setting in SETTINGS:
        assert all(same == n for same, n in scored[setting]["wrap_invariance"].values())
    hangul = [
        x["verdict"]
        for x in scored["default"]["words"]
        if x["cat"] == "wrap" and x["meta"]["base"] in ("사과", "책", "물")
    ]
    assert hangul == ["pass"] * 75


def test_single_jamo_is_read_by_its_name(scored: dict[str, dict[str, Any]]) -> None:
    verdicts = {x["word"]: x["verdict"] for x in scored["default"]["words"]}
    assert [verdicts[jamo] for jamo in "ㄱㄴㄹㅎㅏㅣ"] == ["pass"] * 6


def test_certain_answers_are_never_wrong(scored: dict[str, dict[str, Any]]) -> None:
    for item in build_items(scored, CASES):
        for setting, outcome in item.outcomes.items():
            assert outcome.grade != "certain" or outcome.tier == snapshot_v2.RIGHT, (setting, item)


@pytest.mark.parametrize("setting", SETTINGS)
def test_josa_sections(scored: dict[str, dict[str, Any]], setting: str) -> None:
    result = scored[setting]
    assert len(result["coverage"]["ok"]) == len(CASES["coverage"]) == 39, result["coverage"]
    assert len(CASES["invariant_words"]) == 5
    assert len(result["invariant"]["ok"]) == len(CASES["invariant"]) == 14, result["invariant"]
    assert [x["kind"] for x in result["irregular"]] == ["불규칙형"] * 4
    assert [x["ok"] for x in result["notation"]] == [True] * 32


SENTENCE_KINDS = {
    **{"basic": 8, "compound": 8, "no_josa": 16, "boundary": 8, "reading": 4},
    **{"type": 4, "keep": 4, "value": 12, "markup": 6},
}


@pytest.mark.parametrize("kind", SENTENCE_KINDS)
def test_sentences(scored: dict[str, dict[str, Any]], kind: str) -> None:
    assert snapshot_v2.sentence_problems(scored) == []
    rows = [x for x in scored["default"]["sentence"] if x["kind"] == kind]
    # score.py는 NFC로 맞춰 비교하고 출력을 repr의 따옴표를 뗀 모양으로 싣는다. 글자까지 같은지 본다
    wrong = [x for x in rows if not x["ok"] or x["out"] != repr(x["expect"])[1:-1]]
    assert (len(rows), wrong) == (SENTENCE_KINDS[kind], [])


def test_all_sentences_are_covered() -> None:
    assert sum(SENTENCE_KINDS.values()) == len(CASES["sentence"]) == 70


def test_sentences_without_estimates_write_both_forms(scored: dict[str, dict[str, Any]]) -> None:
    # 추정을 끄면 영어와 약어로 끝나는 문장 넷만 병기로 바뀐다
    rows = [x for x in scored["no_estimate"]["sentence"] if not x["own"]]
    assert [x["out"] for x in rows] == [
        *("Google을(를) 검색했다", "Java을(를) 배웠다"),
        *("R&D이(가) 중요하다", "A&M이(가) 유명하다"),
    ]


@pytest.mark.parametrize("setting", SETTINGS)
def test_output_is_the_input_plus_josa(scored: dict[str, dict[str, Any]], setting: str) -> None:
    assert scored[setting]["output_state"] == {"nfc": 0, "inserted": 0, "altered": 0}


@pytest.mark.parametrize("setting", SETTINGS)
def test_words_without_an_answer_do_not_crash(
    scored: dict[str, dict[str, Any]], setting: str
) -> None:
    undefined = scored[setting]["undefined"]
    assert len(undefined) == 8
    both = ["은(는)", "이(가)", "을(를)", "과(와)", "(으)로"]
    for item in undefined:
        # score.py는 출력을 repr의 따옴표를 뗀 모양으로 싣는다
        assert item["out"] == [repr(item["word"] + form)[1:-1] for form in both]


# ── 비교 함수가 플랜 6.2절의 네 가지를 잡아내는가 ───────────────────────────


def _item(word: str, verdict: str, grade: str) -> Item:
    return Item("hangul", word, {setting: Outcome(verdict, grade) for setting in SETTINGS})


def test_compare_accepts_same_and_better_results() -> None:
    old = [_item("가", "fallback", "unknown"), _item("나", "pass", "estimated")]
    new = [_item("가", "pass", "estimated"), _item("나", "pass_alt", "certain")]
    assert compare(old, old) == []
    assert compare(old, new) == []


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (("fallback", "unknown"), ("fail", "estimated"), "틀림이 늘었다: 0 → 1"),
        (("pass", "estimated"), ("fallback", "estimated"), "판정이 나빠졌다: pass → fallback"),
        (("fallback", "unknown"), ("error", "unknown"), "판정이 나빠졌다: fallback → error"),
        (("pass", "certain"), ("pass", "estimated"), "등급이 내려갔다: certain → estimated"),
        (("pass", "estimated"), ("pass", "unknown"), "등급이 내려갔다: estimated → unknown"),
        # 기준에서 이미 틀렸더라도 확실 등급의 틀림은 언제나 실패다
        (("fail", "certain"), ("fail", "certain"), "확실 등급인데 틀렸다: fail"),
    ],
)
def test_compare_reports_regressions(
    old: tuple[str, str], new: tuple[str, str], message: str
) -> None:
    problems = compare([_item("가", *old)], [_item("가", *new)])
    assert any(message in problem for problem in problems), problems


def test_compare_counts_wrong_items_even_if_others_improve() -> None:
    old = [_item("가", "fail", "estimated"), _item("나", "pass", "estimated")]
    new = [_item("가", "pass", "estimated"), _item("나", "fail", "estimated")]
    problems = compare(old, new)
    assert not any("틀림이 늘었다" in problem for problem in problems)
    assert any("판정이 나빠졌다: pass → fail" in problem for problem in problems)


def test_compare_rejects_a_different_item_list() -> None:
    items = [_item("가", "pass", "certain")]
    assert compare(items, [*items, _item("나", "pass", "certain")])
