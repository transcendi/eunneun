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
handbag      핸드백  bag의 합성어
airbag       에어백  bag의 합성어
mpeg         엠펙  단어로 읽는 약어
good         굿  wood와 같은 꼴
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
out          아웃  scout와 같은 꼴. opt-out처럼 이어 적은 말의 끝에도 온다

# ── 상표와 서비스
gitlab        깃랩  lab의 합성어. b 규칙은 받침 없음
airpods       에어팟  복수형의 s를 읽지 않는다
airpod        에어팟  ipod과 같은 꼴
homepod       홈팟  ipod과 같은 꼴
earpods       이어팟  복수형의 s를 읽지 않는다
matlab        매트랩  lab의 합성어. b 규칙은 받침 없음
jupyterlab    주피터랩  lab의 합성어. b 규칙은 받침 없음
colab         코랩  lab과 같은 꼴
ahnlab        안랩  lab의 합성어. b 규칙은 받침 없음
chzzk         치지직  규칙은 모음 글자가 없으면 글자 이름으로 읽는다
soop          숲  모음 둘+p 규칙은 받침 없음
imweb         아임웹  web의 합성어. b 규칙은 받침 없음
codeit        코드잇  모음 둘+t 규칙은 받침 없음
postype       포스타입  type과 같은 꼴
admob         애드몹  mob의 합성어. b 규칙은 받침 없음
alimtalk      알림톡  kakaotalk과 같은 꼴
channeltalk   채널톡  kakaotalk과 같은 꼴
logitech      로지텍  postech과 같은 꼴
buick         뷰익  모음 둘+ck 규칙은 받침 없음
upbit         업비트  bit의 합성어. 모음+t 규칙은 받침
bybit         바이비트  bit의 합성어. 모음+t 규칙은 받침
fitbit        핏비트  bit의 합성어. 모음+t 규칙은 받침
lotte         롯데  모음+tte 규칙은 받침
schick        쉬크  모음+ck 규칙은 받침
passat        파사트  모음+t 규칙은 받침
fiat          피아트  모음+t 규칙은 받침
tissot        티쏘  프랑스어식
hublot        위블로  프랑스어식
chaumet       쇼메  프랑스어식
piaget        피아제  프랑스어식
longines      론진  프랑스어식. s 규칙은 받침 없음
montblanc     몽블랑  프랑스어식
longchamp     롱샴  프랑스어식
avene         아벤느  프랑스어식. ne 규칙은 받침
blackyak      블랙야크  yak의 합성어. 모음+k 규칙은 받침
absolut       앱솔루트  모음+t 규칙은 받침
glenfiddich   글렌피딕  모음+ch 규칙은 받침 없음
miele         밀레  le 규칙은 ㄹ
creuset       크루제  프랑스어식. 르크루제(Le Creuset)
bighit        빅히트  hit의 합성어. 모음+t 규칙은 받침
bioshock      바이오쇼크  shock의 합성어. 모음+ck 규칙은 받침
ragnarok      라그나로크  모음+k 규칙은 받침
hadoop        하둡  모음 둘+p 규칙은 받침 없음
sqoop         스쿱  hadoop과 같은 꼴
spongebob     스폰지밥  b 규칙은 받침 없음
aeroflot      아에로플로트  모음+t 규칙은 받침
hangouts      행아웃  복수형의 s를 읽지 않는다
compaq        컴팩  q 규칙은 받침 없음
thyssenkrupp  티센크루프  모음+pp 규칙은 받침
laurent       로랑  프랑스어식. 이브 생로랑(Yves Saint Laurent)
garcons       가르송  프랑스어식. 꼼데가르송(Comme des Garcons)
marant        마랑  프랑스어식. 이자벨마랑(Isabel Marant)
kitsune       키츠네  ne 규칙은 받침. 메종 키츠네(Maison Kitsune)
acne          아크네  상표 이름. ne 규칙은 받침
musume        무스메  me 규칙은 받침. 우마무스메(Uma Musume)

# ── 개발·업무 용어
cronjob      크론잡  job의 합성어. b 규칙은 받침 없음
datatype     데이터타입  type의 합성어
subtype      서브타입  type의 합성어
stereotype   스테레오타입  type의 합성어
truetype     트루타입  type의 합성어
opentype     오픈타입  type의 합성어
factcheck    팩트체크  check의 합성어
healthcheck  헬스체크  check의 합성어
typecheck    타입체크  check의 합성어
crosscheck   크로스체크  check의 합성어
doublecheck  더블체크  check의 합성어
spellcheck   스펠체크  check의 합성어
precheck     프리체크  check의 합성어
subgroup     서브그룹  group의 합성어
workgroup    워크그룹  group의 합성어
newsgroup    뉴스그룹  group의 합성어
cgroup       시그룹  group의 합성어
kilobit      킬로비트  bit의 합성어
megabit      메가비트  bit의 합성어
gigabit      기가비트  bit의 합성어
terabit      테라비트  bit의 합성어
kilowatt     킬로와트  watt의 합성어
megawatt     메가와트  watt의 합성어
gigawatt     기가와트  watt의 합성어
darkweb      다크웹  web의 합성어. b 규칙은 받침 없음
deepweb      딥웹  web의 합성어. b 규칙은 받침 없음

# ── 음식
sorbet        소르베  프랑스어식
cabernet      카베르네  프랑스어식
escargot      에스카르고  프랑스어식
confit        콩피  프랑스어식
brut          브뤼  프랑스어식
blanc         블랑  프랑스어식. 소비뇽 블랑(Sauvignon Blanc)
souffle       수플레  le 규칙은 ㄹ
nougat        누가  프랑스어식
meringue      머랭  e 규칙은 받침 없음
canele        카늘레  le 규칙은 ㄹ
millefeuille  밀푀유  le 규칙은 ㄹ
ratatouille   라타투유  le 규칙은 ㄹ
vongole       봉골레  le 규칙은 ㄹ
penne         펜네  ne 규칙은 받침
linguine      링귀니  ne 규칙은 받침
fettuccine    페투치네  ne 규칙은 받침
tagliatelle   탈리아텔레  le 규칙은 ㄹ
pappardelle   파파르델레  le 규칙은 ㄹ
farfalle      파르팔레  le 규칙은 ㄹ
orecchiette   오레키에테  모음+tte 규칙은 받침
minestrone    미네스트로네  ne 규칙은 받침
mascarpone    마스카르포네  ne 규칙은 받침
panettone     파네토네  ne 규칙은 받침
calzone       칼초네  ne 규칙은 받침
guacamole     과카몰레  le 규칙은 ㄹ
chipotle      치폴레  le 규칙은 ㄹ
edamame       에다마메  me 규칙은 받침
sesame        세서미  me 규칙은 받침
bourgogne     부르고뉴  ne 규칙은 받침

# ── 일상, 예술, 운동, 과학
mascot       마스코트  모음+t 규칙은 받침
bidet        비데  프랑스어식
merit        메리트  모음+t 규칙은 받침
wit          위트  git과 같은 꼴
hijab        히잡  b 규칙은 받침 없음
niqab        니캅  b 규칙은 받침 없음
baobab       바오밥  b 규칙은 받침 없음
yak          야크  모음+k 규칙은 받침
tongue       텅  e 규칙은 받침 없음
nightclub    나이트클럽  club의 합성어
fanclub      팬클럽  club의 합성어
bookclub     북클럽  club의 합성어
flashmob     플래시몹  mob의 합성어. b 규칙은 받침 없음
sandbag      샌드백  bag의 합성어
teabag       티백  bag의 합성어
beanbag      빈백  bag의 합성어
ecobag       에코백  bag의 합성어
objet        오브제  프랑스어식
pierrot      피에로  프랑스어식
marionette   마리오네트  모음+tte 규칙은 받침
biennale     비엔날레  le 규칙은 ㄹ
triennale    트리엔날레  le 규칙은 ㄹ
cantabile    칸타빌레  le 규칙은 ㄹ
gavotte      가보트  모음+tte 규칙은 받침
salome       살로메  me 규칙은 받침
turandot     투란도트  모음+t 규칙은 받침
tricot       트리코  프랑스어식
mitt         미트  모음+tt 규칙은 받침
putt         퍼트  모음+tt 규칙은 받침
polyp        폴립  y를 모음으로 세지 않아 p 규칙은 받침 없음
aftershock   애프터쇼크  shock의 합성어
sputnik      스푸트니크  모음+k 규칙은 받침
chinook      치누크  ook 규칙은 받침
franc        프랑  프랑스어식. 화폐 단위
sanskrit     산스크리트  모음+t 규칙은 받침
proletariat  프롤레타리아트  모음+t 규칙은 받침
precariat    프레카리아트  proletariat와 같은 꼴
carnot       카르노  프랑스어식. 카르노 사이클(Carnot cycle)

# ── 널리 알려진 지명
marseille   마르세유  le 규칙은 ㄹ
brussels    브뤼셀  s 규칙은 받침 없음
beirut      베이루트  모음+t 규칙은 받침
arles       아를  s 규칙은 받침 없음
hallstatt   할슈타트  모음+tt 규칙은 받침
zermatt     체르마트  모음+tt 규칙은 받침
innsbruck   인스브루크  모음+ck 규칙은 받침
dubrovnik   두브로브니크  모음+k 규칙은 받침
seychelles  세이셸  s 규칙은 받침 없음
ubud        우붓  d 규칙은 받침 없음
penh        펜  h 규칙은 받침 없음. 프놈펜(Phnom Penh)
quoc        꾸옥  모음 둘+c 규칙은 받침 없음. 푸꾸옥(Phu Quoc)
hakone      하코네  ne 규칙은 받침

# ── 단어로 읽는 약어
gatt    가트  모음+tt 규칙은 받침
jasdaq  자스닥  nasdaq과 같은 꼴
LiDAR   라이다  규칙은 끝의 DAR을 글자로 읽는다
FinFET  핀펫  규칙은 끝의 FET을 글자로 읽는다

# ── 세 글자 이하의 대문자 단어
MAP  맵  대문자 세 글자지만 단어로 읽는다
CUP  컵  대문자 세 글자지만 단어로 읽는다
BAR  바  대문자 세 글자지만 단어로 읽는다. R 규칙은 ㄹ
AIR  에어  대문자 세 글자지만 단어로 읽는다. R 규칙은 ㄹ
ONE  원  대문자 세 글자지만 단어로 읽는다. IZ*ONE, WANNA ONE의 끝에도 온다
NOR  노어  대문자 세 글자지만 단어로 읽는다. R 규칙은 ㄹ

# ── out으로 끝나는 합성어
callout    콜아웃  out으로 끝나는 합성어
rollout    롤아웃  out으로 끝나는 합성어
printout   프린트아웃  out으로 끝나는 합성어
fallout    폴아웃  out으로 끝나는 합성어
handout    핸드아웃  out으로 끝나는 합성어
dropout    드롭아웃  out으로 끝나는 합성어
lockout    로크아웃  out으로 끝나는 합성어
payout     페이아웃  out으로 끝나는 합성어
cutout     컷아웃  out으로 끝나는 합성어
breakout   브레이크아웃  out으로 끝나는 합성어
bailout    베일아웃  out으로 끝나는 합성어
walkout    워크아웃  out으로 끝나는 합성어
buyout     바이아웃  out으로 끝나는 합성어
signout    사인아웃  out으로 끝나는 합성어
optout     옵트아웃  out으로 끝나는 합성어
sellout    셀아웃  out으로 끝나는 합성어
shutout    셧아웃  out으로 끝나는 합성어
strikeout  스트라이크아웃  out으로 끝나는 합성어
fadeout    페이드아웃  out으로 끝나는 합성어
whiteout   화이트아웃  out으로 끝나는 합성어
brownout   브라운아웃  out으로 끝나는 합성어
blowout    블로아웃  out으로 끝나는 합성어
washout    워시아웃  out으로 끝나는 합성어
hangout    행아웃  out으로 끝나는 합성어
lookout    룩아웃  out으로 끝나는 합성어
holdout    홀드아웃  out으로 끝나는 합성어
dugout     더그아웃  out으로 끝나는 합성어
tryout     트라이아웃  out으로 끝나는 합성어
readout    리드아웃  out으로 끝나는 합성어
fanout     팬아웃  out으로 끝나는 합성어
scaleout   스케일아웃  out으로 끝나는 합성어
spinout    스핀아웃  out으로 끝나는 합성어
standout   스탠드아웃  out으로 끝나는 합성어
pinout     핀아웃  out으로 끝나는 합성어
stockout   스톡아웃  out으로 끝나는 합성어
phaseout   페이즈아웃  out으로 끝나는 합성어
wipeout    와이프아웃  out으로 끝나는 합성어
without    위드아웃  out으로 끝나는 합성어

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
