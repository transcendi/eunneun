# 고지

이 패키지와 저장소에 담은 외부 자료의 출처를 적는다.

## 국립국어원 외래어 표기 용례

- 출처: 국립국어원 > 한국어 어문 규범 > 외래어 표기법 > 용례 찾기
  (<https://www.korean.go.kr/kornorms/example/exampleList.do?regltn_code=0003>)
- 받는 방법: 용례 찾기 화면의 엑셀 내려받기(`tools/kornorms_fetch.py`). 받은 파일과 거르고 나눈 결과는
  저장소에 두지 않는다.
- 저장소의 `vectors/v2/kornorms_ids.json`(2판 세트의 표본)과 `vectors/kornorms/folds.json`(개발용 풀과
  검증 폴드)에는 항목 ID와 유형만 있다. 낱말과 발음은 담지 않는다.
- 영어 철자 규칙은 이 용례의 개발용 표본에서 끝 철자마다 끝소리를 세어 정했다. 낱말과 발음을 옮겨 적지는
  않았다.
- 예외 사전(`src/eunneun/lexicon.txt`)에는 아직 용례에서 가져온 낱말이 없다. 넣게 되면 여기에 적는다.
