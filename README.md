# eunneun (은는)

앞말에 맞는 한글 조사를 고르는 Python 라이브러리다.

> 개발 중이다. 아직 공개 API가 없고 PyPI에 올리지 않았다.

```pycon
>>> import eunneun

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

## 라이선스

MIT다. 저장소의 `LICENSE`와 `NOTICE.md`를 본다.
