# eunneun (은는)

앞말에 맞는 한글 조사를 고르는 Python 라이브러리다.

> 개발 중이고 PyPI에 올리지 않았다. 지금은 한글로 끝나는 앞말만 읽는다. 숫자, 영어, 괄호나 문장부호로
> 끝나는 앞말은 두 형태를 함께 적는다.

```pycon
>>> from eunneun import Eunneun, attach, judge, pick
>>> attach("책", "은/는"), attach("사과", "은/는"), attach("물", "으로/로")
('책은', '사과는', '물로')
>>> pick("서울", "이/가")
'이'
>>> attach("Google", "은/는")
'Google은(는)'
>>> attach("Google", "은/는", reading="구글")
'Google은'
>>> judge("물").final
<Final.RIEUL: 'rieul'>

```

설정은 인스턴스에 담는다.

```pycon
>>> ko = Eunneun(readings={"google": "구글"}, both_style="은/는")
>>> ko.attach("Google", "으로/로"), ko.attach("Slack", "으로/로")
('Google로', 'Slack으로/로')

```

## 요구 사항

Python 3.10 이상. 런타임 의존성은 없다.

## 개발

[uv](https://docs.astral.sh/uv/)를 쓴다.

```console
uv sync
uv run pytest
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pyright
```

2판 벡터의 항목별 결과는 `tests/snapshots/v2.json`과 비교한다. 출력이 달라지는 변경을 의도했으면 기준 파일을
다시 만들어 같은 커밋에 넣는다.

```console
uv run python tools/snapshot_v2.py --update
```

## 라이선스

MIT다. 저장소의 `LICENSE`와 `NOTICE.md`를 본다.
