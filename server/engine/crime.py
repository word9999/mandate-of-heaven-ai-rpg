"""6단계-A: 범죄와 은폐 — 목격자, 증거, 관아의 수사, 누명, 체포·심문·처벌.

모든 범죄(플레이어든 NPC든)는 '사건(case)'으로 남는다. 들킬지 말지는 미리 정하지 않는다.
- 저지를 때: 때(밤/낮), 곳(인적), 방법, 솜씨에 따라 목격자와 흔적이 생긴다. 플레이어가 모르는 목격자도 있다.
- 목격자는 성품대로 움직인다: 고발한다 / 입을 다문다 / 돈을 뜯으러 온다 / 소문을 낸다.
- 이미 남에게 말한 것은 목격자를 없애도 사라지지 않는다. 사람이 사라진 것 자체가 새 의심을 부른다.
- 관아의 아전과 피해자 식구가 흔적·증언·원한 관계를 근거로 혐의를 쌓아 간다. 엉뚱한 사람이 잡혀 죽을 수도 있다.
- 진실은 모두 비밀 기록(visibility="secret")에 남아 사후 진실 공개에 쓰인다.

world.crime
- cases: 사건 목록
- plan:  플레이어가 꾸미는 중인 일 (단계, 대상, 방법)
- jail:  플레이어가 옥에 갇힌 상태
"""

from data import appearance as A
from data.regions import REGIONS
from engine import calendar
from engine.world import clamp, josa

VISIT_TYPES = ("blackmail",)
CRIME_NAME = {"theft": "도둑질", "assault": "폭행", "murder": "살인", "frame": "무고(誣告)", "kidnap": "납치",
              "violation": "겁간(劫姦)"}
# 한나라 법을 바탕으로 한 게임 설정(단순화): 살인은 사형(기시), 나머지는 곤장과 배상
PUNISH = {"murder": "death", "assault": "flog", "theft": "flog", "kidnap": "flog", "violation": "flog"}


# ------------------------------------------------------------ 준비

def ensure(world):
    c = getattr(world, "crime", None)
    if not isinstance(c, dict):
        c = {}
        world.crime = c
    c.setdefault("cases", [])
    c.setdefault("next", 1)
    c.setdefault("plan", None)
    c.setdefault("jail", None)
    return c


def case(world, cid):
    return next((x for x in ensure(world)["cases"] if x["id"] == cid), None)


def _name(world, cid):
    return world.display_name(cid) if cid in world.characters else "누군가"


def _clerk(world, rid):
    from engine.economy import _clerk as clerk
    return clerk(world, rid)


def _here(world):
    return world.player.get("location") and not world.flags.get("player_traveling")


def new_case(world, ctype, perp, victim, region, *, night, place, method, evidence, witnesses, hidden_body=False,
             poison=False, accomplice=None):
    C = ensure(world)
    cs = {"id": C["next"], "type": ctype, "perp": perp, "victim": victim, "region": region, "date": world.date,
          "night": night, "place": place, "method": method, "evidence": list(evidence), "witnesses": witnesses,
          "susp": {}, "status": "open", "found": not hidden_body, "poison": poison, "accomplice": accomplice,
          "framed": None, "accused": None, "last_step": world.date, "rumors": 0, "reported": False}
    C["next"] += 1
    C["cases"].append(cs)
    world.log_event("crime_truth", [perp, victim] + [w_["id"] for w_ in witnesses],
                    [f"[진실] {{p:{perp}|이/가}} {{p:{victim}}}에게 {josa(CRIME_NAME.get(ctype, ctype), '을/를')} 저질렀다 "
                     f"({'밤' if night else '낮'}, {place}, {method}). 목격자 {len(witnesses)}명, 흔적: {', '.join(evidence) or '없음'}"],
                    visibility="secret", region=region, source="범죄")
    return cs


def _make_witnesses(world, region, exclude, chance_each, notice_each):
    """그 자리에 있었을 법한 사람들 가운데 본 사람. notice: 플레이어가 그 시선을 알아챘는가."""
    rng = world.rng
    out = []
    for c in world.characters.values():
        if not c["alive"] or c["id"] in exclude or c.get("location") != region or c.get("traveling"):
            continue
        if world.age_of(c["id"]) < 7:
            continue
        if rng.random() < chance_each:
            out.append({"id": c["id"], "knows_face": world.rel(c["id"], exclude[0])["met"] or rng.random() < 0.3,
                        "noticed": rng.random() < notice_each, "stance": None, "told": [], "silenced": False})
        if len(out) >= 4:
            break
    return out


def _stance(world, w_, perp_id):
    """목격자가 어떻게 할지 (성품과 관계로)."""
    c = world.characters[w_["id"]]
    pr = c["personality"]
    r = world.rel(c["id"], perp_id)
    kin = "가족" in r["types"] or "부부" in r["types"]
    if kin or r["affection"] >= 45:
        return "침묵"
    if r["fear"] >= 30 or pr["대담"] < 30:
        return "침묵"
    if pr["도덕"] < 35 and ("탐욕" in c["traits"] or pr["야망"] > 55):
        return "협박"
    if pr["도덕"] >= 55 and pr["대담"] >= 40:
        return "고발"
    if pr["사교"] >= 60 or "수다스러움" in c["traits"]:
        return "소문"
    return "침묵" if world.rng.random() < 0.5 else "소문"


# ------------------------------------------------------------ 플레이어가 꾸미는 일

def world_candidates(world):
    """평소 행동 목록에 끼는 것: 은밀한 일 꾸미기 하나, 내 식구가 당한 일 캐기."""
    ensure(world)
    p = world.player
    out = []
    t = _targets(world)
    if any(t.values()):
        # 원한이 사무치거나 입을 막아야 할 사람이 있으면 그 생각이 자꾸 떠오른다 (기본 선택지에 잘 보이게)
        hot = t["witness"] or t["frame"] or any(world.rel(p["id"], c["id"])["resentment"] >= 40 for c in t["hated"])
        out.append({"id": "crime_urge" if hot else "crime_plan", "label": "남모르게 은밀한 일을 꾸민다",
                    "hint": "도둑질·폭행·살인·목격자 입막음·누명 (악행)"})
    for cs in ensure(world)["cases"]:
        if cs["status"] == "open" and cs["perp"] != p["id"] and cs["region"] == p.get("location") and cs.get("found") \
                and (cs["victim"] == p["id"] or _is_kin(world, cs["victim"])) and not cs.get("probed_done"):
            out.append({"id": f"crime_probe:{cs['id']}", "label": f"{_victim_words(world, cs)} 일을 누가 저질렀는지 캐고 다닌다",
                        "hint": "사흘. 소문과 흔적을 좇는다"})
            break
    from engine import crime_b
    out += crime_b.world_candidates(world)
    return out


def _is_kin(world, cid):
    c = world.characters.get(cid)
    p = world.player
    return bool(c and (c.get("family", {}).get("of_player") or cid == p.get("spouse") or cid in p.get("children", [])))


def _victim_words(world, cs):
    if cs["victim"] == world.player_id:
        return {"theft": "내 집에 도둑이 든", "assault": "내가 당한"}.get(cs["type"], "내가 당한")
    v = world.characters[cs["victim"]]
    rel = v.get("rel_at_death") or v.get("family", {}).get("of_player") or world.display_name(v["id"])
    return f"{rel}{'이' if _batchim(rel) else '가'} 당한"


def _batchim(word):
    code = ord(word[-1]) - 0xAC00
    return 0 <= code <= 11171 and code % 28 != 0


def _targets(world):
    """대상이 될 만한 사람 (이 고을에 있고 이름을 아는 사람). 미성년자는 폭행·살인 대상에서도 뺀다."""
    p = world.player
    people = [c for c in world.present_npcs() if world.rel(p["id"], c["id"])["knows_name"] and not _is_kin(world, c["id"])]
    adults = [c for c in people if world.age_of(c["id"]) >= 16]
    rich = sorted([c for c in people if c.get("wealth", 0) >= 300 and world.age_of(c["id"]) >= 16], key=lambda c: -c["wealth"])
    hated = sorted(adults, key=lambda c: -(world.rel(p["id"], c["id"])["resentment"] + world.rel(c["id"], p["id"])["resentment"]
                                           - world.rel(p["id"], c["id"])["affection"] / 2))
    wit = [w_ for cs in ensure(world)["cases"] if cs["perp"] == p["id"] and cs["status"] in ("open", "cold")
           for w_ in cs["witnesses"] if w_["noticed"] and not w_["silenced"]
           and world.characters.get(w_["id"], {}).get("alive") and world.characters[w_["id"]].get("location") == p.get("location")]
    suspect_case = next((cs for cs in ensure(world)["cases"] if cs["perp"] == p["id"] and cs["status"] == "open"
                         and cs["susp"].get(str(p["id"]), 0) >= 25 and not cs.get("framed")), None)
    return {"rich": rich[:1], "hated": hated[:1], "witness": wit[:1], "frame": [suspect_case] if suspect_case else []}


def start_plan(world):
    C = ensure(world)
    C["plan"] = {"step": "what"}
    world.phase = "crime"
    world.talking_to = None
    facts = ["사람들 눈을 피해 혼자가 되었다. 가슴속에 품은 생각을 곱씹었다."]
    return {"scene_type": "crime", "facts": facts}


def candidates(world):
    C = ensure(world)
    pl = C["plan"] or {"step": "what"}
    p = world.player
    out = []
    if pl["step"] == "what":
        t = _targets(world)
        for c in t["rich"]:
            out.append((f"cr_pick:theft:{c['id']}", f"{world.display_name(c['id'])}의 집 재물을 몰래 훔친다"))
        for c in t["hated"]:
            out.append((f"cr_pick:assault:{c['id']}", f"{josa(world.display_name(c['id']), '을/를')} 으슥한 곳에서 혼쭐을 내 준다"))
            out.append((f"cr_pick:murder:{c['id']}", f"{josa(world.display_name(c['id']), '을/를')} 아무도 모르게 없앤다"))
        for w_ in t["witness"]:
            out.append((f"cr_pick:silence:{w_['id']}", f"그날 일을 본 {world.display_name(w_['id'])}의 입을 막는다"))
        for cs in t["frame"]:
            out.append((f"cr_pick:frame:{cs['id']}", f"의심이 쏠린 {CRIME_NAME[cs['type']]} 사건을 다른 사람에게 뒤집어씌운다"))
        from engine import crime_b
        out += crime_b.extra_picks(world)
        out.append(("cr_stop", "마음을 접고 돌아선다"))
    else:
        kind, tid = pl["kind"], pl["target"]
        if kind == "theft":
            out = [("cr_how:night", "인적 끊긴 한밤중에 담을 넘는다"),
                   ("cr_how:crowd", "장날 사람들로 북적이는 틈에 들어간다"),
                   ("cr_how:servant", "그 집 하인을 돈으로 매수해 문을 열게 한다 (200전)")]
        elif kind in ("assault", "murder"):
            out = [("cr_how:ambush", "밤길 모퉁이에 숨어 있다가 덮친다"),
                   ("cr_how:lure", "핑계를 대어 인적 없는 산길로 꾀어낸다")]
            if kind == "murder":
                out.append(("cr_how:poison", "술에 독을 타서 먹인다 (독을 구하는 데 400전)"))
                out.append(("cr_how:hire", "돈을 주고 칼잡이를 사서 시킨다 (2,000전)"))
            else:
                out.append(("cr_how:hire", "왈패 몇을 사서 손보게 한다 (300전)"))
        elif kind == "silence":
            out = [("cr_how:bribe", "돈을 쥐여 주며 입을 다물라고 한다 (500전)"),
                   ("cr_how:threat", "식구들 안부를 들먹이며 을러댄다"),
                   ("cr_how:kill", "아예 영영 말을 못 하게 만든다")]
        elif kind == "frame":
            out = [("cr_how:plant", "평소 미운 사람의 집에 흔적을 몰래 옮겨 둔다"),
                   ("cr_how:false_witness", "돈을 주고 거짓 증인을 세운다 (800전)")]
        else:
            from engine import crime_b
            out = crime_b.extra_hows(kind, world)
        out.append(("cr_back", "다시 생각해 본다"))
    return [{"id": i, "label": l, "hint": "악행. 들키면 무거운 벌을 받는다"} for i, l in out]


def resolve(world, aid):
    C = ensure(world)
    pl = C["plan"] or {"step": "what"}
    if aid == "cr_stop":
        C["plan"] = None
        world.phase = "world"
        return {"scene_type": "routine", "facts": ["숨을 길게 내쉬고 마음을 접었다."]}
    if aid == "cr_back":
        C["plan"] = {"step": "what"}
        return {"scene_type": "crime", "facts": ["다시 생각해 보기로 했다."]}
    if aid.startswith("cr_pick:"):
        _, kind, tid = aid.split(":")
        C["plan"] = {"step": "how", "kind": kind, "target": int(tid)}
        if kind == "frame":
            return {"scene_type": "crime", "facts": ["관아의 눈이 이쪽으로 쏠리고 있다. 그 눈을 다른 데로 돌려야 한다."]}
        t = world.characters[int(tid)]
        return {"scene_type": "crime", "facts": [f"{josa(world.display_name(t['id']), '을/를')} 떠올렸다. 어떻게 할지 정해야 한다."],
                "focus_npc": t["id"]}
    how = aid.split(":")[1]
    kind, tid = pl["kind"], pl["target"]
    C["plan"] = None
    world.phase = "world"
    if kind == "theft":
        return _do_theft(world, world.characters[tid], how)
    if kind in ("assault", "murder"):
        return _do_violence(world, world.characters[tid], how, kill=(kind == "murder"))
    if kind == "silence":
        return _do_silence(world, world.characters[tid], how)
    if kind == "frame":
        return _do_frame(world, case(world, tid), how)
    if kind in ("kidnap", "violate"):
        from engine import crime_b
        return crime_b.resolve_how(world, kind, world.characters[tid], how)
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


def _skill(p, *attrs):
    return sum(p["attributes"][a] for a in attrs) / (100 * len(attrs))


def _infamy(world, rid, n):
    world.flags.setdefault("infamy", {}).setdefault(rid, 0)
    world.flags["infamy"][rid] += n


def _do_theft(world, t, how):
    rng = world.rng
    p = world.player
    rid = p["location"]
    facts = []
    acc = None
    world.advance_parts(2)
    if how == "servant":
        p["wealth"] -= min(200, p["wealth"])
        ok = rng.random() < 0.75
        wit_chance, notice, ev_chance = 0.05, 0.6, 0.1
        acc = {"id": _accomplice(world, rid, "하인")["id"], "knows_face": True, "noticed": True, "stance": None, "told": [],
               "silenced": False, "accomplice": True}
    elif how == "crowd":
        ok = rng.random() < 0.5 + _skill(p, "지력", "매력") / 2
        wit_chance, notice, ev_chance = 0.22, 0.4, 0.2
    else:
        ok = rng.random() < 0.35 + _skill(p, "지력", "무력") / 2
        wit_chance, notice, ev_chance = 0.04, 0.5, 0.4
    witnesses = _make_witnesses(world, rid, [p["id"], t["id"]], wit_chance, notice)
    if acc:
        witnesses.append(acc)
    evidence = [e for e in ("담장 밑의 발자국", "찢긴 옷자락 한 조각", "떨어뜨린 신발 한 짝") if rng.random() < ev_chance * (1.2 - _skill(p, "지력"))]
    if not ok:
        caught = rng.random() < 0.5
        facts.append("손을 대기도 전에 개가 짖고 집 안에 불이 켜졌다." if how != "crowd" else "궤짝을 여는 소리에 집안사람이 돌아보았다.")
        if caught:
            world.adjust(t["id"], p["id"], resentment=35, affection=-30, trust=-40)
            witnesses.append({"id": t["id"], "knows_face": True, "noticed": True, "stance": "고발", "told": [], "silenced": False})
            facts.append(f"{josa(world.display_name(t['id']), '이/가')} 당신의 얼굴을 똑똑히 보았다. 정신없이 달아났다.")
        else:
            facts.append("어둠 속으로 몸을 날려 달아났다. 얼굴을 보였는지는 알 수 없다.")
        cs = new_case(world, "theft", p["id"], t["id"], rid, night=how == "night", place="그 집", method=how,
                      evidence=evidence, witnesses=witnesses, accomplice=acc and acc["id"])
        cs["attempt"] = True
        _seen_lines(world, witnesses, facts)
        return {"scene_type": "crime", "facts": facts}
    amt = max(30, int(t["wealth"] * rng.uniform(0.2, 0.45)))
    t["wealth"] -= amt
    p["wealth"] += amt
    facts.append(f"궤짝 속 꾸러미를 품에 넣고 빠져나왔다. 세어 보니 {amt:,}전이었다.")
    cs = new_case(world, "theft", p["id"], t["id"], rid, night=how == "night", place="그 집", method=how,
                  evidence=evidence, witnesses=witnesses, accomplice=acc and acc["id"])
    cs["amount"] = amt
    _seen_lines(world, witnesses, facts)
    world.add_chronicle(f"{world.display_name(t['id'])}의 집에서 재물을 훔쳤다.")
    return {"scene_type": "crime", "facts": facts}


def _accomplice(world, rid, role):
    from engine.creation import make_npc
    c = make_npc(world, gender="male", age=world.rng.randrange(18, 40), family_type="고아", role="떠돌이", location=rid, importance=2)
    c["title"] = {"하인": "매수한 하인", "칼잡이": "돈을 받은 칼잡이", "왈패": "돈을 받은 왈패", "증인": "돈을 받은 거짓 증인"}.get(role, role)
    c["personality"]["도덕"] = world.rng.randrange(10, 40)
    world.rel(world.player_id, c["id"]).update({"met": True, "knows_name": True})
    world.rel(c["id"], world.player_id).update({"met": True, "knows_name": True})
    return c


def _seen_lines(world, witnesses, facts):
    noticed = [w_ for w_ in witnesses if w_["noticed"] and not w_.get("accomplice") and w_["id"] in world.characters]
    for w_ in noticed[:2]:
        facts.append(f"돌아서는 순간, {josa(world.display_name(w_['id']), '과/와')} 눈이 마주친 것 같다.")
    if not noticed:
        facts.append("보는 눈은 없었던 것 같다. 적어도 당신이 알기로는.")


def _do_violence(world, t, how, kill):
    """폭행·살인. 상대가 강하면 거꾸로 당할 수 있다."""
    rng = world.rng
    p = world.player
    rid = p["location"]
    facts = []
    tname = world.display_name(t["id"])
    acc = None
    poison = how == "poison"
    hidden = how == "lure" and kill
    world.advance_parts(2)
    if how == "hire":
        cost = 2000 if kill else 300
        if p["wealth"] < cost:
            return {"scene_type": "crime", "facts": ["그만한 돈이 없었다. 칼잡이는 코웃음을 치며 돌아섰다."]}
        p["wealth"] -= cost
        acc_c = _accomplice(world, rid, "칼잡이" if kill else "왈패")
        acc = {"id": acc_c["id"], "knows_face": True, "noticed": True, "stance": None, "told": [], "silenced": False, "accomplice": True}
        power = acc_c["attributes"]["무력"] + 25
    elif how == "poison":
        if p["wealth"] < 400:
            return {"scene_type": "crime", "facts": ["독을 구할 돈이 없었다."]}
        p["wealth"] -= 400
        power = 999 if rng.random() < 0.7 + _skill(p, "지력") / 4 else 0
    else:
        power = p["attributes"]["무력"] + (25 if how == "ambush" else 15) + rng.randrange(-15, 16)
    guard = t["attributes"]["무력"] + rng.randrange(-15, 16) + (30 if t.get("historical") and t.get("importance", 3) <= 1 else 0)
    wit_chance = {"ambush": 0.06, "lure": 0.02, "poison": 0.08, "hire": 0.06}[how]
    witnesses = _make_witnesses(world, rid, [p["id"], t["id"]], wit_chance, 0.5 if how != "hire" else 0.0)
    if acc:
        witnesses.append(acc)
    ev_pool = {"ambush": ["피 묻은 몽둥이", "엎치락뒤치락한 발자국"], "lure": ["산길에서 같이 가는 걸 본 나무꾼의 말"],
               "poison": ["술잔에 남은 이상한 냄새"], "hire": ["칼잡이가 주막에서 흘린 돈 자랑"]}[how]
    evidence = [e for e in ev_pool if rng.random() < 0.45 * (1.2 - _skill(p, "지력"))]
    if power < guard:
        # 실패: 상대가 알아보고 달아나거나 거꾸로 당한다
        facts.append(f"그러나 {josa(tname, '은/는')} 생각보다 날랬다." if how != "poison" else f"{josa(tname, '은/는')} 술잔을 입에 대다 말고 내려놓았다. 낌새를 챈 것 같다.")
        world.adjust(t["id"], p["id"], resentment=50, affection=-50, trust=-60, fear=10)
        witnesses.append({"id": t["id"], "knows_face": how != "hire", "noticed": True, "stance": "고발", "told": [], "silenced": False})
        if how in ("ambush", "lure") and rng.random() < 0.5:
            dmg = rng.randrange(10, 30)
            p["health"] = clamp(p["health"] - dmg, 0, 100)
            p["injuries"].append("팔뚝의 베인 상처")
            facts.append("맞붙은 끝에 팔뚝을 베이고 겨우 몸을 빼냈다.")
        cs = new_case(world, "murder" if kill else "assault", p["id"], t["id"], rid, night=how == "ambush", place="밤길",
                      method=how, evidence=evidence, witnesses=witnesses, accomplice=acc and acc["id"])
        cs["attempt"] = True
        world.add_chronicle(f"{josa(tname, '을/를')} 해치려다 실패했다.")
        return {"scene_type": "crime", "facts": facts}
    if kill:
        from engine.simulation import _die
        if poison:
            cause, text = "갑자기 피를 토하고 죽음", f"{{p:{t['id']}|이/가}} 술자리 뒤에 갑자기 피를 토하고 쓰러져 숨을 거두었다. 급살을 맞았다고들 한다."
        elif hidden:
            cause, text = "산길에서 사라짐", f"{{p:{t['id']}|이/가}} 며칠째 집에 돌아오지 않는다. 식구들이 산과 들을 뒤지고 있다."
        else:
            cause, text = "밤길에 누군가에게 살해됨", f"{{p:{t['id']}|이/가}} 새벽 골목에서 시신으로 발견되었다. 누구 짓인지는 아무도 모른다."
        _die(world, t, cause, text=text)
        facts.append({"ambush": "어둠 속에서 덮쳤다. 짧은 비명 한 번이 전부였다.",
                      "lure": "산길 깊은 곳, 아무도 오지 않는 골짜기였다. 내려올 때는 혼자였다. 흙을 덮은 자리를 몇 번이고 돌아보았다.",
                      "poison": "술잔이 몇 순배 돌았다. 독은 다음 날 새벽에야 일을 했다.",
                      "hire": "칼잡이는 사흘 뒤 일을 마쳤다며 남은 삯을 받아 갔다. 그의 손톱 밑이 검었다."}[how])
        world.add_chronicle(f"{josa(tname, '을/를')} 죽였다.")
        _infamy_quiet(world, rid)
    else:
        dmg = rng.randrange(20, 45)
        t["health"] = clamp(t["health"] - dmg, 1, 100)
        t.setdefault("injuries", []).append("몽둥이찜질 자국")
        A.change_current(t["appearance"], "injuries", t["appearance"]["current"].get("injuries", []) + ["멍과 부은 얼굴"], "누군가에게 맞음",
                         world.date_text(False))
        world.adjust(t["id"], p["id"], fear=10)
        facts.append(f"{josa(tname, '은/는')} 흙바닥에 엎어져 신음했다. 얼굴을 가린 채 서둘러 자리를 떴다." if how != "hire"
                     else f"이튿날, {josa(tname, '이/가')} 퉁퉁 부은 얼굴로 절뚝이며 다닌다는 말을 들었다.")
    cs = new_case(world, "murder" if kill else "assault", p["id"], t["id"], rid, night=how in ("ambush", "hire"),
                  place={"ambush": "밤길", "lure": "산길", "poison": "술자리", "hire": "밤길"}[how], method=how,
                  evidence=evidence, witnesses=witnesses, hidden_body=hidden, poison=poison, accomplice=acc and acc["id"])
    _seen_lines(world, witnesses, facts)
    if kill:
        p.setdefault("guilt", []).append(t["id"])
    else:
        from engine import urges
        facts += urges.after_crime(world, t, cs)  # 살아 있는 상대에게는 성격대로 입막음 협박
    return {"scene_type": "crime", "facts": facts}


def _infamy_quiet(world, rid):
    # 누가 했는지 모르니 악명은 붙지 않는다. 다만 고을의 공기가 흉흉해진다
    world.regions[rid]["security"] = clamp(world.regions[rid]["security"] - 2, 5, 95)


def _do_silence(world, w, how):
    rng = world.rng
    p = world.player
    facts = []
    entries = [x for cs in ensure(world)["cases"] if cs["perp"] == p["id"] for x in cs["witnesses"] if x["id"] == w["id"]]
    name = world.display_name(w["id"])
    if how == "bribe":
        if p["wealth"] < 500:
            return {"scene_type": "crime", "facts": ["쥐여 줄 돈이 모자랐다."]}
        p["wealth"] -= 500
        w["wealth"] += 500
        ok = rng.random() < 0.6 + (0.2 if "탐욕" in w["traits"] else 0) - (0.3 if "강직" in w["traits"] or "청렴" in w["traits"] else 0)
        if ok:
            for x in entries:
                x["stance"], x["silenced"] = "침묵", True
            facts.append(f"{josa(name, '은/는')} 돈 꾸러미를 받아 소매에 넣고, 아무것도 못 보았다고 했다.")
            world.log_event("hush_money", [p["id"], w["id"]], [f"플레이어가 목격자 {{p:{w['id']}}}에게 입막음 돈을 줌"], visibility="secret")
        else:
            for x in entries:
                x["stance"] = "고발"
            facts.append(f"{josa(name, '은/는')} 돈을 내던지며, 이걸로 사람 입을 막을 셈이냐고 했다. 일이 더 커졌다.")
    elif how == "threat":
        ok = rng.random() < 0.35 + p["attributes"]["무력"] / 250 + (0.2 if w["personality"]["대담"] < 40 else -0.1)
        world.adjust(w["id"], p["id"], fear=25, resentment=15, affection=-15)
        if ok:
            for x in entries:
                x["stance"], x["silenced"] = "침묵", True
            facts.append(f"{josa(name, '은/는')} 낯빛이 하얘지더니 고개를 끄덕였다. 다리가 떨리고 있었다.")
        else:
            for x in entries:
                x["stance"] = "고발"
            facts.append(f"{josa(name, '은/는')} 이를 악물고 노려보았다. 겁을 먹기는커녕 관아로 갈 기세다.")
    else:
        res = _do_violence(world, w, "ambush", kill=True)
        if not w["alive"]:
            for x in entries:
                x["silenced"] = True
                if x["told"]:
                    facts.append("그러나 그가 이미 누군가에게 그날 일을 말했을지도 모른다.")
            # 목격자가 갑자기 죽은 것 자체가 의심을 부른다
            for cs in ensure(world)["cases"]:
                if cs["perp"] == p["id"] and any(x["id"] == w["id"] for x in cs["witnesses"]) and cs["status"] == "open":
                    cs["susp"][str(p["id"])] = cs["susp"].get(str(p["id"]), 0) + 10
        return {"scene_type": "crime", "facts": res["facts"] + facts}
    world.advance_parts(1)
    return {"scene_type": "crime", "facts": facts, "focus_npc": w["id"]}


def _do_frame(world, cs, how):
    """의심을 남에게 돌린다. 거짓 증거·거짓 증언은 들킬 수 있고, 누명 쓴 사람의 식구는 진실을 캐려 한다."""
    rng = world.rng
    p = world.player
    facts = []
    if not cs:
        return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}
    cands = [c for c in world.present_npcs() if not _is_kin(world, c["id"]) and c["id"] != cs["victim"] and world.age_of(c["id"]) >= 16
             and not c.get("office")]
    if not cands:
        return {"scene_type": "crime", "facts": ["누명을 씌울 만한 사람이 보이지 않았다."]}
    goat = max(cands, key=lambda c: world.rel(p["id"], c["id"])["resentment"] - world.rel(p["id"], c["id"])["affection"]
               + world.rel(c["id"], cs["victim"])["resentment"] + rng.randrange(0, 15))
    gname = world.display_name(goat["id"])
    if how == "false_witness":
        if p["wealth"] < 800:
            return {"scene_type": "crime", "facts": ["거짓 증인을 살 돈이 모자랐다."]}
        p["wealth"] -= 800
        liar = _accomplice(world, cs["region"], "증인")
        cs["witnesses"].append({"id": liar["id"], "knows_face": True, "noticed": True, "stance": "침묵", "told": [], "silenced": False,
                                "accomplice": True, "liar": True})
        ok = rng.random() < 0.6
        facts.append(f"떠돌이 하나에게 돈을 쥐여 주고, 그날 밤 {josa(gname, '을/를')} 그 근처에서 보았다고 관아에 말하게 했다.")
    else:
        ok = rng.random() < 0.35 + _skill(p, "지력") / 2
        facts.append(f"밤에 {gname}의 집 헛간에 그날의 흔적을 몰래 묻어 두었다.")
    cs["framed"] = goat["id"]
    world.log_event("frame_truth", [p["id"], goat["id"]], [f"[진실] 플레이어가 사건 {cs['id']}의 죄를 {{p:{goat['id']}}}에게 뒤집어씌우려 함 "
                                                          f"({'거짓 증인' if how == 'false_witness' else '흔적을 옮겨 둠'}, {'먹혀듦' if ok else '어설픔'})"],
                    visibility="secret", source="범죄")
    key_p, key_g = str(p["id"]), str(goat["id"])
    if ok:
        cs["susp"][key_g] = cs["susp"].get(key_g, 0) + 55
        cs["susp"][key_p] = max(0, cs["susp"].get(key_p, 0) - 30)
    else:
        cs["susp"][key_p] = cs["susp"].get(key_p, 0) + 15
        cs["frame_sloppy"] = True
        facts.append("일을 마치고도 어딘가 찜찜했다. 손을 너무 서둘렀다.")
    world.advance_parts(2)
    return {"scene_type": "crime", "facts": facts}


# ------------------------------------------------------------ 날마다: 목격자, 수사, 체포

def daily(world, day):
    C = ensure(world)
    if not world.player_id or world.phase in ("childhood", "none"):
        return
    if C.get("jail"):
        _jail_tick(world)
    # 옥을 깨고 달아난 몸: 그 고을에 다시 나타나면 붙잡힐 수 있다
    p = world.player
    if world.flags.get("wanted_in") and p.get("location") in world.flags["wanted_in"] and world.phase == "world" \
            and not C.get("jail") and _here(world) and world.rng.random() < 0.06:
        cs = next((x for x in C["cases"] if x["status"] == "fled" and x["region"] == p["location"]), None)
        if cs:
            cs["status"] = "open"
            world.flags["wanted_in"].remove(p["location"])
            _jail_player(world, cs)
            C["jail"]["denials"] = 2
    for cs in C["cases"]:
        if cs["status"] != "open":
            continue
        _witness_tick(world, cs)
        if world.date - cs["last_step"] >= 5:
            cs["last_step"] = world.date
            _investigate(world, cs)
    if calendar.from_ord(day)[2] == 15:
        _npc_crimes(world)
    from engine import crime_b
    crime_b.daily(world, day)


def _witness_tick(world, cs):
    rng = world.rng
    for w_ in cs["witnesses"]:
        c = world.characters.get(w_["id"])
        if not c or not c["alive"] or w_["silenced"]:
            continue
        if w_["stance"] is None:
            w_["stance"] = "침묵" if w_.get("accomplice") and not w_.get("liar") else _stance(world, w_, cs["perp"])
        st = w_["stance"]
        if st == "고발" and not w_.get("reported") and world.date - cs["date"] >= rng.randrange(1, 6):
            w_["reported"] = True
            cs["reported"] = True
            clerk = _clerk(world, cs["region"])
            w_["told"].append(clerk["id"])
            key = str(cs["perp"]) if w_["knows_face"] else None
            if key:
                cs["susp"][key] = cs["susp"].get(key, 0) + 45
            cs.setdefault("testimony", []).append(w_["id"])
        elif st == "소문" and rng.random() < 0.05:
            others = [x for x in world.characters.values() if x["alive"] and x.get("location") == c.get("location")
                      and x["id"] not in (c["id"], cs["perp"])]
            if others:
                o = rng.choice(others)
                w_["told"].append(o["id"])
                cs["rumors"] += 1
                if w_["knows_face"]:
                    cs["susp"][str(cs["perp"])] = cs["susp"].get(str(cs["perp"]), 0) + 6
                    world.adjust(o["id"], cs["perp"], trust=-8, affection=-5)
                if cs["perp"] == world.player_id and world.player.get("location") == cs["region"] and rng.random() < 0.3:
                    world.witnessed.append({"text": "저잣거리를 지나는데 사람들이 수군대다 당신을 보고 입을 다물었다."})
        elif st == "협박" and cs["perp"] == world.player_id and not w_.get("blackmailed") and world.date - cs["date"] >= 3:
            if not world.visit and world.phase == "world" and world.player.get("location") == c.get("location") and _here(world):
                w_["blackmailed"] = True
                world.visit = {"type": "blackmail", "npc": c["id"], "case": cs["id"], "amount": max(300, int(world.player["wealth"] * 0.3)) // 10 * 10,
                               "asked": False, "day": world.date}


def _investigate(world, cs):
    """관아의 수사. 흔적, 증언, 원한 관계(동기)로 혐의를 쌓는다. 엉뚱한 사람이 걸릴 수 있다."""
    rng = world.rng
    victim = world.characters.get(cs["victim"])
    if cs.get("missing") and victim and victim.get("confined"):
        # 살아서 갇혀 있는 사람: 찾는 일은 crime_b.daily가 맡는다. 마지막으로 함께 있던 사람이 의심받는다
        for w_ in cs["witnesses"]:
            if w_.get("reported") and w_["knows_face"]:
                cs["susp"][str(cs["perp"])] = cs["susp"].get(str(cs["perp"]), 0) + 2
        if world.date - cs["date"] > 150:
            cs["status"] = "cold"
        return
    if not cs["found"]:
        # 실종: 식구들이 찾아다니다 시신이 나올 수도 있다
        if rng.random() < 0.08:
            cs["found"] = True
            cs["evidence"].append("골짜기에서 나온 시신")
            from engine.simulation import world_event
            world_event(world, "body_found", [cs["victim"]], f"사라졌던 {{p:{cs['victim']}}}의 시신이 산골짜기에서 들짐승에게 파헤쳐진 채 발견되었다.", cs["region"])
        return
    if cs["poison"] and "독" not in "".join(cs["evidence"]) and rng.random() < 0.15:
        cs["evidence"].append("시신의 검게 변한 입술 (독)")
    clerk = _clerk(world, cs["region"])
    skill = clerk["attributes"]["지력"] / 100
    zeal = 0.5 + (0.5 if victim and (victim.get("importance", 3) <= 1 or victim.get("wealth", 0) > 5000) else 0) + (0.3 if cs["type"] == "murder" else 0)
    if cs.get("bribed_until", -1) >= world.date:
        zeal *= 0.2
    susp = cs["susp"]
    # 동기: 피해자에게 원한을 품은 사람들 (플레이어 포함)
    if not cs.get("motives_done"):
        cs["motives_done"] = True
        for c in world.characters.values():
            if c["alive"] and c["id"] != cs["victim"] and (c.get("location") == cs["region"] or c["id"] == cs["perp"]):
                res = world.rel(c["id"], cs["victim"])["resentment"]
                known_grudge = res >= 20 and (world.rel(cs["victim"], c["id"])["resentment"] >= 10 or rng.random() < 0.4)
                if known_grudge:
                    susp[str(c["id"])] = susp.get(str(c["id"]), 0) + res / 3
    # 흔적을 짚어 범인 쪽으로
    for e in cs["evidence"]:
        if rng.random() < skill * zeal * 0.5:
            susp[str(cs["perp"])] = susp.get(str(cs["perp"]), 0) + 8
    if cs.get("framed") and not cs.get("frame_sloppy"):
        susp[str(cs["framed"])] = susp.get(str(cs["framed"]), 0) + 6 * zeal
    elif cs.get("frame_sloppy") and rng.random() < skill * 0.4:
        susp[str(cs["perp"])] = susp.get(str(cs["perp"]), 0) + 12
    # 범인 쪽이 아니면 혐의는 조금씩 식는다
    for k in list(susp):
        if int(k) != cs["perp"]:
            susp[k] *= 0.97
    # 플레이어가 혐의를 받으면 낌새가 느껴진다
    pk = str(world.player_id)
    if susp.get(pk, 0) >= 30 and not cs.get("player_warned") and world.player.get("location") == cs["region"]:
        cs["player_warned"] = True
        world.witnessed.append({"text": "관아 포졸 둘이 이웃집을 돌며 당신에 대해 이것저것 물었다고 한다."})
    # 체포
    if susp:
        top_k, top = max(susp.items(), key=lambda kv: kv[1])
        second = max([v for k, v in susp.items() if k != top_k] or [0])
        if top >= 60 and top - second >= 15:
            _arrest(world, cs, int(top_k))
            return
    if world.date - cs["date"] > 150:
        cs["status"] = "cold"
        world.log_event("case_cold", [cs["victim"]], [f"사건 {josa(str(cs['id']), '은/는')} 범인을 찾지 못한 채 묻혔다"], visibility="secret")


def _arrest(world, cs, who):
    from engine.simulation import world_event, _die
    rng = world.rng
    p = world.player
    cs["accused"] = who
    true = who == cs["perp"]
    world.log_event("arrest", [who, cs["victim"]], [f"사건 {cs['id']}로 {{p:{who}|이/가}} 붙잡힘 ({'진범' if true else '진범이 아님'})"],
                    visibility="secret", source="범죄")
    if who == p["id"]:
        arrest_moment(world, cs)  # 곧장 옥이 아니라: 부르러 오거나 묶으러 온다. 그 자리에서 고른다
        return
    c = world.characters.get(who)
    if not c or not c["alive"]:
        cs["status"] = "cold"
        return
    cs["status"] = "punished"
    if cs["type"] == "murder":
        _die(world, c, f"{CRIME_NAME[cs['type']]} 죄로 저잣거리에서 처형됨",
             text=f"{{p:{who}|이/가}} {{p:{cs['victim']}|을/를}} 죽인 죄로 붙잡혀 저잣거리에서 목이 베였다.")
    else:
        c["health"] = clamp(c["health"] - rng.randrange(20, 40), 1, 100)
        c.setdefault("injuries", []).append("곤장 자국")
        c["wealth"] = c.get("wealth", 0) // 2
        world_event(world, "punished", [who], f"{{p:{who}|이/가}} {{p:{cs['victim']}}}의 일로 관아에 끌려가 곤장을 맞았다.", cs["region"])
    if not true:
        # 누명 쓴 사람의 식구와 벗은 억울함을 품고 진실을 캐려 한다
        for o in world.characters.values():
            r = world.rel(o["id"], who)
            if o["alive"] and ("가족" in r["types"] or "부부" in r["types"] or "벗" in r["types"]):
                o["seeking_truth"] = cs["id"]
                if cs.get("framed") == who and cs["perp"] == p["id"]:
                    world.adjust(o["id"], p["id"], resentment=10)
    if cs["perp"] == p["id"]:
        if true:
            pass
        elif cs.get("framed") == who:
            world.add_chronicle(f"{josa(world.display_name(who), '이/가')} 내 죄를 뒤집어쓰고 벌을 받았다.")


def _npc_crimes(world):
    """원한이 깊고 양심 없는 NPC는 드물게 사람을 해친다. 피해자가 플레이어의 식구일 수도 있다."""
    rng = world.rng
    from engine.simulation import _die
    p = world.player
    for c in list(world.characters.values()):
        if not c["alive"] or c["id"] == p["id"] or c.get("historical") or c["personality"]["도덕"] >= 25 or world.age_of(c["id"]) < 16:
            continue
        if rng.random() > 0.08:
            continue
        if "호색한" in c["traits"] and rng.random() < 0.3:
            from engine import crime_b
            vics = [o for o in world.characters.values() if o["alive"] and o.get("location") == c.get("location")
                    and o["gender"] != c["gender"] and crime_b.can_violate(world, o) and not o.get("historical")]
            if vics:
                crime_b.npc_violation(world, c, rng.choice(vics), c["location"])
            continue
        foes =[o for o in world.characters.values() if o["alive"] and o["id"] not in (c["id"],) and o.get("location") == c.get("location")
                and world.rel(c["id"], o["id"])["resentment"] >= 55 and not o.get("historical")]
        if not foes:
            continue
        v = rng.choice(foes)
        if v["id"] == p["id"]:
            continue  # 플레이어를 노리는 일은 원한 방문(grudge)이 맡는다
        rid = c["location"]
        witnesses = _make_witnesses(world, rid, [c["id"], v["id"]], 0.05, 0.3)
        if rng.random() < 0.55:
            _die(world, v, "밤길에 누군가에게 살해됨", text=f"{{p:{v['id']}|이/가}} 새벽 골목에서 시신으로 발견되었다. 누구 짓인지는 아무도 모른다.")
            new_case(world, "murder", c["id"], v["id"], rid, night=True, place="밤길", method="ambush",
                     evidence=["피 묻은 칼"] if rng.random() < 0.4 else [], witnesses=witnesses)
        else:
            v["health"] = clamp(v["health"] - rng.randrange(15, 35), 1, 100)
            v.setdefault("injuries", []).append("몽둥이찜질 자국")
            new_case(world, "assault", c["id"], v["id"], rid, night=True, place="밤길", method="ambush", evidence=[], witnesses=witnesses)
            if _is_kin(world, v["id"]) and p.get("location") == rid:
                world.witnessed.append({"text": f"{josa(v.get('family', {}).get('of_player', '식구'), '이/가')} 밤길에 누군가에게 몽둥이로 얻어맞고 돌아왔다. 얼굴이 퉁퉁 부었다."})


# ------------------------------------------------------------ 내 식구가 당한 일을 캔다

def probe(world, cid):
    from engine.simulation import pass_days
    rng = world.rng
    p = world.player
    cs = case(world, cid)
    facts = []
    passed = pass_days(world, 3)
    cs["probes"] = cs.get("probes", 0) + 1
    sharp = p["attributes"]["지력"] / 100
    found = []
    for e in cs["evidence"]:
        if rng.random() < 0.3 + sharp / 2:
            found.append(e)
    talked = [w_ for w_ in cs["witnesses"] if w_["stance"] in ("소문", "고발") or (w_["stance"] == "침묵" and rng.random() < 0.15)]
    # 두 번째·세 번째 조사는 다른 쪽으로 판다 (GPT 점검: 같은 조사 문구가 그대로 다시 나왔다)
    n = cs["probes"]
    days = calendar.days_words(passed)
    facts.append(f"{days} 동안 그날 일을 물으며 다녔다." if n == 1 else
                 f"{days} 동안, 이번에는 처음에 말을 아끼던 이웃들을 다시 찾아갔다. 그 밤에 늦게 들어온 사람, 그 뒤로 갑자기 씀씀이가 커진 사람을 물었다."
                 if n == 2 else
                 f"{days} 동안 마지막으로 장터와 주막을 돌며, 그 일 뒤로 낯빛이 달라진 사람을 찾았다.")
    seen_ev = set(cs.get("found_ev") or [])
    new_ev = [e for e in found if e not in seen_ev]
    cs["found_ev"] = sorted(seen_ev | set(found))
    if new_ev:
        facts.append(("눈에 걸린 것: " if n == 1 else "새로 눈에 걸린 것: ") + ", ".join(new_ev) + ".")
    elif found and n > 1:
        facts.append("앞서 본 흔적(" + ", ".join(sorted(seen_ev)) + ") 말고는 새로 걸린 것이 없었다.")
    guess = None
    if talked and rng.random() < 0.5 + sharp / 3:
        w_ = rng.choice(talked)
        if w_["knows_face"]:
            guess = cs["perp"]
            facts.append(f"{josa(world.display_name(w_['id']), '이/가')} 머뭇거리다 털어놓았다. 그날 밤 {josa(_name(world, cs['perp']), '을/를')} 보았다고.")
            world.rel(p["id"], cs["perp"])["knows_name"] = True
        else:
            facts.append(f"{josa(world.display_name(w_['id']), '이/가')} 무언가를 보긴 했는데, 얼굴은 못 보았다고 했다.")
    if not guess and cs["susp"]:
        # 소문과 원한 관계로 짐작해 본다 (틀릴 수 있다)
        k, v = max(cs["susp"].items(), key=lambda kv: kv[1] + rng.randrange(0, 20))
        if int(k) != p["id"] and int(k) in world.characters and v > 8:
            guess = int(k)
            facts.append(f"이리저리 맞춰 보니 {josa(_name(world, guess), '이/가')} 수상하다. 평소 피해자와 사이가 나빴다고 한다. 그러나 확실한 증거는 없다.")
    if guess:
        cs.setdefault("player_guess", guess)
        cs["player_guess"] = guess
        world.log_event("probe", [p["id"], guess], [f"플레이어가 사건 {cs['id']}의 범인으로 {{p:{guess}|을/를}} 의심하게 됨 "
                                                     f"({'맞음' if guess == cs['perp'] else '틀림'})"], visibility="secret")
        cs["probed_done"] = True
        world.visit = {"type": "blackmail", "npc": guess, "case": cs["id"], "mode": "revenge", "asked": False, "day": world.date, "intro_done": True}
        world.phase = "visit"
        facts += _revenge_intro(world)
    else:
        facts.append("아무것도 잡히지 않았다." if cs["probes"] < 3 else "더 캐 봐도 나올 것이 없어 보인다.")
        if cs["probes"] >= 3:
            cs["probed_done"] = True
    return {"scene_type": "time_skip" if not guess else "visit", "facts": facts, "focus_npc": guess}


def _revenge_intro(world):
    v = world.visit
    return [f"이제 {josa(world.display_name(v['npc']), '을/를')} 어찌할지 정해야 한다."]


# ------------------------------------------------------------ 찾아옴: 협박꾼 / 복수할지

def intro(world):
    v = world.visit
    if v.get("mode") == "revenge":
        return _revenge_intro(world)
    name = world.display_name(v["npc"])
    return [f"{josa(name, '이/가')} 슬그머니 다가와 목소리를 낮추었다. 그날 밤 일을 다 보았다고 했다.",
            f"입을 다물어 주는 값으로 {v['amount']:,}전을 내라고 한다. 웃고 있었지만 눈은 웃지 않았다."]


def visit_candidates(world):
    v = world.visit
    if v.get("mode") == "revenge":
        out = [("v_rv_report", "들은 것을 들고 관아에 고발한다"),
               ("v_rv_confront", "찾아가 따져 묻는다"),
               ("v_rv_kill", "관아에 맡길 수 없다. 내 손으로 갚는다"),
               ("v_rv_drop", "확실하지 않으니 덮어 둔다")]
    else:
        out = [("v_bm_pay", f"군말 없이 {v['amount']:,}전을 준다"),
               ("v_bm_haggle", "절반만 주겠다고 흥정한다"),
               ("v_bm_threat", "도리어 목숨이 아깝지 않으냐고 을러댄다"),
               ("v_bm_kill", "웃으며 받아들이는 척하고, 밤에 처리한다"),
               ("v_bm_deny", "무슨 소리냐며 시치미를 뗀다")]
    return [{"id": i, "label": l, "hint": "은밀한 일"} for i, l in out]


def visit_resolve(world, aid):
    v = world.visit
    rng = world.rng
    p = world.player
    c = world.characters[v["npc"]]
    name = world.display_name(c["id"])
    cs = case(world, v["case"])
    facts = []

    def end():
        world.visit = None
        world.phase = "world"

    if v.get("mode") == "revenge":
        if aid == "v_rv_report":
            cs["susp"][str(c["id"])] = cs["susp"].get(str(c["id"]), 0) + 35
            facts.append(f"관아에 가서 {josa(name, '이/가')} 범인이라고 고했다. 아전은 붓을 들어 적었다.")
            _investigate(world, cs)
        elif aid == "v_rv_confront":
            guilty = c["id"] == cs["perp"]
            if guilty and rng.random() < 0.5:
                facts.append(f"{josa(name, '은/는')} 눈을 피하며 말을 더듬었다. 틀림없다.")
                cs["susp"][str(c["id"])] = cs["susp"].get(str(c["id"]), 0) + 15
            else:
                facts.append(f"{josa(name, '은/는')} 펄쩍 뛰며 억울하다고 소리쳤다." + ("" if guilty else " 정말 아닌 것 같기도 하다."))
            world.adjust(c["id"], p["id"], resentment=15, affection=-15)
        elif aid == "v_rv_kill":
            end()
            res = _do_violence(world, c, "ambush", kill=True)
            world.log_event("revenge", [p["id"], c["id"]], [f"플레이어가 사건 {cs['id']}의 복수로 {{p:{c['id']}|을/를}} 해침 "
                                                             f"({'진범' if c['id'] == cs['perp'] else '진범이 아니었음'})"], visibility="secret")
            return {"scene_type": "crime", "facts": res["facts"]}
        else:
            facts.append("확실하지 않은 일로 사람을 잡을 수는 없다. 가슴에 묻어 두었다.")
        end()
        return {"scene_type": "visit", "facts": facts, "focus_npc": c["id"]}
    w_entry = next((x for x in cs["witnesses"] if x["id"] == c["id"]), None) if cs else None
    if aid == "v_bm_pay":
        amt = min(v["amount"], p["wealth"])
        p["wealth"] -= amt
        c["wealth"] += amt
        if w_entry:
            w_entry["stance"] = "침묵"
            w_entry["paid"] = w_entry.get("paid", 0) + 1
            w_entry["blackmailed"] = rng.random() < 0.5  # 반쯤은 다시 찾아온다
            if not w_entry["blackmailed"]:
                w_entry["silenced"] = True
        facts.append(f"{amt:,}전을 건넸다. {josa(name, '은/는')} 돈을 세어 보고 흡족하게 웃었다. 이걸로 끝일지는 모를 일이다.")
    elif aid == "v_bm_haggle":
        if rng.random() < 0.5:
            amt = min(v["amount"] // 2, p["wealth"])
            p["wealth"] -= amt
            c["wealth"] += amt
            if w_entry:
                w_entry["stance"] = "침묵"
            facts.append(f"{josa(name, '은/는')} 한참 노려보더니 {amt:,}전을 받고 물러갔다.")
        else:
            if w_entry:
                w_entry["stance"] = "고발"
            facts.append(f"{josa(name, '은/는')} 그렇다면 관아에 가서 이야기하겠다며 돌아섰다.")
    elif aid == "v_bm_threat":
        if rng.random() < 0.4 + p["attributes"]["무력"] / 300:
            if w_entry:
                w_entry["stance"], w_entry["silenced"] = "침묵", True
            world.adjust(c["id"], p["id"], fear=30)
            facts.append(f"{josa(name, '은/는')} 얼굴이 하얘져서 없던 일로 하자며 꽁무니를 뺐다.")
        else:
            if w_entry:
                w_entry["stance"] = "고발"
            facts.append(f"{josa(name, '은/는')} 코웃음을 치며, 내가 죽으면 관아에 가도록 이미 말해 두었다고 했다.")
            if w_entry:
                w_entry["told"].append(_clerk(world, cs["region"])["id"])
    elif aid == "v_bm_kill":
        end()
        res = _do_violence(world, c, "ambush", kill=True)
        if w_entry and not c["alive"]:
            w_entry["silenced"] = True
        return {"scene_type": "crime", "facts": ["웃으며 다음에 주겠다고 달래 보냈다. 그리고 밤을 기다렸다."] + res["facts"]}
    else:
        if w_entry and rng.random() < 0.5:
            w_entry["stance"] = "고발"
        facts.append(f"{josa(name, '은/는')} 그래, 두고 보자며 침을 뱉고 갔다.")
    end()
    return {"scene_type": "visit", "facts": facts, "focus_npc": c["id"]}


# ------------------------------------------------------------ 옥: 체포, 심문, 판결

def _fresh_mark(world):
    """가해자 몸에 남은, 아직 아물지 않은 할퀸·물린 자국."""
    p = world.player
    cur = (p["appearance"].get("current") or {}).get("injuries") or []
    return next((x for x in cur if "손톱자국" in x or "이빨 자국" in x), None)


def _is_colleague(world, cid):
    D = world.player.get("duty") or {}
    return cid in [D.get("chief")] + list(D.get("mates") or [])


def arrest_moment(world, cs, mode=None, region=None, lead=None):
    """관아가 주인공을 잡으러 온다. 증거가 약하면 '현위께서 부르시오'(부름), 강하면 오랏줄(묶음).
    같은 관아의 병졸이면 오는 사람은 동료다. 그 자리에서 버티거나 말을 맞추거나 달아나거나 칼을 뽑을 수 있다."""
    from engine import duty, towns
    p = world.player
    region = region or cs["region"]
    if p.get("location") != region:
        # 그 고을에 없다: 잡으러 갈 수 없으니 방을 붙인다
        from engine import wanted
        cs["status"] = "fled"
        wanted.post(world, cs["type"], cs["region"], case_id=cs["id"])
        world.flags.setdefault("wanted_in", []).append(cs["region"])
        return
    strength = _evidence_strength(world, cs) + (15 if _fresh_mark(world) else 0)
    if mode is None:
        mode = "summon" if strength < 45 else "bind"
    officers = []
    if duty.is_soldier(world) and region == p["home"]:
        D = duty.ensure(world)
        live = [m for m in D["mates"] if world.characters[m]["alive"]]
        officers = live[:1] if mode == "summon" else ([D["chief"]] + live[:1])
    if not officers:
        for _ in range(1 if mode == "summon" else 2):
            o = towns._npc(world, "포졸", gender="male", age=world.rng.randrange(22, 40), ft="군인")
            o["occupation"] = "관아 포졸"
            o["attributes"]["무력"] = clamp(o["attributes"]["무력"] + world.rng.randrange(5, 20), 35, 70)
            officers.append(o["id"])
    cs["status"] = "trial"  # 잡으러 온 동안 다시 수사하지 않는다
    world.flags["arrest"] = {"case": cs["id"], "mode": mode, "officers": officers, "region": region}
    world.visit = None
    world.talking_to = None
    world.phase = "arrest"
    v = world.characters.get(cs["victim"])
    vname = world.display_name(v["id"]) if v else "그"
    nl = [world.characters[o]["name"] for o in officers]
    names = (josa(nl[0], "와/과") + " " + nl[1]) if len(nl) > 1 else nl[0]
    mate = _is_colleague(world, officers[0])
    if mode == "summon":
        o = world.characters[officers[0]]
        text = (f"{josa(o['name'], '이/가')} 문간에 와 있었다. " + ("같이 순라를 도는 사이였지만, 오늘은 눈을 똑바로 마주치지 않았다. " if mate else "")
                + f"'현위께서 부르시오. {vname}의 일로 물어볼 게 있다 하오.' 오랏줄은 들고 있지 않았다.")
    else:
        text = (f"새벽에 {josa(names, '이/가')} 오랏줄을 들고 들이닥쳤다. " + ("어제까지 같이 창을 메던 얼굴들이었다. " if mate else "")
                + f"'{vname}의 일로 너를 묶어 가라는 현위의 명이다.'")
    world.witnessed.append({"text": " ".join(list(lead or []) + [text]), "raw": True, "stop": True})


def arrest_candidates(world):
    A_ = world.flags.get("arrest") or {}
    if not A_:
        return [{"id": "a_submit", "label": "가만히 있는다", "hint": ""}]
    p = world.player
    offs = [world.characters[o] for o in A_["officers"]]
    o = offs[0]
    mate = _is_colleague(world, o["id"])
    mark = _fresh_mark(world)
    out = []
    if A_["mode"] == "summon":
        out.append(("a_go", f"태연히 {josa(o['name'], '을/를')} 따라가 모르는 일이라고 잡아뗀다"))
        if mark:
            part = mark.split("의")[0]
            out.append(("a_hide", f"{part}의 자국을 " + ("머릿수건을 눌러써 가리고" if part == "얼굴" else "옷깃과 소매로 가리고") + " 따라간다"))
        if mate:
            out.append(("a_alibi", f"{o['name']}에게 그날 밤 함께 있었다고 말을 맞춰 달라고 한다"))
        out.append(("a_flee", "뒷문으로 빠져 그길로 고을을 뜬다"))
        out.append(("a_fight", f"칼자루를 쥔다. {o['name']} 하나쯤은…"))
    else:
        out.append(("a_submit", "순순히 오랏줄을 받는다"))
        if any(_is_colleague(world, x["id"]) for x in offs):
            out.append(("a_plead", f"{o['name']}에게 한 번만 눈감아 달라고 매달린다"))
        out.append(("a_break", "오랏줄을 뿌리치고 달아난다"))
        out.append(("a_fight", "칼을 뽑아 둘을 상대한다" if len(offs) > 1 else "칼을 뽑는다"))
    return [{"id": i, "label": l, "hint": "붙잡히는 순간"} for i, l in out[:5]]


def _flee(world, cs, killed_officer=False):
    """고을을 떠 쫓기는 몸이 된다."""
    from engine import wanted
    p = world.player
    cs["status"] = "fled"
    world.flags.pop("arrest", None)
    world.phase = "world"
    wanted.post(world, "관원 살해" if killed_officer else cs["type"], cs["region"], case_id=cs["id"])
    world.flags.setdefault("wanted_in", []).append(cs["region"])
    if p.get("occupation") == "현의 병졸":
        p["occupation"] = None
        p["duty"] = None
    nb = sorted(REGIONS[cs["region"]]["neighbors"].items(), key=lambda kv: kv[1])[0][0]
    p["location"] = nb
    from engine.simulation import pass_days
    pass_days(world, 2)
    return f"밤새 산길을 타고 달려 {REGIONS[nb]['name']} 땅에 들어섰다. 이제 고향 관아에는 방이 붙을 것이다."


def arrest_resolve(world, aid):
    from engine import duty, towns, growth
    from engine.simulation import _die
    rng = world.rng
    p = world.player
    A_ = world.flags.get("arrest") or {}
    cs = case(world, A_.get("case")) if A_ else None
    if not cs:
        world.phase = "world"
        return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}
    offs = [world.characters[o] for o in A_["officers"]]
    o = offs[0]
    strength = _evidence_strength(world, cs)
    mark = _fresh_mark(world)
    facts = []

    def to_jail(extra=0, text="현위는 옥에 가두라 했다."):
        world.flags.pop("arrest", None)
        cs["status"] = "open"
        _jail_player(world, cs, text=text)
        J = ensure(world)["jail"]
        J["extra"] = extra
        return {"scene_type": "jail", "facts": facts}

    if aid in ("a_go", "a_hide", "a_alibi"):
        wei = None
        D = p.get("duty") or {}
        if D.get("wei") in world.characters:
            wei = world.characters[D["wei"]]
        wn = f"현위 {wei['name']}" if wei else "현위"
        facts.append(f"관아 마당에 꿇어앉았다. {josa(wn, '이/가')} 붓을 내려놓고 그날 밤 어디 있었느냐고 물었다.")
        s = strength
        if mark:
            if aid == "a_hide":
                if wei and wei["attributes"]["지력"] >= 65 and rng.random() < 0.4:
                    s += 30
                    facts.append(f"현위가 문득 가까이 와 보라 했다. 가렸던 {josa(mark, '이/가')} 드러났다. 마당이 조용해졌다.")
                else:
                    facts.append("가린 자리를 신경 쓰지 않는 척 꼿꼿이 앉아 있었다. 아무도 그쪽을 눈여겨보지 않았다.")
            else:
                s += 20
                facts.append(f"현위의 눈길이 {mark}에 한참 머물렀다.")
        if aid == "a_alibi":
            r = world.rel(o["id"], p["id"])
            if rng.random() < (0.7 if r["affection"] >= 20 else 0.35):
                s -= 30
                world.adjust(o["id"], p["id"], trust=-5)
                world.log_event("alibi", [p["id"], o["id"]], [f"[진실] {{p:{o['id']}|이/가}} 플레이어의 거짓 알리바이를 서 줌 (사건 {cs['id']})"], visibility="secret")
                facts.append(f"{josa(o['name'], '이/가')} 그날 밤 둘이 성문 곁 초소에서 밤을 새웠다고 말했다. 목소리가 조금 떨렸다.")
            else:
                s += 25
                world.adjust(o["id"], p["id"], trust=-20, affection=-10)
                facts.append(f"{josa(o['name'], '은/는')} 한참 머뭇거리더니 고개를 저었다. '나는 그날 밤 이 사람을 못 봤습니다.'")
        s -= (p["attributes"]["매력"] + p["attributes"]["지력"]) // 12
        if s < 40:
            world.flags.pop("arrest", None)
            world.phase = "world"
            cs["status"] = "open"
            cs["susp"][str(p["id"])] = 25
            facts.append("현위는 한참 노려보더니, 증좌가 모자라다며 돌아가라 했다. '다만 이 고을을 뜰 생각은 마라.'")
            world.flags["released_day"] = world.date
            world.add_chronicle("관아에 불려 갔다가 돌아왔다.")
            return {"scene_type": "routine", "facts": facts}
        facts.append("잡아떼는 말이 통하지 않았다. 현위가 손을 들자 포졸들이 오랏줄을 가져왔다.")
        return to_jail(10)
    if aid == "a_submit":
        facts.append("두 손을 내밀었다. 손목에 오랏줄이 감겼다.")
        return to_jail()
    if aid == "a_plead":
        mates = [x for x in offs if _is_colleague(world, x["id"])]
        m = mates[0]
        r = world.rel(m["id"], p["id"])
        if r["affection"] >= 25 and m["personality"]["도덕"] < 60 and rng.random() < 0.45:
            world.log_event("let_go", [p["id"], m["id"]], [f"[진실] {{p:{m['id']}|이/가}} 플레이어를 놓아줌"], visibility="secret")
            facts.append(f"{josa(m['name'], '은/는')} 이를 악물더니 오랏줄을 헐겁게 맸다. '뒷간 간다 하고 나가라. 나는 모르는 일이다.'")
            facts.append(_flee(world, cs))
            return {"scene_type": "danger_resolved", "facts": facts}
        facts.append(f"{josa(m['name'], '은/는')} 눈을 피했다. '나도 처자식이 있네.' 오랏줄이 단단히 조여졌다.")
        return to_jail()
    if aid in ("a_flee", "a_break"):
        odds = (0.6 + p["attributes"]["지력"] / 400) if aid == "a_flee" else (0.2 + (p["attributes"]["무력"] + p["attributes"]["지력"]) / 500)
        if rng.random() < odds:
            facts.append("뒷문을 빠져나가 담을 넘었다. 등 뒤에서 고함이 터졌지만 골목은 이미 어두웠다." if aid == "a_flee"
                         else "오랏줄을 쥔 손을 뿌리치고 어깨로 들이받았다. 포졸이 나동그라진 사이 골목으로 내달렸다.")
            facts.append(_flee(world, cs))
            return {"scene_type": "danger_resolved", "facts": facts}
        crime_beat = _beat
        crime_beat(world, 8, 18)
        facts.append("몇 걸음 못 가 뒷덜미를 잡혔다. 흙바닥에 짓눌린 채 몽둥이가 쏟아졌다.")
        return to_jail(25, "달아나려 한 죄까지 얹혔다.")
    if aid == "a_fight":
        mu = max(x["attributes"]["무력"] for x in offs) + (8 if len(offs) > 1 else 0)
        won = towns._won_fight(world, mu)
        growth.combat(world, mu, won, 1.0)
        if won:
            dead = offs[: (2 if len(offs) > 1 and rng.random() < 0.5 else 1)]
            for x in dead:
                _die(world, x, "관아 일로 왔다가 칼에 맞아 죽음", text=f"{{p:{x['id']}|이/가}} 죄인을 잡으러 갔다가 칼에 맞아 숨졌다.")
            nm = ", ".join(x["name"] for x in dead)
            facts.append(f"칼을 뽑았다. 짧은 실랑이 끝에 {josa(nm, '이/가')} 피를 쏟으며 쓰러졌다." +
                         (" 어제까지 같이 창을 메던 얼굴이었다." if any(_is_colleague(world, x["id"]) for x in dead) else ""))
            for x in dead:
                new_case(world, "murder", p["id"], x["id"], cs["region"], night=False, place="집 앞", method="ambush",
                         evidence=["관아 포졸의 시신"], witnesses=[])
            p.setdefault("guilt", []).extend(x["id"] for x in dead)
            facts.append(_flee(world, cs, killed_officer=True))
            world.add_chronicle("잡으러 온 관아 사람을 베고 달아났다.")
            return {"scene_type": "danger_resolved", "facts": facts}
        towns._hurt(world, 15, 30, "칼에 베인 상처")
        facts.append("칼을 뽑았지만 상대가 한 수 빨랐다. 팔뚝이 베이고 칼이 흙바닥에 떨어졌다. 짓밟히며 묶였다.")
        return to_jail(40, "관아 사람에게 칼을 뽑은 죄까지 얹혔다.")
    return to_jail()


def _jail_player(world, cs, text=None):
    C = ensure(world)
    p = world.player
    cs["status"] = "trial"  # 재판이 끝날 때까지 다시 수사하지 않는다
    C["jail"] = {"case": cs["id"], "since": world.date, "tortured": 0, "confessed": False, "bribed": False, "denials": 0}
    world.visit = None
    world.talking_to = None
    world.phase = "jail"
    p["location"] = cs["region"]
    world.add_chronicle(f"{REGIONS[cs['region']]['name']} 관아에 붙잡혀 옥에 갇혔다.")
    world.witnessed.append({"text": text or "새벽에 포졸들이 문을 걷어차고 들이닥쳤다. 손목에 오랏줄이 감겼다."})


def jail_intro(world):
    J = ensure(world)["jail"]
    cs = case(world, J["case"])
    v = world.characters.get(cs["victim"])
    vname = world.display_name(v["id"]) if v else "누군가"
    return [f"관아 옥에 갇혔다. 죄목은 {vname}에 대한 {CRIME_NAME[cs['type']]}이다.",
            "축축한 짚 위에 앉아 있으면 옆 칸에서 앓는 소리가 들린다. 내일 아침이면 심문이 시작된다."]


def jail_candidates(world):
    J = ensure(world)["jail"]
    if J.get("execution"):
        out = [("j_escape", "죽기 전에 한 번은 옥을 깨고 달아나 본다"),
               ("j_letter", "식구에게 남길 마지막 글을 쓴다"),
               ("j_wait_exec", "눈을 감고 그날을 기다린다")]
        if world.player["wealth"] >= 2000:
            out.insert(1, ("j_bribe_escape", "가진 돈을 다 털어 옥졸에게 문을 열어 달라 한다"))
        return [{"id": i, "label": l, "hint": "사형을 기다리는 몸"} for i, l in out]
    out = [("j_deny", "끝까지 아니라고 버틴다"),
           ("j_confess", "죄를 털어놓고 처분을 기다린다")]
    if world.player["wealth"] >= 500 and not J["bribed"]:
        out.append(("j_bribe", "옥졸을 통해 아전에게 뇌물을 넣는다"))
    out.append(("j_blame", "다른 사람이 한 짓이라고 둘러댄다"))
    out.append(("j_escape", "옥졸이 조는 틈을 노려 옥을 깨고 달아난다"))
    return [{"id": i, "label": l, "hint": "옥에 갇힌 몸"} for i, l in out]


def _evidence_strength(world, cs):
    true = cs["perp"] == world.player_id
    s = len(cs.get("testimony", [])) * 30 + len(cs["evidence"]) * 10 + (cs["rumors"] * 3)
    J = ensure(world).get("jail") or {}
    if J.get("case") == cs["id"]:
        s += J.get("extra", 0)  # 달아나려 했거나 칼을 뽑은 죄
    if not true:
        s //= 3
    return s


def jail_resolve(world, aid):
    from engine.simulation import pass_days
    rng = world.rng
    p = world.player
    C = ensure(world)
    J = C["jail"]
    cs = case(world, J["case"])
    facts = []
    strength = _evidence_strength(world, cs)
    if aid == "j_wait_exec":
        pass_days(world, max(1, J["execution"] - world.date))
        return {"scene_type": "death" if world.phase == "dead" else "jail", "facts": ["날이 밝았다. 옥문이 열리고 포졸들이 들어왔다."]}
    if aid == "j_letter":
        J["letter"] = True
        pass_days(world, 1)
        kin = [c for c in world.characters.values() if c["alive"] and _is_kin(world, c["id"])]
        for c in kin:
            world.adjust(c["id"], p["id"], affection=5)
        facts.append("옥졸에게 붓을 빌려, 남을 식구들에게 몇 줄을 적었다. 글씨가 자꾸 흔들렸다.")
        return {"scene_type": "jail", "facts": facts}
    if aid == "j_bribe_escape":
        amt = p["wealth"]
        p["wealth"] = 0
        if rng.random() < 0.55:
            aid = "j_escape_sure"
        else:
            facts.append(f"{amt:,}전은 옥졸의 품으로 사라졌고, 문은 열리지 않았다.")
            return {"scene_type": "jail", "facts": facts}
    if aid in ("j_escape", "j_escape_sure"):
        if aid == "j_escape_sure" or rng.random() < 0.12 + (p["attributes"]["무력"] + p["attributes"]["지력"]) / 600:
            C["jail"] = None
            world.phase = "world"
            world.flags["wanted"] = True
            world.flags.setdefault("wanted_in", []).append(cs["region"])
            cs["status"] = "fled"
            nb = sorted(REGIONS[cs["region"]]["neighbors"].items(), key=lambda kv: kv[1])[0][0]
            p["location"] = nb
            world.add_chronicle("옥을 깨고 달아나 쫓기는 몸이 되었다.")
            return {"scene_type": "danger_resolved", "facts": ["옥졸의 허리춤에서 열쇠를 낚아채고 담을 넘었다. 밤새 달려 이웃 고을까지 왔다. 이제 고향에는 돌아갈 수 없다."]}
        _beat(world, 15, 30)
        facts.append("담장 위에서 붙잡혀 끌려 내려왔다. 모진 매가 쏟아지고, 발에 차꼬가 채워졌다.")
        if J.get("execution"):
            J["execution"] = min(J["execution"], world.date + 3)
            return {"scene_type": "jail", "facts": facts + ["형 집행이 앞당겨졌다."]}
        return _judge(world, cs, facts, strength + 30)
    if aid == "j_bribe":
        amt = max(500, p["wealth"] // 3)
        p["wealth"] -= amt
        J["bribed"] = True
        clerk = _clerk(world, cs["region"])
        if "청렴" in clerk["traits"] or "강직" in clerk["traits"]:
            facts.append("뇌물은 도리어 화를 불렀다. 아전은 죄 지은 자가 아니면 왜 돈을 쓰겠느냐고 했다.")
            strength += 20
        else:
            facts.append(f"{amt:,}전이 옥졸의 손을 거쳐 아전에게 들어갔다. 심문하는 목소리가 한결 누그러졌다.")
            strength = int(strength * 0.4)
        world.log_event("jail_bribe", [p["id"], clerk["id"]], [f"플레이어가 옥에서 {amt}전 뇌물을 씀"], visibility="secret")
        return {"scene_type": "jail", "facts": facts}
    if aid == "j_blame":
        others = [k for k in cs["susp"] if int(k) != p["id"] and int(k) in world.characters and world.characters[int(k)]["alive"]]
        if others and rng.random() < 0.3 + p["attributes"]["지력"] / 300:
            o = max(others, key=lambda k: cs["susp"][k])
            cs["susp"][o] += 30
            cs["susp"][str(p["id"])] = max(0, cs["susp"].get(str(p["id"]), 0) - 25)
            cs["framed"] = int(o)
            facts.append(f"그날 밤 {josa(_name(world, int(o)), '을/를')} 보았다고 둘러댔다. 아전의 눈빛이 흔들렸다.")
            world.log_event("frame_truth", [p["id"], int(o)], [f"[진실] 옥에서 플레이어가 {{p:{o}}}에게 죄를 떠넘김"], visibility="secret")
            strength = int(strength * 0.5)
        else:
            facts.append("둘러댄 말은 앞뒤가 맞지 않았다. 아전이 책상을 내리쳤다.")
            strength += 15
    if aid == "j_deny":
        # 심문이 거듭될수록 달라진다 (GPT 점검: 두 번째 부인에도 같은 글이 나왔다)
        k = J["denials"]
        facts.append("끝까지 아니라고 했다. 아전은 붓을 든 채 한참 말이 없더니, 그 말을 그대로 공초(供招)에 적었다." if k == 0 else
                     "어제 한 말을 되풀이했다. 아전이 어제 받아 적은 공초를 펼쳐 놓고 한 줄씩 짚었다. "
                     "'어제는 해 질 녘이라더니 오늘은 밤이라 하는구나.' 말 한마디 한마디가 덫이 되어 돌아왔다." if k == 1 else
                     "세 번째 심문에는 현령이 몸소 나와 앉았다. 같은 말을 끝까지 들은 그는 붓을 내려놓았다. '더 들을 것이 없다.'")
    if aid == "j_blame" and J["denials"] > 0 and cs.get("framed"):
        facts.append("앞서 둘러댄 이름을 또 꺼냈다. 아전은 이번에는 대꾸도 없이 그 사람을 불러오라 일렀다.")
    if aid in ("j_deny", "j_blame"):
        J["denials"] += 1
        # 자백을 받아 내려고 고문을 하기도 한다 (한나라 법에서도 심문에 매를 썼다). 큰 죄일수록 모질다
        harsh = cs["type"] == "murder"
        if strength >= 30 and rng.random() < (0.6 if harsh else 0.3):
            J["tortured"] += 1
            _beat(world, 12, 25) if harsh else _beat(world, 6, 14)
            facts.append("형틀에 묶여 매를 맞았다. 살갗이 터지고 정신이 아득해졌다." if J["tortured"] < 2 else
                         "주리를 틀렸다. 뼈가 어긋나는 소리가 제 귀에 들렸다.")
            if J["tortured"] >= 2:
                p["injuries"].append("주리를 틀린 정강이")
            if p["health"] <= 15 and rng.random() < 0.5:
                facts.append("더는 견딜 수 없었다. 시키는 대로 하겠다고 했다.")
                J["confessed"] = True
        pass_days(world, 5)
        if world.phase != "jail":
            return {"scene_type": "jail", "facts": facts}
        if J["denials"] >= 3 or J["confessed"]:
            return _judge(world, cs, facts, strength + (40 if J["confessed"] else 0))
        facts.append("다시 옥으로 끌려 들어갔다. 심문은 내일도 이어진다.")
        return {"scene_type": "jail", "facts": facts}
    if aid == "j_confess":
        J["confessed"] = True
        facts.append("모든 것을 털어놓았다." if cs["perp"] == p["id"] else "하지도 않은 일을 했다고 말했다. 더 맞기 싫었다.")
        return _judge(world, cs, facts, strength + 60)
    return {"scene_type": "jail", "facts": facts}


def _beat(world, lo, hi):
    """매질. 심문의 매로 바로 죽지는 않게 하되(바닥 8), 이미 쇠약하면 곤장 끝에 숨이 끊어질 수 있다(_judge)."""
    p = world.player
    p["health"] = clamp(p["health"] - world.rng.randrange(lo, hi), 8, 100)
    p["injuries"].append("매질 자국")
    A.change_current(p["appearance"], "injuries", list(p["injuries"]), "심문", world.date_text(False))


def _judge(world, cs, facts, strength):
    """판결. 증거가 약하면 풀려난다. 살인은 사형이지만 돈으로 죄를 속(贖)하거나 대사면을 만날 수도 있다."""
    rng = world.rng
    p = world.player
    C = ensure(world)
    J = C["jail"]
    guilty_verdict = strength >= 50
    true = cs["perp"] == p["id"]
    world.log_event("verdict", [p["id"]], [f"사건 {cs['id']} 판결: {'유죄' if guilty_verdict else '무죄 방면'} (실제로 {'범인' if true else '범인 아님'})"],
                    visibility="secret", source="범죄")
    if not guilty_verdict:
        C["jail"] = None
        world.phase = "world"
        cs["susp"][str(p["id"])] = 0
        cs["status"] = "acquitted"
        facts.append("증거가 모자랐다. 아전은 다음에 걸리면 살아 나가지 못할 거라며 옥문을 열어 주었다. 절뚝이며 관아를 나와 집으로 돌아왔다. 풀려난 것이다.")
        from engine import duty
        d_line = duty.after_release(world)
        if d_line:
            facts.append(d_line)
        world.add_chronicle("옥에서 풀려났다.")
        return {"scene_type": "routine", "facts": facts}
    cs["status"] = "punished"
    cs["accused"] = p["id"]
    rid = cs["region"]
    world.flags.setdefault("infamy", {}).setdefault(rid, 0)
    world.flags["infamy"][rid] += 15 if cs["type"] == "murder" else 5
    for c in world.present_npcs(rid):
        world.adjust(c["id"], p["id"], trust=-20, affection=-10, fear=5)
    if PUNISH.get(cs["type"]) == "death":
        ransom = 20000 if p.get("family_type") in ("호족", "명문") else 0
        if ransom and p["wealth"] >= ransom:
            p["wealth"] -= ransom
            C["jail"] = None
            world.phase = "world"
            world.flags["released_day"] = world.date
            facts.append(f"사형이 떨어졌으나, 집안이 나서서 {ransom:,}전을 바쳐 죽을죄를 속(贖)했다. 목숨은 건졌지만 이 고을에서 얼굴을 들고 다니기는 어렵다.")
            world.add_chronicle("살인죄로 사형을 받았으나 돈으로 죄를 속하고 풀려났다.")
            return {"scene_type": "routine", "facts": facts}
        facts.append("판결이 내려졌다. 사람을 죽인 자는 죽는다. 저잣거리에서 목을 벤다고 했다.")
        J["execution"] = world.date + rng.randrange(10, 30)
        return {"scene_type": "jail", "facts": facts}
    # 곤장과 배상
    weak = p["health"] <= 20
    _beat(world, 10, 25)
    pay = min(p["wealth"], (cs.get("amount", 0) * 2) + 300)
    p["wealth"] -= pay
    v = world.characters.get(cs["victim"])
    if v:
        v["wealth"] = v.get("wealth", 0) + pay
    C["jail"] = None
    world.phase = "world"
    facts.append(f"곤장을 맞고, 피해를 갚는 값으로 {pay:,}전을 물었다. 다리를 끌며 관아 문을 나섰다. 옥살이는 끝났다.")
    from engine import duty
    d_line = duty.after_release(world)
    if d_line:
        facts.append(d_line)
    world.add_chronicle(f"{CRIME_NAME[cs['type']]} 죄로 곤장을 맞았다.")
    if weak and rng.random() < 0.25:
        from engine import life
        life.player_dies(world, "심문 끝에 쇠약해진 몸으로 곤장을 맞다가 숨이 끊어졌다")
    return {"scene_type": "routine", "facts": facts}


def _jail_tick(world):
    """옥에 있는 동안. 대사면이 내리면 풀려난다(184년 12월 중평 개원 때 천하에 대사면). 날이 되면 형이 집행된다."""
    C = ensure(world)
    J = C["jail"]
    p = world.player
    if not J or not p["alive"]:
        return
    p["health"] = clamp(p["health"] - 0.3, 1, 100)
    if "zhongping" in world.history["fired"] and not J.get("amnesty_checked"):
        fired_day = next((n["date"] for n in world.news if n["id"] == "zhongping"), None)
        if fired_day is not None and fired_day >= J["since"]:
            J["amnesty_checked"] = True
            C["jail"] = None
            world.phase = "world"
            case(world, J["case"])["status"] = "amnesty"
            world.flags["released_day"] = world.date
            world.witnessed.append({"text": "조정이 연호를 고치고 천하에 대사면을 내렸다. 옥문이 열렸다. 죽은 줄 알았던 목숨이다."})
            world.add_chronicle("대사면으로 옥에서 풀려났다.")
            return
    if J.get("execution") and world.date >= J["execution"]:
        C["jail"] = None
        from engine import life
        life.player_dies(world, "살인죄로 저잣거리에서 목이 베였다")


def jail_wait(world):
    """판결 뒤 형을 기다리는 동안 (선택지: 기다린다 / 탈옥 등)."""
    return jail_resolve(world, "j_deny")


# ------------------------------------------------------------ 화면용

def summary(world):
    """(숨은 값 없이) 플레이어가 알 만한 것: 쫓기는 몸인지."""
    p = world.player
    if ensure(world).get("jail"):
        return "옥에 갇혀 있다"
    if world.flags.get("wanted"):
        return "쫓기는 몸"
    if world.phase == "arrest":
        return "관아에서 사람이 왔다"
    return ""
