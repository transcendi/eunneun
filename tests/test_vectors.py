"""2판 테스트 벡터가 저장소에 두기로 한 모양인지 검사한다."""

import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

VECTORS = Path(__file__).resolve().parent.parent / "vectors"
CASES = VECTORS / "v2" / "cases.json"


def test_committed_cases_leave_out_kornorms() -> None:
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    counts: Counter[str] = Counter(row[0] for row in cases["words"])
    assert not {"kn_term", "kn_person", "kn_place"} & set(counts)
    assert counts["undefined"] == 8
    assert sum(counts.values()) == 716 + 8


def test_build_cases_reproduces_committed_file(tmp_path: Path) -> None:
    # 저장소 밖으로 복사해 돌리면 로컬에 용례 캐시가 있어도 716개 구성이 나온다
    shutil.copytree(VECTORS, tmp_path / "vectors")
    built = tmp_path / "vectors" / "v2" / "cases.json"
    built.unlink()
    script = tmp_path / "vectors" / "v2" / "build_cases.py"
    subprocess.run([sys.executable, str(script)], check=True, capture_output=True)
    assert built.read_bytes() == CASES.read_bytes()
