# eunneun (은는)

앞말에 맞는 한글 조사를 고르는 Python 라이브러리다.

> 개발 중이고 PyPI에 올리지 않았다. 한글, 숫자, 영어로 끝나는 앞말을 읽는다. 문장 안에서 붙이는 `format`은
> 아직 없다.

```pycon
>>> from eunneun import Eunneun, attach, judge, pick
>>> attach("책", "은/는"), attach("사과", "은/는"), attach("물", "으로/로")
('책은', '사과는', '물로')
>>> pick("서울", "이/가")
'이'
>>> attach("Google", "은/는"), attach("Java", "을/를"), attach("API", "이/가")
('Google은', 'Java를', 'API가')
>>> attach("東京", "은/는")
'東京은(는)'
>>> attach("東京", "은/는", reading="도쿄")
'東京는'
>>> judge("물").final
<Final.RIEUL: 'rieul'>

```

한자, 가나, 그 밖의 문자와 발음 구별 부호가 붙은 로마자(`café`)는 읽지 않는다. 읽지 못한 앞말에는 두 형태를
함께 적는다. 발음을 알면 `reading`으로 준다.

숫자는 한자어 수사로 읽고, 따옴표·괄호·태그·이모지처럼 소리 나지 않는 것은 건너뛴다. 앞말은 바꾸지 않는다.

```pycon
>>> attach("2024", "은/는"), attach("1,000", "은/는"), attach("$100", "을/를"), attach("5km", "이/가")
('2024는', '1,000은', '$100를', '5km가')
>>> attach("'사과'", "은/는"), attach("책(도서)", "은/는"), attach("<b>물</b>", "으로/로")
("'사과'는", '책(도서)은', '<b>물</b>로')

```

영어는 철자 규칙으로 읽는다. 전부 대문자인 짧은 토큰과 모음 글자가 없는 토큰은 글자 이름으로 읽고(`API`,
`HTML`), 영문 바로 뒤의 숫자 한 자리는 영어로(`MP3` → 스리), 두 자리 이상은 한국어로(`F-16` → 십육) 읽는다.
규칙이 틀리는 흔한 말은 패키지에 든 예외 사전에 있다.

```pycon
>>> attach("NAVER", "은/는"), attach("GDPR", "은/는"), attach("iPhone", "을/를")
('NAVER는', 'GDPR은', 'iPhone을')
>>> attach("MP3", "은/는"), attach("F-16", "은/는"), attach("삼성 Galaxy", "으로/로")
('MP3는', 'F-16은', '삼성 Galaxy로')
>>> judge("Google")
Judgment(final=Final.RIEUL, grade=Grade.ESTIMATED, source=Source.ENGLISH, irregular=None)
>>> judge("type")
Judgment(final=Final.OTHER, grade=Grade.CERTAIN, source=Source.DICTIONARY, irregular=None)

```

철자로 읽은 영어와 읽는 법에 따라 끝소리가 달라지는 말(`10kg`: 킬로그램, 킬로)은 추정 등급이다. 틀릴 수 있다.
`estimate=False`면 추정한 말에도 두 형태를 함께 적고, 한글·숫자·예외 사전의 말처럼 확실한 것만 고른다.

```pycon
>>> attach("10kg", "은/는"), judge("10kg").grade
('10kg은', <Grade.ESTIMATED: 'estimated'>)
>>> ko = Eunneun(estimate=False)
>>> ko.attach("10kg", "은/는"), ko.attach("Google", "은/는"), ko.attach("type", "은/는")
('10kg은(는)', 'Google은(는)', 'type은')

```

설정은 인스턴스에 담는다. `readings`의 키는 여러 낱말이어도 되고, 앞말에서 끝의 문장부호와 괄호를 뺀 자리에
맞춘다.

```pycon
>>> ko = Eunneun(readings={"LaTeX": "레이텍", "Galaxy S24": "갤럭시 에스이십사"}, both_style="은/는")
>>> ko.attach("LaTeX", "으로/로"), ko.attach("東京", "으로/로")
('LaTeX으로', '東京으로/로')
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
