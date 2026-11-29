"""재능과 노력.

캐릭터를 만들 때 정한 수치는 '타고난 재능(talent)'이다. 처음부터 그 힘을 가진 것이 아니다.
- 자라면서 그쪽 일을 꾸준히 하면(노력, effort = 힘을 쏟은 햇수) 재능만큼 자란다.
- 전혀 하지 않으면 재능의 6할 언저리에 머문다 (무예 재능 100이라도 수련을 안 하면 60대 — 동네 싸움은 하지만 전장에선 죽는다).
- 어른이 된 뒤에도 수련하면 재능을 넘어설 수 있다 (재능의 1.15배, 플레이어 최대 115 — actions.train). NPC는 최대 108.
"""

import math

from engine.world import ATTRS

BASE = 0.6       # 아무것도 안 했을 때 재능의 몇 할
SPAN = 0.4       # 노력으로 채울 수 있는 몫
HALF = 5.0       # 이만큼의 햇수를 쏟으면 채울 몫의 6할 남짓이 찬다

# 특성이 노력의 효율을 바꾼다
TRAIT_EFF = {
    "무예의 천재": {"무력": 1.5},
    "책략가": {"지력": 1.5},
}


def factor(effort_years):
    return BASE + SPAN * (1 - math.exp(-max(0.0, effort_years) / HALF))


def body_age(age):
    """아이는 아직 다 자라지 않았다 (18세에 1.0)."""
    return min(1.0, 0.4 + age / 30)


def eff_mult(traits, attr):
    m = 1.0
    for t, d in TRAIT_EFF.items():
        if t in traits:
            m *= d.get(attr, 1.0)
    if "근면" in traits:
        m *= 1.2
    if "게으름" in traits:
        m *= 0.6
    return m


def develop(talent, effort, age, traits):
    """재능·노력·나이로 지금의 실제 능력을 낸다."""
    return {a: max(1, round(talent[a] * factor(effort.get(a, 0) * eff_mult(traits, a)) * body_age(age))) for a in ATTRS}


def add_effort(p, years_by_attr):
    eff = p.setdefault("effort", {a: 0.0 for a in ATTRS})
    for a, y in years_by_attr.items():
        eff[a] = max(0.0, eff.get(a, 0.0) + y)


def refresh(world, p):
    """어린 시절 멈춤마다 다시 계산한다 (재능이 없는 옛 저장본은 건드리지 않는다)."""
    if not p.get("talent"):
        return
    p["attributes"].update(develop(p["talent"], p.get("effort") or {}, world.age_of(p["id"]), p.get("traits") or []))


PLAYER_MAX = 115  # 플레이어가 수련으로 오를 수 있는 끝 (이만하면 천하제일인)
NPC_MAX = 108     # 역사 인물·NPC가 자랄 수 있는 끝 (여포가 105 언저리)


def mark_martial(world):
    """창칼을 손에 쥐었다 (수련·조련·실전). 녹스는 셈을 다시 시작한다."""
    world.player["last_martial"] = world.date


def combat(world, foe_mu=None, won=True, weight=1.0):
    """실전은 수련과 다르다: 목숨을 걸고 붙어 본 만큼 몸이 배운다.
    센 상대와 붙을수록, 이길수록 더 배운다. 상한은 수련과 같다(재능의 1.15배)."""
    p = world.player
    a = p["attributes"]
    mark_martial(world)
    p.setdefault("exp", {})
    p["exp"]["무예"] = p["exp"].get("무예", 0) + int(8 * weight)
    p["exp"]["실전"] = p["exp"].get("실전", 0) + 1
    from engine import arms
    arms.use(world, 6 * weight)  # 실전에서 쓴 무기는 빨리 손에 익는다
    top = ceiling(p, "무력")
    if a["무력"] >= top:
        return False
    chance = 0.2 * weight * (1 - a["무력"] / (top + 20))
    if foe_mu is not None:
        chance *= 1.0 + max(-0.4, min(1.5, (foe_mu - a["무력"]) / 20))  # 센 상대일수록 많이 배운다
    if won:
        chance *= 1.4
    if world.rng.random() < chance:
        a["무력"] = min(top, a["무력"] + 1)
        return True
    return False


RUST_AFTER = 180


def rust_check(world, day):
    """창칼을 오래 놓으면 손이 굳는다: 반년 넘게 무예를 놓으면 반년마다 조금씩 녹슨다 (재능의 8할 밑으로는 안 떨어진다)."""
    p = world.player
    if not p.get("alive") or world.phase in ("childhood", "none", "dead"):
        return
    last = p.setdefault("last_martial", day)
    idle = day - last
    if idle < RUST_AFTER or idle % RUST_AFTER:
        return
    a = p["attributes"]
    floor = round((p.get("talent") or {}).get("무력", a["무력"]) * 0.8)
    if a["무력"] > floor and world.rng.random() < 0.6:
        a["무력"] -= 1
        world.witnessed.append({"text": "오랜만에 창을 잡아 보니 손에 설었다. 몸이 예전 같지 않았다. 손을 놓은 세월만큼 녹이 슨 것이다.",
                                "raw": True})


def ceiling(p, attr):
    """어른이 된 뒤 수련으로 오를 수 있는 끝: 재능의 1.15배, 최대 115. 재능이 없는 옛 저장본은 지금 값 기준."""
    t = (p.get("talent") or {}).get(attr) or min(100, p["attributes"][attr])
    return min(PLAYER_MAX, max(10, round(t * 1.15)))
