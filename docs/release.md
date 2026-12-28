# 릴리스 절차

버전 태그(`v0.1.0`)를 밀면 `.github/workflows/release.yml`이 빌드하고, 배포본을 검사하고, PyPI에 올린다. 손으로
올리지 않는다. PyPI에 올린 버전은 같은 번호로 다시 올릴 수 없다.

## 처음 한 번: 저장소 소유자가 할 일

1. PyPI 계정의 Publishing 메뉴에서 pending publisher를 만든다. 아직 없는 프로젝트를 첫 업로드 때 만들어 주는
   설정이다. API 토큰은 쓰지 않는다.

   | 항목 | 값 |
   |---|---|
   | PyPI 프로젝트 이름 | `eunneun` |
   | 저장소 소유자 | `transcendi` |
   | 저장소 이름 | `eunneun` |
   | 워크플로 파일 | `release.yml` |
   | 환경 이름 | `pypi` |

   pending publisher는 이름을 예약하지 않는다. 첫 업로드 전에 다른 사람이 같은 이름을 등록하면 쓸 수 없다.
2. GitHub 저장소의 Settings → Environments에서 `pypi` 환경을 만든다. Required reviewers를 켜 두면 올리기 직전에
   한 번 더 확인할 수 있다.

## 릴리스마다

1. 영어 읽기의 정답률을 검증 폴드 하나로 판정한다(`tools/kornorms_judge.py`). 같은 폴드는 다시 쓰지 않는다.
2. `pyproject.toml`의 버전을 올리고(`uv version 0.1.0`) `CHANGELOG.md`의 해당 버전에 날짜를 적는다. 출력이 달라지는
   낱말이 있으면 함께 적는다. `uv.lock`도 같이 커밋한다.
3. `main`에 병합하고 CI가 통과하는지 본다.
4. 병합한 커밋에 태그를 만들어 민다. 태그 이름은 `v` + `pyproject.toml`의 버전이다. 다르면 워크플로가 실패한다.

   ```console
   git tag -a v0.1.0 -m v0.1.0
   git push origin v0.1.0
   ```

5. 새 환경에 설치해 확인한다.

   ```console
   uv run --isolated --no-project --with eunneun==0.1.0 python -c "import eunneun; print(eunneun.attach('책', '은/는'))"
   ```

첫 릴리스 전에는 `0.1.0rc1`로 같은 절차를 한 번 돌려 본다.

## 문제가 생겼을 때

- 올리기 전에 실패했으면 고친 커밋을 `main`에 넣고 버전을 올려 새 태그를 민다.
- 이미 올라갔으면 PyPI에서 그 버전을 yank하고, 고친 것을 다음 버전으로 올린다.
