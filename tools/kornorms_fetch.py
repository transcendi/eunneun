"""국립국어원 외래어 표기 용례의 영어 항목을 용례 찾기의 엑셀 내려받기로 받는다.

    uv run python tools/kornorms_fetch.py

유형(일반 용어, 인명, 지명)마다 요청 한 번으로 xlsx 파일 하나를 받아 `.local/kornorms/raw/`에 둔다.
이미 받은 파일은 다시 받지 않는다. 요청 사이에는 쉰다. 받은 파일은 커밋하지 않는다(`.local/`).
파일의 내용은 출력하지 않는다. 거르고 나누는 일은 kornorms_split.py가 한다.

출처: 국립국어원 > 한국어 어문 규범 > 외래어 표기법 > 용례 찾기
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / ".local" / "kornorms" / "raw"

# 용례 찾기 화면의 "엑셀 다운로드" 단추가 보내는 주소와 폼이다. 조건은 "언어명이 영어와 일치"다
URL = "https://www.korean.go.kr/kornorms/standard/example/excelDownload.do?regltn_code=0003"
# 유형 → 화면의 "구분" 값
KINDS = {"term": "0003", "person": "0001", "place": "0002"}
PAUSE = 10.0


def fetch(kind: str) -> bytes:
    form = {
        "example_search_list[0].searchCondition": "lang_nm",
        "example_search_list[0].searchEquals": "equal",
        "example_search_list[0].searchKeyword": "영어",
        "s_foreign_gubun": KINDS[kind],
        "_s_foreign_gubun": "on",
        "pageUnit": "10",
        "pageIndex": "1",
    }
    # 2판 표본을 받을 때처럼 curl을 쓴다. 시스템의 인증서 저장소를 그대로 쓰기 위해서다
    command = ["curl", "--silent", "--show-error", "--fail", "--location", "--max-time", "300"]
    command += ["--user-agent", "Mozilla/5.0", URL]
    for name, value in form.items():
        command += ["--data-urlencode", f"{name}={value}"]
    body = subprocess.run(command, capture_output=True, check=True).stdout
    if not body.startswith(b"PK"):
        raise SystemExit(f"{kind}: 엑셀 파일이 아닌 응답을 받았다({len(body)}바이트)")
    return body


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    fetched = False
    for kind in KINDS:
        path = RAW / f"{kind}.xlsx"
        if path.exists():
            print(f"{kind}: 이미 있다({path.stat().st_size:,}바이트)")
            continue
        if fetched:
            time.sleep(PAUSE)
        path.write_bytes(fetch(kind))
        fetched = True
        print(f"{kind}: 받았다({path.stat().st_size:,}바이트)")


if __name__ == "__main__":
    main()
