"""큰 역사 이어 붙이기 2: 193년 ~ 200년 관도대전.

3단계·history2와 같은 방식이다 (가장 이른 날 + 기다리는 기간 + 조건, 끝내 안 맞으면 불발, 다른 갈래).
정사와 연의를 섞되 출처는 내부 기록에만 둔다. 날짜는 삼국지·후한서를 따랐다.

세력
- 193년 정월에 관동군이 군웅의 세력(조조군·원소군·원술군·공손찬군·도겸군·유표군…)으로 갈라진다.
- 늘 적인 사이는 battle.HOSTILE에, 동맹과 적대가 바뀌는 사이는 사건이 world.flags["war"]·["peace"]로 정한다.
  (예: 조조와 유비는 196년에 손잡았다가 199년에 원수가 된다)

플레이어가 그 군에 있으면
- 큰 싸움(팽성·복양·거야·완성·백마·관도 등)은 실제 전투가 된다(4단계 전투 장치). 하비는 실제 공성이 된다.
- 역경·관도·하비처럼 승부를 가르는 싸움은 플레이어 편이 이기면 역사가 달라질 수 있다.

갈래 예
- 조조가 죽어 있으면 천자를 맞이하는 것은 원소다(저수의 계책, 게임의 갈래). 관도도 원소가 이긴다.
- 허유가 죽어 있으면 오소 습격이 없고, 조조는 군량이 다해 물러난다.
- 관우가 없으면 안량은 조조군의 선봉에게 죽는다. 전위가 없으면 완성의 밤은 다르게 흘러간다.
- 하비에서 플레이어가 여포 편에서 끝까지 성을 지키면 백문루의 일은 일어나지 않는다.
"""

from engine import calendar
from engine import offices as OF
from engine.history import K, alive, fired, move, kill, sec, make_army, army_of_key, E


# ------------------------------------------------------------ 준비

def ensure_figures(world):
    """예전 저장 파일에도 193년 이후 사건에 필요한 인물을 넣는다."""
    if world.flags.get("fig193"):
        return
    world.flags["fig193"] = True
    from data.figures193 import FIGURES_193
    from engine.creation import spawn_historical
    missing = [h for h in FIGURES_193 if not K(world, h["key"])]
    if missing:
        spawn_historical(world, missing)


# ------------------------------------------------------------도우미

def _office(world, key, pos, where, title=None, appointer="조정", legal=None, note=""):
    ch = K(world, key)
    if ch and ch["alive"]:
        OF.appoint(world, ch["id"], pos, where, appointer=appointer, legal=legal, note=note, quiet=True, title=title)


def _fac(world, faction, *keys, to=None):
    """인물의 세력을 정하고, 군에 매이지 않았으면 그 자리로 옮긴다."""
    for k in keys:
        c = K(world, k)
        if c and c["alive"] and c["id"] != world.player_id:
            c["faction"] = faction
            if to and not c.get("army"):
                move(world, k, to)


def _set_faction(world, a, faction, name=None):
    if not a:
        return
    a["faction"] = faction
    if name:
        a["name"] = name
    for c in world.characters.values():
        if c.get("army") == a["id"] and c["alive"]:
            c["faction"] = faction


def _land(world, prov, fac):
    """역사 사건으로 그 주의 주인이 바뀌었음을 바로 적는다 (연출가가 이어받을 땅 주인 표)."""
    world.flags.setdefault("territory", {})[prov] = fac


def _war(world, fa, fb):
    pair = sorted((fa, fb))
    world.flags.setdefault("hist_clash", {})["|".join(pair)] = world.date  # 칼을 맞댄 날: 한 해 안에는 화친하지 않는다
    world.flags["peace"] = [x for x in world.flags.get("peace", []) if sorted(x) != pair]
    if pair not in [sorted(x) for x in world.flags.setdefault("war", [])]:
        world.flags["war"].append(pair)


def _peace(world, fa, fb):
    pair = sorted((fa, fb))
    world.flags["war"] = [x for x in world.flags.get("war", []) if sorted(x) != pair]
    if pair not in [sorted(x) for x in world.flags.setdefault("peace", [])]:
        world.flags["peace"].append(pair)


def _army(world, key):
    a = army_of_key(world, key)
    return a if a and a["alive"] else None


def _army_named(world, name):
    return next((a for a in world.armies if a["alive"] and a["name"] == name), None)


def _lord_army(world, key, name, faction, region, troops, recruiting=True, training=55, morale=60):
    """그 군웅의 군을 찾고, 없으면 새로 꾸린다."""
    a = _army(world, key)
    if a:
        _set_faction(world, a, faction, name)
        return a
    return make_army(world, key, name, faction, region, troops, recruiting=recruiting, training=training, morale=morale)


def _relocate(world, a, dest):
    """부대를 그 고을로 옮긴다 (행군 끝에 이르렀다고 본다)."""
    if not a or not a["alive"]:
        return
    from engine import military as M
    a["marching"] = None
    a["route"] = []
    a["location"] = dest
    a["status"] = "주둔"
    M._members_follow(world, a, arrive=True)
    cmd = world.characters.get(a["commander"])
    if cmd and cmd["alive"]:
        cmd["location"], cmd["traveling"], cmd["away"] = dest, None, None


def _player_army(world):
    from engine import military as M
    a = M.army_of(world, world.player_id)
    return a if a and a["alive"] else None


def _clash(world, a, b, hook):
    """플레이어가 두 군 가운데 하나에 있으면 실제 싸움을 건다. 걸었으면 True."""
    if a and b:  # 역사의 큰 싸움(관도·창정…)도 칼을 맞댄 날로 적는다: 한 해 안에는 화친하지 않는다
        world.flags.setdefault("hist_clash", {})["|".join(sorted((a["faction"] or "", b["faction"] or "")))] = world.date
    pa = _player_army(world)
    if not (a and b and a["alive"] and b["alive"] and pa) or pa["id"] not in (a["id"], b["id"]):
        return False
    if world.battle or world.pending_battle or world.phase != "world":
        return False
    mine, foe = (a, b) if pa["id"] == a["id"] else (b, a)
    if foe["location"] != mine["location"] or foe.get("marching"):
        foe["location"], foe["marching"], foe["status"] = mine["location"], None, "주둔"
    world.flags[f"battle_{hook}_side"] = mine["faction"]
    world.flags["last_battle"] = world.date
    world.pending_battle = {"a": mine["id"], "b": foe["id"], "hook": hook}
    return True


def _player_side_won(world, hook, faction):
    return world.flags.get(f"battle_{hook}") == "win" and world.flags.get(f"battle_{hook}_side") == faction


def _note(world, keys, text, src="연의"):
    ids = [K(world, k)["id"] for k in keys if K(world, k)]
    world.log_event("history_note", ids, [text], visibility="secret", source=src)


def _collapse(world, a):
    if a and a["alive"]:
        from engine import military as M
        M.collapse(world, a)


def _shock(world, regions, factor):
    from engine import economy
    for r in regions:
        economy._shock(world, r, "grain", factor)


def _wed(world, hk, wk):
    """역사에 기록된 혼인. 둘 다 만 18세 이상이고 짝이 없을 때만."""
    h, w = K(world, hk), K(world, wk)
    if not (h and w and h["alive"] and w["alive"]) or h.get("spouse") or w.get("spouse"):
        return False
    if world.age_of(h["id"]) < 18 or world.age_of(w["id"]) < 18:
        return False
    h["spouse"], w["spouse"] = w["id"], h["id"]
    for a, b in ((h, w), (w, h)):
        r = world.rel(a["id"], b["id"])
        r.update({"met": True, "knows_name": True})
        if "부부" not in r["types"]:
            r["types"].append("부부")
    return True


LORDS = (("caocao", "조조군", "조조의 군(청주병)", "dongpyeong", 30000),
         ("yuanshao", "원소군", "원소군", "wigun", 50000),
         ("yuanshu", "원술군", "원술군", "namyang", 30000),
         ("gongsunzan", "공손찬군", "공손찬군", "eoyang", 30000),
         ("taoqian", "도겸군", "도겸의 서주군", "donghae", 20000),
         ("liubiao", "유표군", "유표의 형주군", "namgun", 30000))


# ------------------------------------------------------------ 193

def sunjian_lord(world):
    """손견이 살아남았으면 관동군이 아니라 제 세력(손견군)의 군웅이 된다. 원술과는 아직 한편, 유표와는 원수."""
    sj = K(world, "sunjian")
    if not (sj and sj["alive"]):
        return None
    a = _army(world, "sunjian")
    if a:
        _set_faction(world, a, "손견군", "손견군")
    else:
        a = make_army(world, "sunjian", "손견군", "손견군", sj.get("location") or "jangsa", 8000, recruiting=True, training=65, morale=75)
    sj["faction"] = "손견군"
    if fired(world, "coalition"):  # 옥새를 품고 돌아가다 유표에게 길을 막힌 원한. 양양을 에워싼 채 형주를 노린다
        _war(world, "손견군", "유표군")
        if a and not world.flags.get("sunjian_seated"):
            _relocate(world, a, "namgun")
    elif a and not world.flags.get("sunjian_seated"):
        _relocate(world, a, "jangsa")
    world.flags["sunjian_seated"] = True
    _fac(world, "손견군", "sunce", "chengpu", "huanggai", "hantang", to=(a or {}).get("location"))
    _peace(world, "손견군", "원술군")
    return a


def add_feud(world, fa, fb, key=None):
    """피맺힌 원한 (아버지·형제를 죽인 원수). key인 사람이 살아 있는 동안 두 세력은 화친하지 않는다."""
    fe = world.flags.setdefault("feud", [])
    if [fa, fb, key] not in fe:
        fe.append([fa, fb, key])


def _wu(world):
    """손권이 강동의 주인인가 (손책이 단도에서 죽지 않고 살아 있으면 손권은 아직 주인이 아니다)."""
    return alive(world, "sunquan") and not alive(world, "sunce")


def _standoff(world):
    """적벽에서 불길이 번지지 않아 두 군이 강을 사이에 두고 버틴 판인가."""
    return world.flags.get("chibi") == "대치"


def lv_free(world):
    """여포가 동탁(또는 정원) 곁을 떠나 떠돌이가 되었는가 (장안에서 쫓겨났거나, 연환계가 드러나 달아났거나)."""
    return fired(world, "lianhuan") or fired(world, "dongzhuo_slain") \
        or (world.history.get("xr", {}).get("lianhuan") or {}).get("out") == "block"


def _warlords(world):
    world.flags["warlords"] = True
    if fired(world, "coalition"):
        text = "동탁을 치자던 제후들은 이제 저마다 제 땅을 지킨다."
    elif alive(world, "hejin"):  # 하진이 살아 동탁이 낙양에 들지 못한 판
        text = "대장군 하진이 낙양에서 조정을 쥐었으나, 천자의 영은 도성 밖으로 미치지 못했다. 각 주의 장수들은 저마다 제 땅을 지킨다."
    else:
        text = "조정의 힘이 다하자 각 주의 장수들은 저마다 제 땅을 지킨다."
    dz_alive = alive(world, "dongzhuo")
    sj_alive = alive(world, "sunjian")
    lv_out = lv_free(world)
    for key, fac, name, reg, n in LORDS:
        c = K(world, key)
        if not (c and c["alive"]):
            continue
        c["faction"] = fac
        a = _lord_army(world, key, name, fac, reg, n)
        if a and a["location"] != reg and not a.get("marching"):
            _relocate(world, a, reg)
        if key in ("caocao", "yuanshao", "gongsunzan", "taoqian", "liubiao"):
            a["recruiting"] = True
    if alive(world, "liubiao"):
        _office(world, "liubiao", "jumok", "형주", appointer="조정")
        move(world, "liubiao", "namgun")
    if alive(world, "taoqian"):
        _office(world, "taoqian", "jasa", "서주", appointer="조정")
    # 남은 '관동군'은 주인을 따라 갈라진다
    for a in world.armies:
        if a["alive"] and a["faction"] == "관동군":
            cmd = world.characters.get(a["commander"]) or {}
            _set_faction(world, a, cmd.get("faction") if cmd.get("faction") not in (None, "관동군") else "관동군")
    # 184년의 관군(황보숭·주준)은 조정이 거두고, 손견의 남은 군사는 원술에게 넘어간다
    from engine import military as M
    ys = _army(world, "yuanshu")
    for a in list(world.armies):
        if not a["alive"] or a.get("id") == (ys or {}).get("id"):
            continue
        if a["faction"] == "관군" and world.player.get("army") != a["id"]:
            M.disband(world, a, "조정이 군을 거둠")
        elif a["name"] == "손견의 남은 군사" and ys:
            ys["troops"] += a["troops"]
            a["alive"] = False
            for c in world.characters.values():
                if c.get("army") == a["id"]:
                    c["army"], c["faction"] = ys["id"], "원술군"
    if dz_alive:  # 동탁이 살아 있으면 서량의 장수들은 아직 동탁의 사람이다
        dza = _army(world, "dongzhuo")
        if dza:
            _set_faction(world, dza, "동탁군")
        _fac(world, "동탁군", "lijue", "guosi", "zhangji", "zhangxiu")
        for fac in ("원소군", "조조군", "원술군"):
            _war(world, "동탁군", fac)
    else:
        lj = _army_named(world, "이각·곽사의 군") or _army(world, "lijue")
        if lj:
            _set_faction(world, lj, "이각군")
        for a in world.armies:  # 동탁이 죽은 뒤 남은 서량의 군(서영의 군 등)도 이각을 따른다
            if a["alive"] and a["faction"] == "동탁군":
                _set_faction(world, a, "이각군")
        _fac(world, "이각군", "lijue", "guosi", "zhangji", "zhangxiu", "yangfeng", to="gyeongjo")
    _fac(world, "조조군", "chengong", "xunyu", "chengyu", "caoren", "caohong", "xiahoudun", "xiahouyuan", "dianwei", "yujin",
         "caoang", to="dongpyeong")
    _fac(world, "원소군", "yanliang", "wenchou", "zhanghe", "jushou", "tianfeng", "xuyou", "chunyuqiong", to="wigun")
    _fac(world, "도겸군", "mizhu", "chendeng", "chengui")
    move(world, "mizhu", "donghae")
    move(world, "caosong", "nangya")
    if sj_alive:  # 손견이 살아 있으면 손씨의 장수들은 원술이 아니라 손견을 따른다
        sunjian_lord(world)
    else:
        _fac(world, "원술군", "sunce", "chengpu", "huanggai", "hantang", to="gugang")
    move(world, "zhangzhao", "gwangneung")
    move(world, "liuzhang", "gwanghan")
    lb = K(world, "lvbu")
    if lb and lb["alive"] and lv_out:
        lb["faction"] = "여포군"
        move(world, "lvbu", "hanae")
        _fac(world, "여포군", "zhangliao", "gaoshun", to="hanae")
    trio = [k for k in ("liubei", "guanyu", "zhangfei", "jianyong", "zhaoyun") if alive(world, k)]
    if alive(world, "liubei", "gongsunzan"):
        _fac(world, "공손찬군", *trio, to="pyeongwon")
        _office(world, "liubei", "guksang", "pyeongwon", title="평원상", appointer="공손찬의 표")
        text += " 북쪽의 공손찬은 원소와 계교에서 맞붙은 뒤로 원수가 되었고, 유비를 평원상으로 삼아 원소를 막게 했다."
    if alive(world, "yuanshao"):
        text += " 원소는 기주를 쥐고 업에 앉았다."
    if alive(world, "caocao"):
        text += " 조조는 연주를 얻어 청주병을 거느린다."
    if alive(world, "yuanshu"):
        text += " 원술은 남양을 쥐고 손견의 옛 군사를 거느린다." if not sj_alive else " 원술은 남양을 쥐었다."
    if sj_alive:
        text += (" 장사태수 손견은 형주의 유표와 원수가 되어, 아들 손책과 정보·황개·한당을 거느리고 형주를 노린다." if fired(world, "coalition")
                 else " 장사태수 손견은 아들 손책과 정보·황개·한당을 거느리고 장사에서 군사를 기른다.")
    if alive(world, "taoqian"):
        text += " 서주의 도겸, 형주의 유표도 저마다 군사를 기른다."
    if dz_alive:
        text += (" 장안의 동탁은 여전히 천자를 끼고 관중을 쥐고 있다." if fired(world, "changan_move")
                 else " 부름을 받고 왔다가 도성에 들지 못한 동탁은 서량의 군사를 거느린 채 하동에 눌러앉아 낙양을 노려본다.")
    if lb and lb["alive"] and lv_out:
        text += " 장안에서 쫓겨난 여포는 원술에게 갔다가 받아들여지지 않아, 하내의 장양에게 몸을 맡겼다."
    _war(world, "조조군", "원술군")
    _war(world, "원술군", "유표군")
    for prov, key, fac in (("연주", "caocao", "조조군"), ("기주", "yuanshao", "원소군"), ("형주", "liubiao", "유표군"), ("서주", "taoqian", "도겸군")):
        if alive(world, key):
            _land(world, prov, fac)
    return (text, "이제 한나라 천하에 임금이 열이라더라.")


def _yuanshu_huainan(world):
    ys = _army(world, "yuanshu")
    cc = _army(world, "caocao")
    if ys:
        _relocate(world, ys, "jinryu")
    fought = _clash(world, cc, ys, "kuangting")
    if fought and ys:
        ys["route"] = [{"date": world.date + 10, "dest": "gugang"}]
    if not fought and ys:
        ys["troops"] = max(3000, int(ys["troops"] * 0.6))
        _relocate(world, ys, "gugang")
    move(world, "yuanshu", "gugang")
    _office(world, "yuanshu", "jumok", "양주(揚州)", appointer="자칭", legal="자칭")
    sec(world, ["jinryu"], -10)
    _land(world, "양주(揚州)", "원술군")
    if fought:
        return ("원술이 남양에서 진류로 나아가 봉구에 진을 쳤다. 조조가 군사를 이끌고 맞받아 나섰다.",
                "원술이 연주로 쳐들어왔다더라.")
    return ("원술이 남양에서 진류로 나아가 흑산의 잔당과 흉노 어부라를 끌어들였으나, 광정에서 조조에게 크게 깨졌다. "
            "원술은 남쪽으로 달아나 구강의 수춘에 들어앉고, 스스로 양주를 다스린다고 했다.",
            "원술이 조조에게 쫓겨 회수 남쪽으로 달아났다더라.")


def _caosong_death(world):
    kill(world, "caosong", "연주로 가던 길에 도겸의 군사에게 살해되었다")
    _war(world, "조조군", "도겸군")
    add_feud(world, "조조군", "도겸군", "taoqian")  # 아버지의 원수: 도겸이 살아 있는 동안 화친은 없다
    _note(world, ["caosong"], "도겸의 부장 장개가 재물을 탐해 조숭을 죽였다는 것은 연의(와 위진세어)의 이야기. 정사는 도겸이 군사를 보냈다고 함", "연의")
    return ("낭야에 피난해 있던 조조의 아버지 조숭이 연주로 가던 길에 살해되었다. 백여 대의 수레에 실은 재물을 노린 "
            "서주 도겸의 군사들 짓이라 한다. 조조는 상복을 입고 이를 갈았다.",
            "조조의 아버지 일가가 몰살되었다더라. 서주는 이제 피바람을 맞게 생겼다.")


def _xuzhou_massacre(world):
    cc, tq = _army(world, "caocao"), _army(world, "taoqian")
    if cc:
        _relocate(world, cc, "paengseong")
    if tq:
        _relocate(world, tq, "paengseong")
    fought = _clash(world, cc, tq, "pengcheng")
    if tq and fought:
        tq["route"] = [{"date": world.date + 10, "dest": "donghae"}]
    if tq and not fought:
        tq["troops"] = max(3000, int(tq["troops"] * 0.45))
        _relocate(world, tq, "donghae")
    sec(world, ["paengseong", "habi", "donghae", "nangya"], -25)
    for r in ("paengseong", "habi"):
        world.regions[r]["prosperity"] = max(5, world.regions[r].get("prosperity", 60) - 25)
    _shock(world, ["paengseong", "habi", "donghae"], 1.8)
    if cc:
        cc["route"] = [{"date": world.date + 120, "dest": "dongpyeong"}]
    move(world, "taoqian", "donghae")
    lead = ("조조가 아버지의 원수를 갚겠다며 서주로 쳐들어갔다. " +
            ("팽성 들판에서 도겸의 군사와 맞닥뜨렸다." if fought else
             "열 남짓한 성이 떨어지고 팽성에서 도겸의 군사가 크게 깨졌다. 죽은 이가 만을 헤아려 사수(泗水)가 시체로 막혀 흐르지 못했다. "
             "조조군이 지나간 마을에는 닭과 개조차 남지 않았다고 한다. 도겸은 담성으로 물러나 문을 닫았다."))
    return (lead, "조조가 서주 사람을 씨도 남기지 않고 죽인다더라. 피난민이 강동으로 몰려간다.")


def _liuyu_death(world):
    kill(world, "liuyu", "공손찬에게 사로잡혀 계성 저잣거리에서 목이 베였다")
    sec(world, ["gwangyang", "takgun", "eoyang", "sanggok"], -15)
    _land(world, "유주", "공손찬군")
    return ("유주목 유우가 십만 군사로 공손찬을 쳤으나, 백성의 집을 태우지 말라는 영 때문에 머뭇거리다 크게 졌다. "
            "공손찬은 유우를 붙잡아 '네가 천자가 될 사람이면 하늘이 비를 내릴 것'이라며 볕에 세워 두었다가 끝내 목을 베었다. "
            "유주 사람들이 모두 울었다.",
            "인자하던 유주목이 공손찬에게 죽었다더라. 오환과 선비가 들썩인다.")


# ------------------------------------------------------------ 194

def _liuyao_yangzhou(world):
    _office(world, "liuyao", "jasa", "양주(揚州)", appointer="조정")
    move(world, "liuyao", "ogun")
    c = K(world, "liuyao")
    if c and c["alive"]:
        c["faction"] = "유요군"
        make_army(world, "liuyao", "유요군", "유요군", "ogun", 15000, recruiting=True, training=45, morale=55)
    tsc = K(world, "taishici")
    extra = ""
    if tsc and tsc["alive"] and not tsc.get("army"):
        tsc["faction"] = "유요군"
        move(world, "taishici", "ogun")
        extra = (" 고향 사람 태사자도 그를 찾아왔다. 앞서 북해의 공융이 황건에 에워싸였을 때, 태사자는 홀로 포위를 뚫고 평원의 유비에게 "
                 "구원을 청한 일로 이름이 나 있었다.")
    _war(world, "원술군", "유요군")
    return ("조정이 유요를 양주자사로 삼았다. 원술이 수춘에 버티고 있어, 유요는 강을 건너 곡아에 자리를 잡았다." + extra,
            "강동에 새 자사가 왔는데 원술과 한판 붙게 생겼다더라.")


def _liubei_xuzhou(world):
    _peace(world, "공손찬군", "유비군")
    _war(world, "조조군", "유비군")
    trio = [k for k in ("liubei", "guanyu", "zhangfei", "jianyong", "sunqian") if alive(world, k)]
    for k in trio:
        c = K(world, k)
        c["faction"] = "유비군"
    a = make_army(world, "liubei", "유비군", "유비군", "paeguk", 5000, recruiting=True, training=55, morale=70)
    from engine import military as M
    for k in ("guanyu", "zhangfei"):
        c = K(world, k)
        if c and c["alive"] and a:
            M.set_rank(world, a["id"], c["id"], "군사마", appointer="유비")
    move(world, "jianyong", "paeguk")
    move(world, "sunqian", "paeguk")
    _office(world, "liubei", "jasa", "예주", appointer="도겸의 표")
    zy = K(world, "zhaoyun")
    extra = ""
    if zy and zy["alive"] and zy.get("faction") == "공손찬군" and not zy.get("army"):
        zy["faction"] = None
        move(world, "zhaoyun", "sangsan")
        extra = " 유비 곁에서 기병을 맡던 조운은 형의 상을 당해 고향으로 돌아갔다. 떠나며 유비의 손을 잡고 '끝내 덕을 저버리지 않겠다' 했다."
        _note(world, ["zhaoyun"], "조운이 형의 상으로 떠난 것은 조운별전의 기록", "정사")
    return ("서주의 도겸이 공손찬에게 구원을 청하자, 평원의 유비가 청주자사 전해와 함께 내려왔다. 도겸은 단양병 사천을 떼어 주고 "
            "유비를 예주자사로 표하여 소패에 머물게 했다. 유비는 이때부터 공손찬의 그늘을 벗어났다." + extra,
            "평원의 유현덕이 서주를 구하러 왔다더라. 인덕이 있다는 그 사람 말이다.")


def _xuzhou_second(world):
    cc, lb, tq = _army(world, "caocao"), _army(world, "liubei"), _army(world, "taoqian")
    if cc:
        _relocate(world, cc, "nangya")
    foe = lb or tq
    if foe:
        _relocate(world, foe, "nangya")
    fought = _clash(world, cc, foe, "tancheng")
    if fought and foe:
        foe["route"] = [{"date": world.date + 10, "dest": "paeguk" if foe is lb else "donghae"}]
    if cc:
        cc["route"] = [{"date": world.date + 20, "dest": "jeeum"}]
    if not fought and lb:
        lb["troops"] = max(1500, int(lb["troops"] * 0.6))
        _relocate(world, lb, "paeguk")
    sec(world, ["nangya", "donghae"], -20)
    return ("조조가 다시 서주로 쳐들어와 낭야와 동해의 성들을 휩쓸었다. 담성 동쪽에서 유비와 도겸의 장수 조표가 막아섰으나 " +
            ("양쪽 군이 맞붙으려 한다." if fought else "조조에게 깨졌다. 도겸은 겁에 질려 고향 단양으로 달아날 생각까지 했다고 한다."),
            "조조가 또 왔다더라. 서주는 끝장이라고.")


def _lvbu_yanzhou(world):
    lbc = K(world, "lvbu")
    lbc["faction"] = "여포군"
    a = _lord_army(world, "lvbu", "여포군", "여포군", "donggun", 20000, training=70, morale=75)
    _relocate(world, a, "donggun")
    from engine import military as M
    for k in ("zhangliao", "gaoshun"):
        c = K(world, k)
        if c and c["alive"] and a and not c.get("army") and c["id"] != world.player_id:
            M.set_rank(world, a["id"], c["id"], "군사마", appointer="여포")
            c["faction"] = "여포군"
            c["location"] = "donggun"
    _fac(world, "여포군", "chengong", "zhangmiao", to="donggun")
    _office(world, "lvbu", "jumok", "연주", appointer="장막·진궁의 추대", legal="임시")
    _land(world, "연주", "여포군")
    _war(world, "조조군", "여포군")
    sec(world, ["donggun", "jinryu", "dongpyeong", "jeeum", "sanyang"], -15)
    cc = _army(world, "caocao")
    if cc:
        _relocate(world, cc, "jeeum")
    held = [n for k, n in (("xunyu", "순욱"), ("chengyu", "정욱"), ("xiahoudun", "하후돈")) if alive(world, k)]
    if held:
        _fac(world, "조조군", "xunyu", "chengyu", "xiahoudun", to="jeeum")
    who = "진류태수 장막과 진궁" if alive(world, "chengong", "zhangmiao") else ("진궁" if alive(world, "chengong") else "진류태수 장막")
    east = fired(world, "xuzhou_massacre")  # 조숭이 살아 서주를 치지 않았으면 '서주에 가 있는 틈'이 아니다
    text = (f"{'조조가 서주에 가 있는 틈에' if east else '조조가 군사를 이끌고 멀리 나가 있는 틈에'}, {who}이 여포를 맞아들여 연주목으로 세웠다. "
            "연주의 군현이 모두 여포에게 붙었다. ")
    if held:
        text += f"오직 견성·범·동아 세 성만이 {'·'.join(held)}의 손에 남았다. "
    text += "조조는 서주에서 군사를 돌려 서둘러 돌아오고 있다." if east else "조조는 소식을 듣고 군사를 돌려 서둘러 돌아오고 있다."
    return (text, "조조가 집을 비운 사이 여포가 연주를 통째로 삼켰다더라.")


def _puyang(world):
    cc, lb = _army(world, "caocao"), _army(world, "lvbu")
    if cc:
        _relocate(world, cc, "donggun")
    fought = _clash(world, cc, lb, "puyang")
    if cc and not fought:
        cc["morale"] = max(30, cc["morale"] - 15)
        cc["troops"] = int(cc["troops"] * 0.85)
    dw = alive(world, "dianwei")
    if dw:
        _fac(world, "조조군", "dianwei", to="donggun")
    text = ("조조가 복양에서 여포와 맞섰다. 성안의 큰 집안 전씨가 문을 열어 주겠다는 말에 조조가 밤에 동문으로 들어갔으나, "
            "여포가 문에 불을 지르고 사방에서 들이쳤다. 조조는 말에서 떨어져 왼손바닥에 불에 덴 상처를 입고 겨우 빠져나왔다.")
    if dw:
        text += (" 서쪽 진영 싸움에서는 진류 사람 전위가 창 열 자루를 끼고 '적이 다섯 걸음 앞에 오면 알려라' 하고는, "
                 "던지는 창마다 적이 쓰러져 여포의 군사가 물러났다. 조조는 그를 도위로 삼아 늘 곁을 지키게 했다.")
    text += " 두 군은 백 일 넘게 맞섰다."
    return (text, "조조가 불에 타 죽었다더라. 아니, 손에 화상만 입고 살아났다더라.")


def _locust(world):
    regs = ["donggun", "jinryu", "dongpyeong", "jeeum", "sanyang", "imseong", "jebuk", "taesan"]
    _shock(world, regs, 3.0)
    for r in regs:
        if r in world.regions:
            world.regions[r]["prosperity"] = max(5, world.regions[r].get("prosperity", 60) - 15)
    lb, cc = _army(world, "lvbu"), _army(world, "caocao")
    if lb:
        _relocate(world, lb, "sanyang")
    if cc:
        _relocate(world, cc, "jeeum")
    return ("메뚜기 떼가 하늘을 덮어 연주의 곡식을 모두 갉아 먹었다. 곡식 한 섬 값이 오십만 전까지 치솟아 사람이 사람을 먹는 지경이 되었다. "
            "조조와 여포는 더 싸울 수 없어 저마다 군사를 거두었다. 조조는 견성으로, 여포는 산양으로 물러났다.",
            "연주에 메뚜기가 내려 풀뿌리 하나 안 남았다더라.")


def _liuyan_death(world):
    kill(world, "liuyan", "등창이 터져 세상을 떠났다")
    _office(world, "liuzhang", "jumok", "익주", appointer="익주 관리들의 추대(조정이 뒤에 인정)")
    move(world, "liuzhang", "chokgun")
    return ("익주목 유언이 등창이 터져 죽었다. 익주의 관리들이 그 아들 유장을 받들어 뒤를 잇게 했다. 사람이 온순하다는 평이다.",
            "익주의 늙은 목이 죽고 순한 아들이 섰다더라.")


def _taoqian_death(world):
    kill(world, "taoqian", "병이 깊어 세상을 떠났다")
    lb = _army(world, "liubei")
    tq = _army_named(world, "도겸의 서주군")
    if tq and lb:
        lb["troops"] += tq["troops"]
        tq["alive"] = False
        for c in world.characters.values():
            if c.get("army") == tq["id"]:
                c["army"] = lb["id"]
                c["faction"] = "유비군"
    elif tq:
        _set_faction(world, tq, "유비군", "유비군")
    if lb:
        lb["recruiting"] = True
        _relocate(world, lb, "habi")
    _office(world, "liubei", "jumok", "서주", appointer="미축·진등의 추대", legal="임시")
    _land(world, "서주", "유비군")
    _fac(world, "유비군", "mizhu", "chendeng", "chengui")
    move(world, "mizhu", "habi")
    move(world, "chendeng", "habi")
    _peace(world, "조조군", "도겸군")
    _note(world, ["liubei", "taoqian"], "도겸이 세 번 서주를 넘기려 했다는 '삼양서주'는 연의의 이야기", "연의")
    return ("서주의 도겸이 병으로 죽으며 별가 미축에게 '유비가 아니면 이 주를 편안히 할 수 없다'고 했다. 연의에서는 그가 살아서 세 번이나 "
            "서주를 넘기려 했으나 유비가 그때마다 사양했다고 한다. 하비의 진등이 서주 사람들을 이끌고 맞으러 왔고, 북해의 공융도 "
            "'원공로가 어찌 나라를 걱정하는 사람이겠소. 무덤 속의 마른 뼈요' 하며 권했다. 유비는 마침내 서주를 맡았다.",
            "유현덕이 서주를 거저 얻었다더라. 아니, 세 번이나 사양했다더라.")


def _taoqian_death_alt(world):
    kill(world, "taoqian", "병이 깊어 세상을 떠났다")
    sec(world, ["donghae", "habi", "paengseong", "gwangneung", "nangya"], -15)
    return ("서주의 도겸이 병으로 죽었다. 뒤를 이을 사람이 없어, 서주의 호족들은 저마다 성문을 닫고 버틸 뿐이다.",
            "서주에 주인이 없다더라. 누가 먼저 삼키느냐다.")


# ------------------------------------------------------------ 195

def _lijue_feud(world):
    sec(world, ["gyeongjo", "jwapung", "upung"], -20)
    world.regions["gyeongjo"]["prosperity"] = max(5, world.regions["gyeongjo"].get("prosperity", 50) - 25)
    _shock(world, ["gyeongjo"], 2.5)
    return ("이각이 함께 권세를 나누던 번조를 술자리에서 죽이자, 곽사도 의심을 품었다. 이각은 천자를 제 진영으로 끌고 가 궁궐에 불을 지르고, "
            "곽사는 공경들을 붙잡아 두었다. 두 사람이 장안 성안에서 몇 달을 서로 치니 죽은 자가 만을 헤아렸다. "
            "곡식 한 섬이 오십만 전이라 장안 사람들은 서로 잡아먹었다.",
            "장안에서는 이제 늑대끼리 물어뜯는다더라. 천자도 볼모라고.")


def _juye(world):
    cc, lb = _army(world, "caocao"), _army(world, "lvbu")
    if cc:
        _relocate(world, cc, "sanyang")
    fought = _clash(world, cc, lb, "juye")
    if lb and not fought:
        lb["troops"] = max(3000, int(lb["troops"] * 0.45))
        _relocate(world, lb, "paeguk")
        lb["recruiting"] = False
    elif lb:
        lb["route"] = [{"date": world.date + 20, "dest": "paeguk"}]
    kill(world, "zhangmiao", "원술에게 구원을 청하러 가던 길에 제 군사들에게 죽었다")
    _office(world, "caocao", "jumok", "연주", appointer="조정")
    _land(world, "연주", "조조군")
    if cc:
        cc["route"] = [{"date": world.date + 30 if fought else world.date, "dest": "jeeum"}]
    _peace(world, "여포군", "유비군")
    move(world, "lvbu", "paeguk")
    _fac(world, "여포군", "chengong", to="paeguk")
    sec(world, ["donggun", "jinryu", "dongpyeong", "jeeum", "sanyang"], 10)
    whither = ("여포와 진궁은 동쪽으로 달아나 서주의 유비에게 몸을 맡겼고, 유비는 그를 소패에 머물게 했다."
               if fired(world, "taoqian_death") and alive(world, "liubei") else
               "여포와 진궁은 동쪽으로 달아나 서주 땅 소패에 자리를 잡았다.")
    return ("조조가 보리가 익은 틈을 타 정도와 거야에서 여포를 들이쳤다. 둑 뒤에 군사를 숨겨 두고 여포를 꾀어 크게 깨뜨렸다. " + whither +
            " 연주는 다시 조조의 것이 되었다. 장막은 원술에게 구원을 청하러 가다가 제 군사들 손에 죽었다.",
            "여포가 쫓겨 유비에게 빌붙었다더라. 은혜를 원수로 갚는 자를 들였으니 두고 볼 일이다.")


def _sunce_jiangdong(world):
    sc = K(world, "sunce")
    sc["faction"] = "손책군"
    a = make_army(world, "sunce", "손책군", "손책군", "danyang", 6000, recruiting=True, training=70, morale=85)
    from engine import military as M
    for k in ("chengpu", "huanggai", "hantang", "zhoutai"):
        c = K(world, k)
        if c and c["alive"] and a and not c.get("army") and c["id"] != world.player_id:
            M.set_rank(world, a["id"], c["id"], "군사마" if k != "zhoutai" else "군후", appointer="손책")
            c["faction"] = "손책군"
            c["location"] = "danyang"
    _fac(world, "손책군", "zhouyu", "zhangzhao", to="danyang")
    _office(world, "sunce", "janggun", "천하", title="절충교위 행진구장군", appointer="원술의 표", legal="임시")
    ly = _army(world, "liuyao")
    fought = _clash(world, a, ly, "sinjeong")
    tsc = K(world, "taishici")
    duel = ""
    if tsc and tsc["alive"] and tsc.get("faction") == "유요군":
        duel = (" 신정에서 정탐을 나온 태사자가 기병 열셋을 거느린 손책과 맞닥뜨려, 둘이 말 위에서 어우러졌다. 손책은 태사자의 말을 찌르고 "
                "목덜미에 꽂힌 수극을 빼앗았고, 태사자는 손책의 투구를 빼앗았다. 양쪽 군사가 몰려와서야 둘은 갈라졌다.")
        world.flags.setdefault("fame", {}).setdefault("danyang", 0)
    text = ("손견의 맏아들 손책이 원술에게서 아버지의 옛 군사 천여 명을 돌려받아 강을 건넜다. 연의에서는 아버지가 남긴 옥새를 원술에게 맡기고 "
            "군사를 빌렸다고 한다. 어릴 적 벗 주유가 단양에서 군사를 이끌고 마중 나왔다.")
    if fought:
        text += " 곡아의 유요가 군사를 내어 막아섰다." + duel
        if ly:
            ly["route"] = [{"date": world.date + 15, "dest": "yejang"}]
    else:
        if ly:
            ly["troops"] = max(500, int(ly["troops"] * 0.3))
            _collapse(world, ly)
        move(world, "liuyao", "yejang")
        text += duel + " 손책은 우저와 말릉을 깨뜨리고 곡아로 쳐들어갔다. 유요는 예장으로 달아났다. 손책의 군사는 백성의 닭 한 마리 건드리지 않아, 강동 사람들이 다투어 술과 고기를 들고 나왔다."
        if a:
            a["troops"] += 6000
            _relocate(world, a, "ogun")
    _note(world, ["sunce", "taishici"], "손책과 태사자가 신정에서 맞붙은 일은 정사(태사자전)에 있다. 옥새를 맡긴 이야기는 연의", "정사+연의")
    sec(world, ["ogun", "danyang"], 10)
    return (text, "강동에 어린 패왕이 났다더라. 손랑(孫郞)이 온다는 말만 들어도 관리들이 달아난다고.")


def _emperor_flee(world):
    move(world, "liuxie", "hedong")
    a = make_army(world, "dongcheng", "천자의 호위군", "천자 호위군", "hedong", 5000, training=40, morale=50)
    _fac(world, "천자 호위군", "dongcheng", "yangfeng", to="hedong")
    yf = K(world, "yangfeng")
    if yf and yf["alive"] and a:
        yf["army"] = a["id"]
    sec(world, ["hongnong", "hedong"], -15)
    return ("천자가 마침내 장안을 빠져나왔다. 양봉과 동승이 호위하며 동쪽으로 갔으나, 이각과 곽사가 뉘우치고 뒤쫓아 와 홍농 조양에서 크게 이겼다. "
            "공경과 궁인이 수없이 죽고 어물과 문서가 길에 흩어졌다. 천자는 밤에 황하를 건너 하동의 안읍에 닿았는데, "
            "가시나무 울타리 안에서 신하들과 조회를 열었고 병사들이 울타리 위에 올라 구경하며 웃었다고 한다.",
            "천자께서 거지꼴로 황하를 건너셨다더라.")


# ------------------------------------------------------------ 196

def _sunce_kuaiji(world):
    a = _army(world, "sunce")
    if a:
        _relocate(world, a, "hoegye")
    _office(world, "sunce", "taesu", "hoegye", appointer="자령(스스로 맡음)", legal="임시")
    _land(world, "양주(揚州)", "손책군")
    sec(world, ["hoegye", "ogun"], 10)
    tsc = K(world, "taishici")
    text = "손책이 회계태수 왕랑을 깨뜨리고 오군의 엄백호를 쳐서 강동을 평정했다. 손책은 스스로 회계태수를 맡았다."
    if tsc and tsc["alive"] and tsc.get("faction") == "유요군":
        tsc["faction"] = "손책군"
        tsc["army"] = None
        move(world, "taishici", "hoegye")
        if a:
            from engine import military as M
            M.set_rank(world, a["id"], tsc["id"], "군사마", appointer="손책")
        text += (" 유요가 달아난 뒤에도 경현에서 버티던 태사자는 사로잡혔으나, 손책이 손수 밧줄을 풀어 주고 '신정의 일을 기억하는가' 하며 웃었다. "
                 "태사자가 흩어진 유요의 군사를 모아 오겠다며 떠나자 모두 돌아오지 않을 것이라 했지만, 그는 약속한 날 정오에 무리를 이끌고 돌아왔다.")
    return (text, "강동 여섯 군이 모두 손랑의 것이 되었다더라.")


def _lvbu_xiapi(world):
    lb, lbb = _army(world, "liubei"), _army(world, "lvbu")
    if lbb:
        _relocate(world, lbb, "habi")
        lbb["recruiting"] = True
    if lb:
        lb["troops"] = max(1000, int(lb["troops"] * 0.35))
        _relocate(world, lb, "paeguk")
    move(world, "lvbu", "habi")
    move(world, "liubei", "paeguk")
    for k in ("guanyu", "zhangfei", "jianyong", "sunqian", "mizhu"):
        c = K(world, k)
        if c and c["alive"] and not c.get("army"):
            move(world, k, "paeguk")
    lbc = K(world, "liubei")
    if lbc and lbc.get("office") and lbc["office"]["pos"] == "jumok":
        OF.dismiss(world, lbc["id"], "여포에게 서주를 빼앗김", quiet=True)
    _office(world, "lvbu", "jumok", "서주", appointer="자칭", legal="자칭")
    _land(world, "서주", "여포군")
    _fac(world, "여포군", "chengong", to="habi")
    _war(world, "원술군", "유비군")
    _note(world, ["zhangfei"], "장비가 술에 취해 조표를 매질했다는 것은 연의. 정사(영웅기)는 장비가 조표를 죽였다고 함", "연의")
    return ("원술이 서주를 노리고 쳐들어오자, 유비는 하비를 장비에게 맡기고 우이·회음에서 한 달 넘게 원술과 맞섰다. 그 사이 하비에서 장비가 "
            "하비상 조표와 다투어 조표를 죽이니 성안이 어지러워졌고, 이 틈에 여포가 밤에 성을 빼앗아 유비의 처자를 사로잡았다. "
            "연의에서는 장비가 술에 취해 조표를 매질하자 조표가 사위 여포를 끌어들였다고 한다. "
            "돌아갈 곳을 잃은 유비는 여포에게 몸을 굽혀, 이번에는 자신이 소패에 머물게 되었다.",
            "여포가 은혜를 원수로 갚았다더라. 유현덕을 하루아침에 집 없는 사람으로 만들었다고.")


def _lvbu_xuzhou_alt(world):
    lbb = _army(world, "lvbu")
    if lbb:
        _relocate(world, lbb, "habi")
        lbb["recruiting"] = True
        lbb["troops"] += 8000
    move(world, "lvbu", "habi")
    _office(world, "lvbu", "jumok", "서주", appointer="자칭", legal="자칭")
    _land(world, "서주", "여포군")
    _fac(world, "여포군", "chengong", to="habi")
    return ("주인 없이 흔들리던 서주를 여포가 차지했다. 하비에 들어앉아 스스로 서주목이라 칭하니, 서주의 호족들도 그 창끝 앞에 고개를 숙였다.",
            "여포가 서주를 거저 주웠다더라.")


def _emperor_luoyang(world):
    move(world, "liuxie", "hanam")
    a = _army_named(world, "천자의 호위군")
    if a:
        _relocate(world, a, "hanam")
    move(world, "dongcheng", "hanam")
    return ("천자가 마침내 낙양으로 돌아왔다. 궁궐은 모두 타 버려 백관이 가시덤불을 헤치고 무너진 담벼락에 기대어 섰다. "
            "상서랑 아래 관리들은 손수 나가 나물을 캐다가 굶어 죽거나 병사들에게 맞아 죽었다.",
            "낙양에 돌아온 천자가 죽 한 그릇 못 드신다더라.")


def _fengtianzi(world):
    move(world, "liuxie", "yeongcheon")
    world.flags["capital"] = "yeongcheon"
    _land(world, "예주", "조조군")
    cc = _army(world, "caocao")
    if cc:
        _relocate(world, cc, "yeongcheon")
    hw = _army_named(world, "천자의 호위군")
    if hw:
        _collapse(world, hw)
    yf = K(world, "yangfeng")
    if yf and yf["alive"]:
        yf["faction"] = "원술군"
        move(world, "yangfeng", "gugang")
    _office(world, "caocao", "sagong", "천하", title="사공 행거기장군", appointer="천자")
    _office(world, "yuanshao", "daejanggun", "천하", appointer="천자(조조가 양보)")
    _office(world, "dongcheng", "janggun", "천하", title="거기장군", appointer="천자")
    dc = K(world, "dongcheng")
    if dc and dc["alive"]:
        dc["faction"] = None
        move(world, "dongcheng", "yeongcheon")
    _fac(world, "조조군", "xunyu", "guojia", "xunyou", "xuchu", "chengyu", to="yeongcheon")
    xy = " 순욱이 '천자를 받들어 천하를 따르게 하는 것이 대의'라 권했다." if alive(world, "xunyu") else ""
    return ("조조가 낙양에 들어가 천자를 뵙고, 폐허가 된 낙양 대신 영천의 허현으로 천자를 모셔 갔다. 이제 허를 허도라 부른다." + xy +
            " 조조는 대장군이 되었으나 원소가 '조조가 내 위에 서다니' 하며 성을 내자 대장군 자리를 원소에게 넘기고 스스로 사공이 되었다. "
            "허도 둘레에는 떠도는 백성을 모아 관에서 소와 땅을 내주는 둔전을 열었다.",
            "조조가 천자를 끼고 앉았다더라. 이제 조조의 말이 곧 조서다.")


def _fengtianzi_alt(world):
    move(world, "liuxie", "wigun")
    world.flags["capital"] = "wigun"
    hw = _army_named(world, "천자의 호위군")
    if hw:
        _collapse(world, hw)
    _office(world, "yuanshao", "daejanggun", "천하", appointer="천자")
    js = " 저수가 '천자를 끼고 제후를 호령하라' 거듭 권하자, 원소는 끝내 그 말을 따랐다." if alive(world, "jushou") else ""
    return ("낙양 폐허에 머물던 천자를 원소가 맞이해 업으로 모셔 갔다." + js + " 원소는 대장군이 되어 하북에서 천하를 호령한다.",
            "천자가 업으로 가셨다더라. 이제 천하는 원씨의 것이라고.")


def _yuanmen(world):
    _note(world, ["lvbu", "liubei"], "원문사극은 정사(여포전)에 있다", "정사")
    return ("원술이 장수 기령에게 보기 삼만을 주어 소패의 유비를 치게 했다. 유비가 여포에게 구원을 청하자 여포는 보병 천, 기병 이백을 이끌고 와서 "
            "기령과 유비를 함께 술자리에 불렀다. 여포는 군영 문에 화극을 세우게 하고 '내가 화살 하나로 저 극의 작은 가지를 맞히면 "
            "그대들은 군사를 물리고, 못 맞히면 마음대로 싸우라' 했다. 활시위가 울리자 화살은 극의 가지에 정통으로 꽂혔다. "
            "장수들이 모두 놀라 '장군은 하늘의 위엄을 지녔소' 했고, 기령은 이튿날 군사를 거두었다.",
            "여포가 백오십 걸음 밖에서 창끝을 맞혀 싸움을 말렸다더라.")


def _liubei_to_cao(world):
    _peace(world, "조조군", "유비군")
    _war(world, "여포군", "유비군")
    lb = _army(world, "liubei")
    if lb:
        lb["troops"] = max(1000, lb["troops"]) + 2000
        lb["recruiting"] = True
    _office(world, "liubei", "jumok", "예주", appointer="조조의 표")
    gj = " 정욱이 '유비는 영웅의 뜻을 품었으니 일찍 없애야 한다' 했으나, 곽가는 '영웅 하나를 죽여 천하 선비들의 마음을 잃을 수는 없다'고 말렸다." \
        if alive(world, "chengyu", "guojia") else ""
    return ("유비가 소패에서 다시 군사 만여 명을 모으자 여포가 이를 꺼려 쳐들어왔다. 유비는 패해 허도의 조조에게 몸을 맡겼다. "
            "조조는 그를 예주목으로 삼고 군사와 곡식을 내주어 소패로 돌려보내, 여포를 막게 했다." + gj,
            "조조가 유비를 극진히 대접한다더라. 범을 키우는 것인지 모르겠다.")


def _zhangji_death(world):
    kill(world, "zhangji", "형주 양성을 치다가 날아온 화살에 맞아 죽었다")
    zx = K(world, "zhangxiu")
    zx["faction"] = "장수군"
    a = make_army(world, "zhangxiu", "장수군", "장수군", "namyang", 15000, recruiting=True, training=65, morale=65)
    jx = K(world, "jiaxu")
    extra = ""
    if jx and jx["alive"] and not jx.get("army"):
        jx["faction"] = "장수군"
        move(world, "jiaxu", "namyang")
        extra = " 장안을 떠나 떠돌던 가후가 장수를 찾아와 모사가 되었다."
    _peace(world, "장수군", "유표군")
    return ("굶주린 군사를 이끌고 형주로 내려온 장제가 양성을 치다 화살에 맞아 죽었다. 조카 장수가 그 무리를 이어받아 완성에 머물고, "
            "형주의 유표와 손을 잡았다. 유표는 '장제가 궁해서 온 것인데 주인으로서 예를 다하지 못했다'며 조문만 받고 축하는 받지 않았다." + extra,
            "서량 놈들이 형주 문턱에 눌러앉았다더라.")


# ------------------------------------------------------------ 197

def _wancheng(world):
    cc, zx = _army(world, "caocao"), _army(world, "zhangxiu")
    if cc:
        _relocate(world, cc, "namyang")
    _war(world, "조조군", "장수군")
    _fac(world, "조조군", "caoang", "dianwei")
    fought = _clash(world, cc, zx, "wancheng")
    dw, ca = alive(world, "dianwei"), alive(world, "caoang")
    if dw:
        kill(world, "dianwei", "완성의 밤, 홀로 군영 문을 막다가 온몸에 창을 맞고 선 채로 죽었다")
    if ca:
        kill(world, "caoang", "완성에서 아버지에게 말을 내주고 달아나다 죽었다")
    if cc:
        cc["troops"] = int(cc["troops"] * 0.7)
        cc["morale"] = max(25, cc["morale"] - 20)
        cc["route"] = [{"date": world.date + (20 if fought else 0), "dest": "yeongcheon"}]
    text = ("조조가 완성에 이르자 장수가 무리를 들어 항복했다. 그런데 조조가 장제의 미망인을 거두어 곁에 두자 장수는 이를 큰 치욕으로 여겼고, "
            "조조가 장수의 날랜 장수 호거아에게 금을 내리자 의심이 깊어졌다. 장수는 가후의 꾀를 따라 밤에 조조의 군영을 들이쳤다.")
    if dw:
        text += (" 전위가 군영 문을 막아섰다. 극을 휘둘러 열 남짓한 창을 한꺼번에 부러뜨리고, 창이 꺾이자 적병 둘을 겨드랑이에 끼고 휘둘렀다. "
                 "온몸에 수십 군데 상처를 입고도 눈을 부릅뜬 채 꾸짖다가 죽었는데, 적들은 한참 동안 감히 다가서지 못했다. "
                 "연의에서는 호거아가 미리 전위의 쌍극을 훔쳐 갔다고 한다.")
    if ca:
        text += " 오른팔에 화살을 맞고 말까지 잃은 조조에게 맏아들 조앙이 제 말을 내주었고, 조앙과 조카 조안민은 그 자리에서 죽었다."
    if dw:
        text += " 조조는 뒤에 '아들을 잃은 것보다 전위를 잃은 것이 더 아프다'며 소리 내어 울었다."
    if not (dw or ca):
        text += " 조조는 오른팔에 화살을 맞고 간신히 빠져나왔다."
    if alive(world, "yujin"):
        text += " 어지러운 퇴각 속에서도 우금만은 대오를 흐트리지 않고 약탈하던 청주병을 벌해 조조의 칭찬을 받았다."
    return (text, "조조가 계집 하나 때문에 맏아들과 장사를 잃었다더라.")


def _yuanshu_emperor(world):
    ys = K(world, "yuanshu")
    ys["title"] = "중가(仲家)의 황제(자칭)"
    move(world, "yuanshu", "gugang")
    ya = _army(world, "yuanshu")
    if ya and ya["location"] != "gugang":
        _relocate(world, ya, "gugang")
    world.flags["yuanshu_emperor"] = True
    _war(world, "원술군", "여포군")
    sc_east = alive(world, "sunce") and fired(world, "sunce_jiangdong")  # 손책이 강동에 건너가 있을 때만
    if sc_east:
        _war(world, "손책군", "원술군")
        sca = _army(world, "sunce")
        if sca:
            sca["recruiting"] = True
    elif alive(world, "sunjian"):
        _war(world, "손견군", "원술군")
    sec(world, ["gugang", "yeogang"], -10)
    text = ("원술이 수춘에서 스스로 천자라 칭하고 나라 이름을 중(仲)이라 했다. 구강태수를 회남윤으로 고치고 공경을 두었다. "
            "참위서에 '한을 대신할 자는 당도고(當塗高)'라 했는데, 제 자(공로)의 뜻이 이에 맞는다며 오래전부터 꿈꾸어 온 일이었다.")
    if sc_east:
        text += " 강동의 손책은 글을 보내 그를 꾸짖고 인연을 끊었다."
    elif alive(world, "sunjian"):
        text += " 손견은 '한의 신하로서 역적과 한편이 될 수 없다' 하며 원술과 인연을 끊었다."
    return (text, "원술이 황제가 되었다더라. 회남에서는 백성이 굶어 죽는데 궁궐에서는 비단옷이 남아돈다고.")


def _yuanshu_lvbu(world):
    ys, lb = _army(world, "yuanshu"), _army(world, "lvbu")
    if ys:
        _relocate(world, ys, "habi")
    fought = _clash(world, lb, ys, "xiapi197")
    if ys and not fought:
        ys["troops"] = max(3000, int(ys["troops"] * 0.5))
        _relocate(world, ys, "gugang")
    elif ys:
        ys["route"] = [{"date": world.date + 20, "dest": "gugang"}]
    cg = " 진규가 '원술과 혼인으로 엮이면 천하의 역적이 된다'며 말리자 여포는 원술과의 혼사를 깨고 원술의 사자를 " + ("허도로" if fired(world, "fengtianzi") else "조정으로") + " 보내 목을 베게 했다." \
        if alive(world, "chengui") else ""
    return ("원술이 장수 장훈 등에게 일곱 갈래 수만의 군사를 주어 하비의 여포를 치게 했다." + cg +
            " 여포는 진규의 꾀대로 원술 밑의 한섬과 양봉을 꾀어 돌아서게 하고, 원술의 군사를 크게 깨뜨렸다.",
            "원술의 군사가 여포 하나에게 쓸려 나갔다더라.")


def _chen_campaign(world):
    ys = _army(world, "yuanshu")
    if ys:
        ys["troops"] = max(2000, int(ys["troops"] * 0.6))
        ys["morale"] = max(20, ys["morale"] - 20)
    sec(world, ["gugang", "jinguk"], -15)
    _shock(world, ["gugang", "yeogang"], 2.0)
    return ("원술이 진국을 노리자 조조가 몸소 동쪽으로 나섰다. 원술은 조조가 온다는 말에 군사를 버리고 회수를 건너 달아났고, 남은 장수 교유 등 넷이 "
            "목이 베였다. 이 해 회남에는 큰 가뭄이 들어 강회 사이에 사람이 사람을 먹었다.",
            "원술의 나라는 이제 굶주린 백성뿐이라더라.")


def _guosi_death(world):
    kill(world, "guosi", "미현에서 부하 오습에게 죽었다")
    return ("천자를 놓친 뒤 서쪽으로 물러나 있던 곽사가 미현에서 부하 장수 오습에게 죽었다.",
            "장안을 피로 물들인 곽사가 제 부하 손에 죽었다더라.")


# ------------------------------------------------------------ 198

def _lijue_end(world):
    kill(world, "lijue", "조정이 보낸 단외 등에게 죽고 삼족이 멸해졌다")
    _collapse(world, _army(world, "lijue") or _army_named(world, "이각·곽사의 군"))
    sec(world, ["gyeongjo", "jwapung", "upung"], 15)
    return ("조정이 알자복야 배무를 보내 관중의 장수들을 거느리게 하니, 단외 등이 이각을 쳐서 죽이고 그 삼족을 멸했다. "
            "이각의 머리가 허도에 이르자 천자는 그것을 높이 매달게 했다.",
            "이각의 목이 허도 저잣거리에 걸렸다더라.")


def _xiapi_siege(world):
    cc, lb, lbb = _army(world, "caocao"), _army(world, "liubei"), _army(world, "lvbu")
    if cc:
        _relocate(world, cc, "habi")
        cc["troops"] += 10000
    if lb:
        _relocate(world, lb, "habi")
    if lbb:
        _relocate(world, lbb, "habi")
        lbb["recruiting"] = False
    _peace(world, "조조군", "유비군")
    xd = K(world, "xiahoudun")
    eye = ""
    if xd and xd["alive"]:
        app = xd.get("appearance") or {}
        marks = app.setdefault("marks", [])
        if "화살에 잃은 왼눈" not in marks:
            marks.append("화살에 잃은 왼눈")
            app.setdefault("locked", []).append("marks")
        eye = " 구원하러 간 하후돈은 날아온 화살에 왼눈을 잃었다. 연의에서는 그가 '부모의 정혈을 버릴 수 없다'며 눈알을 삼켰다고 한다."
    cd = K(world, "chendeng")
    if cd and cd["alive"]:
        cd["faction"] = "조조군"
        _office(world, "chendeng", "taesu", "gwangneung", appointer="조정")
    pa = _player_army(world)
    if cc and lbb and pa and pa["id"] in (cc["id"], lbb["id"]):
        from engine import siege
        world.flags["xiapi_siege_id"] = siege.start(world, cc["id"], "habi", defender_aid=lbb["id"], walls=85, food=110,
                                                    garrison=lbb["troops"], holder="여포군")["id"]
    elif lbb:
        lbb["troops"] = int(lbb["troops"] * 0.6)
    head = ("여포가 고순과 장료를 보내 소패의 유비를 치니, 유비는 또 처자를 빼앗기고 달아났다." + eye) if lb else ""
    return (head + " 마침내 조조가 몸소 동쪽으로 나서 팽성을 무찌르고, 광릉태수 진등을 앞세워 하비성을 겹겹이 에워쌌다. "
            "여포는 성문을 닫고 버티고, 진궁은 성 밖으로 나가 앞뒤에서 치자 했으나 여포의 아내가 말려 듣지 않았다고 한다. "
            "석 달 포위에 조조군도 지쳐 갈 즈음, 순유와 곽가가 기수와 사수의 둑을 터 성에 물을 대자고 했다.",
            "하비성이 물에 잠겼다더라. 여포의 운도 다했다고.")


def _baimenlou_ok(world):
    from engine import siege
    sid = world.flags.get("xiapi_siege_id")
    if sid:
        sg = next((s for s in world.sieges if s["id"] == sid), None)
        if sg and not sg["over"]:
            return False  # 플레이어가 있는 공성이 아직 이어진다
        if sg and sg.get("result") != "함락":
            return False  # 성을 지켜 냈다
    return not siege.active(world, "habi") or not sid


def _baimenlou(world):
    lbb = _army(world, "lvbu")
    kill(world, "lvbu", "하비 백문루에서 사로잡혀 목이 졸려 죽었다")
    cg = alive(world, "chengong")
    gs = alive(world, "gaoshun")
    if cg:
        kill(world, "chengong", "하비에서 사로잡혀 스스로 형장으로 걸어가 목이 베였다")
    if gs:
        kill(world, "gaoshun", "하비에서 사로잡혀 아무 말 없이 목이 베였다")
    _collapse(world, lbb)
    zl = K(world, "zhangliao")
    zltext = ""
    if zl and zl["alive"]:
        zl["faction"] = "조조군"
        zl["army"] = None
        cc = _army(world, "caocao")
        if cc:
            from engine import military as M
            M.set_rank(world, cc["id"], zl["id"], "군사마", appointer="조조")
        _office(world, "zhangliao", "junglangjang", "조조군", appointer="조조", title="중랑장")
        zltext = " 장료는 무리를 이끌고 항복해 중랑장이 되었다. 연의에서는 그가 조조를 꾸짖다 관우의 간청으로 목숨을 건졌다고 한다."
        _note(world, ["zhangliao"], "장료가 조조를 꾸짖고 관우가 구했다는 것은 연의", "연의")
    lb = _army(world, "liubei")
    if lb:
        from engine import military as M
        M.disband(world, lb, "유비가 조조를 따라 허도로 감")
    for k in ("liubei", "guanyu", "zhangfei", "jianyong", "sunqian", "mizhu"):
        move(world, k, "yeongcheon")
        c = K(world, k)
        if c and c["alive"] and c["id"] != world.player_id:
            c["faction"] = "조조군"
    _office(world, "liubei", "janggun", "천하", title="좌장군", appointer="천자(조조의 표)")
    _land(world, "서주", "조조군")
    cc = _army(world, "caocao")
    if cc:
        cc["route"] = [{"date": world.date + 15, "dest": "yeongcheon"}]
    sec(world, ["habi", "paeguk", "donghae", "paengseong"], 10)
    text = "하비성이 물에 잠긴 채 한 달을 버티자 여포의 장수 후성·송헌·위속이 진궁을 묶어 바치고 항복했다. "
    text += ("여포는 백문루에 올라 버티다가 에워싸이자 내려와 항복했다. 묶인 채 '밧줄이 너무 조인다' 하자 조조는 '범을 묶는데 느슨할 수 있나' 했다. "
             "여포가 '공이 보병을 거느리고 내가 기병을 거느리면 천하를 평정하기는 어렵지 않다'며 살려 달라 하자 조조가 망설였는데, ")
    if alive(world, "liubei"):
        text += ("곁에 있던 유비가 '공은 정건양과 동태사의 일을 보지 못하셨습니까' 했다. "
                 "여포는 유비를 노려보며 '이 귀 큰 놈이 가장 믿지 못할 놈이다' 외쳤다. ")
    else:
        text += "곁의 막료들이 '정건양과 동태사의 일을 잊으셨습니까' 하자 조조는 고개를 끄덕였다. "
    text += "여포는 목이 졸려 죽었다."
    if cg:
        text += (" 진궁은 조조가 '노모와 처자는 어찌하겠소' 묻자 '효로 천하를 다스리는 자는 남의 어버이를 해치지 않는다 들었소' 하고는 "
                 "돌아보지 않고 형장으로 걸어 나갔다. 조조는 울며 그를 보냈고, 그 노모를 죽을 때까지 봉양했다.")
    if gs:
        text += " 고순은 끝까지 한마디도 하지 않고 죽었다."
    text += zltext + (" 유비는 조조를 따라 허도로 가서 좌장군이 되었다." if alive(world, "liubei") else "")
    return (text, "천하무적 여포가 끝내 밧줄에 묶여 죽었다더라.")


# ------------------------------------------------------------ 199

def _yijing_siege(world):
    ys, gs = _army(world, "yuanshao"), _army(world, "gongsunzan")
    if gs:
        _relocate(world, gs, "hagan")
        gs["recruiting"] = False
    if ys:
        _relocate(world, ys, "hagan")
        ys["troops"] = max(ys["troops"], 60000)
    move(world, "gongsunzan", "hagan")
    _fac(world, "원소군", "yanliang", "wenchou", "zhanghe", to="hagan")
    fought = _clash(world, ys, gs, "yijing")
    return ("포구에서 크게 진 뒤 공손찬은 역현에 높은 둑과 망루 천여 개를 쌓고 '역경'이라 불렀다. 쌓아 둔 곡식이 삼백만 섬이었다. "
            "원소가 대군을 이끌고 역경을 겹겹이 에워쌌다." + (" 싸움이 벌어지려 한다." if fought else " 원소의 군사들은 망루 아래로 땅굴을 파 들어가기 시작했다."),
            "원소가 역경을 친다더라. 백마장군도 이제 끝이라고.")


def _yijing(world):
    kill(world, "gongsunzan", "역경이 무너지자 처자를 먼저 죽이고 스스로 불을 질러 죽었다")
    _collapse(world, _army(world, "gongsunzan"))
    ys = _army(world, "yuanshao")
    if ys:
        ys["route"] = [{"date": world.date + 20, "dest": "wigun"}]
    sec(world, ["hagan", "takgun", "gwangyang", "eoyang"], 10)
    world.flags["yuan_north"] = True
    for p in ("유주", "청주", "병주"):
        _land(world, p, "원소군")
    _war(world, "조조군", "원소군")
    return ("원소의 군사가 망루 밑까지 땅굴을 파고 나무 기둥으로 받쳤다가 불을 지르니 망루가 하나씩 무너져 내렸다. 공손찬은 마지막 망루에서 "
            "처자를 먼저 죽이고 스스로 불을 질러 죽었다. 이로써 원소는 기·청·유·병 네 주를 아우르고, 군사 십만을 가려 남쪽의 조조를 노린다.",
            "백마장군 공손찬이 불타 죽었다더라. 이제 하북에 원소를 막을 자가 없다.")


def _liubei_chezhou(world):
    for k in ("liubei", "guanyu", "zhangfei", "jianyong", "sunqian", "mizhu"):
        c = K(world, k)
        if c and c["alive"] and c["id"] != world.player_id:
            c["faction"] = "유비군"
    a = make_army(world, "liubei", "유비군", "유비군", "paeguk", 20000, recruiting=True, training=50, morale=70)
    from engine import military as M
    zf = K(world, "zhangfei")
    if zf and zf["alive"] and a:
        M.set_rank(world, a["id"], zf["id"], "군사마", appointer="유비")
    move(world, "guanyu", "habi")
    _office(world, "guanyu", "taesu", "habi", title="행하비태수", appointer="유비", legal="임시")
    _war(world, "조조군", "유비군")
    _peace(world, "원소군", "유비군")
    world.flags["liubei_rebel"] = True
    _land(world, "서주", "유비군")
    return ("허도에 있던 유비는 조조와 술을 마시다 '지금 천하의 영웅은 사군과 이 조조뿐이오. 본초 같은 무리는 셈에 들지 않소' 하는 말에 "
            "들고 있던 수저를 떨어뜨렸다. 마침 천둥이 쳐서 '성인도 천둥에는 낯빛을 고친다더니' 하며 얼버무렸다고 한다. "
            "그 무렵 유비는 거기장군 동승과 함께 천자의 밀조를 받아 조조를 없애기로 맹세한 터였다. "
            "원술을 막으라는 명을 받고 서주로 나간 유비는 그대로 서주자사 차주를 베고 조조에게 등을 돌렸다. 관우가 하비를 지키고, 유비는 소패에 섰다. "
            "동해의 창희 등 여러 군현이 유비에게 붙어 군사가 수만이 되었다.",
            "유현덕이 조조의 등에 칼을 꽂았다더라.")


def _yuanshu_death(world):
    kill(world, "yuanshu", "강정에서 꿀물을 찾다 얻지 못하고 피를 토하고 죽었다")
    _collapse(world, _army(world, "yuanshu"))
    world.flags["imperial_seal"] = "court"
    sec(world, ["gugang"], 5)
    return ("궁지에 몰린 원술이 황제의 칭호를 원소에게 넘기고 청주의 원담에게 가려 했으나 길이 막혀 수춘으로 돌아오던 중, 강정에서 쓰러졌다. "
            "부엌에 남은 것은 보리 부스러기 서른 섬뿐이었다. 한여름 더위에 꿀물을 찾았으나 그마저 없자 원술은 침상에 걸터앉아 "
            "'원술이 이 꼴이 되었단 말인가' 외치고는 피를 한 말 남짓 토하고 죽었다."
            + (" 그가 지녔던 옥새는 허도로 보내졌다." if fired(world, "sunce_jiangdong") and fired(world, "fengtianzi") else ""),
            "황제 놀음하던 원술이 꿀물 한 그릇 못 얻어먹고 죽었다더라.")


def _zhangxiu_surrender(world):
    zx = _army(world, "zhangxiu")
    cc = _army(world, "caocao")
    _peace(world, "조조군", "장수군")
    if zx and cc:
        cc["troops"] += zx["troops"]
        zx["alive"] = False
        for c in world.characters.values():
            if c.get("army") == zx["id"]:
                c["army"] = cc["id"]
                c["faction"] = "조조군"
    _fac(world, "조조군", "zhangxiu", "jiaxu", to="yeongcheon")
    _office(world, "zhangxiu", "janggun", "조조군", title="양무장군", appointer="조정")
    jx = (" 가후가 '원소는 강해서 우리 같은 적은 무리를 중히 여기지 않지만, 조조는 약해서 우리를 얻으면 반드시 기뻐할 것이오. "
          "게다가 조조는 천자를 받들고 있소' 하며 원소의 사자를 돌려보내게 했다.") if alive(world, "jiaxu") else ""
    return ("원소가 사자를 보내 장수를 끌어들이려 했다." + jx + " 장수는 무리를 이끌고 조조에게 항복했다. 맏아들을 죽인 원수였으나 조조는 장수의 손을 잡고 "
            "잔치를 열어 맞았다.",
            "조조가 맏아들 원수의 손을 잡고 웃었다더라. 큰 도둑은 속이 깊다.")


def _sunce_lujiang(world):
    a = _army(world, "sunce")
    if a:
        _relocate(world, a, "yeogang")
        a["troops"] += 10000
    _war(world, "손책군", "유표군")
    qiao = ""
    if alive(world, "sunce") and _wed(world, "sunce", "daqiao"):
        qiao += " 손책은 환성에서 교공의 큰딸 대교를 아내로 맞았다."
        if alive(world, "zhouyu") and _wed(world, "zhouyu", "xiaoqiao"):
            qiao = " 환성에서 교공의 두 딸을 얻어 손책은 큰딸 대교를, 주유는 작은딸 소교를 아내로 맞았다."
    return ("손책이 여강태수 유훈을 꾀어 밖으로 끌어낸 틈에 환성을 쳐서 빼앗았다." + qiao +
            " 이어 손책은 사선에서 아버지의 원수 황조를 크게 깨뜨렸다.",
            "손랑이 아비 원수 황조를 박살 냈다더라.")


# ------------------------------------------------------------ 200

def _dongcheng_plot(world):
    kill(world, "dongcheng", "천자의 밀조로 조조를 죽이려던 일이 드러나 삼족과 함께 죽었다")
    # 의대조에 이름을 올린 유비는 이제 조조와 함께 하늘을 일 수 없다 (연의 내내 한실을 찬탈하는 역적으로 본다)
    add_feud(world, "유비군", "조조군", "caocao")
    return ("거기장군 동승과 왕자복·충집·오석 등이 천자의 밀조를 받아 조조를 죽이려던 일이 드러났다. 조조는 이들의 삼족을 모두 죽였다. "
            "천자의 후궁인 동승의 딸 동귀인까지 끌어내 죽이니, 천자가 거듭 빌었으나 소용없었다. 연의에서는 밀조가 옥대 속에 꿰매어 있었다고 한다.",
            "허도에 피바람이 분다더라. 천자의 장인까지 죽였다고.")


def _caocao_east(world):
    cc, lb = _army(world, "caocao"), _army(world, "liubei")
    if cc:
        _relocate(world, cc, "paeguk")
    if lb:
        _relocate(world, lb, "paeguk")
    if _clash(world, cc, lb, "xiaopei"):
        world.flags["east_pending"] = True
        return ("조조가 원소가 움직이기 전에 몸소 동쪽으로 나가 소패의 유비를 쳤다. 들판에서 두 군이 마주쳤다.",
                "조조가 몸소 유비를 치러 왔다더라.")
    return _liubei_flees(world)


def _liubei_flees(world):
    world.flags.pop("east_pending", None)
    _land(world, "서주", "조조군")
    _collapse(world, _army(world, "liubei"))
    for k in ("liubei", "jianyong", "sunqian", "mizhu"):
        c = K(world, k)
        if c and c["alive"] and c["id"] != world.player_id:
            c["faction"] = "원소군"
            c["army"] = None
            move(world, k, "wigun")
    lbc = K(world, "liubei")
    if lbc and lbc.get("office"):
        OF.dismiss(world, lbc["id"], "조조에게 쫓김", quiet=True)
    gy = K(world, "guanyu")
    text = ("조조가 원소가 움직이기 전에 몸소 동쪽으로 나가 유비를 쳤다. 원소의 모사 전풍이 '이때 허도를 치라' 했으나 원소는 막내아들의 병을 핑계로 "
            "움직이지 않았다. 유비는 조조의 깃발을 보자 싸우지도 못하고 달아나 청주를 거쳐 원소에게 몸을 맡겼다.")
    if gy and gy["alive"]:
        gy["faction"] = "조조군"
        gy["army"] = None
        move(world, "guanyu", "yeongcheon")
        _office(world, "guanyu", "janggun", "조조군", title="편장군", appointer="조조")
        text += (" 하비를 지키던 관우는 유비의 처자와 함께 사로잡혀 조조에게 항복했다. 조조는 그를 편장군으로 삼고 매우 후하게 대했다. "
                 "연의에서는 관우가 '한에 항복하는 것이지 조조에게 항복하는 것이 아니다' 등 세 가지를 약조받고 항복했다고 한다.")
    zf = K(world, "zhangfei")
    if zf and zf["alive"] and zf["id"] != world.player_id:
        zf["faction"] = None
        zf["army"] = None
        move(world, "zhangfei", "yeonam")
        _note(world, ["zhangfei"], "장비가 망탕산을 거쳐 고성에 머물렀다는 것은 연의. 정사에는 이때 장비의 행적이 없다", "연의")
    zy = K(world, "zhaoyun")
    if zy and zy["alive"] and zy["id"] != world.player_id and not zy.get("army"):
        zy["faction"] = "원소군"
        move(world, "zhaoyun", "wigun")
        text += " 업에서는 오래 헤어져 있던 조운이 찾아와 유비와 한 이불을 덮고 잤다."
    return (text, "유비가 또 처자를 버리고 달아났다더라. 붉은 얼굴의 관우는 조조에게 항복했다고.")


def _baima(world):
    cc, ys = _army(world, "caocao"), _army(world, "yuanshao")
    if cc:
        _relocate(world, cc, "donggun")
    if ys:
        _relocate(world, ys, "donggun")
    fought = _clash(world, cc, ys, "baima")
    gy = K(world, "guanyu")
    by_guan = gy and gy["alive"] and gy.get("faction") == "조조군" and gy["id"] != world.player_id
    xy = "순유의 꾀대로 연진으로 건너가는 척하여 원소의 군사를 서쪽으로 돌려 놓고, " if alive(world, "xunyou") else ""
    if by_guan:
        kill(world, "yanliang", "백마에서 관우에게 목이 베였다")
        move(world, "guanyu", "donggun")
        world.flags.setdefault("fame", {}).setdefault("donggun", 0)
        world.flags["fame"]["donggun"] += 10
        text = ("원소가 안량을 보내 동군태수 유연을 백마에서 에워쌌다. 조조는 " + xy + "장료와 관우를 앞세워 백마로 달려갔다. "
                "관우는 멀리 안량의 대장기와 수레 덮개를 바라보더니 말을 채찍질해 만 군사 한가운데로 뛰어들어 안량을 찌르고 그 목을 베어 돌아왔다. "
                "원소의 장수 누구도 그를 막지 못했다. 조조는 관우를 한수정후에 봉했다.")
    else:
        kill(world, "yanliang", "백마에서 조조군의 선봉에게 죽었다")
        text = "원소가 안량을 보내 백마를 에워쌌으나, 조조가 " + xy + "날랜 군사로 들이쳐 안량을 베었다."
    if fought:
        text = "백마 들판에서 조조군과 원소군이 맞붙었다. " + text
    return (text, "백마에서 붉은 얼굴의 장수가 안량의 목을 단칼에 베었다더라.")


def _yanjin(world):
    kill(world, "wenchou", "연진 남쪽에서 조조군에게 목이 베였다")
    _note(world, ["wenchou", "guanyu"], "연의에서는 관우가 문추를 벤다. 정사에서는 조조군이 치중을 미끼로 문추를 깨뜨려 베었다", "연의")
    lb = "와 유비" if alive(world, "liubei") else ""
    return (f"원소가 문추{lb}에게 기병 오륙천을 주어 조조를 쫓게 했다. 조조는 연진 남쪽 언덕 아래에 말안장을 풀고 치중을 길에 흩어 놓았다. "
            "원소의 기병이 앞다투어 짐을 줍느라 대열이 흐트러지자, 조조의 기병 육백이 들이쳐 크게 깨뜨리고 문추를 베었다. "
            "안량과 문추는 원소군에서 가장 이름난 장수였으나, 두 번 싸움에 모두 죽으니 원소의 군사가 크게 떨었다.",
            "문추도 죽었다더라. 연의에서는 그것도 관운장의 칼이라고.")


def _sunce_death(world):
    kill(world, "sunce", "단도에서 사냥하다 허공의 식객들에게 습격당해 얼굴에 화살을 맞고 그 상처로 죽었다")
    sq = K(world, "sunquan")
    a = _army(world, "sunce")
    if sq and sq["alive"]:
        sq["faction"] = "손권군"
        if a:
            a["commander"] = sq["id"]
            sq["army"] = a["id"]
            _set_faction(world, a, "손권군", "손권군")
            a["recruiting"] = True
        move(world, "sunquan", "ogun")
        _office(world, "sunquan", "janggun", "천하", title="토로장군 회계태수", appointer="조정(조조의 표)")
        _land(world, "양주(揚州)", "손권군")
        for x in list(world.flags.get("war", [])):
            if "손책군" in x:
                _war(world, *[("손권군" if f == "손책군" else f) for f in x])
        _fac(world, "손권군", "zhouyu", "zhangzhao", "chengpu", "huanggai", "hantang", "zhoutai", "taishici")
    elif a:
        a["commander"] = None
    _note(world, ["sunce"], "우길의 저주로 죽었다는 것은 연의", "연의")
    return ("손책이 단도에서 홀로 말을 달려 사냥하다가, 그가 죽인 오군태수 허공의 식객 셋에게 습격당했다. 얼굴에 화살을 맞은 손책은 "
            "장소를 불러 아우 손권을 부탁하고, 손권에게 인수를 걸어 주며 말했다. '강동의 무리를 이끌고 천하와 자웅을 다투는 일은 네가 나만 못하지만, "
            "어진 이를 쓰고 강동을 지키는 일은 내가 너만 못하다.' 그날 밤 손책은 죽었다. 스물여섯이었다. 열아홉의 손권이 뒤를 이었고, "
            "장소와 주유가 그를 받든다. 연의에서는 그가 신선 우길을 죽인 뒤 그 혼령에 시달리다 죽었다고 한다.",
            "강동의 소패왕이 화살 한 대에 죽었다더라.")


def _guanyu_return(world):
    _peace(world, "원소군", "유비군")
    _war(world, "조조군", "유비군")
    for k in ("liubei", "guanyu", "zhangfei", "zhaoyun", "jianyong", "sunqian", "mizhu"):
        c = K(world, k)
        if c and c["alive"] and c["id"] != world.player_id and not c.get("army"):
            c["faction"] = "유비군"
            move(world, k, "yeonam")
    gy = K(world, "guanyu")
    if gy and gy.get("office"):
        OF.dismiss(world, gy["id"], "조조에게서 떠남", quiet=True)
    make_army(world, "liubei", "유비군", "유비군", "yeonam", 6000, recruiting=True, training=55, morale=75)
    _note(world, ["guanyu"], "다섯 관문에서 여섯 장수(공수·맹탄·한복·변희·왕식·진기)를 벤 오관참육장과 고성의 재회는 연의의 이야기", "연의")
    return ("관우는 조조가 내린 상을 모두 봉해 두고 글을 남긴 채 유비에게로 떠났다. 조조의 장수들이 쫓으려 하자 조조는 "
            "'저마다 제 주인을 위하는 것이니 쫓지 말라' 했다. 연의에서는 관우가 유비의 두 부인을 모시고 다섯 관문을 지나며 여섯 장수를 베었고, "
            "고성에서 그를 의심한 장비 앞에서 쫓아온 채양의 목을 북 세 번 울리기 전에 베어 보였다고 한다. "
            "원소는 유비를 여남으로 보내 유벽과 함께 조조의 뒤를 어지럽히게 했고, 삼형제는 여남에서 다시 만났다.",
            "관운장이 천릿길을 혼자 달려 형님을 찾아갔다더라. 다섯 관문의 장수들이 모두 그 칼에 죽었다고.")


def _guandu(world):
    cc, ys = _army(world, "caocao"), _army(world, "yuanshao")
    if cc:
        _relocate(world, cc, "hanam")
        cc["troops"] = max(cc["troops"], 30000)
    if ys:
        _relocate(world, ys, "hanam")
        ys["troops"] = max(ys["troops"], 100000)
    move(world, "yuanshao", "hanam")
    move(world, "caocao", "hanam")
    _fac(world, "원소군", "zhanghe", "jushou", "xuyou", "chunyuqiong", to="hanam")
    fought = _clash(world, cc, ys, "guandu")
    _shock(world, ["hanam", "yeongcheon", "jinryu"], 1.8)
    return ("원소가 십만 대군을 이끌고 양무에서 남으로 내려와 관도에서 조조와 맞섰다. 흙산을 쌓고 망루를 세워 조조의 진영에 화살을 비 오듯 퍼붓자, "
            "조조는 돌을 날리는 벽력거로 망루를 부수었다. 원소가 땅굴을 파면 조조는 긴 도랑을 파서 막았다. "
            "조조의 군사는 적고 곡식은 바닥나 가니, 조조가 허도로 물러날까 하는 글을 보내자 순욱은 '지금이 바로 기이한 계책을 쓸 때'라며 버티라 했다."
            + (" 싸움이 벌어지려 한다." if fought else ""),
            "원소의 군사가 십만이라 조조는 이제 끝장이라더라.")


def _wuchao(world):
    cc, ys = _army(world, "caocao"), _army(world, "yuanshao")
    xy = K(world, "xuyou")
    if xy and xy["alive"] and xy["id"] != world.player_id:
        xy["faction"] = "조조군"
    kill(world, "chunyuqiong", "오소에서 조조에게 사로잡혀 코가 베인 채 목이 베였다")
    js = alive(world, "jushou")
    if js:
        kill(world, "jushou", "관도에서 사로잡혔다가 원소에게 돌아가려다 들켜 죽었다")
    tf = alive(world, "tianfeng")
    if tf:
        kill(world, "tianfeng", "원소가 패하고 돌아와 옥에서 죽였다")
    zh = K(world, "zhanghe")
    zhtext = ""
    if zh and zh["alive"] and zh["id"] != world.player_id:
        zh["faction"] = "조조군"
        zh["army"] = None
        if cc:
            from engine import military as M
            M.set_rank(world, cc["id"], zh["id"], "군사마", appointer="조조")
        zhtext = " 오소를 구하러 가지 않고 조조의 본진을 치라는 명을 받았던 장합과 고람은, 곽도의 참소를 듣고 진영을 불사른 뒤 조조에게 항복했다."
    if ys:
        ys["troops"] = max(3000, int(ys["troops"] * 0.15))
        ys["morale"] = 15
        _relocate(world, ys, "wigun")
    move(world, "yuanshao", "wigun")
    if cc:
        cc["morale"] = 85
        cc["route"] = [{"date": world.date + 30, "dest": "yeongcheon"}]
    sec(world, ["hanam", "yeongcheon", "jinryu", "donggun"], 15)
    world.flags["guandu_winner"] = "조조"
    text = ("원소의 모사 허유가 가족이 심배에게 붙잡힌 일로 원소를 원망해 조조에게 달아났다. 조조는 맨발로 뛰어나가 그를 맞았다. "
            "허유가 '원소의 곡식 수레 만여 대가 오소에 있는데 지키는 것이 허술하다' 하자, 조조는 몸소 보기 오천을 이끌고 원소군의 깃발을 든 채 "
            "밤길을 달려 오소에 불을 질렀다. 곡식 창고를 지키던 순우경은 사로잡혀 코가 베인 채 죽었다." + zhtext +
            " 원소의 대군은 순식간에 무너졌다. 원소와 맏아들 원담은 겨우 팔백 기를 이끌고 황하를 건너 달아났고, "
            "거짓으로 항복한 원소의 군사들은 모두 산 채로 묻혀, 앞뒤로 죽은 자가 칠만이 넘었다.")
    if js:
        text += " 사로잡힌 저수는 끝내 굽히지 않다가 원소에게 돌아가려다 들켜 죽었다."
    if tf:
        text += " 원소는 '전풍의 말을 듣지 않아 이렇게 되었으니 그가 나를 비웃겠구나' 하며 옥에 갇힌 전풍을 죽였다."
    return (text, "원소의 십만 대군이 하룻밤 불에 다 타 버렸다더라. 이제 천하는 조조의 것이라고.")


def _guandu_retreat(world):
    cc, ys = _army(world, "caocao"), _army(world, "yuanshao")
    if cc:
        cc["troops"] = int(cc["troops"] * 0.6)
        _relocate(world, cc, "yeongcheon")
    if ys:
        ys["troops"] = int(ys["troops"] * 0.8)
    sec(world, ["jinryu", "donggun"], -15)
    world.flags["guandu_winner"] = "원소"
    return ("관도의 조조는 끝내 곡식이 다해 군사를 허도로 거두었다. 원소는 황하 남쪽의 연주 땅을 거두어들이며 천천히 허도로 다가간다.",
            "조조가 관도에서 물러났다더라. 원소의 깃발이 황하를 건넜다고.")


def _guandu_alt(world):
    ys = _army(world, "yuanshao")
    if ys:
        _relocate(world, ys, "yeongcheon")
    move(world, "yuanshao", "yeongcheon")
    world.flags["guandu_winner"] = "원소"
    if world.flags.get("capital") == "yeongcheon" and alive(world, "liuxie"):
        _office(world, "yuanshao", "daejanggun", "천하", appointer="천자")
    sec(world, ["yeongcheon", "jinryu", "donggun"], -15)
    return ("조조가 없는 연주와 예주는 원소의 대군 앞에 버티지 못했다. 원소가 황하를 건너 허도에 들어가니, 천하의 절반이 원씨의 깃발 아래 들어갔다.",
            "원소가 허도에 들어갔다더라. 이제 천하는 원씨의 것이라고.")


# ------------------------------------------------------------ 사건표

def _w(w):
    return fired(w, "warlords")


def _lvbu_xuzhou(w):
    return fired(w, "lvbu_xiapi") or fired(w, "lvbu_xuzhou_alt")


EVENTS3 = [
    # 193
    E("warlords", (193, 1, 10), 120, "wigun", "정사", lambda w: True, _warlords),
    E("yuanshu_huainan", (193, 3, 1), 60, "jinryu", "정사", lambda w: _w(w) and alive(w, "yuanshu", "caocao"), _yuanshu_huainan),
    E("caosong_death", (193, 6, 1), 90, "nangya", "정사+연의",
      lambda w: _w(w) and alive(w, "caosong", "caocao", "taoqian"), _caosong_death),
    E("xuzhou_massacre", (193, 9, 1), 90, "paengseong", "정사",
      lambda w: fired(w, "caosong_death") and alive(w, "caocao", "taoqian") and not w.battle, _xuzhou_massacre),
    E("liuyu_death", (193, 10, 1), 90, "gwangyang", "정사", lambda w: _w(w) and alive(w, "liuyu", "gongsunzan"), _liuyu_death),
    # 194
    E("liuyao_yangzhou", (194, 2, 1), 90, "ogun", "정사", lambda w: _w(w) and alive(w, "liuyao"), _liuyao_yangzhou),
    E("liubei_xuzhou", (194, 3, 1), 90, "paeguk", "정사",
      lambda w: fired(w, "xuzhou_massacre") and alive(w, "liubei", "taoqian"), _liubei_xuzhou),
    E("xuzhou_second", (194, 4, 15), 60, "nangya", "정사",
      lambda w: fired(w, "xuzhou_massacre") and alive(w, "caocao", "taoqian") and not w.battle, _xuzhou_second),
    E("lvbu_yanzhou", (194, 5, 1), 60, "donggun", "정사",
      lambda w: _w(w) and lv_free(w) and alive(w, "lvbu", "caocao") and (alive(w, "chengong") or alive(w, "zhangmiao")) and not w.battle,
      _lvbu_yanzhou),
    E("liuyan_death", (194, 6, 1), 120, "gwanghan", "정사", lambda w: alive(w, "liuyan"), _liuyan_death),
    E("puyang", (194, 6, 15), 60, "donggun", "정사+연의",
      lambda w: fired(w, "lvbu_yanzhou") and alive(w, "caocao", "lvbu") and not w.battle, _puyang),
    E("locust_194", (194, 9, 1), 40, "donggun", "정사", lambda w: fired(w, "lvbu_yanzhou") and not w.battle, _locust),
    E("taoqian_death", (194, 12, 1), 60, "donghae", "정사+연의",
      lambda w: alive(w, "taoqian", "liubei") and fired(w, "liubei_xuzhou"), _taoqian_death),
    E("taoqian_death_alt", (195, 2, 1), 30, "donghae", "게임",
      lambda w: alive(w, "taoqian") and not fired(w, "taoqian_death") and _w(w), _taoqian_death_alt),
    # 195
    E("lijue_feud", (195, 3, 1), 60, "gyeongjo", "정사", lambda w: alive(w, "lijue", "guosi") and fired(w, "lijue_changan"), _lijue_feud),
    E("juye", (195, 5, 1), 60, "sanyang", "정사",
      lambda w: fired(w, "lvbu_yanzhou") and alive(w, "caocao", "lvbu") and not w.battle, _juye),
    E("sunce_jiangdong", (195, 6, 1), 120, "danyang", "정사+연의",
      lambda w: _w(w) and alive(w, "sunce") and not alive(w, "sunjian") and not w.battle, _sunce_jiangdong),
    E("emperor_flee", (195, 7, 1), 60, "hongnong", "정사", lambda w: fired(w, "lijue_changan") and alive(w, "liuxie"), _emperor_flee),
    # 196
    E("sunce_kuaiji", (196, 2, 1), 120, "hoegye", "정사", lambda w: fired(w, "sunce_jiangdong") and alive(w, "sunce"), _sunce_kuaiji),
    E("lvbu_xiapi", (196, 6, 1), 90, "habi", "정사+연의",
      lambda w: fired(w, "taoqian_death") and fired(w, "juye") and alive(w, "lvbu", "liubei"), _lvbu_xiapi),
    E("lvbu_xuzhou_alt", (195, 8, 1), 120, "habi", "게임",
      lambda w: fired(w, "juye") and fired(w, "taoqian_death_alt") and alive(w, "lvbu"), _lvbu_xuzhou_alt),
    E("emperor_luoyang", (196, 7, 1), 60, "hanam", "정사", lambda w: fired(w, "emperor_flee") and alive(w, "liuxie"), _emperor_luoyang),
    E("fengtianzi", (196, 8, 15), 60, "yeongcheon", "정사",
      lambda w: fired(w, "emperor_luoyang") and alive(w, "caocao", "liuxie"), _fengtianzi),
    E("fengtianzi_alt", (196, 10, 20), 120, "wigun", "게임",
      lambda w: fired(w, "emperor_luoyang") and not fired(w, "fengtianzi") and not alive(w, "caocao") and alive(w, "yuanshao", "liuxie"),
      _fengtianzi_alt),
    E("yuanmen", (196, 9, 15), 60, "paeguk", "정사+연의",
      lambda w: fired(w, "lvbu_xiapi") and alive(w, "lvbu", "liubei", "yuanshu"), _yuanmen),
    E("zhangji_death", (196, 10, 1), 90, "namyang", "정사", lambda w: _w(w) and alive(w, "zhangji", "zhangxiu"), _zhangji_death),
    E("liubei_to_cao", (196, 11, 1), 60, "yeongcheon", "정사",
      lambda w: fired(w, "lvbu_xiapi") and fired(w, "fengtianzi") and alive(w, "liubei", "caocao"), _liubei_to_cao),
    # 197
    E("wancheng", (197, 1, 15), 90, "namyang", "정사+연의",
      lambda w: fired(w, "zhangji_death") and fired(w, "fengtianzi") and alive(w, "caocao", "zhangxiu") and not w.battle, _wancheng),
    E("yuanshu_emperor", (197, 2, 1), 90, "gugang", "정사", lambda w: _w(w) and alive(w, "yuanshu"), _yuanshu_emperor),
    E("yuanshu_lvbu", (197, 5, 1), 90, "habi", "정사",
      lambda w: fired(w, "yuanshu_emperor") and _lvbu_xuzhou(w) and alive(w, "yuanshu", "lvbu") and not w.battle, _yuanshu_lvbu),
    E("chen_campaign", (197, 9, 1), 60, "jinguk", "정사",
      lambda w: fired(w, "yuanshu_emperor") and alive(w, "yuanshu", "caocao"), _chen_campaign),
    E("guosi_death", (197, 6, 1), 120, "upung", "정사", lambda w: fired(w, "emperor_flee") and alive(w, "guosi"), _guosi_death),
    # 198
    E("lijue_end", (198, 4, 1), 120, "gyeongjo", "정사", lambda w: fired(w, "fengtianzi") and alive(w, "lijue"), _lijue_end),
    E("xiapi_siege", (198, 10, 1), 60, "habi", "정사",
      lambda w: _lvbu_xuzhou(w) and alive(w, "caocao", "lvbu") and not w.battle, _xiapi_siege),
    E("baimenlou", (198, 12, 24), 90, "habi", "정사+연의",
      lambda w: fired(w, "xiapi_siege") and alive(w, "lvbu") and _baimenlou_ok(w), _baimenlou),
    # 199
    E("yijing_siege", (199, 1, 15), 60, "hagan", "정사", lambda w: _w(w) and alive(w, "gongsunzan", "yuanshao") and not w.battle,
      _yijing_siege),
    E("yijing", (199, 3, 1), 60, "hagan", "정사",
      lambda w: fired(w, "yijing_siege") and alive(w, "gongsunzan", "yuanshao") and not w.battle
      and not _player_side_won(w, "yijing", "공손찬군"), _yijing),
    E("liubei_chezhou", (199, 6, 1), 90, "paeguk", "정사+연의",
      lambda w: fired(w, "baimenlou") and alive(w, "liubei", "caocao"), _liubei_chezhou),
    E("yuanshu_death", (199, 6, 15), 60, "gugang", "정사+연의", lambda w: fired(w, "yuanshu_emperor") and alive(w, "yuanshu"), _yuanshu_death),
    E("zhangxiu_surrender", (199, 11, 1), 60, "namyang", "정사",
      lambda w: fired(w, "wancheng") and alive(w, "zhangxiu", "caocao"), _zhangxiu_surrender),
    E("sunce_lujiang", (199, 12, 1), 60, "yeogang", "정사", lambda w: fired(w, "sunce_kuaiji") and alive(w, "sunce") and not w.battle,
      _sunce_lujiang),
    # 200
    E("dongcheng_plot", (200, 1, 1), 60, "yeongcheon", "정사+연의",
      lambda w: fired(w, "fengtianzi") and alive(w, "dongcheng", "caocao"), _dongcheng_plot),
    E("caocao_east", (200, 1, 20), 60, "paeguk", "정사+연의",
      lambda w: fired(w, "liubei_chezhou") and alive(w, "caocao", "liubei") and not w.battle, _caocao_east),
    E("liubei_flees", (200, 1, 21), 60, "paeguk", "정사+연의",
      lambda w: w.flags.get("east_pending") and not w.battle and not w.pending_battle and alive(w, "liubei"), _liubei_flees),
    E("sunce_death", (200, 4, 4), 30, "ogun", "정사+연의", lambda w: fired(w, "sunce_kuaiji") and alive(w, "sunce"), _sunce_death),
    E("baima", (200, 4, 10), 60, "donggun", "정사+연의",
      lambda w: alive(w, "caocao", "yuanshao", "yanliang") and (fired(w, "caocao_east") or fired(w, "yijing")) and not w.battle, _baima),
    E("yanjin", (200, 4, 25), 60, "donggun", "정사+연의",
      lambda w: fired(w, "baima") and alive(w, "caocao", "yuanshao", "wenchou") and not w.battle, _yanjin),
    E("guanyu_return", (200, 5, 20), 90, "yeonam", "정사+연의",
      lambda w: fired(w, "caocao_east") and alive(w, "guanyu", "liubei") and (K(w, "guanyu") or {}).get("faction") == "조조군"
      and (fired(w, "baima") or w.date >= calendar.to_ord(200, 7, 1)), _guanyu_return),
    E("guandu", (200, 8, 1), 60, "hanam", "정사",
      lambda w: (fired(w, "baima") or fired(w, "yijing")) and alive(w, "caocao", "yuanshao") and not w.battle, _guandu),
    E("wuchao", (200, 10, 15), 60, "hanam", "정사",
      lambda w: fired(w, "guandu") and alive(w, "caocao", "yuanshao", "xuyou") and not w.battle
      and not _player_side_won(w, "guandu", "원소군"), _wuchao),
    E("guandu_retreat", (201, 1, 10), 60, "hanam", "게임",
      lambda w: fired(w, "guandu") and not fired(w, "wuchao") and alive(w, "caocao", "yuanshao"), _guandu_retreat),
    E("guandu_alt", (200, 9, 1), 120, "yeongcheon", "게임",
      lambda w: fired(w, "yijing") and not alive(w, "caocao") and alive(w, "yuanshao") and not fired(w, "guandu"), _guandu_alt),
]
