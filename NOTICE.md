# 고지

이 패키지와 저장소에 담은 외부 자료의 출처를 적는다.

## 국립국어원 외래어 표기 용례

- 출처: 국립국어원 > 한국어 어문 규범 > 외래어 표기법 > 용례 찾기
  (<https://www.korean.go.kr/kornorms/example/exampleList.do?regltn_code=0003>)
- 받는 방법: 용례 찾기 화면의 엑셀 내려받기(`tools/kornorms_fetch.py`). 받은 파일과 거르고 나눈 결과는
  저장소에 두지 않는다.
- 저장소의 `vectors/v2/kornorms_ids.json`(2판 세트의 표본)과 `vectors/kornorms/folds.json`(개발용 풀과
  검증 폴드)에는 항목 ID와 유형만 있다. 낱말과 발음은 담지 않는다.
- 영어 철자 규칙은 이 용례의 개발용 표본에서 끝 철자마다 끝소리를 세어 정했다.
- 예외 사전(`src/eunneun/_lexicon_data.py`)의 낱말 가운데 여덟 개는 이 용례에서 가져왔다. 한 건씩 검토해서 골랐고,
  발음은 용례의 한글 표기다: `haccp`(해썹), `watt`(와트), `philippines`(필리핀), `winnipeg`(위니펙),
  `nunavut`(누나부트), `cossack`(코사크), `hideout`(하이드아웃), `chalamet`(샬라메).

## 행동 강령

- `CODE_OF_CONDUCT.md`는 기여자 서약(Contributor Covenant) 3.0의 공식 한국어판이다
  (<https://www.contributor-covenant.org/ko/version/3/0/code_of_conduct/>, CC BY-SA 4.0). 신고 방법을 적고 안내용
  주석을 지운 것 말고는 고치지 않았다. 저장소에만 있고 배포본에는 넣지 않는다.
