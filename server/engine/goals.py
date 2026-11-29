"""품은 뜻 — 지금 어디로 가고 있는지, 얼마나 왔는지를 숫자 없이 말로.

- 뜻은 따로 고르는 단계 없이, 어린 시절 마지막에 무엇에 힘을 쏟았는지로 저절로 정해진다 (초반이 길어지지 않게).
  살면서 길이 바뀌면(군에 들거나 벼슬을 받거나) 뜻도 그쪽으로 옮겨 간다.
- 진척은 네 단계 말로: 아직 갈 길이 멀다 / 첫걸음을 뗐다 / 한참 다가섰다 / 손에 잡힐 듯하다.
- 한 단계 올라서면 그 장면에 한 줄로 알린다. 그 뜻에 맞는 선택지는 앞쪽에 둔다.
"""

GOALS = {
    "general": "장수가 되어 싸움터에서 이름을 떨친다",
    "office": "벼슬길에 올라 이름을 세운다",
    "wealth": "재물을 모아 집안을 일으킨다",
    "family": "난리 속에서 식구를 지키며 산다",
    "youxia": "의리와 주먹으로 협객의 이름을 낸다",
    "taiping": "누런 하늘을 열어 세상을 뒤집는다",
    "strategist": "계책으로 주군을 도와 천하에 이름을 남긴다",
}
STAGE_TEXT = ["아직 갈 길이 멀다", "첫걸음을 뗐다", "한참 다가섰다", "손에 잡힐 듯하다"]
# 어린 시절 마지막 갈림길의 선택 → 뜻
FROM_CHILDHOOD = {"c18_youxia": "youxia", "ca_youxia": "youxia", "c18_study": "office", "ca_study": "office",
                  "ca_office": "office", "c18b_clerk": "office", "c18_money": "wealth", "ca_trade": "wealth",
                  "c18_house": "family", "c18_travel": "general", "c18b_go": "general", "ca_martial": "general",
                  "ca_lead": "general", "c14_martial": "general", "c14_teacher": "office", "c14_trade": "wealth",
                  "c14_gang": "youxia", "c14_office": "office"}
# 그 뜻에 맞는 선택지 (앞쪽에 둔다)
PREFER = {"general": ("lord:", "job:", "enlist:", "trainM", "mil_", "band_"),
          "office": ("trainS", "lord:", "talk:"),
          "wealth": ("market", "work", "farm_", "keep:work"),
          "family": ("life_", "farm_", "work"),
          "youxia": ("inc:", "urge:", "look", "talk:"),
          "taiping": ("talk:", "look", "inc:"),
          "strategist": ("cn_", "sf_", "mil_report")}


def goal_of(world):
    p = world.player
    g = p.get("goal")
    # 살아온 길이 뜻을 바꾼다
    from engine import military as M
    a = M.army_of(world, p["id"]) if p.get("army") else None
    if p.get("faction") == "황건" and g != "taiping" and (not a or a.get("faction") == "황건"):
        g = "taiping"
    elif p.get("army") and M.is_staff(world, p["id"]):
        g = "strategist"  # 막부의 모사: 창이 아니라 계책으로 (모사에게 '장수가 되어 싸움터에서'가 남던 것)
    elif p.get("army") and g in (None, "family", "wealth") and p.get("faction") != "황건":
        g = "general"
    elif (p.get("office") or {}).get("pos") and g in (None, "family", "wealth", "youxia"):
        g = "office"
    if not g:
        g = "family"
    p["goal"] = g
    return g


def set_from_childhood(world, chosen_ids):
    """어린 시절에 고른 일들 가운데 마지막 것들로 뜻을 정한다."""
    for oid in reversed(chosen_ids):
        if oid in FROM_CHILDHOOD:
            world.player["goal"] = FROM_CHILDHOOD[oid]
            return
    world.player.setdefault("goal", "family")


def stage(world):
    """0~3. 숫자는 보여 주지 않는다."""
    from engine import military as M, renown
    p = world.player
    g = goal_of(world)
    if g == "general":
        rk = M.rank_of(world, p["id"])
        s = {None: 0, "병졸": 1, "오장": 1, "십장": 1, "대솔": 1, "둔장": 1, "군후": 2, "군사마": 2, "교위": 3, "중랑장": 3,
             "편장군": 3, "장수": 3}.get(rk, 0)
        if s < 3 and sum(d["tier"] for d in renown._deeds(world)) >= 4:
            s += 1
        return min(3, s)
    if g == "strategist":
        rk = M.rank_of(world, p["id"])
        return {"종사": 1, "주부": 1, "참군": 2, "군사": 3}.get(rk, 0)
    if g == "office":
        o = p.get("office") or {}
        if not o.get("pos"):
            return 1 if (p.get("exp") or {}).get("학문", 0) >= 200 else 0
        from engine.actions import LOW_OFFICES
        return 1 if o["pos"] in ("gunri", "gongjo", "jubu", "jongsa") else 2 if o["pos"] in LOW_OFFICES else 3
    if g == "wealth":
        total = p.get("wealth", 0) + sum(v for v in (p.get("land") or {}).values() if isinstance(v, (int, float))) * 300
        return 0 if total < 2000 else 1 if total < 8000 else 2 if total < 30000 else 3
    if g == "youxia":
        fame = sum((world.flags.get("fame") or {}).values())
        wins = (p.get("exp") or {}).get("실전", 0)
        return min(3, (1 if world.flags.get("youxia") else 0) + (1 if fame >= 8 else 0) + (1 if wins >= 10 else 0))
    if g == "taiping":
        rk = M.rank_of(world, p["id"]) if p.get("army") else None
        return 0 if not p.get("army") else 1 if rk in ("병졸", "오장", "십장", "대솔") else 2 if rk in ("둔장", "군후") else 3
    # family: 식구가 살아 있고 함께 있으며, 짝을 얻고 자식을 본 만큼
    fam = p.get("family") or {}
    alive = [c for c in (world.characters.get(x) for x in [fam.get("father"), fam.get("mother")] + list(fam.get("siblings") or []))
             if c and c["alive"]]
    s = 1 if alive or p.get("spouse") else 0
    if p.get("spouse"):
        s += 1
    if p.get("children"):
        s += 1
    return min(3, s)


def line(world):
    """화면 왼쪽에 보일 한 줄."""
    if world.phase in ("childhood", "none"):
        return ""
    return f"{GOALS[goal_of(world)]} — {STAGE_TEXT[stage(world)]}"


def check_progress(world):
    """한 단계 올라섰으면 그 장면에 한 줄로 알린다 (또는 뜻이 바뀌었으면)."""
    p = world.player
    if world.phase in ("childhood", "none", "dead"):
        return None
    g, s = goal_of(world), stage(world)
    last = p.get("goal_seen") or {}
    p["goal_seen"] = {"goal": g, "stage": s}
    if not last:
        return None
    if last.get("goal") != g:
        return f"살아온 길이 바뀌면서, 가슴에 품은 뜻도 달라졌다. 이제는 {GOALS[g]}는 뜻이 앞선다."
    if s > last.get("stage", 0):
        return f"품은 뜻({GOALS[g]})에 한 걸음 더 다가섰다. {STAGE_TEXT[s]}."
    return None


def prefer(world, cid):
    """그 뜻에 맞는 선택지인가."""
    if world.phase != "world":
        return False
    return cid.startswith(PREFER.get(goal_of(world), ()))
