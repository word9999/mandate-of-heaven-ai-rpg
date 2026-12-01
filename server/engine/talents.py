"""능력치가 여는 길 — 지력·매력·무력·정치·통솔이 뛰어난 사람에게만 보이는 선택지.

능력치는 그동안 '성공할 확률'만 바꾸고, 보이는 선택지는 누구나 같았다.
여기서는 한 능력이 뛰어나면(70 이상) 그 사람만 떠올릴 수 있는 일을 선택지로 내놓는다.
- 고을에서: 세상 형편 헤아리기(지력), 사람 사귀기(매력), 도적 잡기 자청(무력), 관아 장부 풀어 주기(정치), 장정 모아 자경단(통솔)
- 군영에서: 계책 올리기(지력), 군사들과 한솥밥(매력), 용사에게 겨루기 청하기(무력), 군량 장부 바로잡기(정치), 대오 맡기(통솔)
- 대화에서: 말 속 속내 짚기(지력), 넉살로 마음 풀기(매력)
같은 일이 장면마다 되풀이되지 않게 한 번 하면 한동안(보름~두 달) 다시 뜨지 않고, 한 장면에 둘까지만 낸다.
"""

from engine.world import josa

HIGH = 70


def _p(world):
    return world.player


def _a(world, k):
    return _p(world)["attributes"].get(k, 0)


def gifted(world, k, bar=HIGH):
    """그 능력이 뛰어난가: 누가 보아도 높거나(bar 이상), 아직 젊어 낮더라도 제 다른 능력보다 두드러지게 높으면(55 이상, 평균보다 15 넘게).
    (만들 때 정한 능력치는 '타고난 그릇'이라 스무 살 무렵엔 아직 50대다: 지력 95로 만든 사람이 57일 때도 그 사람의 장기는 지력이다)"""
    at = _p(world)["attributes"]
    v = at.get(k, 0)
    if v >= bar:
        return True
    others = [x for kk, x in at.items() if kk != k]
    return v >= 50 and bool(others) and v - sum(others) / len(others) >= 15


def _st(world):
    return world.flags.setdefault("talent", {})


def _ready(world, tid, gap):
    """한 번 하면 gap일 쉬고, 쉬는 날이 아니어도 gap일 가운데 엿새쯤만 떠오른다
    (뛰어난 사람이라도 그 일이 늘 눈앞에 있지는 않다. 매 장면 같은 선택지가 뜨던 것)."""
    if world.date - _st(world).get(tid, -10 ** 6) < gap:
        return False
    off = sum(map(ord, tid)) % gap  # 일마다 떠오르는 때를 어긋나게
    return (world.date + off) % gap < 6


def _mark(world, tid):
    _st(world)[tid] = world.date


def _fame(world, n):
    loc = _p(world).get("location")
    if loc:
        world.flags.setdefault("fame", {}).setdefault(loc, 0)
        world.flags["fame"][loc] += n


def _unfit(world):
    """앓거나 크게 다치거나 굶주린 몸 (상한에 걸려 굶주리는데 '주막을 돌며 사람을 사귄다'가 뜨던 것)."""
    p = _p(world)
    return bool(p.get("illness")) or p["health"] < 45 or p.get("hunger", 0) >= 2


def _pick(world, opts):
    """능력이 높은 순으로 둘까지 (늘 같은 하나만 뜨지 않게, 같은 능력이면 오래 안 한 것부터)."""
    if _unfit(world):
        return []
    opts.sort(key=lambda o: (-_a(world, o[0]), _st(world).get(o[1]["id"], -10 ** 6)))
    return [o[1] for o in opts[:2]]


# ------------------------------------------------------------ 고을

def world_candidates(world):
    p = _p(world)
    if world.phase != "world" or world.talking_to or p.get("army") or world.flags.get("player_traveling"):
        return []
    from engine import calendar
    after_uprising = world.date >= calendar.to_ord(184, 2, 5)
    opts = []
    if gifted(world, "지력") and _ready(world, "tal_foresee", 45):
        opts.append(("지력", {"id": "tal_foresee", "label": "곡식 값과 관아의 움직임, 오가는 소문을 맞추어 보며 세상 형편을 헤아린다",
                             "hint": "반나절. 눈 밝은 사람만 읽어 내는 앞날의 기미"}))
    if gifted(world, "매력") and _ready(world, "tal_mingle", 20):
        opts.append(("매력", {"id": "tal_mingle", "label": "주막과 장터를 돌며 고을 사람들과 어울려 얼굴을 넓힌다",
                             "hint": "반나절. 사람을 끄는 힘이 있어야 한다"}))
    if gifted(world, "무력") and after_uprising and _ready(world, "tal_bandit", 40):
        opts.append(("무력", {"id": "tal_bandit", "label": "관아에 나가 고을을 노리는 도적 떼를 잡는 일을 자청한다",
                             "hint": "사흘. 솜씨가 있어야 살아 돌아온다. 상금과 이름"}))
    if gifted(world, "정치") and _ready(world, "tal_ledger", 30):
        opts.append(("정치", {"id": "tal_ledger", "label": "관아 아전을 찾아가 꼬인 장부와 송사를 대신 풀어 준다",
                             "hint": "하루. 셈과 사리에 밝아야 한다. 사례와 관아의 눈"}))
    if gifted(world, "통솔") and after_uprising and _ready(world, "tal_militia", 60):
        opts.append(("통솔", {"id": "tal_militia", "label": "난리에 대비해 마을 장정들을 모아 자경단을 짠다",
                             "hint": "닷새. 사람을 부릴 줄 알아야 한다. 고을의 신망"}))
    return _pick(world, opts)


# ------------------------------------------------------------ 군영

def military_candidates(world):
    from engine import military as M
    p = _p(world)
    a = M.army_of(world, p["id"])
    if not a or world.phase != "world" or world.talking_to:
        return []
    commander = a["commander"] == p["id"]
    officer = M.rank_of(world, p["id"]) in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군")
    opts = []
    if gifted(world, "지력") and not commander and _ready(world, "tal_plan", 30):
        opts.append(("지력", {"id": "tal_plan", "label": "적진의 지형과 군량길을 헤아려 상관에게 계책을 올린다",
                             "hint": "하루. 식견이 있어야 한다. 받아들여지면 공"}))
    if gifted(world, "매력") and _ready(world, "tal_mess", 20):
        opts.append(("매력", {"id": "tal_mess", "label": "군사들과 한솥밥을 먹으며 고향 이야기를 나눈다",
                             "hint": "하루. 사람을 끄는 힘. 군사들의 마음을 얻는다"}))
    if gifted(world, "무력", 75) and not commander and _ready(world, "tal_spar", 40):
        opts.append(("무력", {"id": "tal_spar", "label": "군영에서 이름난 용사에게 창을 맞대어 보자고 청한다",
                             "hint": "하루. 솜씨를 보일 기회. 질 수도 있다"}))
    if gifted(world, "정치") and not commander and _ready(world, "tal_supply", 45) and M.rank_of(world, p["id"]) not in ("병졸", "오장", "십장"):
        # 병졸이 군량 장부를 펼쳐 볼 수는 없다 (장부는 둔장 위, 막부의 일)
        opts.append(("정치", {"id": "tal_supply", "label": "군량 장부를 살펴 새는 곳을 찾아 상관에게 아뢴다",
                             "hint": "이틀. 셈에 밝아야 한다. 누군가의 미움을 살 수도 있다"}))
    if gifted(world, "통솔") and _ready(world, "tal_order", 30):
        if commander or officer:
            opts.append(("통솔", {"id": "tal_order", "label": "진법을 새로 짜서 맡은 군사를 다시 조련한다",
                                 "hint": "사흘. 사람을 부리는 재주. 군사의 발이 크게 맞아 간다"}))
        else:
            opts.append(("통솔", {"id": "tal_order", "label": "흐트러진 대오를 추슬러 맞추는 일을 맡아 본다",
                                 "hint": "하루. 사람을 부리는 재주. 위의 눈에 띌 수 있다"}))
    return _pick(world, opts)


# ------------------------------------------------------------ 대화

def conversation_candidates(world, npc):
    r = world.rel(world.player_id, npc["id"])
    if npc.get("family", {}).get("of_player") or world.age_of(npc["id"]) < 12:
        return []
    out = []
    key = f"c_read:{npc['id']}"
    if gifted(world, "지력") and r.get("knows_name") and _ready(world, key, 60):
        out.append({"id": "c_read", "label": "말끝에 비친 속내를 짚어 넌지시 묻는다", "hint": "눈치. 상대가 감춘 것을 읽는다"})
    key = f"c_charm:{npc['id']}"
    if gifted(world, "매력") and _ready(world, key, 30):
        out.append({"id": "c_charm", "label": "넉살 좋은 농으로 상대의 굳은 얼굴을 풀어 준다", "hint": "사람을 끄는 힘. 마음이 가까워진다"})
    return out


# ------------------------------------------------------------ 판정

def resolve(world, aid):
    fn = {"tal_foresee": _foresee, "tal_mingle": _mingle, "tal_bandit": _bandit, "tal_ledger": _ledger,
          "tal_militia": _militia, "tal_plan": _plan, "tal_mess": _mess, "tal_spar": _spar, "tal_supply": _supply,
          "tal_order": _order}.get(aid)
    if not fn:
        return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}
    _mark(world, aid)
    return fn(world)


def _roll(world, base, stat):
    """능력이 높을수록 잘 된다 (70이면 반쯤, 95면 열에 아홉 가까이)."""
    return world.rng.random() < max(0.1, min(0.92, base + (_a(world, stat) - 60) / 60))


def _exp(world, k, n):
    p = _p(world)
    p["exp"][k] = p["exp"].get(k, 0) + n


def _foresee(world):
    from engine import history, breaking, calendar
    from data.regions import REGIONS
    world.advance_parts(2)
    _exp(world, "학문", 2)
    loc = _p(world)["location"]
    failed = set(world.history.get("failed", []))
    # 다가오는 역사 사건 (큰일을 먼저, 없으면 넉 달 안의 아무 사건이나)
    soon = [e for e in history.all_events() if not history.fired(world, e["id"]) and e["id"] not in failed
            and 0 <= e["start"] - world.date <= 120 and e.get("origin") in REGIONS]
    soon.sort(key=lambda e: (e["id"] not in breaking.MAJOR, e["start"]))
    rng = world.rng
    facts = [rng.choice([
        "반나절 동안 저잣거리를 돌았다. 쌀과 조의 값, 소금 섬이 들고 나는 수, 관아 앞을 드나드는 파발의 낯빛, 주막에서 오가는 말을 하나하나 맞추어 보았다.",
        "장터 곡식전의 값을 묻고, 나루에서 배가 어느 쪽으로 많이 떠나는지 세고, 관아 아전들이 무슨 일로 바쁜지 엿들었다.",
        "주막 구석에 앉아 길손들의 말씨와 짐 보따리를 살폈다. 어디서 와서 어디로 가는지, 무엇을 지고 가는지가 곧 세상의 움직임이었다."])]
    if soon and _roll(world, 0.6, "지력"):
        e = soon[0]
        prov = REGIONS.get(e["origin"], {}).get("province", "먼 곳")
        months = max(1, (e["start"] - world.date) // 30)
        when = "한두 달 안에" if months <= 2 else "몇 달 안에"
        here = REGIONS.get(loc, {}).get("province") == prov
        big = e["id"] in breaking.MAJOR
        what = "천하가 흔들릴 큰일" if big else "무슨 일"
        facts.append(f"흩어진 조각들이 하나로 이어졌다. {prov} 쪽에서 오는 소식이 하나같이 무겁고, 그쪽으로 가는 곡식과 병장기 값만 유난히 뛴다. "
                     f"{when} {'바로 이 고을이 속한 ' if here else ''}{prov} 쪽에서 {what}이 터질 것만 같았다. 남들은 아직 아무도 그것을 입에 올리지 않았다.")
        world.add_chronicle(f"세상 형편을 헤아려, {prov} 쪽에 일이 닥칠 기미를 읽었다.")
    elif soon:
        facts.append(rng.choice(["조각들은 많았으나 하나로 꿰어지지 않았다. 무언가 다가오고 있다는 느낌만 남았다.",
                                 "소문은 저마다 엇갈렸다. 어느 것이 참인지 가려내기에는 아직 실마리가 모자랐다."]))
    else:
        facts.append(rng.choice(["곡식 값이 오르내리는 결은 보였으나, 아직 천하가 크게 움직일 기미는 읽히지 않았다. 당분간은 지금 같은 날이 이어질 듯했다.",
                                 "세상은 잠시 숨을 고르는 듯했다. 다만 이런 고요가 오래간 적은 없었다."]))
    return {"scene_type": "routine", "facts": facts}


def _mingle(world):
    from engine import actions
    p = _p(world)
    world.advance_parts(2)
    met = actions.talk_targets(world, 6)
    facts = [world.rng.choice([
        "반나절 동안 주막과 장터를 돌며 이 사람 저 사람과 술잔을 나누고 농을 주고받았다. 처음 본 사람도 금세 말을 텄다.",
        "장터 어귀 평상에 끼어 앉아 장꾼들의 넋두리를 들어 주고, 아이들에게 엿 한 가락씩 돌렸다. 해가 기울기 전에 그 평상은 당신 자리가 되어 있었다.",
        "우물가와 대장간, 주막을 차례로 돌며 안부를 묻고 다녔다. 묻는 말에 진심이 실려 있으니, 사람들은 묻지 않은 이야기까지 털어놓았다."])]
    names = []
    for c in met[:3]:
        world.adjust(c["id"], p["id"], affection=world.rng.randrange(4, 9), trust=2)
        r = world.rel(p["id"], c["id"])
        r["met"] = True
        if not r.get("knows_name"):
            r["knows_name"] = True
            names.append(f"{world.who(c['id']) or c.get('occupation') or '고을 사람'} {c['name']}")
    if names:
        facts.append("그날 처음으로 통성명을 하고 말을 튼 사람이 있었다. " + ", ".join(names) + ". 이제 그 이름을 안다.")
    _fame(world, 2)
    if not names:
        facts.append("아는 얼굴들과 정이 한결 두터워졌다. 길에서 먼저 아는 체하는 사람이 늘었다.")
    return {"scene_type": "routine", "facts": facts}


def _bandit(world):
    from engine import growth
    from engine.simulation import pass_days
    p = _p(world)
    pass_days(world, 3)
    growth.mark_martial(world)
    _exp(world, "무예", 3)
    from engine import standing
    r = standing.role(world)
    facts = [standing.bandit_lead(world) or "관아에 나가 도적을 잡겠다고 자청했다. 현위는 반신반의하며 포졸 몇을 붙여 주었다. 사흘 동안 산길과 나루를 뒤졌다."]
    if _roll(world, 0.5, "무력"):
        pay = world.rng.randrange(150, 400)
        p["wealth"] += pay
        _fame(world, 6)
        reward = (f"태수부에 공이 올라가고, 도적의 재물에서 {pay}전이 포상으로 나왔다." if r == "police" else
                  f"현위가 상금 {pay}전을 내주며 당신의 이름을 장부에 적었다.")
        facts.append(f"사흘째 밤, 산자락 움막에 숨은 도적 떼를 덮쳤다. 앞장선 우두머리를 단번에 거꾸러뜨리자 나머지는 무기를 던지고 엎드렸다. " + reward)
        if r == "soldier":
            from engine import duty
            D = duty.ensure(world)
            world.adjust(D["chief"], p["id"], respect=6, trust=4)
        world.add_chronicle("관아를 도와 고을의 도적 떼를 잡았다.")
    else:
        p["health"] = max(1, p["health"] - world.rng.randrange(10, 25))
        p["injuries"].append("도적의 칼에 베인 어깨")
        facts.append("도적 떼의 자취는 찾았으나, 덮치던 밤에 숨어 있던 졸개의 칼에 어깨를 베였다. 우두머리는 달아났다. "
                     + ("포졸들 앞에서 체면이 말이 아니었다." if r == "police" else "현위는 혀를 차며 약값이나 하라고 몇 푼을 쥐여 주었다."))
        p["wealth"] += 30
    return {"scene_type": "routine", "facts": facts}


def _ledger(world):
    p = _p(world)
    world.advance_parts(3)
    _exp(world, "학문", 1)
    facts = ["관아 뒷방에서 아전과 마주 앉아, 셈이 맞지 않는 세금 장부와 해를 넘긴 땅 송사 문서를 하나하나 짚어 나갔다."]
    if _roll(world, 0.55, "정치"):
        pay = world.rng.randrange(60, 160)
        p["wealth"] += pay
        _fame(world, 3)
        world.flags["clerk_favor"] = world.date
        facts.append(f"해 질 녘에는 꼬였던 셈이 맞아떨어지고 송사의 앞뒤도 가려졌다. 아전이 사례로 {pay}전을 내밀며, 관아에 일손이 모자라면 먼저 부르겠노라 했다.")
    else:
        facts.append("장부는 생각보다 깊이 꼬여 있었다. 누군가 일부러 흐려 놓은 자리도 보였다. 아전은 고맙다면서도 더는 손대지 말라는 눈치였다.")
    return {"scene_type": "routine", "facts": facts}


def _militia(world):
    from engine.simulation import pass_days
    from engine import actions
    p = _p(world)
    from engine import standing
    r = standing.role(world)
    ok, lead = standing.militia_permit(world)
    if not ok:
        world.advance_parts(2)
        return {"scene_type": "routine", "facts": [lead]}
    pass_days(world, 5)
    young = [c for c in actions.talk_targets(world, 8) if c["gender"] == "male" and 16 <= world.age_of(c["id"]) <= 40]
    body = {"soldier": "닷새 동안 마을을 돌며 장정들을 불러 모아 창 잡는 법과 대오를 가르쳤다. 낫과 몽둥이를 든 사내들을 조로 나누어 밤마다 돌아가며 마을 어귀를 지키게 하고, 징이 울리면 모일 곳을 정했다.",
            "gentry": "닷새 동안 집안 소작인과 식객, 마을 장정들을 불러 모았다. 곳간의 창과 활을 내주고 조를 나누어 밤마다 장원과 마을 어귀를 지키게 하고, 징이 울리면 모일 곳을 정했다.",
            "head": "마을마다 장정을 뽑아 올리라는 영을 내렸다. 닷새 동안 현위와 함께 마을을 돌며 조련을 살피고, 징이 울리면 모일 곳을 정하게 했다.",
            "police": "포졸들을 마을마다 풀어 장정을 뽑아 모았다. 닷새 동안 창 잡는 법과 대오를 가르치고, 징이 울리면 모일 곳을 정했다."}.get(
        r, "닷새 동안 마을을 돌며 장정들을 불러 모았다. 낫과 몽둥이를 든 사내들을 조로 나누어 밤마다 돌아가며 마을 어귀를 지키게 하고, 징이 울리면 모일 곳을 정했다.")
    facts = ([lead] if lead else []) + [body]
    if _roll(world, 0.55, "통솔"):
        for c in young[:3]:
            world.adjust(c["id"], p["id"], respect=8, trust=4)
        _fame(world, 5)
        world.flags["militia"] = {"loc": p["location"], "date": world.date}
        facts.append("서툴던 장정들이 닷새 만에 제법 줄을 맞추었다. 마을 어른들이 당신을 두고 '저 사람 말이면 다들 듣는다'며 고개를 끄덕였다.")
        world.add_chronicle({"soldier": "현위의 허락을 받아 마을 장정들을 조련했다.", "head": "영을 내려 고을 장정들을 뽑아 조련했다.",
                             "police": "포졸들을 풀어 고을 장정들을 뽑아 조련했다.", "common": "마을 어른들의 허락을 받아 장정들을 모아 조련했다."}.get(
            r, "난리에 대비해 마을 장정들을 모아 자경단을 짰다."))
    else:
        facts.append("모인 사내는 많았으나 저마다 제 밭일이 바빠 사흘을 못 넘기고 흩어졌다. 사람을 부리는 일이 마음 같지 않았다.")
    return {"scene_type": "routine", "facts": facts}


def _sup(world):
    from engine import military as M
    return M.superior(world, _p(world)["id"])


def _plan(world):
    from engine import military as M
    p = _p(world)
    world.advance_parts(3)
    sup = _sup(world)
    if not sup:
        return {"scene_type": "routine", "facts": ["계책을 적어 두었으나 올릴 상관이 없었다."]}
    sn = world.display_name(sup["id"])
    facts = [f"밤새 적진 쪽 지형과 물길, 적의 군량이 들어오는 길을 따져 보고, 날이 밝자 {sn}에게 찾아가 계책을 아뢰었다."]
    if _roll(world, 0.45, "지력") and sup["attributes"]["지력"] + world.rng.randrange(-10, 11) >= 45:
        M.add_merit(world, p["id"], 2, "계책을 올려 받아들여짐", witnesses=[sup["id"]])
        world.adjust(sup["id"], p["id"], respect=8, trust=4)
        facts.append(f"{josa(sn, '은/는')} 말없이 듣더니 지도를 끌어당겨 한참을 들여다보았다. '그럴듯하다. 위에 올려 보겠다.' 당신의 이름이 계책과 함께 적혔다.")
    else:
        world.adjust(sup["id"], p["id"], respect=-2)
        facts.append(f"{josa(sn, '은/는')} 듣는 둥 마는 둥 하다가 손을 저었다. '그런 것은 위에서 정한다.' 계책은 받아들여지지 않았다.")
    return {"scene_type": "conversation", "facts": facts, "focus_npc": sup["id"]}


def _mess(world):
    from engine import military as M
    p = _p(world)
    world.advance_parts(3)
    a = M.army_of(world, p["id"])
    mates = [world.characters[c] for c in (p.get("comrades") or []) if c in world.characters and world.characters[c]["alive"]]
    for c in mates[:4]:
        world.adjust(c["id"], p["id"], affection=world.rng.randrange(4, 9), trust=3)
    if a and _roll(world, 0.6, "매력"):
        a["morale"] = min(100, a.get("morale", 60) + 3)
    facts = ["저녁 솥에 둘러앉아 군사들과 같은 조밥을 떠먹었다. 누구 고향은 어디고 식구는 몇이냐를 묻고, 우스갯소리 몇 마디에 다들 껄껄 웃었다.",
             "군막으로 돌아가는 길에, 처음 보는 병졸 하나가 당신에게 먼저 고개를 숙였다."]
    return {"scene_type": "routine", "facts": facts}


def _spar(world):
    from engine import military as M, growth
    p = _p(world)
    world.advance_parts(3)
    a = M.army_of(world, p["id"])
    pool = [world.characters[int(k)] for k in (a or {}).get("officers", {}) if int(k) in world.characters
            and int(k) != p["id"] and world.characters[int(k)]["alive"]]
    if a and a.get("commander") and a["commander"] != p["id"]:
        pool.append(world.characters[a["commander"]])
    foe = max(pool, key=lambda c: c["attributes"]["무력"]) if pool else None
    if not foe:
        return {"scene_type": "routine", "facts": ["겨루어 볼 만한 용사가 군영에 없었다. 홀로 창을 휘둘렀다."]}
    fn = world.display_name(foe["id"])
    growth.mark_martial(world)
    mine = p["attributes"]["무력"] + world.rng.randrange(-12, 13)
    theirs = foe["attributes"]["무력"] + world.rng.randrange(-12, 13)
    facts = [f"군영 마당에서 {fn}에게 창을 맞대어 보자고 청했다. 날을 헝겊으로 감싼 창대를 들고 마주 서자 군사들이 빙 둘러섰다."]
    growth.combat(world, foe_mu=foe["attributes"]["무력"], won=mine >= theirs, weight=0.3)
    if mine >= theirs:
        M.add_merit(world, p["id"], 1, "군영의 겨루기에서 이름난 용사를 꺾음", witnesses=[foe["id"]])
        world.adjust(foe["id"], p["id"], respect=10)
        facts.append(f"여남은 합 끝에 {fn}의 창대가 흙바닥에 떨어졌다. 둘러선 군사들 사이에서 함성이 터졌다. {josa(fn, '은/는')} 손목을 털며 껄껄 웃었다.")
    else:
        world.adjust(foe["id"], p["id"], respect=3)
        facts.append(f"{fn}의 창대가 번개처럼 들어와 당신의 가슴팍을 쳤다. 숨이 턱 막혔다. 그래도 끝까지 물러서지 않은 것을 보고 {josa(fn, '은/는')} 고개를 끄덕였다.")
    return {"scene_type": "spar", "facts": facts, "focus_npc": foe["id"]}


def _supply(world):
    from engine import military as M
    p = _p(world)
    world.advance_parts(4)
    sup = _sup(world)
    if not sup:
        return {"scene_type": "routine", "facts": ["장부를 살폈으나 아뢸 상관이 없었다."]}
    sn = world.display_name(sup["id"])
    facts = ["이틀 동안 군량 곳간을 드나들며 들어온 섬과 나간 섬을 장부와 맞추어 보았다."]
    if _roll(world, 0.5, "정치"):
        M.add_merit(world, p["id"], 2, "군량이 새는 곳을 찾아 바로잡음", witnesses=[sup["id"]])
        world.adjust(sup["id"], p["id"], trust=8, respect=4)
        facts.append(f"장부와 곳간이 열 섬 넘게 어긋나 있었다. 이를 {sn}에게 아뢰자, 곳간을 맡던 군관이 불려 가 곤장을 맞았다. "
                     "군량은 바로잡혔으나, 그 군관 패거리가 당신을 보는 눈이 달라졌다.")
    else:
        facts.append(f"어긋난 데가 있는 듯했으나 끝내 짚어 내지 못했다. {josa(sn, '은/는')} '셈이 맞으면 되었다'며 더 묻지 않았다.")
    return {"scene_type": "routine", "facts": facts}


def _order(world):
    from engine import military as M
    from engine.simulation import pass_days
    p = _p(world)
    a = M.army_of(world, p["id"])
    commander = a and a["commander"] == p["id"]
    officer = M.rank_of(world, p["id"]) in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군")
    if commander or officer:
        pass_days(world, 3)
        gain = 4 + (_a(world, "통솔") - HIGH) // 8
        if a:
            a["training"] = min(100, a["training"] + gain)
        return {"scene_type": "routine", "facts": [
            "사흘 동안 진법을 새로 짰다. 북 한 번에 방패가 앞으로, 두 번에 창이 사이로 나서게 하고, 깃발이 기울면 대오 전체가 꺾어 돌게 했다.",
            "처음에는 엉키던 군사들이 사흘째에는 북소리 하나에 한 몸처럼 움직였다. 지켜보던 늙은 군관이 혀를 내둘렀다."]}
    world.advance_parts(3)
    facts = ["조련 마당에서 흐트러진 대오를 보다 못해 나섰다. 앞뒤 간격을 다시 잡고, 굼뜬 자는 줄 가운데로, 날랜 자는 끝으로 돌렸다."]
    if _roll(world, 0.5, "통솔"):
        M.add_merit(world, p["id"], 1, "흐트러진 대오를 추슬러 맞춤")
        facts.append("대오가 금세 반듯해졌다. 지나가던 군관이 걸음을 멈추고 당신의 얼굴을 한 번 눈여겨보고 갔다.")
    else:
        facts.append("병졸 주제에 나선다며 고참들이 눈을 흘겼다. 대오는 조금 나아졌지만 뒷말이 남았다.")
    return {"scene_type": "routine", "facts": facts}


# ------------------------------------------------------------ 대화 판정 (actions.resolve_conversation에서 부른다)

def converse(world, aid, npc):
    from engine import actions
    p = _p(world)
    nid = npc["id"]
    name = world.display_name(nid)
    r_np = world.rel(nid, p["id"])
    if aid == "c_read":
        _mark(world, f"c_read:{nid}")
        if not _roll(world, 0.55, "지력"):
            return [f"말끝을 짚어 물었으나 {josa(name, '은/는')} 웃음으로 얼버무렸다. 속내는 끝내 비치지 않았다."]
        out = [f"{name}의 말끝이 자꾸 한곳에서 흐려지는 것을 놓치지 않고, 그 대목을 넌지시 짚어 물었다."]
        world.adjust(nid, p["id"], respect=6, trust=3)
        if npc.get("goals"):
            out.append(f"{josa(name, '은/는')} 놀란 듯 당신을 보더니, 숨겨 두었던 뜻을 털어놓았다: {npc['goals'][0]}")
        else:
            out += actions._worry(world, npc, r_np) or [f"{josa(name, '은/는')} 한숨을 쉬며 요즘 마음을 짓누르는 일을 털어놓았다."]
        out.append(f"'사람 속을 꿰뚫는구려.' {josa(name, '이/가')} 혀를 찼다.")
        return out
    if aid == "c_charm":
        _mark(world, f"c_charm:{nid}")
        if _roll(world, 0.6, "매력") or r_np["affection"] >= 30:
            world.adjust(nid, p["id"], affection=world.rng.randrange(7, 13), resentment=-5)
            return [f"넉살 좋은 농을 한마디 던지자 {name}의 굳었던 얼굴이 풀어지며 웃음이 터졌다. 한번 웃고 나니 말이 술술 이어졌다."]
        world.adjust(nid, p["id"], affection=1)
        return [f"농을 던졌으나 {josa(name, '은/는')} 입꼬리만 조금 움직였을 뿐이었다. 오늘은 웃을 기분이 아닌 듯했다."]
    return []
