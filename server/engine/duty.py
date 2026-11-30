"""현의 병졸 신세 — 이름만 병졸이 아니라, 매인 몸이다.

- 위로 현위(縣尉, 고을의 도적·치안을 맡은 관원)가 있고, 바로 위에 십장(什長)이 있다. 같은 십(什)의 동료 병졸 셋은 이름 있는 사람이다.
- 당번: 순라를 돌고, 성문을 지키고, 아전의 심부름을 한다. 쉬는 날에만 제 일을 한다.
  그래서 석 달 두문불출 수련, 밭갈이, 열흘 품팔이 같은 건 말미(휴가)를 받아야 한다.
- 말미 없이 고을을 떠나면 탈영이다 (고향 관아에 이름이 오른다).
- 달마다 관아에서 쌀과 몇 푼을 내준다.
- 옥에 갇혔다 풀려나면 당번 명부에서 빠진다. 현위에게 빌어야 다시 선다.
"""

from engine import calendar
from engine.world import clamp, josa

SOLDIER = "현의 병졸"
PAY = 150


def _p(world):
    return world.player


def is_soldier(world):
    p = _p(world)
    return p.get("occupation") == SOLDIER and not p.get("army")


def on_leave(world):
    D = _p(world).get("duty") or {}
    return world.date <= D.get("leave_until", -1)


def suspended(world):
    D = _p(world).get("duty") or {}
    return world.date <= D.get("suspended_until", -1)


def _mk(world, role, occupation, age_lo, age_hi):
    from engine.creation import make_npc
    p = _p(world)
    c = make_npc(world, gender="male", age=world.rng.randrange(age_lo, age_hi), family_type="군인", role=role,
                 location=p["home"], occupation=occupation, importance=2)
    c["attributes"]["무력"] = clamp(c["attributes"]["무력"] + world.rng.randrange(5, 20), 30, 75)
    return c


def ensure(world):
    """병졸이 되면 상관과 동료가 생긴다 (옛 저장에서도 처음 부를 때 만든다)."""
    p = _p(world)
    if not is_soldier(world):
        return None
    D = p.get("duty")
    if D and D.get("chief") in world.characters:
        return D
    from engine import offices as OF
    home = p["home"]
    wei = OF.holder(world, "hyeonwi", home)
    if not wei:
        wei = _mk(world, "관원", "현위", 32, 50)
        OF.appoint(world, wei["id"], "hyeonwi", home, appointer="조정", quiet=True)
    chief = _mk(world, "병졸", "십장", 30, 45)
    mates = [_mk(world, "병졸", SOLDIER, 18, 35) for _ in range(3)]
    for c in [chief] + mates:
        r = world.rel(p["id"], c["id"])
        r.update({"met": True, "knows_name": True})
        if "동료" not in r["types"]:
            r["types"].append("동료")
        world.rel(c["id"], p["id"]).update({"met": True, "knows_name": True})
    world.rel(p["id"], wei["id"]).update({"met": True, "knows_name": True})
    D = {"chief": chief["id"], "mates": [m["id"] for m in mates], "wei": wei["id"], "since": world.date,
         "leave_until": -1, "suspended_until": -1, "warned": 0, "pay_month": None, "begs": 0}
    p["duty"] = D
    return D


def _nm(world, cid):
    return world.characters[cid]["name"]


def context_line(world):
    """AI에게 알릴 처지 (숫자 없이)."""
    if not is_soldier(world):
        return ""
    D = ensure(world)
    mates = ", ".join(_nm(world, m) for m in D["mates"] if world.characters[m]["alive"])
    s = (f"현의 병졸이다. 현위 {_nm(world, D['wei'])} 아래, 십장 {_nm(world, D['chief'])}의 십(什)에 속하고 동료 병졸은 {mates}. "
         "매인 몸이라 당번(순라·성문 지키기·아전 심부름) 사이에만 제 일을 한다. 관아 사람들과 같이 일하는 사이다.")
    if on_leave(world):
        s += " 지금은 말미(휴가)를 받아 몸이 비어 있다."
    if suspended(world):
        s += " 옥에서 풀려난 뒤 당번 명부에서 빠져 있다 (다시 서려면 현위에게 빌어야 한다)."
    return s


# ------------------------------------------------------------ 날마다

def daily(world, day):
    p = _p(world)
    if not is_soldier(world) or world.phase in ("childhood", "none", "dead"):
        return
    D = ensure(world)
    from engine import calendar
    y, m, d = calendar.from_ord(day)
    if d == 1 and D.get("pay_month") != (y, m) and not suspended(world) and p.get("location") == p["home"]:
        D["pay_month"] = (y, m)
        p["wealth"] += PAY  # 달마다 관아에서 내주는 쌀과 몇 푼
    # 말미 없이 고을을 떠났다 → 탈영
    if p.get("location") != p["home"] and not on_leave(world) and world.phase == "world":
        p["occupation"] = None
        p["duty"] = None
        from engine import wanted
        wanted.post(world, "탈영", p["home"], reach=0, case_id=None)
        world.witnessed.append({"text": "말미도 받지 않고 고을을 떠났으니, 이제는 탈영병이다. 고향 관아의 명부에서 이름 옆에 붉은 줄이 그어졌을 것이다.",
                                "raw": True})
        world.add_chronicle("말미 없이 고을을 떠나 탈영병이 되었다.")


# ------------------------------------------------------------ 고르기

LONG = ("keep:", "trainM90", "trainS90", "trainM180", "trainS180", "wait365", "farm_")
NEEDS_LEAVE = ("trainM10", "trainS10", "work1", "work10")


def adjust(world, cands):
    """매인 몸에 맞게 선택지를 고친다."""
    if not is_soldier(world):
        return cands
    leave = on_leave(world)
    out = []
    for c in cands:
        i = c["id"]
        if i.startswith(LONG):
            continue
        if not leave and i.startswith(NEEDS_LEAVE):
            continue
        if i.startswith("travel:") and not leave:
            c = dict(c, hint=c["hint"] + " 말미 없이 고을을 떠나면 탈영이다.")
        if i == "wait30" and not suspended(world):
            c = dict(c, label="한 달 동안 당번을 서며 지낸다", hint="한 달이 흐른다. 큰일이 생기면 멈춘다.")
        out.append(c)
    return out


def candidates(world):
    p = _p(world)
    if not is_soldier(world) or world.phase != "world" or world.talking_to or p.get("location") != p["home"]:
        return []
    D = ensure(world)
    chief = _nm(world, D["chief"])
    if suspended(world):
        return [{"id": "duty_beg", "label": f"현위 {josa(_nm(world, D['wei']), '을/를')} 찾아가 다시 당번에 서게 해 달라고 빈다", "hint": "매인 몸으로 돌아간다"}]
    out = []
    bribe = world.flags.get("duty_bribe")
    if bribe and world.date - bribe["day"] <= 3:
        out.append({"id": "duty_take", "label": f"건넨 {bribe['amount']}전을 받고 눈감아 준다", "hint": "뒷돈. 들키면 곤장"})
        out.append({"id": "duty_refuse", "label": f"뒷돈을 물리치고 십장 {chief}에게 알린다", "hint": ""})
    out.append({"id": "duty_patrol", "label": f"십장 {josa(chief, '을/를')} 따라 순라를 돈다", "hint": "사흘. 당번"})
    out.append({"id": "duty_gate", "label": "성문을 지키며 드나드는 사람을 살핀다", "hint": "사흘. 당번"})
    if not on_leave(world):
        out.append({"id": "duty_spare", "label": "당번 없는 날마다 틈틈이 창을 잡는다", "hint": "열흘. 당번을 서며 짬짬이"})
        if world.date - D.get("asked_leave", -10 ** 6) >= 30:
            out.append({"id": "duty_leave", "label": f"십장 {chief}에게 말미를 청한다", "hint": "허락받으면 보름쯤 몸이 빈다"})
    if p["wealth"] >= 20:
        out.append({"id": "duty_drink", "label": "당번을 마치고 동료들과 술잔을 기울인다", "hint": "20전"})
    return out


def resolve(world, aid):
    from engine.simulation import pass_days
    p = _p(world)
    rng = world.rng
    D = ensure(world)
    if not D:
        return {"scene_type": "routine", "facts": ["이제 병졸이 아니었다."]}
    chief = world.characters[D["chief"]]
    cn = chief["name"]
    mates = [world.characters[m] for m in D["mates"] if world.characters[m]["alive"]]
    mate = rng.choice(mates) if mates else chief
    if aid == "duty_patrol":
        days = pass_days(world, 3)
        r = rng.random()
        facts = [f"{calendar.days_words(days)} 동안 십장 {josa(cn, '을/를')} 따라 창을 메고 골목과 저잣거리를 돌았다."]
        if r < 0.25:
            from engine import towns
            if towns._won_fight(world, 40):
                world.adjust(chief["id"], p["id"], respect=6, affection=3)
                p["wealth"] += 30
                facts.append("장터에서 남의 전대를 낚아채 달아나는 좀도둑을 골목 끝까지 쫓아가 덮쳤다. 십장이 어깨를 두드렸고, 관아에서 30전이 나왔다.")
            else:
                facts.append("장터에서 좀도둑을 쫓았지만 골목 어귀에서 놓쳤다. 십장이 혀를 찼다.")
        elif r < 0.45:
            amt = rng.choice([50, 80, 120])
            world.flags["duty_bribe"] = {"day": world.date, "amount": amt}
            facts.append(f"순라 끝 무렵, 주막 뒤에서 소금 자루를 부리던 장사치가 당신 소매에 {amt}전을 슬쩍 밀어 넣으며 눈을 찡긋했다. 관염이 아닌 소금이었다.")
        elif r < 0.65:
            facts.append("주막 앞에서 술 취한 장정 둘이 멱살을 잡고 있었다. 창대로 떼어 놓고 한 놈을 관아 마당에 하룻밤 묶어 두었다.")
        else:
            world.adjust(mate["id"], p["id"], affection=2)
            facts.append(f"큰일은 없었다. 동료 {josa(mate['name'], '은/는')} 걷는 내내 저잣거리 과부 이야기며 녹봉 이야기로 투덜거렸다.")
        return {"scene_type": "routine", "facts": facts}
    if aid == "duty_gate":
        days = pass_days(world, 3)
        r = rng.random()
        facts = [f"{calendar.days_words(days)} 동안 성문 곁에 서서 드나드는 수레와 사람을 살폈다."]
        if r < 0.3:
            amt = rng.choice([30, 50])
            world.flags["duty_bribe"] = {"day": world.date, "amount": amt}
            facts.append(f"짐을 가득 실은 수레꾼이 짐을 풀어 보이기 싫다며 {amt}전을 내밀었다.")
        elif r < 0.5:
            facts.append("기주 쪽에서 온 유민들이 성문 밖에 몰려 앉았다. 현위의 명으로 성문을 반쯤 닫아걸었다. 아이 우는 소리가 해 질 녘까지 들렸다.")
        else:
            facts.append(f"하품 나는 사흘이었다. 해가 기울면 동료 {josa(mate['name'], '와/과')} 성벽에 기대어 바람을 피했다.")
        return {"scene_type": "routine", "facts": facts}
    if aid == "duty_spare":
        p["_train_mult"] = 0.5  # 당번 사이사이라 매달린 만큼은 못 는다
        from engine import actions
        res = actions.train(world, "무예", 10)
        facts = ["당번을 서는 틈틈이, 쉬는 날이면 새벽 마당에서 창을 잡았다."] + res["facts"][1:]
        return {"scene_type": "routine", "facts": facts}
    if aid == "duty_leave":
        D["asked_leave"] = world.date
        world.advance_parts(1)
        r = world.rel(chief["id"], p["id"])
        if rng.random() < 0.45 + r["affection"] / 100 + r["respect"] / 100:
            D["leave_until"] = world.date + 15
            return {"scene_type": "routine", "facts": [f"십장 {josa(cn, '은/는')} 턱을 쓰다듬더니 보름을 주었다. '보름 뒤 아침 순라에 안 보이면 그땐 모른다.'"]}
        return {"scene_type": "routine", "facts": [f"십장 {josa(cn, '은/는')} 고개를 저었다. '요즘 같은 때에 말미라니. 황건 놈들 소문 못 들었나.'"]}
    if aid == "duty_drink":
        p["wealth"] -= 20
        world.advance_parts(2)
        for m in mates:
            world.adjust(m["id"], p["id"], affection=4)
            world.rel(p["id"], m["id"])["last_talk"] = {"date": world.date, "kind": "duty_drink", "text": "당번을 마치고 함께 술잔을 기울였다"}
        return {"scene_type": "routine", "facts": [f"당번을 마치고 동료들과 주막 구석에 둘러앉았다. {josa(mate['name'], '이/가')} 십장 흉내를 내자 다들 웃음을 터뜨렸다."],
                "focus_npc": mate["id"]}
    if aid in ("duty_take", "duty_refuse"):
        b = world.flags.pop("duty_bribe", None) or {"amount": 0}
        world.advance_parts(1)
        if aid == "duty_take":
            p["wealth"] += b["amount"]
            if rng.random() < 0.15:
                from engine import crime
                crime._beat(world, 8, 15)
                world.adjust(chief["id"], p["id"], respect=-10, trust=-15)
                return {"scene_type": "routine", "facts": [f"{b['amount']}전을 받아 챙겼다. 그러나 사흘 뒤 일이 들통났다. 관아 마당에서 곤장을 맞았고, 받은 돈은 고스란히 빼앗겼다."]}
            return {"scene_type": "routine", "facts": [f"{b['amount']}전을 품에 넣고 못 본 척했다. 다들 이렇게 사는 거라고, 동료들도 그랬다."]}
        world.adjust(chief["id"], p["id"], respect=6, trust=6)
        return {"scene_type": "routine", "facts": [f"돈을 물리치고 십장 {cn}에게 알렸다. 십장은 당신을 한참 보더니 '고지식한 놈'이라며 웃었다."]}
    if aid == "duty_beg":
        world.advance_parts(1)
        D["begs"] = D.get("begs", 0) + 1
        wei = world.characters[D["wei"]]
        if rng.random() < 0.45:
            D["suspended_until"] = -1
            return {"scene_type": "routine", "facts": [f"현위 {josa(wei['name'], '은/는')} 한참 말이 없다가, 다음은 없다며 명부에 이름을 다시 올리게 했다."]}
        if D["begs"] >= 2:
            p["occupation"] = None
            p["duty"] = None
            world.add_chronicle("병졸 명부에서 이름이 지워졌다.")
            return {"scene_type": "routine", "facts": [f"현위 {josa(wei['name'], '은/는')} 끝내 고개를 저었다. 옥에 들어갔던 자를 창 들려 세울 수는 없다고 했다. 병졸 명부에서 이름이 지워졌다."]}
        return {"scene_type": "routine", "facts": [f"현위 {josa(wei['name'], '은/는')} 대꾸도 없이 붓만 놀렸다. 문밖으로 물러날 수밖에 없었다."]}
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


def after_release(world):
    """옥에서 풀려난 병졸은 당번 명부에서 빠진다. 붙일 글을 돌려준다."""
    world.flags["released_day"] = world.date
    if not is_soldier(world):
        return ""
    D = ensure(world)
    D["suspended_until"] = world.date + 60
    return "당번 명부에서 당신 이름이 빠져 있었다. 동료들은 눈을 피했다."
