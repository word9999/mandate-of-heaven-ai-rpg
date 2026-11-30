"""5단계 마무리: 자녀의 혼처(정략혼), 첩, NPC 상처 회복.

- 자녀가 혼기가 차면 부모(플레이어)가 혼처를 정한다. 자식의 뜻을 묻지 않으면 원망이 남는다. 높은 집안과 맺으면 집안의 이름이 오른다.
- 넉넉한 남자 주인공은 첩을 들일 수 있다. 본처의 마음이 상하고, 처첩 사이에 다툼이 생기며, 첩의 소생(서자)은 적자와 다투게 될 수 있다.
- 미성년자는 혼담·첩의 대상이 될 수 없다 (life.adult / life.can_wed를 거친다).
- NPC가 입은 상처도 시간이 지나면 아문다.
"""

from data import appearance as A
from data.life_data import BRIDE_PRICE, MATCH_FAMILY, FAMILY_RANK
from data.regions import REGIONS
from engine import calendar
from engine.world import clamp, josa

VISIT_TYPES = ("child_match", "concubine")


def _life():
    from engine import life
    return life


def ensure(world):
    L = _life().ensure(world)
    L.setdefault("child_weddings", [])
    world.player.setdefault("concubines", [])
    return L


def concubines(world):
    p = world.player
    return [world.characters[c] for c in p.get("concubines", []) if c in world.characters and world.characters[c]["alive"]]


# ------------------------------------------------------------ 달마다

def monthly(world):
    L = ensure(world)
    rng = world.rng
    p = world.player
    _heal_npcs(world)
    if not p["alive"]:
        return
    # 혼기 찬 자녀에게 혼담이 들어온다
    for kid in _marriageable_kids(world):
        if kid.get("location") == p.get("location") and rng.random() < 0.15 and not any(q.get("kid") == kid["id"] for q in L["queue"]):
            v = _make_child_match(world, kid)
            if v:
                L["queue"].append(v)
            break
    # 처첩 사이
    wife = world.characters.get(p.get("spouse")) if p.get("spouse") else None
    for cc in concubines(world):
        _conceive(world, cc)
        if wife and wife["alive"] and wife.get("location") == cc.get("location") and rng.random() < 0.18:
            jealous = "질투심" in wife.get("traits", []) or wife["personality"]["도덕"] < 35
            world.adjust(wife["id"], cc["id"], resentment=6 if jealous else 3, affection=-5)
            world.adjust(cc["id"], wife["id"], fear=4, resentment=3)
            world.adjust(wife["id"], p["id"], affection=-2)
            if cc.get("location") == p.get("location"):
                world.witnessed.append({"text": rng.choice([
                    f"안채에서 {josa(_name(world, wife), '이/가')} {_name(world, cc)}에게 언성을 높이는 소리가 들렸다. 그릇 깨지는 소리가 뒤따랐다.",
                    f"{josa(_name(world, cc), '이/가')} 부엌 뒤에서 혼자 우는 것을 보았다. 무슨 일이냐 물어도 고개만 저었다.",
                    f"{josa(_name(world, wife), '은/는')} 요즘 당신과 겸상을 하지 않는다."])})
            if jealous and cc.get("pregnant") and rng.random() < 0.08:
                cc["pregnant"] = None
                world.log_event("miscarriage_secret", [wife["id"], cc["id"]],
                                [f"[진실] {{p:{cc['id']}|이/가}} 아이를 잃었다. {{p:{wife['id']}|이/가}} 준 탕약 때문이었다"],
                                visibility="secret", source="가족")
                if cc.get("location") == p.get("location"):
                    world.witnessed.append({"text": f"{josa(_name(world, cc), '이/가')} 밤새 배를 움켜쥐고 앓더니, 배 속의 아이를 잃었다. 누구도 까닭을 말하지 않았다."})


def daily(world):
    """첩의 회임과 해산, 정해 둔 자녀 혼례."""
    L = ensure(world)
    p = world.player
    for cc in concubines(world):
        pg = cc.get("pregnant")
        if not pg or pg.get("secret"):
            continue
        if not pg.get("told") and world.date - pg["since"] >= 50:
            pg["told"] = True
            world.witnessed.append({"text": f"{josa(_name(world, cc), '이/가')} 아이를 가졌다고 한다."})
        if world.date >= pg["due"]:
            before = set(p.get("children", []))
            _life()._give_birth(world, cc, p)
            for kid in p.get("children", []):
                if kid not in before and kid in world.characters:
                    world.characters[kid]["seo"] = True  # 첩의 소생
    for wd in list(L["child_weddings"]):
        if world.date >= wd["date"]:
            L["child_weddings"].remove(wd)
            _child_wedding(world, wd)


def _name(world, c):
    return world.display_name(c["id"])


# ------------------------------------------------------------ 자녀의 혼처

def _marriageable_kids(world):
    life = _life()
    p = world.player
    out = []
    for cid in p.get("children", []):
        k = world.characters.get(cid)
        if not k or not k["alive"] or k.get("spouse") or k.get("betrothed") or not life.adult(world, k):
            continue
        if world.age_of(cid) < (16 if k["gender"] == "female" else 18):
            continue
        out.append(k)
    return out


def _make_child_match(world, kid, higher=False, exclude=None):
    life = _life()
    rng = world.rng
    p = world.player
    rid = kid.get("location") or p.get("location")
    want = "female" if kid["gender"] == "male" else "male"
    base = p.get("family_type", "농민")
    fams = MATCH_FAMILY.get(base, ["농민"])
    if higher:
        rank = FAMILY_RANK.get(base, 1)
        fams = [f for f, r in FAMILY_RANK.items() if r == min(4, rank + 1)] or fams
    pool = [c for c in world.characters.values()
            if c["alive"] and c.get("location") == rid and c["gender"] == want and not c.get("historical")
            and c["id"] != exclude and life.can_wed(world, kid, c) and c.get("family_type") in fams
            and 16 <= world.age_of(c["id"]) <= 26 and c.get("role") not in ("매파", "현리", "태수", "의원")]
    if pool and not higher:
        cand = rng.choice(pool)
    else:
        from engine.creation import make_npc
        ft = rng.choice(fams)
        age = rng.randrange(16, 21) if want == "female" else rng.randrange(18, 26)
        cand = make_npc(world, gender=want, age=age, family_type=ft, role="이웃", location=rid, importance=2)
        cand["birth"] = world.date - (age * 360 + rng.randrange(0, 300))
        cand["title"] = f"{ft} 집안의 {'딸' if want == 'female' else '아들'}"
        cand["occupation"] = cand["title"]
    if not life.can_wed(world, kid, cand):
        return None  # 미성년자 등은 엔진에서 막힌다
    price = life.rough_price(BRIDE_PRICE.get(cand.get("family_type") if kid["gender"] == "male" else base, 1500) * rng.uniform(0.8, 1.2))
    mm = life._matchmaker(world, rid)
    return {"type": "child_match", "npc": mm["id"], "kid": kid["id"], "cand": cand["id"], "price": price, "where": rid,
            "not_before": world.date, "asked": False, "higher": higher}


def _cm_intro(world):
    v = world.visit
    kid = world.characters[v["kid"]]
    c = world.characters[v["cand"]]
    mm = world.display_name(v["npc"])
    who = f"{c.get('family_type', '농민')} 집안의 {'딸' if c['gender'] == 'female' else '아들'}"
    rel = kid.get("family", {}).get("of_player", "자식")
    lines = [f"{josa(mm, '이/가')} 찾아와, {rel} {kid['name']}의 혼처가 났다고 했다.",
             f"{who}로, 올해 {world.age_of(c['id']) + 1}살. 매파의 말로는 {_life()._cand_words(world, c)}고 한다."]
    if kid["gender"] == "male":
        lines.append(f"그 집에서는 예물로 {v['price']:,}전쯤을 바란다고 한다.")
    else:
        lines.append(f"신랑 집에서 예물을 보내오겠지만, 딸을 보내려면 혼수로 {v['price'] // 2:,}전쯤은 들 것이다.")
    if v.get("higher"):
        lines.append("우리보다 격이 높은 집안이다. 성사되면 고을에서 집안의 이름이 달라질 것이다.")
    return lines


def _cm_candidates(world):
    v = world.visit
    kid = world.characters[v["kid"]]
    cost = v["price"] if kid["gender"] == "male" else v["price"] // 2
    out = [("v_cm_yes", f"혼담을 받아들인다 ({'예물' if kid['gender'] == 'male' else '혼수'} {cost:,}전)")]
    if not v.get("asked"):
        out.append(("v_cm_ask", f"{kid['name']}의 마음부터 물어본다"))
    if not v.get("higher"):
        out.append(("v_cm_higher", "더 격이 높은 집안과 맺어 보라고 한다"))
    out.append(("v_cm_other", "다른 혼처를 알아봐 달라고 한다"))
    out.append(("v_cm_no", "아직 보낼(들일) 때가 아니라며 돌려보낸다"))
    return out


def _cm_resolve(world, aid):
    life = _life()
    v = world.visit
    rng = world.rng
    p = world.player
    kid = world.characters[v["kid"]]
    c = world.characters[v["cand"]]
    mm = world.display_name(v["npc"])
    facts = []
    if aid == "v_cm_ask":
        v["asked"] = True
        lover = next((o for o in world.characters.values() if o["alive"] and "정분" in world.rel(kid["id"], o["id"])["types"]), None)
        if lover:
            v["lover"] = lover["id"]
            facts.append(f"{josa(kid['name'], '은/는')} 한참 입을 다물고 있다가, 마음에 둔 사람이 따로 있다고 털어놓았다. {lover['name']}이라 했다.")
        elif kid["personality"]["대담"] >= 60 and rng.random() < 0.4:
            facts.append(f"{josa(kid['name'], '은/는')} 얼굴도 모르는 사람과는 싫다고 버텼다.")
            v["reluctant"] = True
        else:
            facts.append(f"{josa(kid['name'], '은/는')} 고개를 숙이고, 아버님 뜻대로 하겠다고 했다." if p["gender"] == "male"
                         else f"{josa(kid['name'], '은/는')} 고개를 숙이고, 어머님 뜻대로 하겠다고 했다.")
        world.adjust(kid["id"], p["id"], affection=3)
        return {"scene_type": "visit", "facts": facts, "focus_npc": kid["id"]}
    if aid in ("v_cm_higher", "v_cm_other"):
        nv = _make_child_match(world, kid, higher=(aid == "v_cm_higher"), exclude=c["id"])
        if nv and (aid == "v_cm_other" or rng.random() < 0.6):
            v.update({"cand": nv["cand"], "price": nv["price"], "higher": nv["higher"]})
            facts.append(f"{josa(mm, '은/는')} 며칠 뒤 다른 혼처를 들고 다시 왔다.")
            facts += _cm_intro(world)[1:]
            world.advance_parts(1)
            return {"scene_type": "visit", "facts": facts, "focus_npc": v["npc"]}
        facts.append(f"{josa(mm, '은/는')} 그만한 집안에서 받아 줄지 모르겠다며 고개를 저었다.")
        return {"scene_type": "visit", "facts": facts, "focus_npc": v["npc"]}
    if aid == "v_cm_no":
        facts.append(f"{josa(mm, '은/는')} 서운한 얼굴로 돌아갔다.")
        life._end(world)
        return {"scene_type": "visit", "facts": facts}
    # 받아들임
    if not life.can_wed(world, kid, c):
        facts.append("혼사는 이루어질 수 없었다.")
        life._end(world)
        return {"scene_type": "visit", "facts": facts}
    cost = v["price"] if kid["gender"] == "male" else v["price"] // 2
    pay = min(cost, p["wealth"])
    p["wealth"] -= pay
    if pay < cost:
        world.debts.append({"lender": None, "borrower": p["id"], "amount": cost - pay, "since": world.date, "due": world.date + 360,
                            "reason_said": f"{kid['name']}의 혼사"})
        facts.append(f"모자란 {cost - pay:,}전은 빚을 내어 채웠다.")
    if v.get("lover") or v.get("reluctant"):
        world.adjust(kid["id"], p["id"], affection=-20, resentment=15)
        facts.append(f"{josa(kid['name'], '은/는')} 끝내 아무 말도 하지 않았다. 그날 밤 방에서 흐느끼는 소리가 새어 나왔다.")
        world.log_event("forced_match", [p["id"], kid["id"]], [f"{{p:{kid['id']}|은/는}} 원치 않는 혼인을 하게 되었다"], visibility="private")
    elif v.get("asked"):
        world.adjust(kid["id"], p["id"], affection=6)
    kid["betrothed"] = c["id"]
    c["betrothed"] = kid["id"]
    date = world.date + rng.randrange(20, 41)
    ensure(world)["child_weddings"].append({"kid": kid["id"], "cand": c["id"], "date": date, "higher": v.get("higher")})
    facts.append(f"혼약이 맺어졌다. 혼례는 {calendar.format_date(date, True).split(' (')[0]}로 정했다.")
    world.add_chronicle(f"{josa(kid['name'], '을/를')} {josa(c['name'], '와/과')} 혼인시키기로 했다.")
    life._end(world)
    return {"scene_type": "visit", "facts": facts, "focus_npc": kid["id"]}


def _child_wedding(world, wd):
    life = _life()
    p = world.player
    kid = world.characters.get(wd["kid"])
    c = world.characters.get(wd["cand"])
    if not kid or not c or not kid["alive"] or not c["alive"]:
        return
    kid["betrothed"] = c["betrothed"] = None
    if not life.can_wed(world, kid, c):
        return
    kid["spouse"], c["spouse"] = c["id"], kid["id"]
    for a, b in ((kid["id"], c["id"]), (c["id"], kid["id"])):
        r = world.rel(a, b)
        r.update({"met": True, "knows_name": True})
        r["types"] = [t for t in r["types"] if t != "정분"] + ["부부"]
        r["affection"] = clamp(r["affection"] + 15, -100, 100)
    if kid["gender"] == "male":
        # 며느리가 우리 집으로 들어온다
        c["location"] = kid.get("location") or p.get("location")
        c["home"] = kid.get("home") or c["location"]
        c["household"] = True
        c["importance"] = 1
        c.setdefault("family", {})["of_player"] = "며느리"
        c["title"] = "며느리"
        for a, b in ((p["id"], c["id"]), (c["id"], p["id"])):
            world.rel(a, b).update({"met": True, "knows_name": True})
            world.rel(a, b)["types"] = list(set(world.rel(a, b)["types"] + ["가족"]))
        text = f"아들 {kid['name']}의 혼례를 치렀다. 며느리 {josa(c['name'], '이/가')} 집에 들어왔다."
    else:
        # 딸은 시집으로 간다
        kid["location"] = c.get("location") or kid.get("location")
        kid["home"] = c.get("home") or kid["location"]
        kid["household"] = False
        c.setdefault("family", {})["of_player"] = "사위"
        c["title"] = "사위"
        c["importance"] = min(c.get("importance", 3), 2)
        for a, b in ((p["id"], c["id"]), (c["id"], p["id"])):
            world.rel(a, b).update({"met": True, "knows_name": True})
        text = f"딸 {josa(kid['name'], '을/를')} 시집보냈다. 가마가 멀어질 때까지 대문 앞에 서 있었다."
    if wd.get("higher"):
        rid = p.get("location") or p.get("home")
        world.flags.setdefault("fame", {}).setdefault(rid, 0)
        world.flags["fame"][rid] += 5
        text += " 격이 높은 집안과 사돈을 맺어, 고을에서 집안을 보는 눈이 달라졌다."
    life.ledger_note(world, text)
    world.add_chronicle(text)
    if p.get("location") == kid.get("location") or p.get("location") == c.get("location"):
        world.witnessed.append({"text": text})
    world.log_event("marriage", [kid["id"], c["id"]], [f"{{p:{kid['id']}|와/과}} {{p:{c['id']}|이/가}} 혼인했다"],
                    region=kid.get("location"))


# ------------------------------------------------------------ 첩

def _can_take_concubine(world):
    p = world.player
    life = _life()
    return (p["gender"] == "male" and p.get("spouse") and life.adult(world, p) and len(concubines(world)) < 2
            and (p["wealth"] >= 8000 or p.get("family_type") == "호족") and not p.get("mourning_until", -1) >= world.date)


def _make_concubine_offer(world):
    life = _life()
    rng = world.rng
    p = world.player
    rid = p["location"]
    from engine.creation import make_npc
    ft = rng.choice(["농민", "고아", "농민", "상인"])
    age = rng.randrange(16, 23)
    c = make_npc(world, gender="female", age=age, family_type=ft, role="이웃", location=rid, importance=2)
    c["birth"] = world.date - (age * 360 + rng.randrange(0, 300))
    c["title"] = "가난한 집안의 딸" if ft in ("농민", "고아") else "장사꾼 집안의 딸"
    if not life.adult(world, c):
        return None
    price = rng.randrange(25, 70) * 100
    mm = life._matchmaker(world, rid)
    return {"type": "concubine", "npc": mm["id"], "cand": c["id"], "price": price, "asked": False}


def _cc_intro(world):
    v = world.visit
    c = world.characters[v["cand"]]
    mm = world.display_name(v["npc"])
    return [f"{josa(mm, '이/가')} 목소리를 낮추어, 첩으로 들일 만한 여인이 있다고 했다.",
            f"{c['title']}로 올해 {world.age_of(c['id']) + 1}살. 집이 어려워 몸값으로 {v['price']:,}전만 주면 보내겠다고 한다.",
            "안채의 아내가 이 일을 알면 어떤 얼굴을 할지는 알 수 없다."]


def _cc_candidates(world):
    v = world.visit
    out = [("v_cc_yes", f"몸값 {v['price']:,}전을 치르고 첩으로 들인다")]
    if not v.get("asked"):
        out.append(("v_cc_wife", "아내에게 먼저 뜻을 묻는다"))
    if not v.get("looked"):
        out.append(("v_cc_look", "먼저 그 여인을 한번 본다"))
    out.append(("v_cc_no", "첩은 들이지 않겠다며 돌려보낸다"))
    return out


def _cc_resolve(world, aid):
    life = _life()
    v = world.visit
    rng = world.rng
    p = world.player
    c = world.characters[v["cand"]]
    wife = world.characters.get(p.get("spouse"))
    facts = []
    if aid == "v_cc_look":
        v["looked"] = True
        world.rel(p["id"], c["id"])["met"] = True
        world.advance_parts(1)
        return {"scene_type": "first_meeting", "facts": ["매파를 따라가 그 집 사립문 너머로 여인을 보았다."], "focus_npc": c["id"]}
    if aid == "v_cc_wife":
        v["asked"] = True
        if wife:
            jealous = "질투심" in wife.get("traits", []) or world.rel(wife["id"], p["id"])["affection"] < 20
            if jealous:
                world.adjust(wife["id"], p["id"], affection=-6)
                facts.append(f"{josa(_name(world, wife), '은/는')} 얼굴빛이 하얘지더니, 서방님 좋으실 대로 하시라고만 했다. 그 목소리가 얼음장 같았다.")
            else:
                facts.append(f"{josa(_name(world, wife), '은/는')} 한숨을 쉬고는, 집안에 손이 늘면 좋겠지요, 하고 말았다.")
                v["wife_ok"] = True
        return {"scene_type": "visit", "facts": facts, "focus_npc": wife["id"] if wife else None}
    if aid == "v_cc_no":
        facts.append("매파는 아쉬운 듯 입맛을 다시며 돌아갔다.")
        life._end(world)
        return {"scene_type": "visit", "facts": facts}
    if not life.adult(world, c) or p["wealth"] < v["price"]:
        facts.append("일은 이루어지지 않았다.")
        life._end(world)
        return {"scene_type": "visit", "facts": facts}
    p["wealth"] -= v["price"]
    p.setdefault("concubines", []).append(c["id"])
    c["household"] = True
    c["importance"] = 1
    c["location"] = p["location"]
    c["home"] = p.get("home") or p["location"]
    c.setdefault("family", {})["of_player"] = "첩"
    c["title"] = "첩"
    for a, b in ((p["id"], c["id"]), (c["id"], p["id"])):
        r = world.rel(a, b)
        r.update({"met": True, "knows_name": True})
        r["types"] = list(set(r["types"] + ["가족", "첩"]))
    world.adjust(c["id"], p["id"], fear=10, affection=rng.randrange(-5, 15))
    if wife:
        hurt = 8 if v.get("wife_ok") else (25 if "질투심" in wife.get("traits", []) else 15)
        world.adjust(wife["id"], p["id"], affection=-hurt, resentment=hurt // 2)
        world.adjust(wife["id"], c["id"], resentment=hurt // 2)
    facts.append(f"몸값을 치르고 {josa(c['name'], '을/를')} 첩으로 들였다. 조촐한 가마 하나가 뒷문으로 들어왔다.")
    if wife:
        facts.append(f"그날 저녁 {josa(_name(world, wife), '은/는')} 밥상을 물리고 일찍 방에 들었다.")
    world.add_chronicle(f"{josa(c['name'], '을/를')} 첩으로 들였다.")
    life._end(world)
    return {"scene_type": "visit", "facts": facts, "focus_npc": c["id"]}


def _conceive(world, cc):
    life = _life()
    p = world.player
    if cc.get("pregnant") or not life.adult(world, cc) or cc.get("location") != p.get("location"):
        return
    age = world.age_of(cc["id"])
    if not 16 <= age <= 40 or cc.get("postpartum", -1) > world.date or cc.get("illness"):
        return
    if world.rng.random() < (0.08 if age < 30 else 0.05):
        cc["pregnant"] = {"since": world.date, "due": world.date + world.rng.randrange(262, 282), "father": p["id"],
                          "midwife": False, "told": False}


# ------------------------------------------------------------ NPC의 상처

def _heal_npcs(world):
    """NPC가 입은 상처도 시간이 지나면 아문다 (깊은 상처일수록 오래 걸리고, 흉이 남기도 한다)."""
    rng = world.rng
    for ch in world.characters.values():
        if ch["id"] == world.player_id or not ch["alive"] or not ch.get("injuries"):
            continue
        name = ch["injuries"][0]
        deep = any(w_ in name for w_ in ("깊은", "칼자국", "창상", "성벽"))
        if rng.random() < (0.3 if deep else 0.7):
            ch["injuries"].pop(0)
            cur = ch.get("appearance", {}).get("current", {})
            if cur.get("injuries"):
                cur["injuries"] = [x for x in cur["injuries"] if x != name] if name in cur["injuries"] else cur["injuries"][1:]
            if deep and rng.random() < 0.3 and ch.get("appearance"):
                marks = ch["appearance"].setdefault("marks", [])
                if "오래된 칼자국 흉터" not in marks:
                    marks.append("오래된 칼자국 흉터")


# ------------------------------------------------------------ 바깥에서 부르는 것들

def world_candidates(world):
    ensure(world)
    out = []
    for kid in _marriageable_kids(world)[:1]:
        out.append({"id": f"life_cm:{kid['id']}", "label": f"{kid.get('family', {}).get('of_player', '자식')} {kid['name']}의 혼처를 알아본다",
                    "hint": "자녀의 혼사"})
    if _can_take_concubine(world):
        out.append({"id": "life_concubine", "label": "매파에게 첩으로 들일 여인을 알아보게 한다", "hint": "아내의 마음이 상할 수 있다"})
    return out


def world_action(world, aid):
    life = _life()
    if aid.startswith("life_cm:"):
        kid = world.characters[int(aid.split(":")[1])]
        v = _make_child_match(world, kid)
        if not v:
            return {"scene_type": "routine", "facts": ["매파는 지금은 맞는 혼처가 없다고 했다."]}
    else:
        v = _make_concubine_offer(world)
        if not v:
            return {"scene_type": "routine", "facts": ["매파는 지금은 마땅한 사람이 없다고 했다."]}
    v["day"] = world.date
    v["intro_done"] = True  # 첫머리가 두 번 붙지 않게
    world.visit = v
    world.phase = "visit"
    world.advance_parts(1)
    world.rel(world.player_id, v["npc"])["met"] = True
    return {"scene_type": "visit", "facts": ["매파를 불렀다."] + intro(world), "focus_npc": v["npc"]}


def intro(world):
    return _cm_intro(world) if world.visit["type"] == "child_match" else _cc_intro(world)


def visit_candidates(world):
    t = world.visit["type"]
    raw = _cm_candidates(world) if t == "child_match" else _cc_candidates(world)
    return [{"id": i, "label": l, "hint": "혼사" if t == "child_match" else "첩"} for i, l in raw]


def visit_resolve(world, aid):
    return _cm_resolve(world, aid) if world.visit["type"] == "child_match" else _cc_resolve(world, aid)
