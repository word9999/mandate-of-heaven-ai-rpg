"""2단계: 세계 시뮬레이션.

플레이어가 보지 않는 곳에서도 NPC가 하루하루 살아간다.
돈을 벌고 쓰고, 병들고, 사람을 사귀고, 다투고, 혼인하고, 아이를 낳고, 떠나고,
황건이나 의용군에 들어가고, 플레이어를 찾아오기도 한다.

계산을 아끼기 위해 중요도에 따라 주기를 나눈다.
- 중요도 1 (가족, 역사 인물): 매일
- 중요도 2 (동네 사람): 3일마다
- 중요도 3 (스쳐 간 사람): 7일마다
"""

from data import appearance as A
from data.regions import REGIONS, travel_days
from engine import calendar
from engine.world import clamp

DAILY_INCOME = {"농민": 22, "호족": 110, "군인": 26, "상인": 40, "명문": 24, "고아": 12}
LIVING_COST = {"농민": 18, "호족": 80, "군인": 21, "상인": 30, "명문": 22, "고아": 10}

LOAN_REASONS = [
    ("아이가 열병이 나서 약값이 필요하다", True),
    ("빚쟁이에게 쫓기고 있다", True),
    ("봄에 뿌릴 씨앗 살 돈이 없다", True),
    ("관아에 바칠 세금이 모자란다", True),
    ("장사 밑천을 날려 다시 시작해야 한다", True),
]
LIE_REASONS = ["노름판에서 잃은 돈을 메워야 한다", "술값으로 진 외상을 갚아야 한다", "남몰래 만나는 사람에게 줄 선물을 사야 한다"]

D184 = lambda m, d=1: calendar.to_ord(184, m, d)  # noqa: E731


# ------------------------------------------------------------ 준비

def _pick_drive(rng, ch):
    p = ch["personality"]
    if ch.get("key") in ("liubei",):
        return "출세"
    if ch.get("key") in ("guanyu", "zhangfei"):
        return "의협"
    if ch.get("key") == "zhangjue":
        return "신앙"
    w = {
        "재물": 10 + (25 if ch.get("role") in ("상인", "주막 주인") or ch["family_type"] == "상인" else 0),
        "가족": 10 + (20 if ch.get("family", {}).get("of_player") else 0),
        "출세": 5 + max(0, p["야망"] - 50),
        "생존": 8 + (20 if ch["family_type"] == "고아" else 0),
        "평온": 15 + max(0, 50 - p["대담"]) // 2,
        "의협": 3 + max(0, p["대담"] - 55) + max(0, p["도덕"] - 60),
        "신앙": 4 + (10 if p["도덕"] < 45 else 0),
    }
    total = sum(w.values())
    r = rng.random() * total
    for k, v in w.items():
        r -= v
        if r <= 0:
            return k
    return "평온"


def ensure_npc(world, ch):
    if "drive" not in ch:
        ch["drive"] = _pick_drive(world.rng, ch)
    ch.setdefault("spouse", None)
    ch.setdefault("children", [])
    ch.setdefault("traveling", None)
    ch.setdefault("last_visit", -10 ** 6)
    ch.setdefault("poor_days", 0)
    ch.setdefault("faction_since", None)
    ch.setdefault("away", None)


def _age(world, ch):
    return calendar.years_between(ch["birth"], world.date)


# ------------------------------------------------------------ 사건 기록 (누가 알게 되는가)

def world_event(world, etype, participants, text, region, visibility="public", cause=""):
    """사건을 기록하고, 플레이어가 그 자리에 있었으면 '목격', 아니면 그 고을의 '소문'으로 보낸다."""
    ev = world.log_event(etype, participants, [text], cause=cause, visibility=visibility, region=region)
    if visibility != "public":
        return ev
    p = world.player
    here = region and p.get("location") == region and not world.flags.get("player_traveling")
    if here:
        world.witnessed.append(ev["id"])
    elif region:
        pool = world.gossip.setdefault(region, [])
        pool.append(ev["id"])
        del pool[:-30]
    return ev


# ------------------------------------------------------------ 하루

def simulate_day(world, day):
    world.date = day
    _scheduled(world, day)
    from engine import breaking
    breaking.daily(world)
    from engine import economy, life, crime
    economy.daily(world, day)
    life.daily(world, day)
    crime.daily(world, day)
    if calendar.from_ord(day)[2] == 1:
        from engine import looks
        looks.monthly(world)
    for ch in list(world.characters.values()):
        if ch["id"] == world.player_id or not ch["alive"]:
            continue
        ensure_npc(world, ch)
        imp = ch.get("importance", 3)
        step = 1 if imp <= 1 else (3 if imp == 2 else 7)
        if (day + ch["id"]) % step:
            continue
        _npc_tick(world, ch, step)
    _repay_check(world)
    from engine import military, battle, siege, intrigue
    military.daily(world)
    siege.daily(world)
    intrigue.daily(world)
    battle.check_engagement(world)
    from engine import death
    death.sweep(world)  # 8단계: 그날 죽은 사람의 기록
    from engine import urges
    urges.daily(world, day)  # 특성이 끄는 충동과 정의감
    from engine import towns
    towns.daily(world, day)  # 약속된 돈 등
    from engine import aftermath
    from engine import renown
    renown.daily(world, day)  # 이름이 난 곳: 동경하는 젊은이, 원한 품은 눈길
    aftermath.daily(world, day)  # 큰 죄 뒤: 피해자가 피하고, 동네가 수군대고, 식구가 알아채고, 끝내 고하거나 떠난다
    from engine import growth
    growth.rust_check(world, day)  # 창칼을 오래 놓으면 손이 굳는다
    from engine import letters
    letters.daily(world, day)  # 고향에서 오는 편지, 돌아온 고향
    from engine import duty
    duty.daily(world, day)  # 병졸: 달봉, 말미 없이 떠나면 탈영
    from engine import civil
    civil.daily(world, day)  # 문관: 한 달마다 공과 세월을 셈해 한 칸씩 오른다
    from engine import edicts
    edicts.daily(world, day)  # 조정의 조서: 포상·출병·소환·토벌
    from engine import stratagem
    stratagem.daily(world, day)  # 전쟁 모략 편지: 볼모 편지·먹칠한 편지·거짓 항복
    from engine import crossroads
    crossroads.daily(world, day)  # 역사의 갈림길: 큰 사건 앞의 조짐과 끼어들 자리


MINOR_VISITS = ("help", "loan", "match", "child_match", "concubine", "land_sale")


def _wave_off(world):
    """하던 일을 멈추지 않고 자잘한 손님을 돌려보낸다. 한 줄로 기록해 두었다가 그 일이 끝날 때 보여 준다."""
    v = world.visit
    world.visit = None
    c = world.characters.get(v.get("npc"))
    busy = world.flags.get("busy") or "하던 일"
    if not c:
        return
    nm = world.display_name(c["id"])
    w = world.who(c["id"]) if not world.rel(world.player_id, c["id"]).get("seen") else ""
    nm = f"{w} {nm}" if w else nm
    from engine.world import josa
    t = v["type"]
    if t == "help":
        text = f"{josa(nm, '이/가')} 일손을 빌리러 왔으나, {busy}에 매달려 있던 터라 정중히 돌려보냈다."
        world.adjust(c["id"], world.player_id, affection=-2)
    elif t == "loan":
        text = f"{josa(nm, '이/가')} 돈을 꾸러 왔으나, 형편이 여의치 않다며 돌려보냈다."
        world.adjust(c["id"], world.player_id, affection=-3)
    elif t in ("match", "child_match", "concubine"):
        text = f"{josa(nm, '이/가')} 혼담을 들고 찾아왔으나, 지금은 {busy}에 매달려 있으니 나중에 보자며 돌려보냈다."
    else:
        text = f"{josa(nm, '이/가')} 땅 이야기를 꺼내러 왔으나, 나중에 보자며 돌려보냈다."
    world.flags.setdefault("busy_log", []).append(text)


def pass_days(world, n, traveling=False):
    """플레이어의 시간이 n일 흐른다. 누가 찾아오면(방문) 그날 멈춘다. 실제로 흐른 날 수를 돌려준다."""
    catch_up(world)
    world.flags["player_traveling"] = traveling
    start = world.date
    start_phase = world.phase
    passed = 0
    ill0 = (world.player.get("illness") or {}).get("since")
    world.flags.pop("fell_ill", None)
    for i in range(n):
        day = start + i + 1
        simulate_day(world, day)
        world.last_sim = day
        passed += 1
        ill = world.player.get("illness")
        if ill and ill.get("since") != ill0 and not traveling and world.phase == "world":  # 새로 앓기 시작했다 (앓던 병이 낫고 다른 병이 든 것도)
            world.flags["fell_ill"] = day  # 몸에 탈이 났다 — 일·수련을 이어 가지 않고 여기서 멈춘다 (병을 보일지 플레이어가 고른다)
            break
        if world.visit and not traveling and world.flags.get("busy") and world.visit.get("type") in MINOR_VISITS \
                and not (world.characters.get(world.visit.get("npc")) or {}).get("family", {}).get("of_player"):  # 식구는 멈추고 본다
            _wave_off(world)  # 오래 하는 일(수련 등) 중의 자잘한 손님은 멈추지 않고 돌려보낸다
        boil = world.flags.get("urge_boil")
        if boil and boil.get("day", 0) > start and not traveling:
            break  # 눌러 두었던 끌림이 터졌다 — 플레이어가 골라야 한다
        if (world.visit and not traveling) or world.pending_battle or world.pending_siege or world.pending_sack \
                or world.phase in ("captive", "dead", "arrest", "aftercrime", "edict", "strat", "fork") or (world.phase == "jail" and start_phase != "jail") \
                or (world.flags.get("breaking") and not traveling) or (world.flags.get("history_here") and not traveling):
            break
    world.flags.pop("history_here", None)
    world.part = 0
    world.flags["player_traveling"] = False
    return passed


def catch_up(world):
    """짧은 행동으로 하루가 넘어갔을 때 밀린 날을 계산한다."""
    target = world.date
    part = world.part
    while world.last_sim < target:
        day = world.last_sim + 1
        simulate_day(world, day)
        world.last_sim = day
    world.date = target
    world.part = part


# ------------------------------------------------------------ 정해진 흐름 (1단계 소식과 맞물리는 연의의 흐름)

def _key(world, key):
    for ch in world.characters.values():
        if ch.get("key") == key:
            return ch
    return None


def _scheduled(world, day):
    from engine import history
    history.check(world, day)
    # 원정 나간 의용군의 생사
    for c in world.characters.values():
        if c["alive"] and c.get("away") and c["away"]["why"] == "의용군 원정" and not c.get("historical"):
            if world.rng.random() < 0.0015:
                _die(world, c, "의용군 원정 중 전사", region="takgun",
                     text=f"원정 나간 {{p:{c['id']}|이/가}} 싸움터에서 죽었다는 소식이 고을에 전해졌다.")
    # 광종 토벌 무렵 거록의 황건
    if D184(10, 25) <= day <= D184(12, 30):
        for c in world.characters.values():
            if c["alive"] and c.get("faction") == "황건" and c["location"] == "georok" and world.rng.random() < 0.004:
                _die(world, c, "관군의 황건 토벌 때 죽음", region="georok",
                     text=f"황건에 들었던 {{p:{c['id']}|이/가}} 관군의 토벌에 휩쓸려 죽었다는 말이 돈다.")


# ------------------------------------------------------------ NPC 하루치

def _npc_tick(world, ch, days):
    tr = ch.get("traveling")
    if tr:
        if world.date >= tr["arrive"]:
            ch["location"] = tr["dest"]
            ch["traveling"] = None
        else:
            return
    if ch["location"] is None:
        return
    _economy(world, ch, days)
    if _health(world, ch, days):
        return
    for k in ch["emotions"]:
        ch["emotions"][k] = int(ch["emotions"][k] * 0.9)

    rng = world.rng
    # 한 번에 큰일은 하나만
    for fn in (_approach_player, _join_faction, _romance, _crime, _travel, _socialize):
        if fn(world, ch, days, rng):
            break


def _economy(world, ch, days):
    ft = ch["family_type"]
    if ch.get("away"):
        return
    inc = DAILY_INCOME.get(ft, 15) * world.rng.uniform(0.6, 1.25)
    if ch["health"] < 40:
        inc *= 0.3
    region = world.regions.get(ch["location"], {})
    if region.get("security", 50) < 35:
        inc *= 0.7
    cost = LIVING_COST.get(ft, 15)
    from engine import economy
    inc, cost = economy.npc_adjust(world, ch, inc, cost)
    ch["wealth"] = int(ch["wealth"] + (inc - cost) * days)
    # 살다 보면 생기는 목돈 나갈 일
    if world.rng.random() < 0.004 * days:
        loss = world.rng.randrange(150, 900) * (3 if ft == "호족" else 1)
        why = world.rng.choice(["집안에 초상이 나서", "소가 병들어 죽어서", "관아의 부역을 돈으로 대신하느라",
                                "지붕이 무너져", "빚 보증을 잘못 서서", "도둑을 맞아"])
        ch["wealth"] -= loss
        ch["need"] = why
        world.log_event("hardship", [ch["id"]], [f"{{p:{ch['id']}|이/가}} {why} 목돈을 잃었다"],
                        visibility="private", region=ch["location"])
    if ch["wealth"] < 0:
        ch["wealth"] = 0
        ch["poor_days"] += days
    else:
        ch["poor_days"] = max(0, ch["poor_days"] - days)


def _health(world, ch, days):
    rng = world.rng
    age = _age(world, ch)
    if not world.immortal and not ch.get("historical"):
        yearly = 0.004 if age < 40 else 0.012 if age < 50 else 0.03 if age < 60 else 0.07 if age < 70 else 0.15
        if rng.random() < yearly * days / 360:
            _die(world, ch, "늙고 병들어 세상을 떠났다" if age >= 55 else "갑작스러운 병으로 세상을 떠났다")
            return True
    if not ch.get("sick") and rng.random() < 0.0006 * days:
        ch["sick"] = True
        ch["health"] = clamp(ch["health"] - rng.randrange(15, 40), 0, 100)
        A.change_current(ch["appearance"], "expression", "핼쑥하고 지친 얼굴", "병을 앓음", world.date_text(False))
        if ch.get("importance", 3) <= 2:
            # 역사 인물(천자·황후·중상시…)이 앓는 것은 저잣거리 사람이 '그 자리에서 볼' 일이 아니다. 이 병으로 죽지도 않으니 알리지 않는다
            world_event(world, "illness", [ch["id"]], f"{{p:{ch['id']}|이/가}} 병으로 앓아누웠다.", ch["location"],
                        visibility="private" if ch.get("historical") or ch.get("office") else "public")
    if ch.get("sick"):
        # 역사 인물은 아무 까닭 없는 병으로 죽지 않는다 (역사 사건·싸움·암살·플레이어의 손으로는 죽을 수 있다)
        # 역사 인물은 이 병으로 죽지 않으니 끝없이 앓지도 않게 (189년 낙양에 막 들어온 동탁이 '핼쑥하고 지친 얼굴'로 있던 것)
        step = rng.randrange(-1, 3) if ch.get("historical") else rng.randrange(-2, 3)
        ch["health"] = clamp(ch["health"] + step * days, 15 if ch.get("historical") else 0, 100)
        if ch["health"] >= 75:
            ch["sick"] = False
            A.change_current(ch["appearance"], "expression", "평온한 얼굴", "병이 나음", world.date_text(False))
    else:
        ch["health"] = clamp(ch["health"] + days, 0, 95)
    if ch["health"] <= 0:
        _die(world, ch, "병을 이기지 못하고 세상을 떠났다")
        return True
    # 출산
    if (ch["gender"] == "female" and ch.get("spouse") and ch["spouse"] != world.player_id and 17 <= age <= 42
            and world.characters.get(ch["spouse"], {}).get("alive") and rng.random() < 0.0013 * days):
        _birth(world, ch)
    return False


def _die(world, ch, cause, region=None, text=None):
    """cause는 기록용, text는 사람들에게 퍼지는 말('{p:id|이/가} ...' 형식)."""
    ch["alive"] = False
    ch["death_cause"] = cause
    where = region or ch["location"]
    ch["location"] = None
    ch["traveling"] = None
    if ch.get("spouse") and ch["spouse"] in world.characters:
        world.characters[ch["spouse"]]["spouse"] = None
        world.characters[ch["spouse"]]["widowed"] = ch["id"]
    text = text or f"{{p:{ch['id']}|이/가}} {cause}."
    world_event(world, "death", [ch["id"]], text, where, cause=cause)
    from engine import life
    life.on_npc_death(world, ch)


def _birth(world, mother):
    from engine.creation import make_npc
    father = world.characters[mother["spouse"]]
    g = world.rng.choice(["male", "female"])
    child = make_npc(world, gender=g, age=0, family_type=father["family_type"], role="아이",
                     location=mother["location"], home=mother["location"], surname=father["name"][0],
                     importance=min(father.get("importance", 3), mother.get("importance", 3)) + 1)
    child["birth"] = world.date
    child["title"] = "갓난아이"
    child["wealth"] = 0
    for parent in (father, mother):
        parent.setdefault("children", []).append(child["id"])
        world.rel(parent["id"], child["id"]).update({"met": True, "knows_name": True, "types": ["자식"], "affection": 60})
    world_event(world, "birth", [mother["id"], father["id"], child["id"]],
                f"{{p:{father['id']}|와/과}} {{p:{mother['id']}}} 사이에 {'아들' if g == 'male' else '딸'}이 태어났다.",
                mother["location"])


# ------------------------------------------------------------ 큰일들

def _present_others(world, ch):
    return [c for c in world.characters.values()
            if c["alive"] and c["id"] not in (ch["id"], world.player_id) and c["location"] == ch["location"]
            and not c.get("traveling") and c.get("accessible", True)]


def _socialize(world, ch, days, rng):
    if rng.random() > clamp(0.25 * ch["personality"]["사교"] / 50 * days, 0, 0.9):
        return False
    others = _present_others(world, ch)
    if not others:
        return False
    o = rng.choice(others)
    a1, a2 = _age(world, ch), _age(world, o)
    if (a1 < 16) != (a2 < 16) or abs(a1 - a2) > 20 or min(a1, a2) < 5:  # 갓난아이와 '부쩍 가까워져 어울려 다니던' 것
        return False  # 나이가 너무 다르면 '벗'이 되어 어울려 다니지 않는다
    if ch["gender"] != o["gender"] and min(a1, a2) >= 12:
        return False  # 한나라에서 남의 집 남녀가 '벗'으로 어울려 다니지 않는다 (홀어머니와 중상시가 벗이 되는 식의 소문이 났다)
    high = lambda c: bool(c.get("historical") or c.get("office"))
    if high(ch) != high(o):
        return False  # 천자·대신과 저잣거리 길손은 어울릴 일이 없다
    pa, pb = ch["personality"], o["personality"]
    diff = sum(abs(pa[k] - pb[k]) for k in pa) / len(pa)
    delta = int((40 - diff) / 8 + rng.randrange(-3, 4))
    if "오만" in ch["traits"] or "오만" in o["traits"]:
        delta -= 1
    world.adjust(ch["id"], o["id"], affection=delta, trust=1 if delta > 0 else 0)
    world.adjust(o["id"], ch["id"], affection=delta, trust=1 if delta > 0 else 0)
    r1, r2 = world.rel(ch["id"], o["id"]), world.rel(o["id"], ch["id"])
    r1["met"] = r2["met"] = r1["knows_name"] = r2["knows_name"] = True
    if delta <= -5 and rng.random() < 0.4:
        world.adjust(ch["id"], o["id"], resentment=6)
        world.adjust(o["id"], ch["id"], resentment=6)
        world_event(world, "quarrel", [ch["id"], o["id"]],
                    f"{{p:{ch['id']}|와/과}} {{p:{o['id']}|이/가}} 저잣거리에서 언성을 높이며 다퉜다.", ch["location"])
    elif r1["affection"] >= 40 and r2["affection"] >= 40 and "벗" not in r1["types"]:
        r1["types"].append("벗")
        r2["types"].append("벗")
        notable = min(ch.get("importance", 3), o.get("importance", 3)) <= 1
        # 모르는 사람 둘이 친해진 일은 주인공 귀에 들어올 까닭이 없다 (장면마다 '아무개와 아무개가 가까워졌다'가 쌓이던 것)
        rk = world.relationships
        known = any((rk.get(f"{world.player_id}>{c['id']}") or {}).get("met") or c.get("family", {}).get("of_player")
                    for c in (ch, o))
        world_event(world, "friendship", [ch["id"], o["id"]],
                    f"{{p:{ch['id']}|와/과}} {{p:{o['id']}|이/가}} 요즘 부쩍 가까워져 자주 어울려 다닌다.", ch["location"],
                    visibility="public" if notable and known else "private")
    return True


def _eligible(world, c):
    return (c["alive"] and not c.get("spouse") and not c.get("historical") and not c.get("betrothed")
            and 16 <= _age(world, c) <= 40)


def _romance(world, ch, days, rng):
    if not _eligible(world, ch) or rng.random() > 0.05 * days:
        return False
    cands = [o for o in _present_others(world, ch)
             if o["gender"] != ch["gender"] and _eligible(world, o) and o["name"][0] != ch["name"][0]]
    if not cands:
        return False
    o = rng.choice(cands)
    a, b = world.rel(ch["id"], o["id"]), world.rel(o["id"], ch["id"])
    if a["affection"] >= 35 and b["affection"] >= 30 and rng.random() < 0.35:
        ch["spouse"], o["spouse"] = o["id"], ch["id"]
        for r in (a, b):
            r["types"] = [t for t in r["types"] if t != "벗"] + ["부부"]
            r["affection"] = clamp(r["affection"] + 15, -100, 100)
        husband, wife = (ch, o) if ch["gender"] == "male" else (o, ch)
        wife["location"] = husband["location"]
        world_event(world, "marriage", [husband["id"], wife["id"]],
                    f"{{p:{husband['id']}|이/가}} {{p:{wife['id']}|을/를}} 아내로 맞아들였다. 조촐한 혼례에 동네 사람들이 모여 술잔을 기울였다.",
                    husband["location"])
    else:
        world.adjust(ch["id"], o["id"], affection=rng.randrange(1, 5))
        world.adjust(o["id"], ch["id"], affection=rng.randrange(0, 4))
    return True


def _crime(world, ch, days, rng):
    if ch.get("office") or ch.get("historical") or ch.get("army") or ch.get("family", {}).get("of_player") or _age(world, ch) < 15 \
            or ch["personality"]["도덕"] >= 35 or ch["poor_days"] < 10 or rng.random() > 0.03 * days:
        return False  # 역사 인물(소황문 건석 등)은 좀도둑질을 하지 않는다. 주인공의 식구도 화면 밖에서 도둑질하다 끌려가지 않는다
    p = world.player
    victims = [o for o in _present_others(world, ch) if o["wealth"] > 100 and _age(world, o) >= 15]
    target_player = (p.get("location") == ch["location"] and p["wealth"] > 100
                     and not world.flags.get("player_traveling") and rng.random() < 0.3
                     and world.date - world.flags.get("player_robbed", -999) > 90)  # 한 장면에 '숨겨 둔 돈이 없어졌다'가 세 번씩 나오던 것
    if target_player:
        world.flags["player_robbed"] = world.date
    caught = rng.random() < 0.25
    if target_player:
        stolen = min(p["wealth"] // 5, rng.randrange(50, 300))
        p["wealth"] -= stolen
        ch["wealth"] += stolen
        world.log_event("theft", [ch["id"], p["id"]], [f"{{p:{ch['id']}|이/가}} 플레이어의 돈 {stolen}전을 몰래 훔쳤다"],
                        cause="가난에 쫓김", visibility="secret", region=ch["location"])
        world.witnessed.append({"text": f"집에 돌아와 보니 숨겨 둔 돈 {stolen}전이 없어져 있었다. 누군가 손을 댄 것이 분명하다."})
        return True
    if not victims:
        return False
    v = rng.choice(victims)
    stolen = min(v["wealth"] // 4, rng.randrange(30, 200))
    v["wealth"] -= stolen
    ch["wealth"] += stolen
    if caught:
        world.adjust(v["id"], ch["id"], resentment=30, affection=-30)
        world_event(world, "theft", [ch["id"], v["id"]],
                    f"{{p:{ch['id']}|이/가}} {{p:{v['id']}}}의 집에서 돈을 훔치다 들켜 관아에 끌려갔다.", ch["location"])
        ch["health"] = clamp(ch["health"] - 20, 1, 100)
    else:
        world.log_event("theft", [ch["id"], v["id"]], [f"{{p:{ch['id']}|이/가}} {{p:{v['id']}}}의 돈을 몰래 훔쳤다"],
                        visibility="secret", region=ch["location"])
        world_event(world, "theft_rumor", [v["id"]], f"{{p:{v['id']}}}의 집에 도둑이 들었다. 누구 짓인지는 아무도 모른다.", ch["location"])
    return True


def _travel(world, ch, days, rng):
    if ch.get("historical") or ch.get("office") or ch.get("army") or ch.get("household") \
            or ch.get("family", {}).get("of_player") or _age(world, ch) < 15:  # 주인공의 식구, 아이(갓난아이가 혼자 피난 가던 것)는 혼자 집을 떠나지 않는다
        return False
    loc = ch["location"]
    region = REGIONS.get(loc)
    if not region:
        return False
    dest = None
    sec = world.regions[loc]["security"]
    if sec < 35 and rng.random() < 0.01 * days:
        dest = max(region["neighbors"], key=lambda r: world.regions[r]["security"])
        why = "난리를 피해"
    elif ch["drive"] == "재물" and ch.get("role") == "상인" and rng.random() < 0.015 * days:
        dest = rng.choice(list(region["neighbors"]))
        why = "장사하러"
    elif loc != ch.get("home") and ch.get("home") in REGIONS and rng.random() < 0.02 * days:
        dest = ch["home"]
        why = "고향으로"
    if not dest or dest == loc:
        return False
    d = travel_days(loc, dest) or 3
    ch["traveling"] = {"dest": dest, "arrive": world.date + d, "from": loc}
    ch["location"] = None
    if ch.get("importance", 3) <= 2:
        world_event(world, "travel", [ch["id"]],
                    f"{{p:{ch['id']}|이/가}} {why} {REGIONS[dest]['name']} 쪽으로 길을 떠났다.", loc)
    return True


def _join_faction(world, ch, days, rng):
    if ch.get("faction") or ch.get("historical") or ch.get("office") or ch.get("army") \
            or ch.get("family", {}).get("of_player"):  # 한집 식구가 황건에 들어간 걸 '소문'으로 듣지 않는다
        return False
    if ch.get("household") and ch.get("gender") == "female":
        return False  # 한집에 사는 아내·첩·며느리가 황건이나 의용군에 들어가 집을 떠나지는 않는다
    age = _age(world, ch)
    if not 15 <= age <= 50:
        return False
    loc = ch["location"]
    d = world.date
    p = ch["personality"]
    # 의용군 (탁군, 방이 붙은 뒤부터 출정 전까지)
    if (loc == "takgun" and D184(3, 6) <= d < D184(5, 5) and ch["gender"] == "male"
            and (p["대담"] > 55 or ch["drive"] in ("의협", "출세")) and rng.random() < 0.006 * days):
        ch["faction"] = "탁현 의용군"
        ch["faction_since"] = d
        from engine import military as M
        va = next((x for x in M.armies_at(world, loc, "탁현 의용군")), None)
        if va:
            M.join(world, ch["id"], va["id"], appointer="유비의 모병")
        world_event(world, "join", [ch["id"]], f"{{p:{ch['id']}|이/가}} 의용군에 이름을 올렸다고 한다.", loc)
        return True
    # 황건
    sec = world.regions[loc]["security"]
    if D184(2, 5) <= d <= D184(11, 30) and (sec < 45 or ch["poor_days"] > 20):
        tempt = (p["도덕"] < 45) + (ch["drive"] == "신앙") * 2 + (ch["poor_days"] > 20)
        if tempt and rng.random() < 0.002 * tempt * days:
            ch["faction"] = "황건"
            ch["faction_since"] = d
            cur = ch["appearance"]["current"]
            A.change_current(ch["appearance"], "clothing", cur.get("clothing", "") + ", 머리에 누런 두건", "황건에 가담",
                             world.date_text(False))
            world_event(world, "join", [ch["id"]],
                        f"{{p:{ch['id']}|이/가}} 누런 두건을 두르고 황건의 무리에 들어갔다는 말이 돈다.", loc)
            if loc not in ("georok", "yeongcheon") and rng.random() < 0.5:
                dest = min(("georok", "yeongcheon"), key=lambda r: travel_days(loc, r) or 99)
                dd = travel_days(loc, dest)
                if dd:
                    ch["traveling"] = {"dest": dest, "arrive": d + dd, "from": loc}
                    ch["location"] = None
            return True
    return False


# ------------------------------------------------------------ 플레이어를 찾아옴

def _may_confront(world, ch):
    """원한을 품고 몸소 '앞을 가로막으러' 올 만한 사람인가. 군웅·귀인·벼슬아치는 저잣거리 시비를 하러 오지 않는다
    (군주 원소가 씩씩거리며 길을 막고 '주먹을 쥔다' 선택지가 나오던 것). 그런 이의 원한은 다른 길(퇴짜·내침·모함)로 돌아온다."""
    from engine import actions, military as M
    a = M.army_of(world, ch["id"])
    if a and a.get("commander") == ch["id"] and a.get("troops", 0) >= 500:
        return False
    return actions.standing(world, ch) - actions.standing(world, world.player) < 2 and actions.standing(world, ch) < 3


def _approach_player(world, ch, days, rng):
    if world.visit or world.phase != "world" or world.flags.get("player_traveling") or world.pending_battle:
        return False
    p = world.player
    if p.get("location") != ch["location"] or world.talking_to:
        return False
    if world.date - ch.get("last_visit", -10 ** 6) < 30:
        return False
    r = world.rel(ch["id"], p["id"])
    if not r["met"]:
        return False
    if (ch.get("shaken") or {}).get("by") == p["id"]:
        return False  # 몹쓸 짓을 당한 사람은 제 발로 찾아오지 않는다 (피한다)
    if ch.get("held"):
        return False  # 옥에 갇힌 사람은 찾아올 수 없다
    seen = ch.setdefault("visit_log", {})

    def cooled(kind, gap):
        # 같은 사람이 같은 일로 다시 찾아오기까지 (거절당한 부탁은 훨씬 오래, 매몰차게 내쳤으면 다시는 안 온다)
        if kind == "loan" and ch.get("loan_refused_cold"):
            return False
        return world.date - seen.get(kind, -10 ** 6) >= gap * (3 if kind == "loan" and ch.get("loan_refused") else 1)
    family = bool(ch.get("family", {}).get("of_player"))
    # 얻어맞았거나 원한·두려움이 있는 사람은 아무렇지 않게 부탁하러(돈·일·초대) 오지 않는다
    sour = r["resentment"] >= 15 or r["fear"] >= 25 or world.date - ch.get("hurt_by_player", -10 ** 6) < 180
    debt_to_player = next((d for d in world.debts if d["borrower"] == ch["id"] and d["lender"] == p["id"]), None)
    visit = None
    if debt_to_player and ch["wealth"] >= debt_to_player["amount"] and ch["personality"]["도덕"] >= 40 and rng.random() < 0.15 * days:
        visit = {"type": "repay", "amount": debt_to_player["amount"]}
    elif r["resentment"] >= 25 and r["fear"] < 30 and cooled("grudge", 60) and _may_confront(world, ch) and rng.random() < 0.03 * days:
        visit = {"type": "grudge"}  # 겁먹은 사람은 따지러 오지 못한다
    elif (ch.get("faction") in ("탁현 의용군", "황건") and ch.get("faction_since") and world.date - ch["faction_since"] < 25
          and not p.get("army")  # 이미 군에 몸담은 사람(관군 병졸 등)을 다른 무리로 꾀러 오지 않는다
          and r["affection"] >= 10 and not sour and p.get("faction") != ch["faction"] and cooled("invite", 60) and rng.random() < 0.06 * days):
        visit = {"type": "invite", "faction": ch["faction"]}
    elif (not family and not ch.get("historical") and ch["wealth"] < LIVING_COST.get(ch["family_type"], 15) * 10 and r["affection"] >= 5
          and p["wealth"] >= 150 and not debt_to_player and not sour and cooled("loan", 120) and rng.random() < 0.03 * days):
        amount = int(min(p["wealth"] // 3, rng.randrange(100, 600)) // 10 * 10)
        honest = ch["personality"]["도덕"] >= 40 or rng.random() < 0.5
        if honest and ch.get("need"):
            reason = f"{ch['need']} 살림이 기울었다"
        else:
            reason = rng.choice(LOAN_REASONS)[0]
        true_reason = reason if honest else rng.choice(LIE_REASONS)
        visit = {"type": "loan", "amount": max(50, amount), "reason": reason, "true_reason": true_reason}
    elif not family and not ch.get("historical") and r["affection"] >= 10 and ch["drive"] in ("재물", "가족", "평온") and not sour and cooled("help", 90) and rng.random() < 0.005 * days:
        visit = {"type": "help", "pay": int(rng.randrange(60, 220) // 10 * 10)}  # 한집 식구는 '찾아와' 부탁하지 않는다
    if not visit:
        return False
    seen[visit["type"]] = world.date
    visit.update({"npc": ch["id"], "asked": False, "day": world.date})
    world.visit = visit
    ch["last_visit"] = world.date
    return True


def _repay_check(world):
    """빚 기한이 지났는데 못 갚으면 서로 마음이 상한다."""
    for d in list(world.debts):
        if world.date < d["due"] or d.get("overdue") or d["lender"] is None:
            continue
        d["overdue"] = True
        b = world.characters.get(d["borrower"])
        if not b or not b["alive"]:
            continue
        world.adjust(d["lender"], d["borrower"], trust=-10)
        if d["lender"] == world.player_id:
            world.adjust(d["borrower"], d["lender"], fear=5)
