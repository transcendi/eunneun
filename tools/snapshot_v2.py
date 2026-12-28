"""2판 벡터(용례를 뺀 716개)의 항목별 판정과 등급을 커밋한 기준 파일과 비교한다.

문장 단위 70개는 기준 파일에 적지 않는다. 기본 설정에서 하나라도 틀리면 실패다.

    uv run python tools/snapshot_v2.py            # 비교. 나빠진 것이 있으면 종료 코드가 1이다
    uv run python tools/snapshot_v2.py --update   # 기준 파일을 지금 결과로 다시 만든다

채점은 vectors/v2/score.py를, 호출과 입력 준비는 vectors/v2/collect_py.py를 불러 쓴다.
기준 파일은 출력이 달라지는 변경을 의도했을 때만 같은 커밋에서 다시 만든다.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any, NamedTuple

from eunneun import Eunneun

ROOT = Path(__file__).resolve().parent.parent
VECTORS = ROOT / "vectors" / "v2"
BASELINE = ROOT / "tests" / "snapshots" / "v2.json"

# 기본 설정, 추정을 끈 설정, 기대 발음을 주입한 설정
SETTINGS = ("default", "no_estimate", "given_reading")

RIGHT, NOT_CHOSEN, WRONG = "맞음", "고르지 않음", "틀림"
# 좋은 것부터 적는다
TIERS = (RIGHT, NOT_CHOSEN, WRONG)
GRADES = ("certain", "estimated", "unknown")
# score.py의 판정 → 세 단계
_TIER_BY_VERDICT = {
    "pass": RIGHT,
    "pass_alt": RIGHT,
    "fallback": NOT_CHOSEN,
    "refuse": NOT_CHOSEN,
    "unsupported": NOT_CHOSEN,
    "fail": WRONG,
    "other": WRONG,
    "error": WRONG,
}


class Outcome(NamedTuple):
    verdict: str
    grade: str

    @property
    def tier(self) -> str:
        return _TIER_BY_VERDICT[self.verdict]


class Item(NamedTuple):
    cat: str
    word: str
    outcomes: dict[str, Outcome]


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"vectors_v2_{name}", VECTORS / f"{name}.py")
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


collect = _load("collect_py")
score = _load("score")


def load_cases() -> dict[str, Any]:
    cases: dict[str, Any] = json.loads((VECTORS / "cases.json").read_text(encoding="utf-8"))
    return cases


def _instance(setting: str) -> Eunneun:
    return Eunneun(estimate=False) if setting == "no_estimate" else Eunneun()


def render(ko: Eunneun, segments: list[tuple[str, Any]]) -> str:
    """문장 항목의 조각(`t` 글자, `v` 값, `j` 조사)을 포맷 문자열로 옮겨 `format`에 넘긴다.

    값 바로 뒤의 조사는 `{0:은/는}`, 그렇지 않은 조사 자리는 `{~:은/는}`으로 적는다. 글자 조각은
    중괄호만 이스케이프한다.
    """
    template: list[str] = []
    values: list[Any] = []
    after_value = False
    for kind, content in segments:
        if kind == "t":
            template.append(content.replace("{", "{{").replace("}", "}}"))
        elif kind == "v":
            template.append(f"{{{len(values)}}}")
            values.append(content)
        elif after_value:
            template[-1] = f"{{{len(values) - 1}:{content}}}"
        else:
            template.append(f"{{~:{content}}}")
        after_value = kind == "v"
    return ko.format("".join(template), *values)


def score_setting(setting: str, cases: dict[str, Any]) -> dict[str, Any]:
    """한 설정으로 2판 전체를 돌려 score.py로 채점한 결과."""
    ko = _instance(setting)
    call: Callable[..., dict[str, str]] = collect.call
    pairs = [pair["key"] for pair in cases["pairs"]]
    words: list[Any] = []
    undefined: list[Any] = []
    for row in cases["words"]:
        word = collect.real_word(row)
        # 정답이 없는 입력에는 기대 발음도 없다
        reading = row[2] if setting == "given_reading" else None

        def attach(josa: str, word: str = word, reading: str | None = reading) -> str:
            return ko.attach(word, josa, reading=reading)

        (undefined if row[0] == "undefined" else words).append([call(attach, k) for k in pairs])
    by_batchim = cases["coverage_words"]
    coverage_words = [by_batchim["none"], by_batchim["other"], by_batchim["rieul"]]
    raw = {
        "name": f"py-eunneun ({setting})",
        "lang": "python",
        "words": words,
        "undefined": undefined,
        "coverage": [
            [call(ko.attach, w, c["key"]) for w in coverage_words] for c in cases["coverage"]
        ],
        "invariant": [
            [call(ko.attach, w, josa) for w in cases["invariant_words"]]
            for josa in cases["invariant"]
        ],
        "irregular": [call(ko.attach, c["word"], c["pair"]) for c in cases["irregular"]],
        "notation": [call(ko.attach, c["word"], c["spec"]) for c in cases["notation"]],
        "sentence": [call(render, ko, c["segments"]) for c in cases["sentence"]],
    }
    scored: dict[str, Any] = score.score(raw, cases)
    return scored


def _grades(setting: str, cases: dict[str, Any]) -> list[str]:
    ko = _instance(setting)
    return [
        ko.judge(
            collect.real_word(row), reading=row[2] if setting == "given_reading" else None
        ).grade.value
        for row in cases["words"]
        if row[0] != "undefined"
    ]


def build_items(scored: dict[str, dict[str, Any]], cases: dict[str, Any]) -> list[Item]:
    """설정별 채점 결과를 항목별 판정과 등급으로 모은다. 판정은 기본 5쌍 중 가장 나쁜 것이다."""
    rows = [row for row in cases["words"] if row[0] != "undefined"]
    items = [Item(row[0], row[1], {}) for row in rows]
    for setting in SETTINGS:
        for item, result, grade in zip(
            items, scored[setting]["words"], _grades(setting, cases), strict=True
        ):
            item.outcomes[setting] = Outcome(result["verdict"], grade)
    return items


def compare(baseline: list[Item], current: list[Item]) -> list[str]:
    """기준보다 나빠진 점을 돌려준다. 비어 있으면 통과다."""
    if [item[:2] for item in baseline] != [item[:2] for item in current]:
        return ["기준 파일과 벡터의 항목이 다르다. --update로 기준 파일을 다시 만든다"]
    problems: list[str] = []
    for setting in SETTINGS:
        before = sum(item.outcomes[setting].tier == WRONG for item in baseline)
        after = sum(item.outcomes[setting].tier == WRONG for item in current)
        if after > before:
            problems.append(f"[{setting}] 틀림이 늘었다: {before} → {after}")
    for old_item, new_item in zip(baseline, current, strict=True):
        for setting in SETTINGS:
            old, new = old_item.outcomes[setting], new_item.outcomes[setting]
            where = f"[{setting}] {new_item.cat} {new_item.word!r}"
            if TIERS.index(new.tier) > TIERS.index(old.tier):
                problems.append(f"{where}: 판정이 나빠졌다: {old.verdict} → {new.verdict}")
            if GRADES.index(new.grade) > GRADES.index(old.grade):
                problems.append(f"{where}: 등급이 내려갔다: {old.grade} → {new.grade}")
            if new.grade == "certain" and new.tier == WRONG:
                problems.append(f"{where}: 확실 등급인데 틀렸다: {new.verdict}")
    return problems


def sentence_problems(scored: dict[str, dict[str, Any]]) -> list[str]:
    """기본 설정에서 틀린 문장."""
    return [
        f"[default] 문장 {x['id']} ({x['kind']}): {x['out']!r}, 기대 {x['expect']!r}"
        for x in scored["default"]["sentence"]
        if not x["ok"]
    ]


def read_baseline(path: Path = BASELINE) -> list[Item]:
    rows: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    return [
        Item(row["cat"], row["word"], {setting: Outcome(*row[setting]) for setting in SETTINGS})
        for row in rows
    ]


def write_baseline(items: list[Item], path: Path = BASELINE) -> None:
    # 달라진 항목이 리뷰에서 바로 보이도록 한 줄에 한 항목씩 적는다
    lines = [
        json.dumps({"cat": item.cat, "word": item.word, **item.outcomes}, ensure_ascii=False)
        for item in items
    ]
    path.parent.mkdir(exist_ok=True)
    path.write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8", newline="\n")


def main() -> int:
    if sys.argv[1:] not in ([], ["--update"]):
        print(__doc__)
        return 2
    cases = load_cases()
    scored = {setting: score_setting(setting, cases) for setting in SETTINGS}
    items = build_items(scored, cases)
    for setting in SETTINGS:
        tiers = [item.outcomes[setting].tier for item in items]
        sentences = [x["ok"] for x in scored[setting]["sentence"]]
        print(
            setting,
            ", ".join(f"{tier} {tiers.count(tier)}" for tier in TIERS),
            f"/ 문장 {sum(sentences)}/{len(sentences)}",
        )
    problems = compare(read_baseline(), items) if BASELINE.exists() else []
    problems += sentence_problems(scored)
    for problem in problems:
        print(problem)
    if sys.argv[1:] == ["--update"]:
        write_baseline(items)
        print(f"{BASELINE.relative_to(ROOT)}를 다시 만들었다")
        return 0
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
