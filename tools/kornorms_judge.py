"""용례 풀 하나를 기본 설정으로 읽어 유형별 정답률과 틀림 수만 출력한다.

    uv run python tools/kornorms_judge.py seen        # 2판에서 본 표본 420건
    uv run python tools/kornorms_judge.py dev         # 개발용 풀
    uv run python tools/kornorms_judge.py fold 1      # 검증 폴드 1. 릴리스 판정 때만 돌린다

낱말은 출력하지 않는다. 검증 폴드는 한 번씩만 쓴다. 돌린 폴드는 `.local/kornorms/judged.json`에
적어 두고, 이미 돌린 폴드는 `--again`을 줘야 다시 돈다. 틀린 낱말을 들여다본 폴드는 개발용으로
내린다. 일반 용어 폴드는 하나뿐이라 처음 돌린 뒤로는 참고값이다.

채점은 2판 채점기와 같다. 기본 조사 다섯 쌍에서 고른 형태가 모두 기대 발음(또는 허용되는 다른
발음)의 형태와 같아야 맞음이다. 지명의 한글 표기에 덧붙은 '섬'은 2판 세트처럼 떼고 본다.
"""

from __future__ import annotations

import gzip
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from eunneun import Batchim, judge

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / ".local" / "kornorms"
LOG = LOCAL / "judged.json"
KINDS = ("term", "person", "place")
KIND_NAMES = {"term": "일반 용어", "person": "인명", "place": "지명"}
PASS_RATE = 97.0

# 끝소리 → 은/는, 이/가, 을/를, 과/와, 으로/로에서 고르는 형태
_FORMS = {
    Batchim.NONE: ("는", "가", "를", "와", "로"),
    Batchim.RIEUL: ("은", "이", "을", "과", "로"),
    Batchim.OTHER: ("은", "이", "을", "과", "으로"),
}

Item = dict[str, Any]


def _batchim_of(reading: str) -> Batchim:
    index = (ord(reading[-1]) - 0xAC00) % 28
    return Batchim.NONE if index == 0 else Batchim.RIEUL if index == 8 else Batchim.OTHER


def verdict(kind: str, item: Item) -> str:
    """'맞음', '고르지 않음', '틀림' 중 하나."""
    word, reading = item["word"], item["reading"]
    if kind == "place" and reading.endswith("섬") and not word.lower().endswith("m"):
        reading = reading[:-1]
    batchim = judge(word).batchim
    if batchim is Batchim.UNKNOWN:
        return "고르지 않음"
    accepted = [_FORMS[_batchim_of(reading)]]
    if item["alt"]:
        accepted.append(_FORMS[_batchim_of(item["alt"])])
    chosen = _FORMS[batchim]
    right = all(form in [forms[i] for forms in accepted] for i, form in enumerate(chosen))
    return "맞음" if right else "틀림"


def report(pools: dict[str, list[Item]]) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {}
    for kind, items in pools.items():
        tally = {"맞음": 0, "고르지 않음": 0, "틀림": 0}
        for item in items:
            tally[verdict(kind, item)] += 1
        counts[kind] = tally
        total = len(items)
        rate = 100 * tally["맞음"] / total if total else 0.0
        print(
            f"{KIND_NAMES[kind]}: {total}건, 맞음 {tally['맞음']}, "
            f"고르지 않음 {tally['고르지 않음']}, 틀림 {tally['틀림']}, 정답률 {rate:.1f}%"
            f"{'' if rate >= PASS_RATE else f' ({PASS_RATE:.0f}% 미만)'}"
        )
    return counts


def _load_fold(name: str) -> list[Item]:
    items: list[Item] = json.loads(
        gzip.decompress((LOCAL / "folds" / f"{name}.json.gz").read_bytes())
    )
    return items


def main() -> int:
    args = sys.argv[1:]
    again = "--again" in args
    args = [arg for arg in args if arg != "--again"]
    if args == ["seen"]:
        report(json.loads((LOCAL / "items.json").read_text(encoding="utf-8"))["items"])
    elif args == ["dev"]:
        report(json.loads((LOCAL / "dev.json").read_text(encoding="utf-8")))
    elif len(args) == 2 and args[0] == "fold" and args[1] in ("1", "2", "3"):
        names = {"term": "term", "person": f"person-{args[1]}", "place": f"place-{args[1]}"}
        log: list[dict[str, Any]] = (
            json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []
        )
        used = {name for entry in log for name in entry["folds"]}
        reused = sorted(used & set(names.values()) - {"term"})
        if reused and not again:
            print(f"이미 돌린 폴드다: {', '.join(reused)}. 다시 돌리려면 --again을 준다")
            return 2
        if "term" in used:
            print("일반 용어 폴드는 이미 돌린 적이 있다. 이번 수치는 참고값이다")
        counts = report({kind: _load_fold(name) for kind, name in names.items()})
        log.append({"date": date.today().isoformat(), "folds": names, "counts": counts})
        LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
