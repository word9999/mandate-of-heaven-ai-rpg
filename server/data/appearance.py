"""외모 부품과 생성기.

외모는 한 번 정해지면 영속 데이터로 저장되고, 이유 없이 바뀌지 않는다.
바뀌는 것은 'current'(현재 상태: 표정, 차림새, 상처, 위생)뿐이며,
바뀔 때마다 history에 원인을 기록한다.
"""

# 각 항목은 (묘사, 인상 태그들)
FACE = [
    ("갸름한 얼굴", ["청초", "도도"]),
    ("둥근 얼굴", ["온화", "앳됨"]),
    ("계란형 얼굴", ["우아"]),
    ("각진 얼굴", ["강렬"]),
    ("길쭉한 얼굴", ["수수"]),
    ("광대가 도드라진 얼굴", ["강렬", "신비"]),
    ("턱이 좁은 역삼각형 얼굴", ["도도", "차가움"]),
]
FOREHEAD = [
    ("넓고 반듯한 이마", ["우아"]),
    ("좁은 이마", ["수수"]),
    ("둥글게 솟은 이마", ["앳됨"]),
    ("잔머리가 내려앉은 낮은 이마", ["온화"]),
]
CHEEKS = [
    ("볼살이 통통하게 오른 볼", ["온화", "앳됨"]),
    ("광대가 살짝 솟은 볼", ["강렬"]),
    ("홀쭉하게 들어간 볼", ["차가움"]),
    ("광대가 높고 날카로운 볼", ["도도", "강렬"]),
    ("매끈하게 이어진 볼", ["우아", "청초"]),
]
JAW = [
    ("뚜렷하게 각진 턱선", ["강렬"]),
    ("둥글게 마무리된 턱끝", ["온화"]),
    ("뾰족한 턱끝", ["도도", "차가움"]),
    ("짧고 단단한 턱", ["수수"]),
    ("길게 내려온 턱", ["우아"]),
]
EYES = [
    ("눈꼬리가 위로 날렵하게 올라간 눈", ["도도", "차가움"]),
    ("끝이 살짝 처져 늘 무언가를 근심하는 듯한 눈", ["청초", "신비"]),
    ("크고 동그란 눈", ["앳됨", "온화"]),
    ("가늘고 긴 눈", ["신비", "우아"]),
    ("쌍꺼풀 없이 길고 서늘한 눈", ["차가움", "우아"]),
    ("눈두덩이 도톰해 졸린 듯한 눈", ["온화", "수수"]),
    ("눈 사이가 조금 먼 순한 눈", ["온화", "청초"]),
    ("깊게 들어가 그늘이 진 눈", ["강렬", "신비"]),
    ("작지만 반짝이는 눈", ["수수", "앳됨"]),
]
GAZE = [
    ("시선이 곧고 강하다", ["강렬"]),
    ("시선이 한곳에 오래 머물지 않는다", ["신비"]),
    ("좀처럼 남과 눈을 맞추지 않는다", ["청초"]),
    ("웃을 때 눈이 초승달처럼 휜다", ["온화"]),
    ("무표정할 때는 차갑게 보인다", ["차가움", "도도"]),
    ("상대를 오래 응시하는 버릇이 있다", ["강렬", "신비"]),
]
BROWS = [
    ("짙고 일자로 뻗은 눈썹", ["강렬"]),
    ("가늘고 길게 휘어진 눈썹", ["우아", "청초"]),
    ("끝이 치켜 올라간 눈썹", ["도도"]),
    ("옅고 짧은 눈썹", ["수수", "앳됨"]),
    ("숱이 많고 두꺼운 눈썹", ["강렬"]),
    ("눈과 가깝게 내려앉은 눈썹", ["차가움"]),
]
NOSE = [
    ("콧대가 높고 곧은 코", ["우아", "도도"]),
    ("작고 둥근 코", ["앳됨", "온화"]),
    ("콧대가 낮고 곧은 코", ["수수", "청초"]),
    ("매부리처럼 살짝 휜 코", ["강렬"]),
    ("콧방울이 넓은 코", ["수수"]),
    ("코끝이 살짝 들린 코", ["앳됨"]),
]
LIPS = [
    ("얇고 선이 뚜렷한 입술", ["차가움", "도도"]),
    ("도톰하고 붉은 입술", ["강렬"]),
    ("입꼬리가 살짝 올라간 입", ["온화"]),
    ("입꼬리가 아래로 처진 입", ["청초", "신비"]),
    ("작고 야무진 입", ["앳됨", "수수"]),
    ("크고 시원한 입", ["호방"]),
    ("윗입술이 조금 도톰한 입", ["앳됨"]),
]
LIP_HABIT = [
    "웃을 때 왼쪽 입꼬리만 먼저 올라간다",
    "말하다 말고 입술을 살짝 깨무는 버릇이 있다",
    "웃으면 덧니 하나가 드러난다",
    "좀처럼 웃지 않는다",
    "말끝마다 입술을 꾹 다문다",
    "웃을 때 소리 없이 어깨만 들썩인다",
]
SKIN = [
    ("희고 맑은 피부", ["청초", "우아"]),
    ("햇볕에 그을린 구릿빛 피부", ["강렬", "호방"]),
    ("누르스름한 피부", ["수수"]),
    ("핏기 없이 창백한 피부", ["신비", "차가움"]),
    ("볕과 바람에 거칠어진 피부", ["수수"]),
    ("뽀얗고 보드라운 피부", ["앳됨", "온화"]),
]
MARKS = [
    "왼쪽 눈 밑의 작은 점",
    "턱 아래의 희미한 흉터",
    "오른쪽 뺨의 작은 점",
    "이마 한쪽의 옅은 흉터",
    "입가의 작은 점",
    "손등의 오래된 화상 자국",
    "귓불의 작은 점",
    "눈썹 끝을 가르는 가는 흉터",
]
HAIR_COLOR = [
    "윤기 나는 검은 머리",
    "숱이 많은 검은 머리",
    "가늘고 부드러운 검은 머리",
    "햇빛에 비치면 갈색이 도는 머리",
    "뻣뻣하고 굵은 검은 머리",
]
HAIR_F = [
    "높이 틀어 올린 고계(高髻)",
    "한쪽으로 비스듬히 늘어뜨린 타마계(墮馬髻)",
    "뒤로 단정하게 묶어 내린 머리",
    "두 갈래로 틀어 올린 쌍환계(雙鬟髻)",
    "수수하게 쪽진 머리",
]
HAIR_M = [
    "상투를 틀고 검은 건(巾)을 둘렀다",
    "상투를 틀고 책(幘)을 썼다",
    "대충 묶어 올린 상투",
    "뒤로 질끈 묶은 머리",
]
BEARD_M = [
    "짧게 다듬은 수염",
    "턱을 덮은 짙은 수염",
    "듬성듬성한 수염",
    "길게 기른 수염",
    "말끔하게 면도한 얼굴",
]
HEIGHT_M = ["7척이 채 안 되는 작은 키", "7척 남짓한 보통 키", "7척 반의 큰 키", "8척에 이르는 장신"]
HEIGHT_F = ["6척 반의 작은 키", "7척에 조금 못 미치는 보통 키", "7척 남짓한 늘씬한 키"]
PHYSIQUE = [
    "마르고 날렵한 몸",
    "다부지고 단단한 몸",
    "어깨가 넓은 건장한 몸",
    "호리호리한 몸",
    "살집이 있는 둥그스름한 몸",
    "가냘픈 몸",
]
VOICE = [
    "낮고 굵은 목소리",
    "맑고 높은 목소리",
    "나긋나긋하고 느린 말씨",
    "쉰 듯 갈라진 목소리",
    "또렷하고 빠른 말씨",
    "작고 조심스러운 목소리",
    "우렁찬 목소리",
]

# ---------------- 7단계: 더 세밀한 부품 (예전 저장 파일에는 enrich()가 나중에 채운다)
GAIT = [
    "걸음이 소리 없이 가볍다", "성큼성큼 큰 걸음으로 걷는다", "늘 종종걸음이다", "한 걸음 한 걸음 느릿하게 걷는다",
    "허리를 곧게 펴고 걷는다", "어깨를 조금 웅크리고 걷는다", "뒷짐을 지고 걷는 버릇이 있다",
]
HANDS = [
    "손가락이 가늘고 길다", "손마디가 굵고 거칠다", "손바닥에 굳은살이 박였다", "손이 작고 통통하다",
    "손톱을 짧게 깎아 다듬었다", "말할 때 손을 자주 움직인다", "늘 소매 속에 손을 넣고 있다",
]
SCENT = {
    "농민": ["흙과 볏짚 냄새", "아궁이 연기 냄새"], "호족": ["옷에 밴 은은한 훈향", "난초 향"],
    "군인": ["쇠와 가죽 냄새", "말 냄새"], "상인": ["향신료와 먼지 냄새", "기름 먹인 종이 냄새"],
    "명문": ["묵향", "오래된 죽간 냄새"], "고아": ["땀과 먼지 냄새", "젖은 짚 냄새"],
}
LAUGH = [
    "웃음소리가 크고 시원하다", "손등으로 입을 가리고 웃는다", "웃을 때 눈부터 웃는다", "코웃음을 치듯 짧게 웃는다",
    "웃음이 나와도 꾹 참는 편이다", "웃으면 볼에 보조개가 팬다",
]
# 장신구 (신분·성별). 한나라 차림: 비녀(簪), 보요(步搖), 이당(耳璫), 패옥, 건(巾)·책(幘)·진현관(進賢冠)·무변(武弁)
ACCESSORY_F = {
    "농민": ["나무 비녀 하나", "뼈로 깎은 비녀"], "군인": ["구리 비녀 하나"], "고아": ["끈으로 질끈 묶은 머리끈"],
    "상인": ["은비녀", "구리 귀고리(이당)"], "명문": ["낡았지만 윤이 나는 옥비녀", "은비녀와 작은 귀고리(이당)"],
    "호족": ["걸을 때마다 흔들리는 금 보요(步搖)", "옥비녀와 진주 귀고리(이당)", "허리에 늘어뜨린 패옥"],
}
ACCESSORY_M = {
    "농민": ["허리에 찬 낫", "새끼줄 허리띠"], "군인": ["허리에 찬 환두대도", "가죽 팔찌"], "고아": ["낡은 짚신"],
    "상인": ["불룩한 전대", "허리에 찬 산가지 주머니"], "명문": ["허리에 찬 서도(書刀)", "옥 패물 하나"],
    "호족": ["옥으로 장식한 허리띠", "칼집에 무늬를 새긴 장검"],
}
# 아이에게 쓰는 부품 (어른의 꾸밈이나 '도톰하고 붉은 입술' 같은 표현을 쓰지 않는다)
CHILD_HAIR = ["두 갈래로 묶어 올린 총각(總角) 머리", "짧게 묶은 머리", "이마를 덮은 더벅머리"]
CHILD_LIPS = ["작고 야무진 입", "입꼬리가 살짝 올라간 입", "윗입술이 조금 도톰한 입"]
CHILD_PHYSIQUE = ["작고 여린 몸", "또래보다 키가 큰 몸", "통통한 몸", "깡마른 몸"]

SEASON_WEAR = {"겨울": "위에 솜을 둔 겨울옷을 껴입었다", "여름": "얇은 갈포(葛布) 옷으로 갈아입었다"}

CLOTHING = {
    ("농민", "male"): "해진 삼베 저고리와 바지",
    ("농민", "female"): "물 빠진 삼베 유군(襦裙)",
    ("호족", "male"): "비단으로 지은 곡거포(曲裾袍)",
    ("호족", "female"): "고운 비단 유군에 수놓은 허리띠",
    ("군인", "male"): "무릎까지 오는 짧은 전포",
    ("군인", "female"): "소매를 동여맨 무명 유군",
    ("상인", "male"): "물들인 무명 포에 전대를 찬 차림",
    ("상인", "female"): "물들인 무명 유군",
    ("명문", "male"): "낡았지만 단정한 심의(深衣)",
    ("명문", "female"): "낡았지만 단정한 비단 유군",
    ("고아", "male"): "기운 자국투성이의 헌 옷",
    ("고아", "female"): "기운 자국투성이의 헌 유군",
}

# 화면에서 고를 수 있게 내보내는 선택지
PLAYER_FIELDS = {
    "face_shape": [t for t, _ in FACE],
    "forehead": [t for t, _ in FOREHEAD],
    "cheekbones": [t for t, _ in CHEEKS],
    "jawline": [t for t, _ in JAW],
    "eyes": [t for t, _ in EYES],
    "gaze": [t for t, _ in GAZE],
    "eyebrows": [t for t, _ in BROWS],
    "nose": [t for t, _ in NOSE],
    "lips": [t for t, _ in LIPS],
    "lip_habit": LIP_HABIT,
    "skin": [t for t, _ in SKIN],
    "mark": ["없음"] + MARKS,
    "hair_color": HAIR_COLOR,
    "hair_style_male": HAIR_M,
    "hair_style_female": HAIR_F,
    "beard": BEARD_M,
    "height_male": HEIGHT_M,
    "height_female": HEIGHT_F,
    "physique": PHYSIQUE,
    "voice": VOICE,
}

_TAGGED = {
    "face_shape": FACE, "forehead": FOREHEAD, "cheekbones": CHEEKS, "jawline": JAW,
    "eyes": EYES, "gaze": GAZE, "eyebrows": BROWS, "nose": NOSE, "lips": LIPS, "skin": SKIN,
}


def impression_of(app):
    counts = {}
    for field, pool in _TAGGED.items():
        value = app.get(field)
        for text, tags in pool:
            if text == value:
                weight = 2 if field in ("eyes", "gaze", "lips") else 1
                for t in tags:
                    counts[t] = counts.get(t, 0) + weight
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    words = {
        "청초": "청초한", "도도": "도도한", "온화": "온화한", "앳됨": "앳된", "우아": "우아한",
        "강렬": "강렬한", "수수": "수수한", "신비": "신비로운", "차가움": "차가운", "호방": "호방한",
    }
    return [words[k] for k, _ in ranked[:2]] or ["평범한"]


def clothing_for(family_type, gender):
    return CLOTHING.get((family_type, gender), "수수한 옷차림")


def new_current(clothing):
    return {
        "expression": "평온한 얼굴",
        "grooming": "단정함",
        "hygiene": "깨끗함",
        "clothing": clothing,
        "injuries": [],
    }


def generate(rng, gender, family_type, age, used_signatures=None):
    """NPC 외모를 무작위로 만든다. 주요 인물끼리 눈매+특징이 겹치지 않게 한다."""
    used_signatures = used_signatures if used_signatures is not None else set()
    for _ in range(30):
        eyes = rng.choice(EYES)[0]
        mark = rng.choice(MARKS) if rng.random() < 0.6 else ""
        habit = rng.choice(LIP_HABIT)
        sig = (gender, eyes, mark, habit)
        if sig not in used_signatures:
            used_signatures.add(sig)
            break
    app = {
        "face_shape": rng.choice(FACE)[0],
        "forehead": rng.choice(FOREHEAD)[0],
        "cheekbones": rng.choice(CHEEKS)[0],
        "jawline": rng.choice(JAW)[0],
        "eyes": eyes,
        "gaze": rng.choice(GAZE)[0],
        "eyebrows": rng.choice(BROWS)[0],
        "nose": rng.choice(NOSE)[0],
        "lips": rng.choice(LIPS)[0],
        "lip_habit": habit,
        "skin": rng.choice(SKIN)[0],
        "marks": [mark] if mark else [],
        "hair_color": rng.choice(HAIR_COLOR),
        "hair_style": rng.choice(HAIR_F if gender == "female" else HAIR_M),
        "beard": (rng.choice(BEARD_M) if gender == "male" and age >= 20 else ""),
        "height": rng.choice(HEIGHT_F if gender == "female" else HEIGHT_M),
        "physique": rng.choice(PHYSIQUE),
        "voice": rng.choice(VOICE),
        "distinctive": [],
    }
    if age >= 50:
        app["hair_color"] = "희끗희끗 센 머리"
    enrich(app, rng, gender, family_type, age)
    app["impression"] = impression_of(app)
    app["current"] = new_current(clothing_for(family_type, gender))
    app["history"] = []
    return app


# ---------------- 7단계: 덧붙이기, 자라기, 구별

def enrich(app, rng, gender, family_type, age):
    """빠진 세부(걸음걸이·손·냄새·웃음·장신구)를 채운다. 이미 있는 것은 절대 바꾸지 않는다(외모 일관성)."""
    app.setdefault("gait", rng.choice(GAIT))
    app.setdefault("hands", rng.choice(HANDS))
    app.setdefault("scent", rng.choice(SCENT.get(family_type, ["별다른 냄새 없음"])))
    app.setdefault("laugh", rng.choice(LAUGH))
    if "accessory" not in app:
        pool = (ACCESSORY_F if gender == "female" else ACCESSORY_M).get(family_type, [])
        app["accessory"] = rng.choice(pool) if pool and age >= 15 else ""
    if age < 15 and not app.get("child_set"):
        # 아이: 어른의 꾸밈과 성숙한 표현을 쓰지 않는다
        app["child_set"] = True
        app["hair_style"] = rng.choice(CHILD_HAIR)
        app["beard"] = ""
        if app.get("lips") not in CHILD_LIPS:
            app["lips"] = rng.choice(CHILD_LIPS)
        app["physique"] = rng.choice(CHILD_PHYSIQUE)
        app["height"] = "또래만 한 키"
        app["accessory"] = ""
    return app


def grow_up(app, rng, gender, family_type, age):
    """아이가 자라면 머리 모양·체격·(남자는) 수염이 어른의 것으로 바뀐다. 얼굴의 뼈대(눈매·코·점)는 그대로."""
    changed = []
    if app.get("child_set") and age >= 15:
        app["child_set"] = False
        app["hair_style"] = rng.choice(HAIR_F if gender == "female" else HAIR_M)
        app["physique"] = rng.choice(PHYSIQUE)
        app["height"] = rng.choice(HEIGHT_F if gender == "female" else HEIGHT_M)
        pool = (ACCESSORY_F if gender == "female" else ACCESSORY_M).get(family_type, [])
        app["accessory"] = rng.choice(pool) if pool else ""
        changed.append("어른의 머리를 올렸다")
    if gender == "male" and age >= 20 and not app.get("beard") and not app.get("no_beard"):
        app["beard"] = rng.choice(BEARD_M)
        changed.append("수염이 났다")
    if age >= 50 and "센 머리" not in app.get("hair_color", "") and "하얗" not in app.get("hair_color", ""):
        app["hair_color"] = "희끗희끗 센 머리"
        changed.append("머리가 세었다")
    if changed:
        app["impression"] = impression_of(app)
    return changed


DISTINCT_FIELDS = ("face_shape", "eyes", "eyebrows", "nose", "lips", "lip_habit", "hair_style", "skin", "gaze", "voice")


def similarity(a, b):
    """두 얼굴이 몇 군데나 같은가 (점·특징이 같으면 크게 친다)."""
    same = sum(1 for f in DISTINCT_FIELDS if a.get(f) and a.get(f) == b.get(f))
    if a.get("marks") and a.get("marks") == b.get("marks"):
        same += 2
    return same


def make_distinct(app, others, rng, gender, limit=4):
    """주요 인물끼리 얼굴이 글만으로 구별되게: 다른 누구와도 겹치는 곳이 limit 개를 넘지 않게 고친다.
    역사 기록에 있는 특징(locked)은 건드리지 않는다."""
    locked = set(app.get("locked", []))
    pools = {"face_shape": [t for t, _ in FACE], "eyes": [t for t, _ in EYES], "eyebrows": [t for t, _ in BROWS],
             "nose": [t for t, _ in NOSE], "lips": [t for t, _ in LIPS], "lip_habit": LIP_HABIT,
             "hair_style": HAIR_F if gender == "female" else HAIR_M, "skin": [t for t, _ in SKIN], "gaze": [t for t, _ in GAZE],
             "voice": VOICE}
    if app.get("child_set"):
        pools["hair_style"] = CHILD_HAIR
        pools["lips"] = CHILD_LIPS
    for _ in range(40):
        worst = max(others, key=lambda o: similarity(app, o), default=None)
        if worst is None or similarity(app, worst) <= limit:
            break
        shared = [f for f in DISTINCT_FIELDS if f not in locked and app.get(f) == worst.get(f)]
        if not shared:
            break
        f = rng.choice(shared)
        app[f] = rng.choice(pools[f])
    app["impression"] = impression_of(app)
    return app


HEADWEAR_BY_POS = {"literary": "검은 진현관(進賢冠)", "military": "무변(武弁)", "yellow": "누런 두건"}


def headwear(ch):
    """관직과 신분에 맞는 머리쓰개 (남자). 한나라: 문관은 진현관, 무관은 무변, 평민은 건이나 책."""
    if ch.get("gender") != "male":
        return ""
    if ch.get("faction") == "황건":
        return "머리에 두른 누런 두건"
    off = ch.get("office") or {}
    pos = off.get("pos", "")
    if pos and off.get("legal", "정식") == "정식":
        military = pos in ("junglangjang", "gidowi", "gyowi", "gunsama", "gunhu", "dunjang", "daejanggun") or "장군" in str(off) \
            or bool(ch.get("army"))  # 군을 거느린 장수가 문관의 진현관을 쓰던 것
        return HEADWEAR_BY_POS["military" if military else "literary"] + "과 허리에 늘어뜨린 인끈(印綬)"
    return ""


def describe_prose(app, gender, name, age=30, seen=False, hair_override=None, accessory_override=None):
    """AI 없이도 읽을 만한 첫 만남 묘사 (두세 문장). 숫자 없이.
    hair_override: 지금 머리에 쓴 것이 따로 있을 때(황건의 누런 두건 등). accessory_override: 군을 거느린 이의 칼 등."""
    from engine.world import josa
    app = dict(app)
    if age < 15 and not app.get("child_set"):
        # 그 장면 시점에 아직 아이라면(어린 시절 회상 등) 어른의 머리·장신구·수염을 쓰지 않는다
        app["hair_style"] = CHILD_HAIR[sum(map(ord, app.get("eyes", "a"))) % len(CHILD_HAIR)]
        app["accessory"] = ""
        app["beard"] = ""
        if app.get("lips") not in CHILD_LIPS:
            app["lips"] = CHILD_LIPS[sum(map(ord, app.get("nose", "a"))) % len(CHILD_LIPS)]
    if hair_override:
        app["hair_style"] = hair_override
    if accessory_override:
        app["accessory"] = accessory_override
    s = []
    if not seen:
        face = app.get("face_shape", "")
        eyes = app.get("eyes", "")
        s.append(f"{josa(name, '은/는')} {face}에 {eyes}{'을' if _bat(eyes) else '를'} 지녔다." if face and eyes else "")
        bits = [x for x in (app.get("eyebrows"), app.get("nose"), app.get("lips")) if x]
        if len(bits) >= 2:
            s.append(", ".join(bits[:-1]) + ", 그리고 " + bits[-1] + ".")
        tail = []
        if app.get("distinctive"):
            dist = app['distinctive'][0].rstrip(". ")
            if dist.endswith("다"):  # '활을 당기면 백보 밖도 꿰뚫는다가 눈에 띈다'처럼 문장이 이름씨 자리에 들어가던 것
                tail.append(f"무엇보다 {dist}고들 한다")
            else:
                tail.append(f"무엇보다 {josa(dist, '이/가')} 눈에 띈다")
        elif app.get("marks"):
            tail.append(f"{josa(app['marks'][0], '이/가')} 보인다")
        hs = app.get("hair_style")
        if hs:
            if hs.endswith("다"):
                tail.append(f"머리는 {hs}")
            elif hs.endswith("머리"):
                tail.append(f"{hs}를 하고 있다")
            else:
                tail.append(f"머리는 {hs}" + ("이다" if _bat(hs) else "다"))
        if tail:
            s.append(". ".join(tail) + ".")
        extra = [x for x in (app.get("accessory"), ) if x]
        if extra:
            s.append(f"{extra[0]}{'이' if _bat(extra[0]) else '가'} 눈에 들어온다.")
        if app.get("gaze") and not (app["gaze"].startswith("웃") and app.get("lip_habit", "").startswith("웃")):
            s.append(app["gaze"] + ".")
    else:
        sig = describe_signature(app)
        if sig:
            s.append(f"{sig[0]}{'은' if _bat(sig[0]) else '는'} 여전하다.")
    if app.get("lip_habit") and not seen:
        s.append(app["lip_habit"] + ".")
    return " ".join(x for x in s if x)


def _bat(word):
    w = word.strip()
    if "(" in w and w.endswith(")"):
        w = w[:w.rfind("(")].rstrip()
    w = w.rstrip(")）")
    if not w:
        return False
    code = ord(w[-1]) - 0xAC00
    return 0 <= code <= 11171 and code % 28 != 0


def describe_full(app):
    """첫 만남용: 얼굴과 분위기를 빠짐없이."""
    lines = []
    for key, label in [
        ("face_shape", "얼굴"), ("forehead", "이마"), ("cheekbones", "볼"), ("jawline", "턱"),
        ("eyes", "눈"), ("gaze", "시선"), ("eyebrows", "눈썹"), ("nose", "코"), ("lips", "입"),
        ("lip_habit", "버릇"), ("skin", "피부"), ("hair_color", "머리카락"), ("hair_style", "머리 모양"),
        ("beard", "수염"), ("height", "키"), ("physique", "체격"), ("voice", "목소리"),
        ("gait", "걸음걸이"), ("hands", "손"), ("laugh", "웃음"), ("scent", "몸에서 나는 냄새"), ("accessory", "장신구"),
    ]:
        if app.get(key):
            lines.append(f"{label}: {app[key]}")
    if app.get("marks"):
        lines.append("특징: " + ", ".join(app["marks"]))
    if app.get("distinctive"):
        lines.append("눈에 띄는 점: " + ", ".join(app["distinctive"]))
    lines.append("전체 인상: " + ", ".join(app.get("impression", [])))
    return lines


def describe_signature(app):
    """두 번째 만남부터: 그 인물만의 대표 특징 몇 가지."""
    sig = [app.get("eyes", "")]
    if app.get("distinctive"):
        sig.append(app["distinctive"][0])
    elif app.get("marks"):
        sig.append(app["marks"][0])
    if app.get("lip_habit"):
        sig.append(app["lip_habit"])
    sig.append(app.get("voice", ""))
    return [s for s in sig if s]


def describe_current(app):
    cur = app.get("current", {})
    parts = [f"표정: {cur.get('expression', '')}", f"차림: {cur.get('clothing', '')}"]
    if cur.get("grooming") and cur["grooming"] != "단정함":
        parts.append(f"매무새: {cur['grooming']}")
    if cur.get("hygiene") and cur["hygiene"] != "깨끗함":
        parts.append(f"위생: {cur['hygiene']}")
    if cur.get("injuries"):
        parts.append("상처: " + ", ".join(cur["injuries"]))
    return parts


def change_current(app, field, value, cause, date_text):
    """외모의 현재 상태를 바꾸고 원인을 기록한다."""
    old = app["current"].get(field)
    if old == value:
        return
    app["current"][field] = value
    app["history"].append({"date": date_text, "field": field, "from": old, "to": value, "cause": cause})
