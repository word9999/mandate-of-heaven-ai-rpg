"""모사의 길 — 막부에 몸을 두고 계책으로 싸우는 사람.

- 막부의 자리: 종사 → 주부 → 참군 → 군사(軍師). 군사를 맡지 않는다 (engine/military.py의 STAFF).
- 군막 회의: 적이 가까우면 장수가 장수들과 모사들을 모아 계책을 묻는다.
  장수(무관)는 대개 정면으로 치자 하고, 다른 모사는 제 계책을 낸다. 주인공은 제 계책을 올리거나, 남의 말에 힘을 싣거나, 입을 다문다.
- 계책의 좋고 나쁨은 지력과 형세에 달렸다. 같은 '야습'이라도 지력이 모자라면 허술한 계책이 되어 되레 크게 진다.
- 장수가 누구 말을 듣느냐는 장수의 성품(우유부단·의심·오만·인재를 아낌)과 믿음, 다른 모사의 시기에 달렸다.
- 무관과 모사는 뜻이 맞기도, 부딪치기도 한다. 계책이 무관의 뜻을 꺾으면 그 무관은 앙금을 품는다.
- 쓴 계책은 다음 싸움에 실제로 들어간다. 이기면 계책을 낸 이의 공, 지면 그 탓을 두고 막부가 시끄럽다.
  남의 탓으로 돌리는 모사도 있다 (곽도가 장합을 참소해 장합·고람이 조조에게 넘어간 일처럼). 몰린 장수는 적에게 넘어가기도 한다.
"""

from data.regions import REGIONS
from engine import military as M
from engine.world import clamp, josa

PHASE = "council"
PLANS = {
    "fire": ("불로 친다", "바람이 마르는 철에 적진이나 군량 쌓인 곳에 불을 지르자는 계책"),
    "night": ("밤에 적진을 친다", "적이 방심한 틈에 밤을 타 진영을 덮치자는 계책"),
    "ambush": ("길목에 군사를 숨긴다", "좁은 길목에 군사를 숨겨 두고 적을 끌어들이자는 계책"),
    "wait": ("굳게 지키며 기다린다", "진을 굳게 지키며 적의 군량이 다하기를 기다리자는 계책"),
    "split": ("적장과 부장을 갈라놓는다", "거짓 편지와 소문으로 적장과 부장 사이를 벌려 놓자는 계책"),
    "lure": ("약한 척 물러나 끌어낸다", "일부러 물러나는 척하여 적을 끌어내 치자는 계책"),
    "front": ("정면으로 친다", "군사를 모아 정면으로 밀어붙이자는 계책"),
}


def _p(world):
    return world.player


def _army(world):
    a = M.army_of(world, world.player_id)
    return a if a and a["alive"] else None


def _chief(world):
    a = _army(world)
    if not a or not a.get("commander") or a["commander"] == world.player_id:
        return None
    c = world.characters.get(a["commander"])
    return c if c and c["alive"] else None


def _foe(world):
    from engine import stratagem
    fs = stratagem._foes(world, near=True)
    return max(fs, key=lambda b: b["troops"]) if fs else None


def _camp(world, a):
    """그 장수의 막하에 있는 사람: 같은 군, 또는 같은 세력으로 같은 고을에 와 있는 역사 인물 (원소 곁의 전풍·곽도·안량처럼)."""
    out = []
    for c in world.characters.values():
        if not c["alive"] or c["id"] in (world.player_id, a.get("commander")) or world.age_of(c["id"]) < 18:
            continue
        if c.get("army") == a["id"] or (c.get("historical") and c.get("faction") == a["faction"] and c.get("location") == a.get("location")
                                         and not (c.get("army") and c.get("army") != a["id"])):
            out.append(c)
    return out


def _generals(world, a):
    """회의에 앉는 무관: 무력이 높은 부장들."""
    out = [c for c in _camp(world, a) if not M.is_staff(world, c["id"]) and c["attributes"]["무력"] >= c["attributes"]["지력"]
           and (c["attributes"]["무력"] >= 70 or (a["officers"].get(str(c["id"])) or {}).get("rank") in M.OFFICER_RANKS)]
    out.sort(key=lambda c: (not c.get("historical"), -c["attributes"]["무력"]))
    return out[:2]


def _advisors(world, a):
    """회의에 앉는 다른 모사: 지력이 높고 무력은 낮은 사람."""
    out = [c for c in _camp(world, a) if c["attributes"]["지력"] >= 70 and c["attributes"]["무력"] < 70]
    out.sort(key=lambda c: (not c.get("historical"), -c["attributes"]["지력"]))
    return out[:2]


def _nm(world, cid):
    """막부 안의 사람과 적장의 이름은 안다 (척후가 깃발을 보고 온다)."""
    from engine import stratagem
    return stratagem._nm(world, cid)


def can_sit(world):
    """회의에 낄 수 있는 사람: 막부의 모사, 또는 지력이 뛰어난 장교."""
    from engine import talents
    rk = M.rank_of(world, world.player_id)
    return rk in M.STAFF or (rk in M.OFFICER_RANKS and talents.gifted(world, "지력"))


# ------------------------------------------------------------ 형세: 계책이 들어맞는 정도

def _fit(world, kind, a, b):
    from engine import calendar
    season = calendar.season(world.date)
    cmd = world.characters.get(b.get("commander")) or {}
    tr = cmd.get("traits") or []
    desc = REGIONS.get(b.get("location") or a.get("location"), {}).get("desc", "")
    hilly = any(k in desc for k in ("산", "고개", "험", "골짜기", "관"))
    rash = any(t in tr for t in ("오만", "충동", "전투광", "용맹"))
    wise = (cmd.get("attributes") or {}).get("지력", 50)
    f = 0.0
    if kind == "fire":
        f += 1.0 if season in ("가을", "겨울") else -0.8 if season == "여름" else 0.2
    elif kind == "night":
        f += (0.8 if rash else 0) + (0.6 if b.get("fatigue", 0) >= 30 else 0) - (0.8 if wise >= 80 else 0)
    elif kind == "ambush":
        f += (0.9 if hilly else -0.5) + (0.5 if rash else -0.3)
    elif kind == "wait":
        f += (0.8 if a.get("food", 60) > b.get("food", 60) + 10 else -0.6) + (0.3 if b["troops"] > a["troops"] else -0.2)
    elif kind == "split":
        from engine import stratagem
        dep = stratagem._deputy(world, b)
        f += (0.6 if dep else -1.0) + (0.6 if any(t in tr for t in ("의심병", "시기", "오만")) else -0.2)
    elif kind == "lure":
        f += 1.0 if rash else -0.6
    elif kind == "front":
        f += 1.0 if a["troops"] >= b["troops"] * 1.3 else -0.5 if a["troops"] < b["troops"] else 0.2
    return f, wise


def quality(world, who, kind, a, b):
    """계책의 됨됨이: 지력 + 형세 - 적장의 꾀. 80 넘으면 좋은 계책, 60 아래면 허술한 계책."""
    f, wise = _fit(world, kind, a, b)
    q = who["attributes"]["지력"] + world.rng.randrange(-15, 16) + f * 15 - max(0, wise - 70) / 2
    return q


def _plan_options(world, a, b):
    """지금 형세에서 떠올릴 만한 계책 (형세에 맞는 것을 앞에)."""
    ranked = sorted(PLANS, key=lambda k: -_fit(world, k, a, b)[0])
    return ranked[:4]


# ------------------------------------------------------------ 군영의 하루 (막부의 모사)

def staff_candidates(world):
    p = _p(world)
    a = _army(world)
    if not a:
        return []
    S = p.setdefault("staff", {"last": {}})
    L = S["last"]
    out = []
    if _foe(world) and world.date - L.get("council", -10 ** 6) >= 20:
        out.append({"id": "cn_council", "label": "군막 회의에 들어 적을 칠 계책을 논한다", "hint": "계책. 지력과 형세. 장수들과 뜻이 부딪칠 수도"})
    if world.date - L.get("letter", -10 ** 6) >= 20:
        out.append({"id": "sf_letter", "label": "격문과 서신을 지어 장수의 이름으로 띄운다", "hint": "하루. 글솜씨(지력·정치)"})
    if world.date - L.get("supply", -10 ** 6) >= 15:
        out.append({"id": "sf_supply", "label": "군량 장부를 맡아 군량길과 곳간을 살핀다", "hint": "이틀. 정치. 군량이 넉넉해진다"})
    out.append({"id": "sf_study", "label": "병서를 펼쳐 놓고 지도 위에서 형세를 헤아린다", "hint": "사흘. 학식이 쌓인다"})
    gens = _generals(world, a)
    if gens and world.date - L.get("talk", -10 ** 6) >= 15:
        g = gens[0]
        out.append({"id": f"sf_mingle:{g['id']}", "label": f"{_nm(world, g['id'])} 같은 무관들과 술자리에서 형세를 논한다",
                    "hint": "무관과 모사는 뜻이 맞기도, 부딪치기도 한다"})
    return out


def resolve_staff(world, aid):
    from engine.simulation import pass_days
    p = _p(world)
    rng = world.rng
    a = _army(world)
    S = p.setdefault("staff", {"last": {}})
    at = p["attributes"]
    chief = _chief(world)
    cn = _nm(world, chief["id"]) if chief else "장수"
    if aid == "cn_council":
        return open_council(world)
    if aid == "sf_letter":
        S["last"]["letter"] = world.date
        world.advance_parts(3)
        good = at["지력"] + at["정치"] / 2 + rng.randrange(-20, 21) >= 100
        M.add_merit(world, p["id"], 2 if good else 0.5, "격문과 서신을 지음")
        if chief and good:
            world.adjust(chief["id"], p["id"], respect=4)
        return {"scene_type": "routine", "facts": [
            "등잔 아래서 먹을 갈았다. 이웃 고을의 호족들에게 보낼 서신과, 적의 죄를 늘어놓는 격문이었다.",
            (f"다 쓴 글을 읽은 {josa(cn, '은/는')} 몇 번이고 고개를 끄덕였다. '이 글이면 저쪽 군사들 마음이 흔들리겠다.'" if good
             else f"{josa(cn, '은/는')} 글을 훑어보고는 몇 대목을 고쳐 오라 했다.")]}
    if aid == "sf_supply":
        S["last"]["supply"] = world.date
        pass_days(world, 2)
        good = rng.random() < 0.35 + at["정치"] / 180
        if good:
            a["food"] = clamp(a.get("food", 60) + rng.randrange(4, 10), 0, 100)
            M.add_merit(world, p["id"], 1.5, "군량을 바로잡음")
        return {"scene_type": "routine", "facts": [
            "이틀 동안 곳간 장부와 실제 섬 수를 맞추고, 군량 수레가 지나는 길목을 지도에 그려 넣었다.",
            "새던 데를 막고 썩어 가던 곡식을 먼저 먹게 했다. 군량이 한결 넉넉해졌다." if good else "몇 군데 어긋난 곳을 찾았으나, 그것만으로 군량이 늘지는 않았다."]}
    if aid == "sf_study":
        pass_days(world, 3)
        p["exp"]["학문"] = p["exp"].get("학문", 0) + 3
        return {"scene_type": "routine", "facts": [world.rng.choice([
            "사흘 동안 『손자』를 펼쳐 놓고, 지도 위에 적과 아군의 진을 놓아 보며 이리저리 옮겨 보았다.",
            "사흘 동안 지난 싸움들을 되짚었다. 어디서 이겼고 어디서 졌는지, 그때 다른 수는 없었는지를 죽간에 적었다.",
            "사흘 동안 척후가 가져온 지형을 맞추어 보았다. 물길 하나, 고개 하나가 싸움을 가른다."])]}
    if aid.startswith("sf_mingle:"):
        S["last"]["talk"] = world.date
        world.advance_parts(3)
        g = world.characters.get(int(aid.split(":")[1]))
        if not g:
            return {"scene_type": "routine", "facts": ["술자리는 싱겁게 끝났다."]}
        gn = _nm(world, g["id"])
        clash = any(t in g["traits"] for t in ("오만", "용맹", "전투광", "충동")) and rng.random() < 0.55
        if clash:
            world.adjust(g["id"], p["id"], affection=-5, respect=-2)
            text = (f"{josa(gn, '은/는')} 술잔을 탁 내려놓았다. '붓대나 굴리는 자들이 싸움을 아는가. 싸움은 칼로 하는 것이다.' "
                    "술자리가 싸늘해졌다.")
        else:
            world.adjust(g["id"], p["id"], affection=6, respect=4, trust=3)
            text = f"{josa(gn, '은/는')} 처음엔 시큰둥하더니, 지형 이야기가 나오자 몸을 앞으로 기울였다. 밤이 깊도록 잔이 오갔다."
        return {"scene_type": "conversation", "facts": [text], "focus_npc": g["id"]}
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


# ------------------------------------------------------------ 군막 회의

def open_council(world):
    p = _p(world)
    a = _army(world)
    b = _foe(world)
    chief = _chief(world)
    p.setdefault("staff", {"last": {}})["last"]["council"] = world.date
    if not (a and b and chief):
        return {"scene_type": "routine", "facts": ["회의는 열리지 않았다. 장수는 다른 일에 바빴다."]}
    world.advance_parts(1)
    gens, advs = _generals(world, a), _advisors(world, a)
    cmd_b = world.characters.get(b.get("commander"))
    cn = _nm(world, chief["id"])
    facts = [f"{josa(cn, '이/가')} 장수들과 모사들을 군막으로 불러 모았다. 등잔불 아래 지도가 펼쳐졌다.",
             f"척후가 아뢴 것: {REGIONS.get(b['location'], {}).get('name', '가까운 고을')}에 {b['name']} {b['troops']:,}명. "
             + (f"적장은 {_nm(world, cmd_b['id'])}." if cmd_b else "") + f" 우리는 {a['troops']:,}명, 군량은 "
             + ("넉넉하다." if a.get("food", 60) >= 60 else "빠듯하다." if a.get("food", 60) >= 30 else "바닥이 보인다.")]
    C = {"army": a["id"], "foe": b["id"], "day": world.date, "said": {}}
    if gens:
        g = gens[0]
        gk = "front" if any(t in g["traits"] for t in ("오만", "용맹", "전투광", "충동")) else world.rng.choice(["front", "night"])
        C["general"] = {"id": g["id"], "kind": gk, "q": quality(world, g, gk, a, b)}
        facts.append(f"무관 {josa(_nm(world, g['id']), '이/가')} 먼저 일어섰다. '{PLANS[gk][0]}! 머뭇거리면 군사들 기세만 꺾입니다.'")
    if advs:
        r = advs[0]
        opts = _plan_options(world, a, b)
        rk = world.rng.choice(opts[:3])
        C["rival"] = {"id": r["id"], "kind": rk, "q": quality(world, r, rk, a, b)}
        facts.append(f"모사 {josa(_nm(world, r['id']), '이/가')} 부채를 접으며 말했다. '{PLANS[rk][1]}이 좋겠습니다.'")
    facts.append(f"{josa(cn, '이/가')} 좌중을 둘러보다 당신에게 눈을 멈추었다. '그대 생각은 어떠한가.'")
    world.flags["council"] = C
    world.phase = PHASE
    return {"scene_type": "conversation", "facts": facts, "focus_npc": chief["id"]}


def phase_candidates(world):
    C = world.flags.get("council") or {}
    a, b = M.army(world, C.get("army")), M.army(world, C.get("foe"))
    if not (a and b):
        return [{"id": "cn_quiet", "label": "입을 다물고 물러난다", "hint": ""}]
    out = []
    for k in _plan_options(world, a, b)[:3]:
        if k in (C.get("rival") or {}).get("kind", "") or k == (C.get("general") or {}).get("kind"):
            continue
        out.append({"id": f"cn_plan:{k}", "label": f"'{PLANS[k][1]}'을 아뢴다", "hint": "제 계책. 지력과 형세"})
    if C.get("general"):
        out.append({"id": "cn_back_general", "label": f"{_nm(world, C['general']['id'])}의 말에 힘을 싣는다", "hint": "무관과 뜻을 맞춘다"})
    if C.get("rival"):
        out.append({"id": "cn_back_rival", "label": f"{_nm(world, C['rival']['id'])}의 계책을 거든다", "hint": "다른 모사와 뜻을 맞춘다"})
        out.append({"id": "cn_refute", "label": f"{_nm(world, C['rival']['id'])}의 계책이 어디가 허술한지 짚는다", "hint": "맞서는 말. 그의 시기를 살 수 있다"})
    out.append({"id": "cn_quiet", "label": "말을 아끼고 장수의 뜻을 기다린다", "hint": "아무 말도 하지 않는다"})
    return out


def _accept(world, chief, who, q, rival_against):
    """장수가 그 말을 들을까: 믿음, 계책의 됨됨이, 장수의 성품, 다른 이의 시기."""
    tr = chief["traits"]
    r = world.rel(chief["id"], who["id"])
    s = 0.45 + r["trust"] / 150 + (q - 70) / 90
    if "우유부단" in tr:
        s -= 0.15
    if "의심병" in tr and r["trust"] < 30:
        s -= 0.12
    if any(t in tr for t in ("인재애", "명철", "인덕")):
        s += 0.12
    if "오만" in tr:
        s -= 0.08
    if rival_against:
        s -= 0.12
    return world.rng.random() < clamp(s, 0.05, 0.92)


def resolve(world, aid):
    p = _p(world)
    rng = world.rng
    C = world.flags.pop("council", None) or {}
    world.phase = "world"
    a, b = M.army(world, C.get("army")), M.army(world, C.get("foe"))
    chief = _chief(world)
    if not (a and b and chief):
        return {"scene_type": "routine", "facts": ["회의는 흐지부지 끝났다."]}
    cn = _nm(world, chief["id"])
    G, R = C.get("general"), C.get("rival")
    gch = world.characters.get(G["id"]) if G else None
    rch = world.characters.get(R["id"]) if R else None
    facts = []
    chosen = None  # (누구의 계책, 종류, 됨됨이)
    if aid.startswith("cn_plan:"):
        kind = aid.split(":")[1]
        q = quality(world, p, kind, a, b)
        good = "빈틈없이" if q >= 80 else "그럴듯하게" if q >= 60 else "어딘가 앞뒤가 맞지 않게"
        facts.append(f"당신은 지도 위에 손가락을 얹고 {PLANS[kind][1]}을 아뢰었다. 말이 {good} 이어졌다.")
        rival_against = bool(rch and any(t in rch["traits"] for t in ("시기", "오만")) and rng.random() < 0.6)
        if rival_against:
            facts.append(f"{josa(_nm(world, rch['id']), '이/가')} 곧바로 말을 받았다. '듣기에는 그럴듯하나 위태로운 계책입니다.' 좌중이 술렁였다.")
            world.adjust(rch["id"], p["id"], affection=-6, resentment=4)
        if gch and kind in ("wait", "ambush", "lure", "split") and any(t in gch["traits"] for t in ("오만", "용맹", "전투광", "충동")):
            facts.append(f"{josa(_nm(world, gch['id']), '은/는')} 대놓고 코웃음을 쳤다. '숨고 기다리고 속이고… 장수가 할 짓이 아니오.'")
        if _accept(world, chief, p, q, rival_against):
            chosen = (p["id"], kind, q)
            facts.append(f"{josa(cn, '이/가')} 한참 지도를 내려다보다 탁자를 쳤다. '그대 말대로 하겠다.'")
            if gch and kind != G["kind"]:
                world.adjust(gch["id"], p["id"], affection=-8)
                facts.append(f"{josa(_nm(world, gch['id']), '이/가')} 굳은 얼굴로 군막을 나섰다. 제 뜻이 꺾인 것을 오래 곱씹을 얼굴이었다.")
            world.adjust(chief["id"], p["id"], trust=3)
        else:
            if "우유부단" in chief["traits"] and rng.random() < 0.5:
                facts.append(f"{josa(cn, '은/는')} 이 말 저 말에 고개를 끄덕이더니, 끝내 정하지 못하고 '며칠 더 두고 보자' 하며 회의를 파했다.")
            else:
                pick = (R if R and (not G or R["q"] + rng.randrange(-10, 11) > G["q"]) else G)
                if pick:
                    chosen = (pick["id"], pick["kind"], pick["q"])
                    facts.append(f"{josa(cn, '은/는')} 고개를 저었다. 결국 {_nm(world, pick['id'])}의 말대로 {PLANS[pick['kind']][0]}로 정해졌다.")
    elif aid == "cn_back_general" and G:
        facts.append(f"당신은 {_nm(world, G['id'])}의 말이 옳다고 거들었다. 무관들 사이에서 낮은 웃음이 흘렀다.")
        if gch:
            world.adjust(gch["id"], p["id"], affection=8, respect=4)
        chosen = (G["id"], G["kind"], G["q"] + (p["attributes"]["지력"] - 60) / 5)
        facts.append(f"{josa(cn, '이/가')} 고개를 끄덕였다. {PLANS[G['kind']][0]}로 정해졌다.")
    elif aid == "cn_back_rival" and R:
        facts.append(f"당신은 {_nm(world, R['id'])}의 계책에 몇 가지를 보태어 거들었다.")
        if rch:
            world.adjust(rch["id"], p["id"], affection=6)
        chosen = (R["id"], R["kind"], R["q"] + (p["attributes"]["지력"] - 60) / 5)
        facts.append(f"{josa(cn, '이/가')} 그 계책을 따르기로 했다.")
    elif aid == "cn_refute" and R:
        sharp = p["attributes"]["지력"] + rng.randrange(-15, 16) >= (rch["attributes"]["지력"] if rch else 70)
        if sharp:
            facts.append(f"당신은 {_nm(world, R['id'])}의 계책에서 군량길이 끊길 대목을 짚었다. 좌중이 조용해졌다. "
                         f"{josa(_nm(world, R['id']), '은/는')} 얼굴이 벌게진 채 말을 잇지 못했다.")
            if rch:
                world.adjust(rch["id"], p["id"], resentment=10, affection=-10)
            world.adjust(chief["id"], p["id"], respect=5)
            if G:
                chosen = (G["id"], G["kind"], G["q"])
                facts.append(f"{josa(cn, '은/는')} 결국 {PLANS[G['kind']][0]}로 정했다.")
        else:
            facts.append(f"짚은 대목을 {josa(_nm(world, R['id']), '이/가')} 조목조목 되받았다. 당신의 말이 오히려 허술해 보였다.")
            world.adjust(chief["id"], p["id"], respect=-3)
            chosen = (R["id"], R["kind"], R["q"])
    else:
        facts.append("당신은 말을 아꼈다. 회의는 무관들의 큰 목소리로 기울었다.")
        if G:
            chosen = (G["id"], G["kind"], G["q"])
    if chosen:
        a["plan"] = {"by": chosen[0], "kind": chosen[1], "q": chosen[2], "foe": b["id"], "day": world.date,
                     "general": G["id"] if G else None, "rival": R["id"] if R else None}
    world.log_event("council", [p["id"], chief["id"]], facts[-1:], visibility="private")
    return {"scene_type": "conversation", "facts": facts, "focus_npc": chief["id"]}


# ------------------------------------------------------------ 싸움에 들어간 계책 (engine/battle.py에서 부른다)

def apply_plan(world, a, b, facts):
    """싸움이 시작될 때: 회의에서 정한 계책이 실제로 들어간다."""
    P = a.get("plan")
    if not P or P.get("foe") != b["id"] or world.date - P.get("day", 0) > 60 or P.get("used"):
        return
    P["used"] = True
    who = world.characters.get(P["by"])
    wn = "당신" if P["by"] == world.player_id else _nm(world, P["by"]) if who else "누군가"
    name = PLANS[P["kind"]][0]
    q = P["q"]
    if q >= 80:
        b["morale"] = clamp(b["morale"] - 25, 0, 100)
        a["morale"] = clamp(a["morale"] + 8, 0, 100)
        P["result"] = "good"
        facts.append(f"싸움은 {wn}의 계책대로 열렸다({name}). 적은 미처 대비하지 못했고, 첫 북소리에 적진 한쪽이 무너졌다.")
    elif q >= 60:
        b["morale"] = clamp(b["morale"] - 8, 0, 100)
        P["result"] = "fair"
        facts.append(f"{wn}의 계책대로 {name}. 적이 조금 흔들렸지만, 크게 무너지지는 않았다.")
    else:
        a["morale"] = clamp(a["morale"] - 15, 0, 100)
        loss = int(a["troops"] * world.rng.uniform(0.05, 0.12))
        a["troops"] = max(1, a["troops"] - loss)
        a["losses"] += loss
        P["result"] = "bad"
        facts.append(f"{wn}의 계책({name})은 허술했다. 적은 그 수를 읽고 있었다. 첫머리에 아군 {loss:,}명이 쓰러졌다.")


def after_battle(world, a, win):
    """싸움이 끝나면 계책을 두고 공과 탓을 가린다."""
    P = a.get("plan")
    if not P or not P.get("used") or P.get("judged"):
        return []
    P["judged"] = True
    p = _p(world)
    chief = _chief(world)
    out = []
    mine = P["by"] == p["id"]
    if win and P.get("result") == "good" and mine:
        M.add_merit(world, p["id"], 6, f"계책({PLANS[P['kind']][0]})으로 싸움을 이김", witnesses=[chief["id"]] if chief else [])
        if chief:
            world.adjust(chief["id"], p["id"], trust=8, respect=8)
        out.append("싸움이 끝나자 장수들이 당신 쪽을 다시 보았다. 오늘 이긴 것은 당신의 계책이었다.")
    elif not win and mine:
        if chief:
            world.adjust(chief["id"], p["id"], trust=-12, respect=-6)
        M.add_merit(world, p["id"], -3, "계책이 빗나가 싸움에 짐")
        out.append("군막에 돌아오자 싸늘한 눈길이 당신에게 쏠렸다. 계책을 낸 사람이 탓을 지는 법이다.")
    elif not win and P.get("rival") == P["by"]:
        # 제 계책이 빗나가자 그 탓을 무관에게 돌리는 모사 (곽도가 장합을 참소한 것처럼)
        r = world.characters.get(P["by"])
        g = world.characters.get(P.get("general")) if P.get("general") else None
        if r and g and g["alive"] and (any(t in r["traits"] for t in ("시기", "간교", "오만")) or world.rng.random() < 0.35):
            rn, gn = _nm(world, r["id"]), _nm(world, g["id"])
            world.adjust(g["id"], chief["id"] if chief else r["id"], resentment=20, trust=-20)
            out.append(f"{josa(rn, '은/는')} 제 계책이 빗나간 것을 {josa(gn, '이/가')} 힘써 싸우지 않은 탓이라 아뢰었다. {josa(gn, '은/는')} 이를 갈았다.")
            b = M.army(world, P["foe"])
            if b and b["alive"] and world.rng.random() < 0.4:
                g["army"] = b["id"]
                g["faction"] = b["faction"]
                b["troops"] += 300
                a["troops"] = max(1, a["troops"] - 300)
                out.append(f"며칠 뒤, {josa(gn, '이/가')} 거느린 군사를 이끌고 {b['name']}에 몸을 던졌다는 소식이 군영을 뒤흔들었다.")
                world.log_event("defect", [g["id"], r["id"]], [f"{{p:{g['id']}|이/가}} {{p:{r['id']}}}의 참소에 몰려 적에게 넘어갔다"],
                                region=a.get("location"))
    a.pop("plan", None)
    return out


def context_line(world):
    rk = M.rank_of(world, world.player_id)
    if rk in M.STAFF:
        return (f"주인공은 막부의 {rk}이다. 군사를 맡지 않는 모사라 창칼을 휘두르지 않는다. 붓과 지도로 싸우고, "
                "무관들 가운데에는 붓대나 굴리는 자라며 업신여기는 이도 있다.")
    return ""
