"""임포트가 무거운 표준 모듈을 불러오지 않는지 검사한다(Q3, I5)."""

import json
import subprocess
import sys

import pytest

HEAVY = (
    *("dataclasses", "decimal", "fractions", "inspect", "typing", "re", "importlib.resources"),
    "eunneun.typing",
)
# 문장 포맷에만 쓰므로 처음 format을 부를 때 불러온다
LAZY = ("string", "eunneun._format")
CALLS = "eunneun.attach('책', '은/는'), eunneun.pick(3, ('은', '는')), eunneun.judge('나')"


@pytest.mark.parametrize("statement", ["pass", CALLS], ids=["import", "call"])
def test_import_does_not_load_heavy_modules(statement: str) -> None:
    # pytest 프로세스에는 이미 불려 있으므로 새 프로세스에서 본다
    modules = HEAVY + LAZY
    code = f"import sys, eunneun; {statement}; print([m for m in {modules!r} if m in sys.modules])"
    result = subprocess.run(
        [sys.executable, "-W", "error", "-c", code], capture_output=True, encoding="utf-8"
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


def test_type_names_can_be_imported_at_run_time() -> None:
    # 하위 모듈의 이름이 표준 모듈과 같아도 패키지 안팎의 `typing`은 표준 모듈이다
    code = """
from eunneun.typing import JosaNotation, Resolver
import sys, typing, eunneun

def make(resolver: Resolver, josa: JosaNotation) -> str: ...

print(eunneun.typing is not typing, sys.modules["typing"] is typing)
print(typing.get_type_hints(make)["resolver"] == Resolver, typing.Literal is eunneun.typing.Literal)
"""
    result = subprocess.run(
        [sys.executable, "-W", "error", "-c", code], capture_output=True, encoding="utf-8"
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["True"] * 4


def test_format_does_not_load_what_it_does_not_need() -> None:
    code = (
        "import sys, eunneun; eunneun.format('{:은} {:,:을}', '책', 3); "
        "print([m for m in ('dataclasses', 'decimal', 'fractions', 'inspect', 'typing') "
        "if m in sys.modules])"
    )
    result = subprocess.run(
        [sys.executable, "-W", "error", "-X", "utf8", "-c", code],
        capture_output=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


def test_lexicon_is_read_on_first_use() -> None:
    # 임포트할 때와 한글·숫자 앞말을 읽을 때는 예외 사전을 읽지 않고, 내용이 든 모듈도 부르지 않는다
    code = """
import sys, eunneun
from eunneun import _lexicon
def loaded():
    return _lexicon._tables is not None, "eunneun._lexicon_data" in sys.modules
states = [loaded()]
eunneun.attach("책", "은/는"), eunneun.attach("2024", "은/는")
states.append(loaded())
eunneun.attach("Google", "은/는")
states.append(loaded())
print(*(value for state in states for value in state))
"""
    result = subprocess.run(
        [sys.executable, "-W", "error", "-c", code], capture_output=True, encoding="utf-8"
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["False"] * 4 + ["True"] * 2


def test_import_time() -> None:
    # 합격선(10 ms)은 릴리스 판정에서 잰다. 여기에서는 자릿수가 틀어진 회귀만 잡는다
    code = (
        "import time; start = time.perf_counter(); import eunneun; "
        "print(time.perf_counter() - start)"
    )
    seconds = [
        float(
            subprocess.run(
                [sys.executable, "-c", code], capture_output=True, encoding="utf-8"
            ).stdout
        )
        for _ in range(5)
    ]
    assert min(seconds) < 0.1


def test_import_and_use_change_nothing_outside_the_package() -> None:
    # 내장 이름, 경고 설정, 로캘처럼 프로세스 전체가 함께 쓰는 상태(I5)
    code = """
import builtins, json, locale, sys, warnings

def state():
    return [
        sorted(vars(builtins)), repr(warnings.filters), locale.setlocale(locale.LC_ALL),
        sys.getrecursionlimit(), sys.path[:], len(sys.meta_path), len(sys.path_hooks),
    ]

before, modules = state(), set(sys.modules)
import eunneun
public = {name: id(value) for name, value in vars(eunneun).items()}
ko = eunneun.Eunneun(on_unknown="with_batchim", readings={"google": "구그"}, irregular=False)
for instance in (ko, eunneun):
    instance.attach("Google", "은/는"), instance.format("{:이}", "나"), instance.judge("東京")
added = {name.partition(".")[0] for name in set(sys.modules) - modules}
print(json.dumps({
    "state": state() == before,
    "public": {k: id(v) for k, v in vars(eunneun).items() if k in public} == public,
    "default": [eunneun.attach("東京", "은/는"), eunneun.attach("나", "이/가")],
    "third_party": sorted(added - sys.stdlib_module_names - {"eunneun"}),
}))
"""
    result = subprocess.run(
        [sys.executable, "-W", "error", "-X", "utf8", "-c", code],
        capture_output=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "state": True,
        "public": True,
        "default": ["東京은(는)", "내가"],
        "third_party": [],
    }
