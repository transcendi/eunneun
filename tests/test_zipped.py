"""패키지를 zip으로 묶어 불러와도 동작하는지 검사한다.

예외 사전은 처음 쓸 때 읽으므로 임포트만으로는 알 수 없다. 영어 앞말을 붙여 본다.
"""

import subprocess
import sys
import zipapp
import zipfile
from pathlib import Path

import pytest

import eunneun

PACKAGE = Path(eunneun.__file__).parent
# Google은 규칙으로 읽고 type과 GET은 예외 사전에서 읽는다. 한글만 붙이면 사전을 읽지 않는다
CHECK = """
import eunneun
print(eunneun.__file__)
print(*(eunneun.attach(word, "은/는") for word in ("책", "Google", "type", "GET")))
"""
EXPECTED = "책은 Google은 type은 GET은"


def run(*args: str) -> list[str]:
    result = subprocess.run(
        [sys.executable, "-W", "error", "-X", "utf8", *args], capture_output=True, encoding="utf-8"
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.splitlines()


@pytest.fixture
def sources(tmp_path: Path) -> Path:
    folder = tmp_path / "sources"
    (folder / "eunneun").mkdir(parents=True)
    for path in PACKAGE.iterdir():
        if path.is_file():
            (folder / "eunneun" / path.name).write_bytes(path.read_bytes())
    return folder


def test_package_in_a_zip_on_sys_path(tmp_path: Path, sources: Path) -> None:
    archive = tmp_path / "eunneun.zip"
    with zipfile.ZipFile(archive, "w") as file:
        for path in sources.rglob("*.*"):
            file.write(path, path.relative_to(sources))
    location, output = run("-c", f"import sys; sys.path.insert(0, {str(archive)!r}){CHECK}")
    assert location.startswith(str(archive))
    assert output == EXPECTED


def test_package_in_a_zipapp(tmp_path: Path, sources: Path) -> None:
    (sources / "__main__.py").write_text(CHECK, encoding="utf-8")
    archive = tmp_path / "app.pyz"
    zipapp.create_archive(sources, archive)
    location, output = run(str(archive))
    assert location.startswith(str(archive))
    assert output == EXPECTED
