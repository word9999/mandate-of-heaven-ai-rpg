"""거짓 편지 — 누군가 남의 이름을 빌려 편지를 꾸며 보내 주인공을 속인다.

- 누가 꾸미나: 주인공에게 원한을 품은 아는 사람(앞서 벌어진 일이 곧 까닭이다), 또는 돈을 노리는 사기꾼.
  까닭 없는 사람은 꾸미지 않는다. 다 밝혀지면 '지난날의 원한'을 짚어 준다.
- 세 가지:
  home  — 고향 식구 이름으로 '어머니가 위독하다, 어서 오너라' → 길목에 사람을 풀어 둔다.
  money — 고향 식구 이름으로 '빚에 몰렸다, 이 사람 편에 돈을 보내라' → 심부름꾼이 돈을 들고 사라진다.
  meet  — 아는 사람 이름으로 '긴히 할 말이 있다, 오늘 밤 혼자 와 달라' → 그 자리에 칼이 기다린다.
- 진짜 급한 편지도 같은 모양으로 온다 (식구가 정말 앓거나, 집이 정말 쪼들리거나, 벗이 정말 만나자 하거나).
  그래서 겉만 보고는 가릴 수 없다. 옛날 편지는 대개 남이 대신 써 주었으니 낯선 글씨도 증거가 못 된다.
- 단서: 눈치(지력)가 좋으면 말투가 어긋나는 대목이 눈에 걸린다. 심부름꾼이 수상쩍기도 하다(진짜에서도 가끔).
- 가리는 법: 심부름꾼을 붙잡고 캐묻기(사흘 안), 먼저 편지를 띄워 알아보기(보름 남짓 걸린다), 무시하기.
- 숫자는 드러내지 않는다.
"""

from data.regions import REGIONS
from engine.world import josa

GAP = 200        # 이런 급한 편지 사이 (날)
CHANCE = 0.006   # 하루에 이런 편지가 올 몫
ASK_DAYS = 3     # 심부름꾼이 고을에 머무는 날
LIVE = 20        # 편지가 유효한 날 (만나자는 편지는 그날 밤뿐)


def _p(world):
    return world.player


def _name(world, cid):
    c = world.characters[cid]
    r = world.rel(world.player_id, cid)
    kin = c.get("family", {}).get("of_player")
    if kin:
        return kin
    nm = c["name"] if r.get("knows_name") else world.display_name(cid)
    who = world.who(cid)
    return f"{who} {nm}" if who and who not in nm else nm


def _foes(world):
    """주인공에게 원한을 품은, 서로 아는 어른 (그것이 꾸밀 까닭이다)."""
    pid = world.player_id
    out = []
    for c in world.characters.values():
        if c["id"] == pid or not c["alive"] or world.age_of(c["id"]) < 16:
            continue
        if c.get("family", {}).get("of_player") or c.get("historical"):
            continue  # 이름난 역사 인물은 이런 좀스러운 짓을 하지 않는다 (연의의 인물됨을 지킨다)
        key = f"{c['id']}>{pid}"
        r = world.relationships.get(key)
        if not r or not r.get("met"):
            continue
        mine = world.relationships.get(f"{pid}>{c['id']}") or {}
        if not mine.get("met"):
            continue
        if r["resentment"] >= 30 or ("맞수" in (r.get("types") or []) and r["resentment"] >= 15):
            out.append(c)
    return out


def _friend(world):
    """만나자는 편지에 이름을 빌릴 만한 사람: 같은 고을의 벗이나 가까운 사람."""
    p = _p(world)
    pid = p["id"]
    out = []
    for c in world.characters.values():
        if c["id"] == pid or not c["alive"] or c.get("location") != p.get("location") or world.age_of(c["id"]) < 15 \
                or c.get("family", {}).get("of_player"):  # 식구는 쪽지로 불러내지 않는다
            continue
        r = world.relationships.get(f"{pid}>{c['id']}") or {}
        if not r.get("knows_name"):
            continue
        rb = world.relationships.get(f"{c['id']}>{pid}") or {}
        if set(r.get("types") or []) & {"벗", "전우", "동지", "친구"} or rb.get("affection", 0) >= 30:
            out.append(c)
    return out


def ensure(world):
    return world.flags.setdefault("forgery", {"last": world.date - GAP // 2})


# ------------------------------------------------------------ 편지가 온다

def daily(world, day, writer, away):
    """letters.daily에서 부른다. writer: 고향에서 편지를 쓸 만한 식구 (없으면 None)."""
    p = _p(world)
    F = ensure(world)
    if world.phase != "world" or p.get("army") or world.flags.get("player_traveling") or world.flags.get("urgent_letter"):
        return
    if day - F.get("last", 0) < GAP or world.rng.random() > CHANCE:
        return
    if day - (world.flags.get("letters") or {}).get("last", -10 ** 6) < 10:
        return  # 막 평범한 편지가 온 참이면 급한 편지는 조금 뒤에 (두 편지가 한 장면에 겹치지 않게)
    rng = world.rng
    foes = _foes(world)
    kinds = []
    if away and writer:
        kinds += ["home", "money"]
    if _friend(world):
        kinds.append("meet")
    if not kinds:
        return
    kind = rng.choice(kinds)
    # 거짓이냐 참이냐: 원한 품은 사람이 있으면 꾸밀 수 있고, 돈 편지는 사기꾼도 꾸민다
    forger = None
    fake = False
    if foes and rng.random() < 0.6:
        forger = max(foes, key=lambda c: world.rel(c["id"], p["id"])["resentment"] + rng.random() * 10)
        fake = True
    elif kind == "money" and p["wealth"] >= 300 and rng.random() < 0.5:
        fake = True  # 이름 없는 사기꾼: 고향 쪽 소식을 주워듣고 꾸민다
    elif kind in ("home", "meet") and not fake:
        # 진짜로 급한 편지: 까닭이 실제로 있어야 온다
        if kind == "home" and not (writer and _sick_home(world)):
            return
        if kind == "meet" and rng.random() > 0.5:
            return
    if kind == "money" and not fake and not _poor_home(world):
        return
    F["last"] = day
    claimed = writer if kind in ("home", "money") else rng.choice(_friend(world))
    amount = 0
    if kind == "money":
        amount = max(100, min(1500, int(p["wealth"] * rng.uniform(0.3, 0.5)) // 10 * 10))
    U = {"kind": kind, "fake": fake, "forger": forger["id"] if forger else None, "claimed": claimed["id"],
         "day": day, "amount": amount, "asked": False, "checked": False}
    world.flags["urgent_letter"] = U
    text = _letter_text(world, U)
    if kind == "home":
        world.flags["home_call"] = day  # 진짜든 거짓이든 '고향으로 길을 서두른다'는 똑같이 뜬다
    world.witnessed.append({"text": text, "raw": True, "stop": True})
    world.add_chronicle(f"{_name(world, claimed['id'])}의 이름으로 급한 편지를 받았다.")


def _sick_home(world):
    p = _p(world)
    fam = p.get("family") or {}
    for cid in (fam.get("father"), fam.get("mother")):
        c = world.characters.get(cid) if cid else None
        if c and c["alive"] and c.get("illness"):
            return True
    return False


def _poor_home(world):
    p = _p(world)
    fam = p.get("family") or {}
    for cid in (fam.get("father"), fam.get("mother")):
        c = world.characters.get(cid) if cid else None
        if c and c["alive"] and c.get("wealth", 0) < 50:
            return True
    return False


def _clues(world, U):
    """눈에 걸리는 대목. 거짓이면 눈치에 따라, 참이어도 가끔 (그래서 단서만으로는 못 가린다)."""
    p = _p(world)
    rng = world.rng
    wit = p["attributes"]["지력"]
    out = []
    L = world.flags.get("letters") or {}
    if U["fake"]:
        if wit + rng.randrange(-20, 21) >= 70:
            out.append({"home": "그런데 편지 끝머리의 몇 마디가 마음에 걸렸다. 집안 어른은 그런 말을 쓰지 않는다.",
                        "money": "그런데 집안 빚 이야기가 어딘가 앞뒤가 맞지 않았다. 고향 살림을 이렇게 모르는 사람이 쓴 것 같기도 했다.",
                        "meet": "그런데 그 사람이 평소 당신을 부르던 말과 편지 속 말이 조금 달랐다."}[U["kind"]])
        if rng.random() < 0.5:
            out.append("편지를 건넨 사내는 고향 사람이 아니었다. 답장을 받아 가겠느냐는 말도 없이 서둘러 자리를 떴다."
                       if U["kind"] != "meet" else "편지를 가져온 아이는 누가 시켰느냐고 묻자 고개만 저으며 달아났다.")
    else:
        if rng.random() < 0.15:
            out.append("편지를 건넨 사람은 처음 보는 장사꾼이었다. 고향 쪽을 지나다 맡았다고 했다."
                       if U["kind"] != "meet" else "편지를 가져온 아이는 심부름 값을 받자마자 뛰어가 버렸다.")
    if U["kind"] == "home" and world.date - L.get("last_fine", -10 ** 6) <= 45:
        out.append("달포 전 편지에서는 집안이 무고하다 했는데.")
    return out


def _letter_text(world, U):
    p = _p(world)
    rng = world.rng
    c = world.characters[U["claimed"]]
    lab = _name(world, c["id"])
    hand = rng.choice([f"{lab}의 이름으로 된 편지였다. 글을 모르는 이가 흔하니 대필한 것이리라, 글씨는 낯설었다.",
                       f"{lab}의 이름으로 된 편지였다. 누군가 불러 주는 대로 받아 적은 듯 글씨가 낯설었다."]) \
        if U["kind"] != "meet" else f"{josa(lab, '이/가')} 보냈다는 짧은 쪽지였다."
    home = REGIONS.get(p.get("home"), {}).get("name", "고향")
    if U["kind"] == "home":
        kin = "어머니" if (p.get("family") or {}).get("mother") and world.characters[p["family"]["mother"]]["alive"] else "아버지"
        if c.get("family", {}).get("of_player") == kin:
            kin = "네 " + ("아버지" if kin == "어머니" else "어머니")
        body = f"'{kin}가 갑자기 쓰러져 자리보전을 하고 있다. 의원도 고개를 젓는다. 이 글을 받거든 하루라도 빨리 {josa(home, '으로/로')} 오너라.'"
        head = "인편에 고향에서 급한 편지가 왔다. "
    elif U["kind"] == "money":
        body = (f"'집안이 빚에 몰려 관아에 끌려갈 판이다. 차마 쓰기 부끄럽다마는, 이 글을 가져간 사람 편에 {U['amount']}전만 보내 다오. "
                "그이는 믿을 만한 사람이다.'")
        head = "인편에 고향에서 편지가 왔다. "
    else:
        spot = rng.choice(["성 밖 버려진 사당", "강가 나루터 뒤 갈대밭", "서쪽 고개 아래 빈 주막"])
        U["spot"] = spot
        body = f"'긴히 할 말이 있소. 남의 눈이 있으니 오늘 밤 {spot}으로 혼자 와 주시오.'"
        head = "저녁 무렵, 웬 아이가 쪽지를 건네고 갔다. "
    text = head + hand + " " + body
    clues = _clues(world, U)
    if clues:
        text += " " + " ".join(clues)
    return text


# ------------------------------------------------------------ 고르기

def active(world):
    U = world.flags.get("urgent_letter")
    if not U:
        return None
    if world.date - U["day"] > (1 if U["kind"] == "meet" else LIVE):
        world.flags.pop("urgent_letter", None)
        return None
    return U


def candidates(world):
    U = active(world)
    p = _p(world)
    if not U or world.phase != "world" or world.talking_to or p.get("army"):
        return []
    out = []
    if U["kind"] == "money" and p["wealth"] >= U["amount"]:
        out.append({"id": "letter_pay", "label": f"심부름꾼 편에 {U['amount']}전을 보낸다", "hint": "집안이 빚에 몰렸다고 한다"})
    if U["kind"] == "meet":
        lab = _name(world, U["claimed"])
        out.append({"id": "letter_meet", "label": f"밤에 {josa(lab, '이/가')} 말한 곳으로 혼자 나간다", "hint": "긴히 할 말이 있다고 한다"})
        out.append({"id": "letter_wary", "label": "일찍 가서 숨어 주위부터 살핀다", "hint": "의심이 지나친지도 모른다"})
    if not U["asked"] and world.date - U["day"] <= ASK_DAYS:
        out.append({"id": "letter_ask", "label": "편지를 가져온 사람을 찾아 꼬치꼬치 캐묻는다", "hint": "참인지 알아본다"})
    if U["kind"] in ("home", "money") and not U["checked"] and p["wealth"] >= 20:
        out.append({"id": "letter_check", "label": "먼저 고향에 편지를 띄워 사실인지 알아본다", "hint": "20전. 답이 오려면 보름은 걸린다"})
    return out


def _reveal(world, U, how):
    """꾸민 사람이 드러났다: 원한을 짚고, 관계에 남긴다."""
    p = _p(world)
    fid = U.get("forger")
    if not fid:
        return f"{how} 고향 소식을 주워들은 떠돌이 사기꾼의 짓이었다.".strip()
    f = world.characters[fid]
    world.rel(p["id"], fid).update({"met": True, "knows_name": True})
    world.adjust(p["id"], fid, resentment=20, trust=-30)
    nm = _name(world, fid)
    text = f"{how} 편지를 꾸민 것은 {nm}의 짓이었다. 지난날의 원한을 잊지 않았던 것이다.".strip()
    world.log_event("deceit", [p["id"], fid], [f"{{p:{fid}|이/가}} 거짓 편지로 {{p:{p['id']}|을/를}} 꾀어내려 했다"],
                    visibility="private")
    return text


def _ambush(world, U, where):
    """꾸민 사람이 풀어 둔 무리와 맞닥뜨린다."""
    from engine import growth, towns
    p = _p(world)
    rng = world.rng
    foe_mu = rng.randrange(50, 76)
    won = towns._won_fight(world, foe_mu)
    growth.combat(world, foe_mu, won, 0.8)
    facts = [f"{where} 복면을 쓴 사내 셋이 길을 막아섰다. 말 한마디 없이 몽둥이와 칼이 날아들었다."]
    if won:
        facts.append("한 놈의 팔을 꺾어 쓰러뜨리자 나머지는 달아났다. 쓰러진 놈의 멱살을 잡아 누가 시켰느냐고 다그쳤다.")
        facts.append(_reveal(world, U, "놈이 겁에 질려 실토했다."))
    else:
        towns._hurt(world, 10, 25, "매복에 당한 상처")
        lost = p["wealth"] // 3
        p["wealth"] -= lost
        facts.append("몇 대를 맞고 쓰러졌다. 정신을 차리니 놈들은 사라졌고, 품에 있던 돈 " + (f"{lost}전도 함께 없었다." if lost else "주머니도 뒤져져 있었다."))
        facts.append("그제야 그 편지가 이상했다는 생각이 들었다. 누가 꾸몄는지는 알 수 없었다.")
        U["unsolved"] = True
    world.add_chronicle("거짓 편지에 속아 매복을 당했다.")
    return facts


def on_go_home(world):
    """'고향으로 길을 서두른다'를 골랐을 때 (letters.resolve). 거짓이면 길목에서 일이 난다. 돌려줄 사실 목록 또는 None."""
    U = active(world)
    if not U or U["kind"] != "home":
        return None
    world.flags.pop("urgent_letter", None)
    if not U["fake"]:
        return None
    facts = _ambush(world, U, "고향 가는 길, 인적 드문 고갯마루에서")
    world.flags["fake_home_reveal"] = {"forger": U.get("forger"), "solved": not U.get("unsolved")}
    return facts


def on_arrive_home(world):
    """거짓 편지를 믿고 고향에 닿았을 때."""
    R = world.flags.pop("fake_home_reveal", None)
    if not R:
        return None
    return "집에 닿으니 식구들은 멀쩡했다. 놀란 얼굴로 '그런 편지는 보낸 적이 없다'고 했다." + \
        ("" if R["solved"] else " 누가, 왜 그런 짓을 했을까. 짚이는 얼굴이 몇 떠올랐다.")


def resolve(world, aid):
    from engine.simulation import pass_days
    p = _p(world)
    U = active(world)
    if not U:
        return {"scene_type": "routine", "facts": ["이미 지난 일이었다."]}
    rng = world.rng
    claimed = world.characters[U["claimed"]]
    if aid == "letter_ask":
        U["asked"] = True
        world.advance_parts(2)
        odds = 0.35 + p["attributes"]["지력"] / 200 + p["attributes"]["매력"] / 400
        if U["fake"]:
            if rng.random() < odds:
                world.flags.pop("urgent_letter", None)
                world.flags.pop("home_call", None)
                head = ("주막을 뒤져 그 사내를 찾아냈다. 고향 이야기를 몇 마디 물으니 말이 꼬였다. 멱살을 잡자 실토했다."
                        if U["kind"] != "meet" else "골목을 뒤져 그 아이를 붙잡았다. 엿 한 가락을 쥐여 주자 털어놓았다.")
                return {"scene_type": "routine", "facts": [head + " 편지는 거짓이었다.", _reveal(world, U, "")]}
            return {"scene_type": "routine", "facts": ["반나절을 찾아다녔지만, 편지를 가져온 이는 이미 고을을 뜬 뒤였다. 참인지 거짓인지 알 길이 없었다."]}
        if U["kind"] == "meet":
            return {"scene_type": "routine", "facts": [f"아이를 붙잡고 물으니, {josa(_name(world, claimed['id']), '이/가')} 직접 쥐여 주더라고 했다. 거짓은 아닌 듯했다."]}
        return {"scene_type": "routine", "facts": ["편지를 가져온 사람을 찾아 물었다. 고향 이웃 마을 사람이었다. 들은 대로라며, 집안 사정이 정말 그렇다고 했다."]}
    if aid == "letter_check":
        U["checked"] = True
        p["wealth"] -= 20
        world.advance_parts(1)
        world.flags.setdefault("letters", {})["verify"] = {"due": world.date + rng.randrange(12, 20), "fake": U["fake"],
                                                           "kind": U["kind"], "forger": U.get("forger")}
        if U["kind"] == "home":
            world.flags.pop("home_call", None)  # 알아보기로 했으니 곧장 떠나지는 않는다 (답이 오면 다시 정한다)
        world.flags.pop("urgent_letter", None)
        return {"scene_type": "routine", "facts": ["고향 쪽으로 가는 장사꾼에게 20전을 쥐여 주고 편지를 맡겼다. 정말 그런 일이 있느냐고 물었다. "
                                                   "답이 올 때까지 마음이 편치 않을 것이다."]}
    if aid == "letter_pay":
        world.flags.pop("urgent_letter", None)
        amt = U["amount"]
        p["wealth"] -= amt
        world.advance_parts(1)
        if U["fake"]:
            world.flags.setdefault("letters", {})["scammed"] = {"amount": amt, "forger": U.get("forger")}
            return {"scene_type": "routine", "facts": [f"{amt}전을 꾸려 심부름꾼에게 맡겼다. 사내는 몇 번이고 고개를 숙이고 길을 떠났다. "
                                                       "부디 늦지 않기를 바랐다."]}
        head = claimed
        head["wealth"] = head.get("wealth", 0) + amt
        world.adjust(head["id"], p["id"], affection=10, trust=8)
        return {"scene_type": "routine", "facts": [f"{amt}전을 꾸려 심부름꾼에게 맡겼다. 부디 늦지 않기를 바랐다."]}
    if aid in ("letter_meet", "letter_wary"):
        world.flags.pop("urgent_letter", None)
        spot = U.get("spot", "약조한 곳")
        world.advance_parts(3)
        if not U["fake"]:
            nm = _name(world, claimed["id"])
            world.adjust(claimed["id"], p["id"], affection=6, trust=6)
            world.rel(p["id"], claimed["id"])["last_talk"] = {"date": world.date, "kind": "letter_meet", "text": "남몰래 불러내 속엣말을 털어놓았다"}
            lead = f"{spot}에 숨어 한참을 살폈다. 다가오는 것은 등불 하나, {nm}뿐이었다. 숨어 있던 당신을 보고 {josa(nm, '은/는')} 어이없다는 듯 웃었다. " \
                if aid == "letter_wary" else f"{spot}에 가니 {josa(nm, '이/가')} 기다리고 있었다. "
            return {"scene_type": "routine", "facts": [lead + "남의 귀를 꺼릴 만한 속엣말이었다. 털어놓을 사람이 당신뿐이었다고 했다."]}
        if aid == "letter_wary" and rng.random() < 0.45 + p["attributes"]["지력"] / 250:
            from engine import growth
            facts = [f"해 지기 전에 {spot}에 가 덤불 속에 몸을 숨겼다. 어둠이 내리자 칼을 찬 사내 셋이 나타나 사방에 흩어져 숨었다. 기다리는 것은 벗이 아니었다."]
            if p["attributes"]["무력"] + rng.randrange(-10, 11) >= 60:
                growth.combat(world, 55, True, 0.6)
                facts.append("뒤에서 덮쳐 한 놈을 때려눕히고 칼끝을 목에 들이댔다. 나머지는 달아났다.")
                facts.append(_reveal(world, U, "놈은 벌벌 떨며 털어놓았다."))
            else:
                facts.append("숨을 죽이고 기다리다 놈들이 지쳐 돌아갈 때 뒤를 밟았다. 놈들이 들어간 집 대문을 보고서야 알았다.")
                facts.append(_reveal(world, U, ""))
            world.add_chronicle("거짓 쪽지의 매복을 미리 알아챘다.")
            return {"scene_type": "routine", "facts": facts}
        where = (f"해 지기 전에 {spot}에 가 숨어 살폈지만 아무도 보이지 않았다. 밤이 이슥해 마음을 놓고 덤불에서 나서는데, 그때"
                 if aid == "letter_wary" else f"밤이 이슥해 {spot}에 닿았다. 기다리는 이는 없었다. 그때,")
        return {"scene_type": "routine", "facts": _ambush(world, U, where)}
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


def reply_due(world, day):
    """알아보려고 띄운 편지의 답, 속아 보낸 돈의 뒷소식. letters.daily에서 부른다. 글 또는 None."""
    L = world.flags.get("letters") or {}
    V = L.get("verify")
    if V and day >= V["due"]:
        L.pop("verify")
        if V["fake"]:
            what = {"home": "앓는 사람은 없다", "money": "빚진 것도 없고 돈을 부탁한 적도 없다", "meet": ""}[V["kind"]]
            text = f"고향에서 답장이 왔다. '그런 편지는 보낸 적이 없다. {what}. 집안은 무고하니 걱정 마라. 누가 그런 몹쓸 짓을…'"
            text += " 누군가 당신을 꾀어내려 했던 것이다."
            if V.get("forger"):
                text += " 짚이는 얼굴이 하나 있었다. 지난날 당신에게 앙심을 품은 그 사람."
            return text
        if V["kind"] == "home":
            world.flags["home_call"] = day
            return "고향에서 답장이 왔다. '거짓말을 왜 하겠느냐. 병세가 깊다. 어서 오너라.' 편지를 쥔 손이 떨렸다."
        if V["kind"] == "money":
            return "고향에서 답장이 왔다. '부끄럽다마는 사정이 정말 그렇다. 형편 되는 대로 보태 다오.'"
    S = L.get("scammed")
    if S and world.rng.random() < 0.03:  # 한 달 남짓 뒤 고향 편지에서 알게 된다
        L.pop("scammed")
        text = (f"고향에서 편지가 왔다. 돈 이야기는 한 줄도 없었다. 집안은 무고하다는 말뿐이었다. "
                f"그제야 알았다. 심부름꾼 편에 보낸 {S['amount']}전은 고향에 닿지 않았다.")
        if S.get("forger"):
            text += " 그런 편지를 꾸며 낼 만큼 당신을 미워하는 사람이 누구인지, 짚이는 데가 있었다."
        return text
    return None
