"""쫓기는 몸 — 방(榜)과 그림.

- 큰 죄일수록 방이 멀리 퍼진다: 탈영·작은 죄는 그 고을만, 겁탈은 이웃 고을까지, 관원을 죽이면 주(州) 너머까지.
- 방에는 인상착의를 적고 그림을 그려 붙인다 (연의에서 동탁이 달아난 조조의 그림을 그려 고을마다 돌린 것처럼).
  그림은 정확할 수도, 아닐 수도 있다. 멀어질수록, 날이 갈수록 흐려진다.
- 들어간 고을에서 문지기나 포졸이 알아보면 붙잡힌다 (그 자리에서 버티거나 달아날 수 있다).
"""

from data.regions import REGIONS
from data import appearance as A

REACH = {"탈영": 0, "assault": 0, "theft": 0, "violation": 1, "murder": 2, "관원 살해": 3}


def _p(world):
    return world.player


def hops(src, dest, limit=6):
    if src == dest:
        return 0
    seen, frontier = {src}, [src]
    for d in range(1, limit + 1):
        nxt = []
        for r in frontier:
            for nb in REGIONS[r]["neighbors"]:
                if nb == dest:
                    return d
                if nb not in seen:
                    seen.add(nb)
                    nxt.append(nb)
        frontier = nxt
    return 99


def _desc(world):
    """방에 적힌 인상착의 (몸에 남은 자국까지)."""
    p = _p(world)
    app = p["appearance"]
    out = list(A.describe_signature(app))[:2]
    marks = [m for m in (app.get("current") or {}).get("injuries") or [] if any(k in m for k in ("자국", "흉터", "상처"))]
    return out + marks[:1]


def post(world, crime, region, reach=None, case_id=None):
    W = {"crime": crime, "region": region, "since": world.date, "reach": REACH.get(crime, 1) if reach is None else reach,
         "desc": _desc(world), "case": case_id}
    world.flags["wanted"] = W
    world.add_chronicle(f"{REGIONS[region]['name']} 관아에 방이 붙었다. 쫓기는 몸이 되었다.")
    return W


def active(world):
    W = world.flags.get("wanted")
    if not isinstance(W, dict):
        return None
    if world.date - W["since"] > 360 * (W["reach"] + 1):
        world.flags.pop("wanted", None)  # 세월이 흘러 잊혔다
        return None
    return W


def on_arrive(world, dest):
    """새 고을에 들어섰다. 방이 닿은 곳이면 보이는 글, 알아보면 붙잡힌다. (글 목록)"""
    W = active(world)
    if not W:
        return []
    h = hops(W["region"], dest)
    if h > W["reach"]:
        return []
    rng = world.rng
    fade = max(0.1, 1 - (world.date - W["since"]) / (200 * (W["reach"] + 1)))
    desc = W["desc"][: max(1, 3 - h)]
    facts = []
    if rng.random() < 0.6:
        look = "또렷했다" if h == 0 and fade > 0.6 else "어딘가 닮은 듯 아닌 듯했다"
        facts.append(f"성문 곁 담벼락에 방이 붙어 있었다. 그림 속 얼굴은 {look}. 적힌 인상착의: {', '.join(desc) or '건장한 사내'}.")
    chance = {0: 0.3, 1: 0.18, 2: 0.1}.get(h, 0.05) * fade
    if rng.random() < chance:
        facts.append("문지기가 방과 당신 얼굴을 번갈아 보더니, 창을 고쳐 잡고 다가왔다.")
        from engine import crime
        cs = crime.case(world, W["case"]) if W.get("case") else None
        if cs:
            crime.arrest_moment(world, cs, mode="bind", region=dest, lead=facts)
            return []
        # 탈영 따위: 그 자리에서 곤장을 맞고 끝난다
        crime._beat(world, 8, 16)
        world.flags.pop("wanted", None)
        facts.append("관아 마당으로 끌려가 탈영의 죄로 곤장을 맞았다. 그것으로 끝이었지만, 엉덩이가 터져 며칠은 걷기 힘들 것이다.")
    return facts
