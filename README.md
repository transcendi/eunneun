# eunneun (은는)

앞말에 맞는 한글 조사를 고르는 Python 라이브러리다.

> 개발 중이고 PyPI에 올리지 않았다. 지금은 한글과 숫자로 끝나는 앞말을 읽는다. 영어와 영문 뒤의 숫자(`MP3`)는
> 아직 읽지 않고 두 형태를 함께 적는다.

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

숫자는 한자어 수사로 읽고, 따옴표·괄호·태그·이모지처럼 소리 나지 않는 것은 건너뛴다. 앞말은 바꾸지 않는다.

```pycon
>>> attach("2024", "은/는"), attach("1,000", "은/는"), attach("$100", "을/를"), attach("5km", "이/가")
('2024는', '1,000은', '$100를', '5km가')
>>> attach("'사과'", "은/는"), attach("책(도서)", "은/는"), attach("<b>물</b>", "으로/로")
("'사과'는", '책(도서)은', '<b>물</b>로')

```

읽는 법에 따라 끝소리가 달라지는 말(`10kg`: 킬로그램, 킬로)은 추정 등급이다. `estimate=False`면 추정한 말도
두 형태를 함께 적는다.

```pycon
>>> attach("10kg", "은/는"), judge("10kg").grade
('10kg은', <Grade.ESTIMATED: 'estimated'>)
>>> Eunneun(estimate=False).attach("10kg", "은/는")
'10kg은(는)'

```

설정은 인스턴스에 담는다. `readings`의 키는 여러 낱말이어도 되고, 앞말에서 끝의 문장부호와 괄호를 뺀 자리에
맞춘다.

```pycon
>>> ko = Eunneun(readings={"google": "구글", "Galaxy S24": "갤럭시 에스이십사"}, both_style="은/는")
>>> ko.attach("Google", "으로/로"), ko.attach("Slack", "으로/로")
('Google로', 'Slack으로/로')
>>> ko.attach("삼성 Galaxy S24(자급제)", "을/를")
'삼성 Galaxy S24(자급제)를'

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
