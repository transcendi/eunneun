"""예외 사전의 내용. `_lexicon.py`가 처음 쓸 때 불러온다."""

TEXT = """\
# 예외 사전. 철자 규칙이 틀리는 말만 적는다. 읽는 법이 갈려 끝소리가 달라지는 말은 적지 않는다.
# 한 줄에 낱말, 한글 발음, 메모(넣은 까닭이나 출처)를 공백으로 띄워 적는다.
# 소문자로 적은 낱말은 대소문자를 가리지 않고 맞추고, 대문자가 든 낱말은 그대로일 때만 맞춘다.

# ── 2판 세트의 영어 항목에서 규칙이 틀린 말
check       체크  1판 영어. 모음+ck 규칙은 받침
web         웹  1판 영어. b 규칙은 받침 없음
group       그룹  1판 영어. 모음 둘+p 규칙은 받침 없음
type        타입  1판 영어. pipe와 같은 꼴
bit         비트  1판 영어. git과 같은 꼴
kit         키트  1판 영어. git과 같은 꼴
big         빅  1판 영어. g 규칙은 받침 없음
bag         백  1판 영어. g 규칙은 받침 없음
theme       테마  1판 영어. me 규칙은 받침
chevrolet   쉐보레  1판 영어. 프랑스어식
ballet      발레  1판 영어. 프랑스어식
buffet      뷔페  1판 영어. 프랑스어식
debut       데뷔  1판 영어. 프랑스어식
restaurant  레스토랑  1판 영어. 프랑스어식
croissant   크루아상  1판 영어. 프랑스어식
jpeg        제이펙  약어. 단어로 읽는다
wysiwyg     위지윅  약어. 단어로 읽는다
postech     포스텍  약어. 단어로 읽는다
ZIP         집  약어. 대문자 세 글자지만 단어로 읽는다
GET         겟  대문자 단어. 세 글자지만 단어로 읽는다
PUT         풋  대문자 단어
HOT         핫  대문자 단어
readme      리드미  대문자 단어. me 규칙은 받침
NET         넷  기호 포함(.NET). 대문자 세 글자지만 단어로 읽는다
ioniq       아이오닉  한글 혼합(현대 IONIQ). q 규칙은 받침 없음

# ── 널리 알려진 예외
beret        베레  프랑스어식
cabaret      카바레  프랑스어식
chalet       샬레  프랑스어식
crochet      크로셰  프랑스어식
gourmet      구르메  프랑스어식
depot        디포  프랑스어식
tarot        타로  프랑스어식
merlot       메를로  프랑스어식
pinot        피노  프랑스어식
monet        모네  프랑스어식
filet        필레  프랑스어식
hit          히트  git과 같은 꼴
bat          배트  chat과 같은 꼴
mat          매트  chat과 같은 꼴
jet          제트  market과 같은 꼴
knit         니트  git과 같은 꼴
circuit      서킷  suit와 같은 꼴
biscuit      비스킷  suit와 같은 꼴
tweet        트윗  street와 같은 꼴
retweet      리트윗  street와 같은 꼴
duet         듀엣  suit와 같은 꼴
deep         딥  jeep과 같은 꼴
sleep        슬립  jeep과 같은 꼴
keep         킵  jeep과 같은 꼴
heap         힙  jeep과 같은 꼴
geek         긱  week와 같은 꼴
quick        퀵  qu 뒤의 모음 하나
toeic        토익  단어로 읽는 약어
layout       레이아웃  out으로 끝나는 합성어
logout       로그아웃  out으로 끝나는 합성어
timeout      타임아웃  out으로 끝나는 합성어
checkout     체크아웃  out으로 끝나는 합성어
about        어바웃  scout와 같은 꼴
workout      워크아웃  out으로 끝나는 합성어
knockout     녹아웃  out으로 끝나는 합성어
burnout      번아웃  out으로 끝나는 합성어
takeout      테이크아웃  out으로 끝나는 합성어
blackout     블랙아웃  out으로 끝나는 합성어
shock        쇼크  block과 같은 꼴
knock        노크  block과 같은 꼴
kakaotalk    카카오톡  talk(토크)와 같은 꼴
chic         시크  music과 같은 꼴
technique    테크닉  unique와 같은 꼴
prototype    프로토타입  type의 합성어
europe       유럽  pipe와 같은 꼴
chocolate    초콜릿  update와 같은 꼴
template     템플릿  update와 같은 꼴
private      프라이빗  update와 같은 꼴
latte        라테  모음+tte 규칙은 받침
matte        매트  모음+tte 규칙은 받침
palette      팔레트  모음+tte 규칙은 받침
cassette     카세트  모음+tte 규칙은 받침
baguette     바게트  모음+tte 규칙은 받침
chile        칠레  le 규칙은 ㄹ
nestle       네슬레  le 규칙은 ㄹ
finale       피날레  le 규칙은 ㄹ
ukulele      우쿨렐레  le 규칙은 ㄹ
anime        아니메  me 규칙은 받침
acme         애크미  me 규칙은 받침
ukraine      우크라이나  ne 규칙은 받침
anemone      아네모네  ne 규칙은 받침
munich       뮌헨  도시 이름
gig          긱  blog와 같은 꼴
handbag      핸드백  bag의 합성어
airbag       에어백  bag의 합성어
mpeg         엠펙  단어로 읽는 약어
good         굿  wood와 같은 꼴
god          갓  pad와 같은 꼴
ipod         아이팟  pad와 같은 꼴
job          잡  hub와 같은 꼴
lab          랩  hub와 같은 꼴
club         클럽  hub와 같은 꼴
tab          탭  hub와 같은 꼴
pub          펍  hub와 같은 꼴
grab         그랩  hub와 같은 꼴
kebab        케밥  hub와 같은 꼴
arab         아랍  hub와 같은 꼴
nasdaq       나스닥  단어로 읽는 약어
kosdaq       코스닥  단어로 읽는 약어
ok           오케이  글자로 읽는다. 소문자 ok는 모음+k 규칙에 걸린다
Mr           미스터  줄임말
Dr           닥터  줄임말
Jr           주니어  줄임말
APP          앱  대문자 세 글자지만 단어로 읽는다
TOP          톱  대문자 세 글자지만 단어로 읽는다
TIP          팁  대문자 세 글자지만 단어로 읽는다
UP           업  대문자 두 글자지만 단어로 읽는다
OUT          아웃  대문자 세 글자지만 단어로 읽는다

# ── 국립국어원 외래어 표기 용례에서 규칙이 틀린 말. 발음은 용례의 한글 표기다(NOTICE.md)
haccp        해썹  용례(일반 용어). 단어로 읽는 약어
watt         와트  용례(인명). 단위 이름으로도 널리 쓴다. 모음+tt 규칙은 받침
philippines  필리핀  용례(지명). s 규칙은 받침 없음
winnipeg     위니펙  용례(지명). g 규칙은 받침 없음
nunavut      누나부트  용례(지명). 모음+t 규칙은 받침
cossack      코사크  용례(지명). 모음+ck 규칙은 받침
hideout      하이드아웃  용례(지명). out으로 끝나는 합성어
chalamet     샬라메  용례(인명). 프랑스어식
"""
