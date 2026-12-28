"""임포트가 무거운 표준 모듈을 불러오지 않는지 검사한다(Q3, I5)."""

import subprocess
import sys

import pytest

HEAVY = ("dataclasses", "decimal", "fractions", "inspect", "typing", "re", "importlib.resources")
# 문장 포맷에만 쓰므로 처음 format을 부를 때 불러온다
LAZY = ("string", "eunneun._format")
CALLS = "eunneun.attach('책', '은/는'), eunneun.pick(3, ('은', '는')), eunneun.judge('나')"


@pytest.mark.parametrize("statement", ["pass", CALLS], ids=["import", "call"])
def test_import_does_not_load_heavy_modules(statement: str) -> None:
    # pytest 프로세스에는 이미 불려 있으므로 새 프로세스에서 본다
    modules = HEAVY + LAZY
    code = f"import sys, eunneun; {statement}; print([m for m in {modules!r} if m in sys.modules])"
    result = subprocess.run(
        [sys.executable, "-W", "error", "-c", code], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


def test_format_does_not_load_what_it_does_not_need() -> None:
    code = (
        "import sys, eunneun; eunneun.format('{:은} {:,:을}', '책', 3); "
        "print([m for m in ('dataclasses', 'decimal', 'fractions', 'inspect', 'typing') "
        "if m in sys.modules])"
    )
    result = subprocess.run(
        [sys.executable, "-W", "error", "-X", "utf8", "-c", code], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


def test_lexicon_is_read_on_first_use() -> None:
    # 임포트할 때와 한글·숫자 앞말을 읽을 때는 예외 사전을 읽지 않는다
    code = (
        "import eunneun; from eunneun import _lexicon; "
        "eunneun.attach('책', '은/는'); eunneun.attach('2024', '은/는'); "
        "before = _lexicon._tables; eunneun.attach('Google', '은/는'); "
        "print(before is None, _lexicon._tables is not None)"
    )
    result = subprocess.run(
        [sys.executable, "-W", "error", "-c", code], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["True", "True"]
