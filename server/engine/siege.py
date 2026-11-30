"""4단계-B: 공성전.

성 하나를 두고 몇 달씩 이어지는 싸움. 성벽, 성안의 병력과 식량, 사기, 질병, 구원군이 결과를 정한다.
플레이어가 공격하는 쪽이든 지키는 쪽이든 열흘쯤마다 장면이 온다. 함락되면 약탈이 벌어질 수 있다.
"""

from data.regions import REGIONS
from engine import military as M
from engine import calendar
from engine.world import clamp, josa


def start(world, attacker_aid, region, defender_aid=None, walls=70, food=90, garrison=None, holder="황건"):
    att = M.army(world, attacker_aid)
    dfn = M.army(world, defender_aid) if defender_aid else None
    sg = {"id": world.flags.get("next_siege", 1), "region": region, "attacker": attacker_aid, "defender": defender_aid,
          "walls": walls, "food": food, "garrison": garrison if garrison is not None else (dfn["troops"] if dfn else 2000),
          "morale": max(dfn["morale"], 55) if dfn else 60,  # 성벽 뒤에서는 다시 기운을 차린다
          "disease": 0, "started": world.date, "last_scene": world.date,
          "holder": holder, "over": False}
    world.flags["next_siege"] = sg["id"] + 1
    world.sieges.append(sg)
    att["status"] = "포위"
    world.log_event("siege_start", [att["commander"]] if att["commander"] else [],
                    [f"{josa(att['name'], '이/가')} {REGIONS[region]['name']}의 성을 에워쌌다"], region=region)
    return sg


def active(world, region=None):
    return [s for s in world.sieges if not s["over"] and (region is None or s["region"] == region)]


def player_side(world, sg):
    p = world.player
    if p.get("army") == sg["attacker"]:
        return "attack"
    if (sg["defender"] and p.get("army") == sg["defender"]) or (p.get("location") == sg["region"] and sg["holder"] == p.get("faction")):
        return "defend"
    return None


# ------------------------------------------------------------ 하루치

def daily(world):
    rng = world.rng
    for sg in active(world):
        att = M.army(world, sg["attacker"])
        if not att or not att["alive"]:
            _lift(world, sg, "포위하던 군이 흩어짐")
            continue
        days = world.date - sg["started"]
        sg["food"] -= 1
        if sg["food"] <= 0:
            sg["morale"] = clamp(sg["morale"] - 4, 0, 100)
            sg["garrison"] = max(0, sg["garrison"] - max(1, sg["garrison"] // 200))
        if days > 40 and rng.random() < 0.02:
            sg["disease"] = clamp(sg["disease"] + rng.randrange(5, 15), 0, 100)
        if sg["disease"]:
            sg["garrison"] = max(0, sg["garrison"] - sg["garrison"] * sg["disease"] // 4000)
            att["troops"] = max(0, att["troops"] - att["troops"] * sg["disease"] // 8000)
        # 공격하는 쪽의 장수가 때를 본다 (플레이어가 장수가 아닐 때)
        if att["commander"] != world.player_id and days % 12 == 11 and rng.random() < 0.6:
            assault(world, sg, player_bonus=0)
        if sg["over"]:
            continue
        if sg["morale"] < 12 or sg["garrison"] < 100:
            _fall(world, sg, "성안이 버티지 못하고 무너짐")
            continue
        # 플레이어가 그 자리에 있으면 열흘쯤마다 장면
        side = player_side(world, sg)
        if side and world.date - sg["last_scene"] >= 10 and not world.pending_battle and world.phase == "world":
            sg["last_scene"] = world.date
            world.pending_siege = {"id": sg["id"], "side": side}


def assault(world, sg, player_bonus=0.0):
    """성벽을 들이친다. 성공하면 함락."""
    rng = world.rng
    att = M.army(world, sg["attacker"])
    ratio = att["troops"] / max(1, sg["garrison"])
    p = clamp(0.08 + ratio * 0.04 + (100 - sg["walls"]) / 300 + (60 - sg["morale"]) / 200 + player_bonus, 0.02, 0.85)
    loss_a = int(att["troops"] * rng.uniform(0.03, 0.08) * (sg["walls"] / 70))
    loss_d = int(sg["garrison"] * rng.uniform(0.04, 0.1))
    att["troops"] = max(0, att["troops"] - loss_a)
    att["losses"] += loss_a
    sg["garrison"] = max(0, sg["garrison"] - loss_d)
    sg["walls"] = clamp(sg["walls"] - rng.randrange(2, 8), 0, 100)
    sg["morale"] = clamp(sg["morale"] - 5, 0, 100)
    if rng.random() < p:
        _fall(world, sg, "성벽이 뚫림")
        return True, loss_a, loss_d
    return False, loss_a, loss_d


def _fall(world, sg, why):
    sg["over"] = True
    sg["result"] = "함락"
    att = M.army(world, sg["attacker"])
    if att:
        att["status"] = "주둔"
        att["location"] = sg["region"]
    if sg["defender"]:
        d = M.army(world, sg["defender"])
        if d and d["alive"]:
            M.collapse(world, d)
    world.regions[sg["region"]]["holder"] = att["faction"] if att else "?"
    world.regions[sg["region"]]["prosperity"] = clamp(world.regions[sg["region"]]["prosperity"] - 10, 0, 100)
    world.log_event("siege_fall", [att["commander"]] if att and att["commander"] else [],
                    [f"{REGIONS[sg['region']]['name']}의 성이 {att['name'] if att else '적'}에게 떨어졌다 ({why})"],
                    region=sg["region"])
    side = player_side(world, sg) if att else None
    p = world.player
    if p.get("army") == sg["attacker"]:
        world.pending_sack = {"siege": sg["id"]}
    elif side == "defend" or (p.get("location") == sg["region"] and sg["holder"] == p.get("faction")):
        world.witnessed.append({"text": "마침내 성문이 부서지고 적이 밀려들었다."})
        if world.rng.random() < 0.5:
            world.captive = {"by": sg["attacker"], "since": world.date, "treatment": 30, "fake": False}
            world.phase = "captive"


def _lift(world, sg, why):
    sg["over"] = True
    sg["result"] = "포위 풀림"
    world.log_event("siege_lift", [], [f"{REGIONS[sg['region']]['name']}의 포위가 풀렸다 ({why})"], region=sg["region"])


# ------------------------------------------------------------ 장면

def scene(world):
    ps = world.pending_siege
    sg = next(s for s in world.sieges if s["id"] == ps["id"])
    world.siege_scene = ps
    world.pending_siege = None
    world.phase = "siege"
    days = world.date - sg["started"]
    r = REGIONS[sg["region"]]
    facts = [f"{r['name']}의 성을 사이에 둔 싸움이 {calendar.nth_day(days)}다."]
    facts.append("성벽은 아직 굳건하다." if sg["walls"] > 60 else "성벽 곳곳이 무너져 내렸다." if sg["walls"] < 35 else "성벽이 군데군데 허물어졌다.")
    if ps["side"] == "attack":
        facts.append("성안의 굴뚝 연기가 줄었다. 먹을 것이 떨어져 가는 모양이다." if sg["food"] < 30 else "성안은 아직 버틸 만한 듯하다.")
    else:
        facts.append(f"성안의 곡식은 {max(0, sg['food'])}일치쯤 남았다." + (" 역병이 돌기 시작했다." if sg["disease"] > 20 else ""))
    return {"scene_type": "siege", "facts": facts, "timer": None}


def candidates(world):
    ps = world.siege_scene
    rank = M.rank_of(world, world.player_id) or "병졸"
    officer = rank in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군", "장수")
    if ps["side"] == "attack":
        out = [("sg_climb", "사다리를 타고 맨 먼저 성벽에 오른다"),
               ("sg_tunnel", "성벽 밑으로 땅굴을 파는 일을 맡는다"),
               ("sg_fire", "불화살로 성루를 태운다"),
               ("sg_letter", "성안에 항복을 권하는 글을 화살에 매어 쏘아 보낸다" if officer else "성안의 아는 사람에게 몰래 글을 보내 본다"),
               ("sg_hold", "포위망을 지키며 때를 기다린다")]
    else:
        out = [("sg_wall", "성벽 위에서 사다리를 밀어 떨어뜨린다"),
               ("sg_sortie", "밤에 성문을 열고 적진을 들이친다"),
               ("sg_ration", "곡식을 아껴 나누자고 나선다"),
               ("sg_negotiate", "적장에게 화친을 청하는 사자를 보낸다"),
               ("sg_flee", "성을 버리고 몰래 빠져나간다")]
    return [{"id": i, "label": l, "hint": "공성전"} for i, l in out]


def resolve(world, aid):
    from engine.simulation import pass_days
    from engine.battle import _injure
    rng = world.rng
    p = world.player
    ps = world.siege_scene
    sg = next(s for s in world.sieges if s["id"] == ps["id"])
    mu = p["attributes"]["무력"]
    facts = []
    rank = M.rank_of(world, p["id"]) or "병졸"
    officer = rank in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군", "장수")

    def done(scene_type="routine"):
        world.siege_scene = None
        if world.phase == "siege":
            world.phase = "world"
        return {"scene_type": scene_type, "facts": facts}

    if aid == "sg_climb":
        if rng.random() < 0.35 * (1 - mu / 170):
            _injure(world, p, 15, 40, "성벽에서 떨어져 다친 곳")
            facts.append("사다리 위에서 내리친 돌에 맞아 떨어졌다.")
            if p["health"] <= 0:
                p["alive"] = False
                p["death_cause"] = f"{REGIONS[sg['region']]['name']} 성벽 아래에서 전사"
                world.phase = "dead"
                world.siege_scene = None
                return {"scene_type": "death", "facts": facts}
        else:
            ok, la, ld = assault(world, sg, player_bonus=0.15 + mu / 600)
            facts.append("빗발치는 화살을 뚫고 사다리를 올라 성가퀴에 손을 걸었다.")
            if ok:
                facts.append("맨 먼저 성벽에 오른 사람이 되었다. 뒤따라 병사들이 쏟아져 올라왔다.")
                M.add_merit(world, p["id"], 8, "맨 먼저 성벽에 오름(선등)")
                world.add_chronicle(f"{REGIONS[sg['region']]['name']} 성에 맨 먼저 올랐다.")
            else:
                facts.append(f"그러나 끝내 밀려 내려왔다. 이 싸움에서 아군 {la}명, 적 {ld}명이 쓰러졌다.")
                M.add_merit(world, p["id"], 2, "성벽 공격에 앞장섬")
    elif aid == "sg_tunnel":
        pass_days(world, 5)
        sg["walls"] = clamp(sg["walls"] - rng.randrange(8, 18), 0, 100)
        facts.append("닷새 동안 흙을 파 나르며 성벽 밑을 파고들었다. 성벽 한쪽이 기우뚱했다.")
        M.add_merit(world, p["id"], 1, "땅굴 작업")
    elif aid == "sg_fire":
        if rng.random() < 0.5:
            sg["morale"] = clamp(sg["morale"] - 10, 0, 100)
            sg["food"] = max(0, sg["food"] - 10)
            facts.append("불화살이 성루에 꽂히고, 곡식 창고 쪽에서 연기가 솟았다.")
            M.add_merit(world, p["id"], 1, "불화살로 성안 창고를 태움")
        else:
            facts.append("쏘아 올린 불화살이 모두 젖은 거적에 막혀 꺼졌다.")
    elif aid == "sg_letter":
        from engine import intrigue
        facts += intrigue.urge_surrender(world, sg, officer)
    elif aid == "sg_hold":
        pass_days(world, 7)
        facts.append("이레 동안 포위망을 지켰다. 성안을 오가는 사람을 하나도 놓치지 않았다.")
        sg["food"] -= 3
    elif aid == "sg_wall":
        att = M.army(world, sg["attacker"])
        kill = int(att["troops"] * rng.uniform(0.01, 0.03) * (1 + mu / 200))
        att["troops"] -= kill
        sg["morale"] = clamp(sg["morale"] + 4, 0, 100)
        facts.append(f"사다리를 밀어 떨어뜨리고 끓는 기름을 부었다. 성벽 아래에 적 {kill}명이 쌓였다.")
        M.add_merit(world, p["id"], 1, "성벽을 지킴")
    elif aid == "sg_sortie":
        att = M.army(world, sg["attacker"])
        if rng.random() < 0.35 + mu / 400:
            kill = int(att["troops"] * rng.uniform(0.03, 0.07))
            att["troops"] -= kill
            att["morale"] = clamp(att["morale"] - 10, 0, 100)
            sg["morale"] = clamp(sg["morale"] + 8, 0, 100)
            facts.append(f"어둠을 타고 적진에 불을 지르고 {kill}명을 베고 돌아왔다.")
        else:
            sg["garrison"] = max(0, sg["garrison"] - rng.randrange(30, 120))
            _injure(world, p, 10, 25, "야습에서 입은 상처")
            facts.append("야습은 들켰다. 많은 사람을 잃고 겨우 성안으로 돌아왔다.")
    elif aid == "sg_ration":
        sg["food"] += 15 if (officer or rng.random() < 0.3 + p["attributes"]["정치"] / 300) else 3
        facts.append("곡식을 아껴 나누기로 했다. 배는 더 고파졌지만 조금 더 버틸 수 있게 되었다.")
    elif aid == "sg_negotiate":
        from engine import intrigue
        facts += intrigue.ask_truce(world, sg)
    elif aid == "sg_flee":
        if rng.random() < 0.4 + p["attributes"]["지력"] / 300:
            if p.get("army"):
                M.leave(world, p["id"], "성을 버리고 달아남")
            nb = sorted(REGIONS[sg["region"]]["neighbors"], key=lambda r: world.regions[r]["security"])[-1]
            p["location"] = nb
            facts.append(f"하수구를 기어 성을 빠져나와 {REGIONS[nb]['name']} 쪽으로 달아났다.")
            world.add_chronicle(f"{REGIONS[sg['region']]['name']} 성을 버리고 달아났다.")
        else:
            facts.append("빠져나가다 성벽 위 순라에게 들켜 다시 끌려 들어왔다.")
    if sg["over"] and world.pending_sack:
        world.siege_scene = None
        world.phase = "world"
        return {"scene_type": "siege", "facts": facts}
    return done("siege")


# ------------------------------------------------------------ 함락 뒤

def sack_scene(world):
    sg = next(s for s in world.sieges if s["id"] == world.pending_sack["siege"])
    world.sack = world.pending_sack
    world.pending_sack = None
    world.phase = "sack"
    return {"scene_type": "sack", "facts": [f"{REGIONS[sg['region']]['name']}의 성이 떨어졌다. 병사들이 성안으로 쏟아져 들어가 집집마다 문을 부수기 시작했다."]}


def sack_candidates(world):
    out = [("sk_loot", "약탈에 끼어들어 재물을 챙긴다"),
           ("sk_stop", "병사들의 약탈을 막아선다"),
           ("sk_protect", "울부짖는 한 집 앞을 가로막아 지켜 준다"),
           ("sk_guard", "사로잡은 적병들을 지키는 일을 맡는다"),
           ("sk_report", "장수에게 달려가 성을 떨어뜨린 공을 아뢴다")]
    return [{"id": i, "label": l, "hint": "함락된 성"} for i, l in out]


def sack(world, aid):
    rng = world.rng
    p = world.player
    sg = next(s for s in world.sieges if s["id"] == world.sack["siege"])
    rid = sg["region"]
    rank = M.rank_of(world, p["id"]) or "병졸"
    facts = []
    reg = world.regions[rid]
    if aid == "sk_loot":
        got = rng.randrange(200, 1500)
        p["wealth"] += got
        reg["prosperity"] = clamp(reg["prosperity"] - 3, 0, 100)
        world.flags.setdefault("infamy", {}).setdefault(rid, 0)
        world.flags["infamy"][rid] += 10
        facts.append(f"부서진 문을 넘어 들어가 궤짝을 뒤졌다. {got}전어치 재물을 챙겼다. 등 뒤에서 누군가 흐느꼈다.")
        world.log_event("loot", [p["id"]], [f"플레이어가 {REGIONS[rid]['name']}에서 약탈에 가담함"], region=rid)
        world.add_chronicle(f"{REGIONS[rid]['name']}이 함락될 때 약탈에 끼어들었다.")
    elif aid == "sk_stop":
        if rank in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군", "장수") or rng.random() < p["attributes"]["매력"] / 250:
            reg["prosperity"] = clamp(reg["prosperity"] + 5, 0, 100)
            facts.append("칼을 뽑아 들고 약탈하는 병사들을 꾸짖었다. 주춤한 병사들이 손을 거두었다.")
            world.flags.setdefault("fame", {}).setdefault(rid, 0)
            world.flags["fame"][rid] += 10
            sup = M.superior(world, p["id"])
            if sup and ("잔혹" in sup["traits"] or "탐욕" in sup["traits"]):
                world.adjust(sup["id"], p["id"], affection=-8)
                facts.append(f"{josa(world.display_name(sup['id']), '이/가')} 쓸데없는 짓을 한다며 못마땅해했다.")
        else:
            facts.append("소리쳐 막아 보았지만, 병졸 하나의 말을 들을 병사는 없었다. 밀쳐져 땅바닥에 나뒹굴었다.")
    elif aid == "sk_protect":
        facts.append("한 집 문 앞을 막아섰다. 안에서 늙은 여인과 아이들이 떨고 있었다. 지나가던 병사들이 혀를 차며 다른 집으로 갔다.")
        world.flags.setdefault("fame", {}).setdefault(rid, 0)
        world.flags["fame"][rid] += 3
    elif aid == "sk_guard":
        facts.append("사로잡힌 적병들을 성 밖 공터에 모아 지켰다. 굶주려 뼈만 남은 이들이 대부분이었다.")
        M.add_merit(world, p["id"], 1, "포로를 지킴")
    else:
        M.add_merit(world, p["id"], 1, "함락 소식을 알림")
        M.review(world, p.get("army"))
        facts.append("장수에게 달려가 성이 떨어졌음을 아뢰었다.")
    world.sack = None
    world.phase = "world"
    return {"scene_type": "routine", "facts": facts}
