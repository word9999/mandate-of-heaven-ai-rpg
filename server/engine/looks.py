"""7단계: 고급 서술과 외모 묘사.

- 외모 세부(걸음걸이·손·냄새·웃음·장신구)를 채우고, 아이는 자라면서 머리 모양·수염이 바뀌되 얼굴 뼈대는 그대로
- 주요 여성 인물끼리 글만으로 얼굴이 구별되게(겹치는 곳이 많으면 기록에 없는 부분만 고친다)
- 감정·관계·병·상처에 따른 표정과 몸짓 (숫자 없이)
- NPC마다 말투와, AI 없이도 쓰는 짧은 대사
- AI가 쓴 글이 외모 기록과 어긋나는지 검사
- 전투·공성 장면의 소리·빛깔·냄새
"""

from data import appearance as A
from engine import calendar
from engine.world import clamp, josa


# ------------------------------------------------------------ 세계 전체 손질

RANDOM_DETAILS = ("gait", "hands", "laugh", "scent", "accessory")


def strip_historical_details(ch):
    """역사 인물에게는 게임이 무작위로 지어 붙인 세부(손 버릇, 장신구 등)를 두지 않는다.
    기록에 있는 특징과 어긋날 수 있기 때문이다 (예: 소매를 걷어붙인 장비에게 '늘 소매 속에 손을 넣는다')."""
    app = ch.get("appearance") or {}
    locked = set(app.get("locked", []))
    for k in RANDOM_DETAILS:
        if k not in locked:
            app.pop(k, None)


def ensure_world(world):
    """예전 저장 파일도 7단계 외모 세부를 갖게 한다 (이미 있는 값은 바꾸지 않는다)."""
    if not world.flags.get("looks_v7"):
        world.flags["looks_v7"] = True
        for ch in world.characters.values():
            app = ch.get("appearance")
            if not app or ch.get("historical"):
                continue
            A.enrich(app, world.rng, ch["gender"], ch.get("family_type", "농민"), world.age_of(ch["id"]))
            speech_style(world, ch)
        distinct_major_women(world)
    if not world.flags.get("looks_v7b"):
        world.flags["looks_v7b"] = True
        for ch in world.characters.values():
            if ch.get("historical"):
                strip_historical_details(ch)


def major_women(world):
    return [c for c in world.characters.values() if c["gender"] == "female" and c["alive"] and c.get("appearance")
            and (c.get("historical") or c.get("importance", 3) <= 2 or c["id"] == world.player.get("spouse"))
            and c["id"] != world.player_id]


def distinct_major_women(world):
    done = []
    # 역사 인물 먼저 (기록에 있는 특징은 locked라 그대로), 그다음 나머지
    for c in sorted(major_women(world), key=lambda c: (not c.get("historical"), c["id"])):
        A.make_distinct(c["appearance"], [o["appearance"] for o in done], world.rng, "female")
        done.append(c)


def monthly(world):
    """달마다: 자란 아이의 외모, 새로 생긴 주요 여성 인물의 구별."""
    ensure_world(world)
    for ch in world.characters.values():
        app = ch.get("appearance")
        if not ch["alive"] or not app:
            continue
        age = world.age_of(ch["id"])
        if (app.get("child_set") and age >= 15) or (ch["gender"] == "male" and 20 <= age < 22 and not app.get("beard")) \
                or (age >= 50 and "센" not in app.get("hair_color", "") and "하얗" not in app.get("hair_color", "")):
            changed = A.grow_up(app, world.rng, ch["gender"], ch.get("family_type", "농민"), age)
            if ch.get("historical"):
                strip_historical_details(ch)
            if changed:
                app.setdefault("history", []).append({"date": world.date_text(False), "field": "자람", "from": "", "to": ", ".join(changed),
                                                      "cause": "나이가 듦"})
                if ch.get("family", {}).get("of_player") or ch["id"] in world.player.get("children", []):
                    world.witnessed.append({"text": f"{josa(world.display_name(ch['id']), '이/가')} 어느새 " + ", ".join(changed) + "."})
        if not ch.get("speech"):
            speech_style(world, ch)
    women = major_women(world)
    new = [c for c in women if not c["appearance"].get("distinct_checked")]
    for c in new:
        others = [o["appearance"] for o in women if o["id"] != c["id"]]
        A.make_distinct(c["appearance"], others, world.rng, "female")
        c["appearance"]["distinct_checked"] = True


# ------------------------------------------------------------ 표정과 몸짓

def expression_line(world, ch):
    """지금 이 사람의 표정·몸짓 (플레이어를 대하는 마음, 감정, 병, 상처, 겪은 일에서). 숫자 없이 한 문장."""
    name = world.display_name(ch["id"])
    r = world.rel(ch["id"], world.player_id)
    em = ch.get("emotions", {})
    cur = ch.get("appearance", {}).get("current", {})
    if ch.get("trauma"):
        return None  # crime_b.talk_lines가 맡는다
    if world.age_of(ch["id"]) < 4:
        return None  # 젖먹이·어린아이에게 어른 같은 몸짓을 쓰지 않는다
    if ch.get("illness"):
        from engine import life
        return f"{josa(name, '은/는')} 병색이 짙었다. {life.illness_text(ch)}."
    if em.get("슬픔", 0) >= 40:
        return f"{name}의 눈가가 붉게 짓물러 있었다. 웃어 보이려 했지만 입꼬리가 따라 주지 않았다."
    if r["resentment"] >= 40:
        return f"{josa(name, '은/는')} 당신을 보자마자 턱에 힘을 주었다. 대꾸는 짧았고 눈은 차가웠다."
    if r["fear"] >= 30:
        return f"{josa(name, '은/는')} 당신 앞에서 자꾸 소매를 만지작거렸다. 눈을 오래 마주치지 못했다."
    if em.get("분노", 0) >= 40:
        return f"{name}의 얼굴에 아직 노기가 가시지 않았다. 숨소리가 거칠었다."
    if r["affection"] >= 50:
        return f"{josa(name, '은/는')} 당신을 알아보고 얼굴이 환해졌다. 걸음을 재촉해 다가왔다."
    if r["affection"] >= 20:
        return f"{josa(name, '은/는')} 반갑게 고개를 끄덕여 보였다."
    # 점검: 며칠 전 시비 끝의 '굴욕을 삼키는 얼굴'이 모병 시험 날까지 남아 있던 것 — 표정은 이틀이면 가신다
    if cur.get("expression") and cur["expression"] != "평온한 얼굴" and world.date - ch.get("expr_date", -10 ** 6) <= 2:
        return f"{name}의 얼굴은 {cur['expression']}{'이었다' if A._bat(cur['expression']) else '였다'}."
    return None


# ------------------------------------------------------------ 말투

STYLE_BY_FAMILY = {
    "농민": "말이 투박하고 짧다. 어려운 말은 쓰지 않고 날씨와 농사에 빗대어 말한다.",
    "호족": "말끝에 거드름이 배어 있다. 남을 낮춰 부르는 데 익숙하다.",
    "군인": "말이 짧고 딱딱하다. 묻는 말에만 대답한다.",
    "상인": "말이 빠르고 셈에 밝다. 무슨 이야기든 값으로 따져 말한다.",
    "명문": "말이 점잖고 글귀를 섞는다. '옛말에 이르기를' 같은 말을 즐겨 쓴다.",
    "고아": "말이 거칠고 빈정대듯 한다. 쉽게 남을 믿지 않는다.",
}


def speech_style(world, ch):
    if ch.get("speech") or ch["id"] == world.player_id:
        return ch.get("speech", "")
    base = STYLE_BY_FAMILY.get(ch.get("family_type"), "평범한 말씨다.")
    p = ch.get("personality", {})
    extra = []
    if p.get("사교", 50) >= 70 or "수다스러움" in ch.get("traits", []):
        extra.append("말이 많고 남의 이야기를 옮기기 좋아한다")
    if p.get("사교", 50) <= 30 or "과묵" in ch.get("traits", []):
        extra.append("말수가 적어 한참 뒤에야 대답한다")
    if p.get("대담", 50) <= 30 or "소심" in ch.get("traits", []):
        extra.append("말끝을 흐린다")
    if "오만" in ch.get("traits", []):
        extra.append("상대의 말을 자르곤 한다")
    if "호탕" in ch.get("traits", []):
        extra.append("껄껄 웃으며 큰 소리로 말한다")
    if world.age_of(ch["id"]) >= 55:
        extra.append("말이 느리고 '내 젊었을 적에는' 하고 옛일을 꺼낸다")
    ch["speech"] = base + (" " + ", ".join(extra) + "." if extra else "")
    ch["speech_auto"] = True
    return ch["speech"]


def _has_batchim(word):
    c = word[-1] if word else ""
    return "가" <= c <= "힣" and (ord(c) - 0xAC00) % 28 != 0


def address_to_player(world, ch):
    """NPC가 플레이어를 부르는 말 (시대에 맞는 호칭)."""
    p = world.player
    kin = ch.get("family", {}).get("of_player")
    if kin in ("아버지", "어머니"):
        return "얘야"
    if kin in ("아내",):
        return "서방님" if p["gender"] == "male" else "당신"
    if kin == "남편":
        return "부인"
    if kin in ("아들", "딸"):
        return "아버님" if p["gender"] == "male" else "어머님"
    age_gap = world.age_of(ch["id"]) - world.age_of(p["id"])
    r = world.rel(ch["id"], p["id"])
    me, him = world.age_of(p["id"]), world.age_of(ch["id"])
    if me < 16 and him < 18:
        # 아이끼리는 '자네'·'이보시오'가 아니라 이름을 부른다 (열 살짜리가 '자네, 들었나' 하던 것)
        given = p.get("given") or p["name"][1:]
        return given + ("아" if _has_batchim(given) else "야")
    if me < 16:
        return "얘야" if him >= 30 else "이 녀석"  # 어른이 아이를 부를 때
    if is_friend(world, ch) and abs(age_gap) < 10:
        return "자네"  # 어릴 적 벗은 벼슬을 해도 '나리'가 아니라 '자네'
    if p.get("office"):
        return "나리"
    from engine import military as M
    ranks = [None, "병졸", "오장", "십장", "대솔", "둔장", "군후", "군사마", "교위", "중랑장", "편장군", "장수"]
    pr, cr = M.rank_of(world, p["id"]), M.rank_of(world, ch["id"])
    if p.get("army") and ch.get("army") == p.get("army") and pr in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군", "장수") \
            and ranks.index(cr if cr in ranks else None) < ranks.index(pr):
        return f"{pr} 나리" if pr != "장수" else "장군"  # 제 군의 아랫사람은 장교를 '이보시오'라 부르지 않는다
    if p.get("courtesy") and r["knows_name"] and r["affection"] >= 20:
        return p["courtesy"]  # 친하면 자(字)로 부른다
    if age_gap >= 15:
        return "젊은이" if p["gender"] == "male" else "아가씨"
    if age_gap <= -15:
        return "어르신"
    if r["affection"] >= 40 and ch["gender"] == "male" and p["gender"] == "male":
        return "형님" if age_gap < 0 else "아우"
    return "그대" if ch.get("family_type") in ("명문", "호족") else "이보시오"


LINES = {
    "greet": {
        "농민": ["{a}, 올해는 비가 좀 와 줘야 할 텐데 말이오.", "{a}, 밥은 자셨소?"],
        "호족": ["무슨 일로 날 찾았나, {a}.", "흠, {a}. 마침 한가하던 참이네."],
        "군인": ["{a}. 무슨 일이오.", "용건만 말하시오, {a}."],
        "상인": ["{a}, 마침 잘 왔소. 요새 곡식 값이 심상치 않소.", "어이쿠 {a}, 장사 이야기라면 언제든 환영이오."],
        "명문": ["{a}, 옛말에 벗이 먼 데서 찾아오니 즐겁지 아니한가 했소.", "{a}, 요즘 읽는 글이 있소?"],
        "고아": ["웬일이슈, {a}.", "뭘 그렇게 보슈, {a}."],
    },
    "refuse": {
        "default": ["그건 어렵겠소, {a}.", "미안하오, {a}. 지금은 안 되겠소."],
        "고아": ["내가 왜 그래야 하는데.", "됐수다."],
        "호족": ["그런 일로 날 번거롭게 하지 말게."],
    },
    "thanks": {"default": ["{a}, 이 은혜는 잊지 않겠소.", "고맙소, {a}. 정말 고맙소."], "고아": ["…고맙수."]},
}


KIN_LINES = {
    # 식구끼리는 말씨가 다르다: 부모는 자식에게 해라체, 자식은 부모에게 높임말
    "parent": {"greet": ["얘야, 밥은 먹고 다니느냐.", "얘야, 요즘 낯빛이 어둡구나.", "왔느냐. 바깥 소식은 어떠하더냐."],
               "refuse": ["그건 안 된다.", "얘야, 그 일은 없던 걸로 하자."], "thanks": ["장하다, 우리 아이.", "고생했다."]},
    "spouse": {"greet": ["{a}, 오셨어요. 저녁은 드셨어요?", "{a}, 오늘은 일찍 들어오셨네요."],
               "refuse": ["그건 안 될 말씀이에요, {a}."], "thanks": ["{a}, 고마워요."]},
    "child": {"greet": ["{a}, 다녀오셨어요?", "{a}, 이것 보세요!"], "refuse": ["싫어요."], "thanks": ["고맙습니다, {a}."]},
    "sibling": {"greet": ["왔냐. 어디 갔다 왔어?", "얼굴 보기 힘들구나."], "refuse": ["그건 못 해."], "thanks": ["고맙다."]},
    # 아이끼리: 이름 부르고 반말 (열 살짜리가 '자네, 들었나'·'이보시오' 하던 것)
    "kid": {"greet": ["{a}, 너 그거 들었어?", "야, {a}! 어디 갔었어?", "{a}, 이리 와 봐. 재밌는 거 있어."],
            "refuse": ["싫어. 안 할래.", "그건 안 돼, {a}."], "thanks": ["고마워, {a}.", "{a}, 너밖에 없다."]},
    # 어릴 적 벗·동무: 남 부르듯 '이보시오'나 장사꾼 인사를 하지 않는다 (단짝이 '장사 이야기라면 언제든 환영이오' 하던 것)
    "friend": {"greet": ["왔는가, {a}. 요즘 통 얼굴 보기 힘들군.", "어이, {a}! 밥은 먹고 다니나?", "{a}, 마침 잘 왔네. 심심하던 참일세."],
               "refuse": ["그건 좀 어렵겠네, {a}.", "미안하네. 이번엔 안 되겠어."], "thanks": ["고맙네, {a}. 이 은혜 잊지 않겠네."]},
}

FRIEND_TYPES = ("벗", "친구", "단짝", "의형제")


def is_friend(world, ch):
    if ch["id"] == (world.player.get("pals") or {}).get("friend"):
        return True  # 걸음마 때부터 붙어 다닌 단짝
    r = world.rel(ch["id"], world.player_id)
    return any(t in (r.get("types") or []) for t in FRIEND_TYPES)


def sample_line(world, ch, kind="greet"):
    """AI 없이 쓰는 짧은 대사. 시대에 맞는 호칭과 집안 말씨. 같은 말을 연달아 하지 않는다."""
    if ch.get("historical"):
        return None  # 역사 인물의 말은 지어내지 않는다 (AI가 그 인물답게 쓰도록 맡긴다)
    kin = ch.get("family", {}).get("of_player", "")
    group = ("parent" if kin in ("아버지", "어머니") else "spouse" if kin in ("아내", "남편") else
             "child" if kin in ("아들", "딸") else "sibling" if kin in ("형", "누이", "언니", "오라버니", "남동생", "여동생") else
             "kid" if world.age_of(ch["id"]) < 18 and world.age_of(world.player_id) < 16 else
             "friend" if is_friend(world, ch) and abs(world.age_of(ch["id"]) - world.age_of(world.player_id)) < 10 else None)
    if group:
        opts = KIN_LINES[group].get(kind, [])
    else:
        pool = LINES.get(kind, {})
        opts = pool.get(ch.get("family_type")) or pool.get("default") or []
    if not opts:
        return None
    last = ch.get("last_line")
    order = [(ch["id"] + world.date + i) % len(opts) for i in range(len(opts))]
    pick = next((opts[i] for i in order if opts[i] != last), opts[order[0]])
    ch["last_line"] = pick
    return "“" + pick.format(a=address_to_player(world, ch)) + "”"


# ------------------------------------------------------------ AI 글의 외모 일관성 검사

CONTRA = [
    # (외모 기록에 이 말이 들어 있으면, 글에 저 말이 나오면 어긋남)
    ("hair_color", "센 머리", ["새까만 머리", "검은 머리칼을 휘날"]),
    ("hair_color", "검은 머리", ["백발", "흰머리", "센 머리"]),
    ("beard", "", ["수염을 쓰다듬", "수염이 떨"]),
    ("height", "작은 키", ["우뚝한 키", "장신", "훤칠한 키", "8척"]),
    ("height", "장신", ["작은 키", "왜소한"]),
    ("eyes", "크고 동그란 눈", ["가는 눈", "실눈"]),
    ("eyes", "가늘고 긴 눈", ["동그란 눈", "왕방울"]),
    ("physique", "가냘픈", ["건장한", "우람한"]),
    ("physique", "건장한", ["가냘픈", "왜소한"]),
    ("skin", "희고", ["구릿빛", "검게 그을린"]),
    ("skin", "구릿빛", ["희고 고운 살결", "창백한"]),
]


def check_text(world, text, npc_ids):
    """글 속에서 인물 이름 근처(앞뒤 60자)에 외모 기록과 어긋나는 말이 있는지 찾는다."""
    issues = []
    for nid in npc_ids:
        ch = world.characters.get(nid)
        if not ch:
            continue
        app = ch.get("appearance", {})
        name = world.display_name(nid)
        idxs = [i for i in range(len(text)) if text.startswith(name, i)]
        windows = [text[max(0, i - 60): i + 80] for i in idxs] or ([text] if len(npc_ids) == 1 else [])
        for field, has, bad_words in CONTRA:
            val = app.get(field, "")
            if field == "beard":
                if val and "없" not in val:
                    continue  # 수염이 있는 사람은 검사할 것 없음 ('수염이 없다'로 적힌 환관 등은 검사한다)
            elif has not in val:
                continue
            for wnd in windows:
                for bw in bad_words:
                    if bw in wnd:
                        issues.append(f"{name}: 기록은 '{val or '수염 없음'}'인데 글에 '{bw}'")
    return sorted(set(issues))


# ------------------------------------------------------------ 전투·공성의 빛깔

BANNER = {"황건": "누런 두건과 누런 깃발", "관군": "붉은 깃발(한나라는 화덕을 받들어 붉은빛을 쓴다)", "탁현 의용군": "급히 만든 흰 깃발",
          "사병": "집안의 이름을 쓴 깃발", "반란군": "찢어진 붉은 천"}
BATTLE_SENSE = [
    "북소리가 땅을 울리고, 흙먼지 속에서 창끝이 번뜩였다.",
    "화살이 메뚜기 떼처럼 날아와 방패를 두드렸다. 어디선가 말이 비명처럼 울었다.",
    "피 냄새와 땀 냄새가 뒤섞여 숨이 막혔다. 발밑이 미끄러웠다.",
    "징 소리 한 번에 앞 열이 무너지고, 함성이 파도처럼 밀려왔다.",
    "깃발 하나가 기울자 그 아래 사람들이 썰물처럼 흩어졌다.",
    "누군가 이름을 부르며 울부짖었다. 대답은 없었다.",
]
DUEL_SENSE = ["두 사람이 서로 원을 그리며 돌았다. 숨소리만 들렸다.", "칼날이 맞부딪쳐 불똥이 튀었다.",
              "구경하던 양쪽 군사들이 숨을 죽였다."]
SIEGE_SENSE = ["성벽 위에서 끓는 물과 돌이 쏟아졌다.", "사다리 끝에 매달린 이가 비명과 함께 떨어졌다.",
               "성안에서 밥 짓는 연기가 오르지 않은 지 여러 날이다.", "밤마다 성벽 아래에서 곡소리가 들렸다."]


def battle_color(world, stype):
    """전투 장면 기본 문장에 덧붙일 소리·빛깔 (같은 문장이 연달아 나오지 않게)."""
    pool = {"battle": BATTLE_SENSE, "duel": DUEL_SENSE, "siege": SIEGE_SENSE}.get(stype)
    if not pool:
        return []
    used = world.flags.setdefault("sense_used", [])
    cand = [x for x in pool if x not in used[-3:]] or pool
    line = cand[(world.date + len(used)) % len(cand)]
    used.append(line)
    del used[:-6]
    out = [line]
    if stype == "battle" and world.battle:
        from engine import military as M
        a, b = M.army(world, world.battle["a"]), M.army(world, world.battle["b"])
        if a and b:
            fa, fb = BANNER.get(a["faction"]), BANNER.get(b["faction"])
            if fa and fb and not world.flags.get(f"banner_{world.battle['a']}_{world.battle['b']}"):
                world.flags[f"banner_{world.battle['a']}_{world.battle['b']}"] = True
                out.insert(0, f"이쪽은 {fa}, 저쪽은 {josa(fb, '이었다/였다')}.")
    return out


# ------------------------------------------------------------ 장면의 공기 (AI 없을 때)

AIR = {
    ("봄", 0): "새벽안개가 논두렁 위에 낮게 깔려 있었다.", ("봄", 1): "버들개지가 바람에 날렸다.",
    ("봄", 2): "저녁 짓는 연기가 마을 위로 가늘게 올랐다.", ("봄", 3): "봄밤인데도 바람은 아직 찼다.",
    ("여름", 0): "아침부터 볕이 따가웠다.", ("여름", 1): "한낮의 볕이 흙길을 하얗게 달구었다.",
    ("여름", 2): "멀리서 천둥이 우르릉거렸다.", ("여름", 3): "모깃불 연기가 매캐했다.",
    ("가을", 0): "이슬 맺힌 들판이 아침 볕에 반짝였다.", ("가을", 1): "하늘이 높고 바람이 맑았다.",
    ("가을", 2): "노을이 수수밭을 붉게 물들였다.", ("가을", 3): "귀뚜라미 소리가 문지방 밑에서 들렸다.",
    ("겨울", 0): "처마 끝에 고드름이 달렸다.", ("겨울", 1): "마른 바람이 문풍지를 울렸다.",
    ("겨울", 2): "해가 일찍 져 사방이 금세 어두워졌다.", ("겨울", 3): "등잔불 하나에 기대어 긴 밤을 났다.",
}


def air_line(world):
    return AIR.get((calendar.season(world.date), world.part))
