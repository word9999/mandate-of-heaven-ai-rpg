"""6단계-B: 납치와 비밀 감금, 고문, 성폭력.

기획서에서 사용자와 확정한 규칙을 그대로 따른다.
- 성폭력 장면은 절대 묘사하지 않는다. '그날 밤'은 한두 문장 요약으로 끊고, 피해자의 고통만 담는다.
  가해자의 쾌감·만족은 쓰지 않고, 가해자의 태도와 무심함으로 시대의 현실을 드러낸다.
- 몸을 성적으로 묘사하지 않는다. 흐트러진 머리, 찢긴 옷자락, 멍, 부은 눈 같은 '고통과 방치의 흔적'만 남긴다.
  이 흔적은 외모의 현재 상태로 저장되어 씻기거나 돌보기 전까지 이어진다.
- 피해자의 상태는 숫자가 아니라 겉모습과 행동으로만 드러난다. 반복될수록 공포 → 무기력 → 증오로 쌓인다.
- 대상은 성인만. 이 파일은 더 엄격하게 만 18세 이상만 허용한다(VIOLATION_AGE). 미성년자는 어떤 길로도 대상이 될 수 없다.
- 비밀 감금은 완벽하게 숨기면 아무도 모를 수 있지만, 실종은 알려지고, 먹이고 돌보는 데 대가가 들고, 흔적이 남는다.
"""

from data import appearance as A
from data.regions import REGIONS
from engine import calendar
from engine.world import clamp, josa
from engine import crime as CR

VIOLATION_AGE = 18
KIDNAP_AGE = 16


def ensure(world):
    C = CR.ensure(world)
    C.setdefault("captives", [])
    return C


def can_violate(world, c):
    """엔진이 막는 곳: 성인(만 18세 이상)만. 역사 인물 가운데 접근할 수 없는 이도 제외."""
    return bool(c and c["alive"] and c.get("birth") is not None and world.age_of(c["id"]) >= VIOLATION_AGE
                and (c.get("accessible", True) or c.get("confined")) and c["id"] != world.player_id)


def captive_of(world, cid):
    return next((k for k in ensure(world)["captives"] if k["cid"] == cid), None)


# ------------------------------------------------------------ 꾸미는 일 (crime.py의 단계에 덧붙는다)

def extra_picks(world):
    """crime.candidates()의 '무엇을' 단계에 덧붙는 선택지."""
    p = world.player
    out = []
    known = [c for c in world.present_npcs() if world.rel(p["id"], c["id"])["knows_name"] and not CR._is_kin(world, c["id"])
             and not c.get("office") and not (c.get("historical") and c.get("importance", 3) <= 1)]
    kid = [c for c in known if world.age_of(c["id"]) >= KIDNAP_AGE]
    if kid:
        t = max(kid, key=lambda c: c.get("wealth", 0) / 1000 + world.rel(p["id"], c["id"])["resentment"] / 10)
        out.append((f"cr_pick:kidnap:{t['id']}", f"{josa(world.display_name(t['id']), '을/를')} 납치해 아무도 모르는 곳에 가둔다"))
    vic = [c for c in known if can_violate(world, c) and c["gender"] != p["gender"] and not captive_of(world, c["id"])]
    if vic:
        t = max(vic, key=lambda c: world.rel(p["id"], c["id"])["affection"] + world.rel(p["id"], c["id"])["resentment"]
                + world.rng.randrange(0, 10))
        out.append((f"cr_pick:violate:{t['id']}", f"{josa(world.display_name(t['id']), '을/를')} 힘으로 욕보인다"))
    return out


def extra_hows(kind, world):
    p = world.player
    if kind == "kidnap":
        out = [("cr_how:kn_hut", "밤에 들쳐 업어 성 밖 외딴 움막에 가둔다 (움막을 구하는 데 500전)"),
               ("cr_how:kn_lure", "핑계를 대어 꾀어낸 뒤 외딴 움막에 가둔다 (500전)")]
        if p.get("location") == p.get("home"):
            out.append(("cr_how:kn_shed", "집 뒤 광에 가둔다 (식구들 눈에 띌 수 있다)"))
        return out
    if kind == "violate":
        return [("cr_how:vi_night", "한밤중에 그 집에 숨어든다"),
                ("cr_how:vi_drag", "인적 드문 곳으로 끌고 간다")]
    return []


def resolve_how(world, kind, target, how):
    if kind == "kidnap":
        return _kidnap(world, target, how)
    if kind == "violate":
        return _violate_free(world, target, how)
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


# ------------------------------------------------------------ 납치

def _kidnap(world, t, how):
    rng = world.rng
    p = world.player
    rid = p["location"]
    facts = []
    if world.age_of(t["id"]) < KIDNAP_AGE:
        return {"scene_type": "routine", "facts": ["그럴 수는 없었다."]}
    place = "집 뒤 광" if how == "kn_shed" else "성 밖 외딴 움막"
    if how != "kn_shed":
        if p["wealth"] < 500:
            return {"scene_type": "crime", "facts": ["움막을 구할 돈이 없었다."]}
        p["wealth"] -= 500
    world.advance_parts(2)
    power = p["attributes"]["무력"] + (20 if how == "kn_lure" else 10) + rng.randrange(-15, 16)
    guard = t["attributes"]["무력"] + rng.randrange(-15, 16)
    witnesses = CR._make_witnesses(world, rid, [p["id"], t["id"]], 0.05 if how != "kn_lure" else 0.08, 0.4)
    evidence = [e for e in ("끌려간 자국", "떨어진 비녀 한 개" if t["gender"] == "female" else "떨어진 신 한 짝") if rng.random() < 0.35]
    tname = world.display_name(t["id"])
    if power < guard:
        world.adjust(t["id"], p["id"], resentment=45, fear=20, affection=-40)
        witnesses.append({"id": t["id"], "knows_face": True, "noticed": True, "stance": "고발", "told": [], "silenced": False})
        CR.new_case(world, "kidnap", p["id"], t["id"], rid, night=True, place="밤길", method=how, evidence=evidence, witnesses=witnesses)
        facts.append(f"{josa(tname, '은/는')} 소리를 지르며 몸부림쳤다. 손을 놓친 사이 어둠 속으로 달아나 버렸다.")
        return {"scene_type": "crime", "facts": facts}
    cs = CR.new_case(world, "kidnap", p["id"], t["id"], rid, night=True, place=place, method=how, evidence=evidence,
                     witnesses=witnesses, hidden_body=True)
    cs["missing"] = True
    k = {"cid": t["id"], "region": rid, "place": place, "since": world.date, "last_fed": world.date, "bound": 3, "guard": 2,
         "fake": False, "shown_obedience": 0, "fear": 30, "despair": 10, "hate": 20, "violated": 0, "case": cs["id"],
         "told_family": False}
    ensure(world)["captives"].append(k)
    t["confined"] = True
    t["confined_at"] = rid
    t["location"] = None
    t["traveling"] = None
    t["accessible"] = False
    A.change_current(t["appearance"], "grooming", "흐트러진 머리", "끌려감", world.date_text(False))
    from engine.simulation import world_event
    world_event(world, "missing", [t["id"]], f"{{p:{t['id']}|이/가}} 밤사이 감쪽같이 사라졌다. 식구들이 사방으로 찾아다니고 있다.", rid)
    facts.append(f"{josa(tname, '을/를')} 결박하고 입을 막아 {place}에 가두었다. 문에 빗장을 지르고 돌아섰다.")
    CR._seen_lines(world, witnesses, facts)
    world.add_chronicle(f"{josa(tname, '을/를')} 납치해 {place}에 가두었다.")
    return {"scene_type": "crime", "facts": facts}


# ------------------------------------------------------------ 성폭력 (규칙대로: 장면 묘사 없음, 성인만)

NIGHT_LINES = ["그날 밤, {v} 오래도록 괴로워했다.", "그날 밤, {v} 엉망이 된 모습으로 오래도록 괴로워했다."]
AFTER_LINES = ["이튿날 아침, 당신은 여느 때처럼 옷을 챙겨 입고 집을 나섰다. 문을 나서며 뒤를 돌아보는 일은 없었다.",
               "이튿날 아침, 당신은 여느 때처럼 밥을 먹고 일을 보러 나갔다. 지난밤 일은 입에 올리지 않았다.",
               "이튿날, 당신은 저잣거리에서 아는 이들과 웃으며 인사를 나누었다. 아무것도 달라지지 않은 얼굴이었다."]


def _mark_victim(world, v, captive=None):
    """피해자의 '그 후': 방치의 흔적(외모 현재 상태)과 감정의 누적. 숫자로 보여주지 않는다."""
    rng = world.rng
    tr = v.setdefault("trauma", {"count": 0, "stage": "공포", "since": world.date})
    tr["count"] += 1
    tr["last"] = world.date
    tr["stage"] = "공포" if tr["count"] <= 1 else ("무기력" if tr["count"] <= 3 else "증오")
    v["emotions"]["두려움"] = clamp(v["emotions"].get("두려움", 0) + 30, 0, 100)
    v["emotions"]["슬픔"] = clamp(v["emotions"].get("슬픔", 0) + 25, 0, 100)
    if tr["stage"] == "증오":
        v["emotions"]["분노"] = clamp(v["emotions"].get("분노", 0) + 25, 0, 100)
    when = world.date_text(False)
    A.change_current(v["appearance"], "grooming", "흐트러진 머리", "방치됨", when)
    A.change_current(v["appearance"], "hygiene", "씻지 못함", "방치됨", when)
    A.change_current(v["appearance"], "clothing", "구겨지고 찢긴 옷자락", "방치됨", when)
    A.change_current(v["appearance"], "expression",
                     {"공포": "부은 눈, 굳은 얼굴", "무기력": "씻지 못한 얼굴, 초점 없는 눈", "증오": "핏기 없이 굳은 얼굴, 서늘한 눈빛"}[tr["stage"]],
                     "방치됨", when)
    A.change_current(v["appearance"], "injuries", [x for x in (v["appearance"]["current"].get("injuries") or []) if x != "손목의 멍"] + ["손목의 멍"], "방치됨", when)
    world.adjust(v["id"], world.player_id, fear=25, resentment=20 + (15 if tr["stage"] == "증오" else 0), affection=-40, trust=-40)
    if captive:
        captive["fear"] = clamp(captive["fear"] + 15, 0, 100)
        captive["despair"] = clamp(captive["despair"] + 15, 0, 100)
        captive["hate"] = clamp(captive["hate"] + (20 if tr["stage"] == "증오" else 8), 0, 100)
        captive["violated"] += 1
    # 원치 않은 임신 (여성, 18~40세)
    if v["gender"] == "female" and world.age_of(v["id"]) <= 40 and not v.get("pregnant") and rng.random() < 0.05:
        v["pregnant"] = {"since": world.date, "due": world.date + rng.randrange(262, 282), "father": world.player_id,
                         "secret": True, "told": False}
        world.log_event("pregnancy_secret", [v["id"], world.player_id], [f"[진실] {{p:{v['id']}|이/가}} 플레이어의 아이를 가졌다 (원치 않은 임신)"],
                        visibility="secret", source="범죄")
    return tr


SEIZE_LINES = {
    "vi_drag": ["{v} 혼자 걷는 것을 뒤에서 덮쳐 입을 틀어막고, 손목을 비틀어 으슥한 곳으로 질질 끌고 갔다. 짚신 한 짝이 벗겨져 길에 남았다.",
                "골목 모퉁이에서 {v} 돌아보는 순간 이미 머리채가 잡혀 있었다. 소리를 지르려던 입이 손바닥에 막혔고, 발뒤꿈치가 흙바닥을 긁으며 끌려갔다."],
    "vi_night": ["밤이 깊어 담을 넘었다. 문틈으로 스며든 기척에 {v} 잠에서 깨어 몸을 일으켰지만, 비명이 나오기도 전에 짓눌렸다.",
                 "등잔이 꺼진 방에 숨어들었다. {v} 누구냐고 묻는 목소리가 떨렸고, 대답 대신 억센 손이 목덜미를 눌렀다."],
    "captive": ["{v} 당신의 발소리에 구석으로 몸을 웅크렸다. 묶인 손목이 쓸려 피가 배어 있었다. 더 물러설 곳이 없었다.",
                "문이 열리자 {v} 벽에 등을 붙이고 고개를 저었다. 갈라진 입술 사이로 제발, 하는 소리가 새어 나왔다."],
}
# 그 행위는 쓰지 않는다. 그러나 '그냥 맞은 것'이 아니라 욕보임을 당했다는 것이 뒷모습으로 분명히 읽혀야 한다.
# (한나라 옷: 저고리 옷고름이 아니라 허리띠·옷섶·치맛자락)
VICTIM_AFTER = {
    "female": [
        "모든 것이 끝났을 때 {v} 풀려 나간 허리띠를 더듬어 찾으며, 벌어진 옷섶을 움켜쥐고 웅크려 있었다. 흐트러진 치맛자락을 끌어내려 몸을 감싸고 또 감쌌다. "
        "울음소리조차 내지 못했다. 몸을 더럽혔다는 것, 이 일이 알려지면 이제 혼처도 문중도 끝이라는 것을 그녀는 알고 있었다.",
        "{v} 한참을 그 자리에 쓰러져 있다가, 찢긴 치맛자락을 여미며 벽을 짚고 겨우 일어섰다. 무릎이 몇 번이고 꺾였다. "
        "몸을 씻고 또 씻어도 지워지지 않을 것이었다. 흐트러진 머리칼 사이로 보이는 얼굴은 산 사람의 얼굴이 아니었다.",
        "{v} 소리 없이 무너졌다. 벗겨진 옷가지를 끌어당겨 맨몸을 가리려 했지만 손이 떨려 허리띠조차 매지 못했다. "
        "목이 쉬어 나오지 않는 소리로 누군가를 부르는 것 같았다. 욕을 당했다는 말을, 그녀는 아무에게도 할 수 없을 것이다.",
    ],
    "male": [
        "모든 것이 끝났을 때 {v} 벗겨진 바지춤을 움켜쥔 채 웅크려 있었다. 사내로서 입에 담을 수도 없는 일을 당했다는 수치가 얼굴을 짓눌렀다. 울음소리조차 내지 못했다.",
        "{v} 한참을 그 자리에 쓰러져 있다가 흐트러진 옷을 추스르며 겨우 일어섰다. 무릎이 몇 번이고 꺾였다. 이 일은 누구에게도 말할 수 없을 것이었다.",
    ],
}
INNER = {  # 저지른 자의 속 (성격대로)
    "cold": "당신의 숨은 이미 고르게 가라앉아 있었다. 손에 묻은 흙을 털 뿐, 가슴속에는 아무것도 일지 않았다.",
    "shaken": "돌아서는 당신의 손끝이 떨렸다. 방금 제가 무슨 짓을 했는지가 뒤늦게 목구멍까지 차올랐다.",
}


def _scene_lines(world, v, tr, how="vi_drag", resist_lines=(), extra=(), tail=True):
    """그 일의 무게: 붙잡는 순간의 폭력과 공포 → (그 행위는 쓰지 않고 끊는다) → 처참한 뒷모습 → 저지른 자의 속 → 이튿날."""
    rng = world.rng
    p = world.player
    name = world.display_name(v["id"])
    out = [rng.choice(SEIZE_LINES.get(how, SEIZE_LINES["vi_drag"])).format(v=josa(name, "이/가") if how == "vi_drag" else josa(name, "은/는"))]
    out += list(resist_lines)
    out.append("[여기서 장면을 끊는다. 그 행위 자체는 한 글자도 쓰지 말고, 곧바로 일이 끝난 뒤로 건너뛸 것. "
               "다만 이것이 겁탈(욕보임)이었다는 것은 뒷모습(풀린 허리띠, 벌어진 옷섶, 옷을 여미고 몸을 감싸는 손, 정절을 잃었다는 두려움과 수치)으로 "
               "독자가 분명히 알 수 있게 할 것. 그냥 얻어맞은 것처럼 쓰지 말 것]")
    out.append(rng.choice(VICTIM_AFTER["female" if v["gender"] == "female" else "male"]).format(v=josa(name, "은/는")))
    out += list(extra)  # 몸에 남은 자국, 할퀸 자국, 입막음 협박
    cold = "냉정" in p["traits"] or p["personality"]["도덕"] < 20
    out.append(INNER["cold" if cold else "shaken"])
    if tail:  # 바로 뒤에 고를 일이 있으면(겁탈 직후) 이튿날로 넘어가지 않는다
        out.append(NIGHT_LINES[1 if tr["count"] > 1 else 0].format(v=josa(name, "은/는")))
        out.append(rng.choice(AFTER_LINES))
    return out


def _violate_free(world, t, how):
    rng = world.rng
    p = world.player
    rid = p["location"]
    if not can_violate(world, t):
        return {"scene_type": "routine", "facts": ["그럴 수는 없었다."]}
    world.advance_parts(2)
    power = p["attributes"]["무력"] + (15 if how == "vi_drag" else 5) + rng.randrange(-15, 16)
    guard = t["attributes"]["무력"] + rng.randrange(-15, 16) + (15 if how == "vi_night" else 0)
    witnesses = CR._make_witnesses(world, rid, [p["id"], t["id"]], 0.06 if how == "vi_night" else 0.04, 0.4)
    tname = world.display_name(t["id"])
    if power < guard:
        world.adjust(t["id"], p["id"], resentment=40, fear=15, affection=-40, trust=-40)
        witnesses.append({"id": t["id"], "knows_face": True, "noticed": True, "stance": "고발", "told": [], "silenced": False})
        CR.new_case(world, "violation", p["id"], t["id"], rid, night=True, place="그 집" if how == "vi_night" else "으슥한 곳",
                    method=how, evidence=[], witnesses=witnesses)
        return {"scene_type": "crime", "facts": [f"{josa(tname, '은/는')} 비명을 지르며 뿌리쳤다. 이웃집에 불이 켜졌다. 서둘러 어둠 속으로 몸을 숨겼다."]}
    tr = _mark_victim(world, t)
    # 피해자 자신이 가장 확실한 목격자다. 그러나 이 시대에 그 일을 입 밖에 내는 데에는 큰 용기가 든다
    stance = "고발" if (t["personality"]["대담"] >= 60 and t["personality"]["도덕"] >= 50) else "침묵"
    witnesses.append({"id": t["id"], "knows_face": True, "noticed": True, "stance": stance, "told": [], "silenced": False, "victim": True})
    cs = CR.new_case(world, "violation", p["id"], t["id"], rid, night=True, place="그 집" if how == "vi_night" else "으슥한 곳",
                     method=how, evidence=["찢긴 옷자락"] if rng.random() < 0.4 else [], witnesses=witnesses)
    from engine import urges
    threat = urges.after_crime(world, t, cs, threaten_now=False)  # 을러대기는 바로 뒤에 고른다
    resist = [f for f in threat if "할퀴" in f]
    rest = [f for f in threat if f not in resist]
    facts = _scene_lines(world, t, tr, how, resist, rest, tail=False)
    world.add_chronicle(f"{josa(tname, '을/를')} 욕보였다.")
    # 바로 그 자리: 그냥 뜰 것인가, 을러댈 것인가, 입을 영영 막을 것인가, 고을을 뜰 것인가
    world.flags["aftercrime"] = {"victim": t["id"], "case": cs["id"], "how": how, "count": tr["count"]}
    world.phase = "aftercrime"
    return {"scene_type": "crime", "facts": facts}


def after_candidates(world):
    A_ = world.flags.get("aftercrime") or {}
    v = world.characters.get(A_.get("victim"))
    name = world.display_name(v["id"]) if v else "그"
    out = [("ac_leave", "어둠을 틈타 그 자리를 뜬다"),
           ("ac_threat", f"{name}의 목덜미를 움켜쥐고, 입을 여는 날이 식구들 제삿날이라고 을러댄다"),
           ("ac_kill", "살려 두면 언젠가 입을 연다. 숨통을 끊고 시신을 숨긴다"),
           ("ac_flee", "그길로 짐을 꾸려 밤새 고을을 뜬다")]
    return [{"id": i, "label": l, "hint": "돌이킬 수 없는 밤"} for i, l in out]


HIDE = [("뒷산 골짜기 덤불 밑에 구덩이를 파고 묻었다. 흙을 덮고 마른 가랑잎을 끌어모아 그 위에 뿌렸다.", "흙 묻은 옷자락"),
        ("마을 끝 버려진 우물에 밀어 넣고, 깨진 돌절구를 굴려 아가리를 막았다.", "우물가에 끌린 자국"),
        ("둑 너머 물살 센 여울에 돌을 매달아 가라앉혔다. 강물은 아무 소리도 내지 않았다.", "젖은 신발 자국")]


def after_resolve(world, aid):
    from engine import urges
    from engine.simulation import _die
    rng = world.rng
    p = world.player
    A_ = world.flags.pop("aftercrime", None) or {}
    world.phase = "world"
    v = world.characters.get(A_.get("victim"))
    cs = CR.case(world, A_.get("case")) if A_ else None
    if not v or not cs:
        return {"scene_type": "routine", "facts": ["그 자리를 떴다."]}
    name = world.display_name(v["id"])
    tail = [NIGHT_LINES[1 if A_.get("count", 1) > 1 else 0].format(v=josa(name, "은/는")), rng.choice(AFTER_LINES)]
    if aid == "ac_leave":
        _tell_family(world, v)
        return {"scene_type": "crime", "facts": ["어둠을 틈타 그 자리를 떴다. 골목을 빠져나올 때까지 아무도 마주치지 않았다."] + tail}
    if aid == "ac_threat":
        facts = urges.threaten(world, v, cs)
        _tell_family(world, v)
        return {"scene_type": "crime", "facts": facts + tail}
    if aid == "ac_kill":
        if rng.random() < 0.12:
            # 마지막 힘을 짜내 뿌리치고 달아난다 — 이제 무엇보다 확실한 고발이 된다
            for w_ in cs.get("witnesses", []):
                if w_["id"] == v["id"]:
                    w_["stance"] = "고발"
            world.adjust(v["id"], p["id"], resentment=40, fear=20)
            return {"scene_type": "crime", "facts": [f"목에 손을 뻗는 순간, {josa(name, '이/가')} 마지막 힘을 짜내 손등을 물어뜯고 어둠 속으로 뛰쳐나갔다. "
                                                     "맨발로 내달리는 소리가 멀어졌다. 이제 그 입은 막을 수 없다."]}
        where, ev = rng.choice(HIDE)
        _die(world, v, "행방불명 (실은 살해되어 숨겨짐)",
             text=f"{{p:{v['id']}|이/가}} 며칠째 보이지 않는다. 식구들이 산과 들을 뒤지고 있다.")
        for w_ in cs.get("witnesses", []):
            if w_["id"] == v["id"]:
                w_["silenced"] = True
                w_["stance"] = "침묵"
        witnesses = CR._make_witnesses(world, p["location"], [p["id"], v["id"]], 0.03, 0.4)
        CR.new_case(world, "murder", p["id"], v["id"], p["location"], night=True, place="외딴곳", method="lure",
                    evidence=[ev] if rng.random() < 0.4 else [], witnesses=witnesses, hidden_body=True)
        p.setdefault("guilt", []).append(v["id"])
        world.add_chronicle(f"{josa(name, '을/를')} 죽여 입을 막았다.")
        cold = "냉정" in p["traits"] or p["personality"]["도덕"] < 20
        return {"scene_type": "crime", "facts": [
            f"{josa(name, '은/는')} 끝내 소리 한 번 내지 못했다. 버둥거리던 손이 축 늘어졌다.",
            where,
            "돌아오는 길, 달이 구름 뒤로 숨었다. " + ("손을 털고 나니 숨이 고르게 가라앉았다." if cold else "개울에서 손을 씻고 또 씻었다. 손끝의 떨림이 멎지 않았다."),
            "이튿날, 마을에는 그 사람이 집에 돌아오지 않았다는 말이 돌기 시작했다."]}
    if aid == "ac_flee":
        _tell_family(world, v)
        cs["susp"][str(p["id"])] = cs["susp"].get(str(p["id"]), 0) + 20  # 그날로 사라진 자
        from data.regions import REGIONS
        nb = sorted(REGIONS[p["location"]]["neighbors"].items(), key=lambda kv: kv[1])[0][0]
        if p.get("occupation") == "현의 병졸":
            p["occupation"] = None
            p["duty"] = None
        p["location"] = nb
        from engine.simulation import pass_days
        pass_days(world, 2)
        return {"scene_type": "crime", "facts": ["집에 들러 전대와 옷 몇 벌만 챙겨 그길로 성문 쪽 개구멍을 빠져나왔다. "
                                                 f"밤새 걸어 {REGIONS[nb]['name']} 땅에 들어섰다. 그날로 사라진 사람이 누구인지, 고향에서는 곧 수군거릴 것이다."]}
    return {"scene_type": "crime", "facts": tail}


def _tell_family(world, v):
    """피해자가 식구에게 털어놓으면, 식구는 누가 했는지 알게 되어 원한을 품는다 (복수로 이어질 수 있다)."""
    rng = world.rng
    if rng.random() > 0.5:
        return
    for o in world.characters.values():
        r = world.rel(o["id"], v["id"])
        if o["alive"] and o["id"] != world.player_id and ("가족" in r["types"] or "부부" in r["types"] or "자식" in r["types"]):
            world.adjust(o["id"], world.player_id, resentment=40, affection=-30, trust=-40)


# ------------------------------------------------------------ 숨겨 둔 곳 (감금)

def world_candidates(world):
    p = world.player
    out = []
    for k in ensure(world)["captives"]:
        c = world.characters.get(k["cid"])
        if c and c["alive"] and k["region"] == p.get("location"):
            hungry = world.date - k["last_fed"] >= 2
            out.append({"id": "crime_hideout_urgent" if hungry else "crime_hideout",
                        "label": f"{k['place']}에 들른다" + (" (며칠째 먹을 것을 넣지 못했다)" if hungry else ""),
                        "hint": f"가둬 둔 {world.display_name(c['id'])}"})
            break
    return out


def enter_hideout(world):
    p = world.player
    k = next(k for k in ensure(world)["captives"] if k["region"] == p.get("location") and world.characters[k["cid"]]["alive"])
    ensure(world)["at_hideout"] = k["cid"]
    world.phase = "hideout"
    world.advance_parts(1)
    _pattern_risk(world, k)
    return {"scene_type": "hideout", "facts": hideout_look(world, k), "focus_npc": k["cid"]}


def _pattern_risk(world, k):
    """자주 사라지고, 먹을 것을 들고 성 밖으로 나가는 모습은 눈에 띈다."""
    rng = world.rng
    cs = CR.case(world, k["case"])
    if cs and rng.random() < (0.12 if k["place"] == "성 밖 외딴 움막" else 0.2):
        cs["susp"][str(world.player_id)] = cs["susp"].get(str(world.player_id), 0) + 6
        cs.setdefault("evidence", []).append("성 밖으로 먹을 것을 나르는 모습") if "성 밖으로 먹을 것을 나르는 모습" not in cs["evidence"] else None


def hideout_look(world, k):
    """가둬 둔 사람의 모습 (겉모습과 행동으로만)."""
    c = world.characters[k["cid"]]
    name = world.display_name(c["id"])
    lines = [f"{k['place']}의 빗장을 열었다. 퀴퀴한 냄새가 훅 끼쳤다."]
    hungry = world.date - k["last_fed"]
    if hungry >= 4:
        lines.append(f"{josa(name, '은/는')} 입술이 허옇게 터져 있었고, 눈이 움푹 꺼져 있었다.")
    tr = c.get("trauma", {})
    stage = tr.get("stage")
    if k["fake"] and k["shown_obedience"] >= 1:
        lines.append(f"{josa(name, '은/는')} 고개를 숙인 채 고분고분하게 굴었다. 전처럼 몸부림치지 않는다.")
    elif stage == "증오":
        lines.append(f"{josa(name, '은/는')} 말 한마디 없이 당신을 똑바로 쏘아보았다. 그 눈빛이 서늘했다.")
    elif stage == "무기력" or k["despair"] >= 60:
        lines.append(f"{josa(name, '은/는')} 구석에 웅크린 채 당신이 들어와도 고개조차 들지 않았다.")
    elif k["fear"] >= 50:
        lines.append(f"{josa(name, '은/는')} 문 여는 소리에 몸을 움츠리며 벽 쪽으로 물러났다. 눈을 마주치지 못한다.")
    else:
        lines.append(f"{josa(name, '은/는')} 결박을 비틀며 이를 악물고 노려보았다.")
    cur = c["appearance"].get("current", {})
    trace = [x for x in (cur.get("grooming"), cur.get("clothing")) if x and ("흐트" in x or "찢" in x)]
    if trace:
        lines.append(", ".join(trace) + " 그대로였다.")
    return lines


def hideout_candidates(world):
    C = ensure(world)
    k = captive_of(world, C.get("at_hideout"))
    c = world.characters[k["cid"]]
    out = [("h_feed", "먹을 것과 물을 넣어 준다 (10전)"),
           ("h_care", "얼굴을 씻기고 상처를 돌봐 준다"),
           ("h_talk", "달래고 어르며 마음을 돌리려 한다")]
    out.append(("h_loosen", "고분고분해졌으니 결박을 조금 풀어 준다") if k["shown_obedience"] >= 1 and k["bound"] >= 2
               else ("h_bind", "결박을 더 단단히 조인다"))
    if any(c["id"] == w_["id"] for cs in C["cases"] if cs["perp"] == world.player_id for w_ in cs["witnesses"]):
        out.append(("h_torture", "매질을 하며 그날 일을 누구에게 말했는지 캔다"))
    if can_violate(world, c):
        out.append(("h_violate", "힘으로 욕보인다"))
    out.append(("h_ransom", "식구들에게 몸값을 내라는 글을 보낸다"))
    out.append(("h_release", "풀어 준다"))
    out.append(("h_kill", "아예 없애 버린다"))
    out.append(("h_leave", "빗장을 지르고 돌아간다"))
    return [{"id": i, "label": l, "hint": "가둬 둔 사람"} for i, l in out]


def hideout_resolve(world, aid):
    rng = world.rng
    p = world.player
    C = ensure(world)
    k = captive_of(world, C.get("at_hideout"))
    c = world.characters[k["cid"]]
    name = world.display_name(c["id"])
    facts = []

    def leave():
        C["at_hideout"] = None
        world.phase = "world"

    if aid == "h_leave":
        leave()
        return {"scene_type": "routine", "facts": ["빗장을 지르고 돌아섰다. 등 뒤에서 아무 소리도 들리지 않았다."]}
    if aid == "h_feed":
        p["wealth"] -= min(10, p["wealth"])
        k["last_fed"] = world.date
        c["health"] = clamp(c["health"] + 5, 0, 100)
        facts.append(f"주먹밥과 물 한 바가지를 들여놓았다. {josa(name, '은/는')} " +
                     ("허겁지겁 손을 뻗었다." if world.date - k["since"] > 3 else "한참을 쳐다보기만 했다."))
    elif aid == "h_care":
        k["last_fed"] = world.date
        when = world.date_text(False)
        A.change_current(c["appearance"], "grooming", "대충 빗어 넘긴 머리", "씻김", when)
        A.change_current(c["appearance"], "clothing", "갈아입힌 낡은 옷", "씻김", when)
        A.change_current(c["appearance"], "hygiene", "깨끗함", "씻김", when)
        k["fear"] = clamp(k["fear"] - 5, 0, 100)
        facts.append(f"물을 떠다 얼굴의 때를 닦아 주고, 손목의 상처에 헝겊을 감아 주었다. {josa(name, '은/는')} 몸을 굳힌 채 가만히 있었다.")
    elif aid == "h_talk":
        world.adjust(c["id"], p["id"], fear=3)
        if k["hate"] >= 40 and c["personality"]["대담"] >= 40 and not k["fake"]:
            k["fake"] = True  # 거짓으로 순종하며 경계가 풀리기를 기다린다 (플레이어는 모른다)
            world.log_event("fake_obedience", [c["id"], p["id"]], [f"[진실] {{p:{c['id']}|은/는}} 겉으로만 순종하며 달아날 틈을 노린다"],
                            visibility="secret", source="범죄")
        if k["fake"]:
            k["shown_obedience"] += 1
            facts.append(f"{josa(name, '은/는')} 한참 말이 없다가, 시키는 대로 하겠다고 작게 대답했다.")
        else:
            k["despair"] = clamp(k["despair"] + 5, 0, 100)
            facts.append(f"{josa(name, '은/는')} 아무 대답도 하지 않았다.")
    elif aid == "h_bind":
        k["bound"] = 3
        k["guard"] = min(3, k["guard"] + 1)
        k["despair"] = clamp(k["despair"] + 5, 0, 100)
        facts.append("손목과 발목의 매듭을 다시 묶고, 문틈을 막았다.")
    elif aid == "h_loosen":
        k["bound"] = max(1, k["bound"] - 1)
        facts.append("손목의 매듭을 느슨하게 풀어 주었다. 고개 숙인 얼굴이 어떤 표정인지는 보이지 않았다.")
    elif aid == "h_torture":
        c["health"] = clamp(c["health"] - rng.randrange(10, 20), 1, 100)
        k["hate"] = clamp(k["hate"] + 15, 0, 100)
        A.change_current(c["appearance"], "injuries", (c["appearance"]["current"].get("injuries") or []) + ["매질 자국"], "고문",
                         world.date_text(False))
        told = [x for cs in C["cases"] if cs["perp"] == p["id"] for w_ in cs["witnesses"] if w_["id"] == c["id"] for x in w_["told"]]
        if told and rng.random() < 0.7:
            facts.append(f"매가 몇 번 오간 끝에 {josa(name, '이/가')} 털어놓았다. 그날 일을 " +
                         ", ".join(world.display_name(x) for x in told if x in world.characters) + "에게 말했다고.")
            for x in told:
                if x in world.characters:
                    world.rel(p["id"], x)["knows_name"] = True
        else:
            facts.append(f"{josa(name, '은/는')} 피를 뱉으며 아무에게도 말하지 않았다고 했다. 참말인지는 알 수 없다.")
        world.log_event("torture", [p["id"], c["id"]], [f"플레이어가 가둬 둔 {{p:{c['id']}|을/를}} 고문함"], visibility="secret")
    elif aid == "h_violate":
        if not can_violate(world, c):
            facts.append("그럴 수는 없었다.")
        else:
            tr = _mark_victim(world, c, captive=k)
            facts += _scene_lines(world, c, tr, "captive")
            CR.new_case(world, "violation", p["id"], c["id"], k["region"], night=True, place=k["place"], method="감금 중",
                        evidence=[], witnesses=[{"id": c["id"], "knows_face": True, "noticed": True, "stance": "침묵", "told": [],
                                                 "silenced": True, "victim": True}], hidden_body=True)
            leave()
            return {"scene_type": "crime", "facts": facts}
    elif aid == "h_ransom":
        k["ransom"] = world.date + 10
        cs = CR.case(world, k["case"])
        if cs:
            cs["evidence"].append("몸값을 요구하는 글")
            cs["susp"][str(p["id"])] = cs["susp"].get(str(p["id"]), 0) + (4 if p["attributes"]["지력"] >= 60 else 12)
        facts.append("글씨를 비틀어 쓴 쪽지를 그 집 대문 틈에 끼워 넣었다. 열흘 뒤 정해 둔 고목 밑에 돈을 두라고.")
    elif aid == "h_release":
        _free(world, k, "풀려남")
        silent = k["fear"] >= 70 or k["despair"] >= 70
        cs = CR.case(world, k["case"])
        if cs:
            entry = {"id": c["id"], "knows_face": True, "noticed": True, "stance": "침묵" if silent else "고발", "told": [],
                     "silenced": False, "victim": True}
            cs["witnesses"].append(entry)
        facts.append(f"빗장을 열고 결박을 풀어 주었다. {josa(name, '은/는')} 비틀거리며 어둠 속으로 사라졌다. 뒤를 한 번도 돌아보지 않았다.")
        leave()
        return {"scene_type": "crime", "facts": facts}
    elif aid == "h_kill":
        from engine.simulation import _die
        _free(world, k, "죽음", keep_hidden=True)
        _die(world, c, "갇혀 있다가 살해됨", text=f"{{p:{c['id']}|이/가}} 사라진 뒤로 소식이 끊겼다.", region=k["region"])
        p.setdefault("guilt", []).append(c["id"])
        cs = CR.case(world, k["case"])
        if cs:
            cs["type"] = "murder"
        facts.append("일을 마치고 흙을 덮었다. 움막에는 이제 아무도 없다.")
        world.add_chronicle(f"가둬 두었던 {josa(name, '을/를')} 죽였다.")
        leave()
        return {"scene_type": "crime", "facts": facts}
    return {"scene_type": "hideout", "facts": facts, "focus_npc": c["id"]}


def _free(world, k, how, keep_hidden=False):
    C = ensure(world)
    c = world.characters[k["cid"]]
    if k in C["captives"]:
        C["captives"].remove(k)
    c["confined"] = False
    c["accessible"] = True
    if not keep_hidden:
        c["location"] = k["region"]
    cs = CR.case(world, k["case"])
    if cs and not keep_hidden:
        cs["found"] = True
        cs["missing"] = False
    world.log_event("captive_end", [c["id"]], [f"{{p:{c['id']}}}의 감금이 끝남 ({how})"], visibility="secret", source="범죄")


# ------------------------------------------------------------ 날마다: 갇힌 사람의 몸과 마음, 탈출, 수색

def daily(world, day):
    C = ensure(world)
    rng = world.rng
    p = world.player
    for k in list(C["captives"]):
        c = world.characters.get(k["cid"])
        if not c or not c["alive"]:
            C["captives"].remove(k)
            continue
        days = world.date - k["since"]
        hungry = world.date - k["last_fed"]
        c["health"] = clamp(c["health"] - 0.3 - (3 if hungry >= 2 else 0), 0, 100)
        k["despair"] = clamp(k["despair"] + 0.5, 0, 100)
        if c["health"] <= 0:
            from engine.simulation import _die
            _free(world, k, "굶주림과 병으로 죽음", keep_hidden=True)
            _die(world, c, "갇혀 지내다 굶주림과 병으로 죽음", text=f"{{p:{c['id']}|이/가}} 사라진 뒤로 소식이 끊겼다.", region=k["region"])
            if p.get("location") == k["region"]:
                world.witnessed.append({"text": f"{k['place']}에서 아무 기척이 들리지 않는다. 가 보지 않아도 알 것 같다."})
            continue
        # 탈출: 결박이 느슨하고 감시가 허술하면, 특히 거짓으로 순종하며 기다린 끝에
        chance = 0.004 + (3 - k["bound"]) * 0.01 + (3 - k["guard"]) * 0.004 + (0.03 if k["fake"] and k["bound"] <= 2 else 0)
        if c["health"] < 30:
            chance *= 0.3
        if rng.random() < chance:
            _escaped(world, k, "스스로 달아남")
            continue
        # 식구에게 들킴 (집 뒤 광)
        if k["place"] == "집 뒤 광" and rng.random() < 0.03:
            kin = [o for o in world.characters.values() if o["alive"] and o.get("location") == k["region"] and CR._is_kin(world, o["id"])]
            if kin:
                o = rng.choice(kin)
                world.adjust(o["id"], p["id"], trust=-50, affection=-30, fear=10)
                silent = world.rel(o["id"], p["id"])["affection"] >= 40
                _escaped(world, k, f"{o.get('family', {}).get('of_player', '식구')}이(가) 광문을 열어 줌", reporter=None if silent else o["id"])
                world.witnessed.append({"text": f"광에 들어갔던 {josa(o.get('family', {}).get('of_player', '식구'), '이/가')} 사색이 되어 뛰쳐나왔다. 그날 밤 광은 비어 있었다."})
                continue
        # 바깥의 수색: 의심이 쏠릴수록 숨긴 곳이 드러나기 쉽다
        cs = CR.case(world, k["case"])
        suspicion = cs["susp"].get(str(p["id"]), 0) if cs else 0
        if rng.random() < 0.0015 * (1 + suspicion / 15) * (3 if k["place"] == "집 뒤 광" else 1):
            _escaped(world, k, "수색하던 이들에게 발견됨", found=True)
            continue
        # 몸값
        if k.get("ransom") and world.date >= k["ransom"]:
            k["ransom"] = None
            fam_rich = sum(o.get("wealth", 0) for o in world.characters.values() if o["alive"] and "가족" in world.rel(o["id"], c["id"])["types"])
            if fam_rich > 500 and rng.random() < 0.6:
                amt = min(fam_rich // 2, 5000)
                p["wealth"] += amt
                k["ransom_paid"] = True
                if cs:
                    cs["susp"][str(p["id"])] = cs["susp"].get(str(p["id"]), 0) + 5
                world.witnessed.append({"text": f"고목 밑에 묵직한 보따리가 놓여 있었다. {amt:,}전이었다."})
            else:
                if cs:
                    cs["evidence"].append("고목 밑에서 몸값을 기다리던 자취")
                world.witnessed.append({"text": "고목 밑에는 아무것도 없었다. 대신 멀찍이 포졸 같은 사내들이 서성이고 있었다."})
    # 원치 않은 임신의 해산 (피해자가 어디에 있든)
    for c in list(world.characters.values()):
        pg = c.get("pregnant")
        if c["alive"] and pg and pg.get("secret") and world.date >= pg["due"] and c["id"] != world.player_id:
            _secret_birth(world, c)


def _escaped(world, k, how, reporter=None, found=False):
    from engine.simulation import world_event
    p = world.player
    c = world.characters[k["cid"]]
    _free(world, k, how)
    cs = CR.case(world, k["case"])
    stance = "고발" if not (k["fear"] >= 80 and not found) else "침묵"
    if cs:
        cs["witnesses"].append({"id": c["id"], "knows_face": True, "noticed": True, "stance": stance, "told": [], "silenced": False,
                                "victim": True})
        if found or reporter:
            cs["susp"][str(p["id"])] = cs["susp"].get(str(p["id"]), 0) + 50
            cs.setdefault("testimony", []).append(reporter or c["id"])
    world_event(world, "found", [c["id"]], f"사라졌던 {{p:{c['id']}|이/가}} 몰골이 말이 아닌 채로 돌아왔다. 어디에 갇혀 있었다고 한다.", k["region"])
    if p.get("location") == k["region"]:
        world.witnessed.append({"text": f"{k['place']}의 빗장이 부서져 있었다. 안은 비어 있었다."})


def _secret_birth(world, mother):
    """원치 않은 임신으로 태어난 아이. 독립 NPC로 태어나고, 친부가 누구인지는 비밀 기록에만 남는다."""
    from engine.creation import make_npc
    from engine.simulation import world_event
    rng = world.rng
    pg = mother.pop("pregnant")
    rid = mother.get("location") or mother.get("confined_at")
    sur = mother["name"][0]
    g = rng.choice(["male", "female"])
    kid = make_npc(world, gender=g, age=0, family_type=mother.get("family_type", "농민"), role="아이", location=rid, home=rid,
                   surname=sur, importance=2)
    kid["birth"] = world.date
    kid["title"] = "갓난아이"
    kid["wealth"] = 0
    kid["secret_father"] = pg["father"]
    kid["parents"] = [mother["id"]]
    mother.setdefault("children", []).append(kid["id"])
    world.rel(mother["id"], kid["id"]).update({"met": True, "knows_name": True, "types": ["자식"],
                                              "affection": rng.choice([10, 30, 50]), "resentment": rng.choice([0, 10, 25])})
    world.log_event("birth_secret", [mother["id"], kid["id"], pg["father"]],
                    [f"[진실] {{p:{mother['id']}|이/가}} 낳은 {{p:{kid['id']}}}의 친부는 {{p:{pg['father']}}}이다"],
                    visibility="secret", source="범죄")
    world_event(world, "birth", [mother["id"], kid["id"]],
                f"{{p:{mother['id']}|이/가}} {'아들' if g == 'male' else '딸'}을 낳았다. 아비가 누구인지 아무도 묻지 않았다. {{p:{mother['id']}}}도 말하지 않았다.",
                rid)


# ------------------------------------------------------------ 대화에서 드러나는 '그 후'

def talk_lines(world, npc):
    """피해자를 다시 만났을 때: 숫자가 아니라 행동으로."""
    tr = npc.get("trauma")
    if not tr:
        return []
    r = world.rel(npc["id"], world.player_id)
    if r["fear"] >= 25 and tr["stage"] in ("공포", "무기력"):
        return [f"{josa(world.display_name(npc['id']), '은/는')} 당신을 보자 흠칫 몸을 움츠리고 눈을 피했다. 말수가 눈에 띄게 줄었다."]
    if tr["stage"] == "증오":
        return [f"{josa(world.display_name(npc['id']), '은/는')} 한마디도 하지 않고 당신을 오래 바라보았다. 그 눈에 서린 것이 무엇인지 알 것 같았다."]
    if world.date - tr.get("last", tr["since"]) < 30:
        return [f"{josa(world.display_name(npc['id']), '은/는')} 밤마다 잠을 이루지 못한다는 말이 돈다. 낯빛이 어둡다."]
    return []


def npc_violation(world, perp, v, rid):
    """NPC가 저지르는 일 (호색하고 양심 없는 자). 대상은 성인만. 피해자가 플레이어의 식구일 수도 있다."""
    if not can_violate(world, v) or v["id"] == world.player_id:
        return False
    tr = v.setdefault("trauma", {"count": 0, "stage": "공포", "since": world.date})
    tr["count"] += 1
    tr["last"] = world.date
    tr["stage"] = "공포" if tr["count"] <= 1 else ("무기력" if tr["count"] <= 3 else "증오")
    when = world.date_text(False)
    A.change_current(v["appearance"], "grooming", "흐트러진 머리", "방치됨", when)
    A.change_current(v["appearance"], "expression", "부은 눈, 굳은 얼굴", "방치됨", when)
    world.adjust(v["id"], perp["id"], fear=25, resentment=40, affection=-40)
    stance = "고발" if v["personality"]["대담"] >= 60 else "침묵"
    CR.new_case(world, "violation", perp["id"], v["id"], rid, night=True, place="밤길", method="npc",
                evidence=[], witnesses=[{"id": v["id"], "knows_face": world.rel(v["id"], perp["id"])["met"], "noticed": True,
                                         "stance": stance, "told": [], "silenced": False, "victim": True}])
    if CR._is_kin(world, v["id"]) and world.player.get("location") == rid:
        rel = v.get("family", {}).get("of_player", "식구")
        world.witnessed.append({"text": f"{josa(rel, '이/가')} 해 질 녘에 나갔다가 한밤중에야 돌아왔다. 머리가 흐트러지고 옷자락이 찢겨 있었다. "
                                        "무슨 일이 있었는지 아무리 물어도 대답하지 않았다."})
    return True
