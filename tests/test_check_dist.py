"""배포본 검사 도구(`tools/check_dist.py`)를 작은 저장소와 배포본으로 돌려 본다."""

import io
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest
from check_dist import REQUIRED, check

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git이 없다")


def build(root: Path, *, wheel_extra: str = "", sdist_extra: str = "", leave_out: str = "") -> None:
    """추적하는 파일로 만든 배포본. 더 넣거나 뺄 파일을 정할 수 있다."""
    dist = root / "dist"
    dist.mkdir()
    wheel = [name for name in REQUIRED if name != leave_out]
    sdist = [f"src/{name}" for name in REQUIRED]
    with zipfile.ZipFile(dist / "eunneun-1.0-py3-none-any.whl", "w") as archive:
        for name in (*wheel, "eunneun-1.0.dist-info/METADATA", wheel_extra):
            if name:
                archive.writestr(name, "내용")
    with tarfile.open(dist / "eunneun-1.0.tar.gz", "w:gz") as archive:
        for name in (*sdist, "PKG-INFO", sdist_extra):
            if name:
                archive.addfile(tarfile.TarInfo(f"eunneun-1.0/{name}"), io.BytesIO())


@pytest.fixture
def root(tmp_path: Path) -> Path:
    for name in REQUIRED:
        path = tmp_path / "src" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("내용", encoding="utf-8")
    return tmp_path


def track(root: Path) -> None:
    subprocess.run(["git", "init", "--quiet", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "src"], check=True)


@needs_git
def test_tracked_files_and_build_metadata_pass(root: Path) -> None:
    track(root)
    build(root)
    assert check(root) == []


@needs_git
def test_untracked_files_are_reported(root: Path) -> None:
    track(root)
    build(root, wheel_extra="eunneun/secret.env", sdist_extra="tests/메모.md")
    assert check(root) == [
        "wheel에 git이 추적하지 않는 파일이 있다: src/eunneun/secret.env",
        "sdist에 git이 추적하지 않는 파일이 있다: tests/메모.md",
    ]


def test_without_a_repository_only_the_comparison_is_skipped(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    build(root, wheel_extra="eunneun/secret.env", leave_out="eunneun/py.typed")
    assert check(root) == ["wheel에 없는 파일: eunneun/py.typed"]
    assert "검사하지 않았다" in capsys.readouterr().out


def test_one_wheel_and_one_sdist_are_needed(root: Path) -> None:
    build(root)
    (root / "dist" / "eunneun-1.0.tar.gz").unlink()
    [problem] = check(root)
    assert "하나씩" in problem
