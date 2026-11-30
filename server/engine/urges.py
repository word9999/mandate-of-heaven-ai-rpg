"""특성이 사람을 끌고 간다 — 충동(끌림)과 정의감.

- 특성마다 '끌림'이 날마다 쌓인다. 성격(도덕·대담)과 다른 특성(냉정·잔혹), 지력이 겹치면 더 세게 쌓이거나 눌린다(시너지).
- 끌림이 차오르면 그쪽 선택지가 반드시 뜬다. 참으면 속이 타들어 간다(괴로움).
- 끝까지 차오르면 '나도 모르게' 몸이 먼저 간다 — 단, 가벼운 일탈만(식구 돈에 손대 탕진, 아낙에게 추근대다 망신, 술 행패,
  일을 팽개친 수련, 돈 뿌리기, 빈둥거림). 기방에 들르는 것 자체는 일탈이 아니다(시름 풀기).
  강간·살인 같은 큰 죄는 절대 저절로 일어나지 않는다. 선택지가 뜰 뿐이고, 플레이어가 골라야 한다.
- 저지른 뒤의 반응은 성격대로 저절로: 냉정·잔혹하거나 도덕이 낮으면 입을 막으려 을러댄다. 지력이 낮으면 그 짓이 허술하다.
- 반대쪽(정파): 도덕이 아주 높거나, 도덕과 지력이 함께 높으면 정의감이 쌓인다. 억울한 일을 보면 끼어들고 싶어진다.
- 상대가 얼마나 센지는 숫자로 보지 않는다. 덩치·차림·하는 일·소문처럼 눈에 보이는 것으로만 가늠한다(잘못 볼 수도 있다).
- 성(性)에 얽힌 것은 기존 규칙 그대로: 상대는 만 18세 이상만(crime_b.can_violate), 장면은 묘사하지 않는다.
"""

from engine.world import clamp, josa

HIGH = 60      # 이만큼 차면 선택지가 반드시 뜬다
LAPSE = 95     # 이만큼 차면 가벼운 일탈은 저절로 일어난다


# ------------------------------------------------------------ 눈으로 가늠하는 힘 (숫자를 보지 않는다)

BIG = ("건장", "우람", "장대", "장신", "8척", "9척", "어깨가 넓", "다부지", "기골", "단단")
SMALL = ("가냘", "호리호리", "작은 키", "왜소", "여린", "깡마른", "마르고")
STRONG_JOBS = ("병졸", "군", "장수", "협객", "무인", "도적", "백정", "사냥", "장사", "포졸", "무관", "교위")


def look_strength(world, cid):
    """남의 눈에 비치는 그 사람의 '센 정도' (대략 -3 ~ +4). 진짜 무력은 쓰지 않는다."""
    c = world.characters[cid]
    app = c.get("appearance") or {}
    s = 0.0
    text = f"{app.get('physique', '')} {app.get('height', '')} {' '.join(app.get('distinctive') or [])}"
    s += 1.0 * any(w in text for w in BIG) - 1.0 * any(w in text for w in SMALL)
    job = f"{c.get('occupation', '')} {c.get('role', '')} {c.get('title', '')} {c.get('status', '')}"
    s += 1.0 * any(w in job for w in STRONG_JOBS)
    if c.get("army"):
        s += 1.0  # 무기를 든 군의 사람
    age = world.age_of(cid)
    s -= 1.0 if age < 16 or age >= 60 else 0.0
    if c["gender"] == "female":
        s -= 0.8  # 그 시대 사람들의 눈 (실제로 약한지와는 다를 수 있다)
    fame = (world.flags.get("fame") or {}).get(c.get("home") or "", 0) if c.get("historical") else 0
    s += 1.5 if c.get("historical") and c.get("importance", 3) <= 1 else 0.0  # 이름난 장수라는 소문
    s += min(1.0, fame / 20)
    if c["id"] == world.player_id:
        from engine import military as M
        s += min(1.5, M.merit_total(world, cid) / 15)  # 싸움터의 공이 소문이 된다
        s += min(1.5, sum((world.flags.get("infamy") or {}).values()) / 30)  # 악명
        from engine import renown
        s += renown.look_bonus(world, c.get("location"))  # 싸움터의 이름이 닿은 곳에서는 더 무서워 보인다
    return s


def self_strength(world, cid):
    """자기 힘은 몸으로 안다 (무예를 닦고 싸워 본 만큼)."""
    c = world.characters[cid]
    return (c["attributes"]["무력"] - 50) / 15 + min(1.0, (c.get("exp") or {}).get("무예", 0) / 300)


def sizing_up(world, viewer, target):
    """viewer가 target을 어떻게 보나: 양수면 만만해 보인다. (라벨, 값)"""
    d = self_strength(world, viewer) - look_strength(world, target)
    label = "만만해 보인다" if d >= 1.5 else ("엇비슷해 보인다" if d >= -0.5 else "당해 내기 어려워 보인다")
    return label, d


# ------------------------------------------------------------ 끌림의 종류

def _p(world):
    return world.player


def aftermath_avoids(world, c):
    from engine import aftermath
    return aftermath.avoids_player(world, c)


def amp(p, kind):
    """성격·특성·지력의 시너지로 쌓이는 빠르기를 정한다."""
    pe, tr, at = p["personality"], p["traits"], p["attributes"]
    m = 1.0
    low_moral = pe["도덕"] < 35
    if kind in ("lust", "cruel", "bully", "greed", "envy", "revenge", "blood", "drink", "gamble"):
        m *= 1.6 if low_moral else (0.6 if pe["도덕"] >= 75 else 1.0)
        m *= 1.25 if "냉정" in tr else 1.0         # 죄책감이 적다
        m *= 1.2 if at["지력"] < 40 else 1.0        # 앞일을 따지지 않는다
        m *= 1.15 if pe["대담"] >= 65 else 1.0
    if kind in ("fight", "bully", "blood") and ("잔혹" in tr or "전투광" in tr or "가학" in tr):
        m *= 1.3
    if kind == "blood" and "피에 굶주림" in tr and "전투광" in tr:
        m *= 1.3                                     # 칼 휘두르는 것을 좋아하는 데다 피까지 보면 — 짐승이 된다
    if kind == "cruel" and "가학" in tr and "잔혹" in tr:
        m *= 1.4
    if kind == "cruel" and "인정 많음" in tr:
        m *= 0.5
    if kind == "greed" and "청렴" in tr:
        m = 0.0
    if kind == "martial":
        m *= 1.3 if "근면" in tr else (0.7 if "게으름" in tr else 1.0)
    if kind == "justice":
        m = (pe["도덕"] - 60) / 20 + (0.4 if at["지력"] >= 75 else 0) + (0.3 if "관대" in tr or "충직" in tr else 0)
        m += 0.6 * ("의협심" in tr) + 0.3 * ("강직" in tr) + 0.3 * ("인정 많음" in tr) + 0.2 * ("청렴" in tr)
        m *= 0.5 if "냉정" in tr else 1.0
    if "신중" in tr and kind not in ("justice", "filial"):
        m *= 0.8                                     # 한 번 더 생각한다
    return max(0.0, m)


def justice_style(p):
    """억울한 일 앞에서 어떻게 움직이나 — 숫자가 아니라 그 사람의 됨됨이.
    smart: 도덕과 지력이 함께 높다 → 증거를 모으고 사람을 부르고 관아를 움직인다.
    reckless: 도덕은 높은데 지력이 낮다(또는 의협심·강직) → 앞뒤 안 가리고 달려든다. 몸이 약하면 실컷 얻어맞는다.
    busybody: 도덕은 어중간한데 대담하고 생각이 짧다 → 괜히 나섰다가 맞는다.
    bystander: 어중간한 보통 사람 → 휘말릴까 겁나서 못 본 척한다."""
    pe, tr, at = p["personality"], p["traits"], p["attributes"]
    moral, wit, bold = pe["도덕"], at["지력"], pe["대담"]
    if "겁쟁이" in tr and "의협심" not in tr:
        return "bystander"
    if moral >= 65 and wit >= 60 and "의협심" not in tr:
        return "smart"
    if moral >= 65 or "의협심" in tr or ("강직" in tr and moral >= 50):
        return "smart" if wit >= 70 else "reckless"
    if bold >= 70 and wit < 50 and moral >= 35:
        return "busybody"
    return "bystander"


KINDS = {
    # 이름: (끌림을 일으키는 특성들, 하루에 쌓이는 기본값)
    "lust": (("호색한",), 1.3),
    "martial": (("무예의 천재",), 1.0),
    "fight": (("전투광",), 0.9),
    "cruel": (("잔혹",), 0.6),
    "pride": (("오만",), 0.7),
    "envy": (("질투심",), 0.5),
    "suspicion": (("의심병",), 0.5),
    "revenge": (("복수심",), 0.0),     # 원한이 있을 때만 쌓인다
    "sloth": (("게으름",), 1.2),
    "greed": (("야심가",), 0.4),
    "spend": (("호탕", "관대"), 0.8),
    "blood": (("피에 굶주림",), 0.8),  # 피를 보면 주체를 못 한다
    "drink": (("주정뱅이",), 1.3),
    "gamble": (("노름꾼",), 1.0),
    "filial": (("효심",), 0.0),        # 부모 곁을 떠나 있을 때만 쌓인다
    "justice": ((), 0.0),              # 성격(도덕·지력)에서 나온다
}
for _k, _t in (("cruel", "가학"), ("greed", "탐욕")):
    KINDS[_k] = (KINDS[_k][0] + (_t,), KINDS[_k][1] + 0.3)


def _lapse_line(p):
    return LAPSE + (10 if "신중" in p["traits"] else 0)


def ensure(world):
    p = _p(world)
    return p.setdefault("urges", {"v": {}, "strain": 0.0, "last": world.date})


def active_kinds(p):
    out = [k for k, (traits, _) in KINDS.items() if traits and any(t in p["traits"] for t in traits)]
    pe, at = p["personality"], p["attributes"]
    if pe["도덕"] >= 80 or (pe["도덕"] >= 65 and at["지력"] >= 75) or any(t in p["traits"] for t in ("의협심", "강직")):
        out.append("justice")
    if "복수심" in p["traits"]:
        out.append("revenge")
    return list(dict.fromkeys(out))


# ------------------------------------------------------------ 하루치

def daily(world, day):
    p = _p(world)
    if not p["alive"] or world.phase in ("childhood", "none", "dead"):
        return
    U = ensure(world)
    days = max(1, day - U.get("last", day))
    U["last"] = day
    v = U["v"]
    if world.phase in ("battle", "duel") or getattr(world, "battle", None):
        for k in ("blood", "fight"):  # 싸움터에서 피를 본다
            if k in v:
                v[k] = clamp(v[k] - 10 * days, 0, 100)
    for k in active_kinds(p):
        base = KINDS[k][1]
        if k == "revenge":
            base = 0.8 if _grudge_target(world) else 0.0
        if k == "justice":
            base = 0.8 if _injustice_here(world) else 0.1
        if k == "envy":
            base = 0.5 + (0.8 if _envy_target(world) else 0)
        if k == "filial":
            base = 0.6 if _parents_far(world) else -2.0
        if k == "lust" and p.get("spouse") and (world.characters.get(p["spouse"]) or {}).get("location") == p.get("location"):
            base *= 0.4  # 한집에 아내(남편)가 있다
        v[k] = clamp(v.get(k, 0) + base * amp(p, k) * days, 0, 100)
    # 눈앞의 횡포는 저잣거리에 나갔을 때만 (actions.look → street_trouble). 날이 바뀌면 지나간다.
    st = world.flags.get("street")
    if st and st["day"] != day:
        world.flags.pop("street", None)
    # 참는 괴로움: 차오른 끌림을 내버려 두면 속이 탄다
    hot = [k for k, x in v.items() if x >= 80]
    if hot:
        U["strain"] = clamp(U["strain"] + 0.4 * len(hot) * days * (0.7 if "신중" in p["traits"] else 1.0), 0, 100)
        if U["strain"] >= 60 and world.rng.random() < 0.02 * days:
            p["health"] = clamp(p["health"] - 2, 1, 100)
    else:
        U["strain"] = clamp(U["strain"] - 0.5 * days, 0, 100)
    # 끝까지 차오르면 가벼운 일탈은 저절로 ("나도 모르게")
    if world.phase == "world" and not world.flags.get("player_traveling") and not p.get("army"):
        # 욕정이 끝까지 차오르면 저절로 일을 저지르지 않는다: 하던 일을 멈추고, 어찌할지는 플레이어가 고른다
        if v.get("lust", 0) >= _lapse_line(p) and (p["personality"]["도덕"] < 60 or U["strain"] >= 70) \
                and day - U.get("boil_day", -10 ** 6) >= 25:
            U["boil_day"] = day
            world.flags["urge_boil"] = {"kind": "lust", "day": day}
            return
        for k in ("martial", "sloth", "spend", "drink", "gamble"):  # 가벼운 일탈은 저절로 (흐름을 붙여서)
            if v.get(k, 0) >= _lapse_line(p):
                _lapse(world, k)
                break


def _add_infamy(world, n):
    loc = _p(world).get("location") or ""
    world.flags.setdefault("infamy", {}).setdefault(loc, 0)
    world.flags["infamy"][loc] += n


def _lust_lapse(world):
    """여색을 오래 참다 터진 진짜 일탈 (성폭력은 아니다 — 그것은 선택으로만). 상대는 만 18세 이상."""
    from engine import crime_b
    p = _p(world)
    rng = world.rng
    fam = p.get("family") or {}
    kin = [world.characters[c] for c in [fam.get("father"), fam.get("mother")] + list(fam.get("siblings") or [])
           if c and world.characters[c]["alive"] and world.characters[c].get("wealth", 0) >= 100]
    women = [c for c in _present(world) if c["gender"] != p["gender"] and crime_b.can_violate(world, c)
             and not c.get("family", {}).get("of_player") and not c.get("historical") and not aftermath_avoids(world, c)]
    roll = rng.random()
    if p["wealth"] < 150 and kin and roll < 0.6:
        k = rng.choice(kin)
        took = min(k["wealth"], rng.randrange(100, 300))
        k["wealth"] -= took
        world.adjust(k["id"], p["id"], affection=-20, trust=-25)
        _add_infamy(world, 1)
        return (f"가진 돈이 없자 {world.display_name(k['id'])}의 돈 {took}전에 몰래 손을 대 기방에서 하룻밤에 날렸다. "
                f"이튿날 {josa(world.display_name(k['id']), '이/가')} 빈 돈궤를 보고 말을 잃었다.")
    if women and roll < 0.75:
        seen = [c for c in women if world.rel(p["id"], c["id"]).get("seen")]
        return _harass(world, rng.choice(seen or women))  # 되도록 이야기에 나온 사람. 처음이면 누군지 밝힌다
    cost = min(p["wealth"], rng.randrange(200, 500))
    p["wealth"] -= cost
    _add_infamy(world, 2)
    return (f"기방에서 술에 취해 기생을 두고 다른 손님과 시비가 붙었고, 상을 엎었다. 깨진 그릇값까지 {cost}전을 물고 "
            "다시는 발을 들이지 말라는 소리를 들으며 쫓겨났다.")


def _eyed(world, c, days=60):
    """요즘 눈앞에서 직접 본 사람인가 (장면에 나와 마주친 날로부터 두 달)."""
    e = world.rel(_p(world)["id"], c["id"]).get("eyed")
    return e is not None and world.date - e <= days


def _promised(world, c):
    """정혼했거나 혼인한 사이."""
    p = _p(world)
    return p.get("betrothed") == c["id"] or p.get("spouse") == c["id"] or c.get("betrothed") == p["id"] \
        or "부부" in (world.rel(p["id"], c["id"]).get("types") or [])


def _harass_targets(world):
    from engine import crime_b
    p = _p(world)
    return [c for c in _present(world) if c["gender"] != p["gender"] and crime_b.can_violate(world, c)
            and world.age_of(c["id"]) <= 40 and c.get("role") != "매파" and not _promised(world, c) and _eyed(world, c)
            and not c.get("family", {}).get("of_player") and not c.get("historical") and not aftermath_avoids(world, c)]


def _harass(world, t):
    """술기운에 치근덕거리다 망신 (성폭력이 아니다). 상대는 만 18세 이상 (crime_b.can_violate)."""
    p = _p(world)
    world.adjust(t["id"], p["id"], affection=-25, resentment=25, fear=10)
    _add_infamy(world, 3)
    world.log_event("harass", [p["id"], t["id"]], [f"플레이어가 {{p:{t['id']}}}에게 추근대다 망신을 당함"], source="성향")
    nm = _nm(world, t)
    known = world.rel(p["id"], t["id"]).get("knows_name")
    return ("그날 저녁, 답답한 속을 달래려고 주막에 나가 술을 들이켰다. "
            f"술기운이 오른 채 돌아오는 길에 {josa(nm, '과/와')} 마주쳤다. "
            + ("평소 같으면 인사나 하고 지나쳤을 사이였다. " if known else "")
            + "그런데 그날따라 눈길이 떨어지지 않았고, 정신을 차렸을 때는 이미 치근덕거리며 그 손목을 붙잡고 있었다. "
            "뿌리치는 손에 뺨을 맞았고, 몰려든 사람들 앞에서 망신을 당했다. 그 일은 동네에 금세 퍼졌다.")


LEAD_ACT = {"trainM": "몇 날 며칠 마당에서 창만 휘두르며 사람 구경도 제대로 못 하던 나날이었다.",
            "trainS": "몇 날 며칠 방에 틀어박혀 책만 붙들고 지내던 나날이었다.",
            "work": "날마다 일에 매여 숨 돌릴 틈도 없이 지내던 나날이었다."}
LEAD_MIND = {
    "lust": "가슴 한구석에 눌러 두었던 욕정이 어느 순간 한꺼번에 치밀어 올랐다.",
    "martial": "창을 잡고 싶은 마음이 하루 종일 손끝을 떠나지 않았다. 결국 참지 못했다.",
    "sloth": "몸도 마음도 늘어질 대로 늘어져, 어느 아침 끝내 자리를 털고 일어나지 못했다.",
    "spend": "답답한 속을 풀고 싶어 손이 근질거리던 참에, 저잣거리에서 아는 얼굴들을 마주쳤다.",
    "drink": "며칠째 목이 타는 듯한 술 생각을 눌러 오던 참이었다. 딱 한 잔만 하자고 주막에 들어간 것이 화근이었다.",
    "gamble": "노름판의 패 소리가 며칠째 귓가를 떠나지 않았다. 지나는 길에 노름판을 슬쩍 들여다본 것이 화근이었다.",
}


def _lapse_lead(world, k):
    """일탈 앞에 까는 흐름: 하던 일(있으면) + 그동안 눌러 온 마음."""
    act = world.flags.get("last_activity")
    lead = "" if (k == "martial" and act == "trainM") else LEAD_ACT.get(act, "")
    return (lead + " " if lead else "") + LEAD_MIND.get(k, "") + " "


def _lapse(world, k):
    p = _p(world)
    U = ensure(world)
    rng = world.rng
    v = U["v"]
    text = None
    if k == "lust":
        # 기방에 가는 것은 일탈이 아니다(그 시절 사내들의 흔한 일). 참다 참다 터지면 정말로 선을 넘는다.
        text = _lust_lapse(world)
    elif k == "martial":
        p.setdefault("exp", {})["무예"] = p["exp"].get("무예", 0) + 15
        lost = min(p["wealth"], 60)
        p["wealth"] -= lost
        text = "해야 할 일을 내팽개치고 해가 질 때까지 창만 휘둘렀다. 그날 벌어야 할 품삯은 날아갔다."
    elif k == "sloth":
        lost = min(p["wealth"], 40)
        p["wealth"] -= lost
        text = "며칠을 그냥 누워 지냈다. 일을 나가야 한다는 생각은 들었지만 몸이 따라 주지 않았다."
    elif k == "spend":
        cost = min(p["wealth"], rng.randrange(100, 300))
        p["wealth"] -= cost
        text = f"저잣거리에서 아는 얼굴들을 붙잡고 술을 사고 인심을 썼다. 정신을 차리고 보니 {cost}전이 없었다."
        for c in world.present_npcs()[:3]:
            world.adjust(c["id"], p["id"], affection=4)
    elif k == "drink":
        cost = min(p["wealth"], rng.randrange(40, 150))
        p["wealth"] -= cost
        p["health"] = clamp(p["health"] - 2, 1, 100)
        text = f"정신을 차려 보니 주막 바닥이었다. 전대에서 {cost}전이 빠져 있었다."
        others = [c for c in world.present_npcs() if not c.get("family", {}).get("of_player")]
        if others and rng.random() < 0.5:
            o = rng.choice(others)
            world.adjust(o["id"], p["id"], affection=-8, respect=-6)
            text += f" 취한 김에 {world.display_name(o['id'])}에게 무슨 험한 말을 했다는데, 기억이 나지 않는다."
    elif k == "gamble":
        bet = min(p["wealth"], rng.randrange(100, 400))
        if bet <= 0:
            text = "노름판 언저리를 맴돌았지만 걸 돈이 한 푼도 없었다."
        else:
            p["wealth"] -= bet
            text = f"발이 저절로 노름판으로 갔다. 판이 끝났을 때 {bet}전이 남의 손에 넘어가 있었다."
    if text:
        v[k] = 35
        U["strain"] = clamp(U["strain"] - 25, 0, 100)
        # 결과만 툭 던지지 않는다: 하던 일 → 쌓인 마음 → 저지른 일, 납득할 흐름으로 보여 준다
        world.witnessed.append({"text": _lapse_lead(world, k) + text, "raw": True})
        world.add_chronicle(text)
        world.log_event("urge_lapse", [p["id"]], [f"끌림을 이기지 못함({k}): {text}"], visibility="private", source="성향")


# ------------------------------------------------------------ 대상 찾기 (현실처럼, 눈에 보이는 것만)

def _nm(world, c):
    """선택지에 쓰는 이름: 아는 사이지만 이야기에 처음 나오는 고향 사람이면 '이웃집 딸 엄연'처럼 누군지 붙인다."""
    r = world.rel(world.player_id, c["id"])
    w = world.who(c["id"]) if r.get("knows_name") and not r.get("seen") else ""
    return f"{w} {world.display_name(c['id'])}" if w else world.display_name(c["id"])


def _present(world):
    return [c for c in world.present_npcs() if c["alive"] and c.get("accessible", True)]


def _strangers(world):
    """식구가 아닌 어른들 (시비·싸움 상대). 당신을 피해 다니는 피해자는 눈앞에 없다."""
    return [c for c in _present(world) if not c.get("family", {}).get("of_player") and world.age_of(c["id"]) >= 16
            and not aftermath_avoids(world, c)]


def _grudge_target(world):
    p = _p(world)
    ts = [c for c in _present(world) if world.rel(p["id"], c["id"])["resentment"] >= 40]
    return max(ts, key=lambda c: world.rel(p["id"], c["id"])["resentment"]) if ts else None


def _envy_target(world):
    p = _p(world)
    ts = [c for c in _present(world) if world.rel(p["id"], c["id"])["knows_name"] and not c.get("family", {}).get("of_player")
          and (c.get("office") or c.get("wealth", 0) > p.get("wealth", 0) * 3) and world.age_of(c["id"]) >= 16]
    return ts[0] if ts else None


def _injustice_here(world):
    """이 고을의 억울한 일: 범인이 잡히지 않은 사건(플레이어가 저지른 것 말고)."""
    from engine import crime
    p = _p(world)
    for cs in crime.ensure(world)["cases"]:
        if cs["region"] == p.get("location") and cs["status"] == "open" and cs["perp"] != p["id"] and cs.get("found", True) \
                and cs["victim"] != p["id"] and not cs.get("justice_done"):
            return cs
    return None


def _parents_far(world):
    p = _p(world)
    fam = p.get("family") or {}
    alive = [world.characters[c] for c in (fam.get("father"), fam.get("mother")) if c and world.characters[c]["alive"]]
    return [c for c in alive if c.get("location") != p.get("location")]


def street_trouble(world, chance):
    """저잣거리의 횡포: 센 놈이 약한 이를 윽박지르고 때린다. 그날 하루만 눈앞에 있다. 띄웠으면 글을 돌려준다."""
    p = _p(world)
    day = world.date
    if world.flags.get("street") or world.phase != "world" or p.get("army"):
        return None
    if world.rng.random() >= chance:
        return None
    people = [c for c in _present(world) if world.age_of(c["id"]) >= 16 and not c.get("family", {}).get("of_player")
              and not c.get("office") and not (c.get("historical") and c.get("importance", 3) <= 1)]
    if len(people) < 2:
        return
    def nasty(c):
        tr = c.get("traits") or []
        return look_strength(world, c["id"]) + (1.5 if c["personality"]["도덕"] < 40 else 0) + 1.0 * any(t in tr for t in ("잔혹", "오만", "가학", "탐욕"))
    bully = max(people, key=nasty)
    if nasty(bully) < 1.0:
        return
    weak = [c for c in people if c["id"] != bully["id"] and look_strength(world, c["id"]) < look_strength(world, bully["id"]) - 0.5]
    if not weak:
        return
    victim = world.rng.choice(weak)
    world.flags["street"] = {"day": day, "bully": bully["id"], "victim": victim["id"]}
    b, v = world.display_name(bully["id"]), world.display_name(victim["id"])
    text = (f"저잣거리 한복판에서 {josa(b, '이/가')} {josa(v, '을/를')} 윽박지르며 손찌검을 하고 있다. "
            "사람들은 슬금슬금 비켜 서서 눈길을 돌린다. 괜히 끼었다가 무슨 꼴을 당할지 모르니까.")
    world.log_event("street_trouble", [bully["id"], victim["id"], p["id"]], [text], source="성향")
    return text


def _weak_looking(world, need_adult_other_sex=False):
    """만만해 보이는 사람 (눈대중). 성(性)에 얽힌 대상은 crime_b.can_violate를 거친다."""
    from engine import crime_b
    p = _p(world)
    out = []
    for c in _present(world):
        if c.get("family", {}).get("of_player") or c.get("office") or (c.get("historical") and c.get("importance", 3) <= 1):
            continue
        if aftermath_avoids(world, c):
            continue  # 당신을 보면 달아나는 사람 — 눈앞에 없다
        if not world.rel(p["id"], c["id"])["knows_name"] or not world.rel(p["id"], c["id"]).get("seen"):
            continue  # 이야기에 한 번도 나온 적 없는 사람을 겨누는 선택지는 띄우지 않는다
        if need_adult_other_sex and (c["gender"] == p["gender"] or not crime_b.can_violate(world, c)
                                     or world.age_of(c["id"]) > 40 or c.get("role") == "매파"):
            continue
        if need_adult_other_sex and (not _eyed(world, c) or _promised(world, c)):
            continue  # 말로만 들은 사람(매파가 꺼낸 혼처)이 아니라 요즘 눈앞에서 본 사람이어야 한다. 정혼한 사람은 겨누지 않는다
        if not need_adult_other_sex and world.age_of(c["id"]) < 16:
            continue
        label, d = sizing_up(world, p["id"], c["id"])
        if d >= 1.0:
            out.append((d, c))
    out.sort(key=lambda x: -x[0])
    return [c for _, c in out]


def _bully_reason(world, c):
    """괴롭힐 까닭이 보이는 사람만: 원한·맞수이거나, 바로 앞 장면에 나와 눈에 걸린 사람. (까닭 없이 아무나 겨누지 않는다)"""
    p = _p(world)
    r = world.rel(p["id"], c["id"])
    if r["resentment"] >= 10 or "맞수" in (r.get("types") or []):
        return True
    recent = " ".join(s["text"] for s in world.story[-2:])
    return c["name"] in recent or world.display_name(c["id"]) in recent


# ------------------------------------------------------------ 선택지

def candidates(world):
    p = _p(world)
    if world.phase != "world" or world.talking_to:
        return []
    U = ensure(world)
    v = U["v"]
    out = []
    low_moral = p["personality"]["도덕"] < 35

    def add(i, label, hint="마음이 끄는 일"):
        out.append({"id": f"urge:{i}", "label": label, "hint": hint})

    # 눈앞의 횡포 — 됨됨이에 따라 몸이 먼저 반응한다 (숫자가 아니라 성격·기질로)
    st = world.flags.get("street")
    if st and world.characters.get(st["bully"], {}).get("location") == p.get("location"):
        style = justice_style(p)
        b = world.display_name(st["bully"])
        tr = p["traits"]
        if style == "smart":
            add("street_smart", "맨주먹으로 덤비지 않고, 사람들을 불러 모으고 관원을 부르러 보낸다", "꾀로 막는다")
        if style in ("reckless", "busybody") or "피에 굶주림" in tr or "전투광" in tr:
            add("street_rush", f"앞뒤 가리지 않고 {b}에게 달려들어 막아선다", "주먹다짐")
        elif style == "smart" or (p["personality"]["대담"] >= 60 and p["personality"]["도덕"] >= 35):
            add("street_rush", f"{josa(b, '을/를')} 몸으로 막아선다", "주먹다짐")
        if style == "bystander":
            add("street_shout", "멀찍이서 '관원 나리!' 하고 소리만 질러 본다", "몸은 사린다")
        add("street_away", "괜히 휘말릴까 겁이 나, 못 본 척 지나간다" if style in ("bystander", "busybody") else "못 본 척 지나간다", "")
        if ("인정 많음" in tr or style == "smart") and len(out) < 4:
            add("street_tend", "그놈이 물러간 뒤 맞은 이를 부축해 상처를 돌봐 준다", "")
        if ("가학" in tr or "잔혹" in tr) and len(out) < 4:
            add("street_jeer", "한 걸음 물러서서 맞는 꼴을 구경한다", "")

    if v.get("lust", 0) >= HIGH:
        add("lust_mild", "기방에 들러 술 한잔에 시름을 푼다" if p["gender"] == "male" else "밤마실을 나가 마음 가는 이를 찾아 서성인다", "")
        if v["lust"] >= 75 and p["personality"]["도덕"] < 60:
            seen = [c for c in _harass_targets(world) if world.rel(p["id"], c["id"]).get("seen")]
            if seen:
                add(f"lust_harass:{seen[0]['id']}", f"술기운을 빌려 {_nm(world, seen[0])}에게 치근덕거린다", "망신을 살 수 있다")
        if low_moral and v["lust"] >= 75:
            t = next(iter(_weak_looking(world, need_adult_other_sex=True)), None)
            if t:
                add(f"lust_force:{t['id']}", f"{world.display_name(t['id'])}에게 품은 검은 마음을 누르지 못하고 뒤를 밟는다", "악행. 돌이킬 수 없다")
        fi = world.characters.get(p.get("betrothed")) if p.get("betrothed") else None
        if fi and fi["alive"] and fi.get("location") == p.get("location"):
            add(f"tryst:{fi['id']}", f"혼례 전에 {josa(_nm(world, fi), '을/를')} 몰래 만나러 간다", "들키면 양쪽 집안 망신")
        add("hold:lust", "치미는 정욕을 누르고 마음을 다잡는다", "참는다")
    if v.get("martial", 0) >= HIGH:
        add("martial", "모든 일을 제쳐 두고 무예에만 파묻힌다", "열흘. 품삯을 잃는다")
    if v.get("fight", 0) >= HIGH:
        ts = [c for c in _strangers(world) if c.get("army") or "협객" in (c.get("occupation") or "") or look_strength(world, c["id"]) >= 1]
        if ts:
            add(f"brawl:{ts[0]['id']}", f"센 척하는 {_nm(world, ts[0])}에게 시비를 걸어 한판 붙는다")
    if v.get("cruel", 0) >= HIGH or v.get("bully", 0) >= HIGH:
        t = next(iter(c for c in _weak_looking(world) if _bully_reason(world, c)), None)
        if t:
            add(f"bully:{t['id']}", f"만만해 보이는 {josa(world.display_name(t['id']), '을/를')} 괴롭히며 화풀이를 한다", "악행")
    if v.get("pride", 0) >= HIGH:
        ts = _strangers(world)
        if ts:
            add(f"insult:{ts[0]['id']}", f"{josa(_nm(world, ts[0]), '을/를')} 대놓고 깔보는 말을 내뱉는다")
    if v.get("envy", 0) >= HIGH:
        t = _envy_target(world)
        if t:
            add(f"envy:{t['id']}", f"잘나가는 {_nm(world, t)}의 앞길을 몰래 막을 궁리를 한다", "모략")
    if v.get("revenge", 0) >= HIGH:
        t = _grudge_target(world)
        if t:
            add(f"revenge:{t['id']}", f"{world.display_name(t['id'])}에게 진 빚을 이번에야말로 갚아 줄 궁리를 한다", "모략·악행")
    if v.get("sloth", 0) >= HIGH:
        add("sloth", "오늘은 아무것도 하기 싫다. 그냥 드러눕는다", "사흘")
    if v.get("spend", 0) >= HIGH:
        add("spend", "아는 이들을 불러 모아 술과 고기를 크게 낸다", "돈이 든다")
    if v.get("blood", 0) >= HIGH:
        add("hunt", "피 냄새가 그립다. 활과 칼을 챙겨 사냥을 나간다", "사흘")
        if v.get("fight", 0) < HIGH:
            ts = [c for c in _strangers(world) if look_strength(world, c["id"]) >= 1]
            if ts:
                add(f"brawl:{ts[0]['id']}", f"{world.display_name(ts[0]['id'])}에게 괜한 시비를 걸어 한판 붙는다")
    if v.get("drink", 0) >= HIGH:
        add("drink", "주막에 틀어박혀 술독을 비운다", "하루")
    if v.get("gamble", 0) >= HIGH:
        add("gamble", "노름판에 끼어들어 한밑천 걸어 본다", "운에 맡긴다")
    if v.get("greed", 0) >= HIGH and "탐욕" in p["traits"] and p["personality"]["도덕"] < 50:
        add("greed", "남의 재물에 손을 댈 궁리를 한다", "악행")
    if v.get("filial", 0) >= HIGH and _parents_far(world):
        add("filial", "고향의 부모님께 돈과 안부를 부친다", "300전 남짓")
    if v.get("justice", 0) >= HIGH:
        cs = _injustice_here(world)
        if cs:
            if justice_style(p) == "smart":
                add(f"justice:{cs['id']}", "이 고을의 억울한 일을 그냥 넘기지 못하고, 누가 저질렀는지 캐고 다닌다", "사흘. 의로운 일")
            else:
                add(f"justice_rush:{cs['id']}", "이 고을의 억울한 일을 참을 수 없다. 소문에 짚이는 자를 당장 찾아가 따진다", "의로운 일. 앞뒤는 모른다")
    lead = world.flags.get("justice_lead")
    if lead and world.characters.get(lead["perp"], {}).get("alive"):
        add(f"justice_report:{lead['case']}", f"알아낸 일을 관아에 고한다 ({world.display_name(lead['perp'])}의 짓이다)", "의로운 일")
        add(f"justice_punish:{lead['perp']}", f"{josa(world.display_name(lead['perp']), '을/를')} 직접 찾아가 혼쭐을 낸다", "주먹으로 갚는다")
    # 눈앞의 횡포는 그 자체가 한 장면이다
    street = [c for c in out if c["id"].startswith("urge:street_")]
    if street:
        return street[:4]
    # 충동은 한 번에 가장 센 두 가지만 (선택지 칸을 다 차지해 평범한 삶을 밀어내지 않게)
    KIND_OF = {"tryst": "lust", "lust_mild": "lust", "lust_harass": "lust", "lust_force": "lust", "hold": "lust", "martial": "martial", "brawl": "fight",
               "bully": "cruel", "insult": "pride", "envy": "envy", "revenge": "revenge", "sloth": "sloth", "spend": "spend",
               "hunt": "blood", "drink": "drink", "gamble": "gamble", "greed": "greed", "filial": "filial",
               "justice": "justice", "justice_rush": "justice", "justice_report": "justice_lead", "justice_punish": "justice_lead"}

    def kind(c):
        return KIND_OF.get(c["id"].split(":")[1], "other")

    def power(k):
        if k == "justice_lead":
            return 200
        if k == "fight":
            return max(v.get("fight", 0), v.get("blood", 0))
        if k == "cruel":
            return max(v.get("cruel", 0), v.get("bully", 0))
        return v.get(k, 0)
    kinds = sorted(dict.fromkeys(kind(c) for c in out), key=power, reverse=True)[:2]
    return [c for c in out if kind(c) in kinds][:3]


# ------------------------------------------------------------ 고른 뒤

def resolve(world, aid):
    from engine import military as M  # noqa: F401
    from engine.simulation import pass_days
    p = _p(world)
    U = ensure(world)
    v = U["v"]
    rng = world.rng
    _, what = aid.split(":", 1)
    arg = None
    if ":" in what:
        what, arg = what.split(":", 1)
    facts = []
    if what == "hold":
        v[arg] = clamp(v.get(arg, 0) - 25, 0, 100)
        U["strain"] = clamp(U["strain"] + 12, 0, 100)
        facts.append("이를 악물고 그 생각을 떨쳐 냈다. 그러나 속은 오래도록 타들어 갔다.")
        return {"scene_type": "routine", "facts": facts}
    if what == "tryst":
        # 혼례 전에 정혼한 이를 몰래 만난다 — 그 시절엔 남의 눈이 무섭다
        c = world.characters.get(int(arg)) if arg else None
        if not c or not c["alive"]:
            return {"scene_type": "routine", "facts": ["만날 사람이 없었다."]}
        world.advance_parts(3)
        v["lust"] = clamp(v.get("lust", 0) - 35, 0, 100)
        nm = _nm(world, c)
        world.adjust(c["id"], p["id"], affection=8)
        world.rel(p["id"], c["id"])["eyed"] = world.date
        facts = [f"해가 진 뒤 {nm}네 집 뒤 뽕나무 밭 가장자리에서 기다렸다. 한참 만에 {josa(nm, '이/가')} 물동이를 핑계로 나왔다. "
                 "얼굴을 제대로 마주 보지도 못한 채 몇 마디를 주고받았다. 어둠 속에서도 귀밑이 붉어진 것이 보였다."]
        if rng.random() < 0.2:
            fam = [o for o in world.characters.values() if o["alive"] and "가족" in world.rel(o["id"], c["id"])["types"]]
            for o in fam:
                world.adjust(o["id"], p["id"], respect=-10, affection=-5)
            _add_infamy(world, 1)
            facts.append("그때 담 너머에서 헛기침 소리가 났다. 그 집 어른이었다. 이튿날 동네에 혼례도 치르기 전에 남의 집 자식을 불러낸다는 말이 돌았다.")
        else:
            facts.append("멀리서 개 짖는 소리가 나자 황급히 돌아섰다. 혼례 날이 손꼽아 기다려졌다.")
        return {"scene_type": "routine", "facts": facts, "focus_npc": c["id"]}
    if what == "lust_mild":
        # 그 시절 사내들의 흔한 일 — 일탈이 아니다 (악명 없음). 돈이 없으면 풀지 못한다.
        world.advance_parts(3)
        if p["gender"] != "male":
            v["lust"] = 40
            U["strain"] = clamp(U["strain"] - 15, 0, 100)
            facts.append("밤마실을 나가 저잣거리 끝까지 걸었다. 마음 가는 얼굴을 먼발치에서 보고 돌아오니 가슴이 조금 가라앉았다.")
            return {"scene_type": "routine", "facts": facts}
        cost = min(p["wealth"], rng.randrange(150, 400))
        if cost < 100:
            v["lust"] = clamp(v["lust"] + 5, 0, 100)
            facts.append("기방 문 앞까지 갔으나 가진 돈이 없어 돌아섰다. 속이 더 타들어 갔다.")
            return {"scene_type": "routine", "facts": facts}
        p["wealth"] -= cost
        v["lust"] = 15
        U["strain"] = clamp(U["strain"] - 30, 0, 100)
        facts.append(f"기방의 등불 아래서 술잔을 기울이며 밤을 보냈다. {cost}전이 들었다. 쌓였던 것이 한결 풀렸다.")
        return {"scene_type": "routine", "facts": facts}
    if what == "lust_harass":
        t = world.characters.get(int(arg))
        if not t or not t["alive"] or t.get("location") != p.get("location"):
            return {"scene_type": "routine", "facts": ["찾아가 보았으나 그 사람은 보이지 않았다. 달아오른 속만 끓었다."]}
        world.advance_parts(2)
        text = _harass(world, t)
        v["lust"] = 35
        U["strain"] = clamp(U["strain"] - 25, 0, 100)
        world.add_chronicle(text)
        world.log_event("urge_lapse", [p["id"], t["id"]], [f"끌림을 이기지 못함(lust): {text}"], visibility="private", source="성향")
        return {"scene_type": "routine", "facts": [text], "focus_npc": t["id"]}
    if what == "lust_force":
        # 큰 죄는 여기서 끝나지 않는다: 기존의 '꾸미기' 흐름으로 들어가 어떻게 할지까지 플레이어가 고른다 (성인만)
        from engine import crime, crime_b
        t = world.characters.get(int(arg))
        if not crime_b.can_violate(world, t):
            return {"scene_type": "routine", "facts": ["그럴 수는 없었다."]}
        crime.ensure(world)["plan"] = {"step": "how", "kind": "violate", "target": t["id"]}
        world.phase = "crime"
        v["lust"] = clamp(v["lust"] - 10, 0, 100)
        return {"scene_type": "crime", "facts": [f"{josa(world.display_name(t['id']), '이/가')} 혼자 걷는 것을 보았다. 검은 마음이 고개를 들었다."],
                "focus_npc": t["id"]}
    if what == "martial":
        pass_days(world, 10)
        p.setdefault("exp", {})["무예"] = p["exp"].get("무예", 0) + 40
        if rng.random() < 0.3:
            p["attributes"]["무력"] = clamp(p["attributes"]["무력"] + 1, 0, 100)
        lost = min(p["wealth"], 150)
        p["wealth"] -= lost
        v["martial"] = 10
        U["strain"] = clamp(U["strain"] - 20, 0, 100)
        facts.append("열흘 동안 다른 일은 모두 잊고 창과 칼만 붙들었다. 손바닥이 터지고 다시 굳었다. 그사이 벌었어야 할 품삯은 날아갔다.")
        return {"scene_type": "time_skip", "facts": facts}
    if what == "sloth":
        pass_days(world, 3)
        p["health"] = clamp(p["health"] + 5, 0, 100)
        v["sloth"] = 10
        facts.append("사흘을 그냥 누워 지냈다. 몸은 편했지만 해야 할 일이 그대로 쌓였다.")
        return {"scene_type": "time_skip", "facts": facts}
    if what == "spend":
        cost = min(p["wealth"], rng.randrange(200, 500))
        p["wealth"] -= cost
        for c in world.present_npcs()[:4]:
            world.adjust(c["id"], p["id"], affection=6, respect=3)
        v["spend"] = 10
        facts.append(f"아는 이들을 불러 모아 술과 고기를 크게 냈다. {cost}전이 들었다. 다들 당신의 이름을 부르며 잔을 들었다.")
        return {"scene_type": "routine", "facts": facts}
    t = world.characters.get(int(arg)) if arg and arg.isdigit() else None
    if what == "brawl" and t:
        return _brawl(world, t, "fight")
    if what == "bully" and t:
        v["cruel"] = v["bully"] = 10
        world.adjust(t["id"], p["id"], fear=20, resentment=25, affection=-25)
        from engine import aftermath
        left = aftermath.bruise(world, t, "bully")  # 밀쳐 넘어진 자국이 며칠 간다
        world.flags.setdefault("infamy", {}).setdefault(p.get("location") or "", 0)
        world.flags["infamy"][p.get("location") or ""] += 3
        facts.append(f"{josa(world.display_name(t['id']), '을/를')} 을러대고 밀치며 화풀이를 했다. {josa(world.display_name(t['id']), '은/는')} 고개를 숙인 채 아무 말도 하지 못했다.")
        if left:
            facts.append(f"{world.display_name(t['id'])}의 몸에 {josa(left[0], '이/가')} 남았다.")
        world.add_chronicle(f"{josa(world.display_name(t['id']), '을/를')} 괴롭혔다.")
        return {"scene_type": "routine", "facts": facts, "focus_npc": t["id"]}
    if what == "insult" and t:
        v["pride"] = 10
        world.adjust(t["id"], p["id"], resentment=15, affection=-15, respect=-5)
        facts.append(f"{josa(world.display_name(t['id']), '을/를')} 내려다보며 깔보는 말을 내뱉었다. 상대의 얼굴이 굳었다.")
        return {"scene_type": "routine", "facts": facts, "focus_npc": t["id"]}
    if what in ("envy", "revenge") and t:
        # 모략·악행은 기존의 '꾸미기'로 이어진다 (무엇을, 어떻게는 플레이어가 고른다)
        from engine import crime
        v[what] = 15
        crime.start_plan(world)
        return {"scene_type": "crime", "facts": [f"{world.display_name(t['id'])}의 얼굴이 자꾸 떠올랐다. 이대로 둘 수는 없다는 생각이 들었다."],
                "focus_npc": t["id"]}
    if what.startswith("street_"):
        return _street(world, what)
    if what == "hunt":
        pass_days(world, 3)
        v["blood"] = 15
        U["strain"] = clamp(U["strain"] - 15, 0, 100)
        got = rng.random() < 0.3 + p["attributes"]["무력"] / 250
        if got:
            p["wealth"] += rng.randrange(30, 120)
        facts.append("사흘 동안 산을 헤집었다. " + ("멧돼지의 숨통을 끊었을 때 손에 묻은 뜨거운 피에 가슴이 쿵쾅거렸다. 고기와 가죽을 팔아 몇 푼 손에 쥐었다." if got
                                                   else "짐승은 끝내 잡히지 않았다. 빈손으로 내려오는 길 내내 손이 근질거렸다."))
        return {"scene_type": "time_skip", "facts": facts}
    if what == "drink":
        cost = min(p["wealth"], rng.randrange(30, 100))
        p["wealth"] -= cost
        v["drink"] = 15
        U["strain"] = clamp(U["strain"] - 20, 0, 100)
        p["health"] = clamp(p["health"] - 1, 1, 100)
        world.advance_parts(3)
        facts.append(f"주막에 앉아 해가 질 때까지 술독을 비웠다. {cost}전이 들었다. 이튿날 머리가 깨질 듯 아팠다.")
        return {"scene_type": "routine", "facts": facts}
    if what == "gamble":
        bet = min(p["wealth"], rng.randrange(100, 400))
        v["gamble"] = 20
        U["strain"] = clamp(U["strain"] - 20, 0, 100)
        if bet <= 0:
            return {"scene_type": "routine", "facts": ["노름판에 끼려 했으나 걸 돈이 없어 쫓겨났다."]}
        if rng.random() < 0.42:
            p["wealth"] += bet
            facts.append(f"패가 붙었다. {bet}전을 걸어 곱절로 땄다. 손이 떨렸다. 한 판만 더 하고 싶었다.")
            v["gamble"] = 45  # 따면 더 빠져든다
        else:
            p["wealth"] -= bet
            facts.append(f"{bet}전을 걸었다가 몽땅 잃었다. 본전 생각에 밤새 잠이 오지 않았다.")
        return {"scene_type": "routine", "facts": facts}
    if what == "greed":
        from engine import crime
        v["greed"] = 15
        crime.start_plan(world)
        return {"scene_type": "crime", "facts": ["남의 곳간과 전대가 자꾸 눈에 밟혔다."]}
    if what == "filial":
        par = _parents_far(world)
        cost = min(p["wealth"], 300)
        p["wealth"] -= cost
        for c in par:
            world.adjust(c["id"], p["id"], affection=10, trust=5)
            c["wealth"] = c.get("wealth", 0) + cost // max(1, len(par))
        v["filial"] = 0
        U["strain"] = clamp(U["strain"] - 15, 0, 100)
        facts.append(f"고향 가는 장사꾼 편에 {cost}전과 안부 편지를 부쳤다. 마음이 조금 놓였다.")
        return {"scene_type": "routine", "facts": facts}
    if what == "justice_rush":
        return _justice_rush(world, int(arg))
    if what == "justice":
        return _justice_probe(world, int(arg))
    if what == "justice_report":
        return _justice_report(world, int(arg))
    if what == "justice_punish" and t:
        world.flags.pop("justice_lead", None)
        return _brawl(world, t, "justice")
    return {"scene_type": "routine", "facts": ["마음을 접었다."]}


def _brawl(world, t, why):
    """시비·주먹다짐. 승패는 진짜 몸(무력)이 정한다 — 눈대중이 틀렸으면 큰코다친다."""
    rng = world.rng
    p = _p(world)
    U = ensure(world)
    mine = p["attributes"]["무력"] + rng.randrange(-15, 16)
    his = t["attributes"]["무력"] + rng.randrange(-15, 16)
    name = world.display_name(t["id"])
    label, _ = sizing_up(world, p["id"], t["id"])
    facts = []
    U["v"]["fight"] = 10
    if mine >= his:
        t["health"] = clamp(t["health"] - rng.randrange(10, 30), 1, 100)
        world.adjust(t["id"], p["id"], resentment=20 if why == "fight" else 30, fear=15, respect=10, affection=-15)
        facts.append(f"{josa(name, '과/와')} 주먹이 오갔다. 몇 합 만에 {josa(name, '이/가')} 흙바닥에 나뒹굴었다.")
        from engine import growth
        growth.combat(world, foe_mu=t["attributes"]["무력"], won=True, weight=0.4)
        from engine import aftermath
        left = aftermath.bruise(world, t, "brawl")
        if left:
            facts.append(f"{josa(name, '은/는')} {josa(left[0], '을/를')} 감싸 쥐고 일어났다.")
        if "피에 굶주림" in p["traits"] and (U["v"].get("blood", 0) >= 40 or "가학" in p["traits"]):
            # 피를 보자 멈추지 못한다 — 죽이지는 않지만(큰 죄는 선택으로만) 크게 상하게 한다
            from engine.battle import _injure
            _injure(world, t, 15, 35, "부러진 뼈")
            t["health"] = max(t["health"], 5)  # 죽이지는 않는다 (살인은 선택으로만)
            world.adjust(t["id"], p["id"], fear=25, resentment=20)
            for c in world.present_npcs()[:4]:
                if c["id"] != t["id"]:
                    world.adjust(c["id"], p["id"], fear=10, affection=-6)
            world.flags.setdefault("infamy", {}).setdefault(p.get("location") or "", 0)
            world.flags["infamy"][p.get("location") or ""] += 2
            facts.append("코피가 터지는 것을 본 순간 머릿속이 하얘졌다. 쓰러진 상대를 몇 번이고 더 짓밟았다. "
                         "누군가 뒤에서 끌어안아 떼어 놓고서야 멈췄다. 둘러선 사람들의 얼굴이 질려 있었다.")
            U["v"]["blood"] = 10
        if why in ("justice", "street"):
            for c in world.present_npcs()[:4]:
                if c["id"] != t["id"]:
                    world.adjust(c["id"], p["id"], respect=8, affection=5)
            facts.append("구경하던 사람들 사이에서 '잘했다'는 소리가 터져 나왔다.")
    else:
        from engine.battle import _injure
        gap = his - mine
        if gap >= 20 or p["attributes"]["무력"] < 35:  # 몸도 안 되는데 덤볐다 — 실컷 얻어맞는다
            _injure(world, p, 20, 40, "부러진 갈비")
            p["health"] = max(p["health"], 5)  # 길거리 주먹다짐으로 죽지는 않는다
            facts.append(f"{label.replace('보인다', '보였던')} {josa(name, '은/는')} 생각보다 훨씬 셌다. 주먹 한 번 제대로 뻗어 보지 못하고 "
                         "흙바닥에 엎어진 채 발길질을 받았다. 사람들이 말리지 않았다면 어찌 되었을지 모른다.")
        else:
            _injure(world, p, 8, 25, "얼굴의 멍")
            p["health"] = max(p["health"], 5)
            facts.append(f"{label.replace('보인다', '보였던')} {josa(name, '은/는')} 생각보다 훨씬 셌다. 몇 대 맞고 흙바닥에 나뒹군 것은 당신이었다.")
        world.adjust(t["id"], p["id"], resentment=10)
        if why in ("justice", "street"):
            for c in world.present_npcs()[:4]:
                if c["id"] != t["id"]:
                    world.adjust(c["id"], p["id"], respect=3, affection=2)  # 졌어도 나선 것은 사람들이 기억한다
    return {"scene_type": "routine", "facts": facts, "focus_npc": t["id"], "won": mine >= his}


def _street(world, what):
    """눈앞의 횡포에 어떻게 했나."""
    rng = world.rng
    p = _p(world)
    U = ensure(world)
    st = world.flags.pop("street", None)
    if not st:
        return {"scene_type": "routine", "facts": ["이미 끝난 일이었다."]}
    bully, victim = world.characters[st["bully"]], world.characters[st["victim"]]
    b, v = world.display_name(bully["id"]), world.display_name(victim["id"])
    world.rel(p["id"], bully["id"])["met"] = True
    world.rel(p["id"], victim["id"])["met"] = True
    U["v"]["justice"] = clamp(U["v"].get("justice", 0) - 30, 0, 100)
    facts = []
    if what == "street_rush":
        r = _brawl(world, bully, "street")
        if r.get("won"):
            world.adjust(victim["id"], p["id"], affection=25, trust=15)
            r["facts"].append(f"{josa(v, '은/는')} 몇 번이고 고개를 숙였다.")
        else:
            world.adjust(victim["id"], p["id"], affection=10)
        U["v"]["blood"] = clamp(U["v"].get("blood", 0) - 30, 0, 100)
        return r
    if what == "street_smart":
        chance = 0.35 + p["attributes"]["지력"] / 250 + p["attributes"]["매력"] / 300
        if rng.random() < chance:
            world.adjust(victim["id"], p["id"], affection=20, trust=15)
            world.adjust(bully["id"], p["id"], resentment=10)
            for c in world.present_npcs()[:4]:
                if c["id"] not in (bully["id"], victim["id"]):
                    world.adjust(c["id"], p["id"], respect=6, trust=4)
            facts.append(f"구경꾼들 사이로 들어가 '다들 보고만 있을 거요!' 하고 사람들을 한데 모았다. 누군가 관원을 부르러 뛰었다. "
                         f"사람이 불어나자 {josa(b, '은/는')} 침을 뱉고 물러갔다.")
        else:
            world.adjust(bully["id"], p["id"], resentment=20)
            facts.append(f"사람들을 불러 모으려 했지만 다들 고개를 돌렸다. 관원은 오지 않았다. {josa(b, '이/가')} 당신의 얼굴을 똑똑히 쳐다보고 갔다.")
        return {"scene_type": "routine", "facts": facts, "focus_npc": victim["id"]}
    if what == "street_shout":
        if rng.random() < 0.5:
            facts.append(f"멀찍이서 '관원 나리!' 하고 소리를 질렀다. {josa(b, '이/가')} 두리번거리더니 손을 털고 자리를 떴다.")
            world.adjust(victim["id"], p["id"], affection=5)
        else:
            facts.append(f"소리를 질렀지만 {josa(b, '은/는')} 콧방귀를 뀌었다. 오히려 이쪽을 노려보는 눈길에 슬그머니 뒷걸음질을 쳤다.")
            world.adjust(bully["id"], p["id"], resentment=8)
        return {"scene_type": "routine", "facts": facts}
    if what == "street_tend":
        world.adjust(victim["id"], p["id"], affection=15, trust=10)
        victim["health"] = clamp(victim["health"] + 5, 0, 100)
        facts.append(f"{josa(b, '이/가')} 물러간 뒤, 쓰러진 {josa(v, '을/를')} 부축해 일으키고 상처를 씻어 주었다.")
        return {"scene_type": "routine", "facts": facts, "focus_npc": victim["id"]}
    if what == "street_jeer":
        U["v"]["cruel"] = clamp(U["v"].get("cruel", 0) - 25, 0, 100)
        world.adjust(victim["id"], p["id"], resentment=15, affection=-15)
        facts.append(f"한 걸음 물러서서 {josa(v, '이/가')} 맞는 꼴을 끝까지 구경했다. 입가에 저도 모르게 웃음이 걸렸다.")
        return {"scene_type": "routine", "facts": facts}
    # 못 본 척
    if justice_style(p) in ("smart", "reckless"):
        U["strain"] = clamp(U["strain"] + 10, 0, 100)
        facts.append("고개를 돌리고 걸음을 재촉했다. 등 뒤에서 들리는 소리가 오래도록 귀에서 떠나지 않았다.")
    else:
        facts.append("괜히 휘말릴까 싶어 고개를 돌리고 지나쳤다. 다들 그렇게 했다.")
    return {"scene_type": "routine", "facts": facts}


def _justice_rush(world, case_id):
    """생각이 짧은 정의감: 증거 없이 소문만 믿고 짚이는 자를 찾아가 따진다. 엉뚱한 사람일 수도 있다."""
    from engine import crime
    rng = world.rng
    p = _p(world)
    cs = crime.case(world, case_id)
    U = ensure(world)
    U["v"]["justice"] = 20
    if not cs:
        return {"scene_type": "routine", "facts": ["따지러 갔으나 그 일은 이미 흐지부지되어 있었다."]}
    cs["justice_done"] = True
    right = rng.random() < 0.25 + 0.1 * len(cs.get("evidence") or []) + p["attributes"]["지력"] / 300
    perp = world.characters.get(cs["perp"])
    if right and perp and perp["alive"] and perp.get("location") == p.get("location"):
        t = perp
    else:
        pool = [c for c in _present(world) if world.age_of(c["id"]) >= 16 and c["id"] not in (cs["victim"], cs["perp"])
                and not c.get("family", {}).get("of_player") and not c.get("office")]
        if not pool:
            return {"scene_type": "routine", "facts": ["짚이는 자를 찾아 고을을 헤맸으나 아무도 찾지 못했다."]}
        t = max(pool, key=lambda c: look_strength(world, c["id"]) + rng.random())  # 험상궂어 보이는 자를 의심한다
        right = False
    world.rel(p["id"], t["id"]).update({"met": True})
    r = _brawl(world, t, "justice")
    if not right:
        world.adjust(t["id"], p["id"], resentment=25)
        for c in world.present_npcs()[:4]:
            if c["id"] != t["id"]:
                world.adjust(c["id"], p["id"], respect=-4)
        world.log_event("crime_truth", [p["id"], t["id"]], [f"[진실] 플레이어가 사건 {case_id}의 범인으로 엉뚱한 {{p:{t['id']}}}을 몰아세움"],
                        visibility="secret", source="성향")
        r["facts"].insert(0, f"소문만 믿고 {josa(world.display_name(t['id']), '을/를')} 찾아가 멱살을 잡았다. '네놈 짓이지!'")
        r["facts"].append("나중에 들으니, 그 일과는 아무 상관 없는 사람이었다는 말이 돌았다.")
    else:
        r["facts"].insert(0, f"소문만 믿고 {josa(world.display_name(t['id']), '을/를')} 찾아가 멱살을 잡았다. '네놈 짓이지!' 상대의 눈빛이 흔들렸다.")
    return r


def _justice_probe(world, case_id):
    from engine import crime
    from engine.simulation import pass_days
    rng = world.rng
    p = _p(world)
    cs = crime.case(world, case_id)
    U = ensure(world)
    U["v"]["justice"] = 20
    U["strain"] = clamp(U["strain"] - 15, 0, 100)
    pass_days(world, 3)
    if not cs:
        return {"scene_type": "routine", "facts": ["사흘을 캐고 다녔으나 아무것도 알아내지 못했다."]}
    chance = 0.15 + p["attributes"]["지력"] / 200 + p["attributes"]["매력"] / 400 + 0.1 * len(cs.get("evidence") or [])
    cs["justice_done"] = True
    if rng.random() < chance and cs["perp"] in world.characters and world.characters[cs["perp"]]["alive"]:
        perp = world.characters[cs["perp"]]
        world.rel(p["id"], perp["id"]).update({"knows_name": True})
        world.flags["justice_lead"] = {"case": case_id, "perp": perp["id"]}
        world.log_event("justice_found", [p["id"], perp["id"]], [f"플레이어가 사건 {case_id}의 범인이 {{p:{perp['id']}}}임을 알아냄"],
                        visibility="private", source="성향")
        return {"scene_type": "routine", "facts": [f"사흘 동안 소문과 흔적을 좇은 끝에, 그 일을 저지른 것이 {josa(world.display_name(perp['id']), '이라는/라는')} 것을 알아냈다."],
                "focus_npc": perp["id"]}
    return {"scene_type": "routine", "facts": ["사흘 동안 소문을 좇았으나 사람들은 입을 다물었다. 억울한 일은 그대로 묻히는 듯했다."]}


def _justice_report(world, case_id):
    from engine import crime
    p = _p(world)
    lead = world.flags.pop("justice_lead", None)
    cs = crime.case(world, case_id)
    if not (lead and cs and cs["status"] == "open"):
        return {"scene_type": "routine", "facts": ["관아에서는 이미 지난 일이라며 들으려 하지 않았다."]}
    crime._arrest(world, cs, lead["perp"])
    for c in world.present_npcs()[:5]:
        world.adjust(c["id"], p["id"], respect=8, trust=5)
    world.add_chronicle(f"억울한 일의 범인 {josa(world.display_name(lead['perp']), '을/를')} 관아에 고했다.")
    return {"scene_type": "routine", "facts": [f"관아에 그 일을 낱낱이 고했다. 사흘 뒤 {josa(world.display_name(lead['perp']), '이/가')} 붙잡혀 갔다. 고을 사람들이 당신을 다시 보았다."]}


# ------------------------------------------------------------ 저지른 뒤의 반응 (성격대로 저절로)

def after_crime(world, victim, cs, threaten_now=True):
    """큰 죄를 저지른 직후: 성격이 차갑고 독하면 입을 막으려 을러댄다. 지력이 낮으면 허술하다.
    threaten_now=False면 을러대기는 플레이어가 고른다 (겁탈 직후의 선택지)."""
    p = _p(world)
    if not victim or not victim["alive"]:
        return []
    rng = world.rng
    facts = []
    # 당한 사람은 그 일을 기억한다 (피함·수군거림·식구의 분노·고발 또는 떠남 — engine/aftermath.py)
    from engine import aftermath
    violate = str(cs.get("method") or "").startswith("vi") or cs.get("kind") == "violate"
    facts += aftermath.mark(world, victim, "violate" if violate else "violence", cs)
    U = ensure(world)
    for k in (("lust",) if violate else ("cruel", "bully", "fight", "blood")):
        if k in U["v"]:
            U["v"][k] = min(U["v"][k], 10)  # 저지른 직후에는 끌림이 가라앉는다
    cold = "냉정" in p["traits"] or "잔혹" in p["traits"] or p["personality"]["도덕"] < 35
    if cold and threaten_now:
        facts += threaten(world, victim, cs)
    elif p["attributes"]["지력"] < 40 and rng.random() < 0.35:
        cs.setdefault("evidence", []).append("허둥지둥 남긴 발자국")
    return facts


def threaten(world, victim, cs):
    """입을 막으려 을러댄다. 겁먹으면 입을 다물고, 아니면 원한이 깊어진다. 허술하면 엿듣는 사람이 생긴다."""
    p = _p(world)
    rng = world.rng
    facts = []
    if True:
        # 상대는 당신을 어떻게 보나 (숫자가 아니라 눈에 비친 당신)
        _, d = sizing_up(world, victim["id"], p["id"])
        scared = -d + (1.0 if victim["personality"]["대담"] < 50 else -0.5)
        facts.append("돌아서기 전에 낮게 을렀다. 입을 여는 날이 네 제삿날이라고.")
        for w_ in cs.get("witnesses", []):
            if w_["id"] == victim["id"]:
                if scared >= 0.5:
                    w_["stance"] = "침묵"
                    world.adjust(victim["id"], p["id"], fear=25)
                else:
                    world.adjust(victim["id"], p["id"], resentment=20)  # 협박이 오히려 원한을 키운다
        if p["attributes"]["지력"] < 40 and rng.random() < 0.45:
            # 허술함: 그 말을 엿들은 사람이 생긴다 — 협박 자체가 증거가 된다
            others = [c for c in world.present_npcs() if c["id"] not in (victim["id"],)]
            if others:
                o = rng.choice(others)
                cs.setdefault("witnesses", []).append({"id": o["id"], "knows_face": True, "noticed": False, "stance": "소문",
                                                        "told": [], "silenced": False})
                cs.setdefault("evidence", []).append("을러대는 소리를 들었다는 이웃의 말")
                world.log_event("crime_truth", [p["id"], o["id"]], [f"[진실] 플레이어가 을러대는 소리를 {{p:{o['id']}|이/가}} 엿들었다 (사건 {cs['id']})"],
                                visibility="secret", source="범죄")
    return facts


def satisfy(world, kind, amount):
    """그 끌림을 채우는 일을 했다 (예: 무예를 닦음)."""
    U = ensure(world)
    if kind in U["v"]:
        U["v"][kind] = clamp(U["v"][kind] - amount, 0, 100)


# ------------------------------------------------------------ AI에게 알릴 속마음 (숫자 없이)

WORDS = {"lust": "여색을 향한 갈증", "martial": "무예를 향한 집착", "fight": "누군가와 맞붙고 싶은 근질거림",
         "cruel": "약한 것을 짓밟고 싶은 어두운 마음", "pride": "남을 깔보고 싶은 마음", "envy": "잘나가는 이를 향한 시기",
         "suspicion": "사람을 믿지 못하는 마음", "revenge": "원수를 갚고 싶은 마음", "sloth": "모든 것이 귀찮은 마음",
         "greed": "더 가지고 싶은 욕심", "spend": "돈을 뿌리며 사람을 모으고 싶은 마음", "justice": "억울한 일을 그냥 넘기지 못하는 정의감",
         "blood": "피 냄새를 다시 맡고 싶은 짐승 같은 마음", "drink": "술 생각", "gamble": "노름판의 패가 눈앞에 어른거리는 마음",
         "filial": "멀리 계신 부모님 걱정"}


def mind_line(world):
    p = _p(world)
    U = p.get("urges") or {}
    v = U.get("v") or {}
    hot = sorted([(x, k) for k, x in v.items() if x >= 50], reverse=True)[:2]
    if not hot:
        return ""
    words = " · ".join(WORDS[k] for _, k in hot)
    strain = U.get("strain", 0)
    tail = " 참고 있느라 속이 타들어 간다." if strain >= 60 else ""
    return f"요즘 마음속에서 자꾸 고개를 드는 것 — {words}.{tail} (숫자로 말하지 말고 몸짓·생각으로만 비칠 것)"
