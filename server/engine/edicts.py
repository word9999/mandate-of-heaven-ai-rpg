"""조정의 조서(詔書).

- 조서는 천자의 이름으로 오지만, 진짜 뜻은 그때 천자를 쥔 사람의 것이다:
  184~189 영제 곁의 십상시(벼슬은 돈으로 판다) → 189 하진과 하태후 → 189~192 동탁 → 192 왕윤 → 192~198 이각·곽사
  → 196~ 조조("천자를 끼고 제후를 부린다") 또는 원소(역사가 갈라졌을 때) → 220~ 위의 황제.
- 아무에게나 오지 않는다: 관직이 있거나, 공이 조정에 닿을 만큼 쌓였거나, 이름이 천하에 퍼진 사람에게만.
- 종류
  포상·임명: 공을 세우면 상과 벼슬. 십상시 시절엔 벼슬값(수궁전)을 내야 한다. 동탁이 주는 벼슬은 받으면 동탁 편이 된다.
  출병 명령: 관직이 있으면 "어디 도적을 치라". 받들거나, 핑계를 대거나, 거역한다(의심이 쌓인다).
  입조 소환: 의심을 받거나 자리가 높으면 "도읍으로 올라오라". 진짜일 수도, 함정일 수도 있다(하진처럼).
  토벌 조서: 반역·관원 살해·거듭 거역하면 역적이 되어 천하에 방이 붙는다.
- 숫자는 드러내지 않는다.
"""

from data.regions import REGIONS
from engine import calendar
from engine.world import josa

CHECK = 15   # 며칠마다 조정의 눈이 닿는지 본다

OFFICE_RANK = {"hyeonwi": 1, "gunri": 1, "jubu": 1, "gongjo": 1, "jongsa": 1, "dunjang": 1, "uibyeongsu": 1,
               "gunhu": 2, "hyeonryeong": 2, "gunsama": 2, "gunseung": 2, "jangsa": 2,
               "jasa": 3, "taesu": 3, "sambo": 3, "guksang": 3, "hanamyun": 3, "gyowi": 3, "gidoui": 3, "junglangjang": 3,
               "janggun": 4, "jumok": 4}
NEXT_POST = {None: "hyeonwi", "hyeonwi": "hyeonryeong", "hyeonryeong": "taesu", "dunjang": "gunhu", "gunhu": "gunsama",
             "gunsama": "gyowi", "gyowi": "junglangjang", "uibyeongsu": "hyeonwi"}
FEE = {"hyeonwi": 1000, "hyeonryeong": 5000, "taesu": 20000, "gunhu": 3000, "gunsama": 6000, "gyowi": 12000, "junglangjang": 20000}

# 지역마다 그 시절 실제로 날뛰던 무리 (출병 명령의 상대)
FOES = [("흑산적", ("기주", "병주", "유주"), 185, 205), ("백파적", ("병주", "사례"), 188, 195),
        ("황건 잔당", ("청주", "서주", "연주", "예주"), 185, 200), ("산월", ("양주",), 184, 280),
        ("강족", ("량주", "옹주"), 184, 280), ("오환", ("유주",), 184, 207), ("남만", ("익주",), 184, 280)]


def _p(world):
    return world.player


def ensure(world):
    return world.flags.setdefault("edicts", {"last": world.date, "rewarded": 0, "deeds": 0, "suspicion": 0,
                                             "orders": -10 ** 6, "summons": -10 ** 6, "dodged": 0, "outlaw": None})


def _fired(world, e):
    from engine.history import fired
    return fired(world, e)


def _alive(world, key):
    from engine.history import alive
    return alive(world, key)


def holder(world):
    """지금 천자를 쥔 사람: (이름, 그 사람의 key 또는 None, 한 줄 설명)"""
    f = lambda e: _fired(world, e)  # noqa: E731
    if f("han_end"):
        return ("위의 황제 조비", "caopi", "한은 끝났고, 조서는 위 황제의 이름으로 내려온다.")
    if f("fengtianzi_alt") and _alive(world, "yuanshao"):
        return ("원소", "yuanshao", "천자는 업에 있고, 조서에 찍힌 옥새 뒤에는 대장군 원소가 있다.")
    if f("fengtianzi") or f("fengtianzi_alt"):
        if _alive(world, "caocao"):
            return ("조조", "caocao", "천자는 허도에 있고, 조서는 천자의 이름으로 오지만 실은 조조의 뜻이라는 것을 모르는 이가 없다.")
        return ("허도의 조씨 일문", None, "조서는 허도에서 오지만, 그 뒤에 누가 있는지는 다들 안다.")
    if f("lijue_changan") and not f("lijue_end") and _alive(world, "lijue"):
        return ("이각과 곽사", "lijue", "장안의 천자는 이각·곽사의 손아귀에 있다. 조서는 그들이 쓰는 대로 나온다.")
    if f("dongzhuo_slain") and _alive(world, "wangyun"):
        return ("왕윤", "wangyun", "동탁이 죽고 사도 왕윤이 조정을 이끈다.")
    if f("dongzhuo_luoyang") and _alive(world, "dongzhuo"):
        return ("동탁", "dongzhuo", "천자의 조서라 하나, 실은 동탁의 뜻이라는 것을 모르는 이가 없다. 동탁의 벼슬을 받으면 동탁의 사람이 된다.")
    if f("lingdi_death") and _alive(world, "hejin"):
        return ("하진과 하태후", "hejin", "어린 천자 곁에서 대장군 하진과 하태후가 조정을 쥐고 있다.")
    return ("영제 곁의 십상시", None, "환관들이 천자의 귀를 막고 있다. 조서에 적힌 벼슬도 값을 치러야 내려오는 세상이다.")


def capital(world):
    """천자가 있는 도읍."""
    key = holder(world)[1]
    if key == "yuanshao":
        return "업"
    if _fired(world, "fengtianzi") or key == "caocao":
        return "허도"
    if _fired(world, "han_end"):
        return "낙양"
    if _fired(world, "changan_move"):
        return "장안"
    return "낙양"


def emperor_name(world):
    if _fired(world, "han_end"):
        return "위의 천자"
    if any(_fired(world, e) for e in ("deposition", "changan_move", "dongzhuo_slain", "lijue_changan", "fengtianzi", "fengtianzi_alt")):
        return "천자(헌제)"
    if _fired(world, "lingdi_death"):
        return "어린 천자"
    return "천자(영제)"


def standing(world):
    """조정의 눈에 띄는 정도 (0이면 조서가 오지 않는다)."""
    from engine import military as M, renown
    p = _p(world)
    off = (p.get("office") or {}).get("pos")
    s = OFFICE_RANK.get(off, 0)
    merit = M.merit_total(world, p["id"])
    if merit >= 20:
        s = max(s, 1)
    if merit >= 60:
        s = max(s, 2)
    deeds = renown._deeds(world)
    if any(d.get("tier", 0) >= 2 for d in deeds):
        s = max(s, 1)
    if any(d.get("tier", 0) >= 3 for d in deeds):
        s = max(s, 2)
    return s


def _foe_here(world):
    from engine import calendar
    p = _p(world)
    prov = REGIONS[p.get("location") or p["home"]]["province"]
    y = calendar.from_ord(world.date)[0]
    for name, provs, a, b in FOES:
        if prov in provs and a <= y <= b:
            return name
    return None


def _court_enemy(world):
    """조정과 원수인 몸 (황건 등) — 조서가 오지 않는다 (토벌만 온다)."""
    return _p(world).get("faction") in ("황건",)


# ------------------------------------------------------------ 날마다

def daily(world, day):
    p = _p(world)
    if world.phase != "world" or not p.get("alive") or world.flags.get("edict") or world.visit or world.talking_to:
        return
    E = ensure(world)
    if day - E["last"] < CHECK:
        return
    E["last"] = day
    rng = world.rng
    # 1) 토벌 조서: 반역, 관원 살해, 거듭된 거역
    if not E["outlaw"]:
        W = world.flags.get("wanted") if isinstance(world.flags.get("wanted"), dict) else {}
        why = None
        if world.flags.get("rebel_region"):
            why = "군사를 일으켜 관아를 친 죄"
        elif W.get("crime") == "관원 살해":
            why = "나라의 관원을 죽인 죄"
        elif E["suspicion"] >= 90 or E["dodged"] >= 3:
            why = "조정의 명을 거듭 거역한 죄"
        if why:
            outlaw(world, why)
            return
    if _court_enemy(world):
        return
    s = standing(world)
    if s <= 0:
        return
    from engine import military as M, renown
    merit = M.merit_total(world, p["id"])
    deeds = sum(1 for d in renown._deeds(world) if d.get("tier", 0) >= 2)
    # 2) 입조 소환: 의심을 받거나, 자리가 높으면 가끔
    if day - E["summons"] >= 180 and (E["suspicion"] >= 40 or (s >= 3 and rng.random() < 0.08)):
        E["summons"] = day
        trap = E["suspicion"] >= 60 and holder(world)[1] in ("dongzhuo", "lijue", "caocao", None) and rng.random() < 0.6
        _start(world, "summon", trap=trap)
        return
    # 3) 포상·임명: 공이 조정에 닿았다
    if merit - E["rewarded"] >= 25 or deeds > E["deeds"]:
        E["rewarded"] = merit
        E["deeds"] = deeds
        _start(world, "reward")
        return
    # 4) 출병 명령: 관직이 있고, 근처에 도적이 날뛴다
    if (p.get("office") or {}).get("pos") in OFFICE_RANK and day - E["orders"] >= 120 and rng.random() < 0.35:
        foe = _foe_here(world)
        if foe:
            E["orders"] = day
            _start(world, "order", foe=foe)


def _messenger_line(world):
    who, _, note = holder(world)
    return (f"조정의 사자가 부절을 들고 왔다. 향을 피우고 무릎을 꿇었다. 사자가 {emperor_name(world)}의 이름으로 조서를 읽어 내려갔다. "
            f"({note})")


def _start(world, kind, **kw):
    p = _p(world)
    rng = world.rng
    off = (p.get("office") or {}).get("pos")
    D = {"kind": kind, "day": world.date, **kw}
    who, key, _ = holder(world)
    lead = _messenger_line(world)
    if kind == "reward":
        post = NEXT_POST.get(off)
        from engine import military as M
        merit = M.merit_total(world, p["id"])
        if post == "taesu" and merit < 90:
            post = None  # 군 하나를 맡기기엔 아직 이르다
        gift = rng.choice([2000, 3000, 5000])
        D.update(post=post, gift=gift, fee=FEE.get(post, 0) if post and not _fired(world, "lingdi_death") else 0)
        body = f"'그대의 공을 들어 비단과 돈 {gift:,}전을 내린다."
        if post:
            from data.offices import OFFICES
            where = REGIONS[p["home"]]["name"]
            body += f" 아울러 {where} {OFFICES[post]['name']}로 삼는다.'"
        else:
            body += "'"
        text = lead + " " + body
        if D["fee"]:
            text += f" 조서를 다 읽은 사자가 목소리를 낮췄다. 벼슬을 받으려면 수궁전(궁궐을 고치는 돈) {D['fee']:,}전을 바쳐야 한다고."
        if key == "dongzhuo":
            text += " 동탁이 내리는 벼슬이었다. 받으면 천하가 당신을 동탁의 사람으로 볼 것이다."
    elif kind == "order":
        text = lead + f" '{REGIONS[p['location']]['province']} 땅을 어지럽히는 {kw['foe']}을 쳐 없애라. 늦추지 말라.'"
    elif kind == "summon":
        text = lead + f" '{josa(capital(world), '으로/로')} 올라와 천자를 뵈라.'"
        text += " 사자의 눈길이 어딘가 당신을 재는 듯했다." if kw.get("trap") else " 사자는 정중했다."
    else:
        return
    world.flags["edict"] = D
    world.phase = "edict"
    world.witnessed.append({"text": text, "raw": True, "stop": True})
    world.add_chronicle({"reward": "조정에서 상을 내리는 조서가 왔다.", "order": "조정에서 출병을 명하는 조서가 왔다.",
                         "summon": "조정에서 올라오라는 조서가 왔다."}[kind])


# ------------------------------------------------------------ 고르기

def candidates(world):
    D = world.flags.get("edict") or {}
    p = _p(world)
    k = D.get("kind")
    out = []
    if k == "reward":
        if D.get("post") and D.get("fee"):
            if p["wealth"] >= D["fee"]:
                out.append(("e_pay", f"수궁전 {D['fee']:,}전을 바치고 벼슬을 받는다"))
            out.append(("e_haggle", "사자에게 따로 예물을 쥐여 주며 벼슬값을 줄여 달라 한다"))
            out.append(("e_gift_only", "상만 받고, 벼슬은 값을 치를 수 없다며 사양한다"))
        elif D.get("post"):
            out.append(("e_accept", "머리를 조아려 조서를 받든다"))
            out.append(("e_decline", "병을 핑계로 벼슬은 사양하고 상만 받는다"))
        else:
            out.append(("e_accept", "머리를 조아려 상을 받는다"))
    elif k == "order":
        out.append(("e_obey", "조서를 받들어 군사를 이끌고 나간다"))
        out.append(("e_delay", "군사와 군량이 모자라다는 핑계로 출병을 미룬다"))
        out.append(("e_refuse", "명을 따르지 않는다"))
    elif k == "summon":
        out.append(("e_go", "명대로 올라간다"))
        if not D.get("probed"):
            out.append(("e_probe", "먼저 사람을 보내 도읍의 속사정을 알아본다"))
        out.append(("e_sick", "병을 핑계로 올라가지 않는다"))
        out.append(("e_defy", "사자를 돌려보내고 따르지 않는다"))
    else:
        out.append(("e_accept", "조서를 받든다"))
    return [{"id": i, "label": l, "hint": "조서"} for i, l in out]


def _end(world):
    world.flags.pop("edict", None)
    world.phase = "world"


def _appoint(world, post, legal="정식"):
    from engine import offices as OF
    p = _p(world)
    who, key, _ = holder(world)
    OF.appoint(world, p["id"], post, p["home"], appointer=f"조정({who})", legal=legal, quiet=True)
    if key == "dongzhuo":
        p["dong_appointee"] = True  # 동탁의 사람으로 보인다


def resolve(world, aid):
    from engine.simulation import pass_days
    from data.offices import OFFICES
    p = _p(world)
    rng = world.rng
    D = world.flags.get("edict") or {}
    E = ensure(world)
    k = D.get("kind")
    facts = []
    if k == "reward":
        gift = D.get("gift", 0)
        p["wealth"] += gift
        post = D.get("post")
        pname = OFFICES[post]["name"] if post else ""
        if aid in ("e_accept", "e_pay") and post:
            if aid == "e_pay":
                p["wealth"] -= D["fee"]
                facts.append(f"상으로 받은 것에 집안 돈을 보태 수궁전 {D['fee']:,}전을 바쳤다. 사자는 돈을 세어 보고서야 인끈을 내주었다.")
            _appoint(world, post)
            facts.append(f"인끈을 허리에 찼다. 이제 {REGIONS[p['home']]['name']} {pname}이다.")
            world.add_chronicle(f"조서를 받아 {pname}이 되었다.")
        elif aid == "e_haggle":
            if rng.random() < 0.45 and p["wealth"] >= D["fee"] // 2:
                p["wealth"] -= D["fee"] // 2
                _appoint(world, post)
                facts.append(f"사자의 소매에 예물을 넣고 한참 사정했다. 사자는 못 이기는 척 절반만 받았다. {pname}의 인끈을 받았다.")
                world.add_chronicle(f"벼슬값을 깎아 {pname}이 되었다.")
            else:
                facts.append("사자는 예물만 챙기고 코웃음을 쳤다. '값이 정해진 일이오.' 벼슬은 다른 사람에게 갈 것이다.")
                p["wealth"] = max(0, p["wealth"] - 200)
        elif aid in ("e_decline", "e_gift_only"):
            facts.append("벼슬은 사양하고 내린 상만 받았다." + (" 동탁의 벼슬을 받지 않은 것을 두고, 뜻있는 이들은 고개를 끄덕였다." if holder(world)[1] == "dongzhuo" else ""))
            if holder(world)[1] == "dongzhuo":
                E["suspicion"] += 10
        else:
            facts.append(f"상으로 비단과 돈 {gift:,}전을 받았다.")
        if gift:
            facts.insert(0, f"비단과 돈 {gift:,}전이 내려왔다.")
        _end(world)
        return {"scene_type": "news", "facts": facts}
    if k == "order":
        foe = D.get("foe", "도적")
        if aid == "e_obey":
            _end(world)
            days = rng.randrange(20, 40)
            pass_days(world, days)
            a = p["attributes"]
            win = rng.random() < 0.35 + (a["통솔"] + a["무력"]) / 400
            from engine import military as M, growth
            growth.combat(world, 60, win, 1.0)
            if win:
                M.add_merit(world, p["id"], 15, f"조서를 받들어 {foe}을 침")
                facts.append(f"관아의 군사를 모아 {calendar.days_words(days)} 동안 {foe}의 소굴을 뒤졌다. 산채 두 곳을 불사르고 우두머리의 목을 베어 조정에 올려 보냈다.")
                world.add_chronicle(f"조서를 받들어 {foe}을 쳤다.")
            else:
                from engine import towns
                towns._hurt(world, 10, 25, "토벌 싸움에서 입은 상처")
                E["suspicion"] += 10
                facts.append(f"{calendar.days_words(days)} 동안 {foe}을 쫓았지만 산길에서 매복을 만나 군사를 잃고 물러났다. 조정에 올릴 말이 궁색해졌다.")
            return {"scene_type": "news", "facts": facts}
        if aid == "e_delay":
            E["suspicion"] += 20
            E["dodged"] += 1
            _end(world)
            return {"scene_type": "routine", "facts": ["군사와 군량이 모자라다는 글을 올렸다. 사자는 말없이 돌아갔다. 조정이 이 일을 잊지는 않을 것이다."]}
        E["suspicion"] += 45
        E["dodged"] += 1
        _end(world)
        return {"scene_type": "routine", "facts": ["명을 따르지 않겠다고 했다. 사자의 얼굴이 굳었다. 그 말은 그대로 도읍에 전해질 것이다."]}
    if k == "summon":
        trap = D.get("trap")
        who, key, _ = holder(world)
        if aid == "e_probe":
            sharp = p["attributes"]["지력"] / 100
            D["probed"] = True
            world.advance_parts(2)
            if rng.random() < 0.4 + sharp / 2:
                facts.append("먼저 보낸 사람이 돌아왔다. " + (f"도읍에서는 {josa(who, '이/가')} 당신을 벼르고 있다는 말이 돈다고 했다. 올라가면 살아 돌아오기 어렵다고." if trap
                                                     else "도읍에서는 당신을 두고 별다른 말이 없다고 했다. 그저 얼굴을 보려는 것 같다고."))
            else:
                facts.append("먼저 보낸 사람은 도읍의 속사정을 끝내 알아내지 못하고 돌아왔다.")
            return {"scene_type": "routine", "facts": facts}
        if aid == "e_go":
            _end(world)
            days = pass_days(world, rng.randrange(10, 20))
            if trap:
                if rng.random() < 0.3 + p["attributes"]["무력"] / 300:
                    E["suspicion"] += 30
                    facts.append(f"도읍에 닿아 궁문을 들어서는데 문이 뒤에서 닫혔다. 휘장 뒤에서 도부수들이 뛰쳐나왔다. "
                                 "칼을 빼앗아 몇을 베고 담을 넘었다. 밤새 달려 도읍을 빠져나왔다. 이제 돌아갈 길은 없다.")
                    outlaw(world, "부름을 받고도 칼을 뽑고 달아난 죄")
                    return {"scene_type": "danger_resolved", "facts": facts}
                from engine import life
                facts.append("궁문 안에서 문이 닫혔다. 휘장 뒤에서 도부수들이 뛰쳐나왔다. 칼을 뽑을 틈도 없었다. 하진이 그랬듯이.")
                life.player_dies(world, "부름을 받고 도읍에 올라갔다가 궁 안에서 도부수들에게 죽음")
                return {"scene_type": "death", "facts": facts}
            E["suspicion"] = max(0, E["suspicion"] - 30)
            facts.append(f"{calendar.days_words(days)} 만에 도읍에 닿아 {emperor_name(world)}를 뵈었다. 곁에 선 {who}의 눈길이 오래 머물렀다. 몇 마디 묻고는 돌려보냈다. 의심은 한결 걷힌 듯했다.")
            return {"scene_type": "news", "facts": facts}
        if aid == "e_sick":
            E["suspicion"] += 15
            E["dodged"] += 1
            _end(world)
            return {"scene_type": "routine", "facts": ["자리에 누워 병이 깊다는 글을 올렸다. 사자는 방문 밖에서 한참 기침 소리를 듣다가 돌아갔다."]}
        E["suspicion"] += 50
        E["dodged"] += 2
        _end(world)
        return {"scene_type": "routine", "facts": ["사자를 그냥 돌려보냈다. 조서를 받지 않은 것이다. 이 일은 곧 천하에 알려질 것이다."]}
    _end(world)
    return {"scene_type": "routine", "facts": ["조서를 받들었다."]}


# ------------------------------------------------------------ 역적

def outlaw(world, why):
    """토벌 조서: 천하에 방이 붙고, 법을 지키는 이들이 등을 돌린다."""
    from engine import wanted
    p = _p(world)
    E = ensure(world)
    if E["outlaw"]:
        return
    who, _, _ = holder(world)
    E["outlaw"] = {"why": why, "day": world.date}
    wanted.post(world, "역적", p.get("location") or p["home"], reach=5, case_id=None)
    if p.get("office"):
        from engine import offices as OF
        OF.dismiss(world, p["id"], "역적으로 몰림", quiet=True)
    for c in world.characters.values():
        if c["alive"] and c["id"] != p["id"] and c["personality"]["도덕"] >= 55 and not c.get("family", {}).get("of_player"):
            r = world.relationships.get(f"{c['id']}>{p['id']}")
            if r and r.get("met"):
                world.adjust(c["id"], p["id"], affection=-20, trust=-25)
    text = (f"조정이 {emperor_name(world)}의 이름으로 토벌 조서를 내렸다. 죄목은 '{why}'. "
            f"(뒤에 있는 것은 {who}의 뜻이다.) 고을마다 당신의 이름과 생김새를 적은 방이 붙었고, 제후들에게 당신을 치라는 명이 내려갔다. "
            "어제까지 인사를 나누던 사람들이 눈길을 피하기 시작했다.")
    world.log_event("outlaw", [p["id"]], [text], visibility="public")
    world.witnessed.append({"text": text, "raw": True, "stop": True})
    world.add_chronicle(f"역적으로 몰려 토벌 조서가 내려졌다 ({why}).")


def context_line(world):
    """AI에게: 지금 조정을 쥔 사람, 주인공이 역적인지."""
    E = ensure(world)
    who, _, note = holder(world)
    s = f"지금 조정: {note}"
    if E.get("outlaw"):
        s += " 주인공은 토벌 조서가 내려진 역적이다."
    elif _p(world).get("dong_appointee") and _fired(world, "dongzhuo_luoyang") and not _fired(world, "dongzhuo_slain"):
        s += " 주인공은 동탁에게 벼슬을 받은 몸이다."
    return s
