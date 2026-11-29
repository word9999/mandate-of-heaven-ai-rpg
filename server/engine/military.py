"""4단계: 군대, 행군, 지휘권, 전공, 승진.

원칙
- 관직(office)과 지휘권(command)은 다르다. 지휘권은 '어느 부대에서 몇 명을 맡았는가'로 정해진다.
  사병을 거느린 평민은 관직이 없어도 군사를 부린다. 높은 관직이라도 군사가 없으면 실권이 없다.
- 군 안의 자리(둔장·군후·군사마)는 그 부대의 장수가 직접 맡긴다(벽소). 조정의 정식 관직은 조정이 임명한다.
- 전공은 기록될 뿐, 저절로 승진이 되지 않는다. 승진은 빈자리, 상관의 신뢰, 연줄, 뇌물, 시기심이 함께 정한다.
- 병력은 근거 없이 생기거나 사라지지 않는다. 늘 때(모병)와 줄 때(전사·탈영)를 기록한다.
"""

from data.regions import REGIONS, travel_days
from engine import calendar
from engine.world import clamp, josa

# 후한의 군제 (『후한서』 백관지): 군(軍) - 부(部, 교위·군사마) - 곡(曲, 군후) - 둔(屯, 둔장) - 대(隊, 대솔) - 십(什, 십장) - 오(伍, 오장)
# 그 위로 장수가 맡기는 중랑장·편장군. 한 자리에서 다음 자리로 한 칸씩만 오른다 (병졸이 공 하나로 장군이 되지 않는다)
RANKS = ["병졸", "오장", "십장", "대솔", "둔장", "군후", "군사마", "교위", "중랑장", "편장군"]
RANK_TROOPS = {"병졸": 0, "오장": 5, "십장": 10, "대솔": 50, "둔장": 100, "군후": 500, "군사마": 1000,
               "교위": 2000, "중랑장": 3000, "편장군": 5000}
RANK_MERIT = {"오장": 2, "십장": 3, "대솔": 5, "둔장": 8, "군후": 14, "군사마": 25, "교위": 40, "중랑장": 60, "편장군": 90}
RANK_DAYS = {"오장": 30, "십장": 30, "대솔": 45, "둔장": 60, "군후": 90, "군사마": 150, "교위": 240, "중랑장": 360, "편장군": 540}
# 막부의 문관 (모사): 군사를 맡지 않고 계책·문서·군량을 맡는다
STAFF = ["종사", "주부", "참군", "군사"]
STAFF_MERIT = {"주부": 6, "참군": 16, "군사": 35}
STAFF_DAYS = {"주부": 90, "참군": 180, "군사": 360}
OFFICER_RANKS = ("둔장", "군후", "군사마", "교위", "중랑장", "편장군")


def is_staff(world, cid):
    return rank_of(world, cid) in STAFF


# ------------------------------------------------------------ 부대

def new_army(world, name, faction, commander, location, troops, training=50, morale=60, food=60, route=None,
             recruiting=False, legal="정식"):
    aid = world.flags.get("next_army", 1)
    world.flags["next_army"] = aid + 1
    army = {
        "id": aid, "name": name, "faction": faction, "commander": commander, "location": location,
        "troops": troops, "training": training, "morale": morale, "food": food, "fatigue": 0,
        "status": "주둔", "route": route or [], "marching": None, "recruiting": recruiting,
        "officers": {}, "legal": legal, "created": world.date, "losses": 0, "alive": True,
    }
    world.armies.append(army)
    if commander and commander in world.characters:
        world.characters[commander]["army"] = aid
    world.log_event("army", [commander] if commander else [], [f"'{name}' {troops}명이 {REGIONS[location]['name'] if location in REGIONS else location}에 모였다"],
                    visibility="secret", region=location)
    return army


def army(world, aid):
    for a in world.armies:
        if a["id"] == aid:
            return a
    return None


def army_of(world, cid):
    ch = world.characters.get(cid)
    return army(world, ch.get("army")) if ch and ch.get("army") else None


def armies_at(world, region, faction=None):
    return [a for a in world.armies if a["alive"] and a["location"] == region and (faction is None or a["faction"] == faction)]


def set_rank(world, aid, cid, rank, appointer):
    a = army(world, aid)
    ch = world.characters[cid]
    ch["army"] = aid
    a["officers"][str(cid)] = {"rank": rank, "troops": RANK_TROOPS.get(rank, 0), "since": world.date, "appointer": appointer}
    if rank in STAFF:
        a["officers"][str(cid)]["staff"] = True
        if cid == world.player_id and "군에서 내준" in ((world.player.get("arms") or {}).get("name") or ""):
            world.player["arms"] = None  # 막부의 문관에게 창을 쥐여 주지 않는다 (모사가 낡은 창을 들고 싸우던 것)
    world.log_event("army_rank", [cid], [f"{{p:{cid}|이/가}} {a['name']}의 {rank}이 되었다 (맡긴 사람: {appointer})"],
                    visibility="private", region=a["location"])


def rank_of(world, cid):
    ch = world.characters.get(cid) or {}
    a = army(world, ch.get("army")) if ch.get("army") else None
    if not a:
        return None
    if a["commander"] == cid:
        return "장수"
    return (a["officers"].get(str(cid)) or {}).get("rank", "병졸")


def command_text(world, cid):
    """지휘권: 맡은 병력. 관직과 따로 본다."""
    a = army_of(world, cid)
    if not a or not a["alive"]:
        return "없음"
    if a["commander"] == cid:
        return f"{a['name']} {a['troops']}명 지휘" + (" (비공식)" if a["legal"] != "정식" else "")
    r = rank_of(world, cid)
    if (a["officers"].get(str(cid)) or {}).get("stripped"):
        return f"{a['name']}의 {r} (장수의 의심을 받아 맡았던 군사를 빼앗김)"  # engine/stratagem.py
    n = (a["officers"].get(str(cid)) or {}).get("troops") or RANK_TROOPS.get(r, 0)  # 별부사마처럼 따로 더 맡긴 군사
    return f"{a['name']}의 {r}" + (f" ({n}명)" if n else "")


def join(world, cid, aid, appointer="모병관"):
    a = army(world, aid)
    ch = world.characters[cid]
    ch["army"] = aid
    ch["faction"] = a["faction"]
    a["troops"] += 1
    a["officers"].pop(str(cid), None)
    world.log_event("enlist", [cid], [f"{{p:{cid}|이/가}} {a['name']}에 병졸로 들어갔다 ({appointer})"],
                    visibility="private", region=a["location"])
    if cid == world.player_id:
        from engine import civil
        if civil.office(world):
            # 군리이면서 병졸이던 것: 군에 들면 관아의 자리는 내려놓는다
            from engine import offices as OF
            from data.offices import OFFICES
            name = OFFICES[world.player["office"]["pos"]]["name"]
            OF.dismiss(world, cid, "군에 들어감")
            world.witnessed.append({"text": f"{name}의 인끈을 관아에 돌려주었다. 이제 붓 대신 창을 쥐는 몸이다.", "raw": True})
        world.player["comrades"] = []
        ensure_comrades(world)
        if not world.player.get("arms"):
            from engine import arms
            arms.give(world, "군에서 내준 낡은 창", "창", 0, why="군에 들며 받음")


COMRADE_MOOD = ["{c}와 나란히 보초를 서며 고향 이야기를 나누었다. {c}는 집에 두고 온 늙은 어미 이야기를 할 때면 목이 메었다.",
                "{c}가 어디서 구했는지 말린 고기 한 줌을 나누어 주었다.",
                "밤에 {c}가 노름판에서 잃은 돈을 갚아 달라며 졸랐다. 웃고 말았다.",
                "{c}와 창 쓰는 법을 두고 티격태격하다 결국 한판 겨루었다. 둘 다 흙투성이가 되어 웃었다."]


def comrades(world):
    """주인공의 전우 (살아 있고 같은 군에 있는 사람)."""
    p = world.player
    return [world.characters[c] for c in p.get("comrades", []) if c in world.characters
            and world.characters[c]["alive"] and world.characters[c].get("army") == p.get("army") and p.get("army")]


def ensure_comrades(world):
    """군에 들면 같은 둔의 전우 둘이 생긴다 (이름 없는 숫자가 아니라 함께 보초 서고 등을 맡기는 사람)."""
    p = world.player
    a = army_of(world, p["id"])
    if not a or comrades(world):
        return
    from engine.creation import make_npc
    rng = world.rng
    pool = [c for c in world.characters.values() if c["alive"] and c.get("army") == a["id"] and c["id"] != p["id"]
            and not c.get("historical") and c["gender"] == "male" and 16 <= world.age_of(c["id"]) <= 45 and a.get("commander") != c["id"]]
    rng.shuffle(pool)
    picked = pool[:2]
    while len(picked) < 2:
        c = make_npc(world, gender="male", age=rng.randrange(18, 36), family_type=rng.choice(["농민", "농민", "군인", "고아"]),
                     role="병졸", location=a["location"], importance=2)
        c["army"] = a["id"]
        c["faction"] = a["faction"]
        c["occupation"] = f"{a['name']}의 병졸"
        picked.append(c)
    p["comrades"] = [c["id"] for c in picked]
    for c in picked:
        for x, y in ((p["id"], c["id"]), (c["id"], p["id"])):
            r = world.rel(x, y)
            r.update({"met": True, "knows_name": True, "seen": True})
            if "전우" not in r["types"]:
                r["types"].append("전우")
        world.adjust(c["id"], p["id"], affection=15, trust=10)
        world.adjust(p["id"], c["id"], affection=15, trust=10)


def comrade_line(world):
    """군영살이 한 줄에 전우를 끼운다 (가끔)."""
    cs = comrades(world)
    if not cs or world.rng.random() > 0.4:
        return None
    c = world.rng.choice(cs)
    t = world.rng.choice(COMRADE_MOOD)
    return t.replace("{c}와", josa(c["name"], "과/와")).replace("{c}가", josa(c["name"], "이/가")).replace("{c}는", josa(c["name"], "은/는")).replace("{c}", c["name"])


def leave(world, cid, reason):
    a = army_of(world, cid)
    ch = world.characters[cid]
    if a:
        a["officers"].pop(str(cid), None)
        a["troops"] = max(0, a["troops"] - 1)
        if a["commander"] == cid:
            a["commander"] = None
    ch["army"] = None
    world.log_event("leave_army", [cid], [f"{{p:{cid}|이/가}} 군을 떠났다 ({reason})"], visibility="private")


def superior(world, cid):
    """바로 위 상관. 장수가 아니면, 계급이 더 높은 장교 중 하나(없으면 장수)."""
    a = army_of(world, cid)
    if not a:
        return None
    if rank_of(world, cid) in STAFF:  # 막부의 문관은 장수에게 곧바로 아뢴다
        return world.characters.get(a["commander"]) if a["commander"] and a["commander"] != cid else None
    my = RANKS.index(rank_of(world, cid)) if rank_of(world, cid) in RANKS else -1
    cands = [int(k) for k, v in a["officers"].items()
             if v["rank"] in RANKS and RANKS.index(v["rank"]) > my and int(k) != cid
             and world.characters.get(int(k), {}).get("alive")]
    if cands:
        cands.sort(key=lambda k: RANKS.index(a["officers"][str(k)]["rank"]))
        return world.characters[cands[0]]
    return world.characters.get(a["commander"]) if a["commander"] else None


# ------------------------------------------------------------ 하루치 (보급·사기·탈영·행군)

def daily(world):
    p = world.player
    for a in world.armies:
        if not a["alive"]:
            continue
        # 행군
        if a["marching"]:
            if world.date >= a["marching"]["arrive"]:
                a["location"] = a["marching"]["dest"]
                a["marching"] = None
                a["status"] = "주둔"
                _members_follow(world, a, arrive=True)
        elif a["route"] and world.date >= a["route"][0]["date"]:
            step = a["route"].pop(0)
            if step.get("disband"):
                disband(world, a, step.get("why", "원정이 끝남"))
                continue
            d = travel_days(a["location"], step["dest"]) or 1
            a["marching"] = {"dest": step["dest"], "arrive": world.date + d, "from": a["location"]}
            a["status"] = "행군"
            a["fatigue"] = clamp(a["fatigue"] + d, 0, 100)
            _members_follow(world, a, arrive=False)
        # 보급과 사기
        a["food"] = max(0, a["food"] - 1)
        if a["food"] <= 0:
            a["morale"] = clamp(a["morale"] - 3, 0, 100)
        if a["status"] == "주둔":
            a["fatigue"] = clamp(a["fatigue"] - 2, 0, 100)
            if a["food"] > 0 and a["morale"] < 75:
                a["morale"] += 1  # 쉬면서 기세를 되찾는다
            if a["food"] < 30 and a["legal"] == "정식":
                a["food"] += 3  # 관군은 고을에서 군량을 거둔다
        # 사병은 돈이 있어야 유지된다
        if a["faction"] == "사병" and a["commander"] == world.player_id:
            cost = a["troops"] * 3
            if p["wealth"] >= cost:
                p["wealth"] -= cost
            else:
                a["morale"] = clamp(a["morale"] - 6, 0, 100)
        # 사기가 무너지면 달아난다
        if a["morale"] < 25 and a["troops"] > 0:
            gone = max(1, int(a["troops"] * (25 - a["morale"]) / 400))
            a["troops"] -= gone
            a["losses"] += gone
            if world.rng.random() < 0.15:
                world.log_event("desertion", [], [f"{a['name']}에서 {gone}명이 밤사이 달아났다"], visibility="public",
                                region=a["location"])
        if a["troops"] <= 0 and a["commander"] != world.player_id:
            collapse(world, a)


def collapse(world, a):
    """부대가 흩어진다. 행군 중이던 사람들은 그 자리(가던 길)에 남는다."""
    a["alive"] = False
    where = a["location"] or (a["marching"] or {}).get("dest") or (a["marching"] or {}).get("from")
    for ch in world.characters.values():
        if ch.get("army") == a["id"]:
            ch["army"] = None
            if ch["alive"] and not ch.get("location"):
                ch["location"] = where
                ch["away"] = None
    world.log_event("collapse", [], [f"{josa(a['name'], '이/가')} 흩어졌다"], region=where)
    if world.player.get("location") == where and world.player.get("army") is None:
        world.witnessed.append({"text": f"{josa(a['name'], '이/가')} 끝내 흩어지고 말았다. 남은 사람들은 저마다 살길을 찾아 떠났다."})


def _members_follow(world, a, arrive):
    for ch in world.characters.values():
        if not ch["alive"] or ch.get("army") != a["id"]:
            continue
        if arrive:
            ch["location"] = a["location"]
            ch["traveling"] = None
            ch["away"] = None
        else:
            ch["location"] = None
            ch["traveling"] = None
            ch["away"] = {"why": f"{a['name']} 행군", "since": world.date}
    if a["id"] == world.player.get("army"):
        p = world.player
        if arrive:
            p["location"] = a["location"]
            if a["location"] not in world.generated_regions:
                from engine.creation import generate_locals
                generate_locals(world, a["location"])
            world.witnessed.append({"text": f"{josa(a['name'], '이/가')} 행군 끝에 {REGIONS[a['location']]['province']} {REGIONS[a['location']]['name']}에 이르러 진을 쳤다."})
        else:
            p["location"] = None
            world.witnessed.append({"text": f"{a['name']}에 출정 명령이 떨어졌다. 군영을 거두고 {REGIONS[a['marching']['dest']]['name']} 쪽으로 행군을 시작했다."})


def disband(world, a, why):
    a["alive"] = False
    for ch in world.characters.values():
        if ch.get("army") == a["id"]:
            ch["army"] = None
            if ch["id"] != world.player_id and ch["alive"] and not ch.get("historical"):
                ch["away"] = None
                ch["location"] = ch.get("home") or a["location"]
    world.log_event("disband", [], [f"{josa(a['name'], '이/가')} 해산했다 ({why})"], region=a["location"])
    p = world.player
    if p.get("army") is None and p.get("location") is None:
        p["location"] = a["location"]


# ------------------------------------------------------------ 전공

def add_merit(world, cid, points, desc, witnesses=()):
    world.merits.append({"cid": cid, "date": world.date, "points": points, "desc": desc,
                         "army": (world.characters[cid].get("army")), "witnesses": list(witnesses),
                         "credited_to": cid, "reviewed": False})


def merit_total(world, cid, credited=True):
    key = "credited_to" if credited else "cid"
    return sum(m["points"] for m in world.merits if m[key] == cid)


def review(world, aid):
    """싸움이 끝난 뒤 장교들이 공을 따진다. 결과는 '승진 제안'이 될 수도, 아무 일도 없을 수도 있다.
    시기심 많은 상관은 공을 가로챌 수 있다. 플레이어에게 생긴 일은 world.visit(promotion)로 돌려준다."""
    rng = world.rng
    a = army(world, aid)
    if not a:
        return
    for m in world.merits:
        if m["reviewed"] or m["army"] != aid:
            continue
        m["reviewed"] = True
        sup = superior(world, m["cid"])
        if sup and sup["id"] != m["cid"] and (("시기" in sup["traits"]) or ("탐욕" in sup["traits"]) or ("질투심" in sup["traits"])) \
                and rng.random() < 0.5 and not m["witnesses"][1:]:
            m["credited_to"] = sup["id"]
            world.log_event("credit_stolen", [sup["id"], m["cid"]],
                            [f"{{p:{sup['id']}|이/가}} {{p:{m['cid']}}}의 공({m['desc']})을 제 것으로 보고했다"],
                            visibility="secret", region=a["location"])
    p = world.player
    if p.get("army") != aid or world.visit:
        return
    cur = rank_of(world, p["id"])
    if cur in STAFF:
        ladder, merits, days = STAFF, STAFF_MERIT, STAFF_DAYS
    elif cur in RANKS:
        ladder, merits, days = RANKS, RANK_MERIT, RANK_DAYS
    else:
        return
    if cur == ladder[-1]:
        return
    since = (a["officers"].get(str(p["id"])) or {}).get("since")
    joined = next((e["date"] for e in reversed(world.events) if e["type"] == "enlist" and p["id"] in e["participants"]), a["created"])
    nxt = ladder[ladder.index(cur) + 1]
    if world.date - (since if since is not None else joined) < days[nxt]:
        return  # 한 자리에 오래 있어야 다음 자리를 논한다 (높은 자리일수록 오래)
    total = merit_total(world, p["id"])
    # 자리에 오른 뒤에 쌓은 공만 본다 (병졸 때의 공으로 장군까지 내리 오르지 않게)
    if since is not None:
        total = sum(m["points"] for m in world.merits if m["credited_to"] == p["id"] and m["date"] >= since) + min(total, merits[nxt] * 0.3)
    if total < merits[nxt]:
        return
    if nxt in ("중랑장", "편장군") and not (renown_ok(world, nxt)):
        return  # 장군 자리는 이름이 난 사람에게만 (싸움터의 소문)
    sup = superior(world, p["id"])
    decider = world.characters.get(a["commander"]) if a["commander"] else sup
    if not decider or decider["id"] == p["id"]:
        return
    r = world.rel(decider["id"], p["id"])
    if nxt in STAFF:
        vacancy = sum(1 for v in a["officers"].values() if v["rank"] == nxt) < max(1, a["troops"] // 8000)
    else:
        vacancy = sum(1 for v in a["officers"].values() if v["rank"] == nxt) < max(1, a["troops"] // max(1, RANK_TROOPS[nxt] * 2))
        if RANK_TROOPS[nxt] * 2 > a["troops"]:
            vacancy = False  # 군대가 작으면 큰 자리도 없다 (천 명 군에 교위는 없다)
    score = 0.35 + r["trust"] / 200 + r["affection"] / 250 + (total - merits[nxt]) / 40
    if "인덕" in decider["traits"] or "인재애" in decider["traits"]:
        score += 0.15
    if "시기" in decider["traits"] or "오만" in decider["traits"]:
        score -= 0.15
    if vacancy and rng.random() < clamp(score, 0.05, 0.9):
        world.visit = {"type": "promotion", "npc": decider["id"], "rank": nxt, "army": aid, "asked": False, "day": world.date}
    else:
        world.log_event("promotion_passed", [p["id"], decider["id"]],
                        [f"{{p:{p['id']}}}의 공이 거론되었으나 자리를 얻지 못했다 (빈자리: {'있음' if vacancy else '없음'})"],
                        visibility="secret", region=a["location"])


def renown_ok(world, rank):
    """장군 자리(중랑장·편장군)는 싸움터에서 이름이 난 사람에게만 돌아간다."""
    from engine import renown
    best = max([d["tier"] for d in renown._deeds(world)] or [0])
    return best >= (2 if rank == "중랑장" else 3)


def campaign_end_awards(world, aid):
    """원정이 끝나면 장수가 조정에 공로자 명단을 올린다. 조정의 정식 관직은 이때 조정이 내린다.
    병졸 출신은 아무리 공이 커도 현위·군후 같은 낮은 자리에서 시작한다."""
    from engine import offices as OF
    a = army(world, aid)
    p = world.player
    if not a or p.get("army") != aid:
        return None
    total = merit_total(world, p["id"])
    cmd = world.characters.get(a["commander"])
    if total < 8 or not cmd:
        return None
    r = world.rel(cmd["id"], p["id"])
    if r["affection"] < 10 and r["trust"] < 20:
        return None  # 장수가 이름을 올려 주지 않았다
    # 병졸·오장 출신은 공이 커도 현위부터 (유비도 안희현위에서 시작했다). 이미 둔장 이상이던 사람만 군후를 받는다
    was = rank_of(world, p["id"])
    pos, title = ("gunhu", None) if total >= 30 and was in OFFICER_RANKS else ("hyeonwi", None)
    region = p.get("home") or a["location"]
    OF.appoint(world, p["id"], pos, region, appointer=f"조정 ({cmd['name']}의 추천)")
    world.add_chronicle(f"황건 토벌의 공으로 {OF.title_of(p)}에 임명되었다.")
    return OF.title_of(p)
