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
2. GitHub 저장소의 Settings → Environments에서 `pypi` 환경을 만들고 **Required reviewers를 반드시 켠다**. 켜지 않으면
   태그를 미는 것만으로 PyPI에 올라간다. 환경을 만들지 않고 태그를 밀면 GitHub가 검토자 없는 환경을 저절로 만들므로,
   첫 태그를 밀기 전에 설정한다.
3. Settings → Advanced Security에서 **Private vulnerability reporting**을 켠다. `SECURITY.md`, `CODE_OF_CONDUCT.md`와
   이슈 양식이 이 경로로 안내하므로, 켜지 않으면 비공개로 알릴 방법이 없다.
4. Settings → Rulesets에서 `main`을 보호하는 규칙을 만든다. 직접 push와 force push, 삭제를 막고, PR의 CI가
   통과해야 병합할 수 있게 한다.
5. 같은 곳에서 `v*` 태그를 만들고 옮기고 지우는 일을 소유자만 할 수 있게 하는 규칙을 만든다. 워크플로는 태그의 커밋이
   `main`에 있는지 확인하므로, 4번과 5번이 함께 있어야 검토하지 않은 커밋이 릴리스되지 않는다.
6. 저장소 첫 화면의 About에 토픽(`python`, `korean`, `hangul`, `josa`, `i18n`)을 넣는다.

## 릴리스마다

1. 영어 읽기의 정답률을 검증 폴드 하나로 판정한다(`tools/kornorms_judge.py`). 같은 폴드는 다시 쓰지 않는다.
2. `pyproject.toml`의 버전을 올리고(`uv version 0.1.0`) `CHANGELOG.md`의 해당 버전에 날짜를 적는다. 출력이 달라지는
   낱말이 있으면 함께 적는다. `uv.lock`도 같이 커밋한다. README의 설치 안내가 릴리스한 뒤에도 맞는지 본다. README는
   PyPI의 프로젝트 설명으로 그대로 올라가고, 같은 버전의 설명은 나중에 고칠 수 없다.
3. `main`에 병합하고 CI가 통과하는지 본다.
4. 병합한 커밋에 태그를 만들어 민다. 태그 이름은 `v` + `pyproject.toml`의 버전이다. 이름이 다르거나, 개발
   버전(`.dev`)이거나, 태그의 커밋이 `main`에 없으면 워크플로가 실패한다.

   ```console
   git tag -a v0.1.0 -m v0.1.0
   git push origin v0.1.0
   ```

5. 워크플로가 올리기 직전에 멈추면, 검토자가 빌드와 검사 결과를 보고 `pypi` 환경의 배포를 승인한다.
6. 새 환경에 설치해 확인한다.

   ```console
   uv run --isolated --no-project --with eunneun==0.1.0 python -c "import eunneun; print(eunneun.attach('책', '은/는'))"
   ```

7. (선택) GitHub Release를 만든다. 변경 내역에서 해당 버전의 절을 옮긴다.

첫 릴리스 전에는 `0.1.0rc1`로 같은 절차를 한 번 돌려 본다.

## 배포본을 짓는 도구의 버전

배포본을 짓는 `hatchling`과 그 의존성의 버전과 해시는 `uv.lock`에 있다(`pyproject.toml`의 `build` 의존성 그룹).
`uv build`는 `uv.lock`을 보지 않으므로 CI와 릴리스 워크플로는 이 그룹을 제약 파일로 내보내 쓴다. 해시가 없거나 다르면
짓지 못한다. 로컬에서도 같은 도구로 지을 수 있다.

```console
uv export --locked --only-group build --output-file /tmp/build.txt
uv build --build-constraints /tmp/build.txt --require-hashes
uv run --no-project python tools/check_dist.py
```

Dependabot이 매달 액션과 `uv.lock`을 올리는 PR을 연다(`.github/dependabot.yml`). 직접 올릴 때는
`uv lock --upgrade-group build`를 돌리고 `uv.lock`을 커밋한다. `[build-system]`의 `requires`는 sdist로 설치하는
사람에게 필요한 하한이라 함께 올리지 않는다.

## 문제가 생겼을 때

- 올리기 전에 실패했으면 고친 커밋을 `main`에 넣고 버전을 올려 새 태그를 민다.
- 이미 올라갔으면 PyPI에서 그 버전을 yank하고, 고친 것을 다음 버전으로 올린다.
