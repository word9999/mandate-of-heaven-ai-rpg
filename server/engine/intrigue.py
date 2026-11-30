"""4단계-B: 모략, 반란, 외교.

- 모략에는 실행자, 배후, 준비, 증거가 있다. 진실은 비밀 기록에 남고, 플레이어도 남의 모략을 알아채지 못할 수 있다.
- 반란은 사기·불만·야망·충성심으로 일어난다. 플레이어도 일으킬 수 있고, 그러면 조정이 토벌군을 보낸다.
- 외교: 항복 권유, 화친, 서로 치지 않기로 한 약조(불가침). 약조는 의심을 부른다.
"""

from data.regions import REGIONS, travel_days
from engine import military as M
from engine import offices as OF
from engine.world import clamp, josa


# ------------------------------------------------------------ 모략: 고발(거짓 고발 포함)과 이간

def accuse_targets(world):
    """플레이어가 고발하거나 모함할 만한 사람 (원한이 있거나 경쟁하는 사람 위주, 둘까지)."""
    p = world.player
    cands = []
    for c in world.present_npcs():
        if c.get("historical") and c.get("importance", 3) <= 1 and c.get("office"):
            continue
        r = world.rel(p["id"], c["id"])
        if not r["knows_name"]:
            continue
        back = world.rel(c["id"], p["id"])
        score = r["resentment"] + back["resentment"] - r["affection"] + (20 if c.get("faction") == "황건" else 0)
        if score > 0:  # 점검: 아무 원한도 없는 이웃을 '재물을 빼돌린다고 고발한다'가 늘 떠 있던 것 — 맺힌 게 있는 사람만
            cands.append((score, c))
    cands.sort(key=lambda x: -x[0])
    return [c for s, c in cands[:2]]


def accuse(world, cid, false_charge):
    """관아(또는 군의 상관)에 고발한다. 184년에 '황건과 내통'은 목이 달아나는 죄였다."""
    rng = world.rng
    p = world.player
    t = world.characters[cid]
    tname = world.display_name(cid)
    true_rebel = t.get("faction") == "황건"
    judge = M.superior(world, p["id"]) if p.get("army") else OF.holder(world, "taesu", p["location"]) or OF.holder(world, "guksang", p["location"])
    facts = []
    if not judge:
        return [f"고발할 관아를 찾지 못했다."]
    charge = "황건과 몰래 내통한다" if (false_charge or true_rebel) else "몰래 재물을 빼돌렸다"
    belief = 0.25 + p["attributes"]["지력"] / 300 + p["attributes"]["정치"] / 400 + world.rel(judge["id"], p["id"])["trust"] / 200
    if true_rebel and not false_charge:
        belief += 0.4
    if "의심병" in judge["traits"]:
        belief += 0.15
    believed = rng.random() < clamp(belief, 0.05, 0.95)
    exposed = false_charge and rng.random() < clamp(0.35 - p["attributes"]["지력"] / 300 + t["attributes"]["지력"] / 400, 0.05, 0.6)
    acc_ev = world.log_event("accusation", [p["id"], cid, judge["id"]],
                    [f"플레이어가 {{p:{cid}|을/를}} '{charge}'고 {{p:{judge['id']}}}에게 고발함 "
                     f"({'거짓 고발' if false_charge and not true_rebel else '사실'}{', 믿음' if believed else ', 믿지 않음'}{', 거짓이 드러남' if exposed else ''})"],
                    visibility="secret", source="모략")
    facts.append(f"{world.display_name(judge['id'])}에게 {josa(tname, '이/가')} {charge}고 고했다.")
    if exposed:
        world.adjust(judge["id"], p["id"], trust=-30)
        _injure_simple(p, 20, "곤장 자국")
        facts.append("그러나 말이 앞뒤가 맞지 않았다. 거짓 고발이 드러나 곤장을 맞고 쫓겨났다.")
        world.adjust(cid, p["id"], resentment=40)
        world.add_chronicle(f"{josa(tname, '을/를')} 거짓으로 고발했다가 드러나 벌을 받았다.")
        return facts
    if believed:
        if charge.startswith("황건"):
            t["alive"] = False
            t["death_cause"] = "황건과 내통했다는 고발로 처형됨"
            t["location"] = None
            from engine import death
            death.record(world, t, kind="처형", killer=judge["id"], via=[acc_ev["id"]])
            world.log_event("death", [cid], [f"{{p:{cid}|이/가}} 황건과 내통했다는 고발로 처형되었다"], cause="처형", source="모략")
            facts.append(f"사흘 뒤, {josa(tname, '이/가')} 저잣거리에서 목이 잘렸다는 소식이 들려왔다.")
            for c in world.characters.values():
                r = world.rel(c["id"], cid)
                if c["alive"] and ("가족" in r["types"] or "부부" in r["types"] or "벗" in r["types"]):
                    world.adjust(c["id"], p["id"], resentment=15)  # 누가 고발했는지는 모르지만 의심은 한다
        else:
            t["wealth"] = t["wealth"] // 3
            t["health"] = clamp(t["health"] - 25, 1, 100)
            if t.get("army"):
                t_r = M.rank_of(world, cid)
                if t_r in M.RANKS[1:]:
                    t_army = M.army_of(world, cid)
                    t_army["officers"].pop(str(cid), None)
                    facts.append(f"{josa(tname, '은/는')} 자리를 잃었다.")
            facts.append(f"{josa(tname, '이/가')} 관아에 끌려가 매를 맞고 재물을 빼앗겼다.")
        world.adjust(judge["id"], p["id"], trust=6)
        world.add_chronicle(f"{josa(tname, '을/를')} 고발했다.")
    else:
        facts.append(f"{josa(world.display_name(judge['id']), '은/는')} 증거가 없다며 대수롭지 않게 넘겼다.")
        if rng.random() < 0.4:
            world.adjust(cid, p["id"], resentment=25)
            world.log_event("rumor_leak", [cid, p["id"]], ["고발당한 사람이 누가 고발했는지 알게 됨"], visibility="secret")
    return facts


def sow_discord(world, talker_id):
    """대화 상대(A)에게, A가 아는 다른 사람(B)이 A를 헐뜯었다고 흘린다."""
    rng = world.rng
    p = world.player
    a = world.characters[talker_id]
    known = [c for c in world.characters.values() if c["alive"] and c["id"] not in (p["id"], a["id"])
             and not c.get("family", {}).get("of_player")
             and (world.rel(a["id"], c["id"])["met"] or c.get("location") == a.get("location"))
             and world.rel(p["id"], c["id"])["knows_name"]]
    if not known:
        return ["험담을 흘려 볼 만한 사람이 떠오르지 않았다."]
    b = max(known, key=lambda c: world.rel(a["id"], c["id"])["affection"] + rng.randrange(0, 20))
    an, bn = world.display_name(a["id"]), world.display_name(b["id"])
    chance = 0.25 + p["attributes"]["지력"] / 300 + world.rel(a["id"], p["id"])["trust"] / 200 + (0.2 if "의심병" in a["traits"] else 0)
    if rng.random() < clamp(chance, 0.05, 0.9):
        world.adjust(a["id"], b["id"], affection=-20, trust=-20, resentment=15)
        world.log_event("discord", [p["id"], a["id"], b["id"]],
                        [f"플레이어가 {{p:{a['id']}}}에게 {{p:{b['id']}|이/가}} 뒤에서 헐뜯는다고 이간질함"], visibility="secret", source="모략")
        return [f"{josa(bn, '이/가')} 뒤에서 {josa(an, '을/를')} 헐뜯더라는 말을 넌지시 흘렸다. {an}의 얼굴이 굳어졌다."]
    world.adjust(a["id"], p["id"], trust=-8)
    return [f"{bn} 이야기를 꺼냈지만 {josa(an, '은/는')} 믿지 않는 눈치였다. 오히려 이상한 눈으로 당신을 보았다."]


def _injure_simple(ch, dmg, what):
    ch["health"] = clamp(ch["health"] - dmg, 1, 100)
    ch["injuries"].append(what)


# ------------------------------------------------------------ 외교

def _urge_chance(world, sg, officer):
    p = world.player
    return clamp((0.06 if not officer else 0.12) + (60 - sg["morale"]) / 200 + (40 - sg["food"]) / 300 + p["attributes"]["정치"] / 500,
                 0.02, 0.7)


def _truce_chance(world, sg):
    p = world.player
    att = M.army(world, sg["attacker"])
    cmd = world.characters.get(att["commander"]) if att else None
    chance = 0.1 + p["attributes"]["정치"] / 400 + (att["food"] < 20) * 0.3 + (sg["walls"] > 60) * 0.1
    if cmd and "잔혹" in cmd["traits"]:
        chance -= 0.1
    return clamp(chance, 0.02, 0.7)


def siege_talk_odds(world, aid):
    """9단계: 공성 중 항복 권유·화친의 가능성."""
    sg = next(s for s in world.sieges if s["id"] == world.siege_scene["id"])
    officer = M.rank_of(world, world.player_id) in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군", "장수")
    return _urge_chance(world, sg, officer) if aid == "sg_letter" else _truce_chance(world, sg)


def rebel_odds(world):
    p = world.player
    a = M.army_of(world, p["id"])
    reg = world.regions[p["location"]]
    garrison = 400 + reg["security"] * 25
    power = a["troops"] * (0.5 + a["training"] / 200) * (0.5 + a["morale"] / 200) * (0.8 + p["attributes"]["통솔"] / 250)
    return clamp(power / (power + garrison), 0.05, 0.9)


def _roll(world, aid, chance):
    """문제를 풀어 정해진 결과가 있으면 그것을, 없으면 주사위."""
    from engine import javaquiz
    res = javaquiz.take(world, aid)
    if res:
        return res
    return "success" if world.rng.random() < chance else "fail"


def urge_surrender(world, sg, officer):
    rng = world.rng
    p = world.player
    res = _roll(world, "sg_letter", _urge_chance(world, sg, officer))
    if res == "partial":
        sg["morale"] = clamp(sg["morale"] - 12, 0, 100)
        return ["화살에 매단 글이 성안에 떨어졌다. 항복해 오지는 않았지만, 그날 밤 성벽 위의 횃불이 눈에 띄게 줄었다. 성안이 흔들리고 있다."]
    if res == "success":
        from engine.siege import _fall
        M.add_merit(world, p["id"], 6, "글로 성안의 항복을 받아 냄")
        _fall(world, sg, "성안이 항복함")
        world.pending_sack = None  # 항복한 성은 약탈하지 않는다
        world.add_chronicle(f"글을 보내 {REGIONS[sg['region']]['name']} 성의 항복을 받아 냈다.")
        return ["사흘 뒤, 성문이 열리고 흰 깃발이 올랐다. 성안이 항복해 왔다. 피 한 방울 흘리지 않은 승리였다."]
    return ["글을 매단 화살을 쏘아 보냈다. 성안에서는 아무 대답도 없었다."]


def ask_truce(world, sg):
    rng = world.rng
    p = world.player
    att = M.army(world, sg["attacker"])
    res = _roll(world, "sg_negotiate", _truce_chance(world, sg))
    if res == "partial":
        sg["food"] += 10
        return ["사자가 돌아왔다. 적장은 포위를 풀지는 않겠다면서도, 성안 노약자를 내보내는 것은 눈감아 주겠다고 했다. 먹을 입이 줄었다."]
    if res == "success":
        from engine.siege import _lift
        _lift(world, sg, "화친")
        att["status"] = "주둔"
        world.truces.append([att["id"], sg.get("defender") or 0])
        return ["사자가 돌아왔다. 적장은 곡식 몇 수레를 받고 포위를 풀기로 했다. 성안에서 환성이 터졌다."]
    return ["사자는 돌아오지 않았다. 이튿날, 성 밖 장대에 그의 머리가 걸렸다."]


def truce_with_band(world, foe_aid):
    """사병·소부대를 거느린 플레이어가 근처 황건 무리와 서로 치지 않기로 약조한다."""
    rng = world.rng
    p = world.player
    mine = M.army_of(world, p["id"])
    foe = M.army(world, foe_aid)
    if rng.random() < 0.3 + p["attributes"]["매력"] / 300 + p["attributes"]["정치"] / 400:
        world.truces.append([mine["id"], foe["id"]])
        world.flags["suspected"] = world.flags.get("suspected", 0) + 1
        world.log_event("truce", [p["id"]], [f"플레이어가 {josa(foe['name'], '과/와')} 서로 치지 않기로 약조함"], visibility="private", source="외교")
        return [f"{foe['name']}의 우두머리와 술잔을 나누고, 서로의 고을을 넘보지 않기로 약조했다.",
                "그 사실이 관아에 알려지면 황건과 한통속이라는 소리를 들을지도 모른다."]
    return [f"{foe['name']}의 우두머리는 약조 따위는 필요 없다며 비웃었다."]


def at_truce(world, aid_a, aid_b):
    return any(set(t) == {aid_a, aid_b} for t in world.truces)


# ------------------------------------------------------------ 반란

def rebel(world):
    """플레이어가 거느린 군사로 고을 관아를 친다."""
    rng = world.rng
    p = world.player
    a = M.army_of(world, p["id"])
    rid = p["location"]
    reg = world.regions[rid]
    gov = OF.holder(world, "taesu", rid) or OF.holder(world, "guksang", rid)
    garrison = 400 + reg["security"] * 25
    power = a["troops"] * (0.5 + a["training"] / 200) * (0.5 + a["morale"] / 200) * (0.8 + p["attributes"]["통솔"] / 250)
    facts = [f"군사 {a['troops']}명을 이끌고 {REGIONS[rid]['seat']}의 관아로 쳐들어갔다."]
    world.log_event("rebellion", [p["id"]] + ([gov["id"]] if gov else []), [f"플레이어가 {REGIONS[rid]['name']}에서 반란을 일으킴"],
                    region=rid, source="반란")
    res = _roll(world, "rebel", rebel_odds(world))
    if res == "partial":
        loss = int(a["troops"] * rng.uniform(0.2, 0.35))
        a["troops"] -= loss
        world.flags["wanted"] = True
        facts.append(f"관아의 문까지는 쳐들어갔지만 끝내 부수지 못했다. {loss}명을 잃고 산으로 물러나 숨었다. 무리는 아직 흩어지지 않았다.")
        world.add_chronicle(f"{REGIONS[rid]['name']}에서 반란을 일으켰으나 관아를 빼앗지 못하고 물러났다.")
        return facts
    if res == "success":
        if gov:
            gov["alive"] = False
            gov["death_cause"] = f"{p['name']}의 반란군에게 죽음"
            OF.dismiss(world, gov["id"], "반란군에게 죽음", quiet=True)
        reg["holder"] = f"{p['name']}의 무리"
        a["faction"] = "반란군"
        p["faction"] = "반란군"
        a["name"] = f"{p['name']}의 반란군"
        OF.appoint(world, p["id"], "taesu", rid, appointer="자칭", legal="자칭")
        world.flags["rebel_region"] = rid
        world.flags["punitive_due"] = world.date + rng.randrange(30, 60)
        facts.append("관아의 문이 부서지고, 태수의 인끈이 당신 손에 들어왔다. 스스로 태수라 칭했다.")
        facts.append("이제 조정은 당신을 역적이라 부를 것이다.")
        world.add_chronicle(f"{REGIONS[rid]['name']}에서 군사를 일으켜 관아를 차지하고 스스로 태수라 칭했다.")
    else:
        loss = int(a["troops"] * rng.uniform(0.4, 0.8))
        a["troops"] -= loss
        a["morale"] = 10
        facts.append(f"관군의 화살이 빗발쳤다. {loss}명을 잃고 무리가 흩어졌다.")
        world.flags["wanted"] = True
        world.add_chronicle(f"{REGIONS[rid]['name']}에서 반란을 일으켰다가 실패했다.")
        if rng.random() < 0.5:
            world.captive = {"by": 0, "since": world.date, "treatment": 10, "fake": False, "rebel": True}
            world.phase = "captive"
            facts.append("달아나다 붙잡혀 옥에 갇혔다. 역적에게 내려질 벌은 하나뿐이다.")
    return facts


def daily(world):
    """반란군 토벌, 병변(兵變), 거짓 항복자의 배신."""
    rng = world.rng
    p = world.player
    # 토벌군
    due = world.flags.get("punitive_due")
    rid = world.flags.get("rebel_region")
    if due and world.date >= due and rid and world.regions[rid].get("holder", "").endswith("무리"):
        world.flags["punitive_due"] = None
        src = min((r for r in REGIONS if r != rid), key=lambda r: travel_days(rid, r) or 99)
        cmd = _make_general(world, src)
        a = M.new_army(world, "토벌 관군", "관군", cmd["id"], src, rng.randrange(3000, 8000), route=[{"date": world.date, "dest": rid}],
                       training=55, morale=65)
        world.flags["punitive_army"] = a["id"]
        world.witnessed.append({"text": f"조정이 역적을 치려고 관군 {a['troops']}명을 보냈다는 소식이 날아들었다."})
    pa = world.flags.get("punitive_army")
    if pa:
        a = M.army(world, pa)
        if a and a["alive"] and a["location"] == rid and not a["marching"]:
            from engine import siege
            if not siege.active(world, rid):
                mine = M.army_of(world, p["id"])
                siege.start(world, a["id"], rid, defender_aid=mine["id"] if mine else None, walls=55, food=60,
                            holder=world.regions[rid].get("holder"))
                world.flags["punitive_army"] = None
    # 병변: 사기가 바닥인 부대에서 야심가가 장수를 노린다
    a = M.army_of(world, p["id"])
    if a and a["alive"] and a["morale"] < 30 and a["commander"] != p["id"] and not world.visit and rng.random() < 0.03:
        plotters = [world.characters[int(k)] for k, v in a["officers"].items()
                    if int(k) in world.characters and world.characters[int(k)]["alive"] and int(k) != p["id"]
                    and world.characters[int(k)]["personality"]["야망"] >= 60 and world.characters[int(k)]["personality"]["충성"] <= 45]
        if plotters:
            pl = rng.choice(plotters)
            world.visit = {"type": "mutiny", "npc": pl["id"], "army": a["id"], "asked": False, "day": world.date}
    # 거짓으로 항복한 사람은 기회를 엿본다
    for c in world.characters.values():
        s = c.get("surrender")
        if c["alive"] and s and not s.get("sincere") and not s.get("done") and rng.random() < 0.01:
            s["done"] = True
            stolen = 0
            if s["to"] == p["id"] and p["wealth"] > 100 and rng.random() < 0.5:
                stolen = p["wealth"] // 4
                p["wealth"] -= stolen
            if c.get("army"):
                M.leave(world, c["id"], "달아남")
            c["faction"] = c.get("old_faction") or "황건"
            c["location"] = c.get("home")
            world.log_event("betrayal", [c["id"], p["id"]], [f"거짓으로 항복했던 {{p:{c['id']}|이/가}} 달아났다"
                                                              + (f" (플레이어의 돈 {stolen}전을 훔침)" if stolen else "")], source="배신")
            world.witnessed.append({"text": f"항복해 왔던 {josa(world.display_name(c['id']), '이/가')} 밤사이 사라졌다." + (f" 당신의 전대에서 {stolen}전도 함께 사라졌다." if stolen else "")})


def _make_general(world, region):
    from engine.creation import make_npc
    g = make_npc(world, gender="male", age=rng_age(world), family_type="군인", role="장수", location=region, importance=2)
    g["attributes"]["통솔"] = clamp(g["attributes"]["통솔"] + 25, 0, 100)
    g["title"] = "토벌군의 장수"
    g["accessible"] = False
    OF.appoint(world, g["id"], "gyowi", region, appointer="조정", quiet=True)
    return g


def rng_age(world):
    return world.rng.randrange(30, 55)
