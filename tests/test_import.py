"""임포트가 무거운 표준 모듈을 불러오지 않는지 검사한다(Q3, I5)."""

import subprocess
import sys

import pytest

HEAVY = ("dataclasses", "decimal", "fractions", "inspect", "typing")
CALLS = "eunneun.attach('책', '은/는'), eunneun.pick(3, ('은', '는')), eunneun.judge('나')"


@pytest.mark.parametrize("statement", ["pass", CALLS], ids=["import", "call"])
def test_import_does_not_load_heavy_modules(statement: str) -> None:
    # pytest 프로세스에는 이미 불려 있으므로 새 프로세스에서 본다
    code = f"import sys, eunneun; {statement}; print([m for m in {HEAVY!r} if m in sys.modules])"
    result = subprocess.run(
        [sys.executable, "-W", "error", "-c", code], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"
