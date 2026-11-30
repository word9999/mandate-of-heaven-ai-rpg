"""4단계: 전투, 일기토, 포로.

- 전투는 세 합(合)으로 진행된다. 한 합마다 플레이어는 자기 계급과 권한 안에서 행동을 고른다.
  권한 밖의 명령도 외칠 수는 있지만, 따르는 사람이 적고 나중에 문책당할 수 있다.
- 일기토는 무력·지친 정도·심리로 판정한다. 실력 차이가 압도적이면 한 합에 끝난다.
- 포로는 항복(겉)과 충성(속)을 따로 기록한다.
- 긴급한 장면에는 제한 시간이 있다. 시간이 지나면 성격대로 몸이 먼저 움직인다.
"""

from data import appearance as A
from data.regions import REGIONS
from engine import military as M
from engine.world import clamp, josa

HOSTILE = {frozenset(x) for x in [("관군", "황건"), ("탁현 의용군", "황건"), ("관군", "양주 반란군"), ("사병", "황건"),
                                  ("관군", "반란군"), ("탁현 의용군", "반란군"),
                                  # 185년 이후 (engine/history2.py)
                                  ("관군", "장순 반란군"), ("관군", "백파적"), ("동탁군", "관동군"), ("관동군", "황건"),
                                  ("동탁군", "백파적"), ("관군", "구성의 무리"),
                                  # 193년 이후 (engine/history3.py). 늘 적인 사이만 여기 두고,
                                  # 동맹과 적대가 바뀌는 사이(조조-유비, 조조-원소…)는 사건이 world.flags["war"]로 정한다
                                  ("원소군", "공손찬군"), ("조조군", "황건"), ("원소군", "흑산적"), ("조조군", "이각군"),
                                  ("손책군", "유요군"), ("손책군", "산월"), ("손권군", "산월")]}


def hostile(fa, fb, world=None):
    """두 세력이 서로 적인가. world를 주면 사건으로 생긴 전쟁·화친도 본다."""
    pair = frozenset((fa, fb))
    if world is not None:
        flags = world.flags
        if any(frozenset(x) == pair for x in flags.get("peace", [])):
            return False
        if any(frozenset(x) == pair for x in flags.get("war", [])):
            return True
    return pair in HOSTILE


def _heroes(world, a):
    """그 부대에 있는 이름난 무장(무력 85 이상, 플레이어 제외)."""
    from engine.duel import NO_DUEL  # 동탁·원소 같은 군주는 몸소 적병을 베고 다니지 않는다
    return [c for c in world.characters.values()
            if c["alive"] and c.get("army") == a["id"] and c["id"] != world.player_id and c["attributes"]["무력"] >= 85
            and c.get("key") not in NO_DUEL]


def _power(world, a):
    cmd = world.characters.get(a["commander"]) or {}
    tong = (cmd.get("attributes") or {}).get("통솔", 40)
    base = a["troops"] * (0.5 + a["training"] / 200) * (0.4 + a["morale"] / 160) * (0.7 + tong / 250) * (1 - a["fatigue"] / 250)
    # 한 사람이 천 명을 당한다는 맹장의 몫
    base += sum((h["attributes"]["무력"] - 80) * 300 for h in _heroes(world, a))
    return max(1.0, base)


def _hero_round(world, a, b, facts):
    """맹장이 적진을 휘젓는다. 적장보다 강하면 적장을 베어 적의 기세를 꺾을 수 있다."""
    rng = world.rng
    for h in _heroes(world, a):
        b["morale"] = clamp(b["morale"] - 6, 0, 100)
        foe = world.characters.get(b["commander"])
        if foe and foe["alive"] and rng.random() < 0.35 and h["attributes"]["무력"] > foe["attributes"]["무력"] + 10:
            if foe.get("historical"):
                # 역사 인물인 총대장은 남의 손(NPC 맹장)에 함부로 죽지 않는다. 큰 역사는 역사 사건과 플레이어의 손이 바꾼다
                b["morale"] = clamp(b["morale"] - 25, 0, 100)
                facts.append(f"저편에서 {josa(world.display_name(h['id']), '이/가')} 적진을 가르고 들어가 "
                             f"{world.display_name(foe['id'])}의 깃발을 꺾었다. 적장은 겨우 몸을 빼 달아났고, 적이 크게 술렁였다.")
                return
            foe["alive"] = False
            foe["death_cause"] = f"싸움터에서 {h['name']}에게 베임"
            from engine import death
            death.record(world, foe, kind="전사", killer=h["id"])
            foe["location"] = None
            b["commander"] = None
            b["morale"] = clamp(b["morale"] - 25, 0, 100)
            world.log_event("death", [foe["id"], h["id"]], [f"{{p:{foe['id']}|이/가}} {{p:{h['id']}}}의 손에 죽었다"], cause="전투")
            facts.append(f"저편에서 {josa(world.display_name(h['id']), '이/가')} 적진을 가르고 들어가 {josa(world.display_name(foe['id']), '을/를')} 단칼에 베어 넘겼다. 적이 크게 술렁였다.")
            return
        facts.append(f"{josa(world.display_name(h['id']), '이/가')} 휘두르는 무기 앞에 적병들이 추풍낙엽처럼 쓰러졌다.")
        return


# ------------------------------------------------------------ 전투 시작

def start(world, aid_a, aid_b, hook=None):
    a, b = M.army(world, aid_a), M.army(world, aid_b)
    world.battle = {"a": aid_a, "b": aid_b, "round": 1, "rounds": 3, "region": a["location"], "hook": hook,
                    "start_troops": [a["troops"], b["troops"]], "kills": 0, "orders_broken": 0}
    world.phase = "battle"
    cmd_b = world.characters.get(b["commander"])
    facts = [
        f"{a['name']} {a['troops']}명과 {b['name']} {b['troops']}명이 {REGIONS[a['location']]['name']} 들판에서 마주쳤다.",
        "북소리가 울리고 깃발이 앞으로 기울었다.",
    ]
    if cmd_b:
        facts.append(f"적진 한가운데에 {world.display_name(cmd_b['id'])}의 깃발이 보인다.")
    rank = M.rank_of(world, world.player_id)
    facts.append(f"당신은 {a['name']}의 {rank}이다." if rank else "")
    from engine import council
    council.apply_plan(world, a, b, facts)  # 군막 회의에서 정한 계책이 싸움에 들어간다
    world.log_event("battle_start", [x for x in (a["commander"], b["commander"]) if x],
                    [f"{josa(a['name'], '과/와')} {josa(b['name'], '이/가')} 싸움을 벌였다"], region=a["location"])
    from engine import duel as DU
    if DU.maybe_enemy_challenge(world, a, b, facts):  # 적장이 진 앞에 나와 도발한다
        ch = world.battle["challenge"]["foe"]
        return {"scene_type": "danger", "facts": [f for f in facts if f], "focus_npc": ch}
    return {"scene_type": "battle", "facts": [f for f in facts if f], "timer": 15,
            "focus_npc": b["commander"] if cmd_b and cmd_b.get("historical") else None}


def challenge_candidates(world):
    from engine import duel as DU
    return DU.challenge_candidates(world)


def challenge_option(world):
    from engine import duel as DU
    return DU.challenge_option(world)


def challenge(world, aid):
    from engine import duel as DU
    return DU.challenge(world, aid)


def candidates(world):
    rank = M.rank_of(world, world.player_id) or "병졸"
    if rank in M.STAFF:
        # 막부의 모사는 창을 들고 뛰어들지 않는다: 장수 곁에서 싸움을 읽는다
        out = [("bt_advise", "장수 곁에서 싸움의 흐름을 읽고 계책을 아뢴다"),
               ("bt_hold", "본진에 남아 장막과 군량 수레를 지킨다"),
               ("bt_help", "다친 군사들을 뒤로 물리는 일을 돌본다")]
        call = challenge_option(world)
        if call:
            out.append(call)
        return [{"id": i, "label": l, "hint": "전투 중 행동"} for i, l in out]
    officer = rank in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군", "장수")
    out = [
        ("bt_charge", "앞장서 적진으로 뛰어든다" if not officer else "맡은 군사를 이끌고 앞장서 돌격한다"),
        ("bt_hold", "대열을 지키며 밀려드는 적을 막는다"),
        ("bt_hunt", "적장의 깃발을 향해 파고든다"),
    ]
    if officer:
        out.append(("bt_flank", "군사를 돌려 적의 옆구리를 친다"))
        out.append(("bt_retreat", "물러나라고 명한다"))
    else:
        out.append(("bt_shout", "주변 병사들에게 함께 돌격하자고 외친다"))
        out.append(("bt_shirk", "몸을 낮추고 슬그머니 뒤로 빠진다"))
    out.append(("bt_help", "쓰러진 전우를 끌어내 돕는다"))
    # 9단계: 희박한 선택지 — 작은 힘으로 큰 적의 본진을 흔든다 (적을 전멸시키는 것이 아니라 혼란과 기세가 목표)
    out.insert(3, ("bt_raid", "결사대를 이끌고 적의 본진을 기습한다" if officer else "날랜 병사 몇과 적진 깊숙이 숨어들어 불을 지른다"))
    sight = insight(world)
    if sight:
        out.insert(0, ("bt_insight", sight))
    call = challenge_option(world)
    if call:
        out.insert(1, call)
    return [{"id": i, "label": l, "hint": "전투 중 행동" if i != "bt_insight" else "싸움터의 눈. 지금만 보이는 틈"} for i, l in out]


# ------------------------------------------------------------ 싸움터의 눈 (통솔): 그 순간에만 보이는 틈
INSIGHTS_OFFICER = [
    "적 왼쪽 진의 깃발이 어지럽게 흔들린다. 무너지기 직전이다 — 그 틈으로 군사를 몰아넣는다",
    "적의 화살이 뜸해졌다. 화살이 떨어진 것이다 — 방패를 거두고 단숨에 거리를 좁힌다",
    "적 후군에서 흙먼지가 인다. 군량 수레를 옮기는 중이다 — 날랜 군사를 돌려 수레를 친다",
    "해를 등진 쪽은 우리다. 적은 눈이 부셔 화살이 빗나간다 — 지금 정면으로 밀어붙인다",
    "적장의 깃발이 뒤로 물렸다. 대열이 명을 기다리며 머뭇거린다 — 그 빈자리를 향해 찌른다",
    "적의 오른쪽 대열은 갓 끌려온 장정들이다. 발이 맞지 않는다 — 그쪽만 골라 몰아친다",
]
INSIGHTS_SOLDIER = [
    "앞의 적 서넛이 서로 어깨가 엇갈렸다 — 그 틈을 비집고 들어가 대열을 가른다",
    "옆 대열 적병들이 지쳐 창끝이 처졌다 — 곁의 병사들을 끌고 그쪽을 친다",
]


def insight(world):
    """이번 합에 '보이는' 틈 (통솔이 높을수록 자주, 장교일수록 크게). 같은 합에서는 한 번만 정한다."""
    bt = world.battle
    if not bt:
        return None
    if bt.get("insight_round") == bt.get("round"):
        return bt.get("insight")
    p = world.player
    rank = M.rank_of(world, p["id"]) or "병졸"
    officer = rank in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군", "장수")
    lead, wit = p["attributes"]["통솔"], p["attributes"]["지력"]
    chance = clamp((lead - 50) / 45 + (wit - 50) / 250, 0.0, 0.9) * (1.0 if officer else 0.5)
    bt["insight_round"] = bt.get("round")
    bt["insight"] = world.rng.choice(INSIGHTS_OFFICER if officer else INSIGHTS_SOLDIER) if world.rng.random() < chance else None
    return bt["insight"]


def insight_odds(world):
    """본 틈이 맞을 가능성: 통솔·훈련·적의 사기. 통솔이 낮은데 우연히 본 틈은 맞기 어렵다 (희박하면 Java 문제)."""
    bt = world.battle
    p = world.player
    a, b = M.army(world, bt["a"]), M.army(world, bt["b"])
    odds = 0.45 + (p["attributes"]["통솔"] - 50) / 120 + a["training"] / 400 + (60 - b["morale"]) / 300 - 0.12
    return clamp(odds, 0.05, 0.92)


def raid_odds(world):
    """결사대 기습의 가능성. 병력 수만이 아니라 지휘·무예·훈련·적의 사기와 피로·밤낮을 함께 본다."""
    bt = world.battle
    p = world.player
    a, b = M.army(world, bt["a"]), M.army(world, bt["b"])
    rank = M.rank_of(world, p["id"]) or "병졸"
    import math
    my = raid_size(world)
    eff = my * (0.5 + a["training"] / 100)
    # 병력 비율은 로그 눈금으로 본다: 10명으로 1천 진영(희박), 8백으로 10만(장료의 합비, 희박), 5명으로 3만(거의 불가능)
    odds = 0.03 + min(0.2, 0.045 * math.log10(eff / max(1, b["troops"]) * 2000 + 1))
    odds += (p["attributes"]["통솔"] + p["attributes"]["무력"] - 100) / 700
    odds += (60 - b["morale"]) / 300 + b.get("fatigue", 0) / 400
    if world.part >= 2:  # 저녁·밤의 기습
        odds += 0.04
    return clamp(odds, 0.004, 0.6)


def raid_size(world):
    """결사대의 머릿수: 장수는 정예 1할, 장교는 맡은 군사, 병졸·오장은 자원한 날랜 병사 스물 남짓."""
    a = M.army(world, world.battle["a"])
    rank = M.rank_of(world, world.player_id) or "병졸"
    if rank == "장수":
        return max(20, int(a["troops"] * 0.1))
    return max(20, M.RANK_TROOPS.get(rank, 0))


def gamble_odds(world):
    """일기토에서 목숨을 건 단 한 번의 일격."""
    d = world.duel
    p = world.player
    foe = world.characters[d["foe"]]
    return clamp(0.42 + (p["attributes"]["무력"] - foe["attributes"]["무력"]) / 80 + (d["me"] - d["him"]) / 500, 0.003, 0.9)


def escape_odds(world):
    p = world.player
    cp = world.captive
    return clamp(0.15 + (p["attributes"]["지력"] + p["attributes"]["무력"]) / 450 + (0.3 if cp.get("fake") else 0)
                 + (cp["treatment"] - 50) / 300, 0.0, 0.95)


def default_choice(world):
    """시간 안에 고르지 못했을 때 성격대로 움직인다."""
    p = world.player
    if world.phase == "duel":
        return "d_defend"
    if world.phase == "battle":
        if p["personality"]["대담"] >= 65 or "전투광" in p["traits"] or "피에 굶주림" in p["traits"]:
            return "bt_charge"
        if "겁쟁이" in p["traits"]:
            return "bt_shirk" if M.rank_of(world, p["id"]) in ("병졸", "오장", "십장", "대솔") else "bt_hold"
        return "bt_hold"
    return None


def _injure(world, ch, lo, hi, what):
    dmg = world.rng.randrange(lo, hi)
    ch["health"] = clamp(ch["health"] - dmg, 0, 100)
    ch["injuries"].append(what)
    A.change_current(ch["appearance"], "injuries", list(ch["injuries"]), "전투", world.date_text(False))
    return dmg


# ------------------------------------------------------------ 한 합

def resolve(world, aid):
    rng = world.rng
    bt = world.battle
    p = world.player
    a, b = M.army(world, bt["a"]), M.army(world, bt["b"])
    if aid == "bt_call":  # 주인공이 진 앞에 나가 적장을 불러낸다
        from engine import duel as DU
        foe = DU._champion(world, b)
        if foe:
            return DU._call(world, foe, [])
    rank = M.rank_of(world, p["id"]) or "병졸"
    officer = rank in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군", "장수")
    my_troops = M.RANK_TROOPS.get(rank, 0) if rank != "장수" else a["troops"]
    from engine import arms
    mu = p["attributes"]["무력"] + arms.bonus(world, mounted(world))  # 손에 든 무기·손에 익은 정도·말
    facts, morale_a, bonus_b_loss, inj_risk, kills = [], 0, 0.0, 0.12, 0
    sup = M.superior(world, p["id"])
    sup_sees = sup and sup.get("alive") and rng.random() < 0.5

    if aid == "bt_charge":
        kills = max(0, int((mu - 30) / 12 + rng.randrange(-1, 3)))
        inj_risk = 0.3 * (1 - mu / 160)
        morale_a += 4 if officer else 2
        bonus_b_loss += my_troops / max(1, a["troops"]) * 0.5
        facts.append("창끝을 앞세우고 적의 대열로 뛰어들었다." + (f" 뒤따르는 {my_troops}명의 함성이 등을 밀었다." if officer and my_troops else ""))
    elif aid == "bt_hold" and rank in M.STAFF:
        inj_risk = 0.04
        facts.append("본진에 남아 장막과 군량 수레 둘레에 군사들을 세웠다. 화살이 날아들 때마다 문서 궤짝을 수레 밑으로 밀어 넣게 했다. "
                     "싸움터의 함성은 장막 너머에서 밀려왔다 밀려갔다.")
    elif aid == "bt_hold":
        kills = max(0, int((mu - 40) / 20 + rng.randrange(0, 2)))
        inj_risk = 0.12
        morale_a += 1
        facts.append("방패를 맞대고 발을 땅에 박은 채 밀려오는 적을 받아 냈다.")
    elif aid == "bt_help":
        inj_risk = 0.15
        morale_a += 1
        mates = M.comrades(world) or [c for c in world.characters.values() if c.get("army") == a["id"] and c["id"] != p["id"]
                                       and c["alive"] and c["id"] != a.get("commander") and not c.get("historical")]
        if mates:
            m = rng.choice(mates)
            world.adjust(m["id"], p["id"], affection=15, trust=10)
            facts.append(f"피투성이로 쓰러진 {josa(world.display_name(m['id']), '을/를')} 둘러메고 대열 뒤로 끌어냈다.")
            M.add_merit(world, p["id"], 1, "쓰러진 전우를 구함", witnesses=[m["id"]])
        else:
            facts.append("쓰러진 병사 하나를 끌어내 대열 뒤로 옮겼다.")
    elif aid == "bt_hunt":
        inj_risk = 0.3
        from engine import duel as DU
        foe = DU._champion(world, b) or (_champion(world, b) if not (world.characters.get(b.get("commander")) or {}).get("key") in DU.NO_DUEL else None)
        if foe is None:
            from engine.creation import make_npc
            foe = make_npc(world, gender="male", age=world.rng.randrange(25, 45), family_type="군인", role="군관",
                           location=b["location"], importance=3)  # '새끼줄로 허리를 동인 도적의 몰골'이던 관군·군웅의 부장
            foe["title"] = "적의 장수"
            foe["attributes"]["무력"] = clamp(foe["attributes"]["무력"] + 20, 0, 100)
            foe["faction"] = b["faction"]
            foe["army"] = b["id"]
        if foe and foe["id"] in bt.get("dueled", []):
            foe = None  # 이미 겨룬 적장: 이번엔 그 깃발 아래까지 닿지 못한다
        if foe and rng.random() < clamp(0.15 + mu / 160, 0.1, 0.85):
            facts.append(f"적을 헤치고 나아가 마침내 {josa(world.display_name(foe['id']), '과/와')} 마주 섰다. 둘레의 병사들이 저절로 물러나 자리를 비웠다.")
            from engine import duel as DU
            return DU.start(world, foe, facts)
        kills = max(0, int((mu - 35) / 12 + rng.randrange(-1, 2)))
        facts.append("적장의 깃발 쪽으로 파고들었지만 겹겹이 막아서는 적에 가로막혔다.")
    elif aid == "bt_shirk":
        inj_risk = 0.04
        facts.append("몸을 낮추고 슬그머니 대열 뒤쪽으로 물러났다.")
        bt["shirked"] = bt.get("shirked", 0) + 1  # 몸을 사린 싸움으로 이름이 나지는 않는다 (renown.from_battle)
        if sup_sees:
            world.adjust(sup["id"], p["id"], trust=-15, respect=-10)
            M.add_merit(world, p["id"], -2, "싸움터에서 몸을 사림", witnesses=[sup["id"]])
            facts.append(f"{josa(world.display_name(sup['id']), '이/가')} 그 모습을 노려보았다.")
    elif aid == "bt_shout":
        if rng.random() < 0.2 + p["attributes"]["매력"] / 200:
            n = rng.randrange(5, 30)
            morale_a += 3
            bonus_b_loss += n / max(1, a["troops"]) * 0.5
            facts.append(f"외침에 주변 병사 {n}명 남짓이 함께 함성을 지르며 내달렸다.")
            M.add_merit(world, p["id"], 1, "병사들을 이끌고 돌격함")
            if sup_sees and "오만" in sup["traits"]:
                world.adjust(sup["id"], p["id"], affection=-6)
                facts.append(f"{josa(world.display_name(sup['id']), '이/가')} 제 자리도 아닌데 나선다며 눈살을 찌푸렸다.")
        else:
            facts.append("목청껏 외쳤지만, 병졸 하나의 외침에 움직이는 이는 없었다.")
        kills = max(0, int((mu - 35) / 15))
    elif aid == "bt_flank":
        inj_risk = 0.2
        bonus_b_loss += my_troops / max(1, a["troops"]) * 1.2
        morale_a += 3
        facts.append(f"맡은 {my_troops}명을 이끌고 비탈을 돌아 적의 옆구리를 들이쳤다.")
        M.add_merit(world, p["id"], 2, "부대를 이끌고 적의 옆구리를 침")
    elif aid == "bt_retreat":
        if rank == "장수":
            facts.append("징을 울려 군사를 물렸다.")
            return _end(world, winner="b", facts=facts, retreat=True)
        bt["orders_broken"] += 1
        a["morale"] = clamp(a["morale"] - 8, 0, 100)
        facts.append(f"장수의 명도 없이 맡은 군사 {my_troops}명을 뒤로 물렸다. 옆 대열이 흔들렸다.")
        if sup:
            world.adjust(sup["id"], p["id"], trust=-25)
            M.add_merit(world, p["id"], -4, "명령 없이 군사를 물림 (군령 위반)", witnesses=[sup["id"]])

    elif aid == "bt_advise":
        inj_risk = 0.02
        cmd = world.characters.get(a.get("commander"))
        cn = world.display_name(cmd["id"]) if cmd else "장수"
        if rng.random() < 0.25 + p["attributes"]["지력"] / 200:
            b["morale"] = clamp(b["morale"] - 10, 0, 100)
            morale_a += 4
            bonus_b_loss += 0.2
            M.add_merit(world, p["id"], 2, "싸움 중에 계책을 아룀", witnesses=[cmd["id"]] if cmd else [])
            facts.append(f"적의 오른쪽 깃발이 자꾸 뒤를 돌아보는 것을 보고 {cn}에게 아뢰었다. {josa(cn, '이/가')} 북을 울려 그쪽으로 군사를 몰았다. 적의 대열이 크게 흔들렸다.")
        else:
            facts.append(f"싸움의 흐름을 읽어 {cn}에게 아뢰었으나, 북소리와 함성에 묻혀 말이 닿지 않았다. {josa(cn, '은/는')} 제 뜻대로 군사를 부렸다.")
    elif aid == "bt_insight":
        from engine import javaquiz
        seen = bt.get("insight") or "적의 틈"
        bt["insight"] = None
        ok = javaquiz.take(world, "bt_insight") or ("success" if rng.random() < insight_odds(world) else "fail")
        if ok in ("success", "partial"):
            b["morale"] = clamp(b["morale"] - (25 if ok == "success" else 10), 0, 100)
            bonus_b_loss += (0.5 if officer else 0.15) + my_troops / max(1, a["troops"])
            morale_a += 6
            kills = max(1, int((mu - 30) / 12))
            inj_risk = 0.15
            M.add_merit(world, p["id"], 5 if officer else 2, "싸움의 흐름을 읽고 적의 빈틈을 찌름", witnesses=[sup["id"]] if sup else [])
            facts.append(f"({seen.split(' — ')[0]}) 당신이 본 것이 맞았다. "
                         + ("명을 내리자 군사들이 그 틈으로 쏟아져 들어갔고, 적의 대열이 종잇장처럼 찢어졌다." if officer
                            else "곁의 병사들과 함께 파고들자 적의 대열 한 귀퉁이가 무너졌다."))
            if sup and sup.get("alive"):
                world.adjust(sup["id"], p["id"], respect=8, trust=5)
        else:
            lost = int((my_troops or 10) * rng.uniform(0.1, 0.3))
            a["troops"] = max(1, a["troops"] - lost)
            a["losses"] += lost
            morale_a -= 4
            inj_risk = 0.35
            facts.append(f"({seen.split(' — ')[0]}) 틈이라 본 것은 적이 일부러 벌려 둔 미끼였다. 파고든 군사 {lost}명이 매복에 걸려 쓰러졌다.")
    elif aid == "bt_raid":
        from engine import javaquiz
        res = javaquiz.take(world, "bt_raid") or ("success" if rng.random() < raid_odds(world) else "fail")
        n = raid_size(world)
        if res == "success":
            b["morale"] = clamp(b["morale"] - 35, 0, 100)
            bonus_b_loss += 0.6
            morale_a += 8
            kills = max(1, int((mu - 20) / 10))
            inj_risk = 0.2
            M.add_merit(world, p["id"], 10 if rank in ("병졸", "오장", "십장", "대솔") else 6, "결사대로 적의 본진을 기습해 크게 흔듦")
            facts.append(f"{n}명 남짓이 어둠처럼 적진을 파고들었다. 본진 막사에 불길이 치솟고, 적은 아군이 몇 만인 줄 알고 저희끼리 밟고 밟혔다.")
            world.add_chronicle("결사대로 적의 본진을 기습해 적을 크게 흔들었다.")
        elif res == "partial":
            b["morale"] = clamp(b["morale"] - 12, 0, 100)
            bonus_b_loss += 0.15
            kills = max(0, int((mu - 30) / 15))
            inj_risk = 0.45
            M.add_merit(world, p["id"], 3, "적진 기습")
            facts.append("적진 깊숙이 들어가 군량 수레 몇 대에 불을 붙였지만, 곧 들켜 쫓겨 나왔다. 적의 한쪽 대열이 술렁였다.")
        else:
            lost = int(n * rng.uniform(0.5, 0.9))
            a["troops"] = max(1, a["troops"] - lost)
            a["losses"] += lost
            morale_a -= 5
            inj_risk = 0.8
            facts.append(f"기습은 들켰다. 기다리던 적의 화살이 쏟아져, 함께 간 {n}명 가운데 {lost}명이 돌아오지 못했다.")

    # 개인의 싸움
    if kills:
        bt["kills"] += kills
        M.add_merit(world, p["id"], round(kills * 0.4, 1), f"적 {kills}명을 벰", witnesses=[sup["id"]] if sup_sees else [])
        facts.append(f"이 합에서 당신의 손에 쓰러진 적이 {kills}명이었다.")
    from engine import growth
    if kills or aid in ("bt_charge", "bt_hold", "bt_help"):
        if growth.combat(world, foe_mu=50, won=bool(kills), weight=min(2.0, 0.6 + kills * 0.25)):
            facts.append("칼끝이 오가는 사이 몸이 먼저 배웠다. 다음 적의 창이 어디로 올지 조금 더 일찍 보였다.")
    if rng.random() < inj_risk:
        where = rng.choice(["왼팔", "어깨", "허벅지", "옆구리", "이마"])
        dmg = _injure(world, p, 8, 30, f"{where}의 칼자국")
        facts.append(f"{where}에 칼이 스쳤다." + (" 피가 철철 흘렀다." if dmg > 18 else ""))
        if p["health"] <= 0:
            p["alive"] = False
            p["death_cause"] = "싸움터에서 전사"
            world.phase = "dead"
            world.battle = None
            world.log_event("death", [p["id"]], ["플레이어가 싸움터에서 전사했다"], cause="전투")
            return {"scene_type": "death", "facts": facts + ["눈앞이 하얗게 바래 갔다."]}

    # 맹장들
    _hero_round(world, a, b, facts)
    _hero_round(world, b, a, facts)
    # 군대끼리의 싸움
    pa, pb = _power(world, a), _power(world, b)
    # 한 합에 잃는 병력: 제 병력의 일부를, 힘의 비율만큼 잃는다
    loss_a = min(a["troops"], int(a["troops"] * rng.uniform(0.05, 0.12) * (pb / (pa + pb)) * 2))
    loss_b = min(b["troops"], int(b["troops"] * rng.uniform(0.05, 0.12) * (pa / (pa + pb)) * 2 * (1 + bonus_b_loss)))
    a["troops"] -= loss_a
    b["troops"] -= loss_b
    a["losses"] += loss_a
    b["losses"] += loss_b
    a["morale"] = clamp(a["morale"] + morale_a - int(loss_a / max(1, a["troops"] + loss_a) * 60), 0, 100)
    b["morale"] = clamp(b["morale"] - int(loss_b / max(1, b["troops"] + loss_b) * 60), 0, 100)
    facts.append(f"이 합이 끝났을 때 아군은 {loss_a}명, 적은 {loss_b}명을 잃었다.")
    cs = M.comrades(world)
    if cs and aid not in ("bt_help",):
        c = rng.choice(cs)
        heavy = loss_a / max(1, a["troops"] + loss_a)
        if rng.random() < min(0.12, heavy * 0.8):
            c["alive"] = False
            c["death_cause"] = "싸움터에서 전사"
            c["location"] = None
            world.log_event("death", [c["id"], p["id"]], [f"전우 {{p:{c['id']}|이/가}} 싸움터에서 쓰러졌다"], cause="전사",
                            region=a.get("location"))
            world.add_chronicle(f"전우 {josa(c['name'], '이/가')} 싸움터에서 죽었다.")
            facts.append(f"곁에서 함께 창을 내지르던 전우 {josa(c['name'], '이/가')} 적의 창에 가슴을 꿰뚫렸다. "
                         "손을 뻗었지만 밀려드는 대열에 휩쓸려 그 자리를 지킬 수 없었다.")
        elif rng.random() < 0.3:
            facts.append(rng.choice([f"전우 {josa(c['name'], '이/가')} 곁에서 방패를 맞대고 버텼다. 서로 등을 맡긴 채였다.",
                                     f"흙먼지 속에서 전우 {c['name']}의 고함이 들렸다. 아직 살아 있었다.",
                                     f"전우 {josa(c['name'], '이/가')} 당신 옆구리로 들어오던 창을 쳐 냈다."]))
    if b["morale"] < 25 or b["troops"] < bt["start_troops"][1] * 0.35:
        return _end(world, "a", facts)
    if a["morale"] < 25 or a["troops"] < bt["start_troops"][0] * 0.35:
        return _end(world, "b", facts)
    if bt["round"] >= bt["rounds"]:
        return _end(world, "a" if _power(world, a) >= _power(world, b) * 0.9 else "b", facts)
    bt["round"] += 1
    facts.append("적이 다시 대열을 가다듬는다." if b["morale"] > 45 else "적의 대열이 흔들리기 시작했다.")
    return {"scene_type": "battle", "facts": facts, "timer": 15}


def _champion(world, b):
    cmd = world.characters.get(b["commander"])
    if cmd and cmd["alive"]:
        return cmd
    from engine.creation import make_npc
    foe = make_npc(world, gender="male", age=world.rng.randrange(25, 45), family_type="농민" if b["faction"] in ("황건", "백파적", "흑산적", "산월") else "군인",
                   role="도적" if b["faction"] in ("황건", "백파적", "흑산적", "산월") else "군관", location=b["location"], importance=3)
    foe["title"] = "적의 장수"
    foe["attributes"]["무력"] = clamp(foe["attributes"]["무력"] + 20, 0, 100)
    foe["faction"] = b["faction"]
    return foe


def _end(world, winner, facts, retreat=False):
    rng = world.rng
    bt = world.battle
    a, b = M.army(world, bt["a"]), M.army(world, bt["b"])
    p = world.player
    win = winner == "a"
    if bt.get("hook"):
        world.flags[f"battle_{bt['hook']}"] = "win" if win else "loss"
    loser = b if win else a
    loser["morale"] = clamp(loser["morale"] - 20, 0, 100)
    collapsed = False
    if loser["troops"] < 200 or (loser["faction"] == "황건" and win and loser["troops"] < bt["start_troops"][1] * 0.4):
        M.collapse(world, loser)
        collapsed = True
    facts.append("적이 무너져 달아나기 시작했다. 승리다." if win else ("아군이 물러난다." if retreat else "아군의 대열이 무너졌다. 패배다."))
    from engine import renown  # 공의 크기만큼 소문이 퍼진다
    d = renown.from_battle(world, bt, a, b, win, collapsed)
    if d and d["tier"] >= 2:
        facts.append("싸움이 끝나자 병사들이 당신을 힐끔거리며 수군거렸다. 오늘 일은 입에서 입으로 멀리 퍼져 나갈 것이다.")
    elif d:
        facts.append("곁에서 싸운 병사 몇이 당신 쪽을 보며 혀를 내둘렀다.")
    world.log_event("battle_end", [x for x in (a["commander"], b["commander"]) if x],
                    [f"{josa(a['name'], '이/가')} {'이겼다' if win else '졌다'} (아군 남은 병력 {a['troops']}, 적 {b['troops']})"],
                    region=a["location"])
    from engine import council
    facts += council.after_battle(world, a, win)  # 계책의 공과 탓
    world.battle = None
    world.phase = "world"
    if win:
        M.add_merit(world, p["id"], 1, "싸움에서 이김")
        from engine import bonds
        place = REGIONS[a["location"]]["name"] if a.get("location") in REGIONS else "그"
        for c in world.characters.values():
            if c.get("historical") and c["alive"] and c.get("army") == a["id"]:
                bonds.add(world, c["id"], "fought", f"{place} 싸움에서 그의 군에 섞여 함께 싸워 이겼다")
        world.add_chronicle(f"{REGIONS[a['location']]['name']}에서 {josa(b['name'], '과/와')} 싸워 이겼다.")
    else:
        world.add_chronicle(f"{REGIONS[a['location']]['name']}에서 {b['name']}에게 졌다.")
        if not retreat and rng.random() < 0.35 * (1 - p["attributes"]["무력"] / 200):
            world.captive = {"by": b["id"], "since": world.date, "treatment": 50, "fake": False}
            world.phase = "captive"
            facts.append("달아나던 길에 적에게 둘러싸여 밧줄에 묶였다.")
            world.add_chronicle(f"{b['name']}에게 사로잡혔다.")
            return {"scene_type": "captive", "facts": facts}
    M.review(world, a["id"])
    return {"scene_type": "battle_end", "facts": facts}


# ------------------------------------------------------------ 일기토

def mounted(world):
    """주인공이 말을 타고 싸우나: 장수·군사마·군후이거나 말을 가졌을 때만. 병졸은 걸어서 싸운다."""
    p = world.player
    if (p.get("goods") or {}).get("horse"):
        return True
    return M.rank_of(world, p["id"]) in ("장수", "편장군", "중랑장", "교위", "군사마", "군후")


ON_FOOT = (("말머리를 돌려 아군 쪽으로", "몸을 빼어 아군 쪽으로"), ("말머리를 돌려", "몸을 돌려"),
           ("말에서 떨어졌다", "땅바닥에 나뒹굴었다"), ("말에서 끌어내렸다", "땅바닥에 메어꽂았다"))


def duel_candidates(world):
    if world.duel and not world.duel.get("spar"):
        # 일기토는 주인공이 싸우고 플레이어는 지켜본다 (engine/duel.py)
        from engine import duel as DU
        return DU.candidates(world)
    out = _duel_candidates(world)
    if world.duel and not world.duel.get("spar") and not mounted(world):
        for c in out:
            if c["id"] == "d_flee":
                c["label"] = "몸을 빼어 물러난다"
    return out


def _duel_candidates(world):
    d = world.duel
    out = [("d_attack", "온 힘을 실어 정면으로 내리친다"),
           ("d_feint", "허초로 속여 빈틈을 노린다"),
           ("d_defend", "막으며 상대의 기세가 꺾이기를 기다린다"),
           ("d_taunt" if not d.get("provoked") else "d_disarm",
            "상대를 비웃어 성을 돋운다" if not d.get("provoked") else "무기를 쳐내 사로잡으려 한다"),
           ("d_flee", "말머리를 돌려 물러난다")]
    foe = world.characters.get(d["foe"]) or {}
    if (foe.get("attributes") or {}).get("무력", 0) >= world.player["attributes"]["무력"] + 10:
        # 9단계: 훨씬 센 적장에게 목숨을 건 단 한 번의 일격 (희박한 선택지)
        out[3] = ("d_gamble", "모든 것을 걸고 단 한 번의 일격을 노린다")  # 물러나기는 늘 남긴다
    if d.get("spar"):  # 군주 앞의 겨루기 (engine/lords.py): 목숨을 걸지 않는다
        out = [(i, {"d_disarm": "상대의 창을 쳐내 승부를 낸다", "d_flee": "창을 거두고 졌다고 물러선다"}.get(i, l)) for i, l in out]
        return [{"id": i, "label": l, "hint": "겨루기"} for i, l in out]
    return [{"id": i, "label": l, "hint": "일기토"} for i, l in out]


def _foe_move(world, foe, d):
    tr = foe["traits"]
    if d["him"] < 25 and ("겁쟁이" in tr or foe["personality"]["대담"] < 40):
        return "yield" if world.rng.random() < 0.5 else "flee"
    if d.get("provoked") or "오만" in tr or "충동" in tr or "전투광" in tr or "피에 굶주림" in tr:
        return "attack"
    if "신중" in tr:
        return "defend"
    return world.rng.choice(["attack", "attack", "defend", "feint"])


def duel(world, aid):
    foot = world.duel and not world.duel.get("spar") and not mounted(world)
    if world.duel and not world.duel.get("spar") and (aid == "d_watch" or world.duel.get("new")):
        from engine import duel as DU
        res = DU.watch(world)
    else:
        res = _duel(world, aid)
    if foot and res:
        fs = []
        for f in res.get("facts", []):
            for a, b in ON_FOOT:
                f = f.replace(a, b)
            fs.append(f)
        res = dict(res)
        res["facts"] = fs
    return res


def _duel(world, aid):
    rng = world.rng
    d = world.duel
    if d.get("spar"):  # 군주 앞의 겨루기 — 죽거나 죽이지 않는다
        from engine import lords
        return lords.spar(world, aid)
    p = world.player
    foe = world.characters[d["foe"]]
    fname = world.display_name(foe["id"])
    facts = []
    if aid == "d_flee":
        if rng.random() < 0.5 + (p["attributes"]["무력"] - foe["attributes"]["무력"]) / 100:
            facts.append(f"말머리를 돌려 아군 쪽으로 빠져나왔다. 등 뒤에서 {fname}의 비웃음이 들렸다.")
        else:
            _injure(world, p, 10, 25, "등의 칼자국")
            facts.append(f"돌아서는 순간 {fname}의 칼이 등을 훑고 지나갔다. 가까스로 빠져나왔다.")
        return _duel_back(world, facts)
    if aid == "d_taunt":
        if "오만" in foe["traits"] or "충동" in foe["traits"] or foe["personality"]["대담"] > 60:
            d["provoked"] = True
            facts.append(f"{josa(fname, '이/가')} 얼굴이 시뻘게져 고함을 지르며 달려들 기세다. 막무가내로 덤비면 빈틈이 생길 것이다.")
        else:
            facts.append(f"{josa(fname, '은/는')} 대꾸도 없이 칼끝만 겨누었다.")
        d["round"] += 1
        return {"scene_type": "duel", "facts": facts, "focus_npc": foe["id"], "timer": 8}
    if aid == "d_gamble":
        from engine import javaquiz
        res = javaquiz.take(world, "d_gamble") or ("success" if rng.random() < gamble_odds(world) else "fail")
        if res == "success":
            facts.append(f"숨을 멈추고 {fname}의 칼이 떨어지는 그 한순간을 기다렸다. 몸을 비틀며 내지른 일격이 갑옷의 이음매를 꿰뚫었다.")
            return _duel_win(world, facts)
        if res == "partial":
            d["him"] -= 45
            d["me"] -= 15
            facts.append(f"내지른 일격이 {fname}의 옆구리를 깊이 베었다. 그러나 맞받은 칼에 어깨가 갈라졌다.")
        else:
            d["me"] -= 55
            facts.append(f"모든 것을 건 일격은 허공을 갈랐다. 빈 옆구리로 {fname}의 칼이 파고들었다.")
        d["round"] += 1
        if d["him"] <= 0:
            facts.append(f"마침내 {josa(fname, '이/가')} 무릎을 꺾고 쓰러졌다.")
            return _duel_win(world, facts)
        if d["me"] > 0:
            return {"scene_type": "duel", "facts": facts, "focus_npc": foe["id"], "timer": 8}
        aid = "d_defend"  # 쓰러지는 처리는 아래 공통 흐름으로
    fm = _foe_move(world, foe, d)
    if fm == "yield":
        facts.append(f"{josa(fname, '이/가')} 무기를 내던지고 무릎을 꿇었다. 목숨만 살려 달라고 한다.")
        return _duel_win(world, facts, capture=True)
    if fm == "flee":
        facts.append(f"{josa(fname, '이/가')} 말머리를 돌려 달아났다.")
        return _duel_back(world, facts)
    from engine import arms
    mine = p["attributes"]["무력"] + arms.bonus(world, mounted(world)) + (p["attributes"]["지력"] - 50) / 5 * (aid == "d_feint") + rng.randrange(-12, 13) \
        - (100 - d["me"]) / 10
    his = foe["attributes"]["무력"] + rng.randrange(-12, 13) - (100 - d["him"]) / 10
    if d.get("provoked"):
        his -= 8
    if aid == "d_defend":
        mine -= 5
        if fm == "attack":
            his -= 6
    gap = mine - his
    if aid == "d_disarm":
        if gap > 10:
            facts.append(f"칼등으로 {fname}의 손목을 내리쳐 무기를 떨어뜨리고, 말에서 끌어내렸다.")
            return _duel_win(world, facts, capture=True)
        gap -= 10
    if gap > 35 and aid in ("d_attack", "d_feint"):
        facts.append(f"단 한 합이었다. 내리친 칼에 {josa(fname, '이/가')} 비명도 지르지 못하고 말에서 떨어졌다.")
        return _duel_win(world, facts)
    if gap >= 0:
        dmg = int(15 + gap * 1.2)
        d["him"] -= dmg
        facts.append(rng.choice([f"칼날이 맞부딪치며 불꽃이 튀었다. 밀어붙인 끝에 {fname}의 어깨를 베었다.",
                                 f"허리를 비틀어 {fname}의 창을 흘리고, 그 틈에 옆구리를 찔렀다.",
                                 f"몇 합을 주고받은 끝에 {josa(fname, '이/가')} 비틀거렸다."]))
    else:
        dmg = int(15 - gap * 1.2) if aid != "d_defend" else int(8 - gap * 0.6)
        d["me"] -= dmg
        facts.append(rng.choice([f"{fname}의 창끝이 갑옷을 뚫고 살을 파고들었다.",
                                 f"막아 낸 팔이 저릿했다. {fname}의 힘이 생각보다 셌다.",
                                 f"{fname}의 칼이 투구를 스치고 지나갔다. 귀가 멍멍했다."]))
    if d["him"] <= 0:
        facts.append(f"마침내 {josa(fname, '이/가')} 무릎을 꺾고 쓰러졌다.")
        return _duel_win(world, facts)
    if d["me"] <= 0:
        _injure(world, p, 25, 45, "깊은 창상")
        facts.append("다리에 힘이 풀려 말에서 떨어졌다. 아군 병사들이 달려들어 끌어내지 않았다면 그 자리에서 죽었을 것이다.")
        if p["health"] <= 0:
            p["alive"] = False
            p["death_cause"] = f"{josa(fname, '과/와')}의 일기토에서 전사"
            world.phase = "dead"
            world.duel = None
            world.battle = None
            world.log_event("death", [p["id"], foe["id"]], [f"플레이어가 {{p:{foe['id']}|과/와}}의 일기토에서 죽었다"], cause="일기토")
            return {"scene_type": "death", "facts": facts}
        return _duel_back(world, facts)
    d["round"] += 1
    if d["round"] > 6:
        facts.append("수십 합을 겨루었지만 승부가 나지 않았다. 양쪽 군사가 밀려들어 두 사람이 갈라졌다.")
        return _duel_back(world, facts)
    return {"scene_type": "duel", "facts": facts, "focus_npc": foe["id"], "timer": 8}


def _duel_win(world, facts, capture=False):
    p = world.player
    foe = world.characters[world.duel["foe"]]
    fname = world.display_name(foe["id"])
    bt = world.battle
    if bt:
        b = M.army(world, bt["b"])
        b["morale"] = clamp(b["morale"] - 20, 0, 100)
        a0 = M.army(world, bt["a"])
        if a0:
            a0["morale"] = clamp(a0["morale"] + 10, 0, 100)
        facts.append(world.rng.choice(["아군 진에서 땅이 꺼질 듯한 함성이 터졌다. 병사들이 창을 하늘로 치켜들었다.",
                                       "아군 병사들이 일제히 방패를 두드리며 당신의 이름을 외쳤다.",
                                       "적진이 술렁였다. 앞줄의 적병 몇이 저도 모르게 뒷걸음질 쳤다."]))
        if b["commander"] == foe["id"]:
            b["commander"] = None
            b["morale"] = clamp(b["morale"] - 15, 0, 100)
    M.add_merit(world, p["id"], 6 if foe.get("historical") else 3,
                f"일기토에서 {josa(foe['name'], '을/를')} {'사로잡음' if capture else '벰'}")
    from engine import growth
    if growth.combat(world, foe_mu=foe["attributes"]["무력"], won=True, weight=2.5):  # 장수와 목숨을 건 승부는 큰 배움이다
        facts.append("목숨을 걸고 장수와 맞선 그 몇 합이, 몇 달 수련보다 많은 것을 몸에 새겼다.")
    from engine import arms
    got = arms.loot_from(world, foe)
    if got:
        facts.append(got)
    from engine import renown
    renown.from_duel(world, foe, killed=not capture)
    world.duel = None
    if capture:
        foe["captured_by"] = p["id"]
        foe["location"] = None
        world.prisoner = {"cid": foe["id"]}
        world.phase = "prisoner"
        facts.append(f"{josa(fname, '을/를')} 밧줄로 묶어 끌고 왔다. 이제 이 사람을 어찌할지 정해야 한다.")
        world.log_event("capture", [p["id"], foe["id"]], [f"플레이어가 일기토에서 {{p:{foe['id']}|을/를}} 사로잡았다"])
        return {"scene_type": "prisoner", "facts": facts, "focus_npc": foe["id"]}
    foe["alive"] = False
    foe["death_cause"] = f"{josa(p['name'], '과/와')}의 일기토에서 죽음"
    foe["location"] = None
    from engine import death
    death.record(world, foe, kind="전사", killer=p["id"])
    world.log_event("death", [foe["id"], p["id"]], [f"{{p:{foe['id']}|이/가}} {p['name']}의 칼에 죽었다"], cause="일기토")
    world.add_chronicle(f"일기토에서 {josa(foe['name'], '을/를')} 베었다.")
    facts.append("적진이 술렁였다. 장수를 잃은 적병들이 뒷걸음질 쳤다.")
    return _duel_back(world, facts)


def _duel_back(world, facts):
    d = world.duel
    if d and not d.get("spar") and world.player["alive"]:
        foe = world.characters.get(d["foe"]) or {}
        from engine import growth  # 지거나 비겨도, 살아 돌아온 일기토는 몸에 남는다
        growth.combat(world, foe_mu=(foe.get("attributes") or {}).get("무력"), won=False, weight=1.5)
        if world.battle and d.get("me", 100) <= 30:
            # 밀려 돌아온 일기토: 아군의 기세가 꺾이고 적은 기세가 오른다
            a0, b0 = M.army(world, world.battle["a"]), M.army(world, world.battle["b"])
            if a0:
                a0["morale"] = clamp(a0["morale"] - 12, 0, 100)
            if b0:
                b0["morale"] = clamp(b0["morale"] + 8, 0, 100)
            facts.append("적진에서 비웃음 섞인 함성이 터졌다. 아군 병사들은 고개를 숙였다.")
        if d.get("me", 100) < 100 and world.player["alive"] and world.player["health"] > 12:
            hi = min(max(4, (100 - d.get("me", 100)) // 3), world.player["health"] - 5)
            if hi > 3:
                _injure(world, world.player, 3, hi, "일기토에서 입은 상처")
    world.duel = None
    if world.battle:
        world.phase = "battle"
        return resolve_after_duel(world, facts)
    world.phase = "world"
    return {"scene_type": "danger_resolved", "facts": facts}


def resolve_after_duel(world, facts):
    bt = world.battle
    b = M.army(world, bt["b"])
    if b["morale"] < 25:
        return _end(world, "a", facts)
    bt["round"] += 1
    if bt["round"] > bt["rounds"]:
        a = M.army(world, bt["a"])
        return _end(world, "a" if _power(world, a) >= _power(world, b) * 0.9 else "b", facts)
    return {"scene_type": "battle", "facts": facts, "timer": 15}


# ------------------------------------------------------------ 내가 사로잡은 사람

def prisoner_candidates(world):
    out = [("pr_persuade", "항복하고 함께하자고 회유한다"),
           ("pr_handover", "상관에게 넘겨 처분을 맡긴다"),
           ("pr_release", "풀어 주어 돌려보낸다"),
           ("pr_execute", "그 자리에서 목을 벤다"),
           ("pr_ransom", "몸값을 받고 풀어 주겠다고 한다")]
    return [{"id": i, "label": l, "hint": "포로 처분"} for i, l in out]


def prisoner(world, aid):
    rng = world.rng
    p = world.player
    foe = world.characters[world.prisoner["cid"]]
    fname = world.display_name(foe["id"])
    facts = []
    if aid == "pr_persuade":
        r = world.rel(foe["id"], p["id"])
        loyal = foe["personality"]["충성"]
        accept = rng.random() < clamp(0.6 - loyal / 200 + p["attributes"]["매력"] / 300 + r["respect"] / 200, 0.05, 0.9)
        if accept:
            sincere = rng.random() < clamp(0.3 + p["attributes"]["매력"] / 250 - foe["personality"]["야망"] / 300 + r["respect"] / 150, 0.05, 0.9)
            foe["surrender"] = {"to": p["id"], "date": world.date, "sincere": sincere}  # 겉(항복)과 속(충성)은 따로
            foe["old_faction"] = foe.get("faction")
            foe["faction"] = p.get("faction")
            foe["location"] = p.get("location")
            foe.pop("captured_by", None)
            if p.get("army"):
                M.join(world, foe["id"], p["army"], appointer=f"{p['name']}의 회유")
            world.adjust(foe["id"], p["id"], respect=10)
            facts.append(f"{josa(fname, '은/는')} 한참을 말없이 땅만 보다가, 고개를 숙이고 따르겠다고 했다.")
            world.log_event("surrender", [foe["id"], p["id"]],
                            [f"{{p:{foe['id']}|이/가}} 플레이어에게 항복했다 (속마음: {'진심' if sincere else '거짓 항복'})"],
                            visibility="secret")
        else:
            facts.append(f"{josa(fname, '은/는')} 침을 뱉으며 차라리 죽이라고 했다.")
            return {"scene_type": "prisoner", "facts": facts, "focus_npc": foe["id"]}
    elif aid == "pr_handover":
        sup = M.superior(world, p["id"])
        M.add_merit(world, p["id"], 2, f"사로잡은 {josa(foe['name'], '을/를')} 바침")
        foe.pop("captured_by", None)
        if sup:
            world.adjust(sup["id"], p["id"], trust=6, affection=4)
            if "잔혹" in sup["traits"] or rng.random() < 0.4:
                foe["alive"] = False
                foe["death_cause"] = "포로로 넘겨진 뒤 처형됨"
                from engine import death
                death.record(world, foe, kind="처형", killer=sup["id"], note="당신이 사로잡아 넘긴 포로였다.")
                world.log_event("death", [foe["id"], sup["id"], p["id"]], [f"{{p:{foe['id']}|이/가}} 포로로 넘겨진 뒤 처형되었다"], cause="처형")
                facts.append(f"{josa(world.display_name(sup['id']), '이/가')} {fname}의 목을 베어 장대에 걸게 했다.")
            else:
                foe["location"] = None
                foe["held_by"] = p.get("army")
                facts.append(f"{josa(world.display_name(sup['id']), '이/가')} {josa(fname, '을/를')} 옥에 가두라 일렀다.")
        else:
            facts.append(f"{josa(fname, '을/를')} 군영 뒤편 우리에 가두었다.")
    elif aid == "pr_release":
        foe.pop("captured_by", None)
        foe["location"] = p.get("location") or foe.get("home")
        world.adjust(foe["id"], p["id"], affection=15, respect=15, resentment=-20)
        world.log_event("release", [foe["id"], p["id"]], [f"플레이어가 {{p:{foe['id']}|을/를}} 풀어 주었다"], visibility="private")
        facts.append(f"밧줄을 풀어 주자 {josa(fname, '은/는')} 믿기지 않는다는 얼굴로 몇 번이나 뒤를 돌아보며 떠나갔다.")
        sup = M.superior(world, p["id"])
        if sup and rng.random() < 0.4:
            world.adjust(sup["id"], p["id"], trust=-12)
            facts.append("그 모습을 본 병사 하나가 상관에게 달려가는 것이 보였다.")
    elif aid == "pr_execute":
        foe["alive"] = False
        foe["death_cause"] = f"사로잡힌 뒤 {p['name']}에게 처형됨"
        from engine import death
        death.record(world, foe, kind="처형", killer=p["id"])
        world.log_event("death", [foe["id"], p["id"]], [f"{{p:{foe['id']}|이/가}} 사로잡힌 뒤 처형되었다"], cause="처형")
        foe.pop("captured_by", None)
        for c in world.characters.values():
            r = world.rel(c["id"], foe["id"])
            if c["alive"] and ("가족" in r["types"] or "벗" in r["types"] or "의형제" in r["types"]):
                world.adjust(c["id"], p["id"], resentment=40)  # 언젠가 복수할 수도 있다
        world.log_event("execution", [p["id"], foe["id"]], [f"플레이어가 사로잡은 {{p:{foe['id']}|을/를}} 처형했다"])
        facts.append(f"칼이 떨어지고, {fname}의 몸이 앞으로 고꾸라졌다.")
    else:  # 몸값
        if foe["wealth"] >= 200 or rng.random() < 0.3:
            amt = max(100, foe["wealth"] // 2)
            foe["wealth"] -= amt
            p["wealth"] += amt
            foe.pop("captured_by", None)
            foe["location"] = None
            world.adjust(foe["id"], p["id"], resentment=10)
            facts.append(f"며칠 뒤 {fname}의 사람들이 {amt}전을 싣고 와 그를 데려갔다.")
        else:
            facts.append(f"{josa(fname, '은/는')} 돈을 낼 사람이 아무도 없다며 쓴웃음을 지었다.")
            return {"scene_type": "prisoner", "facts": facts, "focus_npc": foe["id"]}
    world.prisoner = None
    world.phase = "battle" if world.battle else "world"
    if world.battle:
        return resolve_after_duel(world, facts)
    return {"scene_type": "routine", "facts": facts, "focus_npc": foe["id"]}


# ------------------------------------------------------------ 내가 사로잡힘

def captive_candidates(world):
    cp = world.captive
    out = [("cp_escape", "밤을 틈타 밧줄을 끊고 달아날 기회를 노린다"),
           ("cp_fake", "거짓으로 항복하고 기회를 엿본다") if not cp.get("fake") else ("cp_wait_chance", "항복한 척하며 경계가 풀리기를 기다린다"),
           ("cp_surrender", "진심으로 항복하고 저들 편에 선다"),
           ("cp_endure", "입을 다물고 버틴다"),
           ("cp_ransom", "몸값을 내겠다고 한다")]
    return [{"id": i, "label": l, "hint": "사로잡힌 몸"} for i, l in out]


def captive(world, aid):
    from engine.simulation import pass_days
    rng = world.rng
    p = world.player
    cp = world.captive
    enemy = M.army(world, cp["by"])
    ename = enemy["name"] if enemy else "적"
    facts = []
    if aid in ("cp_escape", "cp_wait_chance"):
        if aid == "cp_wait_chance":
            pass_days(world, rng.randrange(5, 15))
        from engine import javaquiz
        res = javaquiz.take(world, aid) or ("success" if rng.random() < escape_odds(world) else "fail")
        if res == "success":
            return _freed(world, ["어둠 속에서 밧줄을 끊고 담장을 넘었다. 밤새 달려 적진을 벗어났다."], "탈출")
        if res == "partial":
            _injure(world, p, 8, 18, "담장에서 떨어져 다친 곳")
            return _freed(world, ["밧줄은 끊었지만 담장을 넘다 들켰다. 화살이 귓전을 스치는 가운데 다친 다리를 끌고 겨우 빠져나왔다."], "탈출")
        cp["treatment"] -= 15
        _injure(world, p, 10, 25, "매질 자국")
        facts.append("달아나려다 붙잡혀 모진 매를 맞았다. 감시가 더 엄해졌다.")
    elif aid == "cp_fake":
        cp["fake"] = True
        cp["treatment"] += 20
        p["faction"] = enemy["faction"] if enemy else p.get("faction")
        world.log_event("fake_surrender", [p["id"]], [f"플레이어가 {ename}에 거짓으로 항복했다"], visibility="secret")
        facts.append("무릎을 꿇고 항복하겠다고 했다. 밧줄이 풀렸지만, 등 뒤의 시선은 여전히 날카롭다.")
    elif aid == "cp_surrender":
        if enemy:
            M.join(world, p["id"], enemy["id"], appointer="항복")
            p["location"] = enemy["location"]
        world.captive = None
        world.phase = "world"
        world.add_chronicle(f"{ename}에 항복하여 그들 편에 섰다.")
        return {"scene_type": "routine", "facts": ["무릎을 꿇고 항복했다. 이제 저들의 깃발 아래 서게 되었다."]}
    elif aid == "cp_endure":
        pass_days(world, 10)
        cruel = enemy and world.characters.get(enemy["commander"]) and "잔혹" in world.characters[enemy["commander"]]["traits"]
        if (cruel and rng.random() < 0.25) or (cp.get("rebel") and rng.random() < 0.5):
            p["alive"] = False
            p["death_cause"] = f"{ename}에게 사로잡혀 처형됨"
            world.phase = "dead"
            world.captive = None
            world.log_event("death", [p["id"]], [f"플레이어가 {ename}에게 처형되었다"], cause="포로 처형")
            return {"scene_type": "death", "facts": ["열흘째 되던 날, 끌려 나가 무릎이 꿇렸다."]}
        if world.date - cp["since"] > 30 or (enemy and not enemy["alive"]):
            return _freed(world, ["적진이 어수선해진 틈에 감시병들이 사라졌다. 문을 밀고 걸어 나왔다."], "풀려남")
        facts.append("열흘을 버텼다. 하루 한 끼 묽은 죽이 들어왔다.")
    else:  # 몸값
        amt = max(200, p["wealth"] // 2)
        if p["wealth"] >= amt:
            p["wealth"] -= amt
            return _freed(world, [f"집안에 기별을 넣어 {amt}전을 바치고 풀려났다."], "몸값")
        facts.append("바칠 돈이 없었다. 적들은 비웃었다.")
    return {"scene_type": "captive", "facts": facts}


def _freed(world, facts, how):
    p = world.player
    world.captive = None
    world.phase = "world"
    if p.get("army"):
        a = M.army_of(world, p["id"])
        if a and a["alive"] and a["location"]:
            p["location"] = a["location"]
        else:
            p["army"] = None
    if not p.get("location"):
        p["location"] = p.get("home")
    world.add_chronicle(f"적에게서 벗어났다 ({how}).")
    return {"scene_type": "danger_resolved", "facts": facts}


# ------------------------------------------------------------ 싸움이 날지 (매일)

def check_engagement(world):
    """플레이어가 속한 부대가 적과 같은 곳에 있으면 싸움이 벌어질 수 있다."""
    p = world.player
    if world.pending_battle or world.battle or world.phase not in ("world",):
        return
    a = M.army_of(world, p["id"])
    if not a or not a["alive"] or a["status"] != "주둔" or not a["location"]:
        return
    from engine.intrigue import at_truce
    foes = [b for b in M.armies_at(world, a["location"]) if b["id"] != a["id"] and hostile(a["faction"], b["faction"], world)
            and not at_truce(world, a["id"], b["id"]) and b.get("status") != "포위"]
    if not foes:
        return
    b = max(foes, key=lambda x: x["troops"])
    hook = "daxing" if (b["commander"] and world.characters[b["commander"]].get("key") == "chengyuanzhi") else None
    if hook and world.flags.get(f"battle_{hook}"):
        hook = None  # 대흥산 결전은 한 번뿐. 그 뒤로는 다른 적처럼 한동안 대치하다 붙는다 (날마다 싸우던 것을 고침)
    if not hook and world.date - world.flags.get("last_battle", -999) < 20:
        return  # 큰 싸움 뒤에는 한동안 대치만 한다
    if hook or world.rng.random() < 0.05:
        world.flags["last_battle"] = world.date
        world.pending_battle = {"a": a["id"], "b": b["id"], "hook": hook}
