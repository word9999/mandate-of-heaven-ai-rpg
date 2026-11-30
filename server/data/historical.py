"""역사 인물과 184년 소식.

source 표시: "정사" / "연의" / "정사+연의" / "추정".
1단계에는 탁군의 유비·관우·장비와 거록의 장각만 넣었다. 3단계에서 크게 늘린다.
생년이 기록에 없는 인물은 '추정'으로 표시했다.
"""

from engine.calendar import to_ord

HISTORICAL_FIGURES = [
    {
        "key": "liubei",
        "name": "유비", "courtesy": "현덕", "gender": "male",
        "birth_year": 161, "birth_source": "정사",
        "location": "takgun", "home": "takgun",
        "family_type": "명문", "status": "몰락한 한 황실의 먼 종친",
        "occupation": "돗자리와 짚신을 짜서 파는 사람",
        "title": "귀가 유난히 큰 젊은이",
        "source": "정사+연의",
        "attributes": {"통솔": 74, "무력": 68, "지력": 72, "정치": 76, "매력": 97},
        "personality": {"도덕": 75, "야망": 80, "충성": 70, "사교": 85, "대담": 65},
        "traits": ["인덕", "의리", "야심가", "속내를 드러내지 않음"],
        "speech": "말수가 적고 겸손하다. 상대를 존중하는 말씨를 쓰지만, 가끔 품은 뜻이 큰 말이 새어 나온다. 기쁨과 노여움을 얼굴에 잘 드러내지 않는다.",
        "goals": ["어지러운 세상에서 한 황실을 바로 세울 기회를 찾는다"],
        "bio": "중산정왕 유승의 후손이라 하나 집안이 몰락해 어머니와 함께 돗자리를 짜며 산다. 노식에게 글을 배운 적이 있다.",
        "appearance": {
            "face_shape": "관옥(冠玉)처럼 희고 반듯한 얼굴",
            "forehead": "넓고 반듯한 이마",
            "cheekbones": "매끈하게 이어진 볼",
            "jawline": "단정한 턱",
            "eyes": "눈꼬리가 옆으로 길게 빠져, 눈을 돌리면 제 귀가 보일 듯한 눈",
            "gaze": "온화하지만 속을 짐작하기 어려운 눈빛",
            "eyebrows": "가지런한 눈썹",
            "nose": "곧은 코",
            "lips": "연지를 바른 듯 붉은 입술",
            "lip_habit": "좀처럼 말이 없고, 웃어도 입가만 살짝 움직인다",
            "skin": "희고 맑은 피부",
            "marks": [],
            "hair_color": "검은 머리",
            "hair_style": "상투를 틀고 낡은 건(巾)을 둘렀다",
            "beard": "수염이 거의 없다",
            "height": "7척 5촌의 키",
            "physique": "팔이 유난히 길어 손이 무릎 아래까지 내려온다",
            "voice": "낮고 차분한 목소리",
            "distinctive": ["어깨에 닿을 만큼 늘어진 큰 귓불", "무릎 아래까지 닿는 긴 팔"],
            "impression": ["온화한", "속을 알 수 없는"],
            "clothing": "깨끗하게 빨아 입은 낡은 베옷",
        },
    },
    {
        "key": "guanyu",
        "name": "관우", "courtesy": "운장", "gender": "male",
        "birth_year": 160, "birth_source": "추정",
        "location": "takgun", "home": "hedong",
        "family_type": "고아", "status": "고향을 떠나 떠도는 사내",
        "occupation": "떠돌이",
        "title": "수염이 긴 붉은 얼굴의 사내",
        "source": "정사+연의",
        "attributes": {"통솔": 92, "무력": 97, "지력": 74, "정치": 60, "매력": 88},
        "personality": {"도덕": 70, "야망": 45, "충성": 95, "사교": 35, "대담": 85},
        "traits": ["용맹", "의리", "오만", "충직"],
        "speech": "말이 짧고 위엄이 있다. 낯선 이에게 쉽게 마음을 열지 않으며, 의롭지 않은 일에는 차갑게 대한다. 자존심이 매우 강하다.",
        "goals": ["뜻을 함께할 사람을 찾는다"],
        "bio": "하동 해량 사람. 고향에서 권세를 믿고 행패 부리던 자를 죽이고 여러 해 강호를 떠돌았다고 한다(연의).",
        "appearance": {
            "face_shape": "잘 익은 대추처럼 붉은 얼굴",
            "forehead": "넓은 이마",
            "cheekbones": "",
            "jawline": "굳게 다문 턱",
            "eyes": "봉황처럼 끝이 길게 올라간 눈(단봉안)",
            "gaze": "위엄이 서려 함부로 마주 보기 어렵다",
            "eyebrows": "누에가 누운 듯 굵고 휘어진 눈썹(와잠미)",
            "nose": "곧은 코",
            "lips": "연지를 바른 듯 붉은 입술",
            "lip_habit": "말하기 전에 수염을 한 번 쓸어내린다",
            "skin": "붉은빛이 도는 피부",
            "marks": [],
            "hair_color": "검은 머리",
            "hair_style": "상투를 틀고 녹색 건을 둘렀다",
            "beard": "가슴까지 내려오는 두 자 길이의 수염",
            "height": "9척에 이르는 큰 키",
            "physique": "어깨가 넓고 우람한 몸",
            "voice": "묵직하고 낮은 목소리",
            "distinctive": ["가슴까지 드리운 두 자 길이의 수염", "대추처럼 붉은 얼굴"],
            "impression": ["위엄 있는", "강렬한"],
            "clothing": "먼지가 앉은 녹색 전포",
        },
    },
    {
        "key": "zhangfei",
        "name": "장비", "courtesy": "익덕", "gender": "male",
        "birth_year": 165, "birth_source": "추정",
        "location": "takgun", "home": "takgun",
        "family_type": "호족", "status": "탁군의 부유한 장사꾼",
        "occupation": "술과 돼지고기를 파는 사람(연의)",
        "title": "고리눈에 범 수염을 한 사내",
        "source": "정사+연의",
        "attributes": {"통솔": 84, "무력": 98, "지력": 42, "정치": 25, "매력": 50},
        "personality": {"도덕": 55, "야망": 55, "충성": 90, "사교": 60, "대담": 95},
        "traits": ["용맹", "충동", "호탕", "의리"],
        "speech": "목소리가 우레처럼 크고 거침이 없다. 생각보다 말과 주먹이 먼저 나간다. 마음에 들면 호탕하게 웃으며 술을 권한다. 선비는 존중하지만 아랫사람에게는 거칠다.",
        "goals": ["천하의 영웅과 어울려 큰일을 해 본다"],
        "bio": "탁군 사람. 집안에 재물이 넉넉하여 장원과 술과 고기를 다룬다고 한다(연의).",
        "appearance": {
            "face_shape": "표범처럼 둥글고 큰 머리",
            "forehead": "넓은 이마",
            "cheekbones": "",
            "jawline": "제비 턱처럼 아래가 튀어나온 턱",
            "eyes": "고리처럼 둥글고 부리부리한 눈(환안)",
            "gaze": "눈을 부릅뜨면 사람이 저절로 물러선다",
            "eyebrows": "숱이 많고 두꺼운 눈썹",
            "nose": "콧방울이 넓은 코",
            "lips": "크고 시원한 입",
            "lip_habit": "크게 웃을 때 고개를 젖힌다",
            "skin": "검붉게 그을린 피부",
            "marks": [],
            "hair_color": "뻣뻣하고 굵은 검은 머리",
            "hair_style": "대충 묶어 올린 상투",
            "beard": "범의 수염처럼 사방으로 뻗친 수염",
            "height": "8척의 큰 키",
            "physique": "말이 내달리는 듯한 기세의 우람한 몸",
            "voice": "우레 같은 목소리",
            "distinctive": ["범의 수염처럼 뻗친 수염", "고리처럼 둥근 눈"],
            "impression": ["호방한", "강렬한"],
            "clothing": "소매를 걷어붙인 검은 포",
        },
    },
    {
        "key": "zhangjue",
        "name": "장각", "courtesy": "", "gender": "male",
        "birth_year": 140, "birth_source": "추정",
        "location": "georok", "home": "georok",
        "family_type": "농민", "status": "태평도 교주, 천공장군",
        "occupation": "태평도의 대현량사",
        "title": "누런 두건의 도인",
        "source": "정사+연의",
        "accessible": False,
        "attributes": {"통솔": 78, "무력": 30, "지력": 84, "정치": 70, "매력": 95},
        "personality": {"도덕": 40, "야망": 95, "충성": 20, "사교": 80, "대담": 85},
        "traits": ["야심가", "카리스마", "책략가"],
        "speech": "엄숙하고 예언하듯 말한다. '창천은 이미 죽었으니 황천이 마땅히 서리라'는 구호를 내건다.",
        "goals": ["한나라를 무너뜨리고 황천의 세상을 연다"],
        "bio": "부적과 물로 병을 고쳐 수십만 신도를 모았다. 신도를 36방으로 나누어 다스린다.",
        "appearance": {
            "face_shape": "길쭉하고 마른 얼굴",
            "forehead": "넓은 이마",
            "cheekbones": "광대가 높고 날카로운 볼",
            "jawline": "길게 내려온 턱",
            "eyes": "깊게 들어가 그늘이 진 눈",
            "gaze": "상대를 꿰뚫듯 오래 응시한다",
            "eyebrows": "희끗한 긴 눈썹",
            "nose": "매부리처럼 살짝 휜 코",
            "lips": "얇은 입술",
            "lip_habit": "말하기 전에 눈을 감았다 뜬다",
            "skin": "핏기 없이 창백한 피부",
            "marks": [],
            "hair_color": "희끗희끗 센 머리",
            "hair_style": "누런 두건을 둘렀다",
            "beard": "가늘고 긴 수염",
            "height": "7척 남짓한 키",
            "physique": "마른 몸",
            "voice": "낮고 울림이 있는 목소리",
            "distinctive": ["누런 두건", "아홉 마디 지팡이(구절장)"],
            "impression": ["신비로운", "섬뜩한"],
            "clothing": "누런 도포",
        },
    },
]

from data.figures184 import MORE_FIGURES  # noqa: E402

HISTORICAL_FIGURES += MORE_FIGURES
from data.figures189 import FIGURES_189  # noqa: E402

for _f in FIGURES_189:
    _f.setdefault("bio_year", 189)  # 이 해 무렵의 처지로 적은 해설 (그 전에는 본인 입으로 말하지 못한다)
HISTORICAL_FIGURES += FIGURES_189
from data.figures193 import FIGURES_193  # noqa: E402

for _f in FIGURES_193:
    _f.setdefault("bio_year", 193)  # 이 해 무렵의 처지로 적은 해설 (그 전에는 본인 입으로 말하지 못한다)
HISTORICAL_FIGURES += FIGURES_193
from data.figures201 import FIGURES_201  # noqa: E402

for _f in FIGURES_201:
    _f.setdefault("bio_year", 201)  # 이 해 무렵의 처지로 적은 해설 (그 전에는 본인 입으로 말하지 못한다)
HISTORICAL_FIGURES += FIGURES_201
from data.figures209 import FIGURES_209  # noqa: E402

for _f in FIGURES_209:
    _f.setdefault("bio_year", 209)  # 이 해 무렵의 처지로 적은 해설 (그 전에는 본인 입으로 말하지 못한다)
HISTORICAL_FIGURES += FIGURES_209

# 1단계 소식 목록. 3단계부터는 engine/history.py의 조건부 사건이 소식을 만든다.
# (여기 남은 것은 게임 시작 전에 이미 일어난 일과, 예전 저장 파일과의 호환용)
# (3단계부터는 조건이 맞을 때만 일어나는 '조건부 사건'으로 바뀐다.)
NEWS = [
    {"id": "mayuan", "date": to_ord(184, 2, 1), "origin": "hanam", "source": "정사",
     "text": "낙양에서 태평도의 마원의가 내응을 꾸미다 발각되어 거열형을 당했다. 그와 엮인 자 천여 명이 잡혀 죽었다.",
     "distorted": "낙양에서 요사스러운 도인 수천 명이 한꺼번에 목이 잘렸다더라."},
    {"id": "uprising", "date": to_ord(184, 2, 5), "origin": "georok", "source": "정사",
     "text": "거록의 장각이 스스로 천공장군이라 칭하고 36방의 신도와 함께 일제히 일어났다. 모두 누런 두건을 둘렀다.",
     "distorted": "장각이라는 신선이 하늘에서 누런 비를 내리게 하여 관군이 모두 눈이 멀었다더라."},
    {"id": "hejin", "date": to_ord(184, 3, 3), "origin": "hanam", "source": "정사",
     "text": "조정이 하진을 대장군으로 삼아 낙양을 지키게 하고, 도읍 둘레 여덟 관문에 도위를 두었다.",
     "distorted": "대장군이 된 하진이 원래 돼지 잡던 백정이었다더라."},
    {"id": "danggo", "date": to_ord(184, 3, 10), "origin": "hanam", "source": "정사",
     "text": "황보숭의 건의로 당고(黨錮)의 금령이 풀려, 벼슬길이 막혔던 선비들이 사면되었다.",
     "distorted": "갇혀 있던 선비들이 모두 풀려나 황건과 손을 잡는다더라."},
    {"id": "recruit_youzhou", "date": to_ord(184, 3, 5), "origin": "takgun", "source": "연의",
     "text": "유주 태수 유언이 황건을 막기 위해 의병을 모은다는 방(榜)이 탁현에 나붙었다.",
     "distorted": "유주에서 의병에 들면 쌀 한 섬과 돈 천 전을 준다더라."},
    {"id": "expedition", "date": to_ord(184, 4, 1), "origin": "hanam", "source": "정사",
     "text": "조정이 노식을 북중랑장으로 삼아 기주의 장각을 치게 하고, 황보숭과 주준을 영천으로 보냈다.",
     "distorted": "관군 십만이 출정했는데 장수들이 서로 공을 다투느라 싸움이 안 된다더라."},
    {"id": "changshe_siege", "date": to_ord(184, 4, 20), "origin": "yeongcheon", "source": "정사",
     "text": "영천의 황건 장수 파재가 장사(長社)에서 황보숭의 관군을 에워쌌다.",
     "distorted": "황보숭이 파재에게 크게 져서 목숨만 겨우 건졌다더라."},
    {"id": "changshe_fire", "date": to_ord(184, 5, 15), "origin": "yeongcheon", "source": "정사",
     "text": "황보숭이 밤바람을 타고 불을 놓아 파재의 무리를 크게 깨뜨렸다. 기도위 조조가 군사를 이끌고 와 합세했다.",
     "distorted": "하늘에서 불비가 내려 황건 수만이 타 죽었다더라."},
    {"id": "lushi_arrest", "date": to_ord(184, 6, 20), "origin": "georok", "source": "정사",
     "text": "광종에서 장각을 에워쌌던 노식이 감찰하러 온 환관 좌풍에게 뇌물을 주지 않아 모함을 받고 함거에 실려 압송되었다.",
     "distorted": "노식 장군이 황건과 내통하다 붙잡혔다더라."},
    {"id": "zhangjue_death", "date": to_ord(184, 10, 5), "origin": "georok", "source": "정사",
     "text": "황건의 우두머리 장각이 병으로 죽었다. 아우 장량이 무리를 이끈다.",
     "distorted": "장각은 죽은 게 아니라 하늘로 올라갔다더라."},
    {"id": "guangzong", "date": to_ord(184, 10, 25), "origin": "georok", "source": "정사",
     "text": "황보숭이 광종에서 장량을 쳐서 크게 이기고, 장각의 관을 부수어 그 머리를 낙양으로 보냈다.",
     "distorted": "광종 싸움에서 죽은 자가 십만이라 강물이 붉게 흘렀다더라."},
    {"id": "zhongping", "date": to_ord(184, 12, 1), "origin": "hanam", "source": "정사",
     "text": "황건을 평정했다 하여 연호를 중평(中平)으로 바꾸었다.",
     "distorted": "연호를 바꾸었다는데 세상은 하나도 평안하지 않다더라."},
]
