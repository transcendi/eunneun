"""빌드한 배포본에 필요한 파일이 있고 커밋하지 않은 파일은 없는지 검사한다.

    uv build && python tools/check_dist.py

CI의 package 작업과 릴리스 워크플로가 함께 쓴다. `dist/`에는 wheel과 sdist가 하나씩만 있어야 한다.
hatchling은 `.gitignore`에 없으면 커밋하지 않은 파일도 넣으므로 `git ls-files`와 비교한다.
git 저장소가 아닌 곳(sdist를 푼 폴더)이나 git이 없는 곳에서는 비교를 건너뛴다.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ("eunneun/__init__.py", "eunneun/py.typed", "eunneun/_lexicon_data.py")


def reason_to_skip(root: Path) -> str:
    """추적하는 파일을 알 수 없는 이유. 알 수 있으면 빈 문자열."""
    # 상위 폴더의 저장소를 이 저장소로 잘못 보지 않게 .git을 직접 확인한다. worktree에서는 파일이다
    if not (root / ".git").exists():
        return "git 저장소가 아니어서"
    return "git 명령이 없어서" if shutil.which("git") is None else ""


def tracked_files(root: Path) -> set[str]:
    """git이 추적하는 파일의 경로."""
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    return set(result.stdout.split("\0")) - {""}


def wheel_sources(names: list[str]) -> list[str]:
    """wheel에 든 파일의 저장소 경로. 빌드가 만드는 `*.dist-info/`는 뺀다."""
    return [f"src/{name}" for name in names if not name.partition("/")[0].endswith(".dist-info")]


def sdist_sources(names: list[str]) -> list[str]:
    """sdist에 든 파일의 저장소 경로. 맨 위 폴더를 떼고, 빌드가 만드는 `PKG-INFO`는 뺀다."""
    paths = [name.partition("/")[2] for name in names]
    return [path for path in paths if path != "PKG-INFO"]


def check(root: Path) -> list[str]:
    """찾은 문제의 목록. 배포본의 파일 이름은 출력한다."""
    dist = root / "dist"
    wheels, sdists = sorted(dist.glob("*.whl")), sorted(dist.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        found = [path.name for path in (*wheels, *sdists)]
        return [f"dist/에 wheel과 sdist가 하나씩 있어야 한다: {found}"]
    with zipfile.ZipFile(wheels[0]) as wheel:
        sizes = {info.filename: info.file_size for info in wheel.infolist() if not info.is_dir()}
    with tarfile.open(sdists[0]) as sdist:
        members = [member.name for member in sdist.getmembers() if not member.isdir()]
    print(wheels[0].name, *sizes, "", sdists[0].name, *members, sep="\n")

    problems = [f"wheel에 없는 파일: {name}" for name in REQUIRED if name not in sizes]
    if sizes.get("eunneun/_lexicon_data.py") == 0:
        problems.append("wheel의 eunneun/_lexicon_data.py가 비어 있다")
    reason = reason_to_skip(root)
    if reason:
        print(f"\n{reason} 커밋하지 않은 파일이 들었는지는 검사하지 않았다")
        return problems
    tracked = tracked_files(root)
    for kind, sources in (("wheel", wheel_sources([*sizes])), ("sdist", sdist_sources(members))):
        problems += [
            f"{kind}에 git이 추적하지 않는 파일이 있다: {path}"
            for path in sources
            if path not in tracked
        ]
    return problems


def main() -> int:
    problems = check(ROOT)
    if problems:
        print("", *problems, sep="\n")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
