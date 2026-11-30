"""군주를 찾아가 휘하의 장수로 써 달라고 청한다 — '어느새 장수가 되어 있었다'가 아니라 과정이 있다.

1) 문 앞: 측근이나 문지기가 누구냐, 무슨 일이냐 묻는다. 이름과 내력을 대거나, 싸움터의 공을 내세우거나, 돈을 쥐여 준다.
2) 대면: 군주가 제 눈으로 사람을 본다. 숫자가 아니라 소문(renown)·쌓은 공(merit)·눈대중(sizing_up)·집안·말솜씨로.
   그리고 무엇으로 쓰임을 받겠느냐 — 무예 / 병법 / 뜻 / 예물.
3) 시험: 휘하 장수와 겨루기(일기토를 목숨 걸지 않는 겨루기로 다시 씀) 또는 병법 문답.
4) 결과: 높이 사면 군사마로 군사 천~수천, 그다음 군후, 보통이면 둔장, 낮으면 병졸로 받거나 돌려보낸다.

군주마다 다르다 (정사+연의의 그 사람답게):
- 조조: 재주를 아낀다. 출신을 묻지 않고 파격으로 쓴다. 대신 의심이 많아 곁에 사람을 붙여 지켜본다. 기책을 좋아한다.
- 원소: 가문과 이름을 따진다. 겉으로는 후하게 대하나 결단이 느리다. 한미한 집안이면 높은 자리를 주지 않는다.
- 원술: 원소보다 더 가문을 따지고 남을 깔본다 (연의 사수관의 '일개 궁수' 같은 태도).
- 유비: 사람됨과 뜻, 의리를 본다. 신분이 낮아도 따뜻하게 맞는다. 다만 군사가 적어 줄 수 있는 자리가 작다.
- 손견·손책: 무용. 말보다 솜씨를 먼저 보자며 곧장 겨루게 한다. 이기면 크게 쓴다.
- 손권: 사람을 알아보고 맡긴다. 무용과 식견을 함께 본다.
- 동탁·여포: 힘과 재물. 측근에게 뇌물이 잘 통하고, 예물을 바치면 낯빛이 달라진다. 인의를 말하면 비웃는다.
- 공손찬: 무용을 높이 산다. 명문가 선비는 오히려 꺼린다(정사: 사대부를 누르고 장사꾼·점쟁이와 어울렸다).
- 유표: 명사를 반긴다. 무예보다 학식과 말씨를 본다.
엔진이 숨은 수치로 정하고, AI는 그 과정을 그린다. 숫자는 화면에 드러나지 않는다.
"""

from data.regions import REGIONS
from engine.world import clamp, josa

RETRY = 180   # 한 번 돌려보내지면 반년은 다시 찾아가기 어렵다
PHASE = "petition"

# 군주의 결 — fam: 집안, fame: 이름·공, martial: 무예, wit: 병법·식견, virtue: 사람됨·뜻, gift: 재물
# forced: 무엇을 말하든 먼저 솜씨를 보자는 군주, pref: 좋아하는 병법의 결, gate/spar: 문 앞의 측근 / 겨룰 장수(역사 인물 key)
STYLE = {
    "caocao": dict(fam=0.3, fame=1.0, martial=1.0, wit=1.3, virtue=0.4, gift=0.2, pref="기책", bonus=0.6,
                   suspicious=True, gate=["xunyu", "xiahoudun", "dianwei", "xuchu"],
                   spar=["xuchu", "dianwei", "xiahoudun", "xiahouyuan", "caoren"],
                   q="적이 우리보다 열 배 많고 군량도 넉넉하다. 그대라면 어찌 싸우겠는가?"),
    "liubei": dict(fam=0.1, fame=0.6, martial=0.7, wit=0.7, virtue=1.6, gift=-0.4, pref="덕", warm=True,
                   gate=["sunqian", "jianyong", "mizhu", "guanyu", "zhangfei"], spar=["zhangfei", "guanyu", "zhaoyun"],
                   q="백성은 굶주리고 적은 쳐들어온다. 그대라면 무엇부터 하겠는가?"),
    "yuanshao": dict(fam=1.6, fame=0.8, martial=0.5, wit=0.6, virtue=0.3, gift=0.3, pref="정공", low_reject=True,
                     indecisive=True, gate=["shenpei", "guotu", "xuyou", "tianfeng"], spar=["yanliang", "wenchou", "zhanghe"],
                     q="그대는 어느 집안 사람이며 무엇을 배웠는가? 적이 성을 굳게 지키고 나오지 않으면 어찌하겠는가?"),
    "yuanshu": dict(fam=1.9, fame=0.4, martial=0.5, wit=0.3, virtue=0.0, gift=0.8, pref="정공", low_reject=True,
                    arrogant=True, gate=[], spar=[],
                    q="그대 같은 자가 내게 무엇을 해 줄 수 있다는 것인가?"),
    "sunjian": dict(fam=0.2, fame=0.9, martial=1.6, wit=0.5, virtue=0.3, gift=0.1, pref="과감", forced=True,
                    gate=["chengpu", "huanggai", "hantang"], spar=["chengpu", "huanggai", "hantang"]),
    "sunce": dict(fam=0.2, fame=1.0, martial=1.6, wit=0.6, virtue=0.4, gift=0.1, pref="과감", forced=True, bonus=0.3,
                  gate=["zhangzhao", "zhouyu", "chengpu"], spar=["taishici", "zhoutai", "chengpu", "huanggai"]),
    "sunquan": dict(fam=0.3, fame=0.9, martial=1.0, wit=1.1, virtue=0.6, gift=0.1, pref="기책", bonus=0.3,
                    gate=["zhangzhao", "lusu", "zhouyu"], spar=["zhoutai", "ganning", "taishici"],
                    q="강을 건너오는 대군을 어찌 막겠는가?"),
    "dongzhuo": dict(fam=0.1, fame=0.6, martial=1.5, wit=0.2, virtue=-0.6, gift=1.8, pref="과감", forced=True,
                     bribable=True, gate=["liru", "lijue"], spar=["huaxiong", "lijue", "guosi", "xurong"]),
    "lvbu": dict(fam=0.0, fame=0.8, martial=1.7, wit=0.3, virtue=0.0, gift=1.0, pref="과감", forced=True, bribable=True,
                 gate=["chengong", "zhangliao"], spar=["gaoshun", "zhangliao"]),
    "gongsunzan": dict(fam=-0.3, fame=0.8, martial=1.4, wit=0.5, virtue=0.2, gift=0.4, pref="과감",
                       gate=[], spar=["zhaoyun"], q="오환의 기병이 몰려온다면 어찌하겠는가?"),
    "liubiao": dict(fam=1.0, fame=0.5, martial=0.4, wit=1.3, virtue=0.8, gift=0.2, pref="정공", indecisive=True,
                    gate=["kuaiyue", "caimao"], spar=["caimao", "huangzhong"],
                    q="형주는 사방이 적이다. 그대라면 이 땅을 어찌 지키겠는가?"),
}
DEFAULT = dict(fam=0.6, fame=0.8, martial=1.0, wit=0.8, virtue=0.5, gift=0.4, pref="정공", gate=[], spar=[],
               q="그대에게 군사를 맡기면 어찌 쓰겠는가?")
LORD_KEYS = list(STYLE) + ["taoqian", "liuzhang", "zhangxiu", "mateng", "kongrong", "liuyao", "yuantan", "yuanshang"]
SKIP_FACTIONS = ("관군", "황건", "사병", "반란군", "천자 호위군", "흑산적", "백파적", "산월")

ANSWERS = {
    "정공": "진을 굳게 치고 군량길을 지키며, 서두르지 않고 정면으로 누르겠습니다.",
    "기책": "적의 군량을 불사르고, 허를 찔러 밤에 치겠습니다. 많은 군사도 먹지 못하면 흩어집니다.",
    "덕": "먼저 백성의 마음을 얻겠습니다. 백성이 따르면 군사는 저절로 모이고, 적은 스스로 무너집니다.",
    "과감": "제가 먼저 진 앞에 나가 적장의 목을 베어 기세를 꺾겠습니다.",
}


def _st(lord):
    return STYLE.get(lord.get("key"), DEFAULT)


def _K(world, key):
    from engine.history import K
    return K(world, key)


def _army_for(world, lord):
    """그 군주가 이 고을에서 거느린 군대 (군주가 직접 이끄는 것이 먼저)."""
    from engine import military as M
    here = [a for a in M.armies_at(world, lord["location"]) if a["troops"] > 0]
    own = [a for a in here if a["commander"] == lord["id"]]
    if own:
        return max(own, key=lambda a: a["troops"])
    if lord.get("faction") in (None, "관동군", *SKIP_FACTIONS):
        return None
    same = [a for a in here if a["faction"] == lord.get("faction")]
    return max(same, key=lambda a: a["troops"]) if same else None


def _serves_under(world, c):
    """세력 이름(○○군)의 주인이 따로 살아 있으면, 이 사람은 그 밑의 장수다."""
    fac = c.get("faction") or ""
    if not fac.endswith("군") or len(fac) < 3:
        return False
    head = fac[:-1]
    if head == c["name"]:
        return False
    return any(o["alive"] and o["name"] == head and o.get("historical") for o in world.characters.values())


def lords_here(world):
    p = world.player
    out = []
    for key in LORD_KEYS:
        c = _K(world, key)
        if not c or not c["alive"] or c.get("location") != p.get("location") or c.get("captured_by"):
            continue
        if c.get("hidden_until") and world.date < c["hidden_until"]:
            continue
        if c.get("faction") in SKIP_FACTIONS:
            continue
        if _serves_under(world, c):
            continue  # 189년의 여포처럼 아직 남(동탁) 밑에 있는 사람은 '군주'로 찾아갈 수 없다
        a = _army_for(world, c)
        if a:
            out.append((c, a))
    return out


def candidates(world):
    p = world.player
    if world.phase != "world" or world.talking_to or p.get("army") or world.age_of(p["id"]) < 16 or p["gender"] != "male":
        return []
    out = []
    tries = world.flags.get("lord_try") or {}
    for c, a in lords_here(world)[:2]:
        if world.date - tries.get(str(c["id"]), -10 ** 6) < RETRY:
            continue
        from engine.actions import deserted_from
        if deserted_from(world, c["id"], c.get("faction"), a["id"]):
            continue  # 제 군을 버리고 달아난 자가 같은 군주에게 장수로 써 달라 청하던 것
        name = c["name"]  # 군대를 거느린 군주의 이름은 고을 사람 누구나 안다
        out.append({"id": f"lord:{c['id']}", "label": f"{josa(name, '을/를')} 찾아가 휘하의 장수로 써 달라고 청한다",
                    "hint": f"{a['name']}의 군영. 문을 지나 군주를 만나고, 시험을 볼 것이다"})
    return out


# ------------------------------------------------------------ 평가에 쓰는 것들 (숫자는 드러내지 않는다)

def _fame(world):
    from engine import military as M, renown
    p = world.player
    ds = renown.known_here(world, p.get("location"))
    tier = sum(d["tier"] for d in ds[:3])
    return min(3.0, tier * 0.6 + M.merit_total(world, p["id"]) / 12), ds


def _family(world, lord):
    ft = world.player["family_type"]
    v = {"명문": 1.5, "호족": 0.9, "군인": 0.3, "농민": -0.3, "상인": -0.6, "고아": -1.0}.get(ft, 0)
    if lord.get("key") == "gongsunzan" and ft == "명문":
        v = -0.5  # 사대부를 꺼린다
    if lord.get("key") == "gongsunzan" and ft == "상인":
        v = 0.5
    return v


def _speech(world):
    at = world.player["attributes"]
    return (at["매력"] - 50) / 25 + (at["지력"] - 50) / 50


def _martial_look(world, lord):
    """군주의 눈대중: 몸집·차림·소문으로 보이는 힘 (진짜 무력은 보지 않는다, urges.look_strength).
    군주 자신과 견주면(sizing_up) 센 군주 눈에는 누구나 만만해 보이니, 장수감으로서 보이는 힘을 그대로 쓴다."""
    from engine import urges
    s = urges.look_strength(world, world.player_id)
    v = clamp((s - 0.5) / 2, -1.0, 1.5)
    label = "만만치 않아 보인다" if v >= 0.6 else ("평범해 보인다" if v >= -0.3 else "대단치 않아 보인다")
    return label, v


def _virtue(world):
    p = world.player
    v = (p["personality"]["도덕"] - 50) / 25 + (p["attributes"]["매력"] - 50) / 30
    v += 0.5 * sum(t in p["traits"] for t in ("의리", "의협심", "충직", "인정 많음", "관대"))
    v -= 0.6 * sum(t in p["traits"] for t in ("잔혹", "탐욕", "가학"))
    return v


def _taint(world, lord):
    """의심을 살 만한 것: 적 편이었거나 악명이 있다."""
    from engine.battle import hostile
    p = world.player
    t = 0.0
    if p.get("faction") and lord.get("faction") and p["faction"] != lord["faction"] and hostile(p["faction"], lord["faction"], world):
        t += 1.5
    t += min(2.0, sum((world.flags.get("infamy") or {}).values()) / 20)
    return t


def _pet(world):
    return world.flags.get("petition")


def _end(world, facts, refused=True):
    pet = world.flags.pop("petition", None)
    if pet and refused:
        world.flags.setdefault("lord_try", {})[str(pet["lord"])] = world.date
    world.phase = "world"
    return facts


# ------------------------------------------------------------ 1) 문 앞

def start(world, aid):
    p = world.player
    lord = world.characters[int(aid.split(":")[1])]
    a = _army_for(world, lord)
    if not a:
        return {"scene_type": "routine", "facts": ["찾아갔지만 그 군영은 이미 자리를 옮긴 뒤였다."]}
    st = _st(lord)
    world.advance_parts(1)
    gate = next((c for c in (_K(world, k) for k in st["gate"])
                 if c and c["alive"] and c.get("location") == p["location"] and c["id"] != lord["id"]), None)
    world.flags["petition"] = {"lord": lord["id"], "army": a["id"], "gate": gate["id"] if gate else None,
                               "stage": "gate", "score": 0.0, "notes": [], "date": world.date}
    world.phase = PHASE
    place = REGIONS[p["location"]]["name"]
    facts = [f"{place}에 자리 잡은 {a['name']}의 군영을 찾아갔다. 창을 든 병사들이 영문을 지키고 깃발이 바람에 펄럭였다."]
    if gate:
        again = world.rel(gate["id"], p["id"]).get("met")  # 이미 한 번 문 앞에서 본 사람
        world.rel(p["id"], gate["id"])["met"] = True
        world.rel(gate["id"], p["id"])["met"] = True
        gn = world.display_name(gate["id"])
        if again:
            facts.append(f"영문 안쪽에서 {josa(gn, '이/가')} 나왔다. 당신을 알아보고는 '또 오셨구려' 하는 얼굴로, 이번에는 무슨 일이냐고 물었다.")
        else:
            facts.append(f"영문 안쪽에서 {josa(gn, '이/가')} 나와 위아래로 훑어보더니, 누구이며 무슨 일로 주공을 뵙겠다는 것이냐고 물었다.")
    else:
        facts.append("문을 지키던 군관이 창을 가로막으며, 누구이며 무슨 일로 장군을 뵙겠다는 것이냐고 물었다.")
    return {"scene_type": "routine", "facts": facts, "focus_npc": gate["id"] if gate else None}


def gate_candidates(world):
    p = world.player
    fame, ds = _fame(world)
    out = [{"id": "lp_name", "label": "이름과 집안, 살아온 내력을 밝히고 정중히 뵙기를 청한다", "hint": "말솜씨"}]
    if ds or fame >= 0.8:
        out.append({"id": "lp_deed", "label": "싸움터에서 세운 공을 들어 장군께 쓰임을 받고 싶다고 한다", "hint": "이름값"})
    if p["wealth"] >= 200:
        out.append({"id": "lp_bribe", "label": "문을 지키는 이에게 200전을 슬쩍 쥐여 준다", "hint": "뇌물. 통할 수도, 역효과일 수도"})
    out.append({"id": "lp_leave", "label": "그만두고 발길을 돌린다", "hint": "물러난다"})
    return out


def _gate(world, aid):
    p = world.player
    pet = _pet(world)
    lord = world.characters[pet["lord"]]
    st = _st(lord)
    gate = world.characters.get(pet["gate"]) if pet["gate"] else None
    gn = world.display_name(gate["id"]) if gate else "군관"
    rng = world.rng
    fame, ds = _fame(world)
    facts = []
    if aid == "lp_leave":
        return {"scene_type": "routine", "facts": _end(world, ["고개를 숙이고 영문 앞을 떠났다. 다음에 다시 올 수도 있을 것이다."], refused=False)}
    if aid == "lp_bribe":
        p["wealth"] -= 200
        clean = gate and any(t in gate["traits"] for t in ("청렴", "강직", "충직"))
        if clean or (lord.get("key") == "liubei" and gate):
            facts.append(f"{josa(gn, '은/는')} 내민 돈을 밀어내며 낯을 굳혔다. '주공께서는 이런 것으로 사람을 들이지 않으시오.'")
            pet["score"] -= 0.6
            pet["notes"].append("문 앞에서 뇌물을 내밀었다가 핀잔을 들었다")
            if gate:
                world.adjust(gate["id"], p["id"], respect=-8, trust=-5)
            p["wealth"] += 200
        else:
            facts.append(f"{josa(gn, '이/가')} 돈을 소매에 넣더니 말씨가 한결 부드러워졌다. '잠시 기다리시오. 내 말씀을 잘 여쭈어 드리리다.'")
            pet["score"] += 0.8 if st.get("bribable") else 0.3
            pet["notes"].append("측근에게 돈을 써서 말이 잘 전해졌다")
            if gate:
                gate["wealth"] = gate.get("wealth", 0) + 200
                world.adjust(gate["id"], p["id"], affection=6)
    elif aid == "lp_deed":
        line = ds[0]["text"].replace("{name}이라는", p["name"] + "이라는").replace("{name}", p["name"]) if ds else ""
        if ds:
            facts.append(f"{josa(gn, '이/가')} 눈을 크게 떴다. '혹시 그 소문의…' 그도 들은 이야기가 있었다. '{line}'")
            pet["score"] += 0.4 + 0.3 * ds[0]["tier"]
            pet["notes"].append("문 앞의 측근도 이미 소문을 들어 알고 있었다")
        else:
            facts.append(f"{josa(gn, '은/는')} 공을 아뢰는 말을 묵묵히 듣고는, 장부에 적힌 것이 있는지 알아보겠다며 안으로 들어갔다.")
            pet["score"] += 0.2
    else:
        sp = _speech(world) + _family(world, lord) * st["fam"] * 0.5
        if sp >= 0.6:
            facts.append(f"내력을 차근차근 밝히자 {josa(gn, '이/가')} 고개를 끄덕였다. '말씨가 반듯하구려. 들어가 아뢰어 보겠소.'")
            pet["score"] += 0.3
        elif sp >= -0.4:
            facts.append(f"{josa(gn, '은/는')} 시큰둥한 얼굴로 듣더니, 기다리라는 말만 남기고 안으로 들어갔다.")
        else:
            facts.append(f"{josa(gn, '은/는')} 코웃음을 쳤다. 그래도 이름을 적어 들어가기는 했다.")
            pet["score"] -= 0.2
    # 문턱: 원술·원소의 측근은 한미한 집안을 문에서 돌려보내기도 한다
    if st.get("low_reject") and _family(world, lord) < 0 and fame < 1.2 and pet["score"] < 0.7 \
            and rng.random() < (0.6 if st.get("arrogant") else 0.2):  # 원소는 손님을 후하게 맞는 척은 한다
        world.advance_parts(2)
        facts.append("한참 뒤에 나온 측근이 말했다. '장군께서는 근본도 모르는 자를 만날 틈이 없다 하십니다.' 영문은 끝내 열리지 않았다.")
        return {"scene_type": "routine", "facts": _end(world, facts)}
    waited = "한나절" if pet["score"] >= 0.3 else "사흘"
    if waited == "사흘":
        from engine import military as M
        from engine.simulation import pass_days
        world.phase = "world"
        pass_days(world, 2)
        a = M.army(world, pet["army"])
        if world.phase != "world" or not lord["alive"] or lord.get("location") != p.get("location") \
                or not a or not a["alive"] or a["location"] != p.get("location"):  # 기다리는 사이에 큰일이 났다
            world.flags.pop("petition", None)
            if world.phase == PHASE:
                world.phase = "world"
            return {"scene_type": "routine", "facts": facts + ["기다리는 사이에 군영에 큰일이 생겨 만남은 흐지부지되었다."]}
        world.phase = PHASE
    else:
        world.advance_parts(2)
    pet["stage"] = "meet"
    facts += _meet_facts(world, lord, waited)
    return {"scene_type": "first_meeting", "facts": facts, "focus_npc": lord["id"]}


# ------------------------------------------------------------ 2) 대면

def _meet_facts(world, lord, waited):
    p = world.player
    pet = _pet(world)
    st = _st(lord)
    world.rel(p["id"], lord["id"]).update({"met": True, "knows_name": True})
    world.rel(lord["id"], p["id"])["met"] = True
    fame, ds = _fame(world)
    label, look = _martial_look(world, lord)
    fam = _family(world, lord)
    # 첫인상: 군주의 결대로 무게를 단다
    first = fame * st["fame"] * 0.6 + fam * st["fam"] * 0.5 + look * st["martial"] * 0.5 + _speech(world) * 0.3
    r = world.rel(lord["id"], p["id"])
    first += r["respect"] / 60 + r["affection"] / 80 - r["resentment"] / 40
    from engine import bonds
    if bonds.has(world, lord["id"], good=True):
        first += 0.6  # 함께 싸웠거나 휘하에 있던 사람이다
    pet["score"] += first
    taint = _taint(world, lord)
    pet["taint"] = taint
    name = lord["name"]
    facts = [f"{waited}을 기다린 끝에 장막 안으로 불려 들어갔다. 상석에 {josa(name, '이/가')} 앉아 있었다."]
    knew = bonds.recall(world, lord["id"])
    if knew:
        facts.append(knew)
    key = lord.get("key")
    # 군주의 눈 (숫자가 아니라 말과 몸짓으로)
    if key == "caocao":
        facts.append(f"{josa(name, '은/는')} 가는 눈으로 한참을 들여다보았다. 집안이 어떠냐는 말은 끝내 묻지 않았다. 대신 무엇을 할 줄 아느냐고 물었다.")
    elif key in ("yuanshao", "yuanshu"):
        if fam >= 0.9:
            facts.append(f"집안 이름을 듣자 {josa(name, '이/가')} 비로소 몸을 조금 앞으로 기울였다. '그 집안이라면 들은 바 있소.'")
        else:
            facts.append(f"{josa(name, '은/는')} 집안 내력을 듣더니 눈썹을 살짝 찌푸렸다. 곁의 모사들이 서로 눈짓을 주고받았다."
                         + (" '일개 필부가 감히…' 하는 말이 들릴 듯 말 듯 새어 나왔다." if key == "yuanshu" else ""))
    elif key == "liubei":
        facts.append(f"{josa(name, '이/가')} 몸소 자리에서 일어나 맞으며 앉기를 권했다. 신분을 묻기보다 어디서 왔고 무엇을 보았는지를 물었다.")
    elif key in ("sunjian", "sunce"):
        facts.append(f"{josa(name, '이/가')} 시원하게 웃었다. '장수가 되겠다고? 말로는 누구나 장수지. 솜씨부터 보자.'")
    elif key in ("dongzhuo", "lvbu"):
        facts.append(f"{josa(name, '은/는')} 술잔을 든 채 비스듬히 기대앉아 몸집부터 훑었다. 팔뚝과 어깨를 보는 눈이 노골적이었다.")
    else:
        facts.append(f"{josa(name, '은/는')} 이것저것 묻더니 잠자코 생각에 잠겼다.")
    if ds:
        facts.append("소문은 이미 이 장막 안에도 닿아 있었다. 곁의 장수 하나가 낮게 무어라 아뢰자 군주의 눈빛이 달라졌다.")
    if look >= 0.6:
        facts.append(f"{name}의 눈길이 당신의 어깨와 손에 잠시 머물렀다. 한눈에도 만만치 않은 사람으로 본 것이다.")
    elif look < -0.3:
        facts.append(f"{name}의 눈에 당신은 아직 대단치 않아 보이는 듯했다." if not _st(lord).get("warm")
                     else f"{name}의 낯빛은 온화했지만, 아직 당신을 어떤 사람인지 가늠하는 눈치였다.")
    if taint >= 1.0:
        facts.append("곁에 선 측근 하나가 당신의 지난 일을 아는 듯 군주의 귀에 무어라 속삭였다. 군주의 눈이 한순간 차가워졌다.")
    if _st(lord).get("warm"):
        # 몸소 일어나 맞아 놓고 '그래, 그대는 무엇으로 내 쓰임이…'라고 거만하게 묻던 것
        near = p.get("location") == p.get("home")  # 같은 고을 사람에게 '먼 길 오셨구려'가 나오던 것
        head = "같은 고을 사람이라 하셨지요." if near else "먼 길 오셨구려."
        facts.append(f"{josa(name, '이/가')} 부드럽게 물었다. '{head} 그대는 무엇을 하고자 이 사람을 찾아오셨소?'")
    else:
        facts.append(f"{josa(name, '이/가')} 물었다. '그래, 그대는 무엇으로 내 쓰임이 되겠다는 것인가?'")
    return facts


def meet_candidates(world):
    p = world.player
    out = [{"id": "lp_martial", "label": "무예로 쓰임을 받겠다며, 휘하의 장수와 겨루어 보겠다고 한다", "hint": "겨루기 시험"},
           {"id": "lp_strategy", "label": "병법과 천하의 형세를 아뢰겠다고 한다", "hint": "문답 시험"},
           {"id": "lp_virtue", "label": "어지러운 세상에 백성을 구하고 싶다는 뜻을 아뢴다", "hint": "사람됨"}]
    if p["wealth"] >= 500:
        out.append({"id": "lp_gift", "label": "준비해 온 예물(500전어치)을 바친다", "hint": "500전"})
    out.append({"id": "lp_leave", "label": "공손히 절하고 물러난다", "hint": "그만둔다"})
    return out


def _meet(world, aid):
    p = world.player
    pet = _pet(world)
    lord = world.characters[pet["lord"]]
    st = _st(lord)
    name = lord["name"]
    facts = []
    if aid == "lp_leave":
        return {"scene_type": "routine", "facts": _end(world, [f"{name}에게 절하고 물러났다. 장막을 나서는 등 뒤가 서늘했다."], refused=False)}
    if aid == "lp_gift":
        p["wealth"] -= 500
        lord["wealth"] = lord.get("wealth", 0) + 500
        g = st["gift"]
        if g >= 1.0:
            facts.append(f"예물을 보자 {name}의 낯빛이 확 펴졌다. '하하, 사람을 볼 줄 아는구나!'")
        elif g > 0:
            facts.append(f"{josa(name, '은/는')} 예물을 받아 옆으로 밀어 두었다. 기뻐하는 기색은 크지 않았다.")
        else:
            facts.append(f"{josa(name, '은/는')} 예물을 정중히 돌려주었다. '마음만 받겠소. 이것은 군사들 먹일 쌀값으로 쓰시오.' 그래도 그 마음은 기억하는 눈치였다.")
            p["wealth"] += 500
            lord["wealth"] -= 500
        pet["score"] += g * 0.9
        pet["notes"].append("예물을 바쳤다")
        if st.get("forced") and g < 1.5:
            return _start_spar(world, facts + [f"'좋다. 그래도 솜씨는 봐야지.' {josa(name, '이/가')} 휘하 장수 하나를 불러냈다."])
        if not st.get("forced"):
            pet["stage"] = "ask"
            return {"scene_type": "conversation", "facts": facts + _ask_facts(world, lord), "focus_npc": lord["id"]}
        return _verdict(world, facts)
    if aid == "lp_virtue":
        v = _virtue(world) * st["virtue"]
        pet["score"] += v * 0.6
        if st["virtue"] >= 1.0 and v > 0.5:
            facts.append(f"{josa(name, '은/는')} 한동안 말이 없다가 천천히 고개를 끄덕였다. 눈가가 조금 붉어진 듯했다. '그대 같은 사람을 기다렸소.'")
        elif st["virtue"] < 0:
            facts.append(f"{josa(name, '이/가')} 껄껄 웃었다. '백성? 백성은 힘센 자를 따르는 법이다. 그런 말은 선비들한테나 해라.'")
        elif key_is(lord, "caocao"):
            facts.append(f"{josa(name, '은/는')} 입꼬리를 비틀어 웃었다. '좋은 말이오. 하지만 난세는 말로 다스리지 못하지.'")
        else:
            facts.append(f"{josa(name, '은/는')} 고개를 끄덕였지만, 그 말만으로는 판단할 수 없다는 얼굴이었다.")
        if st.get("forced"):
            return _start_spar(world, facts + [f"'뜻은 알겠다. 이제 솜씨를 보자.'"])
        pet["stage"] = "ask"
        return {"scene_type": "conversation", "facts": facts + _ask_facts(world, lord), "focus_npc": lord["id"]}
    if aid == "lp_strategy" and not st.get("forced"):
        pet["stage"] = "ask"
        pet["strategist"] = True  # 병법으로 쓰임을 청했다: 뽑히면 막부의 모사로
        return {"scene_type": "conversation", "facts": _ask_facts(world, lord), "focus_npc": lord["id"]}
    if aid == "lp_strategy":
        facts.append(f"{josa(name, '이/가')} 손을 내저었다. '병법은 싸움터에서 보는 것이다. 우선 창부터 들어 봐라.'")
        pet["score"] += 0.1 * (p["attributes"]["지력"] - 50) / 25
    return _start_spar(world, facts)


def key_is(lord, key):
    return lord.get("key") == key


# ------------------------------------------------------------ 3-가) 병법 문답

def _ask_facts(world, lord):
    q = _st(lord).get("q") or DEFAULT["q"]
    return [f"{josa(lord['name'], '이/가')} 물었다. '{q}'"]


def ask_candidates(world):
    return [{"id": f"lp_ans:{k}", "label": f"'{v}'", "hint": "대답"} for k, v in ANSWERS.items()]


def _ask(world, aid):
    p = world.player
    pet = _pet(world)
    lord = world.characters[pet["lord"]]
    st = _st(lord)
    kind = aid.split(":")[1]
    name = lord["name"]
    rng = world.rng
    at = p["attributes"]
    wit = (at["지력"] - 50) / 20 + (at["통솔"] - 50) / 40 + min(1.0, (p.get("exp") or {}).get("학문", 0) / 400) + rng.uniform(-0.5, 0.5)
    pref = st["pref"]
    match = 1.2 if kind == pref else 0.0
    if kind == "덕" and st["virtue"] < 0:
        match = -1.0
    if kind == "과감":
        pet["strategist"] = False  # 몸으로 쓰이겠다는 대답이다
        facts = [f"'{ANSWERS[kind]}'"]
        if st["martial"] >= 1.0:
            facts.append(f"{josa(name, '이/가')} 무릎을 쳤다. '말은 쉽지. 그럼 여기서 보여 보아라.'")
        else:
            facts.append(f"{josa(name, '은/는')} 눈을 가늘게 떴다. '용기는 좋다만, 장수가 앞에만 서서야… 어디 솜씨나 보자.'")
        pet["score"] += match * 0.5
        return _start_spar(world, facts)
    score = wit * st["wit"] * 0.7 + match
    pet["score"] += score
    facts = [f"'{ANSWERS[kind]}'"]
    if score >= 1.2:
        line = {"caocao": f"{josa(name, '이/가')} 손뼉을 치며 크게 웃었다. '옳다! 내 뜻과 같다!' 곁의 모사들도 서로 얼굴을 보며 고개를 끄덕였다.",
                "liubei": f"{josa(name, '이/가')} 두 손을 모았다. '그 말씀, 깊이 새기겠소.'",
                "yuanshao": f"{josa(name, '이/가')} 수염을 쓰다듬으며 흡족해했다. 그러나 곧 모사들 쪽을 돌아보았다."}.get(lord.get("key"),
                f"{josa(name, '이/가')} 눈을 빛내며 몇 가지를 더 물었다. 막힘없이 답하자 고개를 끄덕였다.")
        facts.append(line)
    elif score >= 0.2:
        facts.append(f"{josa(name, '은/는')} 고개를 끄덕였지만 크게 놀라는 기색은 아니었다. '그럴듯하군.'")
    elif _st(lord).get("warm"):
        facts.append(f"{josa(name, '은/는')} 끝까지 귀 기울여 들었지만, 고개를 천천히 저었다. 그가 바라는 대답은 아니었던 모양이다.")
    else:
        facts.append(f"{josa(name, '은/는')} 시큰둥하게 잔을 들었다. 대답이 마음에 들지 않은 눈치였다.")
    if kind == "덕" and lord.get("key") == "caocao":
        facts.append("'유자(儒者) 같은 소리로군.' 그래도 그 눈은 당신을 버리지 않았다.")
    # 문답만으로 모자라면 솜씨도 본다 (무용을 아끼는 군주)
    if st["martial"] >= 1.0 and score < 1.2 and rng.random() < 0.5:
        return _start_spar(world, facts + [f"'말은 들었다. 솜씨도 보자.' {josa(name, '이/가')} 휘하 장수를 불렀다."])
    return _verdict(world, facts)


# ------------------------------------------------------------ 3-나) 겨루기 (일기토를 목숨 걸지 않고)

def _spar_foe(world, lord):
    p = world.player
    st = _st(lord)
    for k in st["spar"]:
        c = _K(world, k)
        if c and c["alive"] and c.get("location") == p["location"] and c["id"] != lord["id"]:
            return c
    pool = [c for c in world.characters.values() if c["alive"] and c.get("army") == _pet(world)["army"]
            and c["id"] not in (p["id"], lord["id"]) and c["gender"] == "male" and world.age_of(c["id"]) >= 18
            and c.get("location") == p["location"]]
    pool.sort(key=lambda c: -c["attributes"]["무력"])
    if pool and pool[0]["attributes"]["무력"] >= 60:
        return pool[0]
    from engine.creation import make_npc
    c = make_npc(world, gender="male", age=world.rng.randrange(24, 38), family_type="군인", role="군관", location=p["location"])
    c["attributes"]["무력"] = clamp(world.rng.randrange(62, 80), 0, 100)
    c["title"] = "얼굴에 칼자국이 있는 군관"
    c["faction"] = lord.get("faction")
    c["army"] = _pet(world)["army"]
    return c


def _start_spar(world, facts):
    pet = _pet(world)
    lord = world.characters[pet["lord"]]
    foe = _spar_foe(world, lord)
    world.rel(world.player_id, foe["id"])["met"] = True
    pet["stage"] = "spar"
    pet["foe"] = foe["id"]
    world.duel = {"foe": foe["id"], "round": 1, "me": 100, "him": 100, "provoked": False, "spar": True}
    world.phase = "duel"
    fn = world.display_name(foe["id"])
    facts = list(facts) + [f"장막 앞 마당에 군사들이 둥글게 둘러섰다. {josa(fn, '이/가')} 날을 감싼 창을 들고 나섰다. "
                           "목숨을 거는 싸움은 아니지만, 지면 이 자리에서 끝이다. 군주가 팔짱을 끼고 지켜보았다."]
    return {"scene_type": "spar", "facts": facts, "focus_npc": foe["id"], "timer": 8}


def spar(world, aid):
    """겨루기 한 합. battle.duel이 spar 표시가 있으면 이리로 넘긴다. 죽거나 죽이지 않는다."""
    from engine import battle
    rng = world.rng
    d = world.duel
    p = world.player
    foe = world.characters[d["foe"]]
    fn = world.display_name(foe["id"])
    facts = []
    if aid == "d_flee":
        facts.append("창을 거두고 한 걸음 물러나 졌다고 고개를 숙였다. 둘러선 군사들 사이에서 웃음이 터졌다.")
        return _spar_end(world, facts, "yield")
    if aid == "d_taunt":
        if "오만" in foe["traits"] or "충동" in foe["traits"] or foe["personality"]["대담"] > 60:
            d["provoked"] = True
            facts.append(f"{josa(fn, '이/가')} 얼굴을 붉히며 이를 갈았다. 겨루기인 것도 잊은 듯 창끝에 살기가 실렸다.")
        else:
            facts.append(f"{josa(fn, '은/는')} 대꾸 없이 창끝만 겨누었다.")
        d["round"] += 1
        return {"scene_type": "spar", "facts": facts, "focus_npc": foe["id"], "timer": 8}
    if aid == "d_gamble":
        from engine import javaquiz
        res = javaquiz.take(world, "d_gamble") or ("success" if rng.random() < battle.gamble_odds(world) else "fail")
        if res == "success":
            facts.append(f"숨을 멈추고 {fn}의 창이 들어오는 한순간을 기다렸다. 몸을 틀며 내지른 창대가 상대의 손목을 쳐 창을 떨어뜨렸다.")
            return _spar_end(world, facts, "clean")
        if res == "partial":
            d["him"] -= 45
            d["me"] -= 20
            facts.append(f"내지른 일격이 {fn}의 옆구리를 세게 쳤다. 그러나 맞받은 창대에 어깨가 저렸다.")
        else:
            d["me"] -= 55
            facts.append(f"모든 것을 건 일격이 허공을 갈랐다. 빈 옆구리를 {fn}의 창대가 후려쳤다.")
    else:
        from engine import arms
        mine = p["attributes"]["무력"] + arms.bonus(world) + (p["attributes"]["지력"] - 50) / 5 * (aid == "d_feint") + rng.randrange(-12, 13) - (100 - d["me"]) / 10
        his = foe["attributes"]["무력"] + rng.randrange(-12, 13) - (100 - d["him"]) / 10 - (8 if d.get("provoked") else 0)
        if aid == "d_defend":
            mine -= 5
            his -= 4
        gap = mine - his
        if aid == "d_disarm":
            if gap > 10:
                facts.append(f"창대로 {fn}의 손목을 내리쳐 창을 떨어뜨리고, 목 앞에 창끝을 멈추었다.")
                return _spar_end(world, facts, "clean")
            gap -= 10
        if gap > 35 and aid in ("d_attack", "d_feint"):
            facts.append(f"단 한 합이었다. 창대가 {fn}의 가슴을 쳐 바닥에 나동그라지게 했다. 둘러선 군사들이 숨을 삼켰다.")
            return _spar_end(world, facts, "clean")
        if gap >= 0:
            d["him"] -= int(15 + gap * 1.2)
            facts.append(rng.choice([f"창대가 맞부딪치며 둔한 소리가 울렸다. 밀어붙인 끝에 {fn}의 어깨를 쳤다.",
                                     f"허리를 비틀어 {fn}의 창을 흘리고, 그 틈에 옆구리를 찔렀다.",
                                     f"몇 합을 주고받은 끝에 {josa(fn, '이/가')} 비틀거렸다. 구경하던 군사들이 웅성거렸다."]))
        else:
            d["me"] -= int(15 - gap * 1.2) if aid != "d_defend" else int(8 - gap * 0.6)
            facts.append(rng.choice([f"{fn}의 창대가 갑옷 위를 세게 쳤다. 숨이 턱 막혔다.",
                                     f"막아 낸 팔이 저릿했다. {fn}의 힘이 생각보다 셌다.",
                                     f"{fn}의 창끝이 투구를 스치고 지나갔다. 귀가 멍멍했다."]))
    if d["him"] <= 0:
        facts.append(f"마침내 {josa(fn, '이/가')} 창을 짚고 무릎을 꿇었다.")
        return _spar_end(world, facts, "win")
    if d["me"] <= 0:
        from engine.battle import _injure
        _injure(world, p, 5, 15, "겨루기에서 든 멍")
        p["health"] = max(p["health"], 20)  # 겨루기에서 죽지는 않는다
        facts.append("다리가 풀려 무릎이 꺾였다. 목 앞에 창끝이 멈추었다.")
        return _spar_end(world, facts, "lose")
    d["round"] += 1
    if d["round"] > 5:
        facts.append("수십 합을 주고받았지만 승부가 나지 않았다. 군주가 손을 들어 겨루기를 멈추게 했다.")
        return _spar_end(world, facts, "draw")
    return {"scene_type": "spar", "facts": facts, "focus_npc": foe["id"], "timer": 8}


def _spar_end(world, facts, result):
    pet = _pet(world)
    p = world.player
    foe = world.characters[world.duel["foe"]]
    lord = world.characters[pet["lord"]]
    st = _st(lord)
    world.duel = None
    world.phase = PHASE
    from engine import bonds
    bonds.add(world, foe["id"], "spar", f"{lord['name']}의 장막 앞에서 그와 창을 맞대고 겨루었다")
    from engine import growth  # 겨루기도 실전에 가깝다 (목숨은 걸지 않으니 배움은 덜하다)
    growth.combat(world, foe_mu=foe["attributes"]["무력"], won=result in ("clean", "win"), weight=0.8)
    strong = foe["attributes"]["무력"] - p["attributes"]["무력"]  # 상대가 얼마나 센 장수였나
    famous = bool(foe.get("historical")) and foe["attributes"]["무력"] >= 80  # 허저·전위·정보·화웅 같은 이름난 장수
    tough = famous or strong >= 10  # 이름난 장수, 또는 눈에 띄게 센 상대
    v = {"clean": 2.8, "win": 2.2, "draw": 1.0 + (1.6 if tough else 0), "lose": 0.0 + (0.8 if famous or strong >= 15 else 0),
         "yield": -0.8}[result]
    if famous and result in ("clean", "win"):
        v += 1.5  # 이름난 장수를 꺾었다 — 군주의 눈이 달라진다
    pet["score"] += v * st["martial"] * 0.95
    pet["spar"] = result
    world.adjust(foe["id"], p["id"], respect=(12 if result in ("clean", "win") else 4 if result == "draw" else -3))
    if result in ("clean", "win") and famous:
        from engine import renown
        renown.add(world, 1, f"{{name}}이라는 사람이 {lord['name']}의 장막 앞에서 {josa(foe['name'], '과/와')} 겨루어 이겼다더라",
                   region=p.get("location"))
    return _verdict(world, facts)


# ------------------------------------------------------------ 4) 결과

RANK_LINE = {
    "big": "군사마", "high": "군후", "mid": "둔장", "low": "병졸",
}


def _verdict(world, facts):
    from engine import military as M
    p = world.player
    pet = _pet(world)
    lord = world.characters[pet["lord"]]
    st = _st(lord)
    a = M.army(world, pet["army"])
    name = lord["name"]
    rng = world.rng
    facts = list(facts)
    if not a or not a["alive"]:
        return {"scene_type": "routine", "facts": _end(world, facts + ["그사이 군영이 어수선해져 결정은 뒤로 미루어졌다."], refused=False)}
    s = pet["score"] + st.get("bonus", 0) + rng.uniform(-0.4, 0.4)
    taint = pet.get("taint", 0)
    if not st.get("suspicious"):
        s -= taint * 0.6  # 조조는 의심하면서도 쓴다. 다른 이들은 꺼린다
    else:
        s -= taint * 0.2
    tier = "big" if s >= 4.0 else "high" if s >= 3.0 else "mid" if s >= 1.6 else "low" if s >= 0.3 else "no"
    fam = _family(world, lord)
    if st.get("low_reject") and fam < 0 and tier in ("big", "high"):
        tier = "mid"  # 원씨 형제는 한미한 집안에 높은 자리를 주지 않는다
        facts.append("모사 하나가 '근본이 한미한 자에게 바로 큰 자리를 주시면 다른 장수들이 불평할 것입니다' 하고 아뢰었다. 군주는 그 말을 따랐다.")
    if st.get("arrogant") and fam < 0 and tier == "low":
        tier = "no"  # 원술: 한미한 자는 병졸로도 들이지 않는다
    if tier == "no" and st.get("warm"):
        tier = "low"  # 유비는 찾아온 사람을 빈손으로 돌려보내지 않는다
    if lord.get("key") in ("dongzhuo", "lvbu") and pet.get("spar") in ("lose", "yield") and tier in ("low",):
        tier = "no"  # 힘이 없으면 쓸모가 없다
    # 줄 수 있는 자리는 군대 크기에 달렸다 (병력은 근거 없이 생기지 않는다)
    while tier in ("big", "high", "mid") and a["troops"] < M.RANK_TROOPS[RANK_LINE[tier]] * 3:
        tier = {"big": "high", "high": "mid", "mid": "low"}[tier]
    if st.get("indecisive") and tier != "no":
        from engine.simulation import pass_days
        facts.append(f"{josa(name, '은/는')} 그 자리에서 정하지 못하고 모사들과 의논하겠다며 물러가게 했다. 며칠 뒤에야 부름이 왔다.")
        world.phase = "world"
        pass_days(world, 3)
        world.phase = PHASE
        if not a["alive"] or a["location"] != p["location"]:
            return {"scene_type": "routine", "facts": _end(world, facts + ["그러나 그사이 군영이 자리를 옮겨, 이야기는 흐지부지되었다."], refused=False)}
    world.flags.pop("petition", None)
    world.phase = "world"
    if tier == "no":
        world.flags.setdefault("lord_try", {})[str(lord["id"])] = world.date
        world.adjust(lord["id"], p["id"], respect=-3)
        line = {"yuanshu": f"{josa(name, '이/가')} 손을 내저었다. '근본도 없는 자를 장수로 쓰라고? 썩 물러가라.'",
                "yuanshao": f"{josa(name, '은/는')} 점잖게 웃으며 노자를 조금 내주었다. 그것이 거절이었다.",
                "dongzhuo": f"{josa(name, '이/가')} 코웃음을 쳤다. '그 솜씨로 장수를 하겠다고? 끌어내라.'",
                "lvbu": f"{josa(name, '이/가')} 하품을 했다. '쓸 만한 놈이 아니군.'"}.get(lord.get("key"),
                f"{josa(name, '은/는')} 고개를 저었다. '지금은 그대를 쓸 자리가 없소. 더 갈고닦아 오시오.'")
        facts.append(line)
        from engine import bonds
        bonds.add(world, lord["id"], "petition_no", "그를 찾아가 장수로 써 달라 청했다가 돌려보내졌다", good=False)
        world.log_event("petition", [p["id"], lord["id"]], [f"{{p:{p['id']}|이/가}} {name}에게 장수로 써 달라 청했으나 거절당했다"],
                        visibility="private", region=p["location"])
        return {"scene_type": "conversation", "facts": facts, "focus_npc": lord["id"]}
    # 이름 없는 사람에게 처음부터 큰 자리를 주지 않는다 (병졸 → 공 하나 → 장군이 되던 것):
    # 이름이 조금 알려졌으면 군후까지, 천하에 이름이 났을 때만 군사마
    fame, _ds = _fame(world)
    cap = "big" if fame >= 2.2 else "high" if fame >= 1.2 else "mid"
    order = ["low", "mid", "high", "big"]
    if order.index(tier) > order.index(cap):
        tier = cap
    if pet.get("strategist"):
        return _verdict_staff(world, facts, lord, a, tier)
    rank = RANK_LINE[tier]
    M.join(world, p["id"], a["id"], appointer=name)
    troops = 0
    if rank != "병졸":
        M.set_rank(world, a["id"], p["id"], rank, appointer=name)
        troops = M.RANK_TROOPS[rank]
        if tier == "big":
            troops = int(max(1000, min(3000, a["troops"] // 5)) // 100 * 100)
            a["officers"][str(p["id"])]["troops"] = troops
    world.adjust(lord["id"], p["id"], respect=5 + 4 * ["low", "mid", "high", "big"].index(tier),
                 affection=3 + 3 * ["low", "mid", "high", "big"].index(tier), trust=2 if tier in ("low", "mid") else 6)
    world.adjust(p["id"], lord["id"], respect=10, affection=5)
    if tier == "big":
        title = "별부사마(別部司馬)" if lord.get("key") in ("sunjian", "sunce", "sunquan", "caocao") else "군사마"
        line = {"caocao": f"{josa(name, '이/가')} 자리에서 일어나 당신의 손을 잡았다. '내 그대 같은 사람을 얻었으니 무엇을 근심하랴!' 그 자리에서 {title}로 삼아 군사 {troops:,}을 맡겼다. 출신을 묻는 이는 아무도 없었다.",
                "liubei": f"{josa(name, '이/가')} 손을 맞잡았다. '그대가 와 주니 천군만마를 얻은 듯하오.' 군사 {troops:,}을 맡겼다. 가진 것이 많지 않은 군영에서 그것은 큰 몫이었다.",
                "sunjian": f"{josa(name, '이/가')} 무릎을 치며 웃었다. '좋다! 오늘부터 너는 내 사람이다!' {title}로 삼아 군사 {troops:,}을 떼어 주었다.",
                "sunce": f"{josa(name, '이/가')} 크게 웃으며 어깨를 쳤다. '이런 사람을 이제야 만나다니!' {title}로 삼아 군사 {troops:,}을 떼어 주었다.",
                "dongzhuo": f"{josa(name, '이/가')} 술잔을 내던지며 웃었다. '쓸 만한 놈이다! 군사를 줘라!' 군사 {troops:,}을 맡겼다."}.get(
            lord.get("key"), f"{josa(name, '이/가')} 크게 기뻐하며 군사마로 삼아 군사 {troops:,}을 맡겼다.")
    elif tier == "high":
        line = f"{josa(name, '이/가')} 고개를 끄덕였다. '군후로 삼겠다. 군사 오백을 맡아 공을 세워 보라.'"
    elif tier == "mid":
        line = f"{josa(name, '은/는')} 잠시 생각하더니 둔장 자리를 주었다. 군사 백을 맡는 자리다. '공을 세우면 더 큰 자리를 주겠다.'"
    else:
        line = ({"liubei": f"{josa(name, '은/는')} 미안한 얼굴로 말했다. '지금은 큰 자리를 줄 형편이 못 되오. 군영에 머물며 함께해 주겠소?' 병졸로 이름이 올랐지만, 그 말씨는 따뜻했다."}
                .get(lord.get("key"), f"{josa(name, '은/는')} 심드렁하게 말했다. '병졸로 두어라. 쓸 만하면 그때 보자.' 장부에 병졸로 이름이 올랐다."))
    facts.append(line)
    facts.append(f"이로써 {a['name']}에 들었다. 이제 마음대로 다른 고을로 떠날 수 없다. 떠나면 탈영이다.")
    if st.get("suspicious") and (taint >= 0.8 or rng.random() < 0.35):
        p.setdefault("watched_by", lord["id"])
        world.adjust(lord["id"], p["id"], trust=-8)
        facts.append("그러나 그날 밤부터 낯선 군관 하나가 늘 멀찍이서 당신을 지켜보았다. 군주는 재주를 아끼되, 사람을 다 믿지는 않았다.")
    world.add_chronicle(f"{josa(name, '을/를')} 찾아가 휘하에 들었다 ({rank}{f', 군사 {troops:,}' if troops else ''}).")
    from engine import bonds
    bonds.add(world, lord["id"], "petition_yes", f"그를 찾아가 청하여 휘하에 {rank}(으)로 들었다")
    world.log_event("petition", [p["id"], lord["id"]], [f"{{p:{p['id']}|이/가}} {name}의 휘하에 {rank}(으)로 들었다"],
                    visibility="public", region=p["location"])
    return {"scene_type": "conversation", "facts": facts, "focus_npc": lord["id"]}


STAFF_LINE = {"big": "참군", "high": "주부", "mid": "주부", "low": "종사"}


def _verdict_staff(world, facts, lord, a, tier):
    """병법 문답으로 들어온 사람: 군사를 맡기지 않고 막부의 문관(모사)으로 쓴다."""
    from engine import military as M
    p = world.player
    name = lord["name"]
    rank = STAFF_LINE[tier]
    M.join(world, p["id"], a["id"], appointer=name)
    M.set_rank(world, a["id"], p["id"], rank, appointer=name)
    world.adjust(lord["id"], p["id"], respect=6 + 4 * ["low", "mid", "high", "big"].index(tier), trust=3)
    world.adjust(p["id"], lord["id"], respect=10, affection=5)
    what = {"종사": "종사(從事)로 막부에 두었다. 문서를 베끼고 군량 장부를 맞추는 자리다",
            "주부": "주부(主簿)로 삼았다. 막부의 문서를 맡고, 회의 자리 끝에 앉을 수 있는 자리다",
            "참군": "참군(參軍)으로 삼았다. 군막 회의에 들어 계책을 올리는 자리다"}[rank]
    line = {"caocao": f"{josa(name, '이/가')} 무릎을 쳤다. '내 곁에 둘 사람이로다.' 그 자리에서 {what}.",
            "liubei": f"{josa(name, '이/가')} 두 손을 모았다. '그대의 식견을 빌리고 싶소.' {what}.",
            "yuanshao": f"{josa(name, '은/는')} 모사들을 둘러보더니 고개를 끄덕였다. {what}. 곁의 모사 몇이 서로 눈짓을 나누었다."}.get(
        lord.get("key"), f"{josa(name, '은/는')} 당신을 {what}.")
    facts.append(line)
    facts.append(f"창을 들 일은 없다. 대신 이제 {a['name']}의 막부에 몸을 두었다. 마음대로 떠나면 배신이다.")
    world.add_chronicle(f"{name}의 막부에 {rank}(으)로 들었다.")
    from engine import bonds
    bonds.add(world, lord["id"], "petition_yes", f"그를 찾아가 병법을 아뢰고 막부에 {rank}(으)로 들었다")
    world.log_event("petition", [p["id"], lord["id"]], [f"{{p:{p['id']}|이/가}} {name}의 막부에 {rank}(으)로 들었다"],
                    visibility="public", region=p["location"])
    return {"scene_type": "conversation", "facts": facts, "focus_npc": lord["id"]}


# ------------------------------------------------------------ 잇기

def phase_candidates(world):
    pet = _pet(world)
    if not pet:
        world.phase = "world"
        return []
    return {"gate": gate_candidates, "meet": meet_candidates, "ask": ask_candidates}.get(pet["stage"], meet_candidates)(world)


def resolve(world, aid):
    pet = _pet(world)
    if not pet:
        world.phase = "world"
        return {"scene_type": "routine", "facts": ["이야기는 이미 끝나 있었다."]}
    lord = world.characters.get(pet["lord"])
    if not lord or not lord["alive"]:
        return {"scene_type": "routine", "facts": _end(world, ["군주를 뵐 수 없게 되었다."], refused=False)}
    stage = pet["stage"]
    if stage == "gate":
        return _gate(world, aid)
    if stage == "ask" and aid.startswith("lp_ans:"):
        return _ask(world, aid)
    return _meet(world, aid)
