"""5단계-B: 인생 — 혼인, 자녀, 상속(NPC끼리), 장례, 질병, 의원, 상처와 후유증.

원칙
- 주인공이 죽으면 게임은 끝난다. 자식으로 이어 하지 않는다. 남긴 재산이 어찌 되었는지는 끝에 이야기로만 보여준다.
- 미성년자(만 16세 미만)는 혼인·구애·임신의 대상이 될 수 없다. 이 파일의 adult()가 모든 길목을 막는다.
- 병의 깊이, 의원의 솜씨, 소작인의 속셈 같은 숨은 값은 숫자로 보여주지 않는다. 겉모습과 말로만 드러난다.

세계 쪽 상태(world.life)
- queue:      때를 기다리는 찾아옴 (혼례, 출산 알림, 부고 등)
- wedding:    정해진 혼례
- epidemics:  {고을: 끝나는 날}
- healers:    {고을: 그 고을 의원 id}
- mourned:    이미 장례를 챙긴 식구 id
"""

import math

from data import appearance as A
from data.life_data import (DISEASES, WOUND_PARTS, DEEP_WORDS, LIGHT_WORDS, SEQUELAE, CHILD_NAMES_M, CHILD_NAMES_F,
                            CHILD_NICK, BRIDE_PRICE, MATCH_FAMILY, FAMILY_RANK, HUATUO_ROUTE)
from data.regions import REGIONS, travel_days
from engine import calendar
from engine.world import clamp, josa

VISIT_TYPES = ("match", "wedding", "birth", "funeral", "obituary", "doctor")
ADULT_AGE = 16  # 만 나이. 이보다 어리면 혼인·구애·임신 계통에서 완전히 빠진다
SOUTH = {"namhae", "changoh", "ullim", "happo", "gyoji", "gujin", "ilnam", "jangga", "wolsu", "ikjugun", "yeongchang",
         "gyeyang", "yeongneung", "mureung", "jangsa", "yejang", "hoegye"}
MALARIA = SOUTH | {"gangha", "namgun", "danyang", "yeogang", "gugang", "pagun", "geonwi"}


# ------------------------------------------------------------ 준비

def ensure(world):
    L = getattr(world, "life", None)
    if not isinstance(L, dict):
        L = {}
        world.life = L
    L.setdefault("queue", [])
    L.setdefault("wedding", None)
    L.setdefault("epidemics", {})
    L.setdefault("healers", {})
    L.setdefault("mourned", [])
    L.setdefault("matched_on", -10 ** 6)
    if world.player_id in world.characters:
        p = world.player
        p.setdefault("spouse", None)
        p.setdefault("children", [])
        p.setdefault("wounds", [])
        p.setdefault("sequelae", [])
        p.setdefault("illness", None)
        p.setdefault("pregnant", None)
        p.setdefault("mourning", None)
        p.setdefault("arrived_at", world.date)
        if not L.get("zhangji_added"):
            _add_zhangji(world)
            L["zhangji_added"] = True
    return L


def adult(world, ch):
    """만 16세 이상인가. 혼인·구애·임신 계통은 모두 이것을 거친다."""
    return bool(ch) and ch.get("birth") is not None and world.age_of(ch["id"]) >= ADULT_AGE


def can_wed(world, a, b):
    if not (a and b and a["alive"] and b["alive"]):
        return False
    if not (adult(world, a) and adult(world, b)):
        return False
    if a["gender"] == b["gender"] or a.get("spouse") or b.get("spouse"):
        return False
    if a["name"][:1] == b["name"][:1]:
        return False  # 동성(同姓)끼리는 혼인하지 않는 풍속
    if "가족" in world.rel(a["id"], b["id"])["types"] or b.get("betrothed") not in (None, a["id"]):
        return False
    if a.get("confined") or b.get("confined"):
        return False
    if world.rel(b["id"], a["id"])["resentment"] >= 40 or world.rel(a["id"], b["id"])["resentment"] >= 40:
        return False  # 깊은 원한이 있는 사이에는 혼인이 없다 (피해자와 가해자 포함)
    return True


def _here(world):
    p = world.player
    return p.get("location") and not world.flags.get("player_traveling")


def _kin(world):
    """플레이어의 식구 (부모, 형제, 배우자, 자식)."""
    p = world.player
    out = []
    for c in world.characters.values():
        if c["id"] == p["id"]:
            continue
        if c.get("family", {}).get("of_player") or c["id"] == p.get("spouse") or c["id"] in p.get("children", []):
            out.append(c)
    return out


def _title(world, c):
    return c.get("family", {}).get("of_player") or world.display_name(c["id"])


def _add_zhangji(world):
    """장기(張機, 자 중경). 남양 열양 사람. 훗날 상한잡병론을 지었다고 전한다(정사 열전은 없음).
    태어난 해는 150년 무렵으로 추정. 외모 기록은 없어 게임이 정해 고정한다."""
    if any(c.get("key") == "zhangji" for c in world.characters.values()):
        return
    from engine.creation import make_npc
    ch = make_npc(world, gender="male", age=34, family_type="명문", role="의원", location="namyang", importance=1)
    ch["birth"] = calendar.to_ord(150, 6, 1)
    ch.update({"name": "장기", "courtesy": "중경", "historical": True, "source": "전승(상한잡병론 서문)", "key": "zhangji",
               "title": "의원", "occupation": "남양의 의원", "status": "선비", "home": "namyang", "origin": "namyang",
               "speech": "말씨가 조용하고 조리 있다. 병을 말할 때는 증상을 하나하나 짚는다.",
               "bio": "남양 열양 사람. 같은 고을의 장백조에게 의술을 배웠다. 상한(傷寒)을 깊이 궁구한다.",
               "goals": ["상한으로 죽어 가는 사람들을 살린다"], "traits": ["근면", "인정 많음"], "healer": 92})
    ch["personality"].update({"도덕": 80, "야망": 25, "사교": 50, "대담": 45})
    ch["attributes"].update({"지력": 88, "정치": 50, "무력": 15})


# ------------------------------------------------------------ 하루치

def daily(world, day):
    L = ensure(world)
    if not world.player_id or world.phase in ("childhood", "none"):
        return
    p = world.player
    if not L.get("init_mourned"):
        # 184년에 들어서기 전(어린 시절)에 이미 돌아가신 식구는 그때 장례를 치렀다
        L["init_mourned"] = True
        L["mourned"] += [c["id"] for c in _kin(world) if not c["alive"] and c["id"] not in L["mourned"]]
    y, m, d = calendar.from_ord(day)
    if p["alive"]:
        _wounds_tick(world)
        for ch in [p] + [c for c in _kin(world) if c["alive"] and not c.get("historical")]:
            if ch.get("illness"):
                _illness_tick(world, ch)
            elif ch["alive"]:
                _maybe_catch(world, ch)
        _pregnancy_tick(world)
        from engine import life_b
        life_b.daily(world)
        _kin_deaths(world)
    if d == 1:
        _monthly(world, y, m)
    if (y, m, d) == (185, 1, 1):
        _great_plague_185(world)
    _wedding_tick(world)
    _flush_queue(world)


def _monthly(world, y, m):
    L = ensure(world)
    rng = world.rng
    p = world.player
    _epidemics_monthly(world)
    _huatuo_wander(world)
    if not p["alive"]:
        return
    _child_mortality(world)
    _grow_up(world)
    _spouse_mood(world)
    from engine import life_b
    life_b.monthly(world)
    _conception(world)
    # 매파가 찾아온다
    if (not p.get("spouse") and adult(world, p) and world.age_of(p["id"]) >= 17 and not L.get("wedding")
            and not p.get("mourning_until", -1) >= world.date and world.date - L["matched_on"] > 150
            and p.get("location") in (p.get("home"), *p.get("land", {}).keys()) and not _unsettled(world)):
        chance = 0.08 + (0.08 if any(c.get("family", {}).get("of_player") in ("아버지", "어머니") and c["alive"] for c in _kin(world)) else 0)
        chance += 0.04 if p["wealth"] > 5000 else 0
        if rng.random() < chance:
            v = _make_match(world)
            if v:
                L["queue"].append(v)


def _flush_queue(world):
    L = ensure(world)
    if not L["queue"] or world.visit or world.phase != "world" or world.talking_to or world.encounter:
        return
    if world.flags.get("player_traveling"):
        return
    p = world.player
    from engine import military as M
    for item in list(L["queue"]):
        if item.get("expire") and world.date > item["expire"]:
            L["queue"].remove(item)
            _expired(world, item)
            continue
        if world.date < item.get("not_before", 0):
            continue
        if item.get("where") and p.get("location") != item["where"]:
            continue
        if item["type"] in ("match", "wedding") and M.army_of(world, p["id"]):
            continue
        L["queue"].remove(item)
        if item["npc"] not in world.characters:
            continue
        item.setdefault("asked", False)
        item["day"] = world.date
        world.visit = item
        return


def _expired(world, item):
    if item["type"] in ("funeral", "obituary") and item.get("share"):
        world.player["wealth"] += item["share"]
        dead = world.characters.get(item.get("dead"))
        ledger_note(world, f"{dead['name'] if dead else '돌아가신 식구'}의 유산 가운데 {item['share']:,}전이 내 몫으로 왔다")
    if item["type"] == "wedding":
        L = ensure(world)
        sp = world.characters.get(item["spouse"])
        L["wedding"] = None
        if sp:
            sp["betrothed"] = None
            world.adjust(sp["id"], world.player_id, affection=-30, resentment=25)
            ledger_note(world, f"정해 둔 혼례 날에 끝내 나타나지 않아 {sp['name']}의 집안과 혼약이 깨졌다")
            world.add_chronicle(f"혼례 날을 지키지 못해 {josa(sp['name'], '와/과')}의 혼약이 깨졌다.")
            world.log_event("betrothal_broken", [world.player_id, sp["id"]], ["플레이어가 혼례에 나타나지 않아 혼약이 깨짐"])


def ledger_note(world, text):
    from engine import economy
    economy.ledger(world, text)


# ------------------------------------------------------------ 상처와 후유증

def _wound_info(name):
    part = next((pt for pt, words in WOUND_PARTS if any(w in name for w in words)), "몸")
    if any(w in name for w in DEEP_WORDS):
        sev = "깊음"
    elif any(w in name for w in LIGHT_WORDS):
        sev = "가벼움"
    else:
        sev = "가벼움"
    return part, sev


def _wounds_tick(world):
    p = world.player
    rng = world.rng
    reg = p.setdefault("wounds", [])
    known = [w_["name"] for w_ in reg if not w_.get("healed")]
    # 새로 생긴 상처(전투·싸움 코드가 이름만 남긴 것)를 장부에 올린다
    for name in p["injuries"]:
        if known.count(name) < p["injuries"].count(name):
            part, sev = _wound_info(name)
            reg.append({"name": name, "part": part, "sev": sev, "date": world.date, "treated": 0.0, "infected": False,
                        "heal": rng.randrange(8, 18) if sev == "가벼움" else rng.randrange(40, 80)})
            known.append(name)
    for w_ in reg:
        if w_.get("healed"):
            continue
        age = world.date - w_["date"]
        if w_["sev"] == "깊음" and not w_["infected"] and age <= 12:
            if rng.random() < 0.02 * (1 - w_["treated"]) * (1.4 - p["health"] / 100):
                w_["infected"] = True
                if not p.get("illness"):
                    _fall_ill(world, p, "창독", rng.randrange(20, 35), cause=w_["name"])
        speed = 1.0 + w_["treated"] + (0.4 if p.get("ogumhui") else 0)
        if p.get("illness") or p.get("hunger", 0) >= 3:
            speed *= 0.4
        if age * speed >= w_["heal"]:
            _heal_wound(world, p, w_)
    del reg[:-40]


def _heal_wound(world, p, w_):
    rng = world.rng
    w_["healed"] = True
    if w_["name"] in p["injuries"]:
        p["injuries"].remove(w_["name"])
    A.change_current(p["appearance"], "injuries", list(p["injuries"]), f"{w_['name']} 아묾", world.date_text(False))
    if w_["sev"] != "깊음":
        return
    chance = 0.45 * (1 - w_["treated"]) + (0.25 if w_["infected"] else 0) + 0.05
    if rng.random() >= chance:
        world.witnessed.append({"text": f"{josa(w_['name'], '이/가')} 말끔히 아물었다. 희미한 흉터만 남았다."})
        return
    options = SEQUELAE.get(w_["part"], SEQUELAE["몸"])
    text, mods = options[0] if w_["part"] != "얼굴" or rng.random() < 0.85 else options[-1]
    if w_["part"] in ("다리", "팔") and rng.random() < 0.5:
        text, mods = options[1]
    if text in p.setdefault("sequelae", []):
        return
    p["sequelae"].append(text)
    for k, v in mods.items():
        p["attributes"][k] = clamp(p["attributes"][k] + v, 1, 130)
    if w_["part"] == "얼굴":
        marks = p["appearance"].setdefault("marks", [])
        marks.append("한쪽 눈을 가린 안대" if "눈" in text else "얼굴을 가로지르는 칼자국")
    world.witnessed.append({"text": f"{josa(w_['name'], '은/는')} 아물었지만 후유증이 남았다. {text}.", "plain": True})
    world.add_chronicle(f"{w_['name']}의 후유증으로 {text}.")
    world.log_event("sequela", [p["id"]], [f"후유증: {text}"], visibility="private")


# ------------------------------------------------------------ 병

def _maybe_catch(world, ch):
    rng = world.rng
    L = ensure(world)
    rid = ch.get("location")
    if rid not in REGIONS:
        return
    _, m, _ = calendar.from_ord(world.date)
    season = calendar.season(world.date)
    age = world.age_of(ch["id"])
    weak = (1.5 - ch["health"] / 100) * (1.5 if age < 5 or age >= 60 else 1.0) * (0.6 if ch.get("ogumhui") else 1.0)
    odds = []
    odds.append(("상한", 0.00025 * (2.0 if season in ("겨울", "봄") else 0.6)))
    if L["epidemics"].get(rid, -1) >= world.date:
        odds.append(("역병", 0.0015))
        odds.append(("상한", 0.001))
    if season == "여름":
        odds.append(("이질", 0.0003 + (0.002 if ch.get("hunger", 0) >= 3 else 0)))
        if rid in MALARIA:
            odds.append(("학질", 0.0015 if rid in SOUTH else 0.0006))
    from engine import economy
    if economy.famine_at(world, rid):
        odds.append(("이질", 0.0008))
    if rid in SOUTH and REGIONS.get(ch.get("home"), {}).get("province") not in ("교주",) and world.date - ch.get("arrived_at", 0) < 120 \
            and ch["id"] == world.player_id:
        odds.append(("장기", 0.0025))
    if age >= 50:
        odds.append(("중풍", 0.00012 * (1 + (age - 50) / 10)))
    odds.append(("폐로", 0.00003))
    # 한집 식구가 옮는 병을 앓고 있으면
    for c in [world.player] + _kin(world):
        if c["id"] != ch["id"] and c["alive"] and c.get("illness") and c.get("location") == rid:
            cont = DISEASES[c["illness"]["kind"]]["contagion"]
            if cont:
                odds.append((c["illness"]["kind"], cont))
    for kind, o in odds:
        if rng.random() < o * weak:
            _fall_ill(world, ch, kind, rng.randrange(12, 30))
            return


def _fall_ill(world, ch, kind, sev, cause=""):
    """sev는 처음 얼마나 심하게 시작하는지 (겉모습 글에만 쓰인다). 생사는 _illness_tick의 위험도가 정한다."""
    lo, hi = DISEASES[kind]["days"]
    ch["illness"] = {"kind": kind, "sev": sev, "start_sev": sev, "since": world.date, "length": world.rng.randrange(lo, hi + 1),
                     "treat": 0.0, "treat_until": -1, "cause": cause, "known": False}
    A.change_current(ch["appearance"], "expression", "병색이 짙은 얼굴", DISEASES[kind]["name"], world.date_text(False))
    if ch["id"] == world.player_id:
        world.witnessed.append({"text": f"몸이 이상해졌다. {DISEASES[kind]['texts'][0]}.", "plain": True})
        world.log_event("illness", [ch["id"]], [f"플레이어가 {DISEASES[kind]['name']}에 걸림" + (f" ({cause})" if cause else "")],
                        visibility="private")
    else:
        if ch.get("location") == world.player.get("location") and _here(world):
            # 증상 글은 앓는 사람 제 느낌이라('머리가 깨질 듯 아프다') 남이 앓을 때는 '…다며 끙끙 앓았다'로
            sym = DISEASES[kind]["texts"][0]
            sym = sym + "며 끙끙 앓았다" if kind not in ("중풍",) else sym
            world.witnessed.append({"text": f"{josa(_title(world, ch), '이/가')} 앓아누웠다. {sym}."})
        else:
            ch["sick_unseen"] = True
        world.log_event("illness", [ch["id"]], [f"{{p:{ch['id']}|이/가}} {DISEASES[kind]['name']}에 걸림"], visibility="private")


def _illness_tick(world, ch):
    """병마다 정한 치사율을 앓는 날수로 나눈 위험을 날마다 굴린다.
    아이·노인·굶주림·쇠약은 위험을 키우고, 치료(의원의 솜씨 × 병에 맞는 정도)는 줄인다. 돌팔이는 키운다."""
    rng = world.rng
    ill = ch["illness"]
    dz = DISEASES[ill["kind"]]
    ill.setdefault("length", sum(dz["days"]) // 2)
    ill.setdefault("start_sev", 25)
    t = world.date - ill["since"]
    L = ill["length"]
    age = world.age_of(ch["id"])
    risk = dz["base"]
    if age < 5:
        risk *= 2.2 if ill["kind"] in ("이질", "역병", "상한") else 1.6
    elif age >= 60:
        risk *= 1.8
    if ch.get("hunger", 0) >= 3 or ch.get("poor_days", 0) > 20:
        risk *= 1.7
    if ch["health"] < 50:
        risk *= 1.4
    if ch.get("ogumhui"):
        risk *= 0.7
    treating = world.date <= ill.get("treat_until", -1)
    if treating:
        q = ill["treat"]
        risk *= (1 - 0.75 * q) if q >= 0 else 1.4
    if ill.get("rested") == world.date:
        risk *= 0.85
    risk = clamp(risk, 0.0, 0.97)
    daily = 1 - (1 - risk) ** (1.0 / max(L, 1))
    # 겉으로 보이는 깊이: 중간쯤 가장 심하다
    curve = math.sin(math.pi * min(t / L, 1.0))
    ill["sev"] = clamp(ill["start_sev"] * (1 - t / L) + 70 * curve * (0.6 + risk), 0, 99)
    ch["health"] = clamp(ch["health"] - ill["sev"] / 60, 5, 100)
    if t >= 3 and rng.random() < daily * L / max(L - 3, 1):  # 앓기 시작한 지 사흘 안에는 죽지 않는다 (의원을 찾을 틈, 병이 깊어지는 흐름)
        _illness_death(world, ch)
        return
    if treating and ill["treat"] > 0.5:
        ill["length"] = max(t + 1, L - 1)  # 잘 맞는 치료는 앓는 날도 줄인다
    if t >= ill["length"]:
        ill["sev"] = 0
        kind = ill["kind"]
        ch["illness"] = None
        A.change_current(ch["appearance"], "expression", "핼쑥하지만 생기가 돌아온 얼굴", "병이 나음", world.date_text(False))
        if kind == "중풍" and rng.random() < 0.6:
            text = "한쪽 손이 예전처럼 말을 듣지 않는다"
            ch.setdefault("sequelae", []).append(text)
            ch["attributes"]["무력"] = clamp(ch["attributes"]["무력"] - 8, 1, 130)
        if ch["id"] == world.player_id:
            world.witnessed.append({"text": f"{josa(dz['name'].split('(')[0], '을/를')} 털고 일어났다. 아직 다리가 후들거리지만 고비는 넘겼다.",
                                    "plain": True})
            world.add_chronicle(f"{josa(dz['name'], '을/를')} 앓다가 살아났다.")
        elif ch.get("location") == world.player.get("location"):
            world.witnessed.append({"text": f"{josa(_title(world, ch), '이/가')} 병을 털고 일어났다."})
        if kind == "학질" and rng.random() < 0.4:
            ch["malaria_relapse"] = world.date + rng.randrange(60, 300)
    if ch.get("malaria_relapse") and world.date == ch["malaria_relapse"] and not ch.get("illness"):
        _fall_ill(world, ch, "학질", 15, cause="재발")


def _illness_death(world, ch):
    kind = DISEASES[ch["illness"]["kind"]]["name"].split("(")[0]
    if ch["id"] == world.player_id:
        # 갑자기 죽지 않는다: 병이 깊어져 자리에 눕고, 그 끝에 숨을 거둔다
        ill = ch["illness"]
        days = max(1, world.date - ill.get("since", world.date))
        worst = DISEASES[ill["kind"]]["texts"][2]
        if days <= 3:
            lead = f"병은 무섭도록 빨리 번졌다. 하루 만에 {worst}. 자리에 누운 지 {calendar.nth_day(max(2, days))}, "
        else:
            lead = f"병은 날이 갈수록 깊어졌다. {worst}. 끝내 자리에서 일어나지 못한 채 앓은 지 {calendar.nth_day(days)} 되던 날, "
        player_dies(world, f"{josa(kind, '을/를')} 이기지 못하고 숨을 거두었다", lead=lead)
        return
    from engine.simulation import _die
    where = ch.get("location")
    _die(world, ch, f"{josa(kind, '으로/로')} 세상을 떠남",
         text=f"{{p:{ch['id']}|이/가}} {josa(kind, '을/를')} 앓다가 끝내 세상을 떠났다.", region=where)


def illness_text(ch):
    ill = ch.get("illness")
    if not ill:
        return ""
    t = DISEASES[ill["kind"]]["texts"]
    s = ill["sev"]
    return t[0] if s < 35 else t[1] if s < 70 else t[2]


def player_dies(world, cause, lead=""):
    p = world.player
    if not p["alive"]:
        return
    p["alive"] = False
    p["death_cause"] = cause
    world.phase = "dead"
    world.visit = None
    world.log_event("death", [p["id"]], [f"{p['name']} 사망: {cause}"], cause=cause)
    world.add_chronicle(f"{cause}. 그것이 마지막이었다.")
    # 주어 없이 쓴다 ('그는'이 여성 주인공에게도 붙던 것). 앞 글(lead)이 '…이튿날, '처럼 쉼표로 이어진다
    world.witnessed.append({"text": lead + cause + ".", "plain": True})


# ------------------------------------------------------------ 역병

def _great_plague_185(world):
    """후한서 영제기: 중평 2년(185) 정월, 크게 역병이 돌았다."""
    L = ensure(world)
    rids = ["hanam", "hanae", "yeongcheon", "yeonam", "namyang", "jinryu", "georok", "wigun", "paeguk", "jinguk",
            "donggun", "yangguk", "hagan", "anpyeong"]
    for r in rids:
        L["epidemics"][r] = calendar.to_ord(185, 4, 30)
    text = "정월 들어 하남과 예주, 기주 일대에 큰 역병이 돌았다. 집집마다 곡소리가 끊이지 않고, 관에서도 손을 놓았다."
    world.news.append({"id": "plague_185", "date": world.date, "origin": "hanam", "source": "정사",
                       "text": text, "distorted": "황건의 원귀가 역병을 몰고 왔다고, 장각이 죽으며 저주를 걸었다고들 한다."})
    world.log_event("history", [], [text], cause="역사 사건(정사): 중평 2년 정월 대역(大疫)", region="hanam", source="정사")
    if world.player.get("location") in rids and _here(world):
        world.witnessed.append({"text": "고을에 역병이 돌기 시작했다. 상여 나가는 소리가 하루에도 몇 번씩 들린다."})


def _epidemics_monthly(world):
    L = ensure(world)
    rng = world.rng
    from engine import economy
    from engine.simulation import _die, world_event
    for rid, until in list(L["epidemics"].items()):
        if until < world.date:
            del L["epidemics"][rid]
            continue
        for ch in list(world.characters.values()):
            if (ch["id"] == world.player_id or not ch["alive"] or ch.get("location") != rid or ch.get("historical")
                    or ch.get("illness")):
                continue
            age = world.age_of(ch["id"])
            risk = 0.012 * (2 if age < 5 or age >= 60 else 1) * (1.6 if ch.get("poor_days", 0) > 10 else 1)
            if rng.random() < risk:
                _die(world, ch, "역병으로 죽음", text=f"{{p:{ch['id']}|이/가}} 역병에 걸려 며칠 만에 세상을 떠났다.")
        if rng.random() < 0.15:
            nb = rng.choice(list(REGIONS[rid]["neighbors"]))
            if L["epidemics"].get(nb, -1) < world.date:
                L["epidemics"][nb] = world.date + rng.randrange(45, 100)
                world_event(world, "epidemic", [], f"{REGIONS[nb]['name']}에도 역병이 번졌다.", nb)
    # 기근 끝이나 오랜 공성 뒤에 역병이 일어나기도 한다
    for rid in list(economy.ensure(world)["famine"].keys()):
        if economy.famine_at(world, rid) and rid not in L["epidemics"] and rng.random() < 0.04:
            L["epidemics"][rid] = world.date + rng.randrange(60, 120)
            world_event(world, "epidemic", [], f"굶주림 끝에 {REGIONS[rid]['name']}에 역병이 돌기 시작했다.", rid)
    for sg in world.sieges:
        if not sg.get("over") and sg.get("disease", 0) > 30 and sg["region"] not in L["epidemics"]:
            L["epidemics"][sg["region"]] = world.date + 60


def epidemic_at(world, rid):
    return ensure(world)["epidemics"].get(rid, -1) >= world.date


# ------------------------------------------------------------ 의원

def _huatuo_wander(world):
    ht = next((c for c in world.characters.values() if c.get("key") == "huatuo"), None)
    if not ht or not ht["alive"] or ht.get("traveling") or ht.get("army"):
        return
    ht.setdefault("healer", 98)
    rng = world.rng
    if ht.get("location") in HUATUO_ROUTE and rng.random() < 0.3:
        here = ht["location"]
        nxt = [r for r in REGIONS[here]["neighbors"] if r in HUATUO_ROUTE] or HUATUO_ROUTE
        dest = rng.choice(nxt)
        d = travel_days(here, dest) or 4
        ht["traveling"] = {"dest": dest, "arrive": world.date + d, "from": here}
        ht["location"] = None


def healer_of(world, rid):
    """그 고을에서 찾을 수 있는 가장 나은 의원. 없으면 동네 의원을 만든다 (솜씨는 숨겨진 값)."""
    L = ensure(world)
    best = None
    for c in world.characters.values():
        if c["alive"] and c.get("location") == rid and c.get("healer") and c.get("accessible", True):
            if best is None or c["healer"] > best["healer"]:
                best = c
    if best:
        return best
    hid = L["healers"].get(rid)
    if hid in world.characters and world.characters[hid]["alive"]:
        return world.characters[hid]
    from engine.creation import make_npc
    rng = world.rng
    c = make_npc(world, gender="male", age=rng.randrange(35, 66), family_type="명문", role="의원", location=rid, importance=2)
    quack = rng.random() < 0.18
    c["healer"] = rng.randrange(8, 25) if quack else rng.randrange(30, 66)
    c["title"] = "의원"
    c["occupation"] = "고을 의원"
    L["healers"][rid] = c["id"]
    if quack:
        world.log_event("quack", [c["id"]], [f"{{p:{c['id']}|은/는}} 의술이 형편없는 돌팔이다"], visibility="secret", region=rid)
    return c


def _needs_care(world, c):
    """아직 제대로 치료받지 않은 병이나 깊은 상처가 있는가 (약을 먹는 동안은 또 부를 까닭이 없다)."""
    ill = c.get("illness")
    if ill and not (world.date <= ill.get("treat_until", -1) and ill.get("treat", 0) > 0.1):
        return True
    if c["id"] == world.player_id:
        return any(not w_.get("healed") and w_["sev"] == "깊음" and w_["treated"] <= 0.1 for w_ in c.get("wounds", []))
    return False


def _sick_ones(world, all_sick=False):
    """지금 이 고을에서 의원에게 보일 만한 사람 (나, 함께 있는 식구)."""
    p = world.player
    out = []
    test = (lambda c: bool(c.get("illness")) or any(not w_.get("healed") and w_["sev"] == "깊음" for w_ in c.get("wounds", []))) \
        if all_sick else (lambda c: _needs_care(world, c))
    if test(p):
        out.append(p)
    for c in _kin(world):
        if c["alive"] and c.get("location") == p.get("location") and c.get("illness") and test(c):
            out.append(c)
    return out


# ------------------------------------------------------------ 혼담

def _unsettled(world):
    """천하를 흔드는 소식이 막 닿은 난리통(스무 날 안)에는 매파도 혼담을 꺼내지 않는다."""
    from engine import breaking
    return any(h.get("date", -10 ** 6) >= world.date - 20 and h["id"] in breaking.MAJOR for h in world.heard_news)


def rough_price(n):
    """매파·중매에서 오가는 값은 어림수다 (14,690전이 아니라 1만 5천 전쯤)."""
    step = 1000 if n >= 5000 else 500 if n >= 1000 else 50
    return max(step, int(round(n / step)) * step)


def _matchmaker(world, rid):
    for c in world.characters.values():
        if c["alive"] and c.get("location") == rid and c.get("role") == "매파":
            return c
    from engine.creation import make_npc
    c = make_npc(world, gender="female", age=world.rng.randrange(45, 62), family_type="농민", role="매파", location=rid, importance=2)
    c["title"] = "매파 할멈"
    c["occupation"] = "혼사를 주선하는 매파"
    c["personality"]["사교"] = 85
    return c


def _make_match(world, exclude=None):
    """혼처 한 사람을 찾는다. 이 고을의 혼기 찬 사람 가운데서, 없으면 이웃 고을 집안의 자식으로."""
    p = world.player
    if not adult(world, p):
        return None  # 미성년 주인공에게는 혼담 자체가 오지 않는다
    rng = world.rng
    rid = p["location"]
    want = "female" if p["gender"] == "male" else "male"
    fams = MATCH_FAMILY.get(p.get("family_type"), ["농민"])
    pool = [c for c in world.characters.values()
            if c["alive"] and c.get("location") == rid and c["gender"] == want and not c.get("historical")
            and c.get("role") not in ("매파", "현리", "태수", "의원") and c["id"] != exclude and can_wed(world, p, c)
            and 16 <= world.age_of(c["id"]) <= (24 if want == "female" else 32) and not c.get("army")
            and not _wronged_by_player(world, c)]  # 내가 해친 사람·나를 피하는 사람을 혼처로 들고 오지 않는다
    # 집안이 맞아야 한다. 아주 가끔 한 단계 위·아래 집안까지 (군호 집안에 호족 딸이 오지는 않는다)
    rank = FAMILY_RANK.get(p.get("family_type"), 1)
    pool = [c for c in pool if c.get("family_type") in fams
            or (abs(FAMILY_RANK.get(c.get("family_type"), 1) - rank) <= 1 and rng.random() < 0.3)]
    if pool:
        cand = rng.choice(pool)
    else:
        from engine.creation import make_npc
        ft = rng.choice(fams)
        age = rng.randrange(16, 21) if want == "female" else rng.randrange(18, 28)
        cand = make_npc(world, gender=want, age=age, family_type=ft, role="이웃", location=rid, importance=2)
        cand["title"] = f"{'어느 ' + ft + ' 집안의 딸' if want == 'female' else '어느 ' + ft + ' 집안의 아들'}"
        cand["occupation"] = f"{ft} 집안의 {'딸' if want == 'female' else '아들'}"
        cand["birth"] = world.date - (age * 360 + rng.randrange(0, 300))
    if not adult(world, cand):
        return None  # 엔진에서 막는다
    mm = _matchmaker(world, rid)
    price = rough_price(BRIDE_PRICE.get(cand.get("family_type"), 1500) * rng.uniform(0.8, 1.25))
    ensure(world)["matched_on"] = world.date
    # 매파가 찾아온 까닭 (아무 까닭 없이 들이닥치지 않는다)
    parent = next((c for c in _kin(world) if c.get("family", {}).get("of_player") in ("아버지", "어머니") and c["alive"]), None)
    if parent and rng.random() < 0.7:
        why = f"{_title(world, parent)}께서 혼처를 알아봐 달라고 진작부터 일러 두셨다"
    elif world.rel(p["id"], cand["id"]).get("knows_name") and rng.random() < 0.6:
        why = "그 집에서 먼저 당신을 눈여겨보고 넌지시 말을 넣어 왔다"
    else:
        why = "이웃 아낙의 입을 거쳐 당신이 아직 장가를 들지 않았다는 말을 들었다" if p["gender"] == "male" else \
              "이웃 아낙의 입을 거쳐 당신이 아직 시집을 가지 않았다는 말을 들었다"
    return {"type": "match", "npc": mm["id"], "cand": cand["id"], "price": price, "where": rid, "asked": False,
            "not_before": world.date, "why": why}


def _wronged_by_player(world, c):
    """주인공에게 몹쓸 일을 당했거나 깊은 원한을 품은 사람 (그 집안이 혼담을 받을 리 없다)."""
    from engine import aftermath, crime
    if aftermath.avoids_player(world, c):
        return True
    if world.rel(c["id"], world.player_id)["resentment"] >= 20:
        return True
    return any(cs["perp"] == world.player_id and cs["victim"] == c["id"] for cs in crime.ensure(world)["cases"])


def _cand_words(world, c):
    """혼처에 대해 매파가 늘어놓는 말 (좋은 쪽으로 부풀린다)."""
    app = c.get("appearance", {})
    bits = []
    imp = app.get("impression")
    imp = imp[0] if isinstance(imp, list) and imp else imp if isinstance(imp, str) else ""
    # 매파는 '신비로운 인상'처럼 책에 적힌 말을 쓰지 않는다: 동네 할멈이 하는 말로 바꾼다
    MATCH_WORDS = {"신비": "눈매가 그윽해 자꾸 보게 된다", "강렬": "눈빛이 또렷하다", "수수": "얼굴이 수더분하다",
                   "차가": "얌전하고 말수가 적다", "호방": "성품이 시원시원하다", "섬뜩": "눈매가 매섭다"}
    word = next((v for k, v in MATCH_WORDS.items() if imp.startswith(k)), "")
    if word:
        bits.append(word)
    p = c["personality"]
    if p["도덕"] >= 60:
        bits.append("행실이 바르다")
    if p["사교"] >= 60:
        bits.append("성품이 싹싹하다")
    if c["gender"] == "female":
        bits.append("길쌈과 바느질 솜씨가 좋다")
    else:
        bits.append("부지런하다")
    return ", ".join(bits[:3])


def _match_intro(world):
    v = world.visit
    c = world.characters[v["cand"]]
    mm = world.display_name(v["npc"])
    kid = "아들" if c["gender"] == "male" else "딸"
    who = f"{REGIONS[c['location']]['name'] if c.get('location') in REGIONS else '이웃 고을'} {c.get('family_type', '농민')} 집안의 {kid}"
    lines = []
    if not world.rel(world.player_id, v["npc"]).get("seen"):
        lines.append(f"이 고을에서 혼사를 주선하며 사는 {josa(mm, '이/가')} 사립문을 들어섰다. 집집마다 혼기 찬 자식을 꿰고 있다는 사람이다.")
    lines += [f"{josa(mm, '은/는')} 얼굴 가득 웃음을 띠고, 혼처가 났다고 했다."
              + (f" 들어 보니 {v['why']}고 했다." if v.get("why") else ""),
              f"{who}, 올해 {world.age_of(c['id']) + 1}살. 매파의 말로는 {_cand_words(world, c)}고 한다."]
    if world.rel(world.player_id, c["id"]).get("knows_name"):
        intro = world.introduce(c["id"])
        lines.append(f"알고 보니 그 {kid}은 바로 {josa(c['name'], '이었다/였다')}." + (f" {intro}" if intro else ""))
    world.rel(world.player_id, c["id"])["seen"] = True
    if world.player["gender"] == "male":
        lines.append(f"그 집에서는 예물(빙재)로 {_money_words(v['price'])} 전쯤은 바란다고 했다.")
    else:
        lines.append("신랑 집에서 예를 갖추어 청혼하겠다고 한다.")
    kin = [c for c in _kin(world) if c.get("family", {}).get("of_player") in ("아버지", "어머니") and c["alive"]]
    if kin:
        lines.append(f"당신의 {josa(_title(world, kin[0]), '은/는')} 벌써 이 혼처에 마음이 기운 눈치다.")
    return lines


def _money_words(n):
    """만 오천 / 사천오백 / 천오백 처럼 사람 입말로."""
    num = "_일이삼사오육칠팔구"

    def unit(d, u):
        return "" if not d else (u if d == 1 else num[d] + u)
    man, rest = divmod(int(n), 10000)
    chun, rest = divmod(rest, 1000)
    baek = rest // 100
    if man >= 10:
        head = f"{man}만"
    else:
        head = unit(man, "만")
    tail = unit(chun, "천") + unit(baek, "백")
    return " ".join(x for x in (head, tail) if x) or str(n)


def _household_head(world):
    """한집에 사는 집안 어른(아버지, 없으면 어머니). 혼사처럼 집안의 큰일에는 이 사람이 돈을 낸다."""
    p = world.player
    fam = p.get("family") or {}
    for cid in (fam.get("father"), fam.get("mother")):
        c = world.characters.get(cid) if cid else None
        if c and c["alive"] and c.get("location") == p.get("location"):
            return c
    return None


def _family_share(world, cost):
    """집안 어른이 보탤 수 있는 몫 (집 살림의 7할까지)."""
    h = _household_head(world)
    return (min(cost, int(h.get("wealth", 0) * 0.7)) // 10 * 10, h) if h else (0, None)


def _match_candidates(world):
    v = world.visit
    p = world.player
    male = p["gender"] == "male"
    out = []
    share, _h = _family_share(world, v["price"]) if male else (0, None)
    if not male or p["wealth"] + share >= v["price"]:
        out.append(("v_match_yes", "혼담을 받아들인다" + (f" (예물 {v['price']:,}전)" if male else "")))
    else:
        out.append(("v_match_debt", f"빚을 내서라도 예물 {v['price']:,}전을 마련해 혼담을 받아들인다"))
    # 점검: '캐묻는다'·'다른 혼처는 없느냐'를 고르고도 같은 선택지가 또 나오던 것 — 한 번씩만 (다른 혼처는 두 번까지)
    if not v.get("asked"):
        out.append(("v_match_look", "먼저 먼발치에서라도 그 사람을 보고 싶다고 한다"))
    elif not v.get("asked2"):
        out.append(("v_match_ask", "그 집안 형편과 사람 됨됨이를 꼬치꼬치 캐묻는다"))
    if male and not v.get("haggled"):
        out.append(("v_match_haggle", "예물이 과하다며 깎아 달라고 한다"))
    if v.get("others", 0) < 2:
        out.append(("v_match_other", "다른 혼처는 없느냐고 묻는다"))
    out.append(("v_match_no", "아직 혼인할 생각이 없다며 돌려보낸다"))
    return out


def _match_resolve(world, aid):
    v = world.visit
    p = world.player
    rng = world.rng
    c = world.characters[v["cand"]]
    mm = world.display_name(v["npc"])
    facts = []
    if aid == "v_match_look":
        v["asked"] = True
        world.advance_parts(1)
        r = world.rel(p["id"], c["id"])
        r["met"] = True
        facts.append(f"매파를 따라 그 집 담장 너머로, 우물가에 나온 {josa('규수' if c['gender'] == 'female' else '신랑감', '을/를')} 먼발치에서 보았다.")
        return {"scene_type": "first_meeting", "facts": facts, "focus_npc": c["id"]}
    if aid == "v_match_ask":
        v["asked2"] = True
        sharp = p["attributes"]["지력"] + rng.randrange(-20, 21)
        pr = c["personality"]
        if sharp >= 55:
            hint = []
            if pr["도덕"] < 35:
                hint.append("동네에서 뒷말이 좀 있는 사람이라는 이야기가 슬쩍 새어 나왔다")
            if "탐욕" in c["traits"] or "질투심" in c["traits"]:
                hint.append("욕심이 많다는 말도 있다")
            if pr["사교"] < 30:
                hint.append("말수가 아주 적다고 한다")
            if not hint:
                hint.append("캐물어 보니 매파의 말이 크게 부풀린 것은 아닌 듯하다")
            facts.append(f"{josa(mm, '은/는')} 좋은 말만 늘어놓았지만, " + ", ".join(hint) + ".")
        else:
            facts.append(f"{josa(mm, '은/는')} 좋은 말만 끝없이 늘어놓았다. 무엇이 참말인지 가늠하기 어렵다.")
        return {"scene_type": "visit", "facts": facts, "focus_npc": v["npc"]}
    if aid == "v_match_haggle":
        v["haggled"] = True
        if rng.random() < 0.45 + (p["attributes"]["매력"] - 50) / 150:
            v["price"] = rough_price(v["price"] * rng.uniform(0.75, 0.9))
            facts.append(f"{josa(mm, '은/는')} 한참 엄살을 떨더니 그 집과 다시 말해 보겠다며, {_money_words(v['price'])} 전이면 되겠다고 했다.")
        else:
            facts.append(f"{josa(mm, '은/는')} 이만한 혼처에 그런 말을 하면 혼사가 깨진다며 펄쩍 뛰었다.")
            world.adjust(c["id"], p["id"], affection=-3)
        return {"scene_type": "visit", "facts": facts, "focus_npc": v["npc"]}
    if aid == "v_match_other":
        v["others"] = v.get("others", 0) + 1
        nv = _make_match(world, exclude=c["id"])
        if nv and rng.random() < 0.6:
            v.update({"cand": nv["cand"], "price": nv["price"], "asked": False, "asked2": False, "haggled": False})
            facts.append(f"{josa(mm, '은/는')} 입맛을 다시더니 다른 혼처 하나를 꺼냈다.")
            facts += _match_intro(world)[1:]
            return {"scene_type": "visit", "facts": facts, "focus_npc": v["npc"]}
        facts.append(f"{josa(mm, '은/는')} 이만한 혼처도 없다며 서운한 얼굴로 돌아갔다.")
        _end(world)
        return {"scene_type": "visit", "facts": facts, "focus_npc": v["npc"]}
    if aid == "v_match_no":
        for k in _kin(world):
            if k.get("family", {}).get("of_player") in ("아버지", "어머니") and k["alive"]:
                world.adjust(k["id"], p["id"], affection=-4)
        facts.append(f"{josa(mm, '은/는')} 혀를 차며 돌아갔다. 혼기를 놓치면 후회할 거라는 말을 남겼다.")
        _end(world)
        return {"scene_type": "visit", "facts": facts, "focus_npc": v["npc"]}
    # 받아들임
    if not can_wed(world, p, c):
        facts.append("혼사는 이루어질 수 없었다.")
        _end(world)
        return {"scene_type": "visit", "facts": facts}
    price = v["price"] if p["gender"] == "male" else 0
    share, head = _family_share(world, price) if price else (0, None)
    if share:
        head["wealth"] -= share
        p["wealth"] += share
        facts.append(f"예물 {_money_words(share)} 전은 모두 {josa(head['family']['of_player'], '이/가')} 집안 살림을 털어 마련했다." if share >= price else
                     f"예물 가운데 {_money_words(share)} 전은 {josa(head['family']['of_player'], '이/가')} 집안 살림을 털어 보탰다.")
    if aid == "v_match_debt" and p["wealth"] < price:
        lender = _rich_lender(world, exclude=(c["id"],))
        need = price - p["wealth"]
        world.debts.append({"lender": lender["id"] if lender else None, "borrower": p["id"], "amount": int(need * 1.3),
                            "since": world.date, "due": world.date + 360, "reason_said": "혼인 예물"})
        p["wealth"] += need
        facts.append(f"{(lender['name'] + '에게서') if lender else '고을 부호에게서'} {need:,}전을 빌렸다. 한 해 뒤 이자까지 {int(need * 1.3):,}전을 갚기로 했다.")
    if price:
        p["wealth"] -= price
        facts.append(f"예물로 {price:,}전과 비단 몇 필, 기러기 한 쌍을 보냈다. 혼약이 맺어졌다.")
    else:
        facts.append("신랑 집에서 예물과 기러기를 보내왔다. 혼약이 맺어졌다.")
    schedule_wedding(world, c, kind="중매")
    facts.append(f"점을 쳐서 혼례 날을 {calendar.format_date(ensure(world)['wedding']['date'], True).split(' (')[0]}로 잡았다.")
    world.add_chronicle(f"{josa(c['name'], '와/과')} 혼약을 맺었다.")
    _end(world)
    return {"scene_type": "visit", "facts": facts, "focus_npc": v["npc"]}


def _rich_lender(world, exclude=()):
    rid = world.player.get("location")
    rich = [c for c in world.characters.values() if c["alive"] and c.get("location") == rid and c.get("wealth", 0) > 8000
            and c["id"] != world.player_id and c["id"] not in exclude and not c.get("family", {}).get("of_player")
            and world.age_of(c["id"]) >= 25 and not c.get("historical")]
    return max(rich, key=lambda c: c["wealth"]) if rich else None


def schedule_wedding(world, c, kind):
    L = ensure(world)
    p = world.player
    if not can_wed(world, p, c):
        return False
    rng = world.rng
    c["betrothed"] = p["id"]
    p["betrothed"] = c["id"]
    rid = p.get("location") or p.get("home")
    date = world.date + rng.randrange(20, 46)
    L["wedding"] = {"spouse": c["id"], "date": date, "where": rid, "kind": kind}
    L["queue"].append({"type": "wedding", "npc": c["id"], "spouse": c["id"], "where": rid, "not_before": date,
                       "expire": date + 90})


def _wedding_tick(world):
    L = ensure(world)
    w_ = L.get("wedding")
    if not w_:
        return
    c = world.characters.get(w_["spouse"])
    if not c or not c["alive"] or not world.player["alive"]:
        L["wedding"] = None
        L["queue"] = [q for q in L["queue"] if q["type"] != "wedding"]
        if c and not c["alive"]:
            world.witnessed.append({"text": f"혼례를 앞두고 {josa(c['name'], '이/가')} 세상을 떠났다는 기막힌 소식이 왔다."})


def _wedding_intro(world):
    c = world.characters[world.visit["spouse"]]
    return [f"혼례 날이다. 이른 아침부터 {'신부' if c['gender'] == 'female' else '신랑'} 집으로 갈 채비에 온 집안이 분주하다.",
            "문간에는 축하하러 온 이웃들이 모여 있고, 어디선가 돼지 잡는 소리가 들린다."]


def _wedding_candidates(world):
    p = world.player
    out = []
    big = 1500 if p.get("family_type") not in ("호족",) else 6000
    h = _household_head(world)
    if p["wealth"] + (h.get("wealth", 0) if h else 0) >= big:
        out.append(("v_wed_feast", f"온 마을 사람을 불러 사흘 동안 잔치를 연다 ({big:,}전)"))
    out.append(("v_wed_modest", "가까운 친척과 이웃만 불러 조촐하게 치른다 (300전)"))
    out.append(("v_wed_rite", "잔치보다 예법을 갖추어 사당에 고하고 정중히 치른다 (500전)"))
    out.append(("v_wed_cheap", "형편이 어려우니 맞절만 하고 끝낸다"))
    return out


def _wedding_resolve(world, aid):
    v = world.visit
    p = world.player
    c = world.characters[v["spouse"]]
    facts = []
    big = 1500 if p.get("family_type") not in ("호족",) else 6000
    cost = {"v_wed_feast": big, "v_wed_modest": 300, "v_wed_rite": 500, "v_wed_cheap": 0}.get(aid, 0)
    h = _household_head(world)  # 혼례 비용은 집안 어른이 먼저 댄다
    from_head = min(cost, h.get("wealth", 0)) if h else 0
    if from_head:
        h["wealth"] -= from_head
        facts.append(f"혼례 비용은 {josa(h['family']['of_player'], '이/가')} 댔다.")
    cost = min(cost - from_head, p["wealth"])
    p["wealth"] -= cost
    if not can_wed(world, p, c):
        facts.append("혼례는 끝내 치러지지 못했다.")
        ensure(world)["wedding"] = None
        _end(world)
        return {"scene_type": "visit", "facts": facts}
    marry(world, c)
    from engine import urges
    urges.satisfy(world, "lust", 100)
    if aid == "v_wed_feast":
        facts.append("사흘 밤낮으로 잔치가 이어졌다. 동네 사람들은 이렇게 걸게 먹은 혼례는 처음이라고 입을 모았다.")
        rid = p.get("location")
        world.flags.setdefault("fame", {}).setdefault(rid, 0)
        world.flags["fame"][rid] += 3
        for n in world.present_npcs()[:10]:
            world.adjust(n["id"], p["id"], affection=3)
        world.adjust(c["id"], p["id"], affection=8)
    elif aid == "v_wed_rite":
        facts.append("사당에 혼인을 고하고, 술잔을 나누어 마시는 예를 정중히 치렀다. 어른들이 고개를 끄덕였다.")
        world.adjust(c["id"], p["id"], affection=5, respect=8)
    elif aid == "v_wed_modest":
        facts.append("가까운 이들만 모인 자리였지만, 웃음소리가 밤늦도록 끊이지 않았다.")
        world.adjust(c["id"], p["id"], affection=4)
    else:
        facts.append("맞절 한 번으로 혼례를 대신했다. 신부 집 사람들의 얼굴에 서운한 기색이 스쳤다." if c["gender"] == "female"
                     else "맞절 한 번으로 혼례를 대신했다. 신랑 집 어른들은 말없이 술잔만 비웠다.")
        world.adjust(c["id"], p["id"], affection=-4)
    facts.append(f"이제 {josa(c['name'], '은/는')} 당신의 {'아내' if c['gender'] == 'female' else '남편'}다.")
    _end(world)
    return {"scene_type": "visit", "facts": facts, "focus_npc": c["id"]}


def marry(world, c):
    """플레이어의 혼인. 미성년자는 엔진이 막는다."""
    p = world.player
    if not can_wed(world, p, c):
        return False
    L = ensure(world)
    p["spouse"], c["spouse"] = c["id"], p["id"]
    p["betrothed"] = c["betrothed"] = None
    L["wedding"] = None
    c["household"] = True
    c["importance"] = 1
    c.setdefault("family", {})["of_player"] = "아내" if c["gender"] == "female" else "남편"
    c["title"] = c["family"]["of_player"]
    c["army"] = None
    for a, b in ((p["id"], c["id"]), (c["id"], p["id"])):
        r = world.rel(a, b)
        r.update({"met": True, "knows_name": True})
        r["types"] = [t for t in r["types"] if t not in ("벗", "정분")] + ["가족", "부부"]
        r["affection"] = clamp(r["affection"] + 25, -100, 100)
        r["trust"] = clamp(r["trust"] + 20, -100, 100)
    # 아내는 남편 집으로 온다
    if p["gender"] == "male":
        c["location"] = p.get("location")
        c["home"] = p.get("home")
    else:
        if c.get("location") and c["location"] != p.get("location"):
            c["location"] = p.get("location")
        c["home"] = p.get("location") or c.get("home")
    A.change_current(c["appearance"], "expression", "수줍으면서도 상기된 얼굴", "혼례", world.date_text(False))
    world.log_event("marriage", [p["id"], c["id"]], [f"플레이어가 {{p:{c['id']}|와/과}} 혼인했다"], region=p.get("location"))
    world.add_chronicle(f"{josa(c['name'], '와/과')} 혼례를 올렸다.")
    return True


# ------------------------------------------------------------ 대화 속 구애

def conversation_candidates(world, npc):
    p = world.player
    out = []
    r_np = world.rel(npc["id"], p["id"])
    if can_wed(world, p, npc) and npc.get("accessible", True) and not npc.get("army") \
            and not p.get("mourning_until", -1) >= world.date:  # 상중에는 구애·청혼을 하지 않는다
        if r_np["affection"] >= 15 and not ensure(world).get("wedding"):
            out.append({"id": "c_court", "label": "은근히 마음을 내비친다", "hint": "구애"})
        if r_np["affection"] >= 45 and world.rel(p["id"], npc["id"]).get("courted", 0) >= 2 and not ensure(world).get("wedding"):
            out.append({"id": "c_propose", "label": "혼인하자고 청한다", "hint": "청혼"})
    if npc.get("healer") and _sick_ones(world, all_sick=True):
        out.append({"id": "c_heal", "label": "병을 보아 달라고 청한다", "hint": "의원"})
    if npc.get("key") == "huatuo" and not p.get("ogumhui") and r_np["affection"] >= 15:
        out.append({"id": "c_ogumhui", "label": "몸을 다스리는 법을 가르쳐 달라고 청한다", "hint": "배움"})
    if p.get("spouse") == npc["id"]:
        out.append({"id": "c_spouse", "label": "마주 앉아 살림과 앞날 이야기를 나눈다", "hint": "부부"})
    return out


def converse(world, aid, npc):
    """대화 중 5단계 행동. 사실(facts) 목록을 돌려준다."""
    p = world.player
    rng = world.rng
    nid = npc["id"]
    name = world.display_name(nid)
    r_pn = world.rel(p["id"], nid)
    facts = []
    if aid == "c_court":
        if not can_wed(world, p, npc):
            return [f"{josa(name, '은/는')} 못 들은 척 말을 돌렸다."]
        pr = npc["personality"]
        ch = 0.35 + (p["attributes"]["매력"] - 50) / 140 + (pr["사교"] - 50) / 300
        if "호색한" in npc["traits"]:
            ch += 0.1
        if FAMILY_RANK.get(npc.get("family_type"), 1) - FAMILY_RANK.get(p.get("family_type"), 1) >= 2:
            ch -= 0.15
        if rng.random() < clamp(ch, 0.05, 0.9):
            world.adjust(nid, p["id"], affection=rng.randrange(4, 10))
            r_pn["courted"] = r_pn.get("courted", 0) + 1
            facts.append(f"{josa(name, '은/는')} 얼굴을 붉히며 눈을 내리깔았지만, 싫은 기색은 아니었다.")
            A.change_current(npc["appearance"], "expression", "볼이 발그레한 얼굴", "마음을 들음", world.date_text(False))
            if world.rel(nid, p["id"])["affection"] >= 45 and "정분" not in r_pn["types"]:
                r_pn["types"].append("정분")
                world.rel(nid, p["id"])["types"].append("정분")
                facts.append("둘 사이에 무언가 오가는 것을 서로 알 것 같았다.")
                world.log_event("romance", [p["id"], nid], [f"플레이어와 {{p:{nid}}} 사이에 정이 싹텄다"], visibility="private")
        else:
            world.adjust(nid, p["id"], affection=-3)
            facts.append(f"{josa(name, '은/는')} 어색하게 웃으며 자리를 피할 궁리를 했다.")
        return facts
    if aid == "c_propose":
        if not can_wed(world, p, npc):
            return [f"{josa(name, '은/는')} 고개를 저었다."]
        aff = world.rel(nid, p["id"])["affection"]
        gap = FAMILY_RANK.get(npc.get("family_type"), 1) - FAMILY_RANK.get(p.get("family_type"), 1)
        ch = 0.3 + (aff - 45) / 60 - max(0, gap) * 0.15
        if rng.random() < clamp(ch, 0.05, 0.92):
            facts.append(f"{josa(name, '은/는')} 한참 말이 없다가, 작게 고개를 끄덕였다.")
            if gap >= 2 and rng.random() < 0.5:
                facts.append("그러나 집안 어른들은 문지방도 넘지 못할 혼처라며 펄쩍 뛰었다고 한다. 혼사는 없던 일이 되었다.")
                world.adjust(nid, p["id"], affection=5)
                return facts
            schedule_wedding(world, npc, kind="연애")
            facts.append(f"양가에 알리고 날을 받았다. 혼례는 {calendar.format_date(ensure(world)['wedding']['date'], True).split(' (')[0]}이다.")
            if p["gender"] == "male":
                price = min(p["wealth"], int(BRIDE_PRICE.get(npc.get("family_type"), 1500) * 0.6))
                p["wealth"] -= price
                facts.append(f"예물로 {price:,}전을 보냈다.")
            world.add_chronicle(f"{josa(npc['name'], '와/과')} 혼약을 맺었다.")
        else:
            world.adjust(nid, p["id"], affection=-6)
            facts.append(f"{josa(name, '은/는')} 당황한 얼굴로, 아직은 그럴 수 없다고 했다.")
        return facts
    if aid == "c_heal":
        world.visit = _doctor_visit(world, npc)
        world.visit["intro_done"] = True
        world.talking_to = None
        world.phase = "visit"
        return _doctor_intro(world)
    if aid == "c_ogumhui":
        if rng.random() < 0.5 + world.rel(nid, p["id"])["affection"] / 100 - (0.2 if p.get("office") else 0):
            p["ogumhui"] = True
            from engine.simulation import pass_days
            facts.append(f"{josa(name, '은/는')} 범, 사슴, 곰, 원숭이, 새의 몸놀림을 본뜬 다섯 가지 동작을 손수 보여 주었다.")
            facts.append("사람의 몸은 움직여야 한다, 문지도리가 썩지 않는 것은 늘 돌기 때문이라고 했다. 며칠을 곁에서 따라 익혔다.")
            pass_days(world, 5)
            world.add_chronicle("화타에게서 오금희(五禽戲)를 배웠다.")
        else:
            facts.append(f"{josa(name, '은/는')} 담담한 얼굴로, 지금은 돌볼 병자가 많다며 다음에 오라고 했다.")
        return facts
    if aid == "c_spouse":
        world.advance_parts(1)
        world.adjust(nid, p["id"], affection=rng.randrange(2, 6), trust=2)
        facts.append(f"{josa(name, '와/과')} 마주 앉아 곳간 형편과 앞날을 이야기했다.")
        if npc.get("pregnant"):
            facts.append("배 속 아이 이야기가 나오자 얼굴에 웃음이 번졌다.")
        elif world.rel(nid, p["id"])["affection"] < 0:
            facts.append("대답은 짧았고, 눈은 자꾸 다른 데를 보았다.")
        return facts
    return facts


# ------------------------------------------------------------ 부부와 아이

def _spouse_mood(world):
    p = world.player
    sp = world.characters.get(p.get("spouse")) if p.get("spouse") else None
    if not sp or not sp["alive"]:
        return
    together = sp.get("location") == p.get("location")
    if together:
        world.adjust(sp["id"], p["id"], affection=1)
        sp["alone_months"] = 0
    else:
        sp["alone_months"] = sp.get("alone_months", 0) + 1
        if sp["alone_months"] >= 3:
            world.adjust(sp["id"], p["id"], affection=-3)
    r = world.rel(sp["id"], p["id"])
    if r["affection"] < -40 and sp["alone_months"] >= 6 and world.rng.random() < 0.25:
        # 친정(본가)으로 돌아가 버린다 — 혼인이 깨짐
        p["spouse"] = None
        sp["spouse"] = None
        sp["household"] = False
        sp["family"] = {}
        sp["title"] = "헤어진 아내" if sp["gender"] == "female" else "헤어진 남편"
        for a, b in ((p["id"], sp["id"]), (sp["id"], p["id"])):
            rr = world.rel(a, b)
            rr["types"] = [t for t in rr["types"] if t not in ("가족", "부부")] + ["헤어진 부부"]
        ledger_note(world, f"{josa(sp['name'], '이/가')} 짐을 싸서 본가로 돌아갔다")
        world.witnessed.append({"text": f"집에 소식이 왔다. {josa(sp['name'], '이/가')} 오랜 홀로 지냄과 서러움을 견디다 못해 본가로 돌아가 버렸다고."})
        world.add_chronicle(f"{josa(sp['name'], '이/가')} 집을 떠나 본가로 돌아갔다.")


def _couple(world):
    """(아내, 남편) — 플레이어가 둘 중 하나."""
    p = world.player
    sp = world.characters.get(p.get("spouse")) if p.get("spouse") else None
    if not sp or not sp["alive"]:
        return None, None
    return (sp, p) if p["gender"] == "male" else (p, sp)


def _conception(world):
    wife, husband = _couple(world)
    if not wife or wife.get("pregnant") or not adult(world, wife) or not adult(world, husband):
        return
    if wife.get("location") != husband.get("location"):
        return
    age = world.age_of(wife["id"])
    if not 16 <= age <= 42:
        return
    if wife.get("illness") or wife["health"] < 40 or wife.get("postpartum", -1) > world.date:
        return
    chance = 0.09 if age < 30 else 0.06 if age < 36 else 0.03
    if world.rng.random() < chance:
        wife["pregnant"] = {"since": world.date, "due": world.date + world.rng.randrange(262, 282), "father": husband["id"],
                            "midwife": False, "told": False}
        world.log_event("pregnancy", [wife["id"], husband["id"]], ["아이를 가졌다"], visibility="private")


def _pregnancy_tick(world):
    wife, husband = _couple(world)
    p = world.player
    if not wife or not wife.get("pregnant"):
        return
    pg = wife["pregnant"]
    if not pg["told"] and world.date - pg["since"] >= 50:
        pg["told"] = True
        if wife["id"] == p["id"]:
            world.witnessed.append({"text": "달거리가 두 달째 없고 아침마다 속이 메슥거린다. 배 속에 아이가 들어선 것이 틀림없다."})
        elif wife.get("location") == p.get("location"):
            world.witnessed.append({"text": f"{josa(_title(world, wife), '이/가')} 수줍게, 아이가 들어선 것 같다고 털어놓았다."})
        else:
            world.witnessed.append({"text": f"집에서 기별이 왔다. {josa(_title(world, wife), '이/가')} 아이를 가졌다고 한다."})
        A.change_current(wife["appearance"], "expression", "조심스러우면서도 어딘가 들뜬 얼굴", "회임", world.date_text(False))
    if world.date >= pg["due"]:
        _give_birth(world, wife, husband)


def _give_birth(world, mother, father):
    rng = world.rng
    p = world.player
    pg = mother["pregnant"]
    mother["pregnant"] = None
    mother["postpartum"] = world.date + 90
    age = world.age_of(mother["id"])
    risk = 0.022 + max(0, age - 32) * 0.004 + (0.03 if mother["health"] < 50 else 0) + (0.02 if mother.get("illness") else 0)
    if pg.get("midwife"):
        risk *= 0.45
    healer = healer_of(world, mother["location"]) if mother.get("location") in REGIONS else None
    if healer and healer.get("healer", 0) >= 90:
        risk *= 0.5
    from engine.creation import make_npc
    sur = father["name"][0]
    n = 2 if rng.random() < 0.015 else 1
    kids = []
    for _ in range(n):
        g = rng.choice(["male", "female"])
        k = make_npc(world, gender=g, age=0, family_type=father.get("family_type", "농민"), role="아이",
                     location=mother.get("location"), home=mother.get("home") or mother.get("location"), surname=sur, importance=1)
        k["birth"] = world.date
        k["nick"] = rng.choice(CHILD_NICK)
        k["surname"] = sur
        k["unnamed"] = True  # 정식 이름은 아직 짓지 않음. 그때까지는 아명으로 부른다
        k["name"] = k["nick"].split("(")[0]
        k["title"] = "갓난 아들" if g == "male" else "갓난 딸"
        k["wealth"] = 0
        k["household"] = True
        k["family"] = {"of_player": "아들" if g == "male" else "딸"}
        k["parents"] = [father["id"], mother["id"]]
        k["upbringing"] = {"학문": 0, "무예": 0, "정": 0, "last": world.date}
        for par in (father, mother):
            par.setdefault("children", []).append(k["id"])
        for a, b in ((p["id"], k["id"]), (k["id"], p["id"])):
            world.rel(a, b).update({"met": True, "knows_name": True, "types": ["가족", "자식" if a == p["id"] else "부모"],
                                    "affection": 50, "trust": 30})
        kids.append(k)
    stillborn = rng.random() < 0.07
    mother_dies = rng.random() < risk
    mother["health"] = clamp(mother["health"] - rng.randrange(15, 35), 1, 100)
    ensure(world)
    if stillborn:
        dead = kids.pop()
        dead["alive"] = False
        dead["death_cause"] = "태어나자마자 숨을 거둠"
        dead["location"] = None  # 죽은 아기가 '어딘가에 서 있던' 무결성 오류
        for par in (father, mother):
            if dead["id"] in par.get("children", []):
                par["children"].remove(dead["id"])
        ensure(world)["mourned"].append(dead["id"])
    for k in kids:
        world.rel(p["id"], k["id"])["seen"] = True  # 갓난아이의 얼굴을 어른처럼 묘사하지 않게
    v = {"type": "birth", "npc": father["id"] if mother["id"] == p["id"] else mother["id"],
         "kids": [k["id"] for k in kids], "stillborn": stillborn, "mother": mother["id"], "mother_dies": mother_dies,
         "where": None, "not_before": world.date}
    if mother_dies:
        if mother["id"] == p["id"]:
            world.witnessed.append({"text": "진통은 이틀 밤낮을 이어졌다. 산파의 손이 피로 젖었다. 아이의 울음소리를 들은 것이 마지막이었다." if kids
                                    else "진통은 이틀 밤낮을 이어졌다. 끝내 아이도, 어미도 살아나지 못했다."})
            player_dies(world, "아이를 낳다가 숨을 거두었다")
            return
        from engine.simulation import _die
        _die(world, mother, "아이를 낳다가 숨을 거둠", text=f"{{p:{mother['id']}|이/가}} 아이를 낳다가 피를 많이 쏟고 끝내 숨을 거두었다.")
        ensure(world)["mourned"].append(mother["id"])
    world.log_event("birth", [mother["id"], father["id"]] + [k["id"] for k in kids],
                    [f"{'쌍둥이가' if len(kids) == 2 else '아이가'} 태어났다" + (" (사산)" if stillborn else "")], region=mother.get("location"))
    if kids or stillborn or mother_dies:
        ensure(world)["queue"].insert(0, v)


def _birth_intro(world):
    v = world.visit
    p = world.player
    kids = [world.characters[k] for k in v["kids"] if k in world.characters]
    mother = world.characters.get(v["mother"])
    away = mother and mother["id"] != p["id"] and mother.get("location") != p.get("location")
    lines = []
    if away:
        lines.append("집에서 사람이 숨이 턱에 닿게 달려왔다.")
    if mother and mother["id"] == p["id"]:
        lines.append("긴 진통 끝에 아이를 낳았다. 온몸의 기운이 다 빠져나가 손가락 하나 움직이기 힘들다.")
    else:
        lines.append(f"{josa(_title(world, mother) if mother else '아내', '이/가')} 해산을 했다.")
    if kids:
        sexes = ["아들" if k["gender"] == "male" else "딸" for k in kids]
        lines.append(("쌍둥이가 태어났다. " + "과 ".join(sexes) + "이다.") if len(kids) == 2 else f"{sexes[0]}이다. 울음소리가 우렁차다.")
        if v["stillborn"]:
            lines.append("그러나 함께 태어난 아이 하나는 끝내 숨을 쉬지 못했다.")
    elif v["stillborn"]:
        lines.append("아이는 태어나자마자 울음 한 번 터뜨리지 못하고 숨을 거두었다. 산파가 고개를 저으며 강보로 덮었다.")
    if v["mother_dies"] and mother and mother["id"] != p["id"]:
        lines.append(f"그리고 {josa(_title(world, mother), '은/는')} 피를 너무 많이 쏟았다. 아이 얼굴을 한 번 쓰다듬고는 다시 눈을 뜨지 못했다.")
    if kids:
        lines.append(f"집안 어른들은 아이를 {josa(kids[0]['nick'], '이라/라')} 부르기 시작했다. 정식 이름은 아비가 지어야 한다.")
    return lines


def _name_options(world, kid):
    rng = world.rng
    pool = CHILD_NAMES_M if kid["gender"] == "male" else CHILD_NAMES_F
    used = {c["name"][1:] for c in world.characters.values() if c["name"][:1] == kid["surname"]}
    pool = [x for x in pool if x[0] not in used] or pool
    key = kid["id"]
    picks = []
    for i in range(len(pool)):
        x = pool[(key * 7 + i * 5) % len(pool)]
        if x not in picks:
            picks.append(x)
        if len(picks) == 4:
            break
    return picks


def _birth_candidates(world):
    v = world.visit
    kids = [world.characters[k] for k in v["kids"] if k in world.characters]
    if not kids:
        return [("v_birth_mourn", "작은 무덤을 만들어 아이를 묻어 준다"), ("v_birth_comfort", "식구들의 곁을 지킨다"),
                ("v_birth_drink", "말없이 술독을 끌어안는다")]
    kid = next((k for k in kids if k.get("unnamed")), None)
    if not kid:
        return [("v_birth_done", "아이를 품에 안아 본다")]
    sur = kid["surname"]
    out = [(f"v_name:{n}", f"아이 이름을 {josa(sur + n + '(' + h + ')', '이라/라')} 짓는다 — {mean}는 뜻") for n, h, mean in _name_options(world, kid)]
    out.append(("v_name_later", "돌이 지나 탈 없이 자라면 그때 이름을 짓겠다고 한다"))
    return out


def _birth_resolve(world, aid):
    v = world.visit
    p = world.player
    kids = [world.characters[k] for k in v["kids"] if k in world.characters]
    facts = []
    if aid.startswith("v_name:") or aid == "v_name_later":
        kid = next((k for k in kids if k.get("unnamed")), None)
        if kid:
            kid["unnamed"] = False
            if aid == "v_name_later":
                n = _name_options(world, kid)[0][0]
                kid["name"] = kid["surname"] + n
                kid["named_later"] = True
                facts.append(f"아이는 한동안 {josa(kid['nick'], '으로/로')} 불리다가, 돌을 넘긴 뒤 {josa(kid['name'], '이라는/라는')} 이름을 얻었다.")
            else:
                n = aid.split(":")[1]
                kid["name"] = kid["surname"] + n
                facts.append(f"아이의 이름을 {josa(kid['name'], '으로/로')} 지었다. 아명은 {josa(kid['nick'], '이다/다')}.")
            kid["title"] = kid["family"]["of_player"]
            world.add_chronicle(f"{'아들' if kid['gender'] == 'male' else '딸'} {josa(kid['name'], '이/가')} 태어났다.")
            if any(k.get("unnamed") for k in kids):
                return {"scene_type": "visit", "facts": facts + ["쌍둥이의 다른 아이에게도 이름을 지어 주어야 한다."], "focus_npc": kid["id"]}
    elif aid == "v_birth_mourn":
        facts.append("뒷산 양지바른 곳에 손바닥만 한 무덤을 만들었다. 비석도 이름도 없는 무덤이다.")
    elif aid == "v_birth_comfort":
        facts.append("말없이 식구들의 곁을 지켰다. 누구도 먼저 입을 열지 못했다.")
    elif aid == "v_birth_drink":
        facts.append("밤새 혼자 술을 퍼마셨다. 새벽녘 마당에 쓰러져 잠든 것을 식구가 끌어들였다.")
        p["health"] = clamp(p["health"] - 4, 1, 100)
    _end(world)
    return {"scene_type": "visit", "facts": facts or ["아이를 품에 안았다. 생각보다 훨씬 가볍고 따뜻했다."],
            "focus_npc": kids[0]["id"] if kids else None}


def _child_mortality(world):
    """어린아이는 쉽게 죽는 시대다. 넉넉하고 보살핌을 받으면 덜하다."""
    p = world.player
    rng = world.rng
    from engine import economy
    for cid in list(p.get("children", [])):
        k = world.characters.get(cid)
        if not k or not k["alive"]:
            continue
        age = world.age_of(cid)
        base = 0.011 if age < 1 else 0.004 if age < 5 else 0.0008 if age < 15 else 0
        if not base:
            continue
        if p["wealth"] > 5000:
            base *= 0.65
        if k.get("location") in REGIONS and (economy.famine_at(world, k["location"]) or epidemic_at(world, k["location"])):
            base *= 2.2
        if k.get("illness"):
            continue  # 병으로 죽는 것은 병 쪽에서 정한다
        if rng.random() < base:
            # 갑자기 앓는다 — 바로 죽이지 않고 병으로 보여 준다 (돌볼 기회)
            _fall_ill(world, k, rng.choice(["상한", "이질", "역병" if epidemic_at(world, k.get("location")) else "상한"]),
                      rng.randrange(35, 55))


def raise_candidates(world):
    """함께 사는 아이 가운데 가장 손이 덜 간 아이 하나에 대해서만 (선택지가 넘치지 않게)."""
    p = world.player
    kids = [world.characters[c] for c in p.get("children", []) if c in world.characters]
    kids = [k for k in kids if k["alive"] and 3 <= world.age_of(k["id"]) < 16 and k.get("location") == p.get("location")
            and not k.get("unnamed")]
    if not kids:
        return []
    k = min(kids, key=lambda c: c.get("upbringing", {}).get("last", 0))
    age = world.age_of(k["id"])
    nm = f"{_title(world, k)} {k['name']}"
    out = []
    if age < 7:
        out.append({"id": f"life_raise:{k['id']}:정", "label": f"{josa(nm, '을/를')} 데리고 하루 놀아 준다", "hint": "하루. 아이와 정이 든다"})
    if age >= 5:
        out.append({"id": f"life_raise:{k['id']}:학문", "label": f"{nm}에게 열흘 동안 글을 가르친다", "hint": "열흘"})
    if age >= 7:
        out.append({"id": f"life_raise:{k['id']}:무예", "label": f"{nm}에게 열흘 동안 활과 창을 가르친다", "hint": "열흘"})
    return out[:2]


def _raise(world, cid, kind):
    from engine.simulation import pass_days
    p = world.player
    k = world.characters[cid]
    up = k.setdefault("upbringing", {"학문": 0, "무예": 0, "정": 0, "last": 0})
    days = 1 if kind == "정" else 10
    passed = pass_days(world, days)
    up[kind] = up.get(kind, 0) + passed
    up["last"] = world.date
    world.adjust(cid, p["id"], affection=3 if kind == "정" else 2, trust=1)
    nm = _title(world, k)
    rng = world.rng
    if kind == "학문":
        if rng.random() < 0.35 + (p["attributes"]["지력"] - 50) / 200:
            k["attributes"]["지력"] = clamp(k["attributes"]["지력"] + 1, 1, 100)
        return [f"{calendar.days_words(passed)} 동안 {nm}에게 효경과 급취편을 읽혔다." + (" 제법 글자를 짚어 읽는다." if up["학문"] > 40 else " 아직은 몸을 배배 꼰다.")]
    if kind == "무예":
        if rng.random() < 0.35 + (p["attributes"]["무력"] - 50) / 200:
            k["attributes"]["무력"] = clamp(k["attributes"]["무력"] + 1, 1, 100)
        return [f"{calendar.days_words(passed)} 동안 {nm}에게 활 쥐는 법과 창 내지르는 법을 가르쳤다." + (" 팔뚝에 제법 힘이 붙었다." if up["무예"] > 40 else "")]
    k["personality"]["사교"] = clamp(k["personality"]["사교"] + 1, 0, 100)
    return [f"{josa(nm, '을/를')} 목말 태우고 개울가에 나가 하루를 보냈다. 아이가 까르르 웃었다."]


def _grow_up(world):
    """아이가 자라면 받은 가르침이 성품과 재주에 남는다 (열여섯 살이 되는 날 한 번)."""
    p = world.player
    for cid in p.get("children", []):
        k = world.characters.get(cid)
        if not k or not k["alive"] or k.get("grown") or world.age_of(cid) < ADULT_AGE:
            continue
        k["grown"] = True
        up = k.get("upbringing", {})
        k["attributes"]["지력"] = clamp(k["attributes"]["지력"] + min(15, up.get("학문", 0) // 12), 1, 100)
        k["attributes"]["무력"] = clamp(k["attributes"]["무력"] + min(15, up.get("무예", 0) // 12), 1, 100)
        neglect = up.get("학문", 0) + up.get("무예", 0) + up.get("정", 0) * 5 < 30
        if neglect:
            k["personality"]["충성"] = clamp(k["personality"]["충성"] - 15, 0, 100)
            world.adjust(cid, p["id"], affection=-10)
        k["title"] = k["family"]["of_player"]
        k["role"] = "자식"
        k["occupation"] = f"{p.get('family_type', '농민')} 집안의 {'아들' if k['gender'] == 'male' else '딸'}"
        world.add_chronicle(f"{josa(k['name'], '이/가')} 어른이 되었다.")


# ------------------------------------------------------------ 식구의 죽음, 장례, 상속

def on_npc_death(world, ch):
    """NPC가 죽으면 재산을 나눈다(NPC끼리의 상속). 플레이어의 식구면 부고·장례로 이어진다."""
    rng = world.rng
    from engine.simulation import world_event
    p = world.player
    wealth = max(0, ch.get("wealth", 0))
    land = ch.get("land_mu", 0)
    heirs, sons = _heirs(world, ch)
    spouse = None
    for c in world.characters.values():
        if c.get("widowed") == ch["id"] and c["alive"]:
            spouse = c
    if not heirs and spouse:
        heirs = [spouse]
    player_share = 0
    if heirs and (wealth or land):
        widow_part = wealth // 5 if spouse and sons else 0
        if spouse and widow_part and spouse["id"] != p["id"]:
            spouse["wealth"] += widow_part
        rest = wealth - widow_part
        each = rest // len(heirs)
        for h in heirs:
            if h["id"] == p["id"]:
                player_share += each
            else:
                h["wealth"] = h.get("wealth", 0) + each
                h["land_mu"] = h.get("land_mu", 0) + land // len(heirs)
        ch["wealth"] = 0
        ch["land_mu"] = 0
        if len([h for h in heirs if adult(world, h)]) >= 2 and wealth > 6000 and rng.random() < 0.3:
            a, b = rng.sample([h for h in heirs if adult(world, h)], 2)
            if p["id"] not in (a["id"], b["id"]):
                world.adjust(a["id"], b["id"], resentment=20, affection=-20)
                world.adjust(b["id"], a["id"], resentment=20, affection=-20)
                world_event(world, "inheritance_quarrel", [a["id"], b["id"]],
                            f"{{p:{ch['id']}}}의 유산을 두고 {{p:{a['id']}|와/과}} {{p:{b['id']}|이/가}} 크게 다투어, 끝내 관아에까지 송사를 냈다.",
                            ch.get("home") or a.get("location"))
        world.log_event("inheritance", [ch["id"]] + [h["id"] for h in heirs],
                        [f"{{p:{ch['id']}}}의 재산 {wealth}전, 땅 {land}무가 " + ", ".join(f"{{p:{h['id']}}}" for h in heirs) + "에게 나뉨"],
                        visibility="private")
    if not p["alive"]:
        return
    is_kin = ch.get("family", {}).get("of_player") or ch["id"] == p.get("spouse") or ch["id"] in p.get("children", [])
    if not is_kin:
        return
    L = ensure(world)
    if ch["id"] in L["mourned"]:
        return
    L["mourned"].append(ch["id"])
    rel = _title(world, ch)
    if ch["id"] == p.get("spouse") or ch.get("family", {}).get("of_player") in ("아내", "남편"):
        if p.get("spouse") == ch["id"]:
            p["spouse"] = None
        p["widowed"] = ch["id"]
        ch["rel_at_death"] = ch.get("family", {}).get("of_player") or ("아내" if ch["gender"] == "female" else "남편")
        ch.setdefault("family", {})["of_player"] = "먼저 간 아내" if ch["gender"] == "female" else "먼저 간 남편"
        ch["title"] = ch["family"]["of_player"]
    where = ch.get("home") if ch.get("home") in REGIONS else p.get("home")
    if ch["id"] in p.get("children", []) or ch.get("family", {}).get("of_player") in ("아내", "남편"):
        where = ch.get("location") or where  # 함께 살던 식구는 사는 곳에서 장례를 치른다
        if where not in REGIONS:
            where = p.get("location") or p.get("home")
    here = p.get("location") == where and _here(world)
    mourner = next((c for c in _kin(world) if c["alive"] and c.get("location") == where), None)
    v = {"type": "funeral", "npc": (mourner or ch)["id"], "dead": ch["id"], "share": player_share, "where": where,
         "not_before": world.date, "expire": world.date + 200}
    if here:
        L["queue"].insert(0, v)
    else:
        d = travel_days(where, p.get("location") or where) or 0
        msg = _messenger(world, p.get("location") or where)
        L["queue"].insert(0, {"type": "obituary", "npc": msg["id"], "dead": ch["id"], "share": player_share,
                              "where": None, "not_before": world.date + d, "home": where})
    world.log_event("kin_death", [p["id"], ch["id"]], [f"플레이어의 {rel} {{p:{ch['id']}}} 죽음: {ch.get('death_cause')}"],
                    visibility="private")


SIBLING_TITLES = ("형", "남동생", "오라버니", "누이", "언니", "여동생")


def _heirs(world, ch):
    """상속인. 아들들이 똑같이 나누고(제자균분), 아들이 없으면 딸이 잇는다(이년율령의 호후 규정을 바탕으로 한 어림).
    플레이어 부모의 재산은 플레이어와 그 형제가 잇는다."""
    p = world.player
    rel = ch.get("family", {}).get("of_player")
    if rel in ("아버지", "어머니"):
        sibs = [c for c in _kin(world) if c.get("family", {}).get("of_player") in SIBLING_TITLES and c["alive"]]
        kids = sibs + ([p] if p["alive"] else [])
    else:
        kids = [world.characters[c] for c in ch.get("children", []) if c in world.characters and world.characters[c]["alive"]]
    sons = [k for k in kids if k["gender"] == "male"]
    return (sons or kids), sons


def _kin_deaths(world):
    """다른 코드(전투, 역사 사건 등)로 죽은 식구도 빠짐없이 챙긴다."""
    L = ensure(world)
    for c in _kin(world):
        if not c["alive"] and c["id"] not in L["mourned"]:
            on_npc_death(world, c)


def _messenger(world, rid):
    from engine.creation import make_npc
    m = make_npc(world, gender="male", age=world.rng.randrange(20, 50), family_type="농민", role="나그네", location=rid, importance=3)
    m["title"] = "고향에서 온 사람"
    m["accessible"] = False
    return m


def _death_words(world, dead):
    rel = dead.get("rel_at_death") or _title(world, dead)
    cause = dead.get("death_cause") or "세상을 떠남"
    return rel, cause


def _obituary_intro(world):
    v = world.visit
    dead = world.characters[v["dead"]]
    rel, cause = _death_words(world, dead)
    return [f"{josa(world.display_name(v['npc']), '이/가')} 먼지를 뒤집어쓴 채 찾아왔다. 손에 든 것은 부고였다.",
            f"{josa(rel, '이/가')} 돌아가셨다고 한다. ({cause})" if rel in ("아버지", "어머니") else f"{josa(rel + ' ' + dead['name'], '이/가')} 세상을 떠났다고 한다. ({cause})"]


def _obituary_candidates(world):
    v = world.visit
    out = [("v_obit_go", "모든 일을 놓고 곧장 고향으로 달려간다")]
    out.append(("v_obit_send", "가지 못하는 대신 장례에 보태라고 돈을 부친다 (500전)"))
    out.append(("v_obit_rite", "이곳에서 상복을 입고 고향 쪽을 향해 곡을 한다"))
    out.append(("v_obit_stay", "지금은 갈 수 없다며 부고를 접어 품에 넣는다"))
    return out


def _obituary_resolve(world, aid):
    v = world.visit
    p = world.player
    dead = world.characters[v["dead"]]
    rel, _ = _death_words(world, dead)
    facts = []
    kin_alive = [c for c in _kin(world) if c["alive"] and c.get("location") == v["home"]]
    if aid == "v_obit_go":
        from engine import military as M
        from engine.simulation import pass_days
        if M.army_of(world, p["id"]):
            facts.append("군영을 비울 수는 없었다. 상관은 부고를 보고도 고개를 저었다.")
        else:
            d = travel_days(p["location"], v["home"]) or 0
            _end(world)
            passed = pass_days(world, d, traveling=True) if d else 0
            p["location"] = v["home"]
            facts.append(f"밤낮을 가리지 않고 {josa(calendar.days_words(passed), '을/를')} 달려 고향에 닿았다." if passed else "곧장 집으로 달려갔다.")
            mourner = next((c for c in _kin(world) if c["alive"] and c.get("location") == v["home"]), dead)
            ensure(world)["queue"].insert(0, {"type": "funeral", "npc": mourner["id"], "dead": dead["id"], "share": v["share"],
                                             "where": v["home"], "not_before": world.date, "late": True,
                                             "expire": world.date + 60})
            return {"scene_type": "time_skip", "facts": facts}
    elif aid == "v_obit_send":
        amt = min(500, p["wealth"])
        p["wealth"] -= amt
        for c in kin_alive:
            world.adjust(c["id"], p["id"], affection=2)
        facts.append(f"{amt}전을 싸서 부고를 가져온 이에게 들려 보냈다.")
    elif aid == "v_obit_rite":
        facts += start_mourning(world, 720 if rel in ("아버지", "어머니") else 360 if rel in ("아내", "남편") else 90)
        world.flags.setdefault("fame", {}).setdefault(p["location"], 0)
        world.flags["fame"][p["location"]] += 2
        facts.append("거친 삼베옷으로 갈아입고 고향 쪽을 향해 엎드려 곡을 했다.")
    else:
        for c in kin_alive:
            world.adjust(c["id"], p["id"], affection=-8, resentment=5)
        facts.append("부고를 접어 품에 넣었다. 지금 이곳을 떠날 수는 없다.")
        world.add_chronicle(f"{rel}의 부고를 받았으나 가지 않았다.")
    if v["share"]:
        p["wealth"] += v["share"]
        facts.append(f"나중에 고향에서 유산으로 {v['share']:,}전이 왔다.")
    _end(world)
    return {"scene_type": "visit", "facts": facts}


def _funeral_intro(world):
    v = world.visit
    dead = world.characters[v["dead"]]
    rel, cause = _death_words(world, dead)
    lines = []
    if rel in ("아버지", "어머니"):
        lines.append(f"{josa(rel, '이/가')} 돌아가셨다. 대문에 흰 베가 걸리고, 곡소리가 담장을 넘었다.")
    else:
        lines.append(f"{josa(rel + ' ' + dead['name'], '이/가')} 세상을 떠났다. 집 안이 쥐 죽은 듯 고요하다.")
    if v.get("late"):
        lines.append("관은 이미 대청에 모셔져 있었다. 식구들이 붉은 눈으로 돌아보았다.")
    bros = _brothers(world)
    if dead.get("family", {}).get("of_player") == "아버지" and bros:
        lines.append(f"장례 뒤에는 유산과 땅을 어떻게 나눌지 정해야 한다. {_title(world, bros[0])}의 눈치가 벌써 곳간 쪽을 향해 있다.")
    return lines


def _brothers(world):
    p = world.player
    return [c for c in _kin(world) if c["alive"] and c["gender"] == "male" and adult(world, c)
            and c.get("family", {}).get("of_player") in ("형", "남동생", "오라버니")]


def _funeral_candidates(world):
    v = world.visit
    p = world.player
    dead = world.characters[v["dead"]]
    rel, _ = _death_words(world, dead)
    big = 3000 if p.get("family_type") != "호족" else 10000
    out = []
    if p["wealth"] >= big:
        out.append(("v_fun_grand", f"빚을 내는 한이 있어도 후하게 장례를 치른다 ({big:,}전)"))
    out.append(("v_fun_plain", "형편에 맞게 정성껏 치른다 (500전)"))
    if rel in ("아버지", "어머니"):
        out.append(("v_fun_mourn", "무덤 곁에 움막을 짓고 삼년상을 치르겠다고 한다"))
    if rel == "아버지" and _brothers(world) and p.get("land"):
        out.append(("v_fun_split", "형제와 땅과 재물을 똑같이 나눈다"))
        out.append(("v_fun_keep", "땅은 내가 지키고, 형제에게는 돈으로 섭섭지 않게 한다"))
    out.append(("v_fun_quiet", "조용히 묻고 슬픔을 삼킨다"))
    return out[:5]


def _funeral_resolve(world, aid):
    v = world.visit
    p = world.player
    rng = world.rng
    dead = world.characters[v["dead"]]
    rel, _ = _death_words(world, dead)
    facts = []
    kin = [c for c in _kin(world) if c["alive"]]
    big = 3000 if p.get("family_type") != "호족" else 10000
    if aid == "v_fun_grand":
        p["wealth"] -= big
        world.flags.setdefault("fame", {}).setdefault(p["location"], 0)
        world.flags["fame"][p["location"]] += 4
        for c in kin:
            world.adjust(c["id"], p["id"], affection=4)
        facts.append("만장이 길을 메우고 상여꾼들의 소리가 산을 울렸다. 고을 사람들이 효성이 지극하다고 입을 모았다.")
    elif aid == "v_fun_plain":
        p["wealth"] -= min(500, p["wealth"])
        facts.append("가진 만큼 정성을 다해 장례를 치렀다. 무덤에 흙을 덮을 때 손이 떨렸다.")
    elif aid == "v_fun_mourn":
        world.flags.setdefault("fame", {}).setdefault(p["location"], 0)
        world.flags["fame"][p["location"]] += 6
        facts.append("무덤 곁에 움막을 짓고 거친 베옷을 입었다. 이 년 남짓, 혼례와 잔치와 벼슬길은 멀리하게 된다.")
        world.add_chronicle(f"{rel}의 무덤 곁에서 상을 치르기 시작했다.")
    elif aid in ("v_fun_split", "v_fun_keep"):
        bros = _brothers(world)
        home = p.get("home")
        Lnd = p.get("land", {}).get(home)
        if aid == "v_fun_split" and Lnd:
            share = Lnd["mu"] * len(bros) // (len(bros) + 1)
            Lnd["mu"] -= share
            Lnd["lease"] = min(Lnd["lease"], Lnd["mu"])
            for b in bros:
                b["land_mu"] = b.get("land_mu", 0) + share // len(bros)
                world.adjust(b["id"], p["id"], affection=12, trust=10)
            facts.append(f"아버지의 땅을 형제 수대로 나누었다. 내 몫으로 남은 밭은 {Lnd['mu']}무다. 형제들의 얼굴이 풀렸다.")
            world.add_chronicle("아버지의 땅을 형제들과 똑같이 나누었다.")
        else:
            pay = min(p["wealth"], 800 * len(bros) + (Lnd["mu"] * 60 if Lnd else 0))
            p["wealth"] -= pay
            for b in bros:
                b["wealth"] += pay // max(1, len(bros))
                fair = pay >= 1500 * len(bros)
                world.adjust(b["id"], p["id"], affection=2 if fair else -12, resentment=0 if fair else 15)
            facts.append(f"땅은 지키고 형제들에게 {pay:,}전을 건넸다." + ("" if pay >= 1500 * len(bros) else " 형은 돈 꾸러미를 받아 들고 아무 말이 없었다. 그 침묵이 무거웠다."))
            world.log_event("inheritance", [p["id"]] + [b["id"] for b in bros], [f"플레이어가 땅을 지키고 형제에게 {pay}전을 줌"],
                            visibility="private")
    else:
        facts.append("조용히 묻었다. 울음은 밤이 되어서야 터져 나왔다.")
    if v.get("share"):
        p["wealth"] += v["share"]
        facts.append(f"{josa(rel, '이/가')} 남긴 재물 가운데 내 몫으로 {v['share']:,}전이 돌아왔다.")
    A.change_current(p["appearance"], "clothing", "거친 삼베 상복", f"{rel}의 상", world.date_text(False))
    # 부모상은 장례를 어떻게 치르든 삼년상(스물일곱 달, 여기서는 이 년 남짓), 아내·남편의 상은 한 해 (그사이 혼담·혼례는 없다)
    days = 720 if rel in ("아버지", "어머니") else 360 if rel in ("아내", "남편") else 0
    if days:
        facts += start_mourning(world, days)
    world.add_chronicle(f"{rel} {dead['name']}의 장례를 치렀다.")
    _end(world)
    return {"scene_type": "visit", "facts": facts}


def start_mourning(world, days):
    """상을 입는다. 그사이 들어와 있던 혼담은 거두고, 잡혀 있던 혼례는 상을 마친 뒤로 미룬다. 덧붙일 사실 문장을 돌려준다."""
    p = world.player
    L = ensure(world)
    until = world.date + days
    p["mourning_until"] = max(p.get("mourning_until", -1), until)
    out = []
    before = len(L["queue"])
    L["queue"] = [q for q in L["queue"] if q.get("type") != "match"]
    L["matched_on"] = max(L.get("matched_on", 0), world.date)
    if len(L["queue"]) < before:
        out.append("들어와 있던 혼담은 상중이라 없던 일로 하자고 기별을 보냈다.")
    w_ = L.get("wedding")
    if w_ and w_.get("date", 0) <= p["mourning_until"]:
        new = p["mourning_until"] + 30
        w_["date"] = new
        for q in L["queue"]:
            if q.get("type") == "wedding":
                q["not_before"], q["expire"] = new, new + 90
        out.append("정혼한 집에는 상을 마친 뒤에 혼례를 올리자고 기별을 넣었다. 그 집에서도 그것이 도리라며 기다리겠다고 했다.")
    return out


# ------------------------------------------------------------ 의원 장면

def _doctor_visit(world, healer):
    return {"type": "doctor", "npc": healer["id"], "patients": [c["id"] for c in _sick_ones(world, all_sick=True)], "asked": False,
            "day": world.date}


def _fee(healer, method):
    s = healer.get("healer", 40)
    base = 60 + s * 4
    if healer.get("key") == "huatuo":
        base = 150  # 가난한 이에게는 값을 묻지 않았다고 한다
    return int(base * {"drug": 1.0, "needle": 0.6, "surgery": 2.5, "charm": 0.1}[method]) // 10 * 10


def _doctor_intro(world):
    v = world.visit
    h = world.characters[v["npc"]]
    name = world.display_name(h["id"])
    pts = [world.characters[c] for c in v["patients"] if c in world.characters]
    lines = [f"{josa(name, '이/가')} 앓는 이의 손목을 짚고 혀와 눈자위를 살폈다."]
    for c in pts:
        who = "당신" if c["id"] == world.player_id else _title(world, c)
        if c.get("illness"):
            ill = c["illness"]
            if h.get("healer", 40) >= 30:
                ill["known"] = True
                lines.append(f"{who}의 병을 {DISEASES[ill['kind']]['name']}이라 했다. {illness_text(c)}.")
                if ill["sev"] >= 70:
                    lines.append("의원의 얼굴이 어두워졌다. 고비라고 했다.")
            else:
                lines.append(f"{who}의 병을 두고 이것저것 어려운 말을 늘어놓았지만, 무슨 병인지 딱 잘라 말하지는 못했다.")
        wounds = [w_ for w_ in c.get("wounds", []) if not w_.get("healed") and w_["sev"] == "깊음"] if c["id"] == world.player_id else []
        for w_ in wounds[:1]:
            lines.append(f"{josa(w_['name'], '을/를')} 풀어 보더니 " + ("곪기 시작했다고 했다." if w_["infected"] else "잘 다스리지 않으면 덧날 거라 했다."))
    if h.get("key") == "huatuo":
        lines.append("흰 머리에 얼굴은 아이처럼 붉었다. 말이 적고 손길이 빨랐다.")
    return lines


def _doctor_candidates(world):
    v = world.visit
    h = world.characters[v["npc"]]
    pts = [world.characters[c] for c in v["patients"] if c in world.characters]
    out = [("v_doc_drug", f"진맥한 대로 탕약을 지어 달라고 한다 ({_fee(h, 'drug')}전)"),
           ("v_doc_needle", f"침과 뜸으로 다스려 달라고 한다 ({_fee(h, 'needle')}전)")]
    wounded = any(not w_.get("healed") and w_["sev"] == "깊음" for c in pts for w_ in c.get("wounds", []))
    sore = any(c.get("illness") and c["illness"]["kind"] in ("창독",) for c in pts)
    if h.get("key") == "huatuo" and (wounded or sore or any(c.get("illness") for c in pts)):
        out.append(("v_doc_surgery", f"마비산을 먹고 환부를 째어 다스린다 ({_fee(h, 'surgery')}전)"))
    elif wounded or sore:
        out.append(("v_doc_wound", f"상처를 씻고 고약을 붙여 달라고 한다 ({_fee(h, 'needle')}전)"))
    if calendar.to_ord(184, 2, 5) > world.date or world.player.get("faction") == "황건":
        out.append(("v_doc_charm", "의원보다 태평도 도인의 부적 물을 얻어 마신다"))
    else:
        out.append(("v_doc_pray", "사당에 가서 빌고 무당을 불러 굿을 한다 (100전)"))
    cheapest = min(_fee(h, "needle"), _fee(h, "drug"))
    if world.player["wealth"] < cheapest:
        out.insert(0, ("v_doc_beg", "가진 돈이 없다며 엎드려, 외상으로라도 약을 지어 달라고 빈다"))
    out.append(("v_doc_no", "약값이 너무 비싸다며 돌아선다"))
    return out


def _doctor_resolve(world, aid):
    v = world.visit
    p = world.player
    rng = world.rng
    h = world.characters[v["npc"]]
    name = world.display_name(h["id"])
    pts = [world.characters[c] for c in v["patients"] if c in world.characters and world.characters[c]["alive"]]
    facts = []
    if aid == "v_doc_beg":
        kind = h.get("key") in ("huatuo", "zhangji") or "인정 많음" in h.get("traits", []) \
            or rng.random() < 0.3 + (p["attributes"]["매력"] - 50) / 200 + h["personality"].get("도덕", 50) / 250
        if kind:
            facts.append(f"{josa(name, '은/는')} 한참을 내려다보다 한숨을 쉬었다. '값은 형편이 펴지면 갚으시오.' 그러고는 약 몇 첩을 싸 주었다.")
            aid = "v_doc_drug"
            p["debts_doctor"] = p.get("debts_doctor", 0) + _fee(h, "drug")
        else:
            facts.append(f"{josa(name, '은/는')} 난처한 얼굴로 고개를 저었다. '약재도 돈 주고 사 오는 것이라…' 그러고는 약상자를 닫았다.")
            world.flags["doc_refused"] = world.date
            _end(world)
            return {"scene_type": "visit", "facts": facts, "focus_npc": h["id"]}
    method = {"v_doc_drug": "drug", "v_doc_needle": "needle", "v_doc_surgery": "surgery", "v_doc_wound": "needle",
              "v_doc_charm": "charm", "v_doc_pray": "charm"}.get(aid)
    if not method:
        facts.append(f"{josa(name, '은/는')} 말없이 약상자를 닫았다.")
        world.flags["doc_refused"] = world.date
        _end(world)
        return {"scene_type": "visit", "facts": facts, "focus_npc": h["id"]}
    fee = _fee(h, method) if aid not in ("v_doc_charm", "v_doc_pray") else (0 if aid == "v_doc_charm" else 100)
    if facts:
        fee = 0  # 외상으로 지어 준 약
    if p["wealth"] < fee:
        facts.append("가진 돈으로는 약값을 치를 수 없었다.")
        if h.get("key") in ("huatuo", "zhangji") or "인정 많음" in h.get("traits", []):
            facts.append(f"{josa(name, '은/는')} 값은 나중에 형편이 되면 달라며 그냥 약을 지어 주었다.")
            fee = 0
        else:
            world.flags["doc_refused"] = world.date
            _end(world)
            return {"scene_type": "visit", "facts": facts, "focus_npc": h["id"]}
    p["wealth"] -= fee
    h["wealth"] = h.get("wealth", 0) + fee
    skill = h.get("healer", 40) / 100 if aid not in ("v_doc_charm", "v_doc_pray") else 0.0
    quack = h.get("healer", 40) < 25 and method != "charm"
    for c in pts:
        ill = c.get("illness")
        if ill:
            eff = DISEASES[ill["kind"]]["cure"][method]
            if h.get("key") == "zhangji" and ill["kind"] in ("상한", "역병"):
                eff = min(1.2, eff * 1.3)
            q = skill * eff
            if quack and rng.random() < 0.5:
                q = -0.15  # 엉뚱한 약이 병을 덧나게 한다
                world.log_event("quack_harm", [h["id"], c["id"]], [f"{{p:{h['id']}}}의 엉터리 약이 {{p:{c['id']}}}의 병을 덧나게 함"],
                                visibility="secret")
            if method == "charm":
                q = 0.05 if rng.random() < 0.5 else 0
            ill["treat"] = max(ill["treat"], q) if q >= 0 else q
            ill["treat_until"] = world.date + (25 if method != "surgery" else 40)
            if method == "surgery" and ill["kind"] == "창독" and q > 0.8:
                ill["length"] = min(ill.get("length", 20), world.date - ill["since"] + 6)  # 썩은 살을 도려내면 빨리 낫는다
        if c["id"] == p["id"]:
            for w_ in c.get("wounds", []):
                if not w_.get("healed") and w_["sev"] == "깊음":
                    w_["treated"] = max(w_["treated"], skill * (1.0 if method in ("surgery", "needle") else 0.6))
                    if method == "surgery" and skill > 0.8:
                        w_["infected"] = False
    who = ", ".join("당신" if c["id"] == p["id"] else _title(world, c) for c in pts) or "앓는 이"
    if method == "drug":
        facts.append(f"{josa(name, '이/가')} 약재를 달아 첩을 지어 주었다. {who}에게 하루 세 번 달여 먹이라고 일렀다.")
    elif method == "needle":
        facts.append(f"{josa(name, '이/가')} 가는 침을 꺼내 손목과 정수리 언저리에 꽂고 쑥뜸을 떴다.")
    elif method == "surgery":
        facts.append(f"{josa(name, '이/가')} 마비산을 술에 타서 먹이자, 이내 정신이 아득해졌다.")
        facts.append("깨어나 보니 환부는 이미 째어 씻기고 꿰매어져 있었다. 아픔이 거짓말처럼 덜했다.")
        world.add_chronicle("화타에게 마비산을 먹고 치료를 받았다.")
    elif aid == "v_doc_charm":
        facts.append("누런 옷을 입은 도인이 부적을 태운 재를 물에 타 주며, 지은 죄를 뉘우치면 낫는다고 했다.")
        if world.date >= calendar.to_ord(184, 2, 5):
            facts.append("관아 사람들이 태평도의 무리를 눈에 불을 켜고 찾는 때다. 누가 보았을까 등골이 서늘했다.")
            world.log_event("taiping_charm", [p["id"]], ["플레이어가 태평도의 부적 물을 받음"], visibility="private")
    else:
        facts.append("무당이 방울을 흔들며 밤새 굿을 했다. 앓는 이는 그 소리에 잠을 이루지 못했다.")
    if quack and method != "charm":
        facts.append("의원은 자신만만했지만, 어쩐지 말이 앞뒤가 맞지 않았다.")
    world.advance_parts(1)
    _end(world)
    return {"scene_type": "visit", "facts": facts, "focus_npc": h["id"]}


# ------------------------------------------------------------ 바깥에서 부르는 것들

def intro(world):
    t = world.visit["type"]
    return {"match": _match_intro, "wedding": _wedding_intro, "birth": _birth_intro, "funeral": _funeral_intro,
            "obituary": _obituary_intro, "doctor": _doctor_intro}[t](world)


def visit_candidates(world):
    t = world.visit["type"]
    raw = {"match": _match_candidates, "wedding": _wedding_candidates, "birth": _birth_candidates,
           "funeral": _funeral_candidates, "obituary": _obituary_candidates, "doctor": _doctor_candidates}[t](world)
    return [{"id": i, "label": l, "hint": {"match": "혼담", "wedding": "혼례", "birth": "해산", "funeral": "장례",
                                           "obituary": "부고", "doctor": "의원"}[t]} for i, l in raw]


def visit_resolve(world, aid):
    t = world.visit["type"]
    return {"match": _match_resolve, "wedding": _wedding_resolve, "birth": _birth_resolve, "funeral": _funeral_resolve,
            "obituary": _obituary_resolve, "doctor": _doctor_resolve}[t](world, aid)


def _end(world):
    world.visit = None
    world.phase = "world"


def world_candidates(world):
    ensure(world)
    p = world.player
    out = []
    sick = _sick_ones(world)
    if sick and p.get("location") in REGIONS and world.date - world.flags.get("doc_refused", -99) >= 10:
        # 약값이 없어 돌아선 뒤 곧바로 또 의원을 모셔 오는 되풀이를 막는다
        worst = max(sick, key=lambda c: (c.get("illness") or {}).get("sev", 20))
        who = "내 병" if worst["id"] == p["id"] else f"{_title(world, worst)}의 병"
        if worst["id"] == p["id"] and not worst.get("illness"):
            wd = next((w_ for w_ in p.get("wounds", []) if not w_.get("healed") and w_["sev"] == "깊음"), None)
            who = ("덧난 " if wd and wd["infected"] else "") + (wd["name"] if wd else "상처")
        urgent = (worst.get("illness") or {}).get("sev", 0) >= 50
        out.append({"id": "life_urgent_doctor" if urgent else "life_doctor",
                    "label": f"{josa(who, '을/를')} 보이러 고을 의원을 찾는다", "hint": "의원에게 보인다"})
    wife, husband = _couple(world)
    if wife and wife.get("pregnant") and wife["pregnant"]["due"] - world.date <= 75 and not wife["pregnant"]["midwife"] \
            and wife.get("location") == p.get("location") and p["wealth"] >= 300:
        out.append({"id": "life_midwife", "label": "솜씨 좋은 산파를 미리 불러 둔다 (300전)", "hint": "해산에 대비한다"})
    sp = world.characters.get(p.get("spouse")) if p.get("spouse") else None
    # 점검: '아내와 오붓하게 하루를 보낸다'가 혼인한 뒤 거의 매 장면에 떴다 — 함께 보낸 지 열흘이 안 됐으면 띄우지 않는다
    if sp and sp["alive"] and sp.get("location") == p.get("location") and not world.talking_to             and world.date - p.get("spouse_day", -10 ** 6) >= 10:
        out.append({"id": "life_spouse", "label": f"{josa('아내' if sp['gender'] == 'female' else '남편', '과/와')} 오붓하게 하루를 보낸다",
                    "hint": "하루. 부부의 정이 깊어진다"})
    out += raise_candidates(world)
    if not p.get("spouse") and adult(world, p) and world.age_of(p["id"]) >= 17 and not ensure(world).get("wedding") \
            and not p.get("mourning_until", -1) >= world.date and p["wealth"] >= 100:
        out.append({"id": "life_seek_match", "label": "매파를 불러 혼처를 알아봐 달라고 한다 (100전)", "hint": "혼담"})
    from engine import life_b
    out += life_b.world_candidates(world)
    return out


def world_action(world, aid):
    p = world.player
    rng = world.rng
    facts = []
    if aid.startswith("life_cm:") or aid == "life_concubine":
        from engine import life_b
        return life_b.world_action(world, aid)
    if aid in ("life_doctor", "life_urgent_doctor"):
        h = healer_of(world, p["location"])
        world.visit = _doctor_visit(world, h)
        world.visit["intro_done"] = True  # 진맥 문장이 한 장면에 두 번 붙던 것 (game.choose가 다시 붙이지 않게)
        world.rel(p["id"], h["id"])["met"] = True
        world.phase = "visit"
        world.advance_parts(1)
        far = h.get("location") not in (None, p["location"])
        lead = (f"이웃 {REGIONS[h['location']]['name']}까지 사람을 보내 {josa(world.display_name(h['id']), '을/를')} 모셔 왔다."
                if far and h.get("location") in REGIONS else f"{josa(world.display_name(h['id']), '을/를')} 모셔 왔다.")
        return {"scene_type": "visit", "facts": [lead] + _doctor_intro(world), "focus_npc": h["id"]}
    if aid == "life_midwife":
        wife, _ = _couple(world)
        p["wealth"] -= 300
        wife["pregnant"]["midwife"] = True
        facts.append("이웃 마을에서 아이를 수백은 받았다는 산파 할멈을 찾아가 미리 삯을 치르고 해산 날 와 달라고 했다.")
        world.advance_parts(1)
        return {"scene_type": "routine", "facts": facts}
    if aid == "life_spouse":
        world.player["spouse_day"] = world.date
        from engine.simulation import pass_days
        sp = world.characters[p["spouse"]]
        pass_days(world, 1)
        from engine import urges
        urges.satisfy(world, "lust", 40)  # 아내(남편)와 보내는 밤
        world.adjust(sp["id"], p["id"], affection=rng.randrange(3, 8), trust=2)
        world.adjust(p["id"], sp["id"], affection=3)
        facts.append(rng.choice([f"{josa(sp['name'], '와/과')} 함께 장에 나가 머리꽂이 하나를 사 주었다.",
                                 f"{josa(sp['name'], '와/과')} 툇마루에 나란히 앉아 저무는 해를 보았다.",
                                 f"{josa(sp['name'], '이/가')} 끓여 준 국을 먹으며 오랜만에 실컷 웃었다."]))
        return {"scene_type": "routine", "facts": facts, "focus_npc": sp["id"]}
    if aid.startswith("life_raise:"):
        _, cid, kind = aid.split(":")
        facts += _raise(world, int(cid), kind)
        return {"scene_type": "time_skip" if kind != "정" else "routine", "facts": facts, "focus_npc": int(cid)}
    if aid == "life_seek_match":
        p["wealth"] -= 100
        v = _make_match(world)
        if not v:
            return {"scene_type": "routine", "facts": ["매파는 지금은 맞는 혼처가 없다며 기다려 보라고 했다."]}
        world.rel(p["id"], v["npc"]).update({"met": True, "seen": True})  # 당신이 직접 불러 만난 매파다
        v["why"] = "당신이 청한 대로 며칠 동안 이 집 저 집을 알아보았다"
        v["day"] = world.date
        v["intro_done"] = True
        world.visit = v
        world.phase = "visit"
        world.advance_parts(1)
        world.rel(p["id"], v["npc"])["met"] = True
        return {"scene_type": "visit", "facts": ["매파에게 100전을 쥐여 주고 혼처를 알아봐 달라고 했다. 며칠 뒤 매파가 다시 찾아왔다."]
                + _match_intro(world), "focus_npc": v["npc"]}
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


def rumor_line(world):
    """주막에서 듣는 이름난 의원 이야기 (식구가 앓고 있을 때 귀에 잘 들어온다)."""
    rng = world.rng
    if not _sick_ones(world, all_sick=True) and rng.random() > 0.15:
        return None
    ht = next((c for c in world.characters.values() if c.get("key") == "huatuo" and c["alive"]), None)
    zj = next((c for c in world.characters.values() if c.get("key") == "zhangji" and c["alive"]), None)
    opts = []
    if ht:
        loc = ht.get("location") or (ht.get("traveling") or {}).get("dest")
        if loc in REGIONS:
            opts.append(f"패국 사람 화타라는 신의가 요즘 {REGIONS[loc]['name']} 쪽을 돌며 병자를 고친다더라. 배를 갈라 병을 꺼낸다나.")
    if zj and zj.get("location") in REGIONS:
        opts.append(f"남양의 장중경이라는 의원이 상한을 귀신같이 다스린다더라.")
    return rng.choice(opts) if opts else None


# ------------------------------------------------------------ 화면용

def body_lines(world):
    """몸 상태 (숫자 없이 겉모습으로)."""
    p = world.player
    ensure(world)
    out = list(p["injuries"])
    if p.get("illness"):
        out.insert(0, illness_text(p))
    out += p.get("sequelae", [])
    if p.get("pregnant"):
        left = p["pregnant"]["due"] - world.date
        if p["pregnant"].get("told"):
            out.append("배가 많이 불렀다" if left < 90 else "홑몸이 아니다")
    if p.get("hunger", 0) >= 3:
        out.append("굶주려 기운이 없다")
    return out


def summary_line(world):
    p = world.player
    ensure(world)
    bits = []
    sp = world.characters.get(p.get("spouse")) if p.get("spouse") else None
    if sp and sp["alive"]:
        bits.append(f"{'아내' if sp['gender'] == 'female' else '남편'} {sp['name']}")
    kids = [world.characters[c] for c in p.get("children", []) if c in world.characters and world.characters[c]["alive"]]
    sons = sum(1 for k in kids if k["gender"] == "male")
    daughters = len(kids) - sons
    if sons:
        bits.append(f"아들 {sons}")
    if daughters:
        bits.append(f"딸 {daughters}")
    ccs = [c for c in p.get("concubines", []) if c in world.characters and world.characters[c]["alive"]]
    if ccs:
        bits.append(f"첩 {len(ccs)}")
    w_ = ensure(world).get("wedding")
    if w_ and w_["spouse"] in world.characters:
        bits.append(f"{josa(world.characters[w_['spouse']]['name'], '와/과')} 혼약")
    return " · ".join(bits)


def _mood_words(world, c):
    r = world.rel(c["id"], world.player_id)
    a = r["affection"]
    if r["resentment"] >= 25:
        return "원망이 서려 있다"
    if a >= 55:
        return "다정하다"
    if a >= 20:
        return "무난하다"
    if a >= -10:
        return "데면데면하다"
    return "차갑다"


def household_view(world):
    p = world.player
    ensure(world)
    fam = []
    order = {"아내": 0, "남편": 0, "아들": 1, "딸": 1, "아버지": 2, "어머니": 2}
    for c in sorted(_kin(world), key=lambda c: (order.get(_title(world, c), 3), c["birth"])):
        note = []
        if c["alive"]:
            age = world.age_of(c["id"]) + 1
            if _title(world, c) in ("아들", "딸"):
                note.append(f"{age}살" + (f", 아명 {c['nick']}" if c.get("nick") and age <= 8 else "") + (", 첩의 소생" if c.get("seo") else ""))
                if c.get("spouse") in world.characters:
                    note.append(f"{josa(world.characters[c['spouse']]['name'], '과/와')} 혼인함")
            if c.get("illness"):
                note.append(illness_text(c) if c.get("location") == p.get("location") else "앓고 있다는 기별이 왔다")
            if c.get("pregnant") and c["pregnant"].get("told"):
                note.append("홑몸이 아니다")
            if c.get("location") and c.get("location") != p.get("location"):
                note.append(f"{REGIONS[c['location']]['name']}에 있음" if c["location"] in REGIONS else "")
            if _title(world, c) in ("아내", "남편") or (_title(world, c) in ("아들", "딸") and age >= 8):
                note.append(_mood_words(world, c))
            fam.append({"rel": _title(world, c), "name": c["name"] + (" (아직 이름을 짓지 않음)" if c.get("unnamed") else ""),
                        "note": " — ".join(x for x in note if x), "alive": True})
        else:
            fam.append({"rel": _title(world, c), "name": c["name"] if not c.get("unnamed") else "이름도 짓지 못한 아이",
                        "note": (c.get("death_cause") or "세상을 떠남"), "alive": False})
    body = body_lines(world)
    out = {"family": fam, "body": body}
    if p.get("mourning_until", -1) >= world.date:
        out["mourning"] = "상중(喪中)이다"
    w_ = ensure(world).get("wedding")
    if w_ and w_["spouse"] in world.characters:
        out["wedding"] = f"{josa(world.characters[w_['spouse']]['name'], '와/과')}의 혼례: {calendar.format_date(w_['date'], True).split(' (')[0]}"
    return out


def epilogue(world):
    """주인공이 죽은 뒤: 남긴 재산과 식구들이 어찌 되었는지 (이야기로만)."""
    p = world.player
    kids = [world.characters[c] for c in p.get("children", []) if c in world.characters and world.characters[c]["alive"]]
    sons = [k for k in kids if k["gender"] == "male"]
    sp = world.characters.get(p.get("spouse")) if p.get("spouse") else None
    land = sum(L["mu"] for L in p.get("land", {}).values())
    lines = []
    assets = f"돈 {p['wealth']:,}전" + (f"과 밭 {land}무" if land else "")
    if sons:
        names = ", ".join(s["name"] for s in sons)
        if len(sons) > 1:
            lines.append(f"남긴 {josa(assets, '은/는')} 아들 {josa(names, '이/가')} 나누어 가졌다.")
        else:
            lines.append(f"남긴 {josa(assets, '은/는')} 아들 {josa(names, '이/가')} 이었다.")
        if any(s.get("seo") for s in sons) and any(not s.get("seo") for s in sons):
            lines.append("본처 소생과 첩 소생 사이에 몫을 두고 말이 많았다. 그 다툼은 오래 갔다.")
        young = [s for s in sons if not adult(world, s)]
        if young:
            lines.append("아이들이 어려, 한동안은 친척 어른이 살림을 맡게 되었다. 그 손이 깨끗할지는 아무도 모른다.")
    elif kids:
        lines.append(f"아들이 없어, 남긴 {josa(assets, '은/는')} 딸 {kids[0]['name']}에게 돌아갔다.")
    elif sp and sp["alive"]:
        lines.append(f"남긴 {josa(assets, '은/는')} {'아내' if sp['gender'] == 'female' else '남편'} {sp['name']}의 몫이 되었다.")
    else:
        bros = _brothers(world)
        if bros:
            lines.append(f"남긴 {josa(assets, '은/는')} {_title(world, bros[0])} {josa(bros[0]['name'], '이/가')} 거두었다.")
        elif p["wealth"] or land:
            lines.append(f"이을 사람이 없어, 남긴 {josa(assets, '은/는')} 친척과 관아가 나누어 가졌다.")
    if sp and sp["alive"] and sp["gender"] == "female":
        lines.append(f"{josa(sp['name'], '은/는')} 소복을 입고 오래도록 무덤을 찾았다.")
    if p.get("debts") or any(d["borrower"] == p["id"] for d in world.debts):
        lines.append("갚지 못한 빚은 남은 식구들의 몫이 되었다.")
    world.log_event("epilogue", [p["id"]], lines, visibility="private")
    return lines
