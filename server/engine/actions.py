"""행동 목록과 결과 판정.

엔진이 '지금 할 수 있는 행동'을 만들고, 플레이어가 고른 행동의 결과를 정한다.
결과는 사실(facts) 목록으로 남기고, AI는 그 사실을 글로 옮길 뿐이다.
숨겨진 능력치와 확률은 화면에 드러나지 않는다.
"""

from data import appearance as A
from data.historical import NEWS
from data.regions import REGIONS, travel_days
from engine import calendar
from engine.creation import generate_locals, make_npc
from engine.world import clamp, josa
from engine.simulation import pass_days

WORK_LABEL = {
    "농민": "남의 논밭에 나가 품을 판다",
    "호족": "집안 장원에 나가 소작인과 곡식을 살핀다",
    "군인": "현의 순라에 끼어 일당을 받는다",
    "상인": "저잣거리에 좌판을 펴고 장사를 한다",
    "명문": "남의 편지와 문서를 대신 써 주고 삯을 받는다",
    "고아": "저잣거리를 돌며 짐을 져 주고 삯을 받는다",
}
# 모병에 응할 수 있는 세력 (군웅의 군대는 193년부터 engine/history3.py가 만든다)
RECRUIT_FACTIONS = ("관군", "탁현 의용군", "관동군", "동탁군", "조조군", "원소군", "원술군", "여포군", "유비군", "손책군",
                    "공손찬군", "유표군", "장수군", "도겸군", "이각군", "유요군", "손권군", "원담군", "유장군", "서량군", "위")
WORK_WAGE = {"농민": 25, "호족": 120, "군인": 30, "상인": 45, "명문": 30, "고아": 19}

BIO_SNIPPETS = [
    "젊어서 아내를 잃고 홀로 자식을 키웠다", "빚에 쪼들려 밤잠을 설친다", "아들이 관군에 끌려가 소식이 없다",
    "언젠가 낙양 구경을 하는 것이 소원이다", "고향은 다른 고을인데 난리를 피해 흘러왔다",
    "젊었을 적 협객 흉내를 내다 관아에 끌려간 적이 있다", "태평도의 부적 물로 병을 고쳤다고 믿는다",
    "글을 몰라 늘 손해를 본다고 투덜댄다", "이 고을 호족 집안과 먼 친척이라고 자랑한다",
]

MARKET_SCENES = {
    "봄": ["보리 싹이 오른 들판 사이로 장꾼들이 짐을 지고 오간다.", "꽃샘바람에 먼지가 일고, 좌판의 천 자락이 펄럭인다."],
    "여름": ["뙤약볕 아래 참외 장수가 목청을 높인다.", "소나기가 지나간 저잣거리에 흙냄새가 짙다."],
    "가을": ["햇곡식을 실은 수레가 줄을 잇고, 관아 아전이 세금을 셈한다.", "말린 고기와 곡식 자루가 쌓인 장터가 북적인다."],
    "겨울": ["얼어붙은 길 위로 장꾼들이 입김을 내뿜으며 서두른다.", "숯 파는 수레 곁에 사람들이 몸을 녹이려 모여 있다."],
}


def _p(world, base, attr, scale=200.0):
    return clamp(base + (world.player["attributes"][attr] - 50) / scale, 0.05, 0.95)


def _roll(world, p):
    return world.rng.random() < p


def _set_expr(npc, text, world, cause):
    npc["expr_date"] = world.date  # 그 표정이 생긴 날 (며칠 지나면 가신다)
    if npc.get("appearance"):
        A.change_current(npc["appearance"], "expression", text, cause, world.date_text(False))


# ---------------------------------------------------------------- 후보 만들기

def candidates(world):
    if world.phase == "encounter":
        return encounter_candidates(world)
    if world.talking_to:
        return conversation_candidates(world)
    return world_candidates(world)


BROAD_FACTIONS = ("관동군", "관군")  # 여러 장수의 군이 한 이름을 쓰는 세력: 같은 이름이라도 다른 장수의 군은 남이다


def deserted_from(world, cmd_id=None, faction=None, army_id=None, years=3):
    """주인공이 세 해 안에 그 군(그 장수, 그 세력)을 버리고 달아났는가."""
    d = world.player.get("deserted_from")
    if not d or world.date - d["date"] > 360 * years:
        return False
    if army_id is not None and army_id == d["army"]:
        return True
    if cmd_id is not None and cmd_id == d["cmd"]:
        return True
    return bool(faction) and faction == d["faction"] and faction not in BROAD_FACTIONS


def military_candidates(world):
    """군에 몸담은 동안 할 수 있는 일. 마음대로 다른 고을로 떠날 수 없다(떠나면 탈영)."""
    from engine import military as M
    p = world.player
    a = M.army_of(world, p["id"])
    out = []
    for npc in talk_targets(world, 3):
        out.append(talk_choice(world, npc))
    commander = a["commander"] == p["id"]
    from engine import intrigue
    if not commander:
        for t in intrigue.accuse_targets(world)[:1]:
            if t.get("army") == a["id"]:
                out.append({"id": f"mil_slander:{t['id']}", "label": f"상관에게 {josa(world.display_name(t['id']), '을/를')} 모함한다",
                            "hint": "모략. 거짓이 드러나면 벌을 받는다"})
    if commander:
        out.append({"id": "mil_drill", "label": "군사들을 모아 조련한다", "hint": "사흘. 부대의 훈련도가 오른다"})
        if a["troops"] >= 100 and a["location"] and a["faction"] in ("사병",) and not world.flags.get("rebel_region"):
            out.append({"id": "rebel", "label": "군사를 일으켜 고을 관아를 친다 (반란)", "hint": "성공하면 고을을 차지하지만 역적이 된다"})
        from engine.battle import hostile
        for x in M.armies_at(world, a["location"]):
            if x["id"] != a["id"] and hostile(a["faction"], x["faction"], world) and not intrigue.at_truce(world, a["id"], x["id"]):
                out.append({"id": f"truce:{x['id']}", "label": f"{x['name']}의 우두머리와 서로 치지 않기로 약조한다",
                            "hint": "외교. 관아의 의심을 살 수 있다"})
                break
        if a["faction"] == "사병":
            allies = [x for x in M.armies_at(world, a["location"]) if x["id"] != a["id"] and x["faction"] in RECRUIT_FACTIONS and x["faction"] != "동탁군"]
            refused = a.get("join_refused") or {}
            allies = [x for x in allies if world.date - refused.get(str(x["id"]), -10 ** 6) > 60]  # 거절당한 곳은 두 달 동안 다시 안 띄움
            for x in allies[:1]:
                out.append({"id": f"band_join:{x['id']}", "label": f"사병을 이끌고 {x['name']}에 합류를 청한다", "hint": "장수에게 몸을 의탁"})
            out.append({"id": "band_disband", "label": "사병을 해산한다", "hint": "더는 돈이 들지 않는다"})
    elif M.is_staff(world, p["id"]):
        # 막부의 모사: 창을 휘두르거나 정찰에 자원하지 않는다. 회의·격문·군량·병서
        from engine import council
        out += council.staff_candidates(world)
        if world.date - p.get("reported_at", -10 ** 6) >= 30:
            out.append({"id": "mil_report", "label": "장수를 뵙고 그간 맡은 일을 아뢴다", "hint": "자리를 청함"})
        out.append({"id": "mil_desert", "label": "밤을 틈타 막부를 떠난다", "hint": "배신. 들키면 무거운 벌"})
    else:
        from engine import council
        if council.can_sit(world):
            out += [c for c in council.staff_candidates(world) if c["id"] == "cn_council"]  # 지력이 뛰어난 장교도 회의에 낀다
        if M.rank_of(world, p["id"]) in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군"):
            # 장교는 창을 배우는 쪽이 아니라 맡은 군사를 다그치는 쪽이다 (군사마가 십장에게 '굼뜬 놈' 소리를 듣던 것)
            out.append({"id": "mil_drill", "label": "맡은 군사들을 모아 조련한다", "hint": "사흘. 맡은 군사의 발이 맞아 간다"})
        else:
            out.append({"id": "mil_drill", "label": "군영 조련에 나가 창을 휘두른다", "hint": "사흘"})
        if world.date - p.get("reported_at", -10 ** 6) >= 30:  # 한 달에 한 번 (같은 답이 네 번 연달아 나오던 것)
            out.append({"id": "mil_report", "label": "상관을 찾아가 그간의 공을 아뢰고 자리를 청한다", "hint": "승진을 청함"})
        if p["wealth"] >= 300:
            out.append({"id": "mil_bribe", "label": "상관에게 예물을 바치며 자리를 청한다", "hint": "300전"})
        out.append({"id": "mil_scout", "label": "적진을 살피는 정찰에 자원한다", "hint": "이틀. 위험하지만 공을 세울 수 있다"})
        out.append({"id": "mil_desert", "label": "몰래 군영을 빠져나간다 (탈영)", "hint": "들키면 무거운 벌"})
    out.append({"id": "mil_wait", "label": "군영에서 다음 명령을 기다린다", "hint": "열흘이 흐른다. 출정이나 싸움이 생기면 멈춘다"})
    out.append({"id": "rest", "label": "하루 쉬며 몸을 추스른다", "hint": "하루"})
    from engine import stratagem, talents
    # 장교: 적장과 부장을 갈라놓는 먹칠한 편지 / 뛰어난 능력이 여는 길 (계책 올리기, 겨루기 청하기 ...)
    return stratagem.world_candidates(world) + talents.military_candidates(world) + out


def talk_targets(world, n):
    """말을 걸 만한 사람들. 신분이 높아 한 번 퇴짜 맞은 사람은 한 달 동안 다시 띄우지 않는다."""
    p = world.player
    out = []
    from engine import military as M
    for npc in world.present_npcs():
        if npc.get("held"):
            continue  # 옥에 갇힌 사람
        if world.age_of(npc["id"]) < 3:
            continue  # 돌도 안 된 아기가 '아버님, 다녀오셨어요?' 하던 것
        na = M.army_of(world, npc["id"])
        if npc.get("historical") and na and na.get("commander") == npc["id"] and p.get("army") != na["id"] \
                and na.get("troops", 0) >= 1000:
            continue  # 대군을 거느리고 진을 친 총대장(관도의 원소)은 저잣거리에서 마주칠 사람이 아니다 (군영으로 찾아가야 한다)
        r = world.rel(p["id"], npc["id"])
        if world.date - r.get("snubbed", -10 ** 6) < (90 if r.get("snubs", 0) >= 2 else 30):  # 두 번 넘게 퇴짜 맞으면 석 달은 띄우지 않는다
            continue
        if r.get("bye_day") == world.date:
            continue  # 방금 작별한 사람에게 그날 다시 말을 걸러 가지 않는다
        out.append(npc)
        if len(out) >= n:
            break
    return out


def talk_choice(world, npc):
    p = world.player
    who = world.who(npc["id"]) if not world.rel(p["id"], npc["id"]).get("seen") else ""
    name = f"{(who + ' ') if who else ''}{world.display_name(npc['id'])}"
    if talk_gated(world, npc):
        return {"id": f"talk:{npc['id']}", "label": f"{name}에게 다가가 말을 붙여 본다",
                "hint": "신분이 다르다. 종자에게 막히거나 본체만체할 수 있다"}
    return {"id": f"talk:{npc['id']}", "label": f"{name}에게 말을 건다", "hint": "대화를 시작한다."}


def world_candidates(world):
    from engine import military as M
    p = world.player
    if M.army_of(world, p["id"]) and M.army_of(world, p["id"])["alive"]:
        return military_candidates(world)
    if p.get("army"):
        p["army"] = None  # 속했던 부대가 이미 없어졌다
    if not p.get("location"):
        p["location"] = p.get("home")
    loc = p["location"]
    region = REGIONS[loc]
    out = []
    for x in M.armies_at(world, loc):
        if deserted_from(world, x.get("commander"), x["faction"], x["id"]):
            continue  # 곤장을 맞고 쫓겨난 그날 같은 군 모병에 다시 들던 것
        if x.get("recruiting") and x["faction"] in RECRUIT_FACTIONS and p.get("faction") not in ("황건",):
            label = "의용군에 이름을 올린다" if x["faction"] == "탁현 의용군" else f"{x['name']}의 모병에 응한다"
            out.append({"id": f"enlist:{x['id']}", "label": label, "hint": "병졸로 군에 들어간다"})
    if p["wealth"] >= 3000:
        out.append({"id": "band_raise", "label": "사재를 털어 사병을 모은다", "hint": "관직 없이도 군사를 거느린다. 날마다 돈이 든다"})
    from engine import intrigue
    for t in intrigue.accuse_targets(world):
        what = "황건과 내통한다고" if t.get("faction") == "황건" or world.rel(p["id"], t["id"])["resentment"] >= 20 else "재물을 빼돌린다고"
        out.append({"id": f"accuse:{t['id']}", "label": f"관아에 {josa(world.display_name(t['id']), '이/가')} {what} 몰래 고발한다",
                    "hint": "모략(사실이든 거짓이든). 거짓이 드러나면 벌을 받는다"})
    for npc in talk_targets(world, 4):
        out.append(talk_choice(world, npc))
    if loc == "takgun" and world.flags.get("recruit_posted") and not world.flags.get("notice_seen"):
        out.append({"id": "notice", "label": "탁현 성문 앞에 새로 나붙은 방(榜)을 보러 간다",
                    "hint": "의병 모집 방. 사람들이 몰려 있다."})
    from engine import economy, life
    out += economy.farm_candidates(world)
    out += life.world_candidates(world)
    from engine import crime, urges
    out += crime.world_candidates(world)
    from engine import towns
    out = towns.candidates(world) + urges.candidates(world) + out  # 눈앞의 일, 특성이 끄는 일(반드시 보인다)
    from engine import jobs
    out = jobs.candidates(world) + out  # 자리를 얻는 길 (병졸로 들기)
    from engine import lords, letters
    out = lords.candidates(world) + out  # 군주를 찾아가 장수로 써 달라고 청하기
    out = letters.candidates(world) + out  # 고향에 편지를 띄우기, 위중한 식구에게 돌아가기
    from engine import talents, civil
    out = talents.world_candidates(world) + out  # 뛰어난 능력이 여는 길 (지력이면 앞날의 기미, 무력이면 도적 잡기 ...)
    out = civil.candidates(world) + out  # 관아에 몸을 둔 문관의 일 (문서·송사·속현 돌기·건의)
    if civil.office(world):
        # 관직에 있는 사람이 '병졸로 들기를 청한다'를 하던 것: 관직을 내려놓아야 군에 든다
        out = [c for c in out if c["id"] != "job:soldier"]
        for c in out:
            if c["id"].startswith("enlist:"):
                c["label"] = "관직을 내려놓고 " + c["label"]
                c["hint"] = "관직을 버리고 병졸로 군에 들어간다"
    from engine import duty, situation
    out = situation.candidates(world) + duty.candidates(world) + out  # 처지에서 나오는 일, 병졸의 당번
    act = world.flags.get("last_activity")
    if act in KEEP_LABEL and not (p.get("illness") or p["health"] < 45):  # '몸이 버티지 못했다' 바로 뒤에 '하던 대로 이어 간다'는 어긋난다
        out.insert(0, {"id": f"keep:{act}", "label": KEEP_LABEL[act] + " (무슨 일이 생길 때까지)",
                       "hint": "열흘씩 이어서 한다. 손님·사건·큰 소식이 생기면 멈춘다. 길어야 반년"})
    out.append({"id": "look", "label": f"{region['seat']}의 저잣거리를 둘러본다", "hint": "반나절. 사람을 만나거나 무슨 일을 겪을 수 있다."})
    out.append({"id": "market", "label": "장터에 나가 물건을 사고판다", "hint": "물가를 보고, 곡식과 물건을 사고판다"})
    if p["wealth"] >= 10:
        out.append({"id": "rumor", "label": "주막에 들러 술 한 잔 시켜 놓고 오가는 이야기를 듣는다", "hint": "10전. 반나절. 소문을 듣는다."})
    wl = WORK_LABEL.get(p["family_type"], "일을 찾아 나선다")
    if p["family_type"] == "군인" and p.get("occupation") != "현의 병졸":
        wl = "군영 마구간과 병기고 잡일을 거들고 삯을 받는다"  # 아직 병졸이 아니다
    out.append({"id": "work1", "label": wl, "hint": "하루 동안 일해서 돈을 번다."})
    out.append({"id": "work10", "label": "열흘 동안 꾸준히 일한다", "hint": "열흘이 지난다."})
    out.append({"id": "trainM10", "label": "열흘 동안 무예를 닦는다", "hint": "열흘. 몸과 무예를 단련한다."})
    out.append({"id": "trainS10", "label": "열흘 동안 글을 읽고 공부한다", "hint": "열흘. 학식과 식견을 넓힌다."})
    out.append({"id": "trainM90", "label": "석 달 동안 두문불출하며 무예에만 매달린다", "hint": "석 달이 지난다."})
    out.append({"id": "trainS90", "label": "석 달 동안 책에 파묻혀 지낸다", "hint": "석 달이 지난다."})
    out.append({"id": "trainM180", "label": "반년 동안 다른 일은 접어 두고 무예에만 매달린다",
                "hint": "반년. 자잘한 손님은 돌려보낸다. 큰 소식·큰일이 생기면 멈춘다"})
    out.append({"id": "trainS180", "label": "반년 동안 문을 닫아걸고 글공부에만 매달린다",
                "hint": "반년. 자잘한 손님은 돌려보낸다. 큰 소식·큰일이 생기면 멈춘다"})
    out.append({"id": "rest", "label": "하루 쉬며 몸을 추스른다" if p["health"] < 80 else "하루 집에서 쉬며 숨을 고른다",
                "hint": "하루. 건강을 회복한다."})
    out.append({"id": "wait30", "label": "한 달 동안 별일 없이 고을에서 지낸다", "hint": "한 달이 흐른다. 그사이 세상과 사람들이 움직인다. 중요한 손님·큰일이 생기면 멈춘다."})
    out.append({"id": "wait365", "label": "한 해 동안 조용히 살아간다", "hint": "일 년이 흐른다. 중요한 일이 생기면 멈춘다."})
    for nb, days in region["neighbors"].items():
        r = REGIONS[nb]
        out.append({"id": f"travel:{nb}", "label": f"{r['province']} {josa(r['name'], '으로/로')} 길을 떠난다 (걸어서 {calendar.days_words(days)} 남짓)",
                    "hint": f"{days}일 이동. 길에서 무슨 일이 생길 수 있다."})
    # 지도에서 정한 먼 목적지가 있으면, 그쪽으로 가는 다음 고을을 늘 선택지에 남긴다
    goal = world.flags.get("route_to")
    if goal == loc:
        world.flags.pop("route_to", None)
    elif goal:
        hop = next_hop(loc, goal)
        if hop:
            out.append({"id": f"route:{hop}", "label": f"{josa(REGIONS[goal]['name'], '을/를')} 향해 계속 길을 간다"
                        + (f" ({josa(REGIONS[hop]['name'], '을/를')} 거쳐)" if hop != goal else ""),
                        "hint": "지도에서 정한 길"})
    out = duty.adjust(world, out)  # 병졸: 말미 없이는 긴 수련·밭일·품팔이 못 함
    from engine import standing
    out = standing.adjust(world, standing.candidates(world) + out)  # 신분에 맞게 (병졸·현위·장관·속관·황건·호족·백성)
    seen = set()
    out = [c for c in out if not (c["id"] in seen or seen.add(c["id"]))]  # 현위의 제 일과 재능 선택지가 겹칠 때 하나만
    return situation.filter(world, out)  # 막 풀려남·다침·혐의: 어긋나는 선택지를 뺀다


ACTIVITY = {"trainM10": "trainM", "trainM90": "trainM", "trainM180": "trainM", "trainS10": "trainS", "trainS90": "trainS",
            "trainS180": "trainS", "work10": "work"}
KEEP_LABEL = {"trainM": "하던 대로 무예 수련을 이어 간다", "trainS": "하던 대로 글공부를 이어 간다", "work": "하던 대로 일을 이어 간다"}
KEEP_DONE = {"trainM": "쉬지 않고 무예를 닦았다", "trainS": "책을 놓지 않고 글을 읽었다", "work": "쉬지 않고 일했다"}


def keep_going(world, kind):
    """하던 일을 '무슨 일이 생길 때까지' 이어 간다 (열흘씩, 길어야 반년). 손님·사건·소식·큰 역사·몸의 탈이 생기면 멈춘다."""
    from engine import towns
    p = world.player
    start = world.date
    money0 = p["wealth"]
    last = None
    why = None
    p["_in_keep"] = True
    p.pop("_to_house", None)
    _busy_start(world, {"trainM": "무예 수련", "trainS": "글공부", "work": "일"}[kind], 180)
    for _ in range(18):
        if kind == "trainM":
            last = train(world, "무예", 10)
        elif kind == "trainS":
            last = train(world, "학문", 10)
        else:
            last = work(world, 10)
        world.flags["last_activity"] = kind
        if world.phase != "world" or world.visit or world.flags.get("breaking") or world.flags.get("incident") \
                or any("째 되던 날" in f for f in last["facts"]):
            why = "event"
            break
        if (world.flags.get("urge_boil") or {}).get("day", 0) > start:
            why = "urge"  # 눌러 두었던 끌림이 터졌다 — 여기서 멈추고 플레이어가 고른다
            break
        if any(isinstance(x, dict) and x.get("stop") for x in world.witnessed):
            why = "seen"
            break
        if p["health"] < 45 or p.get("illness"):
            why = "body"
            break
        inc = towns.maybe_start(world, 0.03)  # 오래 이어 가다 보면 고을에 일이 생긴다 (곁가지는 가끔만)
        if inc:
            last["facts"].append("그러던 어느 날이었다. " + inc)
            why = "event"
            break
    days = world.date - start
    facts = [f"{_span_text(days)} 동안 {KEEP_DONE[kind]}."]
    if kind != "work" and len(last["facts"]) > 1:
        facts.append(last["facts"][1])  # 몸에 붙은 느낌 (마지막 열흘)
    p.pop("_in_keep", None)
    if kind == "work":
        house = p.pop("_to_house", 0)
        if house:
            facts[0] = f"{_span_text(days)} 동안 쉬지 않고 집안 {'장원' if p['family_type'] == '호족' else '가게'} 일을 돌보았다."
            facts.append(f"그사이 집안 곳간에 들인 것이 {house}전어치쯤 된다. 살림은 여전히 집안 어른이 쥐고 있고, "
                         f"손에 남은 것은 용돈으로 받은 {max(0, p['wealth'] - money0)}전 남짓이다.")
        else:
            facts.append(f"그사이 손에 쥔 돈은 {max(0, p['wealth'] - money0)}전 남짓이다.")
    facts += [f for f in last["facts"][2:] if f not in facts]
    if why == "body" and not p.get("illness"):
        if p.get("hunger", 0) >= 2 or p["wealth"] <= 0:
            facts.append("끼니를 제대로 잇지 못한 채 몸을 혹사하니 몸이 버티지 못했다. 더 이어 갈 수 없었다.")
        else:
            facts.append("쉬지 않고 몸을 혹사한 탓에 몸이 버티지 못했다. 며칠은 쉬어야 할 것 같다.")
    elif why is None:
        facts.append("그사이 큰일은 없었다.")
    _busy_end(world, facts)
    world.log_event("keep_going", [p["id"]], facts[:1], visibility="private")
    return {"scene_type": "time_skip", "facts": facts}


BUSY_LEAD = {"무예 수련": "몇 날 며칠 마당에서 창만 휘두르며 사람 구경도 제대로 못 하던 나날이었다.",
             "글공부": "몇 날 며칠 방에 틀어박혀 책만 붙들고 지내던 나날이었다.",
             "일": "날마다 일에 매여 숨 돌릴 틈도 없이 지내던 나날이었다.",
             "살림": "별다른 낙 없이 하루하루를 보내던 나날이었다."}
BOIL_TEXT = {"lust": "눌러 두었던 욕정이 어느 날 걷잡을 수 없이 치밀어 올랐다. 손에 잡히는 일이 없었다. "
                     "이대로 두면 무슨 짓을 저지를지 스스로도 장담할 수 없었다."}


def _busy_start(world, label, days):
    """오래 하는 일(열흘 이상)을 시작한다: 자잘한 손님은 멈추지 않고 돌려보낸다. 이미 더 큰 일 안이면 아무것도 안 한다."""
    if world.flags.get("busy") or days < 10:
        return False
    world.flags["busy"] = label
    world.flags.pop("busy_log", None)
    return True


def _busy_end(world, facts):
    """오래 하던 일이 끝났다: 그사이 돌려보낸 손님을 한 줄로, 끌림이 터졌으면 그 흐름을 붙인다. 터졌으면 True."""
    label = world.flags.pop("busy", None)
    log = world.flags.pop("busy_log", None) or []
    if log:
        facts.append("그사이 " + " ".join(log[-3:]) + (" 그 밖에도 몇 사람이 다녀갔다." if len(log) > 3 else ""))
    boil = world.flags.pop("urge_boil", None)
    if boil:
        facts.append(BUSY_LEAD.get(label, "") + " " + BOIL_TEXT.get(boil.get("kind"), ""))
        return True
    return False


def next_hop(src, dest):
    """src에서 dest로 가는 가장 짧은 길의 첫 고을."""
    if src == dest or src not in REGIONS or dest not in REGIONS:
        return None
    best, first = None, None
    for nb, d in REGIONS[src]["neighbors"].items():
        rest = travel_days(nb, dest)
        if rest is None:
            continue
        if best is None or d + rest < best:
            best, first = d + rest, nb
    return first


ONCE_A_DAY = ("c_news", "c_flatter", "c_self", "c_worry", "c_work", "c_greet", "c_yt_talk", "c_discord", "c_read", "c_charm",
              "c_gift", "c_provoke", "c_spouse", "c_collect", "c_court")  # 점검: 돈 건네기·시비·살림 이야기를 같은 날 같은 사람에게 거듭하던 것


def _used_today(world, r):
    u = r.get("used_today") or {}
    return set(u.get("ids", [])) if u.get("date") == world.date else set()


def conversation_candidates(world):
    out = _conversation_candidates(world)
    from engine import standing
    out = standing.adjust_talk(world, out)
    r = world.rel(world.player_id, world.talking_to)
    used = _used_today(world, r)
    keep = [c for c in out if c["id"] not in used or c["id"] not in ONCE_A_DAY]
    # 그날 할 이야기를 다 했으면 남은 것(작별 등)만 보인다. 다 쓴 것을 도로 꺼내면 '시비를 건다/작별' 사이를 맴돈다
    return keep if keep else out


def _conversation_candidates(world):
    npc = world.characters[world.talking_to]
    r = world.rel(world.player_id, npc["id"])
    family = "가족" in r["types"]
    if world.age_of(npc["id"]) < 13:
        # 점검: 열여덟 살이 여섯 살 아이(여몽)에게 '100전을 슬쩍 건넨다'·'시비를 건다'를 고르고 주먹에 나가떨어지던 것.
        # 어린아이와는 아이에게 하듯 몇 마디만
        kid = [{"id": "c_greet", "label": "쪼그려 앉아 이름을 묻는다" if not r["knows_name"] else "잘 지냈느냐고 머리를 쓰다듬는다",
                "hint": "인사"}]
        if r["knows_name"] and not family:
            kid.append({"id": "c_self", "label": "어느 집 아이인지, 부모님은 뭘 하시는지 묻는다", "hint": "아이에 대해"})
        if family:
            kid.append({"id": "c_work", "label": "글자 몇 자를 가르쳐 주거나 놀아 준다", "hint": "아이와 보내는 시간"})
        kid.append({"id": "c_bye", "label": "손을 흔들어 보내 준다" if not family else "머리를 쓰다듬고 자리에서 일어난다", "hint": "대화를 끝낸다"})
        return kid
    out = [{"id": "c_greet", "label": "인사를 나누고 이름을 묻는다" if not r["knows_name"] else "요즘 어찌 지내는지 묻는다",
            "hint": "인사·근황"},
           {"id": "c_news", "label": "요즘 떠도는 소문을 묻는다", "hint": "소문"}]
    if r["knows_name"]:
        out.append({"id": "c_self", "label": "집안 형편과 사는 이야기를 나눈다" if family else "그 사람이 살아온 내력을 묻는다",
                    "hint": "상대에 대해 알아본다"})
    if r["knows_name"] and world.age_of(npc["id"]) >= 12:
        out.insert(1, {"id": "c_worry", "label": "요즘 무슨 걱정이 있는지 묻는다", "hint": "그 사람의 사정"})
    w_ = (world.flags.get("worry") or {})
    if w_.get("npc") == npc["id"] and w_.get("kind") == "yellow":
        out.insert(2, {"id": "c_yt_talk", "label": "태평도에 마음을 주지 말라고 타이른다", "hint": "설득"})
    out.append({"id": "c_work", "label": "집안일을 거들겠다고 한다" if family else "일거리나 도움을 청한다", "hint": "일·도움"})
    debt = next((d for d in world.debts if d["borrower"] == npc["id"] and d["lender"] == world.player_id), None)
    if debt:
        out.append({"id": "c_collect", "label": f"빌려준 {debt['amount']}전을 갚으라고 한다", "hint": "빚 독촉"})
    out.append({"id": "c_flatter", "label": "상대의 인품과 재주를 추어올린다", "hint": "환심"})
    if world.player["wealth"] >= 100 and not family:
        out.append({"id": "c_gift", "label": "100전을 슬쩍 건넨다", "hint": "돈 100전"})
    from engine import life, talents
    out += life.conversation_candidates(world, npc)
    out = out[:1] + talents.conversation_candidates(world, npc) + out[1:]  # 지력: 속내 짚기, 매력: 넉살
    from engine import secrets
    sec = secrets.candidates(world, npc)
    if sec:
        # 가슴에 품은 비밀이 있으면 그 이야기가 먼저다 (두건을 받아 온 밤에 동생에게 '고을의 소문'을 묻던 것)
        out = sec + [c for c in out if c["id"] in ("c_greet", "c_bye")]
    kin = npc.get("family", {}).get("of_player", "")
    if not family:
        # 아버지 앞에서 '이웃 아무개가 곡식을 감추고 있다고 흘린다'가 뜨던 것: 모략은 남에게나 쓴다
        out.append({"id": "c_discord", "label": "다른 사람 이야기를 꺼내 넌지시 험담을 흘린다", "hint": "모략(이간)"})
    above = _above(world, npc)
    if kin in ("아버지", "어머니", "할아버지", "할머니"):
        out.append({"id": "c_provoke", "label": f"{kin} 말씀에 참지 못하고 언성을 높인다", "hint": "부모와 다툰다"})
    elif above == "superior":
        # 제 상관·군주에게 '시비를 건다'(동네 싸움 말)가 뜨던 것: 대드는 것이고, 군법으로 다스린다
        out.append({"id": "c_provoke", "label": "언성을 높여 대든다", "hint": "상관에게 대들면 군법으로 다스린다"})
    elif above == "noble":
        out.append({"id": "c_provoke", "label": "신분을 가리지 않고 따지고 든다", "hint": "곁의 군사들이 가만있지 않을 것이다"})
    else:
        out.append({"id": "c_provoke", "label": "말꼬리를 잡아 시비를 건다", "hint": "다툼이 날 수 있다"})
    out.append({"id": "c_bye", "label": "작별하고 물러난다", "hint": "대화를 끝낸다"})
    return out


def _above(world, npc):
    """상대가 주인공의 윗사람인가: 'superior'(제 군의 장수·상관), 'noble'(군을 거느린 군주나 벼슬아치), None."""
    from engine import military as M
    p = world.player
    a = M.army_of(world, p["id"])
    if a and a["alive"] and npc.get("army") == a["id"]:
        ranks = ["병졸", "오장", "십장", "대솔", "둔장", "군후", "군사마", "교위", "중랑장", "편장군"]
        mine, theirs = M.rank_of(world, p["id"]), M.rank_of(world, npc["id"])
        if theirs == "장수" and mine != "장수":
            return "superior"
        if mine in ranks and theirs in ranks and ranks.index(theirs) > ranks.index(mine):
            return "superior"
        return None
    commands = any(x["alive"] and x.get("commander") == npc["id"] for x in world.armies)
    if (commands or npc.get("office")) and not p.get("office") and M.rank_of(world, p["id"]) != "장수":
        return "noble"
    return None


def encounter_candidates(world):
    from engine.talents import gifted
    out = []
    # 뛰어난 능력이 여는 길: 무력이면 기세로 누르고, 지력이면 꾀로 쫓는다
    if gifted(world, "무력", 75):
        out.append({"id": "b_cow", "label": "앞장선 우두머리를 똑바로 노려보며 한 발 내디뎌 기세로 누른다", "hint": "범 같은 무력이 있어야 통한다"})
    if gifted(world, "지력"):
        out.append({"id": "b_trick", "label": "뒤쪽 고갯마루를 향해 '관군 나리들, 여깁니다!' 하고 크게 외친다", "hint": "꾀. 상대가 속으면 싸우지 않고 끝난다"})
    if gifted(world, "매력", 75):
        out.append({"id": "b_talk", "label": "우두머리의 고향 말씨를 알아듣고, 같은 고향 사람인 양 말을 붙여 본다", "hint": "사람을 끄는 힘"})
    base = [
        {"id": "b_hide", "label": "길가 수풀에 몸을 숨기고 지나가기를 기다린다", "hint": "아직 들키지 않았다면 피할 수 있다"},
        {"id": "b_fight", "label": "몽둥이를 꼬나쥐고 맞서 싸운다", "hint": "싸움"},
        {"id": "b_pay", "label": "가진 돈 일부를 내놓고 길을 비켜 달라 한다", "hint": "돈을 잃는다"},
        {"id": "b_talk", "label": "같은 처지의 백성이라며 말로 구슬려 본다", "hint": "말재주"},
        {"id": "b_flee", "label": "짐을 내던지고 왔던 길로 내달린다", "hint": "도망"},
    ]
    ids = {c["id"] for c in out}
    return out + [c for c in base if c["id"] not in ids]


# ---------------------------------------------------------------- 판정

def resolve(world, action_id):
    if world.phase == "encounter":
        return resolve_encounter(world, action_id)
    if not action_id.startswith("inc:") and world.flags.get("incident"):
        # 눈앞의 일(관상쟁이가 소매를 붙듦 등)을 두고 다른 일을 하러 가면 그 일은 지나간 것이다
        # (주막에서 한참 이야기를 나누고 나왔는데도 '20전을 내고 얼굴을 내민다'가 남아 있던 것)
        world.flags.pop("incident", None)
    if not action_id.startswith("urge:street") and world.flags.get("street"):
        # 저잣거리 횡포도 같다: 다른 일을 하고 나면 그 자리는 끝났다
        # (AI 판: 여인 장사꾼과 한참 이야기한 뒤에도 '관원 나리! 하고 소리만 질러 본다'가 다섯 장면 남았다)
        world.flags.pop("street", None)
    if action_id.startswith("talk:"):
        return start_talk(world, int(action_id.split(":")[1]))
    if action_id.startswith("c_"):
        return resolve_conversation(world, action_id)
    if action_id.startswith(("travel:", "route:")):
        return start_travel(world, action_id.split(":")[1])
    if action_id.startswith("urge:"):
        from engine import urges
        return urges.resolve(world, action_id)
    if action_id.startswith("sit_"):
        from engine import situation
        return situation.resolve(world, action_id)
    if action_id.startswith("ctx:"):
        from engine import situation
        return situation.resolve_free(world, action_id)
    if action_id.startswith("duty_"):
        from engine import duty
        return duty.resolve(world, action_id)
    if action_id.startswith("st_x:"):
        from engine import stratagem
        return stratagem.smear_send(world, action_id)
    if action_id.startswith("st_j_go:"):
        from engine import stratagem
        return stratagem.envoy_go(world, action_id)  # 적진에 사자로 간다 (훔쳐 오는 편지가 될 수도)
    if action_id.startswith("inc:"):
        from engine import towns
        return towns.resolve(world, action_id)
    if action_id.startswith("tal_"):
        from engine import talents
        return talents.resolve(world, action_id)
    if action_id.startswith("cv_"):
        from engine import civil
        return civil.resolve(world, action_id)
    if action_id == "cn_council" or action_id.startswith("sf_"):
        from engine import council
        return council.resolve_staff(world, action_id)
    if action_id.startswith("keep:"):
        return keep_going(world, action_id.split(":")[1])
    if action_id.startswith("job:"):
        from engine import jobs
        return jobs.resolve(world, action_id)
    if action_id == "go_home" or action_id.startswith("letter_"):
        from engine import letters
        return letters.resolve(world, action_id)
    if action_id.startswith("lord:"):
        from engine import lords
        world.flags.pop("last_activity", None)
        return lords.start(world, action_id)
    if action_id in ACTIVITY:
        world.flags["last_activity"] = ACTIVITY[action_id]
    elif action_id.startswith(("travel:", "route:", "enlist:")):
        world.flags.pop("last_activity", None)
    if action_id.startswith(("enlist:", "mil_", "band_", "rebel", "truce:", "accuse:")):
        return military_action(world, action_id)
    from engine import economy, life
    if action_id.startswith(("farm_", "land_")) or action_id == "relief":
        return economy.farm_action(world, action_id)
    if action_id == "market":
        return economy.market_enter(world)
    if action_id.startswith("life_"):
        return life.world_action(world, action_id)
    from engine import crime
    if action_id in ("crime_plan", "crime_urge"):
        return crime.start_plan(world)
    if action_id in ("crime_hideout", "crime_hideout_urgent"):
        from engine import crime_b
        return crime_b.enter_hideout(world)
    if action_id.startswith("crime_probe:"):
        return crime.probe(world, int(action_id.split(":")[1]))
    handler = {
        "look": look, "rumor": rumor, "notice": notice,
        "work1": lambda w: work(w, 1), "work10": lambda w: work(w, 10),
        "trainM10": lambda w: train(w, "무예", 10), "trainS10": lambda w: train(w, "학문", 10),
        "trainM90": lambda w: train(w, "무예", 90), "trainS90": lambda w: train(w, "학문", 90),
        "trainM180": lambda w: train(w, "무예", 180), "trainS180": lambda w: train(w, "학문", 180),
        "rest": rest,
        "wait30": lambda w: wait(w, 30), "wait365": lambda w: wait(w, 360),
    }.get(action_id)
    if handler is None:
        return {"facts": ["아무 일도 일어나지 않았다."], "scene_type": "routine"}
    return handler(world)


def _available_news(world, region):
    out = []
    heard = {h["id"] for h in world.heard_news}
    for n in world.news:
        if n["id"] in heard:
            continue
        d = travel_days(n["origin"], region)
        delay = (d if d is not None else 15) + 1
        if world.date - n["date"] > 300 + delay:
            continue  # 묵은 소식: 193년 주막에서 184년 '정원지가 탁군 경계로 몰려왔다'를 새 소식처럼 듣던 것
        if n["date"] + delay <= world.date:
            out.append((n, d if d is not None else 15))
    out.sort(key=lambda x: x[0]["date"])
    return out


def _hear_gossip(world, region, exclude=None):
    """그 고을에서 벌어진 사람 사는 이야기 중 아직 못 들은 것."""
    events = {e["id"]: e for e in world.events[-600:]}
    for eid in reversed(world.gossip.get(region, [])):
        if eid in world.heard_gossip or eid not in events:
            continue
        ev = events[eid]
        if exclude and exclude in ev["participants"]:
            continue
        world.heard_gossip.append(eid)
        return world.render(ev["facts"][0])
    return None


LOCAL_TALK = (  # 철을 타지 않는 말만 (가을에 '올봄 요역' 이야기가 나오지 않게). 그대로 '…늘어놓았다.' 앞에 붙는다
    "쌀값이 또 올라 보리라도 섞어 먹어야겠다며",
    "관아에서 요역을 또 부른다더라며",
    "건너 마을 지주가 소작료를 한 말 더 올렸다며",
    "누구네 소가 병이 나서 밭일을 어찌할지 모르겠다며",
    "장마당 소금값이 길목마다 붙는 세금 때문에 곱절이 되었다며",
    "태평도 도인이 병자 집을 돌며 부적 물을 먹였더니 열이 내렸다더라며",
)


def _recent_known(world, days=30):
    """주인공이 요즘(30일 안) 알게 된 큰 소식 한 줄 — 고을 사람들도 아는 것."""
    news = {n["id"]: n for n in world.news}
    for h in reversed(world.heard_news[-6:]):
        if h.get("id") in news and world.date - h.get("date", -10 ** 6) <= days:
            n = news[h["id"]]
            return n["distorted"] if h.get("distorted") else n["text"]
    return ""


def _hear_news(world, region, teller="", exclude=None):
    avail = _available_news(world, region)
    if not avail:
        return _hear_gossip(world, region, exclude=exclude)
    n, dist = avail[0]
    distorted = world.rng.random() < (0.1 if dist == 0 else 0.35)
    text = n["distorted"] if distorted else n["text"]
    world.heard_news.append({"id": n["id"], "distorted": distorted, "date": world.date})
    world.add_chronicle(f"소문을 들었다: {text}")
    world.log_event("news_heard", [world.player_id], [text], visibility="private",
                    cause=f"{teller or '주막의 손님'}에게서 들음. 실제 내용: {n['text']}")
    return text


def look(world):
    rng = world.rng
    p = world.player
    loc = p["location"]
    region = REGIONS[loc]
    world.advance_parts(1)
    facts = [rng.choice(MARKET_SCENES[calendar.season(world.date)])]
    from engine import economy
    economy.see_prices(world, loc, "봄", goods=["grain"])
    if economy.famine_at(world, loc):
        facts.append("굶주린 사람들이 길가에 주저앉아 있고, 나무껍질을 벗겨 간 자국이 성 밖 느릅나무마다 허옇다.")
    result = {"scene_type": "routine", "facts": facts}
    from engine import towns
    inc = towns.maybe_start(world, 0.45)  # 고을의 자잘한 사건 (같은 일 되풀이 없이)
    if inc:
        facts.append(inc)
        return result
    from engine import urges
    st = urges.street_trouble(world, 0.3)  # 센 놈이 약한 이를 때리는 꼴 — 됨됨이대로 반응이 갈린다
    if st:
        facts.append(st)
        return result
    r = rng.random()
    if r < 0.35:
        role = rng.choice(["상인", "떠돌이", "나그네"])
        ft = rng.choice(["농민", "상인", "군인", "고아"])
        npc = make_npc(world, gender=rng.choice(["male", "female"]), age=rng.randrange(17, 50),
                       family_type=ft, role=role, location=loc, importance=2)
        facts.append(f"오가는 사람들 사이로 {npc['title']} 한 사람이 눈에 들어왔다. 어딘가 사연이 있어 보인다.")
        result["scene_type"] = "first_meeting"
        result["focus_npc"] = npc["id"]
        world.rel(p["id"], npc["id"])["met"] = False
    elif r < 0.55:
        if world.date < calendar.to_ord(185, 1, 1):  # 184년의 정세 문장('황건적이 관아를 불태우고…')을 196년에 쓰지 않는다
            facts.append(region["situation_184"])
        if world.regions[loc]["security"] < 40:
            facts.append("관아 앞에는 창을 든 병사들이 지나가는 사람을 하나하나 훑어본다.")
    elif r < 0.75 and region["security"] < 60 and p["wealth"] > 20:
        if _roll(world, _p(world, 0.45, "지력")):
            facts.append("누군가 품속으로 손을 뻗는 낌새를 채고 그 손목을 붙잡았다. 소매치기는 손을 비틀어 빼내고 인파 속으로 사라졌다.")
        else:
            lost = min(p["wealth"], rng.randrange(20, 120))
            p["wealth"] -= lost
            facts.append(f"집에 돌아와서야 전대가 가벼워진 것을 알았다. {lost}전이 사라졌다.")
            world.log_event("theft", [p["id"]], [f"소매치기에게 {lost}전을 잃음"], visibility="private")
    else:
        facts.append("특별한 일 없이 하루의 볕이 기울었다.")
    return result


def rumor(world):
    p = world.player
    p["wealth"] -= 10
    world.advance_parts(1)
    facts = ["주막 구석에 자리를 잡고 탁주 한 사발을 시켰다."]
    text = _hear_news(world, p["location"])
    from engine import economy
    if world.rng.random() < 0.45:
        heard = economy.hear_price_rumor(world, p["location"])
        if heard:
            facts.append(f"장사꾼 차림의 손님이 투덜댔다: {heard}")
    from engine import life
    doc = life.rumor_line(world)
    if doc:
        facts.append(f"구석 자리의 노인이 들려준 말: {doc}")
    from engine import renown
    mine = renown.rumor_line(world, p["location"])  # 싸움터의 이름이 여기까지 닿았다
    if mine:
        facts.append(mine)
    if text:
        facts.append(f"옆자리 사내들이 목소리를 낮추어 주고받는 이야기: {text}")
    else:
        if p["location"] == "takgun" and not world.rel(p["id"], _key_id(world, "zhangfei"))["met"]:
            facts.append("누군가 이 고을의 장씨 집안 사내가 힘이 장사이고 술과 고기를 판다며 수군거렸다.")
        else:
            known = _recent_known(world)
            if known:
                facts.append(f"술꾼들은 요즘 고을이 다 아는 그 일({known[:80]})을 두고 저마다 한마디씩 보탰다. 겁내는 사람, 비웃는 사람, 입을 다무는 사람이 갈렸다.")
            else:
                facts.append("옆자리에서는 누군가 " + world.rng.choice(LOCAL_TALK) + " 한숨을 쉬었다.")
    return {"scene_type": "routine", "facts": facts}


def _key_id(world, key):
    for ch in world.characters.values():
        if ch.get("key") == key:
            return ch["id"]
    return None


def notice(world):
    world.flags["notice_seen"] = True
    world.advance_parts(1)
    lb, zf = _key_id(world, "liubei"), _key_id(world, "zhangfei")
    both = all(world.characters.get(x, {}).get("alive") and world.characters[x].get("location") == "takgun" for x in (lb, zf))
    if not both or world.flags.get("taoyuan_missed"):
        facts = ["성문 앞에 유주 태수 유언의 이름으로 의병을 모은다는 방이 붙어 있고, 그 앞에 사람들이 웅성거리고 있다.",
                 "방을 읽은 젊은이 몇이 서로 눈치를 보다가 관아 쪽으로 걸어갔다."]
        world.add_chronicle("탁현 성문 앞에서 의병 모집 방을 보았다.")
        return {"scene_type": "routine", "facts": facts}
    if "taoyuan" in world.history["fired"]:
        facts = ["성문 앞 방 아래에 탁자가 놓이고, 의병에 들려는 젊은이들이 줄을 서서 이름을 적고 있다.",
                 "귀가 유난히 큰 젊은이가 한 사람 한 사람의 손을 잡아 주고, 그 뒤에서 붉은 얼굴의 장수와 범 수염의 사내가 팔짱을 끼고 지켜보고 있다."]
        world.add_chronicle("탁현 성문 앞에서 의병을 모으는 세 사람을 보았다.")
        return {"scene_type": "first_meeting", "facts": facts, "focus_npc": lb, "also_npc": [zf, _key_id(world, "guanyu")]}
    facts = [
        "성문 앞에 유주 태수 유언의 이름으로 의병을 모은다는 방이 붙어 있고, 그 앞에 사람들이 웅성거리고 있다.",
        "귀가 유난히 큰 젊은이 하나가 방을 끝까지 읽더니 하늘을 올려다보며 길게 탄식했다.",
        "그러자 뒤에서 고리눈에 범 수염을 한 사내가 우레 같은 목소리로 꾸짖었다. 사내대장부가 나라를 위해 힘을 쓸 생각은 않고 어찌 한숨만 쉬느냐고.",
        "두 사람은 서로를 한참 바라보더니, 함께 주막 쪽으로 걸어갔다.",
    ]
    world.log_event("notice", [world.player_id, lb, zf], facts, source="연의")
    world.add_chronicle("탁현 성문 앞에서 의병 모집 방을 보았다. 방 앞에서 두 사내가 만나는 것을 보았다.")
    return {"scene_type": "first_meeting", "facts": facts, "focus_npc": lb, "also_npc": [zf]}


_MONTHS = {2: "두 달", 3: "석 달", 4: "넉 달", 5: "다섯 달", 6: "반년", 7: "일곱 달", 8: "여덟 달", 9: "아홉 달",
           10: "열 달", 11: "열한 달"}


def _span_text(days):
    if days >= 360:
        return f"{days // 360}년" if days % 360 < 30 else f"{days // 360}년 {days % 360 // 30}달"
    if days >= 60:
        return _MONTHS.get(days // 30, f"{days // 30}달")
    if days >= 30:
        return "한 달"
    # 이야기 글에서는 '2일 동안' 대신 '이틀 동안'
    return calendar.days_words(days)


def _interrupted_text(planned, passed, world=None):
    if passed < planned:
        when = f"{_span_text(passed)}째 되던 날" if passed > 1 else "이튿날"  # '하루째 되던 날'은 어색하다
        if world is not None and world.phase == "dead":
            return []  # 숨을 거둔 문장이 뒤따른다 ('3일째 되던 날, 일이 생겼다'가 죽음 앞에 붙지 않게)
        if world is not None and world.flags.get("fell_ill") and not world.visit:
            return [f"{when}이었다."]  # 바로 뒤에 '몸이 이상해졌다. …'가 온다
        if world is not None and world.flags.get("urge_boil"):
            return [f"{when}이었다."]
        if world is not None and world.flags.get("breaking"):
            return [f"{when}, 하던 일을 멈추었다. 바깥이 소란했다."]
        if world is not None and not world.visit:
            return [f"{when}, 일이 생겼다."]
        t = (world.visit or {}).get("type") if world is not None else None
        day_of = {"wedding": "혼례 날이 되었다", "birth": "해산할 때가 되었다", "funeral": "장례를 치를 날이 되었다",
                  "obituary": "부고가 날아들었다", "forced_move": "성 안이 아수라장이 되었다"}.get(t)
        return [f"{when}, {day_of or '누군가 찾아왔다'}."]
    return []


def work(world, days):
    rng = world.rng
    p = world.player
    from engine import economy
    away = p.get("location") != p.get("home")
    estate = p["family_type"] in ("호족", "상인") and not away  # 집안 장원·가게 일: 제 품삯이 아니라 집안 살림이다
    if p["family_type"] == "호족" and away:
        wage = 20 + (p["attributes"]["정치"] + p["attributes"]["통솔"]) // 25  # 객지의 호족 자제에게 장원은 없다 (날품)
    else:
        wage = WORK_WAGE.get(p["family_type"], 20) + (p["attributes"]["정치"] + p["attributes"]["통솔"]) // 25
    # 품삯은 날마다 들어온다 (하루하루의 끼니를 그날 번 돈으로 치른다) — economy.player_daily가 더한다
    p["_daily_income"] = wage * rng.uniform(0.75, 1.15)
    p["_earned_acc"] = 0.0
    mine = _busy_start(world, "일", days)
    passed = pass_days(world, days)
    total = int(p.pop("_earned_acc", 0))
    p.pop("_daily_income", None)
    p["exp"]["노동"] = p["exp"].get("노동", 0) + passed
    p["health"] = clamp(p["health"] - passed // 4, 40, 100)
    head = economy.home_head(world) if estate else None
    if head and total:
        # 호족 자제가 '일'로 반년에 2만 전을 손에 쥐던 것: 부모가 살아 있으면 장원·가게에서 나온 것은 집안 곳간으로 간다
        pocket = total // 10  # 집안 어른이 수고했다며 쥐여 주는 용돈 (손에 몇 해째 한 푼도 없던 것)
        moved = min(total - pocket, p["wealth"])
        p["wealth"] -= moved
        head["wealth"] = head.get("wealth", 0) + moved
        if p.get("_in_keep"):
            p["_to_house"] = p.get("_to_house", 0) + moved
        what = "집안 장원을 돌며 소작인과 곡식을 살폈다" if p["family_type"] == "호족" else "집안 가게에 나가 장사를 거들었다"
        facts = [f"{_span_text(passed)} 동안 {what}. 거둔 것 {total}전어치는 집안 곳간으로 들어갔다."
                 + (f" {josa(head.get('family', {}).get('of_player') or '집안 어른', '이/가')} 수고했다며 {pocket}전을 쥐여 주었다." if pocket else "")]
    else:
        facts = [f"{_span_text(passed)} 동안 일해서 {total}전을 벌었다."]
    if passed >= 10 and not head:
        facts.append("몸은 고되었지만 손에 쥔 돈의 무게가 위안이 되었다.")
    facts += _interrupted_text(days, passed, world)
    boiled = _busy_end(world, facts) if mine else False
    world.log_event("work", [p["id"]], facts[:2], visibility="private")
    from engine import towns
    inc = None if boiled or world.flags.get("busy") or world.visit or passed < days \
        else towns.maybe_start(world, 0.2 if days == 1 else 0.15)  # 일하다 보면 이런저런 일을 겪는다
    if inc:
        facts.append("일을 마치고 돌아오는 길이었다. " + inc)
    return {"scene_type": "time_skip" if days > 1 else "routine", "facts": facts}


def wait(world, days):
    p = world.player
    from engine import economy
    away = p.get("location") != p.get("home")
    wage = 20 if away else WORK_WAGE.get(p["family_type"], 20)  # 객지에서는 집안 일이 없으니 날품을 판다
    from engine import duty
    soldier = duty.is_soldier(world) and not away and not duty.suspended(world)
    if soldier:
        wage = 0  # 병졸은 품을 팔지 않는다. 달마다 관아에서 쌀과 몇 푼이 나온다 (duty.daily)
    p["_daily_income"] = wage * 0.6
    p["_earned_acc"] = 0.0
    mine = False  # 평소처럼 지내는 동안에는 손님을 맞는다 (돌려보내지 않는다)
    money0 = p["wealth"]
    passed = pass_days(world, days)
    earned = int(p.pop("_earned_acc", 0))
    p.pop("_daily_income", None)
    if not p.get("illness"):
        p["health"] = clamp(p["health"] + passed, 0, 100)
    # 상처가 아무는 것은 engine/life.py가 날마다 정한다 (깊은 상처는 오래 가고 후유증이 남을 수 있다)
    head = economy.home_head(world)
    if head and earned:
        moved = min(earned, p["wealth"])
        p["wealth"] -= moved
        head["wealth"] = head.get("wealth", 0) + moved
    if soldier:
        D = duty.ensure(world)
        mate = world.characters[D["mates"][0]]["name"] if D["mates"] else "동료"
        facts = [f"{josa(_span_text(passed), '이/가')} 흘렀다. 사흘에 이틀은 창을 메고 순라를 돌거나 성문을 지키며 지냈다. "
                 f"쉬는 날이면 동료 {josa(mate, '와/과')} 주막 구석에서 탁주를 나누었다.",
                 "끼니는 관아에서 달마다 내주는 쌀과 몇 푼으로 이었다."]
    elif away or not head:
        if away:
            how = "객지에서 날품을 팔며 먹고 자며 지냈다."
        elif p["family_type"] in ("호족", "명문", "상인"):
            how = "이제 집안 살림을 몸소 꾸리며 지냈다."  # 부모를 여읜 호족 자제가 '날품을 팔며' 지내지는 않는다
        else:
            how = "늘 하던 대로 품을 팔고 제 일을 하며 먹고 자며 지냈다."
        facts = [f"{josa(_span_text(passed), '이/가')} 흘렀다. {how}",
                 f"그사이 번 돈은 {earned}전 남짓이다." if not (not away and p["family_type"] in ("호족", "명문", "상인"))
                 else f"그사이 살림에서 남은 돈은 {earned}전 남짓이다."]
        left = p["wealth"] - money0
        if earned >= 50 and left < earned // 2:
            # '756전을 벌었다' 해 놓고 빈손에 굶주리던 것: 번 돈이 어디로 갔는지 말한다
            if p.get("hunger", 0) >= 1:
                facts.append(f"그러나 곡식 값이 하늘 높은 줄 모르고 뛰어, 번 돈은 끼니에 고스란히 들어갔다. 그래도 배를 채우지 못한 날이 많았다. "
                             f"손에 남은 것은 {max(0, p['wealth'])}전뿐이다.")
            else:
                facts.append(f"다만 끼니와 잠자리 값으로 거의 다 나가, 손에 남은 것은 {max(0, p['wealth'])}전 남짓이다.")
    else:
        facts = [f"{josa(_span_text(passed), '이/가')} 흘렀다. 평소처럼 집안일을 거들며 먹고 자며 지냈다.",
                 f"그사이 집안 살림에 보탠 돈은 {earned}전 남짓이다." + (" 그 돈은 집안 어른에게 드렸다." if head and earned else "")]
    facts += _interrupted_text(days, passed, world)
    boiled = _busy_end(world, facts) if mine else False
    world.log_event("wait", [p["id"]], facts[:2], visibility="private")
    if not world.visit and not boiled and not world.flags.get("fell_ill"):  # 몸에 탈이 난 날 장터 구경거리가 끼어들지 않게
        from engine import towns
        inc = towns.maybe_start(world, 0.5)  # 그렇게 지내던 어느 날, 고을에 일이 생긴다
        if inc:
            facts.append("그러던 어느 날이었다. " + inc)
    return {"scene_type": "time_skip", "facts": facts}


def train(world, kind, days):
    rng = world.rng
    p = world.player
    a = p["attributes"]
    planned = days
    mine = _busy_start(world, "무예 수련" if kind == "무예" else "글공부", days)
    days = pass_days(world, days)
    if kind == "무예":
        from engine import urges, growth, arms
        urges.satisfy(world, "martial", days * 6)  # 무예에 미친 마음을 채운다
        growth.mark_martial(world)
        arms.use(world, days / 2)  # 손에 든 무기로 수련한다
    blocks = days // 10
    gained = 0
    main = "무력" if kind == "무예" else "지력"
    side = "통솔" if kind == "무예" else "정치"
    mult = 1.0
    if kind == "무예" and "무예의 천재" in p["traits"]:
        mult *= 2
    if kind == "학문" and "책략가" in p["traits"]:
        mult *= 1.5
    if "근면" in p["traits"]:
        mult *= 1.2
    mult *= p.pop("_train_mult", 1.0)  # 당번 사이사이 짬짬이 한 수련
    if "게으름" in p["traits"]:
        mult *= 0.6
    from engine import growth
    top, top_side = growth.ceiling(p, main), growth.ceiling(p, side)  # 재능의 1.3배까지 (재능을 넘어서는 것은 수련뿐)
    for _ in range(blocks):
        if a[main] < top and rng.random() < 0.45 * (1 - a[main] / (top + 15)) * mult:
            a[main] = min(a[main] + 1, top)
            gained += 1
        if a[side] < top_side and rng.random() < 0.12 * mult:
            a[side] = min(a[side] + 1, top_side)
    p["exp"][kind] = p["exp"].get(kind, 0) + days
    span = "열흘" if days == 10 else "석 달" if days == 90 else "반년" if days == 180 else _span_text(days)
    if kind == "무예":
        feel = ["땀만 잔뜩 흘렸을 뿐, 나아진 것은 잘 모르겠다.",
                "몸이 한결 가벼워지고, 창끝이 전보다 덜 흔들린다.",
                "손에 굳은살이 박이고, 휘두르는 칼에 바람 소리가 실리기 시작했다."]
    else:
        feel = ["글자는 눈에 들어오는데 뜻은 아직 손에 잡히지 않는다.",
                "전에는 막히던 구절이 조금씩 풀리기 시작했다.",
                "책을 덮고 나니 세상 돌아가는 이치가 전과 달리 보인다."]
    level = 0 if gained == 0 else (1 if gained <= 2 else 2)
    facts = [f"{span} 동안 {kind}에 힘을 쏟았다.", feel[level]] + _interrupted_text(planned, days, world)
    if mine:
        _busy_end(world, facts)
    world.log_event("train", [p["id"]], facts[:2], visibility="private")
    return {"scene_type": "time_skip", "facts": facts}


def rest(world):
    p = world.player
    before = p["health"]
    p["health"] = clamp(p["health"] + (4 if p.get("illness") else 12), 0, 100)
    if p.get("illness"):
        p["illness"]["rested"] = world.date + 1  # 누워서 쉬면 그날은 조금 덜 위험하다
    pass_days(world, 1)
    facts = ["하루를 쉬었다."]
    if p.get("illness"):
        from engine import life
        facts.append(f"자리에 누워 땀을 냈다. {life.illness_text(p)}.")
    elif before < 60:
        facts.append("무겁던 몸이 조금 풀렸다.")
    return {"scene_type": "routine", "facts": facts}


# ---------------------------------------------------------------- 군

def military_action(world, aid):
    from engine import military as M
    rng = world.rng
    p = world.player
    facts = []
    if aid.startswith("enlist:"):
        a = M.army(world, int(aid.split(":")[1]))
        M.join(world, p["id"], a["id"], appointer="모병관")
        world.advance_parts(1)
        cmd = world.characters.get(a["commander"])
        facts.append(f"{a['name']}의 모병 장부에 이름을 올렸다. 낡은 창 한 자루와 누빈 옷 한 벌을 받았다. 이제 병졸이다.")
        if cmd:
            world.rel(p["id"], cmd["id"])["met"] = True
        world.add_chronicle(f"{a['name']}에 병졸로 들어갔다.")
        return {"scene_type": "routine", "facts": facts}
    if aid == "band_raise":
        n = min(300, p["wealth"] // 40)
        p["wealth"] -= n * 10
        a = M.new_army(world, f"{p['name']}의 사병", "사병", p["id"], p["location"], n, training=20, morale=55, legal="비공식")
        facts.append(f"돈을 풀어 고을의 장정 {n}명을 모았다. 관직은 없지만, 이제 당신의 말 한마디에 움직이는 군사가 생겼다.")
        facts.append("다만 이들을 먹이고 입히는 데 날마다 돈이 든다.")
        world.add_chronicle(f"사재를 털어 사병 {n}명을 모았다.")
        return {"scene_type": "routine", "facts": facts}
    from engine import intrigue
    if aid.startswith("accuse:") or aid.startswith("mil_slander:"):
        cid = int(aid.split(":")[1])
        t = world.characters[cid]
        false_charge = t.get("faction") != "황건"
        world.advance_parts(1)
        return {"scene_type": "routine", "facts": intrigue.accuse(world, cid, false_charge), "focus_npc": None}
    if aid == "rebel":
        return {"scene_type": "danger_resolved", "facts": intrigue.rebel(world)}
    if aid.startswith("truce:"):
        return {"scene_type": "routine", "facts": intrigue.truce_with_band(world, int(aid.split(":")[1]))}
    a = M.army_of(world, p["id"])
    if aid == "band_disband":
        M.disband(world, a, "주인이 해산함")
        p["army"] = None
        return {"scene_type": "routine", "facts": ["사병들에게 마지막 삯을 쥐여 주고 돌려보냈다."]}
    if aid.startswith("band_join:"):
        host = M.army(world, int(aid.split(":")[1]))
        hc = world.characters.get(host["commander"])
        r = world.rel(hc["id"], p["id"]) if hc else {"affection": 0}
        if hc and (rng.random() < 0.5 + a["troops"] / 600 + r["affection"] / 200):
            host["troops"] += a["troops"]
            a["alive"] = False
            p["army"] = host["id"]
            rank = "군후" if a["troops"] >= 150 else "둔장"
            M.set_rank(world, host["id"], p["id"], rank, appointer=hc["name"])
            p["faction"] = host["faction"]
            facts.append(f"{josa(world.display_name(hc['id']), '이/가')} 데려온 군사를 보고 흡족해하며 당신을 {rank}으로 삼아 그 군사를 그대로 맡겼다.")
            facts.append("관직은 여전히 없다. 그러나 군 안에서는 이제 사람을 부리는 자리다.")
        else:
            a.setdefault("join_refused", {})[str(host["id"])] = world.date
            facts.append("장수는 출신도 모르는 무리를 받을 수 없다며 고개를 저었다.")
        return {"scene_type": "routine", "facts": facts}
    if aid == "mil_drill":
        days = pass_days(world, 3)
        from engine import growth
        growth.mark_martial(world)
        rk = M.rank_of(world, p["id"])
        officer = rk in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군")
        a["training"] = clamp(a["training"] + (3 if a["commander"] == p["id"] else 2 if officer else 1), 0, 100)
        p["exp"]["무예"] = p["exp"].get("무예", 0) + days
        if rng.random() < 0.2:
            from engine import growth
            p["attributes"]["무력"] = max(p["attributes"]["무력"], min(growth.ceiling(p, "무력"), p["attributes"]["무력"] + 1))
        span = calendar.days_words(days)
        if officer:
            n = (a["officers"].get(str(p["id"])) or {}).get("troops") or M.RANK_TROOPS.get(rk, 0)
            facts.append(f"{span} 동안 맡은 군사 {n}명을 조련장에 세워 진을 짜고 풀기를 거듭시켰다. "
                         "둔장과 십장들이 당신의 호령을 받아 아래로 내렸다. 굼뜬 대오는 다시 세웠다.")
        else:
            facts.append(span + " 동안 군영 조련에 땀을 흘렸다." + (" 군사들의 발이 전보다 맞아 들어간다." if a["commander"] == p["id"] else ""))
        return {"scene_type": "routine", "facts": facts}
    if aid in ("mil_report", "mil_bribe"):
        sup = M.superior(world, p["id"])
        if not sup:
            return {"scene_type": "routine", "facts": ["찾아갈 상관이 없다."]}
        p["reported_at"] = world.date
        low = M.rank_of(world, p["id"]) in (None, "병졸", "오장", "십장", "대솔") and (a or {}).get("commander") == sup["id"]
        if low and aid == "mil_report":
            # 병졸은 총대장을 몸소 뵐 수 없다: 군영의 군관에게 아뢰고, 군관이 장부에 적어 올린다
            M.review(world, a["id"])
            facts.append("군영의 군관을 찾아가 그간의 공을 아뢰었다. 군관은 장부를 뒤적이더니 이름 옆에 점 하나를 찍었다. "
                         "'위에 올려 보겠다. 기다려라.'")
            return {"scene_type": "routine", "facts": facts}
        world.rel(p["id"], sup["id"])["met"] = True
        if aid == "mil_bribe":
            p["wealth"] -= 300
            sup["wealth"] += 300
            world.adjust(sup["id"], p["id"], affection=8 if "탐욕" in sup["traits"] else 3, trust=2)
            if "청렴" in sup["traits"] or "강직" in sup["traits"]:
                world.adjust(sup["id"], p["id"], affection=-12, trust=-10)
                facts.append(f"{josa(world.display_name(sup['id']), '은/는')} 예물을 내던지며 크게 꾸짖었다.")
                return {"scene_type": "routine", "facts": facts, "focus_npc": sup["id"]}
            facts.append(f"{josa(world.display_name(sup['id']), '이/가')} 예물을 받아 옆으로 밀어 두었다.")
        total = M.merit_total(world, p["id"])
        own = M.merit_total(world, p["id"], credited=False)
        facts.append(f"{world.display_name(sup['id'])}에게 그간의 공을 아뢰었다.")
        if own > total + 1:
            facts.append("그런데 아뢴 공 가운데 몇몇은 이미 다른 사람의 공으로 올라가 있었다는 말을 들었다.")
        if "오만" in sup["traits"] and aid == "mil_report":
            world.adjust(sup["id"], p["id"], affection=-3)
        M.review(world, a["id"])
        if not world.visit:
            facts.append("상관은 기다리라는 말뿐이었다. 자리가 나야 하고, 공이 더 쌓여야 한다.")
        return {"scene_type": "routine", "facts": facts, "focus_npc": sup["id"]}
    if aid == "mil_scout":
        pass_days(world, 2)
        foes = [x for x in world.armies if x["alive"] and x["location"] == a["location"] and x["faction"] != a["faction"]]
        if rng.random() < 0.25 * (1 - p["attributes"]["무력"] / 150):
            _hurt = rng.randrange(10, 25)
            p["health"] = clamp(p["health"] - _hurt, 0, 100)
            p["injuries"].append("화살에 스친 상처")
            A.change_current(p["appearance"], "injuries", list(p["injuries"]), "정찰 중 화살", world.date_text(False))
            facts.append("적의 척후에게 들켜 화살 세례를 받으며 돌아왔다.")
        if foes:
            f = foes[0]
            M.add_merit(world, p["id"], 1, "적진을 정찰함")
            facts.append(f"적진을 살펴 {f['name']}의 병력이 대략 {round(f['troops'], -2) or f['troops']}명, 사기가 {'높다' if f['morale'] > 60 else '흔들린다'}는 것을 알아 왔다.")
        else:
            facts.append("이틀을 돌아다녔지만 적의 그림자도 보지 못했다.")
        return {"scene_type": "routine", "facts": facts}
    if aid == "mil_desert":
        sup = M.superior(world, p["id"])
        caught = rng.random() < 0.35
        M.leave(world, p["id"], "탈영")
        world.flags["deserted_at"] = world.date
        # 버린 군과 그 주인은 탈영병을 기억한다: 세 해 동안 그 군의 모병에 다시 들 수 없고, 그 군주에게 장수로 써 달라 청할 수 없다
        p["deserted_from"] = {"army": a["id"], "cmd": a.get("commander"), "faction": a.get("faction"), "date": world.date}
        p["faction"] = None
        if p.get("location") is None:
            p["location"] = a["location"] or p.get("home")
        if caught:
            dmg = rng.randrange(20, 40)
            p["health"] = clamp(p["health"] - dmg, 1, 100)
            p["injuries"].append("곤장 자국")
            A.change_current(p["appearance"], "injuries", list(p["injuries"]), "탈영하다 붙잡혀 곤장을 맞음", world.date_text(False))
            facts.append("군영 울타리를 넘다 순라에게 붙잡혔다. 곤장을 맞고 군에서 쫓겨났다.")
            world.add_chronicle("탈영하다 붙잡혀 곤장을 맞고 쫓겨났다.")
        else:
            facts.append("어둠을 틈타 군영을 빠져나왔다. 이제 탈영병이다. 아는 얼굴을 만나지 않기를 바랄 뿐이다.")
            world.add_chronicle("군에서 탈영했다.")
        if sup:
            world.adjust(sup["id"], p["id"], trust=-40, resentment=20)
        world.log_event("desertion", [p["id"]], ["플레이어가 탈영했다" + (" (붙잡힘)" if caught else "")], visibility="private")
        return {"scene_type": "routine", "facts": facts}
    if aid == "mil_wait":
        days = pass_days(world, 10)
        # 여덟 달 내내 '10일 동안 군영에서 명령을 기다렸다'만 되풀이되지 않게, 그 열흘 동안의 군영살이를 한 줄 붙인다
        season = calendar.season(world.date)
        camp = ["성벽 위에서 돌아가며 보초를 서고, 밤이면 화톳불 곁에서 쪽잠을 잤다.",
                "창날을 갈고 해진 갑옷 끈을 고쳐 매며 하루하루를 보냈다.",
                "군량 수레를 지키러 성 밖 둔전에 나가 있다가 돌아왔다.",
                "십장의 호령에 맞춰 아침마다 진법을 익히고, 오후에는 성벽의 무너진 곳에 흙을 져 날랐다.",
                "고참들은 노름판을 벌이고, 신참들은 고향 이야기로 밤을 새웠다."]
        if season == "겨울":
            camp.append("손이 곱아 창 자루가 손바닥에 들러붙었다. 땔감을 구하러 나가는 것이 일이었다.")
        elif season == "여름":
            camp.append("한낮의 뙤약볕 아래 갑옷 속이 찜통 같았다. 물 긷는 줄이 길었다.")
        cmdr = world.characters.get(a.get("commander")) if a.get("commander") else None
        M.ensure_comrades(world)  # 예전 저장본에도 전우가 생긴다
        line = M.comrade_line(world) or world.rng.choice(camp)
        if days >= 10 and cmdr and cmdr["id"] != p["id"] and world.rng.random() < 0.3:
            line = f"{josa(world.display_name(cmdr['id']), '은/는')} 아직 움직일 뜻이 없는 듯, 군영에는 출정 명령이 내려오지 않았다. " + line
        facts.append(f"{_span_text(days)} 동안 군영에서 명령을 기다렸다." + (" 그사이 일이 생겼다." if days < 10 else f" {line}"))
        return {"scene_type": "time_skip", "facts": facts}
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


# ---------------------------------------------------------------- 대화

LOW_OFFICES = ("gongjo", "jubu", "jongsa", "hyeonwi", "gunri", "dunjang", "gunhu", "uibyeongsu", "geosu",
               "cheongong", "jigong", "ingong")
FAMILY_STANDING = {"고아": 0, "농민": 1, "군인": 1, "상인": 1, "호족": 2, "명문": 2}


def standing(world, c):
    """그 시대 사람들 눈에 비친 신분의 높낮이 (0 떠돌이 ~ 4 고관). 말을 섞을 수 있는 사이인지 가늠하는 데 쓴다."""
    o = c.get("office")
    if o and o.get("pos"):
        return 2 if o["pos"] in LOW_OFFICES else 4
    if c.get("role") == "현리":
        return 1  # 아전은 백성의 일을 보는 사람이다
    s = FAMILY_STANDING.get(c.get("family_type"), 1)
    if c["id"] == world.player_id:
        from engine import military as M, renown
        if M.rank_of(world, c["id"]) in ("장수", "편장군", "중랑장", "교위", "군사마", "군후"):
            s += 1
        if renown.look_bonus(world, c.get("location")) >= 1.2:
            s += 1  # 이름이 난 사람이면 귀한 이도 한 번쯤은 돌아본다
        return s
    if c.get("historical") and c.get("family_type") == "명문" and "몰락" not in (c.get("status") or ""):
        s = 3  # 이름난 집안의 귀공자·명사 (원소 같은). 돗자리 짜는 유비처럼 몰락한 집안은 아니다
    if any(k in (c.get("title") or "") + (c.get("status") or "") for k in ("대신", "관리", "귀공자", "외척", "태수", "장군", "상서", "중랑장")):
        s = max(s, 3)  # 겉으로 보아도 벼슬아치·귀인이다
    return s


def talk_gated(world, npc):
    """신분 차이가 커서 함부로 말을 붙일 수 없는 사람인가."""
    p = world.player
    r = world.rel(p["id"], npc["id"])
    rb = world.rel(npc["id"], p["id"])
    from engine import bonds
    if bonds.has(world, npc["id"], good=True):
        return False  # 함께 싸웠거나 인연이 있는 사람: 종자가 막아서지 않는다
    if npc.get("family", {}).get("of_player") or r.get("talk_ok") or rb["affection"] >= 20 \
            or any(t in (r.get("types") or []) for t in ("가족", "벗", "이웃", "친구", "부부")):
        return False
    if npc.get("army") and npc["army"] == p.get("army"):
        from engine import military as M
        a = M.army(world, npc["army"])
        if not a or a["commander"] != npc["id"]:
            return False  # 같은 군의 동료·장교에게는 말을 붙일 수 있다 (총대장은 예외)
        if M.rank_of(world, p["id"]) not in (None, "병졸", "오장", "십장", "대솔"):
            return False  # 총대장이라도 제 군의 장교(둔장·군후·군사마…)는 막사로 찾아가 뵐 수 있다 (군사마가 종자에게 막히고 구경꾼이 킥킥거리던 것)
    return standing(world, npc) - standing(world, p) >= 2


def talk_accept_odds(world, npc):
    tr = npc.get("traits") or []
    gap = standing(world, npc) - standing(world, world.player)
    odds = 0.1 + (npc["personality"]["사교"] - 50) / 250 - 0.1 * (gap - 2)
    odds += 0.3 if any(t in tr for t in ("인덕", "관대", "의협심", "인재애")) else 0
    odds += 0.15 if "호탕" in tr else 0
    odds -= 0.2 if any(t in tr for t in ("오만", "명망")) else 0
    from engine import renown
    odds += min(0.3, renown.look_bonus(world, world.player.get("location")) * 0.1)
    return clamp(odds, 0.02, 0.8)


def start_talk(world, npc_id):
    npc = world.characters[npc_id]
    if talk_gated(world, npc):
        return _approach_noble(world, npc)
    from engine import aftermath
    if aftermath.avoids_player(world, npc) or world.rel(npc_id, world.player_id)["fear"] >= 60:
        # 당신에게 몹쓸 일을 당한 사람(또는 몹시 두려워하는 사람)은 말을 섞지 않는다
        name = world.display_name(npc_id)
        return {"scene_type": "routine", "focus_npc": npc_id,
                "facts": [f"{name}에게 다가가자, {josa(name, '은/는')} 당신의 얼굴을 보는 순간 몸이 굳었다. "
                          "입술만 달싹이다가 아무 말도 못 하고 몸을 돌려 달아났다. 뒤에서 무슨 일이냐는 듯 사람들이 쳐다보았다."]}
    r = world.rel(world.player_id, npc_id)
    first = not r["met"]
    r["met"] = True
    world.rel(npc_id, world.player_id)["met"] = True
    world.talking_to = npc_id
    intro = world.introduce(npc_id)  # 아는 사이지만 이야기에는 처음 나오는 고향 사람
    facts = ([intro] if intro else []) + [f"{world.display_name(npc_id)}에게 다가가 말을 걸었다."]
    from engine import bonds
    knew = bonds.recall(world, npc_id)  # 예전에 엮인 이름난 사람이 알아본다
    if knew:
        facts.append(knew)
    from engine import crime_b
    facts += crime_b.talk_lines(world, npc)
    return {"scene_type": "first_meeting" if first else "conversation", "facts": facts, "focus_npc": npc_id}


def _approach_noble(world, npc):
    """평민이 귀한 사람에게 함부로 다가가면: 종자가 막거나, 눈길도 주지 않거나, 관아를 통하라 한다.
    사람됨에 따라 드물게 받아 주기도 한다 (유비·조조처럼 사람을 아끼는 이)."""
    p = world.player
    rng = world.rng
    name = world.display_name(npc["id"])
    r = world.rel(p["id"], npc["id"])
    world.advance_parts(1)
    tr = npc.get("traits") or []
    if rng.random() < talk_accept_odds(world, npc):
        r.update({"met": True, "talk_ok": True})
        world.rel(npc["id"], p["id"])["met"] = True
        from engine import bonds
        bonds.add(world, npc["id"], "talked", "길에서 신분을 넘어 말을 붙였는데 그가 받아 주었다")
        world.talking_to = npc["id"]
        facts = [f"{name}에게 다가가자 따르던 종자가 앞을 막아섰다. 그런데 {josa(name, '이/가')} 손을 들어 종자를 물렸다. '무슨 일인가.'"]
        if "인덕" in tr or "관대" in tr:
            facts.append("신분을 따지지 않고 사람을 대하는 눈치였다.")
        elif "인재애" in tr:
            facts.append("잠깐 쓸 만한 사람인지 가늠해 보는 눈빛이었다.")
        return {"scene_type": "first_meeting" if not r.get("seen") else "conversation", "facts": facts, "focus_npc": npc["id"]}
    r["snubbed"] = world.date
    r["snubs"] = r.get("snubs", 0) + 1
    if npc.get("office") and npc["office"].get("pos") not in LOW_OFFICES and not npc.get("historical"):
        text = f"{josa(name, '은/는')} 이쪽을 힐끗 보더니, 볼일이 있으면 관아의 아전을 통하라며 손을 내저었다. 곁의 아전이 당신을 밀어냈다."
    elif "오만" in tr or "명망" in tr:
        text = (f"가까이 가기도 전에 따르던 종자가 앞을 가로막았다. '어디서 감히 길을 막느냐!' "
                f"{josa(name, '은/는')} 눈길 한 번 주지 않고 지나갔다. 구경하던 사람들이 킥킥거렸다.")
    else:
        text = (f"가까이 가기도 전에 따르던 종자가 팔을 들어 막아섰다. {josa(name, '은/는')} 이쪽을 힐끗 보았을 뿐 "
                "걸음을 멈추지 않았다. 신분이 다른 사람에게 길에서 말을 붙인다는 것이 애초에 무리였다.")
    return {"scene_type": "routine", "facts": [text], "focus_npc": npc["id"]}


def _charm_p(world, npc, base=0.35):
    r_np = world.rel(npc["id"], world.player_id)
    p = base + (world.player["attributes"]["매력"] - 50) / 200 + r_np["affection"] / 250
    if npc["personality"]["사교"] > 60:
        p += 0.08
    if "의심병" in npc["traits"] or "과묵" in npc["traits"]:
        p -= 0.1
    return clamp(p, 0.05, 0.95)


def _bio_pool(world, npc):
    """그 사람의 나이·성별·처지에 맞는 사연만 (스무 살 아우가 '아내를 잃고 자식을 키웠다'고 하지 않게)."""
    age = world.age_of(npc["id"])
    fam = npc.get("family", {}).get("of_player")
    # 점검: 호족 집안 아버지가 '빚에 쪼들려 밤잠을 설친다'고 하던 것 — 넉넉한 집안·글 아는 집안에는 맞지 않는 사연을 뺀다
    rich = npc.get("family_type") in ("호족", "명문") or npc.get("wealth", 0) >= 5000
    lettered = npc.get("family_type") in ("명문", "호족") or npc.get("attributes", {}).get("지력", 0) >= 70
    out = ["언젠가 낙양 구경을 하는 것이 소원이다", "태평도의 부적 물로 병을 고쳤다고 믿는다"]
    if not lettered:
        out.append("글을 몰라 늘 손해를 본다고 투덜댄다")
    if rich:
        out += ["난리가 나면 곳간부터 털릴까 봐 밤잠을 설친다", "소작인들 눈빛이 예전 같지 않다고 걱정한다"]
    if fam in ("아버지", "어머니", "할아버지", "할머니"):
        out += ["젊어서 고생해 일군 살림을 자식 대에 지킬 수 있을지 그것만 걱정이다", "자식 혼사 이야기만 나오면 말이 길어진다"]
    if not fam:
        out.append("이 고을 호족 집안과 먼 친척이라고 자랑한다")
        if not world.who(npc["id"]):  # 어릴 적부터 알던 고향 이웃이 '다른 고을에서 흘러왔다'고 하지 않게
            out.append("고향은 다른 고을인데 난리를 피해 흘러왔다")
    if age >= 20 and not rich:
        out.append("빚에 쪼들려 밤잠을 설친다")
    if age >= 30 and not fam:
        out.append("젊었을 적 협객 흉내를 내다 관아에 끌려간 적이 있다")
    if age >= 35 and not fam and not npc.get("spouse"):
        out.append("젊어서 아내를 잃고 홀로 자식을 키웠다" if npc["gender"] == "male" else "젊어서 남편을 잃고 홀로 자식을 키웠다")
    if age >= 38 and not fam:
        out.append("아들이 관군에 끌려가 소식이 없다")
    if fam and age < 18:
        out += ["형제들과 함께 자라 집 밖 세상을 아직 잘 모른다", "손위 형제를 졸졸 따라다니며 흉내를 낸다"]
    elif fam and age < 25:
        out += ["형제들과 함께 자라 집 밖 세상을 아직 잘 모른다", "장가들 날만 손꼽아 기다린다" if npc["gender"] == "male" else "혼처 이야기가 나올 때마다 얼굴을 붉힌다"]
    return out


def _ensure_bio(world, npc):
    bio = npc.get("bio") or ""
    if bio and not npc.get("historical"):
        # 예전에 나이·처지와 맞지 않게 붙은 사연은 다시 짓는다
        pool = _bio_pool(world, npc)
        if any(s in bio and s not in pool for s in BIO_SNIPPETS):
            npc["bio"] = ""
    if not npc.get("bio"):
        bits = world.rng.sample(_bio_pool(world, npc), 2)
        npc["bio"] = f"{npc.get('occupation') or npc.get('role') or '이 고을 사람'}. " + ", ".join(bits) + "."
    return npc["bio"]


def _follow_up(world, npc, r_pn):
    """지난번에 나눈 이야기가 다음 만남에 이어진다 (이레 넘게 지났을 때, 한 번만)."""
    lt = r_pn.get("last_talk")
    if not lt or world.date - lt["date"] < 7 or lt.get("followed"):
        return None
    lt["followed"] = True
    name = world.display_name(npc["id"])
    if lt.get("kind") == "c_gift":
        return f"{josa(name, '은/는')} 지난번 보태 준 돈 덕에 한숨 돌렸다며 몇 번이고 고맙다고 했다."
    w = lt.get("worry")
    if w == "poor":
        better = npc.get("wealth", 0) > lt.get("wealth", 0) * 1.3 and not npc.get("need")
        return (f"지난번 들은 살림 걱정을 물었더니, {josa(name, '은/는')} 그럭저럭 고비는 넘겼다며 웃었다." if better else
                f"지난번 들은 살림 걱정을 물었더니, {josa(name, '은/는')} 고개를 저었다. 나아진 것이 없다고, 땅을 내놓을까 생각 중이라고.")
    if w == "sick":
        healed = not npc.get("illness") and not any(c.get("illness") for c in world.characters.values()
                                                    if c["alive"] and "가족" in (world.rel(npc["id"], c["id"]).get("types") or []))
        return (f"앓던 식구 일을 물었더니 {josa(name, '은/는')} 이제 자리를 털고 일어났다며 낯빛이 밝았다." if healed else
                f"앓던 식구 일을 물었더니 {josa(name, '은/는')} 대답 대신 한숨을 쉬었다. 아직 차도가 없다고.")
    if w == "yellow" or lt.get("kind") == "c_yt_talk":
        if npc.get("faction") == "황건":
            return f"{josa(name, '은/는')} 지난번 이야기는 꺼내지 않았다. 다만 품속에 누런 천 자락이 언뜻 보였다."
        return f"{josa(name, '은/는')} 지난번 당신이 한 말을 곱씹어 보았다고 했다. 그 무리와는 거리를 두고 있다고."
    if lt.get("kind") == "c_self":
        return f"{josa(name, '은/는')} 지난번 털어놓은 제 이야기를 기억하느냐며, 그 뒤로 있었던 일을 덧붙였다."
    if lt.get("kind") == "c_work":
        return f"{josa(name, '은/는')} 지난번 일을 거들어 준 것을 잊지 않고 있었다."
    return None


def _worry(world, npc, r_np):
    """그 사람이 지금 무엇을 걱정하나 — 숫자 대신 처지에서 나온 한마디. 믿음이 얕으면 말을 아낀다."""
    from engine.simulation import LIVING_COST
    from engine import calendar as C
    name = world.display_name(npc["id"])
    p = world.player
    if r_np["trust"] < 0:
        return [f"{josa(name, '은/는')} 별일 없다며 말을 돌렸다. 속을 보일 사이는 아닌 모양이다."]
    if npc.get("historical"):
        return [f"{josa(name, '은/는')} 세상 형편 이야기를 몇 마디 하고는, 제 속은 내보이지 않았다."]
    sick_kin = [c for c in world.characters.values() if c["alive"] and c.get("illness") and c["id"] != npc["id"]
                and "가족" in (world.rel(npc["id"], c["id"]).get("types") or [])]
    if npc.get("illness"):
        world.flags["worry"] = {"npc": npc["id"], "kind": "sick"}
        return [f"{josa(name, '은/는')} 기침을 참으며 말했다. 몸이 영 낫지를 않는다고, 의원에게 보일 돈이 없다고."]
    if sick_kin:
        world.flags["worry"] = {"npc": npc["id"], "kind": "sick"}
        return [f"{josa(name, '은/는')} 한숨부터 쉬었다. 집에 앓아누운 식구가 있는데 약값을 댈 길이 없다고."]
    if npc.get("faction") == "황건" or (npc.get("drive") == "신앙" and C.to_ord(184, 1, 1) <= world.date <= C.to_ord(184, 12, 30)):
        world.flags["worry"] = {"npc": npc["id"], "kind": "yellow"}
        if r_np["trust"] >= 20:
            return [f"{josa(name, '은/는')} 목소리를 낮추었다. '이 세상은 틀렸네. 관리는 뜯어 가고, 하늘은 비를 안 내리고. "
                    "대현량사께서 새 하늘을 여신다는데…' 눈빛이 이상하게 번들거렸다."]
        return [f"{josa(name, '은/는')} 세상이 곧 뒤집힐 거라는 말만 알쏭달쏭하게 하고 입을 다물었다."]
    if npc.get("need") or npc.get("poor_days", 0) > 10 or npc.get("wealth", 0) < LIVING_COST.get(npc.get("family_type"), 15) * 5:
        world.flags["worry"] = {"npc": npc["id"], "kind": "poor"}
        why = npc.get("need") or "올봄 씨앗값을 못 대서"
        return [f"{josa(name, '은/는')} 쓴웃음을 지었다. {why} 살림이 기울었다고, 이러다 땅을 팔게 생겼다고."]
    if world.date >= C.to_ord(184, 2, 5) and world.date <= C.to_ord(185, 3, 1):
        return [f"{josa(name, '은/는')} 황건 무리가 이리로 몰려올까 봐 밤잠을 설친다고 했다. 피난 짐을 싸 둔 집도 있다고."]
    if 16 <= world.age_of(npc["id"]) <= 26 and not npc.get("spouse"):
        return [f"{josa(name, '은/는')} 혼처 이야기가 나올 때마다 집에서 들볶인다며 웃었다."]
    return [f"{josa(name, '은/는')} 올해 소출이 어떨지, 세금이 또 오를지 그런 걱정뿐이라고 했다."]


_BIO_YEAR = None


def _bio_year(key):
    """그 역사 인물의 해설이 몇 년 무렵 처지로 적혔는가 (figures189·193·201·209). 184년 자료면 0."""
    global _BIO_YEAR
    if _BIO_YEAR is None:
        from data.historical import HISTORICAL_FIGURES
        from data.figures201 import LATE_201
        from data.figures209 import LATE_209
        _BIO_YEAR = {h["key"]: h.get("bio_year", 0) for h in HISTORICAL_FIGURES}
        _BIO_YEAR.update({h["key"]: 201 for h in LATE_201})
        _BIO_YEAR.update({h["key"]: 209 for h in LATE_209})
    return _BIO_YEAR.get(key, 0)


def _historical_self(world, npc):
    """역사 인물이 스스로 털어놓는 제 이야기. 해설이 훗날 처지로 적혔으면 (점검: 184년의 황충이
    '유비에게 간다. 정군산에서 하후연을 벤다'고, 곽도가 '원소의 모사. 원담을 받든다'고 하던 것) 고향과 지금 하는 일만."""
    year = calendar.from_ord(world.date)[0]
    if year >= _bio_year(npc.get("key")):
        return _spoken_bio(npc.get("bio"))
    first = (npc.get("bio") or "").split(". ")[0].strip().rstrip(".")
    out = []
    if first.endswith("사람") and len(first) <= 12:
        out.append(f"{first}이라고 했다.")
    occ = npc.get("occupation")
    if occ and occ not in ("젊은이", "소년", "아이", "사내") and world.age_of(npc["id"]) >= 15:
        out.append(f"지금은 {josa(occ, '으로/로')} 지낸다고 했다.")
    return " ".join(out)


def _spoken_bio(bio):
    """역사 인물의 해설문(정사·연의 출처, '이 게임에서는', 훗날의 일)을 빼고, 그 사람이 스스로 말할 수 있는 것만 남긴다."""
    import re
    text = re.sub(r"\([^)]*(정사|연의|추정|기록|게임|설)[^)]*\)", "", bio or "")
    out = []
    for s in re.split(r"(?<=[.다])\s+", text):
        s = s.strip()
        if not s:
            continue
        if re.search(r"기록|게임|정사|연의|추정|설도 있다|훗날|나중에|뒤에 |\d{3}년|그려진다|전한다|이라 한다|라고 한다", s):
            continue
        out.append(s)
    return " ".join(out)


def resolve_conversation(world, action_id):
    rng = world.rng
    p = world.player
    npc = world.characters[world.talking_to]
    nid = npc["id"]
    r_pn = world.rel(p["id"], nid)
    u = r_pn.get("used_today") or {}
    if u.get("date") != world.date:
        u = {"date": world.date, "ids": []}
    u["ids"].append(action_id)
    r_pn["used_today"] = u
    r_np = world.rel(nid, p["id"])
    name = world.display_name(nid)
    facts = []
    scene = "conversation"

    if action_id == "c_greet":
        if not r_pn["knows_name"]:
            if r_np["trust"] >= -10 and not ("의심병" in npc["traits"] and rng.random() < 0.5):
                r_pn["knows_name"] = True
                intro = f"상대가 스스로를 {josa(npc['name'], '이라고/라고')} 밝혔다."
                if npc.get("courtesy"):
                    intro += f" 자(字)는 {josa(npc['courtesy'], '이라고/라고')} 했다."
                facts.append(intro)
                world.adjust(nid, p["id"], affection=rng.randrange(1, 5), trust=2)
                _set_expr(npc, "경계를 조금 푼 얼굴", world, "인사를 나눔")
            else:
                facts.append("상대는 경계하는 눈빛으로 이름을 얼버무렸다.")
                _set_expr(npc, "경계하는 얼굴", world, "낯선 사람이 이름을 물음")
        else:
            world.adjust(nid, p["id"], affection=2)
            facts.append(f"{josa(name, '와/과')} 근황을 주고받았다.")
            follow = _follow_up(world, npc, r_pn)  # 지난번에 나눈 이야기가 이어진다
            if follow:
                facts.append(follow)
            same_side = npc.get("faction") and npc.get("faction") == p.get("faction")
            if npc.get("goals") and (r_np["trust"] >= 40 or (same_side and r_np["trust"] >= 20)):
                # 품은 뜻은 믿는 사람에게만 비친다 (처음 본 사람에게 속을 털어놓지 않는다)
                facts.append(f"말끝에 품은 뜻이 은근히 비쳤다. 가슴에 품은 것은 이런 것이었다: {npc['goals'][0]}")
    elif action_id == "c_worry":
        facts += _worry(world, npc, r_np)
    elif action_id == "c_yt_talk":
        world.flags.pop("worry", None)
        if rng.random() < 0.25 + p["attributes"]["매력"] / 250 + r_np["trust"] / 200:
            npc["drive"] = "평온"
            if npc.get("faction") == "황건":
                npc["faction"] = None
            world.adjust(nid, p["id"], trust=6, affection=4)
            facts.append(f"{josa(name, '은/는')} 한참 말이 없다가 고개를 끄덕였다. '…자네 말이 옳을지도 모르지. 식구들 생각을 해야겠네.'")
        else:
            world.adjust(nid, p["id"], trust=-4)
            facts.append(f"{josa(name, '은/는')} 쓴웃음을 지었다. '배부른 소리. 굶어 본 적 없는 사람은 모르네.' 말이 통하지 않았다.")
    elif action_id == "c_news":
        if r_np["trust"] < -20:
            facts.append(f"{josa(name, '은/는')} 들은 게 없다며 입을 다물었다.")
        else:
            text = _hear_news(world, p["location"], teller=name, exclude=nid)
            if text:
                facts.append(f"{josa(name, '이/가')} 들려준 이야기: {text}")
            else:
                # 새 소식이 없어도 '들은 게 없다'로 끝내지 않는다 (AI 판: 봉기 소식이 관아 앞에 퍼진 날
                # 주막 여주인이 '거록이니 뭐니 하는 얘기는 들어본 적도 없소'라 하던 것). 고을이 다 아는 소식을 제 말로 곱씹는다.
                known = _recent_known(world)
                if known:
                    facts.append(f"{josa(name, '은/는')} 새로 보탤 소식은 없다면서도, 요즘 고을이 다 아는 그 일({known[:80]})을 "
                                 "제 처지에 빗대어 한참 곱씹었다. 걱정인지 원망인지 모를 말이 이어졌다.")
                else:
                    # 같은 날 두 사람이 똑같은 살림 이야기를 하지 않게 (점검: 밤에 파재와 어머니가 같은 말을 했다)
                    used = world.flags.setdefault("local_talk_used", [])
                    opts = [t for t in LOCAL_TALK if t not in used] or list(LOCAL_TALK)
                    pick = world.rng.choice(opts)
                    world.flags["local_talk_used"] = (used + [pick])[-4:]
                    facts.append(f"{josa(name, '은/는')} 큰 소식은 없다고 했다. 대신 {pick} 고을 살림 걱정을 한참 늘어놓았다.")
    elif action_id == "c_self":
        if r_np["trust"] >= 10 or _roll(world, _charm_p(world, npc)):
            bio = _historical_self(world, npc) if npc.get("historical") else _ensure_bio(world, npc)
            import re as _re
            # '이웃. 아들이 관군에…'처럼 앞에 붙은 신분 꼬리표를 떼고 이야기만 (점검: '털어놓았다: 이웃.'이 어색했다)
            if bio and not npc.get("historical"):
                # 지어낸 사연은 '신분. 사연, 사연.' 꼴이다. 신분 꼬리표를 떼고 사연을 한 문장씩 끊는다
                # (점검: '털어놓았다. 집안 살림을 꾸리는 아낙. 밤잠을 설친다, 말이 길어진다.'가 어색했다)
                body = bio.split(". ", 1)[1] if ". " in bio else bio
                bio = " ".join(b.strip().rstrip(".") + "." for b in body.split(", ") if b.strip())
            facts.append(f"{josa(name, '이/가')} 자기 이야기를 털어놓았다. {bio}" if bio else
                         f"{josa(name, '이/가')} 고향과 집안 이야기를 조금 들려주었다.")
            world.adjust(nid, p["id"], trust=3, affection=2)
            _set_expr(npc, "먼 곳을 보는 듯한 얼굴", world, "제 이야기를 털어놓음")
        else:
            facts.append(f"{josa(name, '은/는')} 별것 없는 인생이라며 화제를 돌렸다.")
    elif action_id == "c_work":
        if "가족" in r_pn["types"]:
            world.advance_parts(1)
            world.adjust(nid, p["id"], affection=4)
            facts.append("반나절 동안 집안일을 거들었다. 식구의 얼굴이 조금 밝아졌다.")
        elif npc.get("role") in ("주막 주인", "상인", "현리") and _roll(world, _charm_p(world, npc, 0.4)):
            pay = rng.randrange(50, 200)
            p["wealth"] += pay
            world.advance_parts(2)
            world.adjust(nid, p["id"], affection=2, trust=3)
            facts.append(f"{josa(name, '이/가')} 맡긴 잔일을 해 주고 {pay}전을 받았다.")
        else:
            facts.append(f"{josa(name, '은/는')} 지금은 맡길 일이 없다고 고개를 저었다.")
    elif action_id == "c_collect":
        debt = next((d for d in world.debts if d["borrower"] == nid and d["lender"] == p["id"]), None)
        if not debt:
            facts.append(f"{josa(name, '은/는')} 무슨 빚 말이냐며 어리둥절해했다.")
        elif npc["wealth"] >= debt["amount"] and (npc["personality"]["도덕"] >= 40 or r_np["fear"] >= 20):
            npc["wealth"] -= debt["amount"]
            p["wealth"] += debt["amount"]
            world.debts.remove(debt)
            world.adjust(nid, p["id"], affection=-2)
            facts.append(f"{josa(name, '은/는')} 머쓱한 얼굴로 {debt['amount']}전을 내밀었다.")
        elif npc["wealth"] >= debt["amount"] // 2:
            part = debt["amount"] // 2
            npc["wealth"] -= part
            p["wealth"] += part
            debt["amount"] -= part
            world.adjust(nid, p["id"], affection=-4)
            facts.append(f"{josa(name, '은/는')} 지금은 이것뿐이라며 {part}전만 내밀었다. 나머지는 조금만 더 기다려 달라고 했다.")
        else:
            world.adjust(nid, p["id"], affection=-6, resentment=4)
            facts.append(f"{josa(name, '은/는')} 빈 전대를 뒤집어 보이며, 사정이 나아지면 꼭 갚겠다고 했다.")
    elif action_id == "c_discord":
        from engine import intrigue
        facts += intrigue.sow_discord(world, nid)
    elif action_id in ("c_read", "c_charm"):
        from engine import talents
        facts += talents.converse(world, action_id, npc)
    elif action_id.startswith("c_sec_"):
        from engine import secrets
        facts += secrets.resolve(world, action_id, npc)
        if action_id == "c_sec_keep":
            scene = "routine"
    elif action_id in ("c_court", "c_propose", "c_heal", "c_ogumhui", "c_spouse"):
        from engine import life
        facts += life.converse(world, action_id, npc)
        if action_id == "c_heal":
            scene = "visit"
    elif action_id == "c_flatter":
        bonus = 0.25 if "오만" in npc["traits"] else 0.0
        if "강직" in npc["traits"] or "청렴" in npc["traits"]:
            bonus -= 0.2
        if _roll(world, clamp(_charm_p(world, npc) + bonus, 0.05, 0.95)):
            world.adjust(nid, p["id"], affection=rng.randrange(3, 7))
            facts.append(f"{name}의 입가가 누그러졌다. 칭찬이 싫지 않은 눈치다.")
            _set_expr(npc, "흡족한 얼굴", world, "칭찬을 들음")
        else:
            world.adjust(nid, p["id"], affection=-3, trust=-2)
            facts.append(f"{josa(name, '은/는')} 속 보이는 말이라며 코웃음을 쳤다.")
            _set_expr(npc, "못마땅한 얼굴", world, "속 보이는 아첨")
    elif action_id == "c_gift":
        p["wealth"] -= 100
        from engine import bonds
        bonds.add(world, nid, "gift", "어려울 때 돈을 보탠 일이 있다")
        greedy = "탐욕" in npc["traits"]
        if "청렴" in npc["traits"] or "강직" in npc["traits"]:
            world.adjust(nid, p["id"], affection=-4, respect=-3)
            facts.append(f"{josa(name, '은/는')} 돈을 받지 않고 밀어냈다. 불쾌한 기색이 역력했다.")
            p["wealth"] += 100
        else:
            world.adjust(nid, p["id"], affection=8 if greedy else 4, trust=2)
            facts.append(f"{josa(name, '이/가')} 돈을 받아 품에 넣었다.")
    elif action_id == "c_provoke" and _above(world, npc):
        # 윗사람과는 맨주먹이 오가지 않는다 (군주 유비가 제 병졸과 주먹다짐 끝에 사람을 죽이던 것)
        above = _above(world, npc)
        world.adjust(nid, p["id"], affection=-12, respect=-8, trust=-10, resentment=6)
        world.talking_to = None
        if above == "superior":
            from engine import military as M
            a = M.army_of(world, p["id"])
            facts.append(f"{name}에게 언성을 높여 대들었다. 둘러선 사람들의 얼굴이 굳었다.")
            harsh = any(t in npc["traits"] for t in ("잔혹", "오만", "엄격", "강직"))
            if npc.get("key") == "liubei" or ("인자" in npc["traits"] and not harsh):
                facts.append(f"{josa(name, '은/는')} 한참을 말없이 바라보다가 낮게 말했다. '오늘 일은 못 들은 것으로 하겠다. 물러가라.' "
                             "곁의 장수 하나가 당신의 팔을 잡아끌어 내보냈다. 등 뒤로 쏟아지는 눈길이 따가웠다.")
            else:
                hits = 30 if harsh else 20
                p["health"] = clamp(p["health"] - rng.randrange(10, 20), min(p["health"], 15), 100)
                p["injuries"].append("곤장 맞은 엉덩이와 허벅지")
                A.change_current(p["appearance"], "injuries", list(p["injuries"]), "군법으로 곤장을 맞음", world.date_text(False))
                facts.append(f"{josa(name, '이/가')} 낯빛을 굳히며 손짓하자 군사들이 달려들어 당신을 끌어냈다. "
                             f"'윗사람에게 대든 죄를 군법대로 다스려라.' 군영 마당에 엎어진 채 곤장 {hits}대를 맞았다.")
                me = (a or {}).get("officers", {}).get(str(p["id"])) if a else None
                if me and harsh and rng.random() < 0.5:
                    a["officers"].pop(str(p["id"]), None)
                    facts.append("맡았던 자리도 거두어졌다. 이제 다시 병졸이다.")
                    world.add_chronicle(f"{name}에게 대들었다가 곤장을 맞고 자리를 빼앗겼다.")
                else:
                    world.add_chronicle(f"{name}에게 대들었다가 곤장을 맞았다.")
        else:
            p["health"] = clamp(p["health"] - rng.randrange(3, 9), min(p["health"], 20), 100)
            facts.append(f"{name}에게 따지고 들었다. 말이 채 끝나기도 전에 곁을 지키던 군사들이 창대로 가슴을 밀쳐 냈다. "
                         "흙바닥에 나동그라진 채 문밖으로 끌려 나갔다. 다시 얼씬거리면 그때는 목이 성치 못하리라는 말이 따라 나왔다.")
            world.flags.setdefault("lord_try", {})[str(nid)] = world.date  # 한동안 그 문을 다시 두드릴 수 없다
            world.add_chronicle(f"{name}에게 무례하게 굴다가 쫓겨났다.")
        world.log_event("defy", [p["id"], nid], facts[-1:], visibility="private")
        _set_expr(npc, "노기를 누르는 얼굴", world, "아랫사람이 대듦")
    elif action_id == "c_provoke":
        world.adjust(nid, p["id"], affection=-12, resentment=10)
        hot = npc["personality"]["대담"] > 60 or any(t in npc["traits"] for t in ("충동", "전투광", "용맹"))
        kin = npc.get("family", {}).get("of_player")
        if kin or npc["gender"] != p["gender"]:
            hot = False  # 어머니와 아들이 주먹다짐 끝에 '땅바닥에 메다꽂던' 것: 식구나 여인과는 주먹이 오가지 않는다
        facts.append(f"{name}에게 시비를 걸었다.")
        if kin in ("아버지", "어머니", "할아버지", "할머니"):
            facts.append(f"{josa(name, '이/가')} 낯빛이 하얘지더니 매섭게 꾸짖었다. 자식 된 도리로 어찌 이러느냐는 목소리가 떨렸다.")
            world.talking_to = None
        elif hot:
            scene = "fight"
            mine = p["attributes"]["무력"] + rng.randrange(-15, 16)
            theirs = npc["attributes"]["무력"] + rng.randrange(-15, 16)
            if mine >= theirs:
                facts.append(f"{josa(name, '이/가')} 주먹을 휘둘렀지만, 맞붙은 끝에 상대를 땅바닥에 메다꽂았다.")
                from engine import growth
                growth.combat(world, foe_mu=npc["attributes"]["무력"], won=True, weight=0.4)
                npc["health"] = clamp(npc["health"] - rng.randrange(10, 25), 1, 100)
                A.change_current(npc["appearance"], "injuries", npc["appearance"]["current"]["injuries"] + ["얼굴의 멍"],
                                 "주먹다짐", world.date_text(False))
                world.adjust(nid, p["id"], fear=10, resentment=10)
            else:
                dmg = rng.randrange(10, 30)
                # 맨주먹 다툼은 사람을 크게 상하게 해도 좀처럼 죽이지는 않는다 (몸이 약할 때 시비 한 번에 죽던 것)
                p["health"] = clamp(p["health"] - dmg, min(p["health"], 8), 100)
                p["injuries"].append("주먹다짐으로 생긴 멍")
                A.change_current(p["appearance"], "injuries", list(p["injuries"]), "주먹다짐", world.date_text(False))
                facts.append(f"{name}의 주먹에 나가떨어졌다. 입안에 피 맛이 돌았다.")
            world.log_event("brawl", [p["id"], nid], facts, cause="플레이어의 시비")
            _set_expr(npc, "분노로 일그러진 얼굴", world, "시비 끝의 주먹다짐")
            # 주먹다짐 끝에 '일거리나 도움을 청한다'가 이어서 뜨던 것: 싸운 뒤에는 이야기가 끝난다
            # F. 역사 인물·점잖은 사람이 '침을 뱉는' 것은 어울리지 않는다 (점검: 유비가 침을 뱉고 돌아섰다)
            gentle = npc.get("historical") or npc["personality"].get("도덕", 50) >= 65
            facts.append(f"{josa(name, '은/는')} " + ("옷깃을 여미고 말없이 돌아섰다." if gentle else "침을 뱉고 돌아섰다.") + " 구경꾼들이 흩어졌다.")
            r_pn["bye_day"] = world.date  # 싸운 사람에게 그날 다시 말을 걸러 가지 않는다
            world.talking_to = None
        else:
            facts.append(f"{josa(name, '은/는')} 얼굴을 붉혔지만 싸움을 피하고 자리를 떴다.")
            _set_expr(npc, "굴욕을 삼키는 얼굴", world, "시비를 당함")
            r_pn["bye_day"] = world.date  # 점검: 굴욕을 삼키고 자리를 뜬 사람에게 바로 다시 '말을 건다'가 뜨던 것
            world.talking_to = None
    elif action_id == "c_bye":
        world.talking_to = None
        r_pn["bye_day"] = world.date  # 방금 작별한 사람에게 그날 다시 말을 걸러 가지 않는다
        world.advance_parts(1)
        facts.append(f"{name}에게 작별을 고하고 물러났다.")
        scene = "routine"

    if action_id in ("c_worry", "c_self", "c_gift", "c_yt_talk", "c_work") and facts:
        # 무슨 이야기를 나눴는지 기억해 둔다 (다음에 만나면 이어진다)
        r_pn["last_talk"] = {"date": world.date, "kind": action_id, "worry": (world.flags.get("worry") or {}).get("kind")
                             if (world.flags.get("worry") or {}).get("npc") == nid else None,
                             "text": facts[0][:120], "wealth": npc.get("wealth", 0), "ill": bool(npc.get("illness")),
                             "yellow": npc.get("faction") == "황건"}
    if action_id != "c_provoke":
        world.log_event("conversation", [p["id"], nid], [f"({action_id}) "] + facts, visibility="private")
    if world.talking_to and world.rel(nid, p["id"])["affection"] < -30:
        facts.append(f"{josa(name, '은/는')} 더 할 말이 없다는 듯 등을 돌려 가 버렸다.")
        world.talking_to = None
    if p["health"] <= 0:
        _die(world, "주먹다짐 끝에 쓰러짐")
    return {"scene_type": scene, "facts": facts, "focus_npc": nid}


# ---------------------------------------------------------------- 이동과 길 위의 사건

GIFT_CAP = {"농민": 300, "군인": 500, "명문": 400, "상인": 1500, "호족": 4000}
GIFT_SRC = {"농민": "곡식을 내다 팔아 마련한", "군인": "곡식을 내다 팔아 마련한", "명문": "글 짓고 써 주며 아껴 모아 둔",
            "상인": "장사 밑천에서 떼어 낸", "호족": "곳간에서 꺼낸"}


def parting_gift(world):
    """처음 고향을 떠나는 날, 집안 어른이 노자를 쥐여 준다 (돈이 그냥 생기지 않는다). 사실 한 줄 또는 None."""
    p = world.player
    if world.flags.get("parting_gift") or p.get("location") != p.get("home"):
        return None
    world.flags["parting_gift"] = True
    fam = p.get("family") or {}
    head = next((world.characters[c] for c in (fam.get("father"), fam.get("mother"))
                 if c and world.characters[c]["alive"] and world.characters[c].get("location") == p["home"]), None)
    if not head or head.get("wealth", 0) < 100:
        return None
    amt = int(min(head["wealth"] * 0.4, GIFT_CAP.get(p["family_type"], 300))) // 10 * 10
    head["wealth"] -= amt
    p["wealth"] += amt
    who = head["family"]["of_player"]
    src = GIFT_SRC.get(p["family_type"], "모아 둔")
    # 점검: 곳간에 곡식을 쌓아 둔 명문가 아버지가 '세간을 팔아 겨우 마련한… 집에 남은 것도 얼마 안 된다'고 하던 것
    tail = "'노자다. 아껴 써라.'" if p["family_type"] in ("호족", "상인") or head["wealth"] >= 1500 else \
           "'집에 남은 것도 얼마 안 된다. 급할 때 써라.'"
    gate = "대문" if p["family_type"] in ("호족", "상인", "명문") else "사립문"
    return (f"길을 나서는 아침, {josa(who, '이/가')} {gate} 밖까지 따라 나와 허리춤에서 꺼낸 전대를 쥐여 주었다. "
            f"{src} {amt}전이었다. {tail}")


def start_travel(world, dest):
    gift = parting_gift(world)
    res = _start_travel(world, dest)
    if gift:
        res = dict(res)
        res["facts"] = [gift] + list(res.get("facts", []))
    return res


def _start_travel(world, dest):
    rng = world.rng
    p = world.player
    origin = p["location"]
    days = REGIONS[origin]["neighbors"][dest]
    sec = min(REGIONS[origin]["security"], REGIONS[dest]["security"])
    chance = clamp((60 - sec) / 100, 0.03, 0.35)
    from engine import economy
    chance += min(0.1, economy.load_of(p) * 0.004)  # 짐이 무거우면 눈에 띈다
    world.talking_to = None
    if rng.random() < chance:
        day = rng.randrange(1, days + 1)
        pass_days(world, day, traveling=True)
        world.part = 2
        n = rng.randrange(2, 7)
        # 그 길목 고을에서 황건에 들어간 사람이 우두머리일 수도 있다
        known = [c for c in world.characters.values()
                 if c["alive"] and c.get("faction") == "황건" and c["id"] != p["id"]
                 and (c.get("location") in (origin, dest) or (c.get("traveling") or {}).get("dest") in (origin, dest))]
        if known and rng.random() < 0.6:
            leader = rng.choice(known)
        else:
            leader = make_npc(world, gender="male", age=rng.randrange(22, 45), family_type="고아",
                              role="도적", location=None, importance=3)
            leader["attributes"]["무력"] = clamp(leader["attributes"]["무력"] + 15, 0, 100)
        world.encounter = {"type": "bandit", "dest": dest, "remaining": days - day, "count": n,
                           "leader": leader["id"], "spotted": rng.random() < 0.5}
        world.phase = "encounter"
        facts = [
            f"{josa(REGIONS[dest]['name'], '으로/로')} 가는 길, {calendar.nth_day(day)} 해 질 무렵이었다.",
            f"앞쪽 길모퉁이에 몽둥이와 녹슨 칼을 든 사내 {n}명이 길을 막고 서 있다. 누런 두건을 두른 자도 섞여 있다.",
        ]
        if world.rel(p["id"], leader["id"])["met"]:
            facts.append(f"그런데 앞장선 자의 얼굴이 낯익다. 분명 {josa(world.display_name(leader['id']), '이다/다')}.")
        if world.encounter["spotted"]:
            facts.append("그중 하나가 이쪽을 손가락으로 가리켰다. 이미 눈에 띈 것 같다.")
        else:
            facts.append("아직 저쪽은 이쪽을 보지 못한 듯하다.")
        world.log_event("bandit_encounter", [p["id"], leader["id"]], facts)
        return {"scene_type": "danger", "facts": facts, "focus_npc": leader["id"]}
    return _arrive(world, dest, days, [])


def _arrive(world, dest, days, facts):
    p = world.player
    if days > 0:
        pass_days(world, days, traveling=True)
    p["location"] = dest
    p["arrived_at"] = world.date
    first = dest not in world.generated_regions
    generate_locals(world, dest)
    r = REGIONS[dest]
    if dest == p.get("home") and p.get("away_since") is not None and world.date - p["away_since"] >= 300:
        # 오래 떠나 있다 고향에 돌아왔다: 고을 설명 대신 달라진 고향을 보여 준다
        from engine import letters
        since = p.pop("away_since")
        world.flags.pop("home_call", None)
        facts = facts + [letters.homecoming(world, since)]
        world.log_event("travel", [p["id"]], facts, visibility="private")
        return {"scene_type": "arrival", "facts": facts}
    facts = facts + [f"{r['province']} {r['name']}의 {r['seat']}에 이르렀다.", r["desc"]]
    from engine import wanted
    facts += wanted.on_arrive(world, dest)  # 방이 붙은 고을이면
    from engine import economy
    economy.see_prices(world, dest, "봄", goods=["grain"])
    if economy.famine_at(world, dest):
        facts.append("성문 밖에 굶주린 유민들이 무리 지어 앉아 있다. 이 고을에는 기근이 들었다.")
    if first:
        if world.date < calendar.to_ord(185, 1, 1):  # 184년의 정세 문장은 184년에만
            facts.append(r["situation_184"])
        world.add_chronicle(f"처음으로 {r['province']} {r['name']} 땅을 밟았다.")
    world.log_event("travel", [p["id"]], facts, visibility="private")
    return {"scene_type": "arrival", "facts": facts}


def _die(world, cause):
    p = world.player
    p["alive"] = False
    p["death_cause"] = cause
    world.phase = "dead"
    world.log_event("death", [p["id"]], [f"{p['name']} 사망: {cause}"], cause=cause)
    world.add_chronicle(f"{cause}. 그것이 마지막이었다.")
    # 죽음이 장면에 한 줄도 없이 '그 뒤의 일'만 나오지 않게
    world.witnessed.append({"text": f"그대로 {cause.replace('쓰러짐', '쓰러져')} 다시는 일어나지 못했다. 숨을 거두었다.", "plain": True})


def resolve_encounter(world, action_id):
    rng = world.rng
    p = world.player
    enc = world.encounter
    leader = world.characters[enc["leader"]]
    n = enc["count"]
    facts = []
    fight_needed = False
    penalty = 0

    if action_id == "b_hide":
        if not enc["spotted"] and _roll(world, _p(world, 0.45, "지력")):
            facts.append("수풀 속에서 숨을 죽였다. 사내들은 한참을 서성이다 다른 길로 사라졌다.")
        else:
            facts.append("마른 가지가 발밑에서 부러졌다. 사내들이 소리 쳐 부르며 몰려왔다.")
            fight_needed, penalty = True, 10
    elif action_id == "b_pay":
        if rng.random() < 0.8:
            lost = max(0, int(p["wealth"] * rng.uniform(0.3, 0.6)))
            p["wealth"] -= lost
            facts.append(f"가진 돈에서 {lost}전을 꺼내 바쳤다. 우두머리가 돈을 세어 보더니 턱짓으로 길을 비켜 주었다.")
            from engine import economy
            gone = economy.lose_goods(world, 0.3)
            if gone:
                facts.append("졸개들이 짐을 뒤져 " + josa(", ".join(gone), "을/를") + " 덜어 갔다.")
        else:
            facts.append("돈을 내밀자 우두머리는 그걸로는 모자란다며 전대째 내놓으라고 을러댔다.")
            fight_needed, penalty = True, 5
    elif action_id == "b_talk":
        if _roll(world, clamp(0.15 + p["attributes"]["매력"] / 150, 0.05, 0.9)):
            facts.append("같은 땅에서 굶주리는 처지가 아니냐는 말에 우두머리의 눈빛이 흔들렸다. 그는 침을 퉤 뱉고는 그냥 가라고 손을 저었다.")
            world.adjust(leader["id"], p["id"], respect=10)
        else:
            facts.append("말이 끝나기도 전에 우두머리가 비웃으며 몽둥이를 치켜들었다.")
            fight_needed, penalty = True, 10
    elif action_id == "b_flee":
        if _roll(world, clamp(0.4 + (p["attributes"]["무력"] + p["attributes"]["지력"]) / 400, 0.05, 0.9)):
            lost = min(p["wealth"], rng.randrange(10, 80))
            p["wealth"] -= lost
            facts.append(f"짐을 내던지고 정신없이 달렸다. 뒤에서 욕설이 멀어졌다. 내던진 짐 속에 {lost}전이 들어 있었다.")
            from engine import economy
            gone = economy.lose_goods(world, 1.0, keep_animals=False)
            if gone:
                facts.append("싣고 가던 " + ", ".join(gone) + "도 모두 길바닥에 버리고 왔다.")
            enc["remaining"] += 1
        else:
            facts.append("몇 걸음 못 가서 뒤쫓아 온 사내에게 덜미를 잡혔다.")
            fight_needed, penalty = True, 15
    elif action_id == "b_fight":
        fight_needed = True
    elif action_id == "b_cow":
        if _roll(world, clamp(0.4 + (p["attributes"]["무력"] - 60) / 40 - n * 0.03, 0.1, 0.9)):
            facts.append("한 발 내디디며 우두머리를 노려보았다. 말 한마디 없었으나, 우두머리의 눈이 먼저 흔들렸다. "
                         "그는 몽둥이를 슬그머니 내리고 졸개들에게 턱짓을 했다. 무리는 길을 비켜섰다.")
            world.adjust(leader["id"], p["id"], fear=20, respect=10)
        else:
            facts.append("노려보는 눈을 우두머리가 비웃음으로 받았다. '어디서 눈을 부라려!' 무리가 와르르 달려들었다.")
            fight_needed, penalty = True, 0
    elif action_id == "b_trick":
        if _roll(world, clamp(0.4 + (p["attributes"]["지력"] - 55) / 45, 0.1, 0.9)):
            facts.append("고갯마루 쪽을 돌아보며 목청껏 관군을 불렀다. 손짓까지 해 보이자 졸개들이 서로 얼굴을 보더니 하나둘 뒷걸음질 쳤다. "
                         "우두머리도 욕설을 내뱉고는 수풀 속으로 사라졌다. 고갯마루에는 아무도 없었다.")
        else:
            facts.append("외침이 메아리만 남기고 사그라졌다. 우두머리가 고갯마루를 한 번 보고는 씩 웃었다. '아무도 없는데?'")
            fight_needed, penalty = True, 10

    if fight_needed:
        power = p["attributes"]["무력"] + p["attributes"]["통솔"] * 0.15 - penalty
        win_p = clamp((power - 30 - n * 5) / 60 + 0.3, 0.05, 0.95)
        if rng.random() < win_p:
            killed = rng.randrange(0, 2)
            facts.append(f"몽둥이가 바람을 갈랐다. 앞장선 사내가 고꾸라지자 나머지가 주춤했다.")
            if killed:
                facts.append("쓰러진 사내 하나는 다시 일어나지 못했다.")
                world.add_chronicle("길에서 도적을 만나 싸웠고, 처음으로 사람을 죽였다.")
            facts.append("우두머리가 무리를 이끌고 물러났다.")
            if rng.random() < 0.35:
                p["health"] = clamp(p["health"] - rng.randrange(5, 15), 0, 100)
                p["injuries"].append("팔뚝의 베인 상처")
                A.change_current(p["appearance"], "injuries", list(p["injuries"]), "도적과의 싸움", world.date_text(False))
                facts.append("싸움이 끝나고 보니 팔뚝에서 피가 흐르고 있었다.")
            world.adjust(leader["id"], p["id"], resentment=20, fear=15)
        else:
            dmg = rng.randrange(20, 45)
            p["health"] = clamp(p["health"] - dmg, 0, 100)
            p["injuries"].append("머리와 등의 타박상")
            A.change_current(p["appearance"], "injuries", list(p["injuries"]), "도적에게 당함", world.date_text(False))
            lost = int(p["wealth"] * rng.uniform(0.5, 1.0))
            p["wealth"] -= lost
            facts.append(f"수가 너무 많았다. 몽둥이가 등과 머리에 쏟아졌고, 정신을 차렸을 때는 {lost}전이 든 전대가 사라져 있었다.")
            from engine import economy
            gone = economy.lose_goods(world, world.rng.uniform(0.6, 1.0), keep_animals=world.rng.random() < 0.5)
            if gone:
                facts.append("짐도 털렸다: " + ", ".join(gone) + ".")
            world.add_chronicle("길에서 도적에게 크게 당했다.")
        world.log_event("bandit_fight", [p["id"], leader["id"]], facts)

    world.encounter = None
    world.phase = "world"
    if p["health"] <= 0:
        _die(world, "길에서 도적에게 맞아 쓰러짐")
        return {"scene_type": "death", "facts": facts}
    arrive = _arrive(world, enc["dest"], enc["remaining"], [])
    return {"scene_type": "danger_resolved", "facts": facts + ["다시 길을 재촉했다."] + arrive["facts"]}
