"""지금 처지에 맞는 선택지만 — '옥에서 막 풀려났는데 이웃을 괴롭힌다', '매 맞은 몸으로 석 달 수련'을 막는다.

- 처지(tags): 막 풀려남, 많이 다침, 혐의를 받는 중, 쫓기는 몸, 병졸(당번이 있는 몸).
- filter(): 처지에 어긋나는 선택지를 뺀다. 성향 충동은 몸과 처지가 허락할 때만.
- candidates(): 처지에서 나오는 선택지 (몸을 낮춘다, 관아가 뭘 묻고 다니는지 알아본다, 상처부터 추스른다).
- AI 맞춤 선택지(ctx:): AI가 장면을 읽고 지어낸 작은 행동(말·살핌·묻기·작은 몸짓). 큰일은 일어나지 않는다.
"""

from engine import calendar
from engine.world import josa

RELEASE_DAYS = 12   # 옥에서 풀려난 뒤 몸을 사리는 기간
HURT = 50           # 이보다 몸이 상하면 무리한 일은 못 한다


def _p(world):
    return world.player


def my_case(world):
    """주인공이 저지른, 아직 열려 있고 관아가 주인공을 의심하기 시작한 사건."""
    from engine import crime
    for cs in crime.ensure(world)["cases"]:
        if cs["status"] == "open" and cs["perp"] == world.player_id and cs.get("player_warned"):
            return cs
    return None


def tags(world):
    p = _p(world)
    t = set()
    if world.date - world.flags.get("released_day", -10 ** 6) <= RELEASE_DAYS:
        t.add("released")
    if p["health"] < HURT or p.get("illness"):
        t.add("hurt")  # 많이 다쳤거나 앓는 몸
    if my_case(world):
        t.add("suspect")
    if world.flags.get("wanted"):
        t.add("wanted")
    from engine import duty
    if duty.is_soldier(world):
        t.add("soldier")
        if duty.on_leave(world):
            t.add("leave")
    return t


# 몸이 상했거나 막 풀려났을 때 못 하는 일
HEAVY = ("keep:", "trainM", "work10", "urge:brawl", "urge:bully", "urge:insult", "urge:hunt", "urge:martial",
         "urge:lust_force", "urge:lust_harass", "urge:street_rush", "duty_patrol", "duty_gate", "duty_spare")
# 막 풀려났거나 혐의를 받는 중에는 눈에 띄는 짓을 하지 않는다 (충동은 가라앉아 있다)
LOUD = ("urge:", "crime_plan", "accuse:", "band_raise", "job:", "lord:")
QUIET_OK = ("urge:hold", "urge:justice", "urge:filial", "urge:sloth", "urge:drink")


def filter(world, cands):
    t = tags(world)
    out = []
    for c in cands:
        i = c["id"]
        if ("hurt" in t or "released" in t) and i.startswith(HEAVY):
            continue
        if ("released" in t or "suspect" in t) and i.startswith(LOUD) and not i.startswith(QUIET_OK):
            continue
        if "wanted" in t and i.startswith(("job:", "notice", "lord:", "enlist:")):
            continue  # 방이 붙은 몸이 관아·군문을 제 발로 찾아가지는 않는다
        out.append(c)
    return out


def candidates(world):
    """처지에서 나오는 일."""
    t = tags(world)
    p = _p(world)
    out = []
    if "released" in t:
        out.append({"id": "sit_mend", "label": "집에 틀어박혀 상처부터 추스른다", "hint": "닷새. 몸을 돌본다"})
    if "suspect" in t:
        out.append({"id": "sit_low", "label": "며칠 몸을 낮추고 눈에 띄지 않게 지낸다", "hint": "사흘. 소문이 잦아들기를 기다린다"})
        out.append({"id": "sit_ask", "label": "포졸들이 이웃에게 무엇을 묻고 다녔는지 넌지시 알아본다", "hint": "반나절. 들킬 수도 있다"})
    if "hurt" in t and "released" not in t:
        out.append({"id": "sit_mend", "label": "며칠 누워 몸부터 추스른다", "hint": "닷새. 몸을 돌본다"})
    return out


def resolve(world, aid):
    from engine.simulation import pass_days
    p = _p(world)
    rng = world.rng
    if aid == "sit_mend":
        days = pass_days(world, 5)
        p["health"] = min(100, p["health"] + 6 * days)
        return {"scene_type": "time_skip", "facts": [f"{calendar.days_words(days)} 동안 집에 누워 지냈다. 상처에 쑥뜸을 뜨고 묽은 죽으로 끼니를 이었다. 몸이 조금씩 제자리를 찾아 갔다."]}
    cs = my_case(world)
    if aid == "sit_low":
        pass_days(world, 3)
        if cs:
            k = str(p["id"])
            cs["susp"][k] = max(0, cs["susp"].get(k, 0) - 6)
        return {"scene_type": "time_skip", "facts": ["사흘 동안 저잣거리에도 주막에도 나가지 않았다. 문밖에서 발소리가 날 때마다 귀가 곤두섰다."]}
    if aid == "sit_ask":
        world.advance_parts(2)
        if not cs:
            return {"scene_type": "routine", "facts": ["이웃들은 별일 없다는 듯 고개를 저었다. 포졸들은 이미 발길을 끊은 듯했다."]}
        ev = cs.get("evidence") or []
        facts = ["우물가 아낙들의 수다 사이에 슬쩍 끼어 물었다."]
        if ev:
            facts.append(f"포졸들이 '{rng.choice(ev)}' 이야기를 하며 다녔다고 한다.")
        talkers = [w_ for w_ in cs.get("witnesses", []) if w_.get("stance") in ("고발", "소문") and not w_.get("silenced")]
        if talkers:
            facts.append(f"누군가 관아에 무언가를 고했다는 말도 돌았다. {josa(world.display_name(talkers[0]['id']), '이/가')} 관아 쪽에서 나오는 걸 봤다는 사람이 있었다.")
        else:
            facts.append("누가 무엇을 고했는지는 아무도 모르는 눈치였다.")
        if rng.random() < 0.25:
            cs["susp"][str(p["id"])] = cs["susp"].get(str(p["id"]), 0) + 5
            facts.append("다만 돌아서는 등 뒤로, 왜 저 사람이 그걸 묻느냐는 눈길이 따라붙는 것 같았다.")
        return {"scene_type": "routine", "facts": facts}
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


# ------------------------------------------------------------ AI가 지어낸 작은 행동

def remember_free(world, text):
    """AI가 지어낸 선택지를 기억해 두고 id를 돌려준다."""
    F = world.flags.setdefault("ctx_texts", {})
    n = str(world.flags.get("ctx_next", 1))
    world.flags["ctx_next"] = int(n) + 1
    F[n] = text[:80]
    for k in list(F)[:-12]:
        F.pop(k, None)
    return f"ctx:{n}"


def resolve_free(world, aid):
    text = (world.flags.get("ctx_texts") or {}).get(aid.split(":", 1)[1], "")
    world.advance_parts(1)
    return {"scene_type": "routine", "facts": [
        f"(선택) {text}",
        "[엔진 판정] 작은 행동이다. 싸움·죽음·큰돈·혼인·관계가 크게 뒤집히는 일은 일어나지 않았다. "
        "고른 행동을 그 자리의 흐름대로 그리고, 상대가 있으면 그 사람의 성격과 처지대로 반응하게 할 것."]}
