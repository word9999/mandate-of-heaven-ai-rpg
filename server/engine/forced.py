"""190년 2월 낙양 천도: 낙양에 사는 주인공에게 동탁의 군사가 들이닥친다.

연의·정사 모두 동탁은 낙양의 백성 수백만을 강제로 장안으로 몰아가고 낙양을 불살랐다.
그때 낙양에 있는 주인공이 '평소처럼' 지내면 몰입이 깨지므로, 끌려갈지·숨을지·달아날지를 고르게 한다.
"""

from data.regions import REGIONS, travel_days
from engine import calendar
from engine.world import clamp, josa

VISIT_TYPES = ("forced_move",)


def maybe_start(world):
    """천도 사건이 일어난 날 불린다. 낙양(하남윤)에 있고 동탁군에 몸담지 않았으면 장면을 연다."""
    p = world.player
    if not p.get("alive") or world.phase not in ("world", "visit") or p.get("location") != "hanam" \
            or world.flags.get("player_traveling"):
        return False
    from engine import military as M
    a = M.army_of(world, p["id"])
    if a and a.get("alive"):
        return False  # 군에 몸담았으면 그 군을 따라간다
    if (p.get("office") or {}).get("pos") and p.get("faction") == "동탁군":
        return False
    from engine.creation import make_npc
    n = make_npc(world, gender="male", age=world.rng.randrange(25, 40), family_type="군인", role="서량 군관",
                 location="hanam", importance=2)
    n["title"] = "서량 군관"
    n["faction"] = "동탁군"
    world.visit = {"type": "forced_move", "npc": n["id"], "day": world.date, "asked": False}
    world.flags["forced_move_190"] = True
    return True


def _kin_here(world):
    from engine import life
    return [c for c in life._kin(world) if c["alive"] and c.get("location") == "hanam"]


def intro(world):
    kin = _kin_here(world)
    lines = ["서량 군사들이 골목마다 들이닥쳤다. '천자께서 장안으로 옮기신다! 백성은 모두 짐을 꾸려 서쪽으로 가라!' "
             "창 자루로 대문을 두드리고, 머뭇거리는 집에는 횃불을 던졌다. 이웃들이 울부짖으며 끌려 나왔다.",
             "궁궐 쪽 하늘이 벌겋게 물들고, 매캐한 연기가 성 안을 덮었다."]
    if kin:
        lines.append("식구들이 겁에 질린 얼굴로 당신만 바라본다.")
    lines.append(f"{josa('서량 군관', '이/가')} 말 위에서 내려다보며 손짓했다. 지체하면 칼을 맞을 기세다.")
    return lines


def visit_candidates(world):
    p = world.player
    kin = _kin_here(world)
    who = "식구를 이끌고 " if kin else ""
    out = [{"id": "fm_go", "label": f"{who}행렬을 따라 장안으로 간다", "hint": "목숨은 건지지만 길은 험하고 가진 것을 잃는다"},
           {"id": "fm_hide", "label": f"{'식구와 함께 ' if kin else ''}북망산 골짜기에 숨어 군사가 지나가기를 기다린다",
            "hint": "들키면 매를 맞고 끌려간다"},
           {"id": "fm_flee", "label": f"밤을 틈타 {'식구와 함께 ' if kin else ''}동쪽으로 달아난다", "hint": "관동의 고을로. 길목에서 붙잡힐 수 있다"}]
    if p["wealth"] >= 2000:
        out.append({"id": "fm_bribe", "label": "군관의 소매에 돈을 찔러 주고 못 본 척해 달라 한다", "hint": "돈이 많이 든다"})
    return out


def _move_kin(world, kin, dest, home=False):
    for c in kin:
        if not c["alive"]:
            continue  # 길에서 숨을 거둔 식구는 옮기지 않는다
        c["location"] = dest
        if home:
            c["home"] = dest


def _dragged(world, kin, facts, beaten=False):
    """장안까지 끌려간다."""
    from engine import actions, life
    p = world.player
    lost = int(p["wealth"] * world.rng.uniform(0.3, 0.6))
    p["wealth"] -= lost
    p["health"] = clamp(p["health"] - (25 if beaten else 12), 5, 100)
    life._end(world)
    world.phase = "world"
    facts.append("수십만이 한 줄로 늘어선 행렬이 서쪽으로 움직였다. 뒤처지는 사람은 서량 기병이 채찍으로 몰아세웠고, "
                 "길가에는 쓰러진 노인과 아이가 그대로 버려져 있었다. 밤이면 군사들이 짐 보따리를 뒤져 쓸 만한 것을 빼앗아 갔다.")
    if lost:
        facts.append(f"가진 돈 가운데 {lost:,}전을 길에서 빼앗겼다.")
    days = travel_days("hanam", "gyeongjo") or 12
    arr = actions._arrive(world, "gyeongjo", days + 6, [])
    p["home"] = "gyeongjo"  # 낙양의 집은 불타 없어졌다
    _move_kin(world, kin, "gyeongjo", home=True)
    world.add_chronicle("동탁에게 쫓겨 낙양에서 장안으로 끌려갔다. 낙양의 집은 불타 없어졌다.")
    facts.append(f"{calendar.days_words(days + 6)} 만에 장안에 닿았다. 낯선 성 밖 움막에 몸을 누였다. 돌아갈 낙양은 이제 없다.")
    return {"scene_type": "arrival", "facts": facts + arr["facts"][1:]}


def visit_resolve(world, aid):
    from engine import actions, life
    rng = world.rng
    p = world.player
    kin = _kin_here(world)
    facts = []
    if aid == "fm_go":
        facts.append("이를 악물고 등짐을 꾸렸다." + (" 식구들의 손을 잡고 행렬에 섞였다." if kin else ""))
        return _dragged(world, kin, facts)
    if aid == "fm_bribe":
        pay = min(p["wealth"], rng.randrange(15, 30) * 100)
        p["wealth"] -= pay
        if rng.random() < 0.75:
            facts.append(f"{pay:,}전을 소매에 찔러 주자 군관은 주위를 한번 둘러보더니 말머리를 돌렸다. '이 집은 비었다!'")
            return _stay(world, kin, facts)
        facts.append(f"군관은 {pay:,}전을 받아 챙기고도 껄껄 웃으며 창끝으로 등을 떠밀었다. 돈만 날렸다.")
        return _dragged(world, kin, facts)
    if aid == "fm_hide":
        odds = 0.55 + (p["attributes"]["지력"] - 50) / 200 - (0.1 if len(kin) >= 3 else 0)
        if rng.random() < odds:
            facts.append("어둠을 틈타 뒷담을 넘어 북망산 골짜기로 숨어들었다. 바위틈에 엎드려 숨을 죽였다. "
                         "군사들의 횃불이 몇 번이나 골짜기 어귀를 훑고 지나갔다.")
            return _stay(world, kin, facts)
        facts.append("골짜기로 숨어들었지만 아이 울음소리에 들키고 말았다. 군사들이 몰려와 몽둥이로 마구 두들겨 패고는 행렬로 끌고 갔다.")
        return _dragged(world, kin, facts, beaten=True)
    # fm_flee
    dest = next((r for r in ("yeongcheon", "hanae", "jinryu") if r in REGIONS["hanam"]["neighbors"]), "yeongcheon")
    if rng.random() < 0.65 + (p["attributes"]["무력"] - 50) / 250:
        life._end(world)
        world.phase = "world"
        facts.append("밤이 깊어지자 불길을 등지고 동쪽 샛길로 빠져나갔다. 관문을 피해 산길로만 걸었다. 뒤를 돌아보니 낙양 하늘이 온통 붉었다.")
        days = travel_days("hanam", dest) or 5
        arr = actions._arrive(world, dest, days + 2, [])
        _move_kin(world, kin, dest)
        world.add_chronicle(f"동탁의 천도 때 낙양을 빠져나와 {REGIONS[dest]['name']}(으)로 피난했다.")
        return {"scene_type": "arrival", "facts": facts + arr["facts"]}
    facts.append("동쪽 길목을 지키던 서량 기병에게 붙잡혔다. 달아나던 놈이라며 채찍이 날아들었다.")
    return _dragged(world, kin, facts, beaten=True)


def _stay(world, kin, facts):
    """숨어서 낙양에 남았다. 사흘 뒤 내려와 보니 성은 잿더미다."""
    from engine import life, simulation
    p = world.player
    life._end(world)
    world.phase = "world"
    simulation.pass_days(world, 3)
    burnt = int(p["wealth"] * 0.15)
    p["wealth"] -= burnt
    p["health"] = clamp(p["health"] - 5, 5, 100)
    facts.append("사흘 밤낮 연기가 하늘을 덮었다. 군사들이 모두 떠난 뒤에야 내려와 보니, 집은 기둥 몇 개만 시커멓게 남아 있었다. "
                 "곳간의 곡식도 반은 타 버렸다. 텅 빈 성 안에는 까마귀 소리뿐이었다.")
    if burnt:
        facts.append(f"묻어 두지 못한 돈 {burnt:,}전어치가 불에 녹아 버렸다.")
    try:
        from engine import economy
        for rid in list(p.get("granary", {}) or {}):
            if rid == "hanam":
                economy.add_granary(p, rid, -economy.granary(p, rid) / 2)
    except Exception:  # noqa: BLE001 — 곡식 장부가 없는 판도 있다
        pass
    world.add_chronicle("동탁의 천도 때 숨어서 낙양에 남았다. 집은 불타 버렸다.")
    return {"scene_type": "time_skip", "facts": facts}
