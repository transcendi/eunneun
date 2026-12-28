# eunneun (은는)

앞말에 맞는 한글 조사(은/는, 이/가, 을/를, 으로/로)를 고르는 Python 라이브러리다. 한글뿐 아니라 숫자, 영어, 약어로
끝나는 말도 읽고, 읽지 못하면 틀린 조사 대신 `은(는)`을 적는다. 이름은 조사 "은는"을 로마자로 적은 것이다.

```pycon
>>> from eunneun import attach
>>> attach("책", "은/는"), attach("사과", "은/는"), attach("물", "으로/로")
('책은', '사과는', '물로')
>>> attach("2024", "은/는"), attach("Google", "을/를"), attach("API", "이/가"), attach("MP3", "은/는")
('2024는', 'Google을', 'API가', 'MP3는')
>>> attach("東京", "은/는")
'東京은(는)'

```

## 설치

```console
pip install eunneun
```

Python 3.10 이상에서 동작한다. 순수 Python이고 런타임 의존성은 없다.

## 빠른 시작

```pycon
>>> import eunneun
>>> eunneun.attach("사과", "을/를")
'사과를'
>>> eunneun.pick("사과", "을/를")
'를'
>>> eunneun.judge("사과")
Judgment(batchim=Batchim.NONE, grade=Grade.CERTAIN, source=Source.HANGUL, irregular=None)
>>> eunneun.format("{name:은} {item:을} 샀습니다.", name="철수", item="책")
'철수는 책을 샀습니다.'

```

| 함수 | 돌려주는 것 |
|---|---|
| `attach(word, josa)` | 앞말 + 조사 |
| `pick(word, josa)` | 조사만. 앞말에 링크나 태그를 입혀 따로 출력할 때 쓴다 |
| `judge(word)` | 끝소리와 그것을 어떻게 알았는지 |
| `format(template, ...)` | 조사를 붙여 채운 문장. [문장 안에서 붙이기](#문장-안에서-붙이기)를 본다 |

앞말은 문자열이나 수(`int`, `float`, `Decimal`, `Fraction`)다. `None`이나 `bool` 같은 다른 값은
`WordTypeError`다. 지연 번역 문자열(Django의 `gettext_lazy`)처럼 글을 나타내지만 `str`이 아닌 객체는 `str()`로
바꿔 넘긴다. 앞말은 바꾸지 않는다. 예외는 `나`·`저`·`너`·`누구`에 이/가를 붙일 때뿐이다.

```pycon
>>> eunneun.attach(1000, "은/는"), eunneun.attach("나", "이/가"), eunneun.attach("누구", "이/가")
('1000은', '내가', '누가')
>>> eunneun.pick("나", "이/가"), eunneun.judge("나").irregular
('가', '내가')

```

## 조사를 적는 방법

`받침형/무받침형` 쌍으로 적는 것이 기본이다. 순서를 바꿔 적거나 괄호로 적어도 된다. 목록에 없는 조사도 규칙으로
받는다.

```pycon
>>> [attach("책", josa) for josa in ("은/는", "는/은", "은(는)", "(은)는")]
['책은', '책은', '책은', '책은']
>>> attach("서울", "(으)로"), attach("서울", "(이)라고"), attach("사과", "이에요/예요")
('서울로', '서울이라고', '사과예요')
>>> attach("사과", "은커녕/는커녕"), attach("책", "이라면서/라면서")
('사과는커녕', '책이라면서')

```

한 형태만 적어도 되는 것은 알려진 조사와 그것을 이어 적은 꼴이다. 받침에 따라 바뀌지 않는 조사(`에서`, `까지`,
`도`)도 이렇게 적는다.

```pycon
>>> attach("사과", "은"), attach("사과", "이라고"), attach("책", "로부터"), attach("책", "와는")
('사과는', '사과라고', '책으로부터', '책과는')
>>> attach("Google", "에서"), attach("東京", "까지도")
('Google에서', '東京까지도')

```

이름 뒤의 `이`가 붙은 꼴(`영숙이도`, `영숙이에게`)도 받는다. 그래서 `이도`는 `도`와 다른 조사다. `attach("책", "이도")`는
`책이도`, `attach("사과", "이도")`는 `사과도`다. 받침에 따라 바뀌는 조사가 붙은 `이가`, `이는`, `이를`, `이와`, `이로`는 한
형태로는 오류이고 쌍으로 적을 때만 받는다.

```pycon
>>> (
...     attach("영숙", "이도"),
...     attach("영숙", "이가/가"),
...     attach("영희", "이를/를"),
...     attach("영숙", "이와/와"),
... )
('영숙이도', '영숙이가', '영희를', '영숙이와')

```

규칙으로 방향을 알 수 없는 쌍은 `(받침형, 무받침형)` 튜플로 넘긴다. 문자열과 달리 튜플은 순서를 지켜야
한다. 알려진 조사를 뒤집어 적으면(`("는", "은")`) 오류다. 형태가 하나뿐인데 받지 않는 조사도 같은 것을 둘 담은 튜플로
넘긴다. 포맷 문자열에는 튜플을 적을 수 없다. 형태가 하나뿐인 조사는 필드 밖 본문에 그대로 적는다.

```pycon
>>> attach("책", ("관", "완")), attach("사과", ("관", "완"))
('책관', '사과완')

```

알아볼 수 없는 표기는 다른 조사로 짐작하지 않고 `JosaNotationError`를 낸다.

| 받지 않는 꼴 | 이유와 대신 적을 것 |
|---|---|
| `은행`, `이름` | 조사로 시작하는 다른 낱말이다. 조사가 맞으면 쌍으로 적는다 |
| `야` | `아/야`(부르는 말)인지 `이야/야`(서술)인지 알 수 없다 |
| `에요`, `이예요`, `이에요/에요` | 맞춤법에 어긋난다. `이에요/예요`로 적는다 |
| `이가`, `이는`, `이를`, `이와`, `이로` | 이름 뒤의 `이`(`영숙이가`)인지 알 수 없다. `이가/가`로 적는다 |
| `관/완` | 어느 쪽이 받침형인지 알 수 없다. 튜플로 넘긴다 |
| 튜플 `("는", "은")` | 순서가 반대다. `("은", "는")`으로 적는다 |
| 빈 문자열, 한글이 아닌 글자, 100자가 넘는 표기 | 조사가 아니다 |

```pycon
>>> attach("사과", "은행")
Traceback (most recent call last):
    ...
eunneun._errors.JosaNotationError: 한 형태만으로는 알 수 없는 조사 표기다: '은행'. '이라고/라고'처럼 '받침형/무받침형' 쌍으로 적는다. 형태가 하나뿐인 조사는 pick과 attach에는 같은 것을 둘 담은 튜플로 넘기고, 포맷 문자열에는 필드 밖 본문에 그대로 적는다

```

타입 힌트가 들어 있다. 자주 쓰는 쌍은 편집기의 자동 완성에 뜨고, 그 밖의 문자열도 타입 오류 없이 받는다. 이
라이브러리를 감싸는 함수의 타입 힌트에는 `eunneun.typing`의 이름(`Word`, `JosaNotation`, `Reading`, `Resolver` 등)을
쓴다. `import eunneun`은 이 모듈을 불러오지 않으므로 `from eunneun.typing import …`로 따로 불러온다. `JosaNotation`으로
적은 인자에도 자동 완성이 뜬다.

```pycon
>>> from eunneun.typing import JosaNotation, Word
>>> def bold(word: Word, josa: JosaNotation) -> str:
...     return f"<b>{word}</b>{eunneun.pick(word, josa)}"
>>> bold("책", "은/는")
'<b>책</b>은'

```

## 확실, 추정, 모름

판정에는 등급이 있다. `judge`가 돌려주는 `Judgment`에서 끝소리(`batchim`), 등급(`grade`), 근거(`source`)를 볼 수
있다.

| 등급 | 해당하는 앞말 |
|---|---|
| `Grade.CERTAIN` | 한글, 숫자, 예외 사전에 있는 낱말, 호출하는 쪽이 준 발음 |
| `Grade.ESTIMATED` | 철자로 읽은 영어, 약어, 영문 뒤의 숫자, 버전 번호(`1.2.3`), 읽는 법에 따라 끝소리가 달라지는 단위. 틀릴 수 있다 |
| `Grade.UNKNOWN` | 그 밖의 문자, 읽을 것이 없는 앞말, 읽는 법을 정할 수 없는 꼴 |

```pycon
>>> from eunneun import Eunneun, judge
>>> judge("물")
Judgment(batchim=Batchim.RIEUL, grade=Grade.CERTAIN, source=Source.HANGUL, irregular=None)
>>> judge("Google")
Judgment(batchim=Batchim.RIEUL, grade=Grade.ESTIMATED, source=Source.ENGLISH, irregular=None)
>>> judge("東京")
Judgment(batchim=Batchim.UNKNOWN, grade=Grade.UNKNOWN, source=Source.UNREADABLE, irregular=None)

```

근거는 끝소리를 어떻게 알았는지다. 등록한 발음이 적용됐는지도 근거로 확인한다.

| 근거 | 뜻 |
|---|---|
| `Source.HANGUL` | 한글 |
| `Source.NUMBER` | 숫자와 숫자에 붙은 단위(`2024`, `10kg`, `50%`) |
| `Source.DICTIONARY` | 패키지에 든 예외 사전(`type`) |
| `Source.GIVEN` | 호출할 때 `reading`으로 준 발음 |
| `Source.READINGS` | 인스턴스의 `readings`에 등록한 발음 |
| `Source.RESOLVER` | `resolver` 콜백이 돌려준 발음 |
| `Source.ENGLISH` | 철자 규칙으로 읽은 영어 낱말(`Google`) |
| `Source.ACRONYM` | 글자 이름으로 읽은 영문(`API`) |
| `Source.ALNUM` | 영문 뒤의 숫자와 이름 뒤의 기호(`MP3`, `C#`) |
| `Source.UNREADABLE` | 읽지 못했다 |

```pycon
>>> judge("type").source, Eunneun(readings={"type": "타입"}).judge("type").source
(<Source.DICTIONARY: 'dictionary'>, <Source.READINGS: 'readings'>)

```

끝소리는 `Batchim.NONE`(받침 없음), `Batchim.RIEUL`(ㄹ 받침), `Batchim.OTHER`(그 밖의 받침), `Batchim.UNKNOWN`이다.
받침이 있는지는 비교해서 본다. `if judge(word).batchim:`처럼 참·거짓으로 쓰면 `TypeError`다. 받침이 없는 것과 모르는
것까지 참이 되는 실수를 막는다.

```pycon
>>> from eunneun import Batchim
>>> judge("사과").batchim is Batchim.NONE, judge("東京").batchim is Batchim.UNKNOWN
(True, True)

```

### 추정을 쓰지 않으려면

틀리면 안 되는 자리에서는 `estimate=False`로 추정을 끈다. 추정한 앞말을 모르는 앞말과 똑같이 다룬다.
설정은 `Eunneun` 인스턴스에 담고, 모듈의 함수는 기본 설정을 쓴다. 인스턴스는 만든 뒤에 바뀌지 않는다.

```pycon
>>> ko = Eunneun(estimate=False)
>>> ko.attach("Google", "은/는"), ko.attach("10kg", "은/는"), ko.attach("2024", "은/는")
('Google은(는)', '10kg은(는)', '2024는')

```

`judge`는 추정을 꺼도 추정한 끝소리와 등급을 그대로 알려 준다. `resolver`가 있으면 `pick`과 같은 조건에서 부르고, 돌려준
발음으로 판정한다. 그 설정에서 실제로 조사를 고르는지는 같은 설정에 `on_unknown="raise"`를 더한 인스턴스의 `pick`이
`UnknownWordError`를 내는지로 알아본다.

```pycon
>>> ko.judge("Google").grade
<Grade.ESTIMATED: 'estimated'>
>>> Eunneun(estimate=False, resolver={"Google": "구글"}.get).judge("Google").grade
<Grade.CERTAIN: 'certain'>
>>> Eunneun(estimate=False, on_unknown="raise").pick("Google", "은/는")
Traceback (most recent call last):
    ...
eunneun._errors.UnknownWordError: 앞말의 끝소리를 알 수 없다: 'Google' + '은/는'. 발음을 알면 pick과 attach의 reading이나 Eunneun의 readings, resolver로 알려 준다

```

### 모를 때의 동작

기본은 두 형태를 함께 적는 것이다. `both_style`로 적는 형식을, `on_unknown`으로 동작을 바꾼다.

| `on_unknown` | 동작 |
|---|---|
| `"both"` (기본) | 두 형태를 함께 적는다. `은(는)`, `(으)로` |
| `"with_batchim"`, `"without_batchim"` | 받침형이나 무받침형으로 고정한다 |
| `"raise"` | `UnknownWordError`를 낸다 |
| 콜백 | 앞말, 조사의 형태(`JosaForms`), 판정을 받아 붙일 문자열을 돌려준다 |

`both_style`은 `"은(는)"`, `"(은)는"`, `"는(은)"`, `"(는)은"`, `"은/는"` 중 하나다.

```pycon
>>> Eunneun(both_style="은/는").attach("東京", "으로/로")
'東京으로/로'
>>> Eunneun(on_unknown="without_batchim").attach("東京", "은/는")
'東京는'

```

콜백이 받는 `JosaForms`의 필드는 `with_batchim`(받침 뒤), `without_batchim`(받침 없는 말 뒤), `after_rieul`(ㄹ 받침 뒤),
`both`(두 형태를 함께 적은 표기)다. `forms.both`를 돌려주면 콜백이 없을 때와 결과가 같으므로, 읽지 못한 말을 로그로
남기면서 기본 표기를 그대로 쓸 수 있다.

```pycon
>>> import logging
>>> def log_unknown(word, forms, judgment):
...     logging.warning("읽지 못한 말: %s", word)
...     return forms.both
>>> Eunneun(on_unknown=log_unknown).attach("東京", "으로/로")
'東京(으)로'
>>> Eunneun(on_unknown=lambda word, forms, judgment: " 쪽" + forms.with_batchim).attach(
...     "東京", "으로/로"
... )
'東京 쪽으로'

```

대명사 불규칙(`내가`, `누가`)은 `irregular=False`로 끈다. "가, 나, 다"의 `나`처럼 대명사가 아닌 값을 다룰 때 쓴다.

## 발음 알려 주기

읽지 못하거나 잘못 읽는 말은 발음을 주면 된다. 출력에는 앞말을 그대로 쓴다. 발음은 한글로 끝나는 문자열이나
`Batchim` 값이다.

한 번만 쓸 때는 `reading`으로 준다.

```pycon
>>> attach("東京", "은/는", reading="도쿄"), attach("Datadog", "을/를", reading="데이터독")
('東京는', 'Datadog을')

```

자주 나오는 말은 `readings`에 등록한다. 키는 여러 낱말이어도 되고, 앞말에서 끝의 문장부호와 괄호를 뺀 자리에
맞춘다. 소문자로만 적은 키는 대소문자를 가리지 않는다. 키의 끝에 문장부호나 괄호가 있으면 `ReadingError`다. 낱말의
중간에는 맞지 않는다. 키 `kg`은 `10kg`에 맞고 `pkg`에는 맞지 않는다. 키 `7`은 `윈도우 7`에 맞고 `2.7`에는 맞지 않는다.
숫자 바로 뒤의 한 글자는 대소문자까지 같아야 맞는다. 키 `g`는 `5g`에 맞고 `5G`에는 맞지 않는다. 키와 앞말의 정규화
꼴(NFC와 NFD)은 달라도 된다.

```pycon
>>> ko = Eunneun(readings={"datadog": "데이터독", "Galaxy S24": "갤럭시 에스이십사"})
>>> ko.attach("Datadog", "은/는"), ko.attach("삼성 Galaxy S24(자급제)", "을/를")
('Datadog은', '삼성 Galaxy S24(자급제)를')

```

키는 숫자 바로 뒤에 붙은 영문에도 맞으므로, 단위와 철자가 같은 약어는 대문자로 등록한다. 대문자가 든 키는 그대로일
때만 맞는다. `{"ml": "머신러닝"}`으로 등록하면 `500ml`도 "머신러닝"으로 읽는다.

```pycon
>>> ko = Eunneun(readings={"ML": "머신러닝"})
>>> ko.attach("ML", "은/는"), ko.attach("500ml", "은/는")
('ML은', '500ml는')

```

`resolver`는 앞말을 읽지 못했을 때 부르는 콜백이다. 끝의 문장부호와 괄호를 뺀 마지막 낱말을 받아 발음을 돌려주고,
모르면 `None`을 돌려준다. `estimate=False`면 추정한 말에도 부른다.

```pycon
>>> names = {"東京": "도쿄", "北京": "베이징"}
>>> ko = Eunneun(resolver=names.get)
>>> ko.attach("일본 東京", "은/는"), ko.attach("大阪", "은/는")
('일본 東京는', '大阪은(는)')

```

`resolver`에 LLM을 연결한다면 조사가 아니라 **발음을 묻는다**. "東京 뒤에 은/는 중 무엇이 오는가"보다 "東京를 한글로
어떻게 읽는가"를 물을 때 더 잘 맞힌다. 발음 하나로 모든 조사를 고를 수 있으므로 답을 저장해 두고 다시 쓰기도 좋다.
이 라이브러리는 네트워크를 쓰지 않고, 콜백의 결과를 저장하지 않는다.

## 문장 안에서 붙이기

`format`은 `str.format` 문법의 포맷 문자열을 받는다. 조사는 포맷 스펙 자리에 적는다.

```pycon
>>> eunneun.format("{name:은} {item:을} 샀습니다.", name="철수", item="책")
'철수는 책을 샀습니다.'
>>> eunneun.format("{:은/는} {:(으)로} 갔습니다.", "영희", "서울")
'영희는 서울로 갔습니다.'

```

| 표기 | 뜻 |
|---|---|
| `{name:은}` | 값을 넣고 조사를 붙인다. 조사 표기는 `attach`에 쓰는 문자열과 같다 |
| `{price:,:을}` | 표준 포맷 스펙으로 포맷한 뒤 조사를 붙인다. 조사는 마지막 콜론 뒤에 적는다 |
| `{~:은}` | 값 없이 조사만 붙인다. 값과 조사 사이에 글자가 있을 때 쓴다 |
| `{name}`, `{price:,}` | 조사가 없으면 `str.format`과 같다 |

```pycon
>>> eunneun.format("{price:,:을} 냈습니다.", price=12000)
'12,000을 냈습니다.'
>>> eunneun.format("<b>{name}</b>{~:이} {name}님{~:을} 불렀습니다.", name="철수")
'<b>철수</b>가 철수님을 불렀습니다.'

```

조사는 값이 아니라 그 자리까지 조립된 글에 맞춘다. 값 안의 글자와 본문의 글자는 조사로 해석하지 않는다.
인스턴스의 설정은 `ko.format`에도 그대로 적용된다.

```pycon
>>> eunneun.format("MP{version:은} {text:을} 읽습니다.", version=3, text="{name:은}")
'MP3는 {name:은}을(를) 읽습니다.'
>>> ko = Eunneun(readings={"LaTeX": "레이텍"}, both_style="은/는")
>>> ko.format("{tool:으로} {name:을} 썼습니다.", tool="LaTeX", name="論文")
'LaTeX으로 論文을/를 썼습니다.'

```

- 스펙의 마지막 콜론 뒤가 한글 음절과 `/`, `(`, `)`뿐이면 조사로 본다. 조사로 해석할 수 없으면
  `JosaNotationError`다. 그래서 `{t:%H:시}`처럼 콜론 뒤에 한글만 오는 시각 스펙은 쓸 수 없다.
- 콜론을 빠뜨리거나(`{price:,은}`) 공백을 넣으면(`{name: 은}`) 조사가 아니라 표준 포맷 스펙으로 본다. 값을 그 스펙으로
  포맷할 수 없으면 `TemplateError`가 고칠 방법을 알려 준다. `{t:%H시}`처럼 한글이 든 스펙도 포맷할 수 있으면 그대로 쓴다.
- 조사를 적은 필드의 값이 `None`이나 `bool`이면 `WordTypeError`다. 그 밖의 값은 `str.format`처럼 포맷한
  문자열을 읽는다.
- `{who:이}`에 `나`를 넣으면 `내가`가 된다. 바로 앞의 글이 글자나 숫자로 끝나면 낱말의 일부로 보고 바꾸지 않는다.
- 포맷 문자열은 `str.format`처럼 값의 속성과 인덱스에 접근할 수 있다(`{user.name}`, `{items[0]}`). 그래서 포맷 문자열을
  쓰는 사람은 넘긴 객체에서 이어지는 값을 전부 읽을 수 있다. 사용자가 입력한 글은 포맷 문자열로 쓰지 않고 값으로
  넘긴다. 번역 파일을 외부에서 받는다면 [외부에서 받은 번역 파일](#외부에서-받은-번역-파일)을 본다.

## 번역 파일(gettext)에서 쓰기

> `msgfmt --check-format`(Django의 `compilemessages`가 쓴다)으로 번역 파일을 검사한다면, 조사를 적을 문자열에
> `# xgettext: no-python-brace-format` 주석을 달아야 한다. `msgfmt`는 표준 포맷 스펙만 알아서 `{name:은}`이 든
> 번역을 오류로 본다. 주석은 `_(`가 있는 줄의 바로 윗줄에 적는다. 같은 줄 끝에 적으면 적용되지 않는다. 주석을
> 단 문자열은 `msgfmt`가 필드 이름을 검사하지 않는다.

조사는 `msgstr`에 적고, 번역 함수가 돌려준 문자열을 `format`에 넘긴다. 원문과 호출 코드는 다른 언어와 같다.

```python
# xgettext: no-python-brace-format
text = eunneun.format(_("{name} bought {item}."), name=name, item=item)
```

```po
#, no-python-brace-format
msgid "{name} bought {item}."
msgstr "{name:은} {item:을} 샀습니다."
```

Python 표준 `gettext`와 Babel은 중괄호 포맷을 검사하지 않으므로 주석이 필요 없다.

### 외부에서 받은 번역 파일

외부 번역가나 번역 플랫폼이 고칠 수 있는 `msgstr`은 믿을 수 없는 포맷 문자열이다. `{name:은}`을 `{user.password:은}`으로
바꾸면 비밀번호가 문장에 나오고, `{user.__init__.__globals__[SECRET]}`처럼 모듈의 전역 변수까지 읽을 수도 있다. 이런
문자열은 `attribute_access=False`인 인스턴스로 채운다. 속성이나 인덱스 접근이 있으면 값을 찾기 전에 `TemplateError`를 낸다.

```pycon
>>> class User:
...     name, password = "철수", "pw-1234"
>>> eunneun.format("{user.password:은} 로그인했습니다.", user=User())
'pw-1234는 로그인했습니다.'
>>> ko = Eunneun(attribute_access=False)
>>> ko.format("{user.password:은} 로그인했습니다.", user=User())
Traceback (most recent call last):
    ...
eunneun._errors.TemplateError: attribute_access=False이면 필드에 속성이나 인덱스 접근을 적을 수 없다: 'user.password'
>>> ko.format("{name:은} 로그인했습니다.", name=User().name)
'철수는 로그인했습니다.'

```

이 옵션이 막지 못하는 것이 있다.

- `{user}`와 `{user!r}`은 값의 `__format__`과 `__repr__`을 부른다. 객체를 넘기지 말고 문자열과 수만 넘긴다.
- 넘긴 이름은 전부 쓸 수 있다. 문장에 나오면 안 되는 값은 넘기지 않는다.
- 폭과 정밀도로 큰 문자열을 만들 수 있다(`{name:>1000000000}`). `str.format`과 같고 길이를 제한하지 않는다.

## 읽는 범위

앞말의 끝에서부터 보고, 조사 바로 앞에서 소리 나는 부분이 조사를 정한다.

**한글.** 완성형과 조합형(NFD) 음절을 읽는다. 홀로 있는 낱자모는 이름으로 읽는다(`ㄱ` → 기역).

**숫자.** 한자어 수사로 읽는다. 소수점 아래, 전화번호, 0으로 시작하는 숫자는 한 자리씩 읽는다. 숫자 뒤의 단위(`km`,
`%`, `℃`)와 앞의 통화 기호(`$`, `₩`, `€`)도 읽는다.

```pycon
>>> [attach(word, "은/는") for word in ("1,000", "3.14", "010-1234-5678", "5km", "50%", "$100")]
['1,000은', '3.14는', '010-1234-5678은', '5km는', '50%는', '$100는']

```

**영어.** 철자 규칙으로 읽는다. 전부 대문자인 짧은 토큰과 모음 글자가 없는 토큰은 글자 이름으로 읽는다(`API`,
`HTML`). 영문 뒤의 숫자(`MP3`, `Level 3`, `HTTP/3`)는 한 자리면 영어로(`MP3` → 스리), 두 자리 이상이면
한국어로(`F-16` → 십육) 읽는다. 규칙이 틀리는 흔한 말은 패키지에 든 예외 사전에 있다.

```pycon
>>> [attach(word, "은/는") for word in ("Java", "Slack", "NAVER", "GDPR", "iPhone", "F-16", "type")]
['Java는', 'Slack은', 'NAVER는', 'GDPR은', 'iPhone은', 'F-16은', 'type은']

```

**건너뛰는 것.** 따옴표, 문장부호, 공백, 이모지, HTML 태그, 마크다운 기호, 뒤에 붙은 괄호는 소리 나지 않으므로
건너뛴다. HTML 엔티티로 적은 따옴표와 공백(`&quot;`, `&#39;`, `&nbsp;`)도 건너뛴다. 괄호를 건너뛰고 남는 것이 없으면
괄호 안을 읽는다.

```pycon
>>> [attach(word, "은/는") for word in ("'사과'", "책(도서)", "<b>물</b>", "**사과**", "(책)", "책🍎")]
["'사과'는", '책(도서)은', '<b>물</b>은', '**사과**는', '(책)은', '책🍎은']

```

**읽지 않는 것.** 모름으로 답하고 두 형태를 함께 적는다. 발음을 알면 `reading`, `readings`, `resolver`로 준다.

- 한자, 가나, 그리스 문자, 키릴 문자와 발음 구별 부호가 붙은 로마자(`café`)
- 로마 숫자 문자(`Ⅲ`), 첨자와 지수(`5²`, `x^2`, `5<sup>2</sup>`), 분수 문자(`½`)
- 읽는 법이 여럿인 숫자: 분수 꼴(`1/2`, `1 / 2`), 시각(`10:30`), 날짜(`2024-12-24`, `2024. 12. 24.`, 문자열
  `2024.12`), 끝이 두 자리 이상인 버전 번호(`1.2.10`)
- 어느 쪽을 읽을지 알 수 없는 꼴: 띄어 쓴 대괄호(`공지 [사과]`), 화살괄호로 감싼 영어 제목(`영화 <Titanic>`,
  `책 <Big Fish>`)
- 그 밖의 HTML 엔티티(`caf&eacute;`, `&amp;`, `&lt;`)로 끝나는 앞말과 그 뒤의 숫자(`caf&eacute; 3`)
- 읽을 것이 없는 앞말: 빈 문자열, 공백, 이모지, 치환되지 않은 `{name}`
- 끝에서 1,000자 안에 읽을 글자가 없는 앞말

## 알려진 한계

추정은 틀릴 수 있다. 다음은 지금 잘못 읽는 대표적인 꼴이다. 전체 목록은
[틀리거나 읽지 못하는 입력](https://github.com/transcendi/eunneun/blob/main/docs/unresolved.md)에 있다.

- 세 글자 이하의 대문자 단어를 글자로 읽는다. `CAP`은 "캡"이 아니라 "시에이피"다. 예외 사전에 있는
  것(`TOP`, `APP`)은 맞는다.
- 숫자 뒤의 `M`, `G`, `T`, `px`, `in`은 뜻이 여럿이라 단위로 읽지 않는다. `5M`은 "미터"가 아니라 "엠"이다.
- 대소문자가 섞인 이름의 마지막 조각에는 예외 사전을 쓰지 않는다. `OpenJob`의 `Job`은 "잡"이 아니라 "조브"로 읽는다.
- `turnout`처럼 `out`으로 끝나는 합성어는 예외 사전에 있는 것(`layout`, `callout`)만 맞는다.
- 영어식으로 읽지 않는 사람 이름과 땅 이름은 철자로 알 수 없다.

이런 말이 자주 나오면 `readings`에 등록하고, 하나라도 틀리면 안 되면 `estimate=False`를 쓴다.

용언 활용, 띄어쓰기와 맞춤법 교정, 이미 완성된 문장에서 틀린 조사를 찾아 고치는 일은 하지 않는다.

## 오류

모두 `EunneunError`의 하위 클래스다.

| 예외 | 언제 |
|---|---|
| `JosaNotationError` (`ValueError`) | 알아볼 수 없는 조사 표기, 순서를 뒤집은 튜플 |
| `WordTypeError` (`TypeError`) | 앞말이 문자열도 수도 아님 |
| `ReadingError` (`ValueError`) | 준 발음이 한글로 끝나지 않음 |
| `TemplateError` (`ValueError`) | 포맷 문자열에 조사를 잘못 적음 |
| `UnknownWordError` | `on_unknown="raise"`일 때 앞말을 읽지 못함 |

잘못된 입력은 예외의 속성에 들어 있다. `ReadingError`는 `word`(낱말)와 `reading`(그 낱말의 발음), `JosaNotationError`는
`josa`, `UnknownWordError`는 `word`와 `josa`다. `ReadingError`의 `word`는 `readings`의 키나 `resolver`에 넘긴 낱말이라서,
큰 사전에서도 어느 줄이 잘못됐는지 찾을 수 있다. 메시지에는 긴 입력을 줄여 싣고, 문자열이 아닌
객체를 잘못 넘겼으면 값 대신 타입만 적는다.

```pycon
>>> Eunneun(readings={"datadog": "데이터독", "slack": "slack"})
Traceback (most recent call last):
    ...
eunneun._errors.ReadingError: 'slack'의 발음을 읽을 수 없다: 'slack'. 발음은 한글 음절로 끝나는 문자열이거나 UNKNOWN이 아닌 Batchim이어야 한다

```

`Eunneun`의 옵션 값이 잘못됐으면 내장 `ValueError`나 `TypeError`다. 켜고 끄는 옵션(`estimate`, `irregular`,
`attribute_access`)은 `True`와 `False`만 받는다. 환경 변수에서 읽은 `"false"`를 그대로 넘기면 `TypeError`다.

## 버전

같은 버전은 같은 입력에 언제나 같은 결과를 낸다. 규칙이나 예외 사전이 바뀌어 출력이 달라지는 릴리스는
[변경 내역](https://github.com/transcendi/eunneun/blob/main/CHANGELOG.md)에 달라지는 낱말을 적는다.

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

README와 `docs/`의 예제도 `pytest`가 doctest로 돌린다.

2판 벡터의 항목별 결과는 `tests/snapshots/v2.json`과 비교한다. 출력이 달라지는 변경을 의도했으면 기준 파일을
다시 만들어 같은 커밋에 넣는다.

```console
uv run python tools/snapshot_v2.py --update
```

릴리스 절차는 [docs/release.md](https://github.com/transcendi/eunneun/blob/main/docs/release.md)에 있다.

## 라이선스

MIT다. 저장소의 `LICENSE`와 `NOTICE.md`를 본다.
