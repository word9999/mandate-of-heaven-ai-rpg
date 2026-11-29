"""어린 시절 압축.

태어나서 184년 2월까지 몇 년 단위로 건너뛰고, 중요한 순간에만 멈춰 선택지 5개를 준다.
선택은 숨겨진 능력치와 성격에 조금씩 영향을 준다.
"""

from data.regions import REGIONS
from engine import calendar
from engine.world import clamp, josa

STOP_AGES = [10, 14]  # 어린 시절은 두 장면만 (메인 이야기로 빨리 들어가게). 그 사이 세월은 고른 일로 채운다

STAGES = {
    6: {
        "title": "여섯 살 무렵",
        "situation": "말을 깨치고 제 발로 동네를 누비기 시작할 나이다. 하루하루를 무엇으로 채울지가 조금씩 아이의 모양을 만든다.",
        "options": [
            ("c6_letters", "어른 곁에서 글자를 하나씩 익힌다", {"지력": 3, "정치": 1}, {"학문": 30}, {}),
            ("c6_leader", "동네 아이들을 몰고 다니며 우두머리 노릇을 한다", {"통솔": 2, "매력": 2}, {}, {"사교": 5}),
            ("c6_stick", "막대기를 칼 삼아 칼싸움 놀이에 빠진다", {"무력": 3}, {"무예": 30}, {"대담": 4}),
            ("c6_watch", "어른들이 일하는 모습을 곁에서 오래 지켜본다", {"정치": 2, "지력": 1}, {"노동": 20}, {}),
            ("c6_wander", "혼자 산과 들을 쏘다니며 해가 지는 줄 모른다", {"무력": 1, "지력": 1}, {}, {"대담": 5, "사교": -3}),
        ],
    },
    10: {
        "events": [
            {
                "title": "열 살, 흉년이 든 해",
                "situation": "가뭄이 들어 곡식이 말라 죽었다. 쌀값이 하루가 다르게 오르고, 이웃 마을에서는 굶어 죽은 사람이 나왔다는 말이 돈다.",
                "options": [
                    ("c10a_share", "제 몫의 끼니를 줄여 어린 식구들에게 나누어 준다", {"매력": 2}, {}, {"도덕": 8}),
                    ("c10a_steal", "밤에 몰래 부잣집 곳간을 넘본다", {"무력": 1, "지력": 1}, {}, {"도덕": -8, "대담": 8}),
                    ("c10a_labor", "어른들을 따라 먼 장터까지 품을 팔러 간다", {"정치": 1, "통솔": 1}, {"노동": 30}, {}),
                    ("c10a_forage", "산에 들어가 나물을 캐고 덫을 놓아 짐승을 잡는다", {"무력": 2}, {"무예": 10}, {"대담": 3}),
                    ("c10a_learn", "글 아는 어른에게 매달려 배고픔을 잊으려 한다", {"지력": 2}, {"학문": 30}, {}),
                ],
            },
            {
                "title": "열 살, 도적이 마을을 덮친 밤",
                "situation": "산에서 내려온 도적 떼가 마을을 덮쳤다. 불길과 비명 속에서 어른들은 저마다 살길을 찾느라 아이들을 돌볼 겨를이 없다.",
                "options": [
                    ("c10b_hide", "어린 식구의 손을 잡고 볏단 속에 숨어 숨을 죽인다", {"지력": 1}, {}, {"도덕": 4}),
                    ("c10b_fight", "몽둥이를 집어 들고 어른들 틈에 끼어 맞선다", {"무력": 2, "통솔": 1}, {"무예": 20}, {"대담": 8}),
                    ("c10b_run", "관아로 달려가 도움을 청한다", {"정치": 1, "매력": 1}, {}, {"대담": 3}),
                    ("c10b_watch", "숨어서 도적들의 얼굴과 말씨를 낱낱이 기억해 둔다", {"지력": 2}, {}, {}),
                    ("c10b_follow", "도적들이 물러갈 때 몰래 뒤를 밟는다", {"무력": 1, "지력": 1}, {}, {"대담": 10}),
                ],
            },
        ],
    },
    14: {
        "title": "열네 살, 갈림길",
        "situation": "해가 바뀌면 열다섯이다. 열다섯부터는 나라에서도 어른과 똑같이 산부(算賦, 사람마다 매기는 세금)를 거두고, "
                     "일도 혼인도 어른 몫으로 친다. 어른들은 이제 아이가 아니라며 앞날을 묻는다. 무엇을 배우고 누구 곁에 설지가 평생을 가를지도 모른다.",
        "options": [
            ("c14_teacher", "이름난 스승을 찾아가 경서를 배운다", {"지력": 3, "정치": 2}, {"학문": 60}, {}),
            ("c14_martial", "창과 칼을 가르쳐 줄 사람을 찾아 매달린다", {"무력": 4, "통솔": 1}, {"무예": 60}, {}),
            ("c14_trade", "집안일이나 남의 집 일을 거들며 살림과 셈을 배운다", {"정치": 3}, {"노동": 40}, {}),
            ("c14_gang", "동네 젊은이들과 어울려 패거리를 만든다", {"통솔": 3, "매력": 2}, {}, {"도덕": -4, "사교": 6}),
            ("c14_office", "현의 관아에 드나들며 심부름을 한다", {"정치": 2, "지력": 1, "매력": 1}, {"말재주": 30}, {}),
        ],
    },
    18: {
        "title": "열여덟 살, 어른이 되어",
        "situation": "몸도 마음도 다 자랐다. 고향에 머물지, 넓은 세상으로 나갈지 정해야 할 때다.",
        "options": [
            ("c18_travel", "고향을 떠나 여러 고을을 떠돌며 견문을 넓힌다", {"지력": 2, "매력": 2}, {}, {"대담": 5}),
            ("c18_house", "집안 살림을 도맡아 꾸려 나간다", {"정치": 3, "통솔": 1}, {"노동": 40}, {}),
            ("c18_youxia", "협객들과 어울리며 의리와 주먹으로 이름을 낸다", {"무력": 3, "매력": 1}, {"무예": 40}, {"대담": 6}),
            ("c18_study", "학문에 매진하여 이름난 선비들과 교유한다", {"지력": 3, "정치": 1}, {"학문": 60}, {}),
            ("c18_money", "장사 밑천을 모으는 데 힘을 쏟는다", {"정치": 2}, {"노동": 30}, {"야망": 4}),
        ],
    },
}

# 184년에 스무 살이 넘는 사람은 어른이 된 뒤의 세월도 몇 해씩 묶어 지나간다 (그사이 무엇을 했느냐가 능력이 된다).
MORE = {  # 같은 나이에도 해마다 다른 일이 벌어지게 (부모보다 아이 자신·또래·마을의 일)
    6: [
        {"title": "여섯 살, 개울가의 여름",
         "situation": "동네 아이들이 개울에서 멱을 감는다. 덩치 큰 아이 하나가 작은 아이의 머리를 물속에 처박고 깔깔댄다. 작은 아이가 허우적거린다.",
         "options": [
             ("c6b_dive", "물에 뛰어들어 작은 아이를 끌어낸다", {"무력": 2}, {}, {"대담": 5, "도덕": 4}),
             ("c6b_fight", "덩치 큰 아이에게 돌을 쥐고 덤빈다", {"무력": 3}, {"무예": 15}, {"대담": 7}),
             ("c6b_call", "어른을 부르러 마을로 내달린다", {"정치": 1, "지력": 1}, {}, {}),
             ("c6b_watch", "같이 깔깔대며 구경한다", {"매력": 1}, {}, {"도덕": -4}),
             ("c6b_trick", "나중에 그 아이 짚신을 몰래 개울에 띄워 보낸다", {"지력": 2}, {}, {"도덕": -2}),
         ]},
        {"title": "여섯 살, 떠돌이 광대가 온 날",
         "situation": "북과 피리를 든 떠돌이 광대패가 마을 어귀 느티나무 아래에 판을 벌였다. 줄을 타고 칼을 삼키는 재주에 아이들이 넋을 놓는다.",
         "options": [
             ("c6c_mimic", "밤늦도록 광대의 재주를 흉내 낸다", {"매력": 2, "무력": 1}, {}, {"사교": 4}),
             ("c6c_story", "광대에게 먼 고을 이야기를 조른다", {"지력": 2, "매력": 1}, {}, {}),
             ("c6c_drum", "북 치는 법을 가르쳐 달라고 매달린다", {"통솔": 1, "매력": 1}, {}, {"사교": 3}),
             ("c6c_steal", "광대의 짐 보따리를 몰래 뒤진다", {"지력": 1}, {}, {"도덕": -5, "대담": 4}),
             ("c6c_follow", "광대패를 따라 이웃 마을까지 쫓아간다", {"무력": 1}, {}, {"대담": 6}),
         ]},
    ],
    14: [
        {"title": "열네 살, 활쏘기 내기",
         "situation": "추수가 끝나고 마을 장정들이 과녁을 세워 활쏘기 내기를 한다. 판돈이 오가고 구경꾼이 몰려든다.",
         "options": [
             ("c14b_shoot", "어른들 틈에 끼어 활을 당긴다", {"무력": 3, "통솔": 1}, {"무예": 40}, {"대담": 4}),
             ("c14b_arrows", "화살을 주워 나르며 어깨너머로 배운다", {"무력": 2, "지력": 1}, {"무예": 20}, {}),
             ("c14b_money", "판돈 셈을 맡아 주며 셈을 익힌다", {"정치": 3}, {"노동": 20}, {}),
             ("c14b_stir", "지는 쪽을 놀려 싸움을 붙인다", {"매력": 1}, {}, {"도덕": -3, "대담": 5}),
             ("c14b_friend", "관아 서리의 아들과 어울린다", {"정치": 2, "매력": 1}, {"말재주": 20}, {"사교": 4}),
         ]},
        {"title": "열네 살, 물꼬 싸움",
         "situation": "가뭄 끝에 이웃 마을과 보(洑)의 물꼬를 두고 다툼이 붙었다. 양쪽 장정들이 몽둥이를 들고 둑 위에서 노려본다.",
         "options": [
             ("c14c_front", "몽둥이를 들고 맨 앞에 선다", {"무력": 3, "통솔": 2}, {"무예": 30}, {"대담": 6}),
             ("c14c_talk", "양쪽 어른들 사이를 오가며 말을 전한다", {"매력": 2, "정치": 2}, {"말재주": 30}, {}),
             ("c14c_night", "밤에 몰래 둑을 터 우리 쪽으로 물을 돌린다", {"지력": 2}, {}, {"도덕": -3, "대담": 4}),
             ("c14c_office", "현 관아에 달려가 판가름을 청한다", {"정치": 2, "지력": 1}, {}, {}),
             ("c14c_rival", "상대 마을 또래와 몰래 친구가 된다", {"매력": 2}, {}, {"사교": 5}),
         ]},
    ],
    18: [
        {"title": "열여덟 살, 수자리 징발",
         "situation": "현에서 장정을 뽑아 변방 수자리로 보낸다는 영이 내렸다. 이름이 불린 집마다 곡소리가 난다. 당신의 이름도 명부에 올랐다.",
         "options": [
             ("c18b_go", "스스로 창을 메고 나선다", {"무력": 3, "통솔": 2}, {"무예": 40}, {"대담": 5}),
             ("c18b_bribe", "아전에게 뒷돈을 써서 빠진다", {"정치": 1}, {}, {"도덕": -3}),
             ("c18b_proxy", "돈을 모아 대신 갈 사람을 산다", {"정치": 2}, {"노동": 20}, {}),
             ("c18b_hide", "산으로 들어가 숨어 지낸다", {"무력": 1, "지력": 1}, {}, {"대담": 5}),
             ("c18b_clerk", "아전 밑에 들어가 명부 일을 돕는다", {"정치": 3, "지력": 1}, {"말재주": 30}, {}),
         ]},
    ],
}
for _age, _evs in MORE.items():
    _st = STAGES[_age]
    STAGES[_age] = {"events": (_st["events"] if "events" in _st else [_st]) + _evs}

ADULT = {
    "title": "{age} 살 무렵",
    "situation": "{span} 해 남짓한 세월이 또 흘렀다. 그사이 무엇에 힘을 쏟으며 살았는가.",
    "options": [
        ("ca_martial", "날마다 새벽에 일어나 창과 칼을 닦고, 이름난 무인을 찾아다니며 겨룬다", {"무력": 4, "통솔": 1}, {"무예": 60}, {"대담": 3}),
        ("ca_study", "경서와 병서를 붙들고, 이름난 선비들의 글방을 드나든다", {"지력": 4, "정치": 1}, {"학문": 60}, {}),
        ("ca_trade", "장사판에서 셈과 흥정을 익히며 재물을 모은다", {"정치": 3, "매력": 1}, {"노동": 40}, {"야망": 3}),
        ("ca_office", "현의 아전 노릇을 하며 관아 일을 몸으로 익힌다", {"정치": 3, "지력": 1}, {"말재주": 40}, {}),
        ("ca_youxia", "협객 무리와 어울려 의리와 주먹으로 이름을 낸다", {"무력": 3, "매력": 2}, {"무예": 40}, {"대담": 5, "도덕": -2}),
        ("ca_lead", "마을 장정들을 모아 도적을 막는 일을 맡는다", {"통솔": 4, "무력": 1}, {"무예": 20}, {"사교": 3}),
        ("ca_idle", "별다른 뜻 없이 그럭저럭 하루하루를 보낸다", {}, {}, {}),
    ],
}

EFFORT_PER_POINT = 0.25  # 선택지의 수치 1점 = 그 기간 동안 해마다 0.25만큼 힘을 쏟음


def plan_stops(world):
    """플레이어 나이에 맞는 멈춤 지점 목록 (태어날 때부터 184년까지)."""
    age_184 = world.age_of(world.player_id)
    stops = [a for a in STOP_AGES if a <= age_184]  # 18세(어른이 되는 해)까지
    a = 22
    while a < age_184 - 1:
        stops.append(a)
        a += 4
    return stops


def _stage(age):
    if age in STAGES:
        return STAGES[age]
    return {"title": ADULT["title"].format(age=_kor_age(age)), "situation": ADULT["situation"].format(span="네"),
            "options": ADULT["options"]}


def _kor_age(n):
    tens = {2: "스물", 3: "서른"}.get(n // 10, "")
    ones = ["", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉"][n % 10]
    return (tens + ones) if tens else str(n)


def _span_after(world, age):
    """이 멈춤에서 고른 일을 몇 해 동안 하게 되나 (다음 멈춤 또는 184년까지)."""
    stops = world.childhood["stops"]
    i = stops.index(age)
    nxt = stops[i + 1] if i + 1 < len(stops) else calendar.years_between(world.player["birth"], calendar.to_ord(184, 2, 1))
    return max(1, nxt - age)


def start(world):
    stops = plan_stops(world)
    world.childhood = {"stops": stops, "index": 0, "stage": None, "last_ord": world.player["birth"]}
    world.phase = "childhood"
    from engine import opening
    opening.ensure_pals(world)  # 어린 시절부터 곁에 있는 벗과 맞수
    return next_stop(world)


def _family_alive(world, at):
    p = world.player
    fam = p.get("family", {})
    out = []
    for key in ["father", "mother"]:
        cid = fam.get(key)
        if cid and world.characters[cid]["alive"]:
            out.append(world.characters[cid])
    for cid in fam.get("siblings", []):
        ch = world.characters[cid]
        if ch["alive"] and ch["birth"] <= at:
            out.append(ch)
    return out


def _compress_years(world, from_ord, to_ord):
    """멈춤 사이의 세월. 가족에게 생긴 일을 정한다."""
    rng = world.rng
    facts = []
    years = max(1, calendar.years_between(from_ord, to_ord))
    p = world.player
    fam = p.get("family", {})
    for key, label in [("father", "아버지"), ("mother", "어머니")]:
        cid = fam.get(key)
        if not cid or not world.characters[cid]["alive"]:
            continue
        for _ in range(years):
            if rng.random() < 0.015:
                ch = world.characters[cid]
                ch["alive"] = False
                ch["death_cause"] = "병"
                ch["location"] = None
                year = calendar.from_ord(to_ord)[0]
                facts.append(f"{label}가 병으로 세상을 떠났다.")
                world.add_chronicle(f"{label}를 병으로 여의었다.")
                world.log_event("death", [cid, p["id"]], [f"{label}가 병으로 죽음"], cause="병")
                break
    if rng.random() < 0.08 * years and not p.get("child_sick"):
        p["child_sick"] = True
        facts.append("한동안 큰 병을 앓았으나 끝내 털고 일어났다.")
        if p.get("talent"):
            from engine import growth
            growth.add_effort(p, {"무력": -0.5})
        else:
            p["attributes"]["무력"] = clamp(p["attributes"]["무력"] - 1, 0, 100)
    for cid in fam.get("siblings", []):
        ch = world.characters[cid]
        if from_ord < ch["birth"] <= to_ord:
            facts.append(f"그사이 {ch['title']} {josa(ch['name'], '이/가')} 태어났다.")
    return facts


def next_stop(world):
    """다음 멈춤 지점으로 시간을 건너뛰고 장면 자료를 만든다. 더 없으면 None."""
    ch = world.childhood
    if ch["index"] >= len(ch["stops"]):
        return None
    age = ch["stops"][ch["index"]]
    at = world.player["birth"] + age * calendar.DAYS_PER_YEAR
    passed = _compress_years(world, ch["last_ord"], at)
    world.date = at
    ch["last_ord"] = at
    from engine import growth
    growth.refresh(world, world.player)
    stage = _stage(age)
    if "events" in stage:
        ev = world.rng.choice(stage["events"])
    else:
        ev = dict(stage)
    if age not in STAGES:
        prev = ch["stops"][ch["index"] - 1] if ch["index"] else 18
        ev["situation"] = ADULT["situation"].format(span=_kor_age(age - prev) if age - prev < 10 else age - prev)
        opts = list(ev["options"])
        world.rng.shuffle(opts)
        ev["options"] = opts[:5]
    world.part = 3 if "밤" in ev["title"] else 1  # '도적이 마을을 덮친 밤'은 밤이다
    ch["stage"] = {"age": age, "title": ev["title"], "situation": ev["situation"],
                   "options": [o[0] for o in ev["options"]]}
    family = _family_alive(world, at)
    # 장면마다 부모가 나오지 않게: 절반은 아무도, 나머지는 한 사람만 (형제가 먼저)
    sibs = [f for f in family if f.get("family", {}).get("of_player") not in ("아버지", "어머니")]
    roll = world.rng.random()
    family = [] if roll < 0.5 else ([world.rng.choice(sibs)] if sibs and roll < 0.8 else world.rng.sample(family, min(1, len(family))))
    home = REGIONS[world.player["home"]]
    facts = passed + [ev["situation"]]
    if ch["index"] == 0:
        y = calendar.from_ord(world.player["birth"])[0]
        facts.insert(0, f"서기 {y}년, {home['province']} {home['name']}에서 태어났다. 젖먹이 시절은 눈 깜짝할 새 지나갔다.")
        origin = mark_origin(world.player)
        if origin:
            facts.insert(1, origin)  # 처음부터 가진 흉터·자국은 생긴 까닭을 한 번 밝혀 둔다
    from engine import opening
    if ch["index"] == 0:
        line = opening.first_stop_line(world)
        if line:
            facts.append(line)
    return {
        "scene_type": "childhood",
        "title": ev["title"],
        "facts": facts,
        "family_present": [f["id"] for f in family],
        "also_npc": opening.stop_npcs(world),  # 벗과 맞수 (이야기에 나온 사람이 된다)
        "place": f"{home['province']} {home['name']}의 고향 마을",
    }


MARK_ORIGIN = {
    "화상": "세 살 무렵 아궁이 곁에서 놀다가 끓는 솥에 손등을 데었다. 그 자국은 자라면서 옅어졌을 뿐 끝내 사라지지 않았다.",
    "눈썹 끝": "다섯 살 무렵 돌담에서 굴러떨어져 눈썹 끝이 찢어졌다. 아물고 난 자리에 가는 흉터가 남았다.",
    "이마": "어릴 적 마당에서 넘어져 이마를 찧었다. 그 자리에 옅은 흉터가 남았다.",
    "턱 아래": "어릴 적 나뭇가지에 턱 아래를 긁혔다. 희미한 흉터가 남았다.",
}


def mark_origin(p):
    """플레이어가 처음부터 지닌 흉터·자국이 생긴 까닭 (점은 타고난 것이라 따로 밝히지 않는다)."""
    for m in (p.get("appearance") or {}).get("marks") or []:
        for key, text in MARK_ORIGIN.items():
            if key in m:
                return text
    return None


def _option(age, opt_id):
    stage = _stage(age)
    pools = [e["options"] for e in stage["events"]] if "events" in stage else [stage["options"]]
    for pool in pools:
        for o in pool:
            if o[0] == opt_id:
                return o
    return None


def candidates(world):
    st = world.childhood["stage"]
    out = []
    for oid in st["options"]:
        o = _option(st["age"], oid)
        out.append({"id": oid, "label": o[1], "hint": "몇 해 동안 이렇게 산다. 무엇을 했느냐가 그대로 몸과 머리에 남는다."})
    return out  # '열여덟 살로 건너뛰기' 같은 선택지는 두지 않는다 (사람이 세월을 건너뛸 수는 없다)


def best_option(world):
    """건너뛸 때: 가장 큰 재능 쪽의 일을 고른다."""
    p = world.player
    tal = p.get("talent") or p["attributes"]
    st = world.childhood["stage"]
    opts = [_option(st["age"], oid) for oid in st["options"]]
    return max(opts, key=lambda o: sum(tal.get(a, 0) * v for a, v in o[2].items()))[0]


def skip_all(world):
    """남은 어린 시절을 한 번에: 장면마다 재능 쪽 일을 고르고 184년으로."""
    facts = []
    while world.childhood and world.childhood.get("stage"):
        res = resolve(world, best_option(world))
        facts.append(res["chosen"])
        if not next_stop(world):
            break
    return facts


def resolve(world, opt_id):
    st = world.childhood["stage"]
    o = _option(st["age"], opt_id)
    p = world.player
    _, label, attr_d, exp_d, pers_d = o
    # 고른 일을 다음 멈춤까지 몇 해 동안 한다 → 그만큼 노력이 쌓인다 (능력은 재능 × 노력으로 정해진다)
    from engine import growth
    span = _span_after(world, st["age"])
    if p.get("talent"):
        growth.add_effort(p, {a: v * EFFORT_PER_POINT * span for a, v in attr_d.items()})
    else:
        for a, v in attr_d.items():
            p["attributes"][a] = clamp(p["attributes"][a] + v, 0, 100)
    for k, v in exp_d.items():
        p["exp"][k] = p["exp"].get(k, 0) + v
    for k, v in pers_d.items():
        p["personality"][k] = clamp(p["personality"][k] + v, 0, 100)
    world.log_event("childhood", [p["id"]], [f"{st['title']}: {label}"], visibility="private")
    world.add_chronicle(f"{st['title']} — {label}")
    world.childhood["index"] += 1
    p.setdefault("child_choices", []).append(opt_id)
    from engine import opening
    out = opening.childhood_outcome(world, opt_id)
    return {"facts": [f"(선택) {label}"] + ([out] if out else []), "chosen": label}


def finish(world):
    """어린 시절을 마치고 184년 2월로 들어간다."""
    passed = _compress_years(world, world.childhood["last_ord"], calendar.to_ord(184, 2, 1))
    world.date = calendar.to_ord(184, 2, 1)
    world.last_sim = world.date
    world.part = 0
    world.phase = "world"
    world.childhood = None
    p = world.player
    from engine import growth
    growth.refresh(world, p)
    age = world.age_of(p["id"])
    if age >= 18 and p["family_type"] != "고아":
        # 군호 집안이라도 병졸 자리는 저절로 생기지 않는다 — 관아를 찾아가 청하고 시험을 봐야 한다 (engine/jobs.py)
        p["occupation"] = {"농민": "농사꾼", "호족": "호족 집안의 자제", "군인": "군호 집안의 젊은이",
                           "상인": "장사꾼", "명문": "글 읽는 선비"}.get(p["family_type"], "")
    elif p["family_type"] == "고아":
        p["occupation"] = "떠돌이"
    money = settle_purse(world)
    from engine import goals
    goals.set_from_childhood(world, p.get("child_choices") or [])
    goals.check_progress(world)  # 처음 자리를 적어 둔다 (알림 없음)
    return passed + ([money] if money else [])


# 스무 살 남짓한 자식이 제 손에 쥐고 있을 만한 돈 (몇 해 품을 팔거나 용돈을 모은 것)
OWN_SAVINGS = {"농민": (30, 90), "군인": (40, 120), "명문": (40, 120), "상인": (150, 400), "호족": (300, 800), "고아": (10, 50)}
SAVINGS_FROM = {"농민": "몇 해 동안 남의 논밭에 품을 팔아 한 푼 두 푼 모은", "군인": "군영 잡일을 거들고 받은 삯을 모은",
                "명문": "남의 편지를 대신 써 주고 받은 삯을 모은", "상인": "가게 일을 거들며 받은 몫을 모은",
                "호족": "집안 어른들에게 받은 용돈을 모은", "고아": "떠돌며 품을 팔아 겨우 모은"}


def settle_purse(world):
    """어른이 되었다고 집안 돈이 주인공 주머니로 들어오지 않는다.
    부모가 살아 있으면 집안 살림 돈은 집안 어른(아버지, 없으면 어머니)이 쥐고, 주인공 손에는 제가 모은 몇십 전뿐이다.
    부모가 없으면 남긴 것이 주인공 몫이 되고, 그 까닭을 밝힌다. 돌려주는 값: 첫 장면에 넣을 사실 한 줄."""
    p = world.player
    rng = world.rng
    fam = p.get("family") or {}
    head = next((world.characters[c] for c in (fam.get("father"), fam.get("mother"))
                 if c and world.characters[c]["alive"]), None)
    lo, hi = OWN_SAVINGS.get(p["family_type"], (20, 80))
    own = min(p["wealth"], rng.randrange(lo, hi + 1) // 10 * 10)
    src = SAVINGS_FROM.get(p["family_type"], "모은")
    if head:
        head["wealth"] = head.get("wealth", 0) + max(0, p["wealth"] - own)
        p["wealth"] = own
        who = head["family"]["of_player"]
        return (f"집안 살림 돈과 곡식은 {josa(who, '이/가')} 쥐고 있다. 당신 손에 있는 것은 {src} {own}전이 전부다.")
    if p["family_type"] == "고아":
        p["wealth"] = own
        return f"가진 것이라고는 {src} {own}전이 전부다."
    left = p["wealth"]
    return f"부모님이 세상을 떠나며 남긴 살림이 이제 당신 몫이 되었다. 돈으로 치면 {left}전 남짓이다."
