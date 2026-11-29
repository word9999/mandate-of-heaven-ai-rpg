"""문관의 길 — 관아에 몸을 둔 사람의 나날과 오르내림.

후한의 문관은 대개 이렇게 올랐다 (『후한서』 백관지, 열전의 벼슬길):
  군의 속리: 군리(서좌) → 주부·독우 → 공조  ─ 태수가 그 고을 사람을 뽑아 쓴다(벽소)
  찰거: 공조쯤에서 효렴(孝廉)으로 천거 → 낭중(낙양의 낭관으로 몇 해) → 현장 → 현령 → 군승 → (드물게) 태수
  난세(190년 이후 조정이 무너진 뒤): 주목·군웅의 막부에서 종사 → 치중종사 → 별가종사
한 번에 한 칸씩만 오른다. 공(일의 실적)과 세월, 윗사람의 눈, 이름(명망)이 함께 있어야 한다.

관아의 일 (선택지)
- 문서와 장부, 송사(판가름), 속현 돌기(독우), 세금 독려, 장관에게 건의, 흉년의 진휼
- 송사에는 뇌물이 끼어든다. 받을지 말지는 주인공이 고른다
"""

from data.regions import REGIONS
from engine.world import josa

COURT = ("gunri", "jubu", "dogu", "gongjo", "nangjung", "hyeonjang", "hyeonryeong", "gunseung", "taesu")
CHAOS = ("gunri", "jubu", "gongjo", "jongsa", "chijung", "byeolga")
CIVIL = set(COURT) | set(CHAOS)
# 다음 자리: (자리, 쌓아야 할 공, 그 자리에서 보내야 할 날)
NEXT = {"gunri": ("jubu", 8, 120), "jubu": ("gongjo", 18, 240), "dogu": ("gongjo", 18, 240),
        "gongjo": ("nangjung", 30, 360),          # 효렴
        "nangjung": ("hyeonjang", 36, 360), "hyeonjang": ("hyeonryeong", 50, 540), "hyeonryeong": ("gunseung", 70, 720),
        "gunseung": ("taesu", 100, 900)}
NEXT_CHAOS = {"gunri": ("jubu", 8, 120), "jubu": ("gongjo", 18, 240), "gongjo": ("jongsa", 28, 300),
              "jongsa": ("chijung", 40, 420), "chijung": ("byeolga", 55, 540)}


def _p(world):
    return world.player


def office(world):
    o = _p(world).get("office") or {}
    return o if o.get("pos") in CIVIL else None


def chaos(world):
    """조정이 벼슬을 내리던 길이 끊겼나 (동탁이 천자를 장안으로 끌고 간 뒤)."""
    from engine.history import fired
    return fired(world, "changan_move") or world.date >= __import__("engine.calendar", fromlist=["x"]).to_ord(191, 1, 1)


def _st(world):
    return _p(world).setdefault("civil", {"merit": 0.0, "since": world.date, "last": {}})


def _boss(world):
    """윗사람: 그 고을의 장관 (태수·국상), 주의 일이면 주목·자사."""
    o = office(world) or {}
    where = o.get("where")
    for c in world.characters.values():
        oo = c.get("office") or {}
        if c["alive"] and c["id"] != world.player_id and oo.get("where") == where and oo.get("pos") in ("taesu", "guksang", "hanamyun", "sambo", "jumok", "jasa"):
            return c
    return None


def _here(world):
    o = office(world)
    if not o:
        return False
    w = o.get("where")
    return w not in REGIONS or _p(world).get("location") == w


def _ready(world, k, gap):
    return world.date - _st(world)["last"].get(k, -10 ** 6) >= gap


def _gain(world, n, why):
    s = _st(world)
    s["merit"] += n
    s.setdefault("log", []).append({"date": world.date, "n": n, "why": why})


# ------------------------------------------------------------ 선택지

def candidates(world):
    p = _p(world)
    o = office(world)
    if not o or p.get("army") or world.phase != "world" or world.talking_to or not _here(world):
        return []
    pos = o["pos"]
    out = []
    if _ready(world, "docs", 3):
        out.append({"id": "cv_docs", "label": {"gunri": "관아에 나가 문서를 베끼고 장부를 맞춘다", "nangjung": "궁궐에 들어 숙직을 서며 상서대의 문서를 익힌다"}.get(
            pos, "관아에 나가 문서와 장부를 맡아 본다"), "hint": "하루. 관아의 일"})
    if pos not in ("gunri", "nangjung") and _ready(world, "trial", 12):
        out.append({"id": "cv_trial", "label": "송사를 판가름하는 자리에 나가 시비를 가린다" if pos in ("hyeonjang", "hyeonryeong", "taesu")
                    else "송사를 판가름하는 자리에 배석해 의견을 낸다", "hint": "송사. 지력과 사리. 뇌물이 끼어들기도 한다"})
    if pos in ("dogu", "gongjo", "jubu", "chijung", "byeolga") and _ready(world, "tour", 30):
        out.append({"id": "cv_tour", "label": "속현을 돌며 현의 관리들이 일을 제대로 하는지 살핀다", "hint": "닷새. 비리를 찾아낼 수도, 미움을 살 수도"})
    if pos in ("hyeonjang", "hyeonryeong", "gunseung", "taesu") and _ready(world, "tax", 30):
        out.append({"id": "cv_tax", "label": "고을을 돌며 세금과 부역을 독려한다", "hint": "닷새. 관아의 실적. 백성의 원망"})
    if pos != "gunri" and _ready(world, "advise", 20):
        who = "태수" if pos not in ("hyeonjang", "hyeonryeong") else "군의 태수"
        out.append({"id": "cv_advise", "label": f"{who}에게 고을의 일을 글로 적어 건의한다", "hint": "지력. 받아들여질 수도, 미움을 살 수도"})
    famine = _famine(world)
    if famine and pos != "gunri" and _ready(world, "relief", 60):
        out.append({"id": "cv_relief", "label": "굶주린 백성을 위해 관아 곳간을 열자고 청한다", "hint": "도리. 윗사람의 뜻을 거스를 수도"})
    return out


def _famine(world):
    loc = _p(world).get("location")
    from data.regions import REGIONS as R
    prov = R.get(loc, {}).get("province")
    year = str(__import__("engine.calendar", fromlist=["x"]).from_ord(world.date)[0])
    kind = world.economy.get("year", {}).get(year, {}).get(prov, ["평년"])[0] if prov else "평년"
    return kind in ("가뭄", "메뚜기 떼", "큰물", "흉년")


# ------------------------------------------------------------ 판정

CASES = [
    ("땅", "이웃한 두 집이 밭 경계를 두고 다툰다. 한쪽은 오래된 땅문서를, 다른 쪽은 마을 늙은이들의 말을 내세운다."),
    ("빚", "곡식을 꾸어 간 농부가 갚지 못하자, 꾸어 준 쪽이 그 딸을 대신 데려가겠다고 관아에 고했다."),
    ("소", "소를 잃은 농부가 이웃을 도둑으로 고했다. 이웃 집 외양간에 비슷한 소가 매여 있다."),
    ("호족", "고을 호족의 가노(家奴)가 장터에서 사람을 때려 죽게 했다. 호족은 그 일을 덮으려 한다."),
    ("상속", "죽은 아버지의 재산을 두고 형제가 다툰다. 맏이는 장자의 몫을, 아우는 아버지의 유언을 내세운다."),
]


def resolve(world, aid):
    p = _p(world)
    rng = world.rng
    st = _st(world)
    at = p["attributes"]
    boss = _boss(world)
    bn = world.display_name(boss["id"]) if boss else "장관"
    facts = []
    if aid == "cv_docs":
        st["last"]["docs"] = world.date
        world.advance_parts(3)
        ok = rng.random() < 0.45 + at["정치"] / 200
        # 문서 일만으로는 한 달에 공이 셋을 넘지 않는다 (장부만 베껴서 태수가 되지는 않는다)
        mon = world.date // 30
        if st.get("docs_mon") != mon:
            st["docs_mon"], st["docs_n"] = mon, 0.0
        g = min(1.0 if ok else 0.4, max(0.0, 3.0 - st["docs_n"]))
        st["docs_n"] += g
        _gain(world, g, "문서와 장부")
        p["exp"]["학문"] = p["exp"].get("학문", 0) + 1
        facts.append(rng.choice([
            "하루 종일 관아 뒷방에서 죽간을 펼쳤다. 호구 장부의 머릿수와 세곡 장부의 섬 수가 맞지 않는 곳을 찾아 붉은 먹으로 표해 두었다.",
            "아침부터 올라온 공문을 베끼고 봉하여 역참으로 보냈다. 손목이 뻐근해질 무렵에야 붓을 놓았다.",
            "창고 관리가 올린 장부를 곳간의 실제 섬 수와 맞추어 보았다. 몇 섬이 비었는지는 아직 아무도 묻지 않았다."]))
        if ok:
            facts.append("일이 깔끔하다는 말이 윗자리까지 들어간 모양이었다.")
        return {"scene_type": "routine", "facts": facts}
    if aid == "cv_trial":
        st["last"]["trial"] = world.date
        kind, text = rng.choice(CASES)
        world.flags["civil_case"] = {"kind": kind, "text": text, "rich": kind in ("호족", "땅", "빚")}
        world.phase = "civil"
        facts.append(f"관아 마당에 송사가 올라왔다. {text}")
        if kind in ("호족", "땅", "빚"):
            facts.append("판가름 전날 밤, 힘 있는 쪽의 사람이 비단 보따리를 들고 찾아왔다. '나리께서 잘 헤아려 주시리라 믿습니다.'")
        return {"scene_type": "danger", "facts": facts}
    if aid in ("cv_judge_law", "cv_judge_bribe", "cv_judge_settle"):
        return _judge(world, aid)
    if aid == "cv_tour":
        st["last"]["tour"] = world.date
        from engine.simulation import pass_days
        pass_days(world, 5)
        found = rng.random() < 0.3 + at["지력"] / 250
        facts.append("닷새 동안 속현 세 곳을 돌았다. 현의 곳간을 열어 보이게 하고, 옥에 갇힌 자들의 죄목을 물었다.")
        if found:
            _gain(world, 3, "속현의 비리를 밝힘")
            facts.append("한 현의 현승이 세곡을 빼돌린 자취가 장부에 남아 있었다. 그 자리에서 적어 태수에게 올렸다. 현승은 파직되었고, 그 집안은 당신을 원수로 여기게 되었다.")
        else:
            _gain(world, 1, "속현을 돎")
            facts.append("드러난 비리는 없었다. 다만 가는 곳마다 현리들이 잔칫상을 차려 놓고 눈치를 살폈다.")
        return {"scene_type": "time_skip", "facts": facts}
    if aid == "cv_tax":
        st["last"]["tax"] = world.date
        from engine.simulation import pass_days
        pass_days(world, 5)
        hard = rng.random() < 0.5
        _gain(world, 3 if hard else 1.5, "세금과 부역")
        loc = p.get("location")
        if hard:
            world.flags.setdefault("infamy", {}).setdefault(loc, 0)
            world.flags["infamy"][loc] += 1
            facts.append("닷새 동안 마을마다 이정(里正)을 불러 세곡을 재촉했다. 기한을 넘긴 집에는 아전을 보내 독을 실어 내게 했다. "
                         "실적은 올랐지만, 지나가는 수레 뒤로 침 뱉는 소리가 들렸다.")
        else:
            facts.append("닷새 동안 마을을 돌며 기한을 조금씩 늦춰 주고, 형편이 나은 집부터 거두었다. 거둔 양은 넉넉지 않았지만 큰 원성은 없었다.")
        return {"scene_type": "time_skip", "facts": facts}
    if aid == "cv_advise":
        st["last"]["advise"] = world.date
        world.advance_parts(3)
        topic = rng.choice(["무너진 제방을 고치자는 것", "도적 떼를 막을 망루를 세우자는 것", "떠도는 유민을 묵은 땅에 붙여 살게 하자는 것",
                            "세곡을 거두는 날을 가을걷이 뒤로 미루자는 것"])
        quality = at["지력"] + at["정치"] / 2 + rng.randrange(-20, 21)
        open_ = boss and not any(t in boss["traits"] for t in ("오만", "시기", "탐욕"))
        facts.append(f"밤새 글을 다듬어 {bn}에게 올렸다. {topic}이었다.")
        if quality >= 95 and (open_ or rng.random() < 0.3):
            _gain(world, 4, "건의가 받아들여짐")
            if boss:
                world.adjust(boss["id"], p["id"], respect=6, trust=4)
            facts.append(f"며칠 뒤 {josa(bn, '이/가')} 당신을 불러 글의 몇 대목을 짚으며 그대로 하라 일렀다.")
        elif quality >= 75:
            _gain(world, 1, "건의")
            facts.append(f"{josa(bn, '은/는')} 글을 받아 두기만 했다. 좋다고도, 안 된다고도 하지 않았다.")
        else:
            if boss:
                world.adjust(boss["id"], p["id"], respect=-3)
            facts.append(f"{josa(bn, '은/는')} 글을 훑어보다 내려놓았다. '고을 일을 그리 쉽게 보는가.'")
        return {"scene_type": "routine", "facts": facts, "focus_npc": boss["id"] if boss else None}
    if aid == "cv_relief":
        st["last"]["relief"] = world.date
        world.advance_parts(2)
        greedy = boss and any(t in boss["traits"] for t in ("탐욕", "오만"))
        facts.append(f"굶어 죽은 사람이 길가에 누운 지 여러 날이었다. {bn}에게 나아가 곳간을 열자고 청했다.")
        if not greedy and (not boss or world.rel(boss["id"], p["id"])["trust"] + rng.randrange(0, 40) >= 20):
            _gain(world, 5, "진휼")
            loc = p.get("location")
            world.flags.setdefault("fame", {}).setdefault(loc, 0)
            world.flags["fame"][loc] += 4
            facts.append("곳간이 열렸다. 관아 마당에 죽솥이 걸리고, 줄 선 백성들이 당신을 향해 연신 머리를 조아렸다.")
        else:
            if boss:
                world.adjust(boss["id"], p["id"], affection=-6, trust=-4)
            facts.append(f"{josa(bn, '은/는')} 얼굴을 굳혔다. '곳간의 곡식은 나라의 것이다. 네가 생색낼 것이 아니다.'")
        return {"scene_type": "routine", "facts": facts, "focus_npc": boss["id"] if boss else None}
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


def case_candidates(world):
    C = world.flags.get("civil_case") or {}
    out = [{"id": "cv_judge_law", "label": "법과 증거대로 시비를 가린다", "hint": "사리. 힘 있는 쪽의 미움"},
           {"id": "cv_judge_settle", "label": "양쪽을 불러 앉혀 서로 한 발씩 물러서게 한다", "hint": "말솜씨"}]
    if C.get("rich"):
        out.append({"id": "cv_judge_bribe", "label": "비단 보따리를 받고 힘 있는 쪽의 손을 들어 준다", "hint": "뇌물. 들키면 끝이다"})
    return out


def _judge(world, aid):
    p = _p(world)
    rng = world.rng
    at = p["attributes"]
    C = world.flags.pop("civil_case", None) or {}
    world.phase = "world"
    facts = []
    if aid == "cv_judge_law":
        sharp = rng.random() < 0.35 + at["지력"] / 180
        if sharp:
            _gain(world, 4, "송사를 바르게 가림")
            facts.append("증인을 하나씩 따로 불러 말을 맞추어 보았다. 어긋나는 대목에서 거짓이 드러났다. 판가름이 내려지자 마당에 모인 사람들이 웅성거렸다.")
        else:
            _gain(world, 1.5, "송사")
            facts.append("법대로 가렸으나, 증거가 모자라 한쪽의 억울함을 다 풀지는 못했다. 진 쪽이 관아 문을 나서며 땅을 쳤다.")
        if C.get("rich"):
            facts.append("비단 보따리는 돌려보냈다. 그 집안 사람이 돌아가며 남긴 눈빛이 오래 등에 남았다.")
    elif aid == "cv_judge_settle":
        ok = rng.random() < 0.3 + at["매력"] / 200 + at["정치"] / 300
        _gain(world, 3 if ok else 0.5, "송사를 화해시킴")
        facts.append("양쪽을 마주 앉히고 한나절을 달랬다. " + ("끝내 두 사람이 서로 손을 잡았다. 마을 늙은이들이 고개를 끄덕였다." if ok
                                                         else "끝내 화해는 되지 않았다. 일은 윗자리로 미루어졌다."))
    else:
        gain = rng.choice([3000, 5000, 8000])
        p["wealth"] += gain
        p["bribed"] = p.get("bribed", 0) + 1
        facts.append(f"비단 보따리 속에는 {gain:,}전어치 돈과 패물이 들어 있었다. 판가름은 힘 있는 쪽으로 기울었고, 진 쪽은 관아 마당에 엎드려 울었다.")
        if rng.random() < 0.15 * p["bribed"]:
            from engine import offices as OF
            OF.dismiss(world, p["id"], "뇌물을 받고 송사를 기울인 일이 드러남")
            facts.append("그러나 소문은 독우의 귀에 들어갔다. 며칠 뒤 인끈을 내놓으라는 명이 내려왔다. 관직을 잃었다.")
            world.add_chronicle("뇌물을 받고 송사를 기울였다가 드러나 관직을 잃었다.")
    return {"scene_type": "routine", "facts": facts}


# ------------------------------------------------------------ 오름 (한 달에 한 번 셈)

def daily(world, day):
    p = _p(world)
    o = office(world)
    if not o or world.phase != "world" or world.visit:
        return
    st = _st(world)
    if day - st.get("checked", -10 ** 6) < 30:
        return
    st["checked"] = day
    since = (o.get("since") or st.get("since") or day)
    nxt = (NEXT_CHAOS if chaos(world) else NEXT).get(o["pos"])
    if not nxt:
        return
    pos, need, days = nxt
    if st["merit"] < need or day - since < days:
        return
    if pos == "nangjung" and (world.age_of(p["id"]) < 22 or chaos(world)):
        return  # 효렴은 조정이 살아 있을 때, 나이가 찬 사람에게
    if pos == "taesu" and (world.flags.get("fame") or {}).get(p.get("home"), 0) < 20:
        return  # 군 하나를 맡기려면 이름이 나야 한다
    boss = _boss(world)
    if boss and world.rel(boss["id"], p["id"])["trust"] < -10:
        return  # 윗사람이 미워하면 오르지 못한다
    if world.rng.random() > 0.5:
        return
    from engine import offices as OF
    from data.offices import OFFICES
    if pos == "nangjung":
        where = "중앙"
        text = (f"군에서 당신을 효렴(孝廉)으로 천거했다. 해마다 이십만 백성에 한 사람 꼴로 뽑는 자리다. "
                "낙양으로 올라가 낭관이 되어 궁궐에서 숙직을 서며 조정의 일을 배우게 되었다.")
    elif pos in ("hyeonjang", "hyeonryeong"):
        home = p.get("home")
        nbs = [r for r in REGIONS.get(home, {}).get("neighbors", {}) if r != home]
        where = world.rng.choice(nbs) if nbs else (o.get("where") if o.get("where") in REGIONS else home)
        text = (f"조정이 당신을 {REGIONS[where]['name']}의 {OFFICES[pos]['name']}으로 내보냈다. "
                "제 고향은 맡기지 않는 것이 법이라, 낯선 고을의 인끈을 받았다.")
        world.flags["route_to"] = where
    else:
        where = o.get("where") if o.get("where") in REGIONS else p.get("location")
        text = f"그간의 일을 인정받아 {OFFICES[pos]['name']} 자리에 올랐다."
    OF.appoint(world, p["id"], pos, where, appointer="조정" if pos in ("nangjung", "hyeonjang", "hyeonryeong", "gunseung", "taesu") else "장관 벽소")
    p["office"]["since"] = day
    st["merit"] = st["merit"] * 0.3  # 새 자리에서는 새로 쌓는다
    world.witnessed.append({"text": text, "raw": True, "stop": True})
    world.add_chronicle(f"{OFFICES[pos]['name']}이 되었다.")


def context_line(world):
    o = office(world)
    if not o:
        return ""
    from data.offices import OFFICES
    return (f"주인공은 {OFFICES[o['pos']]['name']}이다. 관아에 몸을 둔 문관이라 창칼보다 붓과 장부를 쥔다. "
            "아전·백성은 '나리'라 부르고, 윗사람(태수 등)에게는 몸을 낮춘다.")
