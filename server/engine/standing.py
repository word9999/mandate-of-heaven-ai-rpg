"""신분에 맞는 선택지 — 같은 일이라도 누가 하느냐에 따라 할 수 있는지, 어떻게 하는지가 다르다.

(점검: 군호 집안의 현 병졸이 '마을 장정들을 모아 자경단을 짠다'를 제 맘대로 하던 것. 184년 마을 장정을 모아 지키는 일은
 마을 어른(부로)·이정이나 정장, 호족, 또는 현위의 영으로 했다. 매인 병졸이 위의 허락 없이 장정을 모으면 무리를 모은 죄로 의심받는다.)

신분 (role):
- soldier: 현의 병졸 (현위·십장 아래 매인 몸. 당번 없는 날의 제 일 — 수련·글공부·술자리·장보기 — 은 되지만, 사람을 모으거나 관아 일에 나서려면 위의 허락)
- police:  현위 (고을의 도적·치안을 맡은 관원. 도적 소탕과 장정 조련이 제 일이다)
- head:    고을·군을 다스리는 장관 (현장·현령·태수·국상 등. 제 손으로 김매거나 품을 팔지 않는다. 명을 내린다)
- staff:   관아의 속관 (주부·공조·종사·독우·군리 등. 윗사람 아래서 문서와 송사를 맡는다)
- rebel:   황건 무리에 든 사람 (관아에 알리거나 관원을 부르지 않는다)
- gentry:  호족 집안 (소작인과 식객을 거느린다. 밭일은 부리고 살핀다)
- common:  그 밖의 백성
"""

from engine.world import josa

HEAD = {"hyeonjang", "hyeonryeong", "taesu", "guksang", "jumok", "jasa", "sambo", "hanamyun"}
GRAND = {"taesu", "guksang", "jumok", "jasa", "sambo", "hanamyun", "sangguk", "seungsang", "taesa", "taewi", "sado", "sagong",
         "daejanggun", "janggun", "sangseoryeong"}  # 이천석 이상: 몸소 주막·장터를 돌지 않는다
FARM_OK_OFFICE = {"gunri"}  # 백석 미만 군리는 집안 밭일도 거든다


def role(world):
    from engine import duty
    p = world.player
    if duty.is_soldier(world):
        return "soldier"
    pos = (p.get("office") or {}).get("pos")
    if pos and not p.get("army"):
        if pos == "hyeonwi":
            return "police"
        if pos in HEAD or pos in GRAND:
            return "head"
        return "staff"
    if p.get("faction") == "황건" and not p.get("army"):
        return "rebel"
    if p.get("family_type") == "호족":
        return "gentry"
    return "common"


def _pos(world):
    return (world.player.get("office") or {}).get("pos")


def _known(world):
    """이 고을에 이름이 닿아 있나 (아무개가 군주를 찾아가 '장수로 써 달라' 할 만한가)."""
    from engine import renown
    p = world.player
    return bool(p.get("office")) or bool(renown.known_here(world, p.get("location")))


MILITIA = {
    "soldier": ("십장에게 아뢰어, 마을 장정들을 모아 조련하는 일을 맡겨 달라고 청한다",
                "닷새. 위의 허락이 있어야 한다. 병졸이 제 맘대로 사람을 모을 수는 없다"),
    "common": ("마을 어른들을 찾아가, 장정들을 모아 마을을 지키자고 설득한다",
               "닷새. 어른들과 이정이 받아들여야 한다. 사람을 부릴 줄 알아야 한다"),
    "gentry": ("집안 소작인과 식객, 마을 장정들을 모아 자경단을 짠다", "닷새. 집안의 힘. 사람을 부릴 줄 알아야 한다"),
    "head": ("마을마다 장정을 뽑아 조련하라는 영을 내리고 몸소 살핀다", "닷새. 고을의 방비"),
    "police": ("포졸들을 풀어 마을마다 장정을 뽑아 조련한다", "닷새. 현위의 일. 고을의 방비"),
}
BANDIT = {
    "soldier": ("십장에게 청해, 도적 떼를 잡으러 나가는 포졸들 틈에 끼워 달라고 한다", "사흘. 십장의 허락. 솜씨가 있어야 살아 돌아온다"),
    "police": ("포졸들을 이끌고 고을을 노리는 도적 떼를 소탕하러 나선다", "사흘. 현위의 일. 솜씨가 있어야 살아 돌아온다"),
}


def adjust(world, cands):
    """신분에 맞지 않는 선택지는 빼고, 같은 일이라도 신분에 맞는 길로 고쳐 쓴다."""
    r = role(world)
    pos = _pos(world)
    office = r in ("head", "staff", "police")
    out = []
    for c in cands:
        i = c["id"]
        if i == "tal_militia":
            if r not in MILITIA:
                continue  # 속관·황건 무리는 고을 장정을 모을 자리가 아니다
            c = dict(c, label=MILITIA[r][0], hint=MILITIA[r][1])
        elif i == "tal_bandit":
            if r in ("head", "staff", "rebel"):
                continue  # 장관은 현위에게 맡기고, 속관은 문서를 맡는다. 황건이 관아를 도울 리 없다
            if r in BANDIT:
                c = dict(c, label=BANDIT[r][0], hint=BANDIT[r][1])
        elif i == "tal_ledger":
            if office or r == "rebel":
                continue  # 관원은 제 관아의 문서를 맡아 본다(cv_docs)
            if r == "soldier":
                c = dict(c, label="당번 없는 날, 관아 아전의 꼬인 장부와 송사 문서를 거들어 준다")
        elif i in ("tal_mingle", "rumor") and pos in GRAND:
            continue  # 이천석 장관이 몸소 주막을 돌지 않는다
        elif i.startswith(("work1", "work10")) and office:
            continue  # 관원이 남의 논밭에 품을 팔지 않는다
        elif i.startswith(("farm_sow", "farm_weed", "farm_harvest")):
            if office and pos not in FARM_OK_OFFICE:
                continue
            if r == "gentry":
                c = dict(c, label={"farm_sow": c["label"].replace("봄갈이를 하고", "소작인과 머슴들을 부려 봄갈이를 시키고"),
                                   "farm_weed": "머슴들을 데리고 밭에 나가 김매기를 살핀다",
                                   "farm_harvest": "소작인들을 거느리고 가을걷이를 살핀다"}[i.split(":")[0]])
        elif i.startswith("accuse:") and r in ("head", "police", "rebel"):
            continue  # 장관·현위는 제가 관아다 (고발이 아니라 송사로). 황건 무리는 관아에 가지 않는다
        elif r == "rebel" and (i.startswith("job:") or "관아에" in c["label"] or "관원 나리" in c["label"]):
            continue  # 황건 무리가 관아에 알리거나 관원을 부르던 것
        elif i.startswith(("enlist:", "lord:")) and r == "soldier":
            c = dict(c, label="병졸 명부에서 이름을 빼고 " + c["label"], hint=c.get("hint", "") + " 현위의 허락 없이 가면 탈영이다.")
        if office and "관원 나리" in c["label"]:
            continue  # 관원이 '관원 나리!' 하고 소리만 지르던 것
        if r in ("head", "police") and "관아에" in c["label"] and not i.startswith("accuse:"):
            # 장관·현위는 제가 관아다: 알리는 대신 포졸을 부린다
            c = dict(c, label=c["label"].replace("관아에 달려가 ", "포졸들을 불러 ").replace("관아에 알린다", "포졸들을 불러 잡아들이게 한다")
                     .replace("관아에 ", "포졸들에게 "))
        if i.startswith("accuse:") and r == "staff":
            c = dict(c, label=c["label"].replace("관아에 ", "윗사람에게 ").replace("몰래 고발한다", "은밀히 고한다"))
        if i.startswith("lord:") and not _known(world) and "휘하의 장수로" in c["label"]:
            c = dict(c, label=c["label"].replace("휘하의 장수로 써 달라고", "휘하에 거두어 써 달라고"))
        if i == "cv_advise" and pos in ("taesu", "guksang", "sambo"):
            c = dict(c, label="주의 자사에게 군의 일을 글로 적어 올린다")
        if i == "market" and pos in GRAND:
            c = dict(c, label="사람을 시켜 장터에서 물건을 사고판다")
        out.append(c)
    return out


def adjust_talk(world, cands):
    """대화 선택지도 신분에 맞게: 관원이 길에서 만난 백성에게 '일거리나 도움을 청한다'고 하던 것."""
    if role(world) in ("head", "staff", "police"):
        npc = world.characters.get(world.talking_to) or {}
        kin = npc.get("family", {}).get("of_player")
        return [c for c in cands if not (c["id"] == "c_work" and not kin)]
    return cands


def candidates(world):
    """현위의 제 일: 재능과 상관없이 늘 할 수 있다 (재능 선택지가 같은 것을 내면 adjust가 글만 고친다)."""
    if role(world) != "police" or world.phase != "world" or world.talking_to:
        return []
    from engine import talents
    out = []
    if talents._ready(world, "tal_bandit", 20):
        out.append({"id": "tal_bandit", "label": BANDIT["police"][0], "hint": BANDIT["police"][1]})
    from engine import calendar
    if world.date >= calendar.to_ord(184, 2, 5) and talents._ready(world, "tal_militia", 45):
        out.append({"id": "tal_militia", "label": MILITIA["police"][0], "hint": MILITIA["police"][1]})
    return out


# ------------------------------------------------------------ 결과 글 (talents가 부른다)

def militia_permit(world):
    """장정을 모으기 전에 넘어야 할 허락. (허락 여부, 앞 문장). 허락 없이 되는 신분이면 (True, None)."""
    r = role(world)
    p = world.player
    rng = world.rng
    at = p["attributes"]
    if r == "soldier":
        from engine import duty
        D = duty.ensure(world)
        chief = world.characters[D["chief"]]
        rel = world.rel(chief["id"], p["id"])
        chance = 0.3 + rel.get("respect", 0) / 100 + rel.get("trust", 0) / 150 + (at.get("통솔", 50) - 60) / 120
        if rng.random() < max(0.1, min(0.85, chance)):
            return True, (f"십장 {josa(chief['name'], '은/는')} 한참 생각하더니 현위에게 말을 넣어 보겠다고 했다. 이틀 뒤, 현위의 허락이 떨어졌다. "
                          "당번 대신 마을에 내려가 장정들을 가르치라는 것이었다.")
        return False, (f"십장 {josa(chief['name'], '은/는')} 눈을 부라렸다. '병졸 주제에 장정을 모아? 요즘 같은 때에 사람 모으는 놈은 "
                       "황건과 한통속으로 몰려 목이 달아난다. 네 당번이나 서라.'")
    if r == "common":
        from engine import renown
        known = bool(renown.known_here(world, p.get("location")))
        chance = 0.25 + (at.get("매력", 50) - 60) / 100 + (at.get("통솔", 50) - 60) / 150 + (0.2 if known else 0) \
            + (0.1 if world.age_of(p["id"]) >= 25 else 0)
        if rng.random() < max(0.1, min(0.85, chance)):
            return True, ("마을 어른들은 처음엔 젊은 사람이 나설 일이 아니라며 손을 내저었다. 사흘을 찾아가 조르자, 이정이 관아에 알리고 "
                          "장정들 조련을 당신에게 맡기기로 했다.")
        return False, ("마을 어른들은 고개를 저었다. '관아에서 알면 무리를 모은다고 의심받는다. 나설 사람은 이정이지, 자네가 아닐세.' "
                       "더 조를 수도 없었다.")
    return True, None


def bandit_lead(world):
    """도적 잡기에 나서는 첫 문장 (신분마다)."""
    r = role(world)
    if r == "soldier":
        from engine import duty
        D = duty.ensure(world)
        cn = world.characters[D["chief"]]["name"]
        return f"십장 {cn}에게 청해 도적 잡는 길에 끼었다. 십장은 '앞에 나서지 말고 시키는 대로만 해라'고 못을 박았다. 사흘 동안 산길과 나루를 뒤졌다."
    if r == "police":
        return "포졸들을 이끌고 고을을 나섰다. 사흘 동안 산길과 나루를 뒤졌다."
    if r == "gentry":
        return "집안 장정 몇을 데리고 관아에 나가 도적 잡는 일을 돕겠다고 했다. 현위는 반기며 포졸 몇을 붙여 주었다. 사흘 동안 산길과 나루를 뒤졌다."
    return None
