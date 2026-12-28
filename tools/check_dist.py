"""빌드한 wheel에 실행할 때 필요한 파일이 들어 있는지 검사한다.

    uv build && python tools/check_dist.py

CI의 package 작업과 릴리스 워크플로가 함께 쓴다. `dist/`에는 wheel이 하나만 있어야 한다.
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

DIST = Path(__file__).resolve().parent.parent / "dist"
REQUIRED = ("eunneun/__init__.py", "eunneun/py.typed", "eunneun/_lexicon_data.py")


def main() -> int:
    wheels = sorted(DIST.glob("*.whl"))
    if len(wheels) != 1:
        print(f"dist/에 wheel이 하나 있어야 한다: {[wheel.name for wheel in wheels]}")
        return 1
    with zipfile.ZipFile(wheels[0]) as wheel:
        sizes = {info.filename: info.file_size for info in wheel.infolist()}
    print(wheels[0].name, *sizes, sep="\n")
    missing = [name for name in REQUIRED if name not in sizes]
    if missing:
        print(f"wheel에 없는 파일: {', '.join(missing)}")
        return 1
    if not sizes["eunneun/_lexicon_data.py"]:
        print("wheel의 eunneun/_lexicon_data.py가 비어 있다")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
