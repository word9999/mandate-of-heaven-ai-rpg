"""전쟁 모략 편지 — 연의에 나오는 수법 그대로.

1) 볼모 편지 (정욱이 서서를 불러낸 꾀)
   식구가 사는 고을을 적이 차지했다는 소식이 먼저 온다(앞선 까닭). 얼마 뒤 그 식구 이름으로 '어서 오너라' 편지가 온다.
   식구는 정말 적의 손에 있다. 편지는 적의 모사가 꾸민 것일 수도, 식구가 억지로 쓴 것일 수도 있다.
   가면 지금의 장수를 떠나 적에게 묶인다. 꾸민 편지에 속아 왔음을 안 꼿꼿한 식구는 부끄러워 스스로 목숨을 끊을 수도 있다.
   장수에게 보이기, 곁의 모사에게 보이기, 몰래 사람을 놓아 참뜻 알아보기, 자리를 지키기.
2) 먹칠한 편지 (가후의 꾀로 조조가 한수에게 보낸 편지)
   적이 보는 눈이 많은 데서 내게 편지를 보낸다. 군데군데 먹으로 지운 편지다. 편지보다 '받았다'는 것이 독이다.
   뜯지 않고 장수에게 바치면 가장 낫고, 뜯어 읽었다면 무엇을 해도 의심이 남는다. 몰래 태우면 더 크게 의심받는다.
   의심이 쌓이면 장수가 맡긴 군사를 거두고, 더 쌓이면 불러 문초한다(성정이 모진 장수는 벤다).
   거꾸로 주인공이 적장과 그 부장을 갈라놓을 수도 있다. 다만 장수가 아닌 몸으로 적에게 편지를 보내다 들키면 내가 의심받는다.
3) 거짓 항복 편지 (황개의 고육계, 감택이 바친 항복 편지)
   싸움 앞에 적의 부장이 '모레 밤 군량 수레를 이끌고 항복하겠다'는 밀서를 보낸다. 믿으면 크게 이기거나 크게 당한다.
   장수면 내가 정하고, 장교면 장수에게 아뢸 뿐이다(장수는 제 눈과 나를 믿는 만큼 듣는다). 병졸에게는 이런 일이 닿지 않는다.
- 역사 인물은 연의 성격대로: 꾸미는 쪽은 그 세력의 모사(지력 높은 사람). 유비·관우 같은 이는 꾸미지 않는다.
- 숫자는 드러내지 않는다. 미성년자는 볼모 편지의 대상이 아니다.
"""

from data.regions import REGIONS, travel_days
from engine import military as M
from engine.world import clamp, josa

GAP = 70            # 모략 사이 (날)
PHASE = "strat"
SCENE = "strat_scene"   # 지금 벌어진 장면 (flags["strat"]는 의심·볼모 같은 오래 가는 기록)
OFFICER = ("둔장", "군후", "군사마", "교위", "중랑장", "편장군", "장수", "주부", "참군", "군사")  # 막부의 모사도 모략에 낀다
NOT_SCHEMERS = {"liubei", "guanyu", "zhangfei", "zhaoyun", "liubiao", "kongrong", "taoqian", "lvbu", "dongzhuo"}
HARSH_KEYS = {"caocao", "dongzhuo", "lvbu", "yuanshu", "yuanshao", "sunquan"}


def _p(world):
    return world.player


def ensure(world):
    return world.flags.setdefault("strat", {"last": world.date - GAP // 2, "doubt": {}, "hostage": None, "smear_out": {}})


def _npc_dies(world, ch, cause, kind, line, **rec):
    """모략으로 사람이 죽는다: 군에서 빠지고, 그 자리에서 사라지고(무결성), 짝은 홀로 되고, 죽음의 뒤처리(상·유산)가 돈다."""
    from engine import death, life
    if ch.get("army"):
        M.leave(world, ch["id"], cause)
    ch["alive"] = False
    ch["death_cause"] = cause
    ch["location"] = None
    ch["traveling"] = None
    sp = world.characters.get(ch.get("spouse"))
    if sp:
        sp["spouse"], sp["widowed"] = None, ch["id"]
    death.record(world, ch, kind=kind, **rec)
    world.log_event("death", [ch["id"]], [line], cause=kind, source="모략")
    life.on_npc_death(world, ch)


def _nm(world, cid):
    """여기 나오는 사람은 다 장수·부장·모사다. 섬기는 장수의 이름은 알고, 적장의 이름은 깃발과 밀서에 적혀 있다."""
    c = world.characters.get(cid)
    if not c:
        return "적장"
    r = world.rel(world.player_id, cid)
    if not r.get("knows_name"):
        r["knows_name"] = True
    return c["name"]


def _army(world):
    a = M.army_of(world, world.player_id)
    return a if a and a["alive"] else None


def _rank(world):
    return M.rank_of(world, world.player_id)


def _chief(world):
    """주인공이 섬기는 장수 (주인공 자신이 장수면 없음)."""
    a = _army(world)
    if not a or not a.get("commander") or a["commander"] == world.player_id:
        return None
    c = world.characters.get(a["commander"])
    return c if c and c["alive"] else None


def _harsh(c):
    return bool(c) and ("잔혹" in c.get("traits", []) or "의심병" in c.get("traits", []) or c.get("key") in HARSH_KEYS)


def _warm(c):
    if not c:
        return False
    from engine import lords
    return bool(lords.STYLE.get(c.get("key"), {}).get("warm")) or (c["personality"].get("도덕", 50) >= 75 and "잔혹" not in c.get("traits", []))


def _foes(world, near=False):
    from engine.battle import hostile
    from engine.intrigue import at_truce
    a = _army(world)
    if not a or not a.get("location"):
        return []
    spots = {a["location"]}
    if near:
        spots |= set(REGIONS[a["location"]]["neighbors"])
    return [b for b in world.armies if b["alive"] and b["id"] != a["id"] and b.get("location") in spots and b["troops"] > 0
            and hostile(a["faction"], b["faction"], world) and not at_truce(world, a["id"], b["id"])]


def _schemer(world, faction):
    """그 세력의 모사 (꾸미는 사람). 없으면 None — 이름 없는 모사로 쓴다."""
    out = [c for c in world.characters.values() if c["alive"] and c.get("historical") and c.get("faction") == faction
           and c["attributes"]["지력"] >= 85 and c.get("key") not in NOT_SCHEMERS]
    return max(out, key=lambda c: c["attributes"]["지력"]) if out else None


def _advisor(world):
    """같은 군영의 지혜로운 사람 (편지를 보여 볼 만한)."""
    a = _army(world)
    if not a:
        return None
    out = [c for c in world.characters.values() if c["alive"] and c.get("army") == a["id"] and c["id"] != world.player_id
           and c["attributes"]["지력"] >= 80 and world.age_of(c["id"]) >= 18]
    return max(out, key=lambda c: c["attributes"]["지력"]) if out else None


def _deputy(world, b):
    """적 부대에서 장수 다음가는 사람."""
    out = [c for c in world.characters.values() if c["alive"] and c.get("army") == b["id"] and c["id"] != b.get("commander")
           and world.age_of(c["id"]) >= 18]
    if not out:
        return None
    return max(out, key=lambda c: (bool(c.get("historical")), -c.get("importance", 3), c["attributes"]["통솔"]))


# ------------------------------------------------------------ 장수의 의심

def doubt(world, cid=None):
    c = cid if cid is not None else (_chief(world) or {}).get("id")
    return ensure(world)["doubt"].get(str(c), 0) if c else 0


def add_doubt(world, n, why, cid=None):
    ch = world.characters.get(cid) if cid else _chief(world)
    if not ch:
        return 0
    S = ensure(world)
    k = str(ch["id"])
    S["doubt"][k] = clamp(S["doubt"].get(k, 0) + n, 0, 100)
    if n > 0:
        world.adjust(ch["id"], world.player_id, trust=-n // 2)
        world.log_event("doubt", [ch["id"], world.player_id], [f"{{p:{ch['id']}|이/가}} 주인공을 의심함: {why}"], visibility="secret")
    return S["doubt"][k]


def _doubt_tick(world, day):
    """열흘마다: 의심은 조금씩 가라앉고, 너무 쌓이면 일이 난다."""
    S = ensure(world)
    if day % 10:
        return False
    chief = _chief(world)
    for k in list(S["doubt"]):
        S["doubt"][k] = max(0, S["doubt"][k] - 2)
    if not chief:
        return False
    d = S["doubt"].get(str(chief["id"]), 0)
    a = _army(world)
    me = a["officers"].get(str(world.player_id)) if a else None
    if d >= 85:
        _start(world, "accused", chief=chief["id"])
        return True
    if d >= 55 and me and me.get("troops") and not me.get("stripped"):
        me["stripped"] = me["troops"]
        me["troops"] = 0
        world.witnessed.append({"text": f"{josa(_nm(world, chief['id']), '이/가')} 사람을 보내 당신이 맡았던 군사를 거두어 갔다. "
                                        "까닭은 말하지 않았다. 군영 안에 수군거림이 돌았다.", "raw": True, "stop": True})
        world.add_chronicle(f"{_nm(world, chief['id'])}의 의심을 받아 맡았던 군사를 빼앗겼다.")
    elif d < 30 and me and me.get("stripped"):
        me["troops"] = me.pop("stripped")
        world.witnessed.append({"text": f"{josa(_nm(world, chief['id']), '이/가')} 거두었던 군사를 도로 맡겼다. 의심이 풀린 모양이었다.", "raw": True})
    return False


# ------------------------------------------------------------ 날마다

def daily(world, day):
    p = _p(world)
    if world.phase != "world" or not p.get("alive") or world.flags.get(SCENE) or world.visit or world.talking_to \
            or world.battle or world.pending_battle or world.flags.get("edict"):
        return
    S = ensure(world)
    if _doubt_tick(world, day):
        return
    _reveal_daily(world, day)
    _mijo_daily(world, day)
    if world.flags.get(SCENE):
        return
    _hostage_daily(world, day)
    if world.flags.get(SCENE):
        return
    a = _army(world)
    if not a or day - S["last"] < GAP:
        return
    rng = world.rng
    rank = _rank(world)
    if rank not in OFFICER:
        return  # 병졸에게는 적의 모사가 편지를 보낼 까닭이 없다
    same = _foes(world)
    if same and a["status"] == "주둔" and rng.random() < 0.012:
        S["last"] = day
        _start_surrender(world, max(same, key=lambda b: b["troops"]))
        return
    near = _foes(world, near=True)
    if near and _chief(world) and rng.random() < 0.008:
        S["last"] = day
        b = max(near, key=lambda b: b["troops"])
        sch = _schemer(world, b["faction"])
        _start(world, "smear", foe=b["id"], schemer=sch["id"] if sch else None, stage="arrive")
        return
    if near and not _chief(world) and rng.random() < 0.006:
        S["last"] = day
        _start_envoy(world, max(near, key=lambda b: b["troops"]))  # 장수인 나에게 적의 세객이 온다 (장간처럼)


def _start(world, kind, **kw):
    D = {"kind": kind, "day": world.date, **kw}
    world.flags[SCENE] = D
    world.phase = PHASE
    text = _intro(world, D)
    if text:
        world.witnessed.append({"text": text, "raw": True, "stop": True})


def _end(world):
    world.flags.pop(SCENE, None)
    world.phase = "world"


def _intro(world, D):
    k = D["kind"]
    chief = _chief(world)
    if k == "accused":
        c = world.characters[D["chief"]]
        return (f"한밤중에 {josa(_nm(world, c['id']), '이/가')} 사람을 보내 당신을 불렀다. 장막 안에는 칼을 찬 군사들이 늘어서 있었다. "
                f"{josa(_nm(world, c['id']), '은/는')} 한참 말없이 당신을 내려다보다가 입을 열었다. '그대가 적과 내통한다는 말이 그치지 않는다. 할 말이 있는가?'")
    if k == "smear":
        b = M.army(world, D["foe"])
        who = _nm(world, D["schemer"]) if D.get("schemer") else (_nm(world, b["commander"]) if b and b.get("commander") else "적장")
        return (f"{b['name'] if b else '적진'}에서 사자가 왔다. 군영 문 앞, 보는 눈이 많은 데서 사자는 굳이 당신의 이름을 부르며 편지를 내밀었다. "
                f"겉봉에는 {who}의 이름이 적혀 있었다. 둘러선 군사들의 눈길이 당신 손에 쏠렸다."
                + (f" 이 일은 곧 {_nm(world, chief['id'])}의 귀에도 들어갈 것이다." if chief else ""))
    return ""


# ------------------------------------------------------------ 1) 볼모 편지

def _kin(world):
    """적의 손에 들 만한 식구: 부모와 짝 (어른만)."""
    p = _p(world)
    fam = p.get("family") or {}
    out = []
    for cid in (fam.get("mother"), fam.get("father"), p.get("spouse")):
        c = world.characters.get(cid) if cid else None
        if c and c["alive"] and c.get("location") and world.age_of(c["id"]) >= 16:
            out.append(c)
    return out


def _kin_label(world, c):
    from engine.forgery import _name
    return _name(world, c["id"])


def _hostage_daily(world, day):
    from engine.battle import hostile
    S = ensure(world)
    H = S.get("hostage")
    a = _army(world)
    rng = world.rng
    if H:
        kin = world.characters.get(H["kin"])
        if not kin or not kin["alive"]:
            S["hostage"] = None
            return
        if H["stage"] == "news" and day >= H["letter_day"]:
            if not a or a["faction"] == H["enemy_fac"]:
                S["hostage"] = None
                return
            H["stage"] = "letter"
            _start(world, "hostage", stage="letter")
            world.witnessed.append({"text": _hostage_letter(world, H), "raw": True, "stop": True})
        elif H["stage"] == "reply_wait" and day >= H["reply_day"]:
            H["stage"] = "reply"
            _start(world, "hostage", stage="reply")
            world.witnessed.append({"text": _hostage_reply(world, H), "raw": True, "stop": True})
        elif H["stage"] == "stayed":
            # 적이 그 고을을 떠나면 식구는 풀려난다
            held = [b for b in world.armies if b["alive"] and b.get("location") == kin.get("location") and b["faction"] == H["enemy_fac"]]
            if not held and rng.random() < 0.1:
                kin.pop("held_by", None)
                S["hostage"] = None
                world.witnessed.append({"text": f"{_kin_label(world, kin)}의 소식이 왔다. {josa(H['enemy_fac'], '이/가')} 그 고을을 떠나, 붙잡혀 있던 몸이 풀려났다고 했다. "
                                                "그제야 긴 숨이 나왔다.", "raw": True})
        return
    if not a or world.date - S["last"] < GAP or rng.random() > 0.02:
        return
    for kin in _kin(world):
        if kin["location"] == _p(world).get("location"):
            continue
        enemy = [b for b in world.armies if b["alive"] and b.get("location") == kin["location"] and b["troops"] >= 300
                 and hostile(a["faction"], b["faction"], world)]
        if not enemy:
            continue
        b = max(enemy, key=lambda x: x["troops"])
        sch = _schemer(world, b["faction"])
        lord = world.characters.get(b.get("commander"))
        forged = rng.random() < (0.75 if sch else 0.55)
        S["last"] = day
        kin["held_by"] = b["faction"]
        S["hostage"] = {"kin": kin["id"], "enemy_fac": b["faction"], "army": b["id"], "lord": lord["id"] if lord else None,
                        "schemer": sch["id"] if sch else None, "forged": forged, "region": kin["location"],
                        "stage": "news", "letter_day": day + rng.randrange(10, 26), "shown": False, "adv": False, "asked": False}
        world.witnessed.append({"text": f"{REGIONS[kin['location']]['name']} 쪽에서 소식이 들려왔다. {josa(b['name'], '이/가')} 그 고을을 차지했다고 한다. "
                                        f"그곳에는 {josa(_kin_label(world, kin), '이/가')} 있다. 무사한지 알 길이 없었다.", "raw": True, "stop": True})
        world.add_chronicle(f"{josa(_kin_label(world, kin), '이/가')} 사는 고을을 {josa(b['faction'], '이/가')} 차지했다는 소식을 들었다.")
        return


def _hostage_letter(world, H):
    p = _p(world)
    kin = world.characters[H["kin"]]
    lab = _kin_label(world, kin)
    lord = _nm(world, H["lord"]) if H.get("lord") else H["enemy_fac"]
    me = "아들아" if p["gender"] == "male" else "딸아"
    if kin["id"] == p.get("spouse"):
        me = "서방님" if p["gender"] == "male" else "여보"
        self_ = "저는"
        tail = "부디 한 번만 와 주셔요. 오시면 저를 놓아주겠다 합니다."
    else:
        self_ = "이 어미는" if kin["gender"] == "female" else "이 아비는"
        tail = "네가 오면 나를 살려 주겠다 하는구나. 죽기 전에 네 얼굴을 한 번만 보게 해 다오."
    text = (f"인편에 {lab}의 이름으로 된 편지가 왔다. '{me}, {self_} 지금 {lord}의 손에 붙잡혀 {REGIONS[H['region']]['name']}에 갇혀 있다. "
            f"{tail}' 글씨는 낯익었다.")
    rng = world.rng
    upright = kin["personality"].get("도덕", 50) >= 60
    if H["forged"] and p["attributes"]["지력"] + rng.randrange(-20, 21) >= 72:
        text += (f" 그런데 읽을수록 마음 한구석이 걸렸다. {josa(lab, '은/는')} 평소 의리를 입에 달고 살던 사람이다. 살려 달라고 매달리는 말씨가 그답지 않았다."
                 if upright else " 그런데 몇몇 말씨가 어딘가 어색했다. 남이 흉내 낸 글일지도 모른다.")
    text += " 지금 섬기는 장수를 두고 적진으로 가면, 다시는 이 자리로 돌아올 수 없다."
    return text


def _hostage_reply(world, H):
    kin = world.characters[H["kin"]]
    lab = _kin_label(world, kin)
    if H.get("caught"):
        return "몰래 보낸 사람은 끝내 돌아오지 않았다. 적에게 붙잡혔는지, 길에서 죽었는지 알 수 없었다."
    upright = kin["personality"].get("도덕", 50) >= 50
    if H["forged"]:
        if upright:
            return (f"몰래 보낸 사람이 돌아왔다. {josa(lab, '이/가')} 남몰래 일러 보냈다는 말을 전했다. "
                    "'나는 그런 편지를 쓴 적이 없다. 네가 섬기는 이를 버리고 오면 나는 너를 보지 않겠다. 오지 마라.'")
        return (f"몰래 보낸 사람이 돌아왔다. {josa(lab, '은/는')} 그 편지를 쓴 적이 없다고 했다. "
                "그래도 네 얼굴이 보고 싶다고, 울면서 그 말을 되풀이하더라고 했다.")
    return (f"몰래 보낸 사람이 돌아왔다. 편지는 {josa(lab, '이/가')} 쓴 것이 맞다고 했다. 저들이 곁에 서서 불러 주는 대로 쓰게 했다고. "
            "붙잡힌 몸은 아직 무사하다고 했다.")


def _hostage_candidates(world, D):
    S = ensure(world)
    H = S.get("hostage") or {}
    kin = world.characters.get(H.get("kin"))
    if not kin:
        return [("st_h_stay", "편지를 접어 둔다")]
    lab = _kin_label(world, kin)
    chief = _chief(world)
    out = []
    if chief and _warm(chief) and H.get("shown"):
        out.append(("st_h_go", f"{_nm(world, chief['id'])}에게 하직하고 {lab}에게 간다"))
    else:
        out.append(("st_h_go", f"밤을 틈타 군영을 빠져나가 {lab}에게 간다"))
    if chief and not H.get("shown"):
        out.append(("st_h_lord", f"{_nm(world, chief['id'])}에게 편지를 보이고 뜻을 여쭌다"))
    adv = _advisor(world)
    if adv and not H.get("adv") and (not chief or adv["id"] != chief["id"]):
        out.append(("st_h_adv", f"{_nm(world, adv['id'])}에게 편지를 보이고 묻는다"))
    if D.get("stage") == "letter" and not H.get("asked"):
        out.append(("st_h_ask", f"몰래 사람을 놓아 {lab}의 참뜻을 알아본다"))
    out.append(("st_h_stay", "편지를 품에 넣고 자리를 지킨다"))
    return out


def _hostage_resolve(world, aid):
    from engine import wanted
    p = _p(world)
    rng = world.rng
    S = ensure(world)
    H = S.get("hostage") or {}
    kin = world.characters.get(H.get("kin"))
    chief = _chief(world)
    if not kin or not kin["alive"]:
        S["hostage"] = None
        _end(world)
        return {"scene_type": "routine", "facts": ["이미 늦은 일이었다."]}
    lab = _kin_label(world, kin)
    if aid == "st_h_lord":
        H["shown"] = True
        cn = _nm(world, chief["id"])
        world.adjust(chief["id"], p["id"], trust=5)
        if _warm(chief):
            line = (f"{josa(cn, '은/는')} 편지를 읽고 한참 눈을 감았다. '부모를 버리고 남을 섬기게 할 수는 없소. 가시오. "
                    "그대가 떠나는 것은 내 팔 하나를 잃는 일이나, 붙잡을 수는 없구려.' 그 목소리가 떨렸다.")
        elif _harsh(chief):
            add_doubt(world, 10, "식구가 적의 손에 있음")
            line = (f"{josa(cn, '은/는')} 편지를 내려놓고 차갑게 말했다. '적의 꾀다. 네가 가면 나는 너를 적으로 본다.' "
                    "그날부터 당신을 보는 눈길이 달라졌다. 식구를 적에게 잡힌 장교는 언제 돌아설지 모르는 사람이다.")
        else:
            line = f"{josa(cn, '은/는')} 편지를 읽고 혀를 찼다. '딱하게 되었네. 허나 지금 자리를 비우면 군령을 어기는 것이야. 잘 생각하게.'"
        if chief["attributes"]["지력"] >= 80 and H["forged"] and rng.random() < 0.6:
            line += " 그리고 덧붙였다. '이 글은 아마 적의 모사가 흉내 내어 쓴 것일 게다.'"
        return {"scene_type": "conversation", "facts": [line], "focus_npc": chief["id"]}
    if aid == "st_h_adv":
        H["adv"] = True
        adv = _advisor(world)
        an = _nm(world, adv["id"])
        sharp = adv["attributes"]["지력"] / 100
        if rng.random() < sharp - 0.15:
            if H["forged"]:
                who = f"{_nm(world, H['schemer'])} 같은 자가" if H.get("schemer") else "적의 모사가"
                line = (f"{josa(an, '은/는')} 편지를 등불에 비춰 보며 말했다. '{who} 꾸민 글입니다. 글씨를 흉내 내는 것쯤은 어렵지 않지요. "
                        "가시면 저들은 그대를 얻고, 그대는 모든 것을 잃습니다. 식구분은 그대가 오지 않는 한 저들에게 쓸모가 있으니 함부로 해치지 못합니다.'")
            else:
                line = (f"{josa(an, '은/는')} 편지를 오래 들여다보다 말했다. '글씨는 진짜 같습니다. 허나 쓰게 만든 것이겠지요. "
                        "가시든 남으시든 그대의 일이나, 가시면 돌아오지 못합니다.'")
        else:
            line = f"{josa(an, '은/는')} 편지를 돌려주며 고개를 저었다. '참인지 거짓인지 저도 가늠이 안 됩니다. 다만 서두르지는 마십시오.'"
        return {"scene_type": "conversation", "facts": [line], "focus_npc": adv["id"]}
    if aid == "st_h_ask":
        H["asked"] = True
        H["stage"] = "reply_wait"
        H["reply_day"] = world.date + rng.randrange(14, 26)
        H["caught"] = rng.random() < 0.25
        p["wealth"] = max(0, p["wealth"] - 50)
        _end(world)
        return {"scene_type": "routine", "facts": [f"믿을 만한 사람에게 노자 50전을 쥐여 주고, {REGIONS[H['region']]['name']}에 몰래 숨어들어 "
                                                   f"{lab}의 참뜻을 알아 오라 일렀다. 돌아오려면 보름은 걸릴 것이다. 그동안 편지는 품에 두었다."]}
    if aid == "st_h_stay":
        H["stage"] = "stayed"
        _end(world)
        if chief:
            world.adjust(chief["id"], p["id"], trust=6, affection=4)
        world.add_chronicle(f"{josa(lab, '이/가')} 적의 손에 있었지만 자리를 지켰다.")
        return {"scene_type": "routine", "facts": [f"편지를 접어 품에 넣었다. 가지 않기로 했다. {lab}의 얼굴이 자꾸 눈앞에 어른거렸다. "
                                                   "밤이 길었다."]}
    # st_h_go
    was_officer = _rank(world) in OFFICER
    src = p["location"]
    dest = H["region"]
    facts = []
    blessed = chief and _warm(chief) and H.get("shown")
    if blessed:
        facts.append(f"{josa(_nm(world, chief['id']), '은/는')} 성 밖 십 리까지 따라 나와 당신을 보냈다. 말머리를 돌릴 때까지 그 자리에 서 있었다.")
        M.leave(world, p["id"], "식구가 적의 손에 있어 하직함")
        world.adjust(chief["id"], p["id"], affection=10)
    else:
        M.leave(world, p["id"], "탈영 (식구를 찾아 적진으로 감)")
        world.flags["deserted_at"] = world.date
        if chief:
            world.adjust(chief["id"], p["id"], trust=-40, resentment=25)
        facts.append("어둠을 틈타 군영을 빠져나왔다. 이제 지난 장수에게 당신은 탈영병이자 적에게 넘어간 자다.")
    p["faction"] = None
    _end(world)
    S["hostage"] = None
    days = travel_days(src, dest) or 3
    from engine import actions
    sc = actions._arrive(world, dest, days, facts)
    facts = list(sc.get("facts", facts))
    if not blessed:
        wanted.post(world, "탈영", src, reach=1, case_id=None)  # 떠나온 쪽 고을에 방이 붙는다 (적의 땅에서는 상관없다)
    lord = world.characters.get(H.get("lord"))
    b = M.army(world, H["army"])
    if lord and lord["alive"]:
        facts.append(f"{josa(_nm(world, lord['id']), '이/가')} 몸소 나와 당신을 맞았다. 반가운 얼굴이었다. 그 반가움이 무엇 때문인지는 알 만했다.")
    if b and b["alive"] and b.get("location") == dest:
        M.join(world, p["id"], b["id"], appointer=_nm(world, lord["id"]) if lord else b["name"])
        if was_officer:
            M.set_rank(world, b["id"], p["id"], "둔장", appointer=_nm(world, lord["id"]) if lord else b["name"])
        facts.append(f"이로써 {b['name']}에 몸을 두게 되었다. 대접은 후했지만, 늘 누군가의 눈이 따라다녔다.")
    kin.pop("held_by", None)
    upright = kin["personality"].get("도덕", 50) >= 60
    world.add_chronicle(f"{lab}의 편지를 받고 {H['enemy_fac']}에 몸을 맡겼다.")
    if H["forged"] and upright and kin["id"] != p.get("spouse"):
        facts.append(f"{josa(lab, '은/는')} 당신을 보자 얼굴빛이 변했다. '내가 언제 너를 부르더냐! 섬기던 이를 버리고, 거짓 편지 한 장에 속아 여기까지 왔단 말이냐. "
                     "내 너를 그리 가르치지 않았다!' 그러고는 방문을 닫고 다시 열지 않았다.")
        if world.rng.random() < 0.45:
            _npc_dies(world, kin, "자식이 거짓 편지에 속아 섬기던 이를 버리고 온 것을 부끄러이 여겨 스스로 목숨을 끊음", "자결",
                      f"{{p:{kin['id']}|이/가}} 스스로 목숨을 끊었다", behind=H.get("schemer"))
            facts.append(f"이튿날 아침, 집안사람의 비명이 들렸다. {josa(lab, '은/는')} 밤사이 스스로 목숨을 끊었다. 남긴 말은 없었다.")
            world.add_chronicle(f"{josa(lab, '이/가')} 스스로 목숨을 끊었다. 거짓 편지에 속아 온 것을 부끄러이 여겼다.")
        else:
            world.adjust(kin["id"], p["id"], affection=-25, respect=-30)
    elif H["forged"]:
        facts.append(f"{josa(lab, '은/는')} 당신을 붙잡고 울었다. 그런 편지는 쓴 적이 없다고 했다. 그래도 얼굴을 보니 좋다고 했다. "
                     "이제 이곳을 떠날 수는 없을 것이다.")
    else:
        facts.append(f"{josa(lab, '은/는')} 당신을 붙잡고 울었다. 살아서 다시 볼 줄 몰랐다고 했다.")
    return {"scene_type": "arrival", "facts": facts}


# ------------------------------------------------------------ 2) 먹칠한 편지 (당하는 쪽)

def _smear_candidates(world, D):
    chief = _chief(world)
    cn = _nm(world, chief["id"]) if chief else "장수"
    if D.get("stage") == "arrive":
        return [("st_m_seal", f"뜯지 않은 채 그대로 {cn}에게 바친다"),
                ("st_m_open", "그 자리에서 봉을 뜯어 읽는다"),
                ("st_m_return", "뜯지 않고 사자에게 도로 돌려보낸다")]
    return [("st_m_show", f"읽은 그대로 {cn}에게 보인다"),
            ("st_m_burn", "남몰래 불살라 버린다"),
            ("st_m_keep", "품에 넣어 두고 입을 다문다")]


def _smear_resolve(world, aid):
    p = _p(world)
    rng = world.rng
    D = world.flags.get(SCENE) or {}
    chief = _chief(world)
    if not chief:
        _end(world)
        return {"scene_type": "routine", "facts": ["편지를 받아 두었다. 아무도 묻지 않았다."]}
    cn = _nm(world, chief["id"])
    harsh = _harsh(chief)
    sharp = chief["attributes"]["지력"]
    world.log_event("smear", [p["id"], chief["id"]] + ([D["schemer"]] if D.get("schemer") else []),
                    ["적이 주인공과 장수를 갈라놓으려 먹칠한 편지를 보냄"], visibility="secret", source="모략")
    if aid == "st_m_open":
        D["stage"] = "read"
        world.flags[SCENE] = D
        facts = ["봉을 뜯었다. 편지는 이상했다. 군데군데 먹으로 지우고 고쳐 쓴 자리가 있었다. 남은 글은 안부와 옛이야기뿐이었고, "
                 "지운 자리에 무엇이 쓰였는지는 알 수 없었다. 둘러선 군사들이 그 먹칠한 자리를 넘겨다보았다."]
        if p["attributes"]["지력"] + rng.randrange(-15, 16) >= 68:
            facts.append("그제야 알았다. 이것은 이간계다. 적이 노린 것은 편지의 글이 아니라, 당신이 이 편지를 받아 읽었다는 사실이다.")
        add_doubt(world, 10, "적의 편지를 받아 그 자리에서 읽음")
        return {"scene_type": "danger", "facts": facts}
    _end(world)
    if aid == "st_m_seal":
        n = 8 if harsh else 3
        if sharp < 65:
            n += 9
        add_doubt(world, n, "적의 편지를 받음(뜯지 않고 바침)")
        world.adjust(chief["id"], p["id"], trust=4)
        line = f"봉도 뜯지 않은 편지를 모두가 보는 앞에서 {cn}에게 바쳤다. "
        if sharp >= 65:
            line += f"{josa(cn, '은/는')} 편지를 뜯어 먹칠한 자리를 보더니 코웃음을 쳤다. '적이 우리 사이를 갈라놓으려는 수작이로군.' 그러고는 편지를 불에 던졌다."
        else:
            line += f"{josa(cn, '은/는')} 편지를 뜯어 먹칠한 자리를 한참 들여다보았다. 아무 말도 하지 않았다."
        return {"scene_type": "conversation", "facts": [line], "focus_npc": chief["id"]}
    if aid == "st_m_return":
        add_doubt(world, 6 if harsh else 3, "적의 편지를 받음(돌려보냄)")
        return {"scene_type": "routine", "facts": ["봉을 뜯지 않은 채 사자의 품에 도로 밀어 넣었다. '나는 적과 주고받을 글이 없다.' "
                                                   "사자는 웃으며 돌아갔다. 그 웃음이 마음에 걸렸다."]}
    if aid == "st_m_show":
        ok = rng.random() < 0.25 + (p["attributes"]["매력"] + p["attributes"]["지력"]) / 400 - (0.15 if harsh else 0)
        add_doubt(world, 5 if ok else (25 if harsh else 15), "먹칠한 적의 편지를 읽고 보임")
        line = (f"편지를 {cn}에게 보였다. {josa(cn, '은/는')} 먹칠한 자리를 손가락으로 짚었다. '여기는 왜 지웠는가?' "
                "'처음부터 그렇게 와 있었습니다.' ")
        line += (f"{josa(cn, '은/는')} 한동안 당신을 보다가 고개를 끄덕였다. 믿는 눈치였다." if ok else
                 f"{josa(cn, '은/는')} 대답하지 않았다. 적이 무슨 까닭으로 반쯤 지운 편지를 보냈겠느냐는 듯한 얼굴이었다. 아니면 그대가 지웠느냐는 얼굴이었다.")
        return {"scene_type": "conversation", "facts": [line], "focus_npc": chief["id"]}
    if aid == "st_m_burn":
        seen = rng.random() < 0.6
        add_doubt(world, 35 if seen else 12, "적의 편지를 몰래 태움")
        return {"scene_type": "routine", "facts": ["밤에 편지를 화톳불에 던졌다. 먹칠한 종이가 오그라들며 타 들어갔다."
                                                   + (" 돌아서는데 장막 그림자 사이로 누군가 급히 몸을 숨기는 것이 보였다." if seen else "")]}
    add_doubt(world, 20, "적의 편지를 받고 숨김")
    return {"scene_type": "routine", "facts": ["편지를 품에 넣고 입을 다물었다. 그러나 편지가 온 것은 이미 군영이 다 안다. 묻는 이가 없는 것이 오히려 불안했다."]}


# ------------------------------------------------------------ 의심이 쌓여 불려 감

def _accused_candidates(world, D):
    out = [("st_a_plead", "무릎을 꿇고 결백을 밝힌다"),
           ("st_a_yield", "맡은 자리를 내놓고 목숨만 빈다"),
           ("st_a_flee", "말이 끝나기 전에 장막을 박차고 달아난다")]
    return out


def _accused_resolve(world, aid):
    from engine import life, towns, wanted
    p = _p(world)
    rng = world.rng
    D = world.flags.get(SCENE) or {}
    S = ensure(world)
    c = world.characters.get(D.get("chief"))
    _end(world)
    if not c or not c["alive"]:
        return {"scene_type": "routine", "facts": ["그사이 일이 흐지부지되었다."]}
    cn = _nm(world, c["id"])
    harsh = _harsh(c)
    a = _army(world)
    k = str(c["id"])
    if aid == "st_a_plead":
        odds = 0.2 + (p["attributes"]["매력"] + p["attributes"]["지력"]) / 350 + world.rel(c["id"], p["id"])["affection"] / 300 - (0.15 if harsh else 0)
        if rng.random() < clamp(odds, 0.05, 0.85):
            S["doubt"][k] = 40
            return {"scene_type": "conversation", "facts": ["그간의 일을 하나하나 아뢰었다. 적의 편지가 오던 날, 누가 보았고 무엇을 했는지까지. "
                                                            f"{josa(cn, '은/는')} 오래 듣고 있다가 손을 저었다. '물러가라.' 칼을 찬 군사들도 물러섰다. 살았다."],
                    "focus_npc": c["id"]}
        if harsh:
            facts = ["결백을 아뢰었지만 말이 길어질수록 그 얼굴은 더 굳어졌다.", f"{josa(cn, '이/가')} 손을 들었다. '끌어내 베어라.'"]
            if p["attributes"]["무력"] + rng.randrange(-15, 16) >= 85:
                facts.append("달려드는 군사의 칼을 빼앗아 둘을 베고 장막을 찢고 뛰쳐나갔다. 말 한 필을 훔쳐 타고 밤새 달렸다.")
                return _fled(world, c, facts)
            life.player_dies(world, f"적의 이간에 걸려 {c['name']}의 의심을 사 목이 베임")
            facts.append("군영 문 앞에서 목이 베였다. 적의 먹칠한 편지 한 장이 한 일이었다.")
            return {"scene_type": "death", "facts": facts}
        M.leave(world, p["id"], "의심을 받아 쫓겨남")
        p["faction"] = None
        S["doubt"].pop(k, None)
        return {"scene_type": "conversation", "facts": [f"결백을 아뢰었지만 {josa(cn, '은/는')} 믿지 않았다. 목숨은 붙여 주었으나 군영에서 내쫓았다. "
                                                        "가진 것은 몸에 걸친 것뿐이었다."], "focus_npc": c["id"]}
    if aid == "st_a_yield":
        if a:
            a["officers"].pop(str(p["id"]), None)
        S["doubt"][k] = 50
        world.add_chronicle(f"{c['name']}의 의심을 받아 자리를 내놓았다.")
        return {"scene_type": "conversation", "facts": ["인끈과 병부를 끌러 바닥에 내려놓고 머리를 조아렸다. "
                                                        f"{josa(cn, '은/는')} 한참 뒤에야 입을 열었다. '병졸로 두어라.' 그날로 장교의 자리를 잃었다."],
                "focus_npc": c["id"]}
    # st_a_flee
    if p["attributes"]["무력"] + rng.randrange(-20, 21) >= 70:
        return _fled(world, c, ["장막 기둥을 걷어차 쓰러뜨리고, 어수선한 틈에 밖으로 뛰쳐나갔다. 등 뒤에서 '잡아라!' 소리가 터졌다. "
                                "말 한 필을 끌어내 타고 군영 울타리를 넘었다."])
    if harsh:
        life.player_dies(world, f"{c['name']}의 의심을 받아 달아나다 붙잡혀 목이 베임")
        return {"scene_type": "death", "facts": ["몇 걸음 못 가 군사들에게 붙잡혔다. 달아난 것이 곧 자백이었다. 그 자리에서 목이 베였다."]}
    towns._hurt(world, 15, 30, "곤장 자국")
    M.leave(world, p["id"], "의심을 받아 쫓겨남")
    p["faction"] = None
    S["doubt"].pop(k, None)
    return {"scene_type": "danger_resolved", "facts": ["몇 걸음 못 가 붙잡혀 곤장을 맞고 군영 밖으로 내던져졌다."]}


def _fled(world, c, facts):
    from engine import wanted
    p = _p(world)
    src = p["location"]
    M.leave(world, p["id"], "의심을 받고 달아남")
    p["faction"] = None
    world.flags["deserted_at"] = world.date
    wanted.post(world, "탈영", src, reach=1, case_id=None)
    world.adjust(c["id"], p["id"], resentment=40, trust=-50)
    ensure(world)["doubt"].pop(str(c["id"]), None)
    world.add_chronicle(f"{c['name']}의 의심을 받아 군영에서 달아났다.")
    return {"scene_type": "danger_resolved", "facts": facts + ["이제 돌아갈 곳은 없다. 쫓기는 몸이 되었다."]}


# ------------------------------------------------------------ 3) 거짓 항복 편지

def _start_surrender(world, b):
    rng = world.rng
    dep = _deputy(world, b)
    fake = rng.random() < (0.5 if b["morale"] < 35 else 0.85)
    sch = _schemer(world, b["faction"])
    D = {"kind": "surrender", "day": world.date, "foe": b["id"], "deputy": dep["id"] if dep else None, "fake": fake,
         "schemer": sch["id"] if sch else None, "probed": False}
    world.flags[SCENE] = D
    world.phase = PHASE
    bc = _nm(world, b["commander"]) if b.get("commander") else "적장"
    who = _nm(world, dep["id"]) if dep else f"{b['name']}의 부장 하나"
    commander = _chief(world) is None
    text = (f"밤중에 적진에서 사람 하나가 몰래 넘어왔다. 품에서 {who}의 밀서를 꺼냈다. "
            f"'{bc}의 모진 매를 더는 견딜 수 없소. 모레 밤 군량 수레를 이끌고 넘어가겠으니, 푸른 깃발을 꽂은 수레가 오거든 진문을 열어 맞아 주시오.'")
    if commander:
        text += " 받아들일지 말지는 장수인 당신이 정할 일이다."
    else:
        text += f" 밀서는 {_nm(world, _chief(world)['id'])}에게 올라갔고, 장교들이 장막에 불려 모였다."
    p = _p(world)
    if fake and p["attributes"]["지력"] + rng.randrange(-20, 21) >= 75:
        text += " 심부름꾼의 말은 너무 매끄러웠다. 목숨을 걸고 넘어온 사람치고는 떨지도 않았다."
    if not fake and rng.random() < 0.6:
        text += " 그러고 보니 요 며칠 적진의 밥 짓는 연기가 눈에 띄게 줄었다."
    world.witnessed.append({"text": text, "raw": True, "stop": True})
    world.add_chronicle(f"{b['name']}에서 항복하겠다는 밀서가 왔다.")


def _surrender_candidates(world, D):
    commander = _chief(world) is None
    out = []
    if commander:
        out += [("st_s_accept", "밀서를 믿고 그날 밤 진문을 열어 맞는다"),
                ("st_s_ambush", "맞아들이되 진문 양옆에 군사를 숨겨 둔다"),
                ("st_s_reject", "심부름꾼을 묶어 돌려보내고 항복을 받지 않는다")]
    else:
        cn = _nm(world, _chief(world)["id"])
        out += [("st_s_trust", f"{cn}에게 항복을 받아들이자고 아뢴다"),
                ("st_s_doubt", f"{cn}에게 거짓 항복일 수 있다고 아뢴다"),
                ("st_s_silent", "입을 다물고 장수의 뜻을 따른다")]
    if not D.get("probed"):
        out.insert(2, ("st_s_probe", "심부름꾼을 따로 불러 꼬치꼬치 캐묻는다"))
    return out


def _surrender_resolve(world, aid):
    p = _p(world)
    rng = world.rng
    D = world.flags.get(SCENE) or {}
    b = M.army(world, D.get("foe"))
    a = _army(world)
    if not b or not b["alive"] or not a:
        _end(world)
        return {"scene_type": "routine", "facts": ["그사이 적진이 자리를 옮겨, 밀서는 쓸모가 없어졌다."]}
    if aid == "st_s_probe":
        D["probed"] = True
        foe_wit = world.characters[D["schemer"]]["attributes"]["지력"] if D.get("schemer") else 60
        if rng.random() < clamp(0.35 + (p["attributes"]["지력"] - foe_wit) / 100, 0.08, 0.85):
            D["known"] = True
            line = ("심부름꾼을 따로 불러 적진의 장막 자리, 부장의 고향, 매를 맞았다는 날짜를 이것저것 물었다. "
                    + ("대답이 한 번 어긋났다. 다시 물으니 말이 꼬였다. 이 항복은 꾸민 것이다." if D["fake"]
                       else "대답은 서툴렀지만 앞뒤가 맞았다. 말하다 말고 울먹이기까지 했다. 거짓은 아닌 듯했다."))
        else:
            line = "심부름꾼을 따로 불러 이것저것 물었다. 대답은 막힘이 없었다. 참인지 거짓인지 끝내 가늠이 서지 않았다."
        return {"scene_type": "danger", "facts": [line]}
    chief = _chief(world)
    facts = []
    advice = None
    if chief:
        cn = _nm(world, chief["id"])
        advice = {"st_s_trust": "trust", "st_s_doubt": "doubt"}.get(aid)
        lean = 0.55 - chief["attributes"]["지력"] / 250
        weight = 0.15 + world.rel(chief["id"], p["id"])["trust"] / 250
        if advice == "trust":
            lean += weight
        elif advice == "doubt":
            lean -= weight + 0.1
        believe = rng.random() < clamp(lean, 0.05, 0.9)
        decision = ("ambush" if chief["attributes"]["지력"] >= 78 else "accept") if believe else "reject"
        if advice:
            facts.append(f"{cn} 앞에 나아가 " + ("항복을 받아들이자고 아뢰었다." if advice == "trust" else "이것은 거짓 항복일 수 있다고 아뢰었다."))
        facts.append({"accept": f"{josa(cn, '은/는')} 밀서를 믿기로 했다. 그날 밤 진문을 열어 두라는 명이 내려졌다.",
                      "ambush": f"{josa(cn, '은/는')} 항복을 받되, 진문 양옆에 군사를 숨겨 두라 명했다.",
                      "reject": f"{josa(cn, '은/는')} 고개를 저었다. 심부름꾼은 묶여서 돌려보내졌다."}[decision])
    else:
        decision = {"st_s_accept": "accept", "st_s_ambush": "ambush", "st_s_reject": "reject"}[aid]
    _end(world)
    world.flags["last_battle"] = world.date  # 이 일로 한동안 맞붙지 않는다
    fake = D["fake"]
    bn = b["name"]
    if decision == "accept" and fake:
        loss = int(a["troops"] * rng.uniform(0.25, 0.4))
        a["troops"] -= loss
        a["losses"] = a.get("losses", 0) + loss
        a["morale"] = clamp(a["morale"] - 30, 0, 100)
        facts.append("이틀 뒤 밤, 푸른 깃발을 꽂은 수레들이 다가왔다. 진문이 열리자 수레 덮개가 젖혀졌다. 실린 것은 군량이 아니라 마른 섶과 기름이었다. "
                     f"불길이 진영을 휩쓸었고, 그 뒤로 {bn}의 군사가 함성을 지르며 밀려들었다. 군사 {loss}명이 불에 타거나 칼에 쓰러졌다.")
        if rng.random() < 0.5:
            from engine import towns
            towns._hurt(world, 10, 25, "불에 덴 자국")
            facts.append("당신도 불길 속을 빠져나오다 팔과 등을 데었다.")
        if advice == "trust":
            add_doubt(world, 20, "거짓 항복을 믿자고 아뢰었다가 크게 당함")
            facts.append("받아들이자고 아뢴 것이 당신이었다는 것을 모두가 기억했다.")
        elif advice == "doubt":
            world.adjust(chief["id"], p["id"], respect=10, trust=10)
            M.add_merit(world, p["id"], 3, "거짓 항복을 미리 의심함")
            facts.append(f"불탄 진영을 수습하며 {josa(_nm(world, chief['id']), '은/는')} 당신 쪽을 한 번 돌아보았다. 그때 그 말을 들었어야 했다는 얼굴이었다.")
        world.add_chronicle(f"{bn}의 거짓 항복에 속아 진영이 불탔다.")
    elif decision == "accept":
        gain = int(b["troops"] * rng.uniform(0.15, 0.25))
        b["troops"] -= gain
        b["morale"] = clamp(b["morale"] - 15, 0, 100)
        a["troops"] += gain
        facts.append(f"이틀 뒤 밤, 푸른 깃발을 꽂은 수레들이 정말로 군량을 싣고 넘어왔다. 따라온 군사가 {gain}명이었다. 적진이 크게 술렁였다.")
        if advice == "trust" or not chief:
            M.add_merit(world, p["id"], 5, "항복을 받아들여 적의 군사를 빼앗음")
        world.add_chronicle(f"{bn}에서 넘어온 항복을 받았다.")
    elif decision == "ambush" and fake:
        loss = int(b["troops"] * rng.uniform(0.1, 0.2))
        b["troops"] -= loss
        b["morale"] = clamp(b["morale"] - 20, 0, 100)
        facts.append("이틀 뒤 밤, 수레가 진문에 닿기 전에 숨어 있던 군사들이 덮쳤다. 덮개 밑에서 섶과 기름이 쏟아졌다. 거짓 항복이었다. "
                     f"뒤따르던 {bn}의 군사가 오히려 매복에 걸려 {loss}명을 잃고 달아났다.")
        if advice == "doubt" or not chief:
            M.add_merit(world, p["id"], 6, "거짓 항복을 꿰뚫어 봄")
        world.add_chronicle(f"{bn}의 거짓 항복을 꿰뚫어 보고 되받아쳤다.")
    elif decision == "ambush":
        gain = int(b["troops"] * rng.uniform(0.05, 0.1))
        b["troops"] -= gain
        a["troops"] += gain
        facts.append(f"수레들이 넘어오다 진문 옆에 숨은 군사를 보고 놀라 절반이 되돌아 달아났다. 남은 {gain}명만 항복을 받았다.")
    elif fake:
        facts.append("이틀 뒤 밤, 수레는 오지 않았다. 적진은 조용했다.")
        if advice == "doubt":
            world.adjust(chief["id"], p["id"], respect=4)
    else:
        facts.append("며칠 뒤, 적진 앞 장대에 머리 몇이 걸렸다. 항복하려던 일이 새어 나간 모양이었다. 넘어오려던 이들은 끝내 오지 않았다.")
    if D.get("known") and not chief:
        pass
    return {"scene_type": "battle" if decision != "reject" else "news", "facts": facts}


# ------------------------------------------------------------ 주인공이 꾸미는 이간 (먹칠한 편지를 보낸다)

def world_candidates(world):
    """군영에서: 적장과 그 부장을 갈라놓는 편지."""
    p = _p(world)
    if _rank(world) not in OFFICER or world.phase != "world":
        return []
    adv = _advisor(world)
    if p["attributes"]["지력"] < 65 and not adv:
        return _envoy_candidates_world(world)
    S = ensure(world)
    out = []
    for b in _foes(world, near=True):
        if world.date - S["smear_out"].get(str(b["id"]), -10 ** 6) < 90 or not b.get("commander"):
            continue
        dep = _deputy(world, b)
        if not dep:
            continue
        hint = "이간계. 적장이 의심이 많을수록 잘 먹힌다"
        if _chief(world):
            hint += ". 장수 몰래 적에게 글을 보내다 들키면 내가 의심받는다"
        out.append({"id": f"st_x:{b['id']}", "label": f"{_nm(world, dep['id'])}에게 군데군데 지운 편지를 보내 {josa(_nm(world, b['commander']), '과/와')} 갈라놓는다",
                    "hint": hint})
        break
    return out + _envoy_candidates_world(world)


def envoy_window(world):
    """적진에 사자를 보낼 일을 군막에서 의논하는 사흘 (석 달에 한 번쯤)."""
    return (world.date // 3) % 30 == 0


def _envoy_candidates_world(world):
    """장교(장수 아님): 사자를 자청해 적진에 간다."""
    if not _chief(world) or _rank(world) not in OFFICER:
        return []
    S = ensure(world)
    # 사자를 보낼 일은 늘 있지 않다: 석 달에 열흘쯤, 양쪽이 사자를 주고받을 만한 때에만 (군사마에게 거의 매 장면 뜨던 것)
    # 열흘 동안 열어 두면 그사이 대여섯 장면 내내 같은 선택지가 떠서, 사흘로 줄였다
    if not envoy_window(world):
        return []
    for b in _foes(world, near=True):
        if b.get("commander") and world.date - S.get("envoy_out", {}).get(str(b["id"]), -10 ** 6) >= 120:
            return [{"id": f"st_j_go:{b['id']}", "label": f"사자를 자청해 {b['name']}의 진영에 들어가 적장의 속을 떠본다",
                     "hint": "하루. 적진의 형편을 엿볼 수 있다"}]
    return []


def smear_send(world, aid):
    p = _p(world)
    rng = world.rng
    S = ensure(world)
    b = M.army(world, int(aid.split(":")[1]))
    if not b or not b["alive"] or not b.get("commander"):
        return {"scene_type": "routine", "facts": ["적진이 이미 자리를 옮긴 뒤였다."]}
    S["smear_out"][str(b["id"])] = world.date
    bc = world.characters[b["commander"]]
    dep = _deputy(world, b)
    if not dep:
        return {"scene_type": "routine", "facts": ["편지를 받을 만한 적장이 보이지 않았다."]}
    bcn, dn = _nm(world, bc["id"]), _nm(world, dep["id"])
    world.advance_parts(2)
    facts = [f"{dn}에게 보낼 편지를 썼다. 안부와 옛이야기를 늘어놓고, 군데군데 중요한 대목인 양 먹으로 지우고 고쳐 썼다. "
             "그리고 일부러 사자에게 일렀다. 적진 문 앞에서, 보는 눈이 많을 때 건네라고."]
    odds = 0.25 + (p["attributes"]["지력"] - bc["attributes"]["지력"]) / 200 + (0.25 if "의심병" in bc.get("traits", []) else 0) \
        + (0.1 if b["morale"] < 40 else 0) - world.rel(bc["id"], dep["id"])["trust"] / 300
    if bc["attributes"]["지력"] >= 85:
        odds *= 0.5
    world.log_event("smear", [p["id"], bc["id"], dep["id"]], [f"주인공이 {{p:{bc['id']}}}와 {{p:{dep['id']}}}를 갈라놓으려 먹칠한 편지를 보냄"],
                    visibility="secret", source="모략")
    if rng.random() < clamp(odds, 0.05, 0.8):
        world.adjust(bc["id"], dep["id"], trust=-40, affection=-20)
        world.adjust(dep["id"], bc["id"], resentment=20)
        b["morale"] = clamp(b["morale"] - 15, 0, 100)
        if rng.random() < 0.4 and not dep.get("historical") or rng.random() < 0.15:
            gone = int(b["troops"] * rng.uniform(0.15, 0.3))
            b["troops"] -= gone
            M.leave(world, dep["id"], "장수의 의심을 받아 군사를 이끌고 떠남")
            facts.append(f"열흘쯤 뒤 소식이 들려왔다. {josa(bcn, '이/가')} {josa(dn, '을/를')} 의심해 다그쳤고, {josa(dn, '은/는')} 분을 못 이겨 "
                         f"제 군사 {gone}명을 이끌고 진을 떠났다고 했다. 적진이 크게 흔들렸다.")
        else:
            facts.append(f"열흘쯤 뒤 소식이 들려왔다. {josa(bcn, '이/가')} 먹칠한 편지를 두고 {josa(dn, '을/를')} 다그쳤고, 두 사람 사이가 얼어붙었다고 했다. "
                         "적진의 기세가 눈에 띄게 꺾였다.")
        M.add_merit(world, p["id"], 5, f"이간계로 {b['name']}을 흔듦")
        world.add_chronicle(f"먹칠한 편지로 {josa(bcn, '과/와')} {dn}의 사이를 갈라놓았다.")
    else:
        facts.append(f"며칠이 지나도 적진은 아무렇지 않았다. {josa(bcn, '은/는')} 그 편지를 보고도 웃어넘긴 모양이었다.")
    chief = _chief(world)
    if chief and rng.random() < 0.25:
        add_doubt(world, 25, "몰래 적장에게 편지를 보냄")
        facts.append(f"그런데 사자를 적진으로 보낸 일이 {_nm(world, chief['id'])}의 귀에 들어갔다. 누구에게 무슨 글을 보냈느냐는 물음에 "
                     "꾀라고 아뢰었지만, 장수 몰래 적과 글을 주고받은 셈이었다.")
    return {"scene_type": "routine", "facts": facts}


# ------------------------------------------------------------ 4) 훔쳐 오는 편지 (장간이 당한 꾀) — 내가 사자로 적진에 간다

def _suspect_pool(world):
    """적과 내통한다는 편지에 이름이 오를 만한 우리 쪽 장교 (이름난 역사 인물은 빼고)."""
    a = _army(world)
    if not a:
        return []
    out = []
    for c in world.characters.values():
        if not c["alive"] or c.get("army") != a["id"] or c["id"] in (world.player_id, a.get("commander")) or c.get("historical") \
                or world.age_of(c["id"]) < 18:
            continue
        out.append(c)
    out.sort(key=lambda c: (-(M.RANKS.index(a["officers"][str(c["id"])]["rank"]) if str(c["id"]) in a["officers"]
                              and a["officers"][str(c["id"])]["rank"] in M.RANKS else 0), c.get("importance", 3)))
    return out


def envoy_go(world, aid):
    """사자를 자청해 적진에 간다. 적장이 일부러 흘려 둔 편지를 '훔쳐' 올 수도 있다."""
    p = _p(world)
    rng = world.rng
    S = ensure(world)
    b = M.army(world, int(aid.split(":")[1]))
    if not b or not b["alive"] or not b.get("commander"):
        return {"scene_type": "routine", "facts": ["적진이 이미 자리를 옮긴 뒤였다."]}
    S.setdefault("envoy_out", {})[str(b["id"])] = world.date
    bc = world.characters[b["commander"]]
    bcn = _nm(world, bc["id"])
    world.advance_parts(3)
    old = world.rel(bc["id"], p["id"]).get("met")
    # 대군의 총대장(동탁 같은)은 이름 없는 장교 사자를 몸소 맞지 않는다: 옛 벗이 아니면 부장이나 모사가 맞는다
    big = b.get("troops", 0) >= 10000 and bool(bc.get("historical"))
    host = None if old or not big else (_deputy(world, b) or None)
    if old:
        greet = f"{josa(bcn, '은/는')} 옛 벗을 맞듯 반기며 손을 잡아끌었다."
    elif big:
        hn = _nm(world, host["id"]) if host else "적장의 부장"
        greet = f"{josa(bcn, '은/는')} 얼굴을 내밀지 않았다. 대신 {josa(hn, '이/가')} 나와 뜻밖에도 웃는 얼굴로 맞아 잔치를 벌였다."
    else:
        greet = f"{josa(bcn, '은/는')} 뜻밖에도 웃는 얼굴로 맞아 잔치를 벌였다."
    facts = [f"사자를 자청해 {b['name']}의 진영에 들어갔다. " + greet
             + " 군사 이야기는 한마디도 꺼내지 못하게 하고, 술잔만 거듭 채웠다."]
    world.rel(p["id"], bc["id"]).update({"met": True, "seen": True})
    world.rel(bc["id"], p["id"]).update({"met": True, "seen": True})
    pool = _suspect_pool(world)
    if not pool or rng.random() < 0.4:
        facts.append(f"이튿날 돌아오며 눈여겨본 것은 적진의 형편뿐이었다. 군량 수레가 {'넉넉했다' if b['food'] >= 40 else '드물었다'}, "
                     f"군사들의 낯빛이 {'밝았다' if b['morale'] >= 50 else '어두웠다'}.")
        return {"scene_type": "routine", "facts": facts}
    tgt = pool[0] if rng.random() < 0.6 else rng.choice(pool)
    sch = _schemer(world, b["faction"])
    fake = rng.random() < (0.8 if (sch or bc["attributes"]["지력"] >= 70) else 0.3)
    D = {"kind": "stolen", "day": world.date, "foe": b["id"], "target": tgt["id"], "fake": fake, "looked": False,
         "schemer": sch["id"] if sch else None}
    world.flags[SCENE] = D
    world.phase = PHASE
    chief = _chief(world)
    whose = _nm(world, chief["id"]) if chief else "당신"
    facts.append(f"밤이 깊자 {josa(bcn, '은/는')} 곯아떨어져 코를 골았다. 같은 장막에 누운 당신 곁, 탁자 위에 편지 몇 통이 흩어져 있었다. "
                 f"등잔 불빛에 겉봉 하나가 눈에 들어왔다. 우리 진영의 {_nm(world, tgt['id'])}의 이름이었다. "
                 f"슬쩍 펼쳐 보니 '머지않아 틈을 보아 {whose}의 목을 바치겠소' 하는 글이었다.")
    return {"scene_type": "danger", "facts": facts}


def _stolen_candidates(world, D):
    if D.get("stage") == "judge":
        tn = _nm(world, D["target"])
        return [("st_j_kill", f"{josa(tn, '을/를')} 끌어내 목을 벤다"),
                ("st_j_question", f"{josa(tn, '을/를')} 불러 편지를 들이밀고 캐묻는다"),
                ("st_j_watch", f"모른 척하고 {josa(tn, '을/를')} 몰래 지켜보게 한다")]
    out = [("st_j_take", "편지를 품에 넣고 날이 밝기 전에 진영을 빠져나온다")]
    if not D.get("looked"):
        out.append(("st_j_look", "편지를 등잔에 비춰 자세히 살핀다"))
    out.append(("st_j_leave", "보지 못한 척 제자리에 두고 다시 눕는다"))
    return out


def _stolen_resolve(world, aid):
    p = _p(world)
    rng = world.rng
    S = ensure(world)
    D = world.flags.get(SCENE) or {}
    tgt = world.characters.get(D.get("target"))
    chief = _chief(world)
    if not tgt or not tgt["alive"]:
        _end(world)
        return {"scene_type": "routine", "facts": ["돌아와 보니 이미 지난 일이 되어 있었다."]}
    tn = _nm(world, tgt["id"])
    if aid == "st_j_look":
        D["looked"] = True
        if p["attributes"]["지력"] + rng.randrange(-15, 16) >= 70:
            line = ("먹이 아직 다 마르지 않아 손끝에 묻어났다. 몇 번 오간 편지라면 이럴 리 없다. 게다가 이렇게 귀한 글을 술 취한 장수가 "
                    "아무렇게나 흘려 두었다. 누군가 보라고 펼쳐 둔 것이다." if D["fake"] else
                    "봉투에 손때가 묻어 있었다. 접힌 자국이 여러 번이고, 글씨도 서두른 흔적이 없었다. 몇 번이고 주고받은 글이다.")
        else:
            line = "등잔을 가까이 대고 보았지만 별다른 것은 눈에 띄지 않았다. 코 고는 소리가 잠깐 멎었다가 다시 이어졌다."
        return {"scene_type": "danger", "facts": [line]}
    if aid == "st_j_leave":
        _end(world)
        return {"scene_type": "routine", "facts": ["편지를 제자리에 두고 돌아누웠다. 이튿날 아침 적장은 아무 일 없었다는 듯 배웅했다. "
                                                   f"돌아와서도 {tn}의 얼굴을 볼 때마다 그 글이 떠올랐다."]}
    if aid == "st_j_take":
        world.log_event("stolen_letter", [p["id"], tgt["id"]] + ([D["schemer"]] if D.get("schemer") else []),
                        [f"주인공이 적진에서 {{p:{tgt['id']}}}의 내통 편지를 훔쳐 옴 ({'적이 꾸며 흘린 것' if D['fake'] else '진짜'})"],
                        visibility="secret", source="모략")
        lead = "편지를 품에 넣고 첫닭이 울기 전에 몰래 적진을 빠져나왔다. 뒤쫓는 이는 없었다."
        if not chief:
            D["stage"] = "judge"
            world.flags[SCENE] = D
            return {"scene_type": "danger", "facts": [lead + f" 진영에 돌아와 편지를 다시 펼쳤다. {tn}의 이름이 또렷했다. 이 일을 어찌할지는 장수인 당신이 정한다."]}
        cn = _nm(world, chief["id"])
        decide = "question" if chief["attributes"]["지력"] >= 75 or rng.random() < 0.3 else "kill"
        facts = [lead + f" 돌아오자마자 {cn}에게 편지를 바쳤다."]
        facts.append(f"{josa(cn, '은/는')} 편지를 읽자마자 " + (f"{josa(tn, '을/를')} 불러들여 캐물었다." if decide == "question"
                                                         else f"얼굴이 시뻘게져 {josa(tn, '을/를')} 끌어내 베라고 소리쳤다."))
        return _judge(world, D, decide, facts, by_player=False)
    # 장수인 주인공이 정한다
    decide = {"st_j_kill": "kill", "st_j_question": "question", "st_j_watch": "watch"}.get(aid, "watch")
    return _judge(world, D, decide, [], by_player=True)


def _judge(world, D, decide, facts, by_player):
    p = _p(world)
    rng = world.rng
    S = ensure(world)
    tgt = world.characters[D["target"]]
    tn = _nm(world, tgt["id"])
    a = _army(world)
    chief = _chief(world)
    fake = D["fake"]
    _end(world)
    if decide == "question":
        sharp = (p if by_player else chief)["attributes"]["지력"]
        if fake:
            if rng.random() < 0.3 + sharp / 200:
                M.add_merit(world, p["id"], 3, "적이 흘린 거짓 편지를 가려냄")
                facts.append(f"{josa(tn, '은/는')} 편지를 보고 땅에 엎드려 울부짖었다. 글씨도 다르고 그런 글을 쓴 적도 없다고 했다. "
                             "날짜를 맞춰 보니 그날 그는 순라를 돌고 있었다. 적이 일부러 흘린 편지였다. 하마터면 제 손으로 제 장수를 벨 뻔했다.")
                world.add_chronicle(f"적이 흘린 거짓 편지를 가려내 {josa(tn, '을/를')} 살렸다.")
                return {"scene_type": "news", "facts": facts}
            M.leave(world, tgt["id"], "내통했다는 의심을 받아 쫓겨남")
            world.adjust(tgt["id"], p["id"], resentment=35)
            facts.append(f"{josa(tn, '은/는')} 끝내 결백을 외쳤지만, 의심을 씻지 못하고 군영에서 쫓겨났다. 떠나며 당신을 돌아보는 눈에 원망이 가득했다.")
            _reveal_later(world, tgt, by_player, died=False)
            return {"scene_type": "news", "facts": facts}
        if rng.random() < 0.6:
            decide = "kill"
            facts.append(f"편지를 들이밀자 {tn}의 얼굴이 하얗게 질렸다. 몇 마디 만에 말이 꼬였고, 끝내 무릎을 꿇었다.")
        else:
            M.leave(world, tgt["id"], "적에게 넘어감")
            if a:
                gone = min(a["troops"] - 1, max(10, a["troops"] // 20))
                a["troops"] -= gone
                facts.append(f"{josa(tn, '은/는')} 그런 일이 없다고 버텼다. 그날 밤, {josa(tn, '은/는')} 제 군사 {gone}명을 이끌고 적진으로 달아났다. 편지는 진짜였다.")
            return {"scene_type": "news", "facts": facts}
    if decide == "watch":
        if fake:
            facts.append(f"{josa(tn, '을/를')} 몰래 지켜보게 했다. 한 달이 지나도록 수상한 낌새는 없었다. 적이 흘린 편지였던 모양이다.")
            if by_player:
                M.add_merit(world, p["id"], 2, "적의 꾀에 넘어가지 않음")
            return {"scene_type": "routine", "facts": facts}
        if rng.random() < 0.55:
            facts.append(f"{josa(tn, '을/를')} 몰래 지켜보게 했다. 열흘 뒤 밤, 적진으로 가는 심부름꾼을 붙잡았다. 품에서 {tn}의 글이 나왔다. "
                         f"그 자리에서 {josa(tn, '을/를')} 묶었다.")
            decide = "kill"
        else:
            M.leave(world, tgt["id"], "적에게 넘어감")
            facts.append(f"{josa(tn, '을/를')} 몰래 지켜보게 했으나, 낌새를 챘는지 며칠 뒤 밤 군영을 빠져나가 적진으로 넘어갔다.")
            return {"scene_type": "news", "facts": facts}
    # kill
    _npc_dies(world, tgt, "적과 내통했다는 편지가 나와 목이 베임", "처형", f"{{p:{tgt['id']}|이/가}} 내통했다는 편지가 나와 목이 베였다",
              killer=(p["id"] if by_player else (chief or {}).get("id")), behind=D.get("schemer") if fake else None)
    facts.append(f"{josa(tn, '은/는')} 끝까지 억울하다고 외쳤다. 군영 문 앞에 그의 목이 걸렸다." if fake else
                 f"{tn}의 목이 군영 문 앞에 걸렸다. 적과 내통한 자의 끝이었다.")
    if fake:
        _reveal_later(world, tgt, by_player, died=True)
    else:
        M.add_merit(world, p["id"], 6, "적과 내통한 자를 찾아냄")
        world.add_chronicle(f"적진에서 편지를 가져와 내통한 {josa(tn, '을/를')} 찾아냈다.")
    return {"scene_type": "news", "facts": facts}


def _reveal_later(world, tgt, by_player, died):
    """거짓 편지였다는 것이 뒤늦게 드러난다 (채모·장윤을 벤 조조처럼)."""
    S = ensure(world)
    chief = _chief(world)
    S.setdefault("reveal", []).append({"day": world.date + world.rng.randrange(15, 40), "name": tgt["name"], "died": died,
                                       "by_player": by_player, "chief": chief["id"] if chief else None})


def _reveal_daily(world, day):
    S = ensure(world)
    for R in list(S.get("reveal") or []):
        if day < R["day"]:
            continue
        S["reveal"].remove(R)
        what = "목을 벤" if R["died"] else "쫓아낸"
        text = (f"적진에서 넘어온 포로의 입에서 알게 되었다. 그날 밤 탁자 위의 편지는 적장이 일부러 흘려 둔 것이었다. "
                f"{josa(R['name'], '은/는')} 아무 죄도 없었다. 적의 꾀에 걸려 제 손으로 제 사람"
                + ("의 목을 벤 것이다." if R["died"] else "을 쫓아낸 것이다."))
        c = world.characters.get(R["chief"]) if R.get("chief") else None
        if c and c["alive"] and not R["by_player"]:
            add_doubt(world, 15, "거짓 편지를 훔쳐 와 애먼 장교를 잃게 함", cid=c["id"])
            world.adjust(c["id"], world.player_id, trust=-15, respect=-10)
            text += f" {josa(c['name'], '은/는')} 그 편지를 가져온 당신을 한동안 쳐다보지 않았다."
        a = _army(world)
        if a:
            a["morale"] = clamp(a["morale"] - 10, 0, 100)
        world.witnessed.append({"text": text, "raw": True, "stop": True})
        world.add_chronicle(f"적의 꾀에 걸려 죄 없는 {R['name'] + '의 목을 벤' if R['died'] else josa(R['name'], '을/를') + ' 쫓아낸'} 일을 알았다.")


# ------------------------------------------------------------ 5) 흘려 주는 편지 (주유가 장간에게 쓴 꾀) — 적의 사자가 내 진영에 온다

def _start_envoy(world, b):
    sch = _schemer(world, b["faction"])
    dep = _deputy(world, b)
    D = {"kind": "envoy", "day": world.date, "foe": b["id"], "envoy": sch["id"] if sch and sch.get("army") == b["id"] else None,
         "deputy": dep["id"] if dep else None}
    world.flags[SCENE] = D
    world.phase = PHASE
    who = _nm(world, D["envoy"]) if D["envoy"] else "말솜씨 좋다는 적의 사자"
    text = (f"{b['name']}에서 {josa(who, '이/가')} 찾아왔다. 싸우러 온 것이 아니라 옛정을 핑계로 술이나 한잔하자는 것이었다. "
            "말끝마다 항복하면 큰 벼슬이 기다린다는 뜻이 묻어났다. 오늘 밤은 진영 안에서 묵어 가겠다고 했다.")
    world.witnessed.append({"text": text, "raw": True, "stop": True})


def _envoy_candidates(world, D):
    out = []
    if D.get("deputy") and world.characters.get(D["deputy"], {}).get("alive"):
        dn = _nm(world, D["deputy"])
        out.append(("st_k_plant", f"취한 척 곯아떨어지고, {dn}에게서 온 것처럼 꾸민 편지를 탁자에 흘려 둔다"))
    out.append(("st_k_feast", "후히 대접하되 군사 이야기는 한마디도 하지 않고 돌려보낸다"))
    out.append(("st_k_hold", "사자를 붙잡아 가두고 적진에 본때를 보인다"))
    return out


def _envoy_resolve(world, aid):
    p = _p(world)
    rng = world.rng
    D = world.flags.get(SCENE) or {}
    b = M.army(world, D.get("foe"))
    _end(world)
    if not b or not b["alive"]:
        return {"scene_type": "routine", "facts": ["사자는 이미 돌아간 뒤였다."]}
    bc = world.characters.get(b.get("commander"))
    if aid == "st_k_hold":
        b["morale"] = clamp(b["morale"] - 5, 0, 100)
        if bc:
            world.adjust(bc["id"], p["id"], resentment=20)
        return {"scene_type": "routine", "facts": ["사자를 묶어 옥에 가두었다. 군사들은 통쾌해했다. 적진에서는 이를 갈 것이다."]}
    if aid == "st_k_feast":
        return {"scene_type": "routine", "facts": ["밤새 술잔을 나누며 옛이야기만 했다. 사자가 군사 이야기를 꺼낼 때마다 잔을 채워 말을 막았다. "
                                                   "이튿날 사자는 빈손으로 돌아갔다."]}
    dep = world.characters.get(D.get("deputy"))
    if not dep or not dep["alive"] or not bc:
        return {"scene_type": "routine", "facts": ["꾸밀 거리가 마땅치 않아 그냥 돌려보냈다."]}
    dn, bcn = _nm(world, dep["id"]), _nm(world, bc["id"])
    ew = world.characters[D["envoy"]]["attributes"]["지력"] if D.get("envoy") else 60
    odds = 0.35 + (p["attributes"]["지력"] - ew) / 150 + (0.2 if "의심병" in bc.get("traits", []) else 0) - bc["attributes"]["지력"] / 400
    facts = [f"밤에 {dn}의 이름으로 꾸민 편지를 탁자 위에 펼쳐 두고, 술에 곯아떨어진 척 코를 골았다. "
             "새벽녘, 사자가 몸을 일으켜 탁자를 뒤지는 소리가 났다. 아침에 보니 편지는 사라지고 사자도 서둘러 떠나고 없었다."]
    world.log_event("planted_letter", [p["id"], bc["id"], dep["id"]], [f"주인공이 적의 사자에게 {{p:{dep['id']}}}의 거짓 내통 편지를 흘림"],
                    visibility="secret", source="모략")
    if rng.random() < clamp(odds, 0.05, 0.8):
        b["morale"] = clamp(b["morale"] - 20, 0, 100)
        if dep.get("historical"):
            M.leave(world, dep["id"], "내통했다는 의심을 받아 쫓겨남")
            facts.append(f"며칠 뒤 소식이 들려왔다. {josa(bcn, '이/가')} {josa(dn, '을/를')} 내통한 자로 의심해 군권을 빼앗고 내쫓았다고 했다. 적진이 술렁였다.")
        else:
            _npc_dies(world, dep, "적과 내통했다는 편지가 나와 목이 베임", "처형", f"{{p:{dep['id']}|이/가}} 내통했다는 편지가 나와 목이 베였다",
                      killer=bc["id"], behind=p["id"])
            facts.append(f"며칠 뒤 소식이 들려왔다. {josa(bcn, '이/가')} 사자가 훔쳐 온 편지를 보고 {josa(dn, '을/를')} 베었다고 했다. 적진에는 물길과 군사를 아는 장수가 하나 줄었다.")
        gone = int(b["troops"] * rng.uniform(0.05, 0.12))
        b["troops"] -= gone
        M.add_merit(world, p["id"], 8, f"거짓 편지를 흘려 {b['name']}의 장수를 없앰")
        world.add_chronicle(f"적의 사자에게 거짓 편지를 흘려 {josa(dn, '을/를')} 없앴다.")
    else:
        facts.append(f"그러나 며칠이 지나도 적진은 조용했다. {josa(bcn, '이/가')} 그 편지를 믿지 않았거나, 사자가 꾀를 알아챈 모양이었다.")
    return {"scene_type": "news", "facts": facts}


# ------------------------------------------------------------ 6) 밀조 — 옥대 속의 조서 (199, 동승)

MIJO_FROM, MIJO_TO = (199, 1, 1), (199, 12, 30)
XUDU = "yeongcheon"


def _mijo_daily(world, day):
    from engine import calendar, edicts, wanted
    from engine.history import K, fired, alive
    S = ensure(world)
    Y = S.get("mijo")
    p = _p(world)
    if Y and Y.get("joined") and not Y.get("done") and fired(world, "dongcheng_plot"):
        Y["done"] = True
        if p.get("location") == XUDU:
            _start(world, "mijo_caught")
            world.witnessed.append({"text": "허도에 피바람이 불었다. 동승의 집에서 옥대 속 밀조와 피로 쓴 이름들이 나왔다. 그 끝에 당신의 이름도 있었다. "
                                            "새벽, 대문을 부수는 소리가 났다. 승상부의 군사들이 집을 에워쌌다.", "raw": True, "stop": True})
        else:
            edicts.outlaw(world, "천자의 밀조를 핑계로 승상을 해치려 한 죄")
            world.witnessed.append({"text": "허도에서 동승의 일이 드러났다는 소식이 왔다. 피로 쓴 이름들 가운데 당신의 이름도 있었다. "
                                            "허도에 있지 않았던 것이 목숨을 살렸다. 이제 조조는 당신을 원수로 볼 것이다.", "raw": True, "stop": True})
            if (_army(world) or {}).get("faction") == "조조군":
                M.leave(world, p["id"], "밀조의 일이 드러나 조조를 등짐")
                p["faction"] = None
        return
    if Y:
        return
    if not (calendar.to_ord(*MIJO_FROM) <= day <= calendar.to_ord(*MIJO_TO)) or day % 15:
        return
    if not fired(world, "fengtianzi") or fired(world, "dongcheng_plot") or not alive(world, "dongcheng", "caocao"):
        return
    if edicts.ensure(world).get("outlaw") or p.get("faction") in ("황건",):
        return
    s = edicts.standing(world)
    near = wanted.hops(p.get("location") or p["home"], XUDU) <= 2
    if not ((s >= 2 and near) or s >= 3) or world.rng.random() > 0.35:
        return
    S["mijo"] = {"offered": day}
    _start(world, "mijo")
    dc = K(world, "dongcheng")
    world.rel(p["id"], dc["id"]).update({"met": True, "knows_name": True, "seen": True})
    where = "허도의 집으로" if p.get("location") == XUDU else "먼 길을 몰래 달려와"
    world.witnessed.append({"text": f"밤늦게 거기장군 동승이 {where} 당신을 찾아왔다. 사람을 물리고 문을 닫자, 동승은 허리에서 옥대를 끌러 "
                                    "솔기를 뜯었다. 안에서 흰 비단 한 폭이 나왔다. 천자가 손가락을 깨물어 피로 쓴 글이었다. "
                                    "'조조가 권세를 함부로 하여 짐을 업신여기니, 충의로운 신하들은 힘을 모아 이 역적을 없애라.' "
                                    "그 아래 이미 몇 사람의 이름이 피로 적혀 있었다. 동승이 떨리는 목소리로 말했다. '그대도 한의 신하요. 이름을 올리겠소?'",
                            "raw": True, "stop": True})
    world.add_chronicle("동승이 찾아와 천자의 밀조를 보였다.")


def _mijo_candidates(world, D):
    if D["kind"] == "mijo_caught":
        return [("st_y_flee", "뒷담을 넘어 달아난다"),
                ("st_y_fight", "칼을 뽑아 들고 대문 앞에서 맞선다"),
                ("st_y_beg", "무릎을 꿇고 끌려가 승상 앞에서 목숨을 빈다")]
    return [("st_y_sign", "손가락을 깨물어 피로 이름을 적는다"),
            ("st_y_refuse", "이름은 올리지 않되, 본 것은 무덤까지 가져가겠다고 맹세한다"),
            ("st_y_report", "동승을 돌려보낸 뒤 조조에게 이 일을 고한다")]


def _mijo_resolve(world, aid):
    from engine import edicts, life
    from engine.history import K, kill
    p = _p(world)
    rng = world.rng
    S = ensure(world)
    Y = S.setdefault("mijo", {})
    D = world.flags.get(SCENE) or {}
    _end(world)
    if D.get("kind") == "mijo_caught":
        if aid == "st_y_flee" and p["attributes"]["무력"] + rng.randrange(-20, 21) >= 65:
            edicts.outlaw(world, "천자의 밀조를 핑계로 승상을 해치려 한 죄")
            world.add_chronicle("동승의 일이 드러나 허도를 빠져나와 달아났다.")
            return {"scene_type": "danger_resolved", "facts": ["뒷담을 넘어 골목으로 뛰었다. 등 뒤에서 횃불이 쫓아왔다. 성문이 닫히기 전에 수레 밑에 숨어 허도를 빠져나왔다. "
                                                               "살았다. 그러나 이제 천하에 몸 둘 곳이 많지 않다."]}
        if aid == "st_y_fight" and p["attributes"]["무력"] + rng.randrange(-15, 16) >= 95:
            edicts.outlaw(world, "천자의 밀조를 핑계로 승상을 해치려 한 죄")
            return {"scene_type": "danger_resolved", "facts": ["대문을 부수고 들어온 군사 여럿을 베어 넘기고 피투성이가 되어 포위를 뚫었다. 밤새 달려 허도를 벗어났다."]}
        how = {"st_y_flee": "뒷담을 넘다 붙잡혔다.", "st_y_fight": "칼을 휘둘러 몇을 베었지만, 끝없이 밀려드는 군사를 당할 수 없었다.",
               "st_y_beg": "끌려가 조조 앞에 무릎을 꿇었다. 조조는 피로 쓴 이름을 손가락으로 짚어 보이고는 고개를 돌렸다."}.get(aid, "")
        life.player_dies(world, "천자의 밀조를 받든 일이 드러나 동승과 함께 죽음")
        return {"scene_type": "death", "facts": [how, "동승과 그 무리와 함께 저잣거리에서 목이 베였다. 천자의 피로 쓴 글에 이름을 올린 값이었다."]}
    dc = K(world, "dongcheng")
    if aid == "st_y_sign":
        Y["joined"] = True
        world.adjust(dc["id"], p["id"], affection=20, trust=25)
        world.add_chronicle("천자의 밀조에 피로 이름을 올렸다.")
        return {"scene_type": "conversation", "facts": ["손가락을 깨물어 비단 끝에 이름을 적었다. 피가 번졌다. 동승이 두 손으로 당신의 손을 감싸 쥐었다. "
                                                        "'이 일이 새어 나가면 우리 모두의 삼족이 끝이오.' 동승은 옥대를 다시 꿰매어 허리에 차고 어둠 속으로 사라졌다. "
                                                        "이제 때를 기다릴 뿐이다. 허도에 오래 머물수록 위태로울 것이다."], "focus_npc": dc["id"]}
    if aid == "st_y_refuse":
        Y["refused"] = True
        if rng.random() < 0.3:
            edicts.ensure(world)["suspicion"] += 20
        return {"scene_type": "conversation", "facts": ["'이 일은 들은 적도 본 적도 없는 것으로 하겠소.' 동승은 한참 당신을 보다가, 쓸쓸히 웃고 돌아갔다."],
                "focus_npc": dc["id"]}
    # 고한다 — 역사가 바뀐다 (동승의 일이 한 해 일찍 드러난다)
    Y["reported"] = True
    kill(world, "dongcheng", "천자의 밀조로 조조를 죽이려던 일이 고발되어 삼족과 함께 죽었다")
    if "dongcheng_plot" not in world.history["fired"]:
        world.history["fired"].append("dongcheng_plot")
    from engine import death
    death.record(world, dc, kind="처형", via=[])
    world.log_event("death", [dc["id"]], [f"{{p:{dc['id']}|이/가}} 주인공의 고발로 밀조의 일이 드러나 삼족과 함께 죽었다"], cause="처형", source="모략")
    M.add_merit(world, p["id"], 15, "동승의 역모를 고함")
    cc = K(world, "caocao")
    if cc:
        world.adjust(cc["id"], p["id"], trust=25, respect=15)
    for c in world.characters.values():
        if c["alive"] and c["id"] != p["id"] and c["personality"].get("도덕", 50) >= 60 and world.rel(c["id"], p["id"]).get("met"):
            world.adjust(c["id"], p["id"], affection=-15, respect=-15)
    world.add_chronicle("동승이 보인 천자의 밀조를 조조에게 고했다. 동승과 그 무리가 삼족과 함께 죽었다.")
    world.log_event("betrayal", [p["id"], dc["id"]], ["주인공이 천자의 밀조를 조조에게 고함"], visibility="public", source="모략")
    return {"scene_type": "news", "facts": ["동승을 돌려보내고 그 길로 승상부를 찾아가 고했다. 그날 밤 동승의 집에 군사들이 들이닥쳤다. "
                                            "옥대 속의 밀조와 피로 쓴 이름들이 나왔다. 동승과 왕자복·충집·오석이 삼족과 함께 죽었고, 동승의 딸 동귀인까지 끌려 나가 죽었다. "
                                            "천자가 울며 빌었으나 소용없었다.",
                                            "조조는 당신의 손을 잡고 크게 상을 내렸다. 그러나 길에서 마주치는 선비들은 당신을 보면 고개를 돌렸다. "
                                            "천자의 피로 쓴 글을 팔아넘긴 사람이라고."]}


# ------------------------------------------------------------ 잇기

def candidates(world):
    D = world.flags.get(SCENE) or {}
    k = D.get("kind")
    if k == "hostage":
        out = _hostage_candidates(world, D)
    elif k == "smear":
        out = _smear_candidates(world, D)
    elif k == "accused":
        out = _accused_candidates(world, D)
    elif k == "surrender":
        out = _surrender_candidates(world, D)
    elif k == "stolen":
        out = _stolen_candidates(world, D)
    elif k == "envoy":
        out = _envoy_candidates(world, D)
    elif k in ("mijo", "mijo_caught"):
        out = _mijo_candidates(world, D)
    else:
        world.phase = "world"
        return []
    return [{"id": i, "label": l, "hint": "모략"} for i, l in out]


def resolve(world, aid):
    D = world.flags.get(SCENE) or {}
    k = D.get("kind")
    if k == "hostage":
        return _hostage_resolve(world, aid)
    if k == "smear":
        return _smear_resolve(world, aid)
    if k == "accused":
        return _accused_resolve(world, aid)
    if k == "surrender":
        return _surrender_resolve(world, aid)
    if k == "stolen":
        return _stolen_resolve(world, aid)
    if k == "envoy":
        return _envoy_resolve(world, aid)
    if k in ("mijo", "mijo_caught"):
        return _mijo_resolve(world, aid)
    _end(world)
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


def context_line(world):
    """AI에게: 장수의 의심, 적에게 잡힌 식구."""
    S = world.flags.get("strat") or {}
    out = []
    chief = _chief(world)
    d = doubt(world)
    if chief and d >= 30:
        out.append(f"주인공이 섬기는 {josa(chief['name'], '은/는')} 주인공을 {'몹시 ' if d >= 60 else ''}의심하고 있다 (적의 이간 탓).")
    H = S.get("hostage")
    if H and world.characters.get(H.get("kin")):
        out.append(f"주인공의 식구({_kin_label(world, world.characters[H['kin']])})가 {H['enemy_fac']}에게 붙잡혀 있다.")
    Y = S.get("mijo") or {}
    if Y.get("joined") and not Y.get("done"):
        out.append("주인공은 천자의 밀조(옥대 속 조서)에 피로 이름을 올린 몸이다. 들키면 삼족이 끝난다 (속으로 늘 조마조마하다).")
    elif Y.get("reported"):
        out.append("주인공은 동승의 밀조를 조조에게 고해 바쳤다. 한실을 따르는 선비들이 등을 돌렸다.")
    if world.phase == "world" and _envoy_candidates_world(world):
        out.append("요 며칠 군막에서는 적진에 사자를 보내 속을 떠볼까 하는 의논이 오간다 (장교들 사이에 도는 말).")
    return " ".join(out)
