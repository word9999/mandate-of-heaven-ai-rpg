"""인물 수첩 — 지금까지 만난 사람이 누구고, 나와 무슨 일이 있었는지. 숫자 없이 말로만.

- 넣는 사람: 만나서 이름을 알거나 이야기에 나온 사람 (식구, 벗·맞수·전우, 역사 인물, 그 밖에 아는 사람).
- 적는 것: 나와의 사이(아버지, 어릴 적 벗, 전우…), 그 사람이 나를 어떻게 여기는지(말로), 살았는지·어디 있는지,
  나와 있었던 일 몇 줄(비밀 기록은 빼고), 지난번 나눈 이야기, 인연(bonds).
"""

from data.regions import REGIONS


def _feeling(r):
    """그 사람이 나를 어떻게 여기는지 (겉으로 드러난 정도만, 말로)."""
    a, t, f, res, rsp = r["affection"], r["trust"], r["fear"], r["resentment"], r["respect"]
    if res >= 40:
        return "당신에게 깊은 원한을 품고 있다"
    if res >= 20:
        return "당신을 탐탁지 않게 여긴다"
    if f >= 40:
        return "당신을 몹시 두려워한다"
    bits = []
    if a >= 40:
        bits.append("당신을 각별히 아낀다")
    elif a >= 15:
        bits.append("당신에게 호의를 품고 있다")
    elif a <= -30:
        bits.append("당신을 싫어한다")
    elif a <= -10:
        bits.append("당신을 못마땅해한다")
    if t >= 40:
        bits.append("당신을 깊이 믿는다")
    if rsp >= 30:
        bits.append("당신을 우러러본다")
    return ", ".join(bits) or "아직 그저 아는 사이다"


def _label(world, c, r):
    kin = c.get("family", {}).get("of_player")
    if kin:
        return kin
    types = r.get("types") or []
    for t, lab in (("부부", "아내" if c["gender"] == "female" else "남편"), ("전우", "전우"), ("맞수", "어릴 적 맞수"),
                   ("벗", "어릴 적 벗"), ("동지", "함께 뜻을 세운 사람")):
        if t in types:
            return lab
    w = world.who(c["id"])
    if w:
        return w
    if not r.get("knows_name"):
        return "얼굴만 아는 사람"  # 이름도 모르는데 '이름난 사람'이라 적으면 정체를 미리 알려 주는 셈이다
    if c.get("historical"):
        return "이름난 사람"
    return c.get("occupation") or c.get("title") or "아는 사람"


def _where(world, c):
    if not c["alive"]:
        cause = c.get("death_cause") or ""
        return "세상을 떠났다" + (f" ({cause})" if cause and len(cause) <= 24 else "")
    loc = c.get("location")
    if loc and loc in REGIONS:
        return f"{REGIONS[loc]['province']} {REGIONS[loc]['name']}에 있다고 들었다" if loc != world.player.get("location") \
            else "지금 같은 고을에 있다"
    if c.get("traveling") or c.get("away"):
        return "길을 떠나 있다"
    return "어디 있는지 모른다"


def _shared(world, cid, n=3):
    """나와 그 사람이 함께 얽힌 일 (비밀 기록·자잘한 대화는 빼고)."""
    from engine import calendar
    pid = world.player_id
    out = []
    for e in reversed(world.events):
        if len(out) >= n:
            break
        if e.get("visibility") == "secret" or e["type"] in ("conversation", "narration_check", "town_incident"):
            continue
        ps = e.get("participants") or []
        if pid in ps and cid in ps:
            y, m, _ = calendar.from_ord(e["date"])
            out.append(f"{y}년 {m}월: {world.render(e['facts'][0])}")
    return out


def notebook(world):
    p = world.player
    groups = {"식구": [], "가까운 사람": [], "이름난 사람": [], "그 밖에 아는 사람": []}
    for c in world.characters.values():
        if c["id"] == p["id"]:
            continue
        r = world.rel(p["id"], c["id"])
        if not (r.get("met") and (r.get("knows_name") or r.get("seen"))):
            continue
        rb = world.rel(c["id"], p["id"])
        types = set(r.get("types") or [])
        entry = {
            "name": c["name"] if r.get("knows_name") else world.display_name(c["id"]),  # 식구는 '아버지 아버지'가 아니라 '아버지 항진'
            "label": _label(world, c, r),
            "feeling": _feeling(rb) if c["alive"] else "",
            "where": _where(world, c),
            "alive": c["alive"],
            "notes": [],
        }
        lt = r.get("last_talk")
        if lt:
            from engine import calendar
            y, m, _ = calendar.from_ord(lt["date"])
            entry["notes"].append(f"{y}년 {m}월에 나눈 이야기: {lt['text']}")
        for b in (r.get("bonds") or [])[-2:]:
            entry["notes"].append(b["text"])
        entry["notes"] += _shared(world, c["id"], 3 - min(2, len(entry["notes"])))
        if c.get("family", {}).get("of_player") or "부부" in types:
            g = "식구"
        elif types & {"벗", "맞수", "전우", "동지", "친구"} or rb["affection"] >= 30 or rb["resentment"] >= 30:
            g = "가까운 사람"
        elif c.get("historical") and r.get("knows_name"):
            g = "이름난 사람"
        else:
            g = "그 밖에 아는 사람"
        entry["_order"] = (not c["alive"], -max(rb["affection"], rb["resentment"], 0))
        groups[g].append(entry)
    out = []
    for g, items in groups.items():
        items.sort(key=lambda e: e.pop("_order"))
        if items:
            out.append({"group": g, "people": items[:40]})
    return out
