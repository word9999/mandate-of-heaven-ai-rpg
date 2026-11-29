"""무기와 말 — 손에 든 것과 손에 익은 것.

- 무기마다 종류(창·칼·극·활)와 질(0 허술함 ~ 3 이름난 물건)이 있다. 숫자는 화면에 내지 않는다.
- 같은 종류를 오래 쓰면 손에 익는다 (수련·실전). 손에 익은 정도와 무기의 질이 싸움에 조금 보탬이 된다.
- 얻는 길: 장터에서 산다, 군에 들면 창을 받는다, 아버지의 창을 물려받는다, 이긴 장수에게서 거둔다.
- 말: 있으면 말 위에서 싸운다 (battle.mounted). 말 위에서는 조금 더 유리하다.
"""

from engine.world import josa

KINDS = ("창", "칼", "극", "활")
SHOP = {  # 장터에서 살 수 있는 것: (이름, 종류, 질, 값)
    "spear": ("쇠날을 단 창", "창", 1, 300),
    "dao": ("환도(環刀)", "칼", 1, 650),
    "long": ("자루가 긴 장창", "창", 2, 1200),
    "ji": ("극(戟)", "극", 2, 1800),
    "bow": ("뿔 활", "활", 1, 500),
}
GRADE_WORD = ["허술한", "쓸 만한", "잘 벼린", "이름난"]


def get(world):
    return world.player.get("arms")


def give(world, name, kind, grade, why=""):
    """무기를 손에 넣는다. 지금 것보다 나을 때만 바꿔 든다. 바꿔 들었으면 한 줄을 돌려준다."""
    p = world.player
    cur = p.get("arms")
    if cur and cur["grade"] >= grade and cur["kind"] == kind:
        return None
    if cur and cur["grade"] > grade:
        return None
    p["arms"] = {"name": name, "kind": kind, "grade": grade, "since": world.date}
    world.add_chronicle(f"{josa(name, '을/를')} 손에 넣었다{(' (' + why + ')') if why else ''}.")
    if cur and cur["kind"] != kind:
        return f"이제 손에는 {josa(name, '이/가')} 들렸다. {cur['kind']}에 익은 손이 {kind}에 익으려면 시간이 걸릴 것이다."
    return f"이제 손에는 {josa(name, '이/가')} 들렸다."


def use(world, amount):
    """손에 든 무기를 썼다 (수련·실전) → 그 종류에 손이 익는다."""
    p = world.player
    a = p.get("arms")
    if not a:
        return
    sk = p.setdefault("arms_skill", {})
    sk[a["kind"]] = min(400, sk.get(a["kind"], 0) + amount)


def bonus(world, mounted=False):
    """싸움에 보태는 몫 (무력에 더한다. 크지 않게: 최대 +10 남짓)."""
    p = world.player
    a = p.get("arms")
    from engine import military as M
    if not a and p.get("army") and not M.is_staff(world, p["id"]):  # 예전 저장본: 군에 몸담았으면 창 한 자루는 받았을 것이다 (막부의 모사는 빼고)
        give(world, "군에서 내준 낡은 창", "창", 0, why="군에서 받음")
        a = p.get("arms")
    b = 0.0
    if a:
        b += a["grade"] * 2 + min(6.0, (p.get("arms_skill") or {}).get(a["kind"], 0) / 60)
    else:
        b -= 4  # 맨손이나 다름없다
    if mounted:
        b += 3
    return b


def line(world):
    """AI·집안 창에 보일 한 줄 (숫자 없이)."""
    p = world.player
    a = p.get("arms")
    sk = (p.get("arms_skill") or {}).get(a["kind"], 0) if a else 0
    horse = (p.get("goods") or {}).get("horse")
    if not a:
        s = "제대로 된 무기가 없다"
    else:
        feel = "아직 손에 설다" if sk < 60 else "손에 익었다" if sk < 200 else "몸의 일부처럼 손에 붙었다"
        s = f"{a['name']} ({GRADE_WORD[a['grade']]} 물건, {feel})"
    return s + (" · 말 한 필" if horse else "")


def loot_from(world, foe):
    """이긴 장수의 무기를 거둔다 (이름난 장수일수록 좋은 물건). 한 줄 또는 None."""
    rng = world.rng
    if rng.random() > (0.6 if foe.get("historical") else 0.3):
        return None
    grade = 3 if foe.get("historical") and foe.get("importance", 3) <= 1 else 2
    from engine import duel as DU
    wname, wkind = DU.weapon_of(world, foe)  # 싸울 때 든 그 무기 (화웅의 큰 칼을 베고 '장창'을 거두던 것)
    kind = wkind if wkind in KINDS else {"언월도": "칼", "사모": "창", "채찍": "칼"}.get(wkind, "창")
    name = wname if wname in DU.FAMOUS.get(foe.get("key") or "", {}).get("weapon", "") and foe.get("key") in DU.FAMOUS else \
        {"창": "장창", "칼": "환도", "극": "극(戟)"}.get(kind, wname)
    name = f"{josa(foe['name'], '이/가')} 쓰던 {name}" if foe.get("historical") else f"적장이 쓰던 {name}"
    out = give(world, name, kind, grade, why="싸움터에서 거둠")
    if out is None:
        return None
    line_ = f"{josa(name, '을/를')} 거두었다. " + out
    if rng.random() < 0.35 and not (world.player.get("goods") or {}).get("horse"):
        from engine import economy
        economy.add_goods(world.player, "horse", 1)
        line_ += " 주인 잃은 말 한 필도 끌고 왔다."
    return line_
