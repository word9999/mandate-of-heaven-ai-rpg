"""3단계: 조건부 역사 사건.

각 사건은 '일어날 수 있는 가장 이른 날(start)'과 '기다리는 기간(grace)'이 있다.
그 사이에 조건(req)이 맞으면 일어나고, 끝내 맞지 않으면 일어나지 않는다(불발).
결과(apply)는 세계를 실제로 바꾸고, 소문(news)을 만든다. 소문은 거리만큼 늦게 퍼진다.

source: 정사 / 연의 / 정사+연의
"""

from data.regions import travel_days
from engine import calendar
from engine import offices as OF
from engine.world import clamp, josa

YELLOW_REGIONS = ["georok", "hagan", "anpyeong", "cheongha", "jungsan", "sangsan", "joguk", "wigun",
                  "yeongcheon", "yeonam", "namyang", "jinguk"]


# ------------------------------------------------------------ 도우미

def K(world, key):
    for ch in world.characters.values():
        if ch.get("key") == key:
            return ch
    return None


def alive(world, *keys):
    return all((K(world, k) or {}).get("alive") for k in keys)


def at(world, key, region):
    ch = K(world, key)
    return bool(ch and ch["alive"] and (ch.get("location") == region or (ch.get("traveling") or {}).get("dest") == region))


def fired(world, eid):
    return eid in world.history["fired"]


def move(world, key, dest, days=None):
    ch = K(world, key)
    if not ch or not ch["alive"]:
        return
    src = ch.get("location") or (ch.get("traveling") or {}).get("dest") or dest
    d = days if days is not None else (travel_days(src, dest) or 0)
    ch["away"] = None
    if d <= 0:
        ch["location"] = dest
        ch["traveling"] = None
    else:
        ch["location"] = None
        ch["traveling"] = {"dest": dest, "arrive": world.date + d, "from": src}


def kill(world, key, cause):
    ch = K(world, key)
    if not ch or not ch["alive"]:
        return
    ch["alive"] = False
    ch["death_cause"] = cause
    ch["location"] = None
    ch["traveling"] = None
    if ch.get("office"):
        OF.dismiss(world, ch["id"], "죽음", quiet=True)
    world.log_event("death", [ch["id"]], [f"{{p:{ch['id']}|이/가}} {cause}"], cause=cause, source="역사")
    _death_truth(world, ch, key, cause)


# 역사 사건으로 죽은 인물의 진실: (사인에 들어 있는 말, 손을 쓴 사람, 꾀한 사람, 덧붙일 말). 기록(정사·연의)에 있는 것만 적는다
HISTORY_DEATH = {
    "dongzhuo": [("여포", "lvbu", "wangyun", "사도 왕윤이 여포를 끌어들여 꾸민 일이었다.")],
    "dingyuan": [("여포", "lvbu", "dongzhuo", "동탁이 적토마와 재물로 여포를 꾀어 시킨 일이었다.")],
    "empress_he": [("", None, "dongzhuo", None)],
    "liubian": [("", "liru", "dongzhuo", "동탁의 명이었다.")],
    "hejin": [("", "zhangrang", None, "장양·단규 등 환관들이 궁 안에 숨겨 둔 군사로 죽였다.")],
    "jianshuo": [("하진", "hejin", None, None)],
    "caiyong": [("", None, None, "왕윤이 그를 옥에 가두었다.")],
    "wangyun": [("", "lijue", None, None)],
    "liuyu": [("", "gongsunzan", None, None)],
    "caosong": [("", None, None, "죽인 것은 도겸 휘하의 군사들이었다. 도겸이 시킨 일인지, 재물에 눈이 먼 군사들의 짓인지는 기록마다 다르다.")],
    "lvbu": [("", None, None, "조조의 명으로 처형되었다. 조조가 망설일 때 '정건양과 동태사의 일'을 일깨운 것은 유비였다.")],
    "chengong": [("", None, None, "조조의 명으로 처형되었다.")],
    "gaoshun": [("", None, None, "조조의 명으로 처형되었다.")],
    "dongcheng": [("", None, None, "조조의 명으로 처형되었다.")],
    "tianfeng": [("", None, None, "원소의 명이었다. 관도에서 진 원소가 부끄러움을 견디지 못해 죽인 것이었다.")],
    "jushou": [("", None, None, "조조의 진영에서 달아나려다 붙잡혀 죽었다.")],
    "chunyuqiong": [("", None, None, "조조의 명으로 처형되었다.")],
    "yanliang": [("관우", "guanyu", None, None)],
    "dianwei": [("", None, None, "가후의 꾀를 따른 장수의 밤 기습이었다.")],
    "caoang": [("", None, None, "가후의 꾀를 따른 장수의 밤 기습이었다.")],
    "sunce": [("", None, None, "손책이 죽인 오군태수 허공의 식객들이 주인의 원수를 갚은 것이었다.")],
    "zhangmiao": [("", None, None, "구원을 청하러 가던 길에 제 군사들이 배반해 죽였다.")],
    "guosi": [("", None, None, "부하 장수 오습이 죽였다.")],
    "lijue": [("", None, None, "조정이 보낸 배무 아래의 단외 등이 쳐서 죽였다.")],
    "huaxiong": [("관우", "guanyu", None, None), ("손견", "sunjian", None, None)],
    "chengyuanzhi": [("관우", "guanyu", None, None)],
}


def _death_truth(world, ch, key, cause):
    from engine import death
    for word, killer, behind, note in HISTORY_DEATH.get(key, []):
        if word and word not in cause:
            continue
        kid = (K(world, killer) or {}).get("id") if killer else None
        bid = (K(world, behind) or {}).get("id") if behind else None
        death.record(world, ch, killer=kid, behind=bid, note=note)
        return
    death.record(world, ch)


def sec(world, regions, delta):
    for r in regions:
        if r in world.regions:
            world.regions[r]["security"] = clamp(world.regions[r]["security"] + delta, 5, 95)


def ids(world, *keys):
    return [K(world, k)["id"] for k in keys if K(world, k)]


def army_of_key(world, key):
    from engine import military as M
    ch = K(world, key)
    return M.army_of(world, ch["id"]) if ch else None


def make_army(world, key, name, faction, region, troops, route=None, recruiting=False, legal="정식", training=50, morale=60):
    from engine import military as M
    ch = K(world, key)
    if not ch or not ch["alive"]:
        return None
    a = M.new_army(world, name, faction, ch["id"], region, troops, training=training, morale=morale,
                   route=route, recruiting=recruiting, legal=legal)
    ch["location"] = region if not route else ch.get("location")
    ch["traveling"] = None
    return a


# ------------------------------------------------------------ 사건들

def _uprising(world):
    for key, pos in (("zhangjue", "cheongong"), ("zhangbao", "jigong"), ("zhangliang", "ingong")):
        ch = K(world, key)
        if ch and ch["alive"]:
            OF.appoint(world, ch["id"], pos, "황건", appointer="자칭", legal="자칭", quiet=True)
            ch["faction"] = "황건"
    for key in ("bocai", "zhangmancheng", "chengyuanzhi"):
        ch = K(world, key)
        if ch:
            ch["faction"] = "황건"
    sec(world, YELLOW_REGIONS, -10)
    # 병력 수는 기록마다 다르다. 게임 설정값(추정)이다.
    make_army(world, "zhangjue", "장각의 황건 본대", "황건", "georok", 100000, legal="비공식", training=25, morale=80)
    make_army(world, "bocai", "파재의 황건", "황건", "yeongcheon", 60000, legal="비공식", training=25, morale=75)
    make_army(world, "zhangmancheng", "장만성의 황건", "황건", "namyang", 40000, legal="비공식", training=25, morale=75)
    return ("거록의 장각이 스스로 천공장군이라 칭하고, 아우 장보·장량과 함께 36방의 신도를 일으켰다. 모두 누런 두건을 둘렀다.",
            "장각이라는 신선이 하늘에서 누런 비를 내리게 하여 관군이 모두 눈이 멀었다더라.")


def _hejin(world):
    OF.appoint(world, K(world, "hejin")["id"], "daejanggun", "천하", appointer="황제")
    return ("조정이 하남윤 하진을 대장군으로 삼아 도읍의 군사를 거느리게 하고, 낙양 둘레 여덟 관문에 도위를 두었다.",
            "대장군이 된 하진이 원래 돼지 잡던 백정이었다더라.")


def _danggo(world):
    lb = K(world, "liubiao")
    hj = K(world, "hejin")
    text = "황보숭의 건의로 당고(黨錮)의 금령이 풀려, 벼슬길이 막혔던 선비들이 사면되었다."
    if lb and lb["alive"] and hj and hj["alive"] and (hj.get("office") or {}).get("pos") == "daejanggun":
        move(world, "liubiao", "hanam")
        OF.appoint(world, lb["id"], "daejanggunyeon", "중앙", appointer="대장군 하진의 벽소", quiet=True)
        lb["status"] = "대장군부의 속관"
        text += " 숨어 지내던 명사들이 하나둘 낙양으로 불려 갔다."
    return (text, "갇혀 있던 선비들이 모두 풀려나 황건과 손을 잡는다더라.")


def _nanyang(world):
    sec(world, ["namyang"], -10)
    from engine.offices import holder
    t = holder(world, "taesu", "namyang")
    if t and not t.get("historical"):
        t["alive"] = False
        t["death_cause"] = "황건에게 죽음"
        t["location"] = None
    return ("남양의 황건 장만성이 스스로 신상사라 칭하고 무리를 일으켜, 남양태수 저공을 죽였다.",
            "남양 태수의 목이 성문에 걸렸다더라.")


def _recruit(world):
    world.flags["recruit_posted"] = True
    return ("유주의 태수 유언이 황건을 막기 위해 의병을 모은다는 방(榜)을 탁현에 내걸었다.",
            "유주에서 의병에 들면 쌀 한 섬과 돈 천 전을 준다더라.")


def _trio_ok(world):
    keys = ("liubei", "guanyu", "zhangfei")
    if not alive(world, *keys) or not all(at(world, k, "takgun") for k in keys):
        return False
    lb, gy, zf = (K(world, k)["id"] for k in keys)
    for a, b in ((lb, zf), (lb, gy), (gy, zf)):
        if world.rel(a, b)["resentment"] >= 30 or world.rel(b, a)["resentment"] >= 30:
            return False
    return True


def _taoyuan(world):
    trio = [K(world, k) for k in ("liubei", "guanyu", "zhangfei")]
    for a in trio:
        for b in trio:
            if a is not b:
                r = world.rel(a["id"], b["id"])
                r.update({"met": True, "knows_name": True})
                r["affection"] = 90
                r["trust"] = 90
                if "의형제" not in r["types"]:
                    r["types"].append("의형제")
        a["faction"] = "탁현 의용군"
    OF.appoint(world, trio[0]["id"], "uibyeongsu", "takgun", appointer="추대", legal="비공식", quiet=True,
               title="탁현 의용군 수령")
    trio[2]["wealth"] = max(0, trio[2]["wealth"] - 5000)
    from engine import military as M
    a = make_army(world, "liubei", "탁현 의용군", "탁현 의용군", "takgun", 500, recruiting=True, legal="비공식",
                  training=30, morale=85)
    for k in ("guanyu", "zhangfei"):
        M.set_rank(world, a["id"], K(world, k)["id"], "군사마", appointer="의형 유비")
    for c in list(world.characters.values()):
        if c["alive"] and c.get("faction") == "탁현 의용군" and c.get("location") == "takgun" and not c.get("army") \
                and not c.get("historical"):
            M.join(world, c["id"], a["id"], appointer="유비의 모병")
            a["troops"] -= 1  # 500명 안에 이미 들어 있다
    pl = world.player
    if pl.get("faction") == "탁현 의용군" and pl.get("location") == "takgun" and not pl.get("army"):
        M.join(world, pl["id"], a["id"], appointer="유비의 모병")
        world.witnessed.append({"text": "이름을 올려 두었던 의용군이 정식으로 꾸려졌다. 이제 당신도 그 군의 병졸이다."})
    return ("탁현의 유비와 장비, 그리고 떠돌이 관우가 장비네 복숭아밭에서 검은 소와 흰 말을 잡아 하늘에 제사 지내고 의형제를 맺었다고 한다. "
            "장비가 재산을 털어 말과 병장기를 마련했고, 고을 젊은이 수백이 그들 밑으로 모여들었다.",
            "탁현의 세 사내가 피를 나눠 마시고 한날한시에 죽기로 맹세했다더라.")


def _cyz_appear(world):
    c = K(world, "chengyuanzhi")
    c["location"] = "takgun"
    c["accessible"] = False
    c["faction"] = "황건"
    sec(world, ["takgun"], -15)
    make_army(world, "chengyuanzhi", "정원지의 황건", "황건", "takgun", 50000, legal="비공식", training=20, morale=60)
    return ("황건의 장수 정원지가 수만의 무리를 이끌고 탁군 경계로 몰려왔다. 고을 사람들이 짐을 싸기 시작했다.",
            "황건 오만이 탁현을 불바다로 만든다더라.")


def _daxing(world):
    a = army_of_key(world, "chengyuanzhi")
    c = K(world, "chengyuanzhi")
    if c and c["alive"]:
        kill(world, "chengyuanzhi", "대흥산 싸움에서 관우의 청룡도에 베였다")
        text = ("탁현의 의용군이 대흥산 아래에서 정원지의 무리를 크게 깨뜨렸다. 붉은 얼굴의 장수가 단칼에 적장을 베고, "
                "범 수염의 사내가 부장을 찔러 떨어뜨렸다고들 한다.")
    else:
        text = (f"탁현의 의용군이 대흥산 아래에서 황건을 크게 깨뜨렸다. 적장 정원지는 의용군의 {josa(world.player['name'], '이/가')} 베었다고 한다."
                if (c and "일기토" in (c.get("death_cause") or "")) else "탁현의 의용군이 대흥산 아래에서 황건을 크게 깨뜨렸다.")
    if a:
        a["alive"] = False
    sec(world, ["takgun"], 15)
    return (text, "의용군 세 장수가 혼자서 황건 만 명을 베었다더라.")


def _daxing_alt(world):
    sec(world, ["takgun"], -10)
    world.regions["takgun"]["prosperity"] = clamp(world.regions["takgun"]["prosperity"] - 10, 5, 95)
    c = K(world, "chengyuanzhi")
    if c:
        c["location"] = None
        c["away"] = {"why": "황건 원정", "since": world.date}
    return ("황건의 무리가 탁현 외곽 마을들을 휩쓸고 지나갔다. 고을 군사는 성문을 닫고 버틸 뿐이었다. 불탄 마을에서 연기가 며칠이나 올랐다.",
            "탁현 바깥 마을이 다 불탔다더라.")


def _depart(world):
    """연의: 청주를 구하고 → 광종의 노식에게 가고 → 영천의 황보숭을 돕고 → 다시 기주로. 날짜는 게임 설정."""
    a = army_of_key(world, "liubei")
    members = [c for c in world.characters.values()
               if c["alive"] and a and c.get("army") == a["id"] and not c.get("historical") and c["id"] != world.player_id]
    D = calendar.to_ord
    if a:
        a["recruiting"] = False
        a["route"] = [{"date": world.date, "dest": "pyeongwon"}, {"date": D(184, 6, 1), "dest": "georok"},
                      {"date": D(184, 6, 28), "dest": "yeongcheon"}, {"date": D(184, 8, 15), "dest": "georok"},
                      {"date": D(185, 2, 10), "dest": "jungsan"}]
    text = "의용군이 깃발을 앞세우고 탁현을 떠났다. 귀 큰 젊은이와 붉은 얼굴의 장수, 범 수염의 사내가 맨 앞에 섰다."
    if members:
        # 소식 글은 자리표시를 풀지 않고 보여 주는 길이 있어 '{p:126}'이 그대로 찍혔다: 여기서 이름으로 바꿔 둔다
        names = list(dict.fromkeys(world.display_name(m["id"]) for m in members[:5]))
        text += " 고을 사람 " + ", ".join(names) + "도 그 뒤를 따랐다."
    return (text, "탁현 의용군이 청주를 구하러 간다더라.")


def _expedition(world):
    from engine import military as M
    D = calendar.to_ord
    for key, side, dest, troops in (("lushi", "북중랑장", "georok", 15000), ("huangfusong", "좌중랑장", "yeongcheon", 20000),
                                    ("zhujun", "우중랑장", "yeongcheon", 20000)):
        ch = K(world, key)
        if ch and ch["alive"]:
            OF.appoint(world, ch["id"], "junglangjang", "원정군", appointer="조정", legal="임시", title=side, quiet=True)
            move(world, key, "hanam", 0)
            # 낙양에서 군사를 모아 열흘 남짓 뒤 출정한다 (그동안 모병에 응할 수 있다)
            make_army(world, key, f"{side} {ch['name']}의 관군", "관군", "hanam", troops,
                      route=[{"date": world.date + 12, "dest": dest}], recruiting=True, training=55, morale=60)
    sj, zj = K(world, "sunjian"), K(world, "zhujun")
    if sj and sj["alive"] and zj and zj["alive"]:
        OF.appoint(world, sj["id"], "gunsama", "원정군", appointer="우중랑장 주준의 벽소", title="좌군사마", quiet=True)
        za = army_of_key(world, "zhujun")
        if za:
            move(world, "sunjian", "hanam", 0)
            M.set_rank(world, za["id"], sj["id"], "군사마", appointer="우중랑장 주준")
    cc = K(world, "caocao")
    if cc and cc["alive"]:
        OF.appoint(world, cc["id"], "gidoui", "중앙", appointer="조정", quiet=True)
        cc["status"] = "기도위"
    return ("조정이 노식을 북중랑장으로 삼아 기주의 장각을 치게 하고, 황보숭과 주준을 좌·우중랑장으로 삼아 영천의 황건을 치게 했다.",
            "관군 십만이 출정했는데 장수들이 서로 공을 다툰다더라.")


def _siege(world):
    return ("영천의 황건 장수 파재가 장사(長社)에서 황보숭의 관군을 겹겹이 에워쌌다. 성안의 군사들이 두려워 떤다고 한다.",
            "황보숭이 파재에게 크게 져서 목숨만 겨우 건졌다더라.")


def _fire(world):
    sec(world, ["yeongcheon"], 20)
    pa = army_of_key(world, "bocai")
    if pa:
        pa["troops"] = int(pa["troops"] * 0.3)
        pa["morale"] = 20
    cc = K(world, "caocao")
    text = "황보숭이 밤바람을 타고 풀단에 불을 놓아 파재의 무리를 크게 깨뜨렸다."
    if cc and cc["alive"] and (cc.get("office") or {}).get("pos") == "gidoui":
        move(world, "caocao", "yeongcheon", 0)
        text += " 마침 기도위 조조가 군사를 이끌고 와 달아나는 무리를 들이쳤다."
    return (text, "하늘에서 불비가 내려 황건 수만이 타 죽었다더라.")


def _bocai_end(world):
    pa = army_of_key(world, "bocai")
    if pa:
        pa["alive"] = False
    kill(world, "bocai", "관군에게 쫓기다 죽었다")
    sec(world, ["yeongcheon", "yeonam", "jinguk"], 10)
    return ("달아나던 파재가 끝내 관군에게 쫓겨 죽었다. 영천과 여남의 황건이 흩어졌다.", "파재의 머리가 낙양으로 갔다더라.")


def _wangyun_letter(world):
    wy, zr = K(world, "wangyun"), K(world, "zhangrang")
    if zr:
        world.adjust(zr["id"], wy["id"], resentment=60)
    world.log_event("secret", ids(world, "wangyun", "zhangrang"), ["중상시 장양이 왕윤에게 깊은 원한을 품음"],
                    visibility="secret", source="정사")
    return ("예주자사 왕윤이 황건의 진중에서 중상시 장양의 빈객이 황건과 주고받은 편지를 찾아내 조정에 올렸다. 천자가 장양을 꾸짖었으나 벌하지는 않았다고 한다.",
            "궁중의 환관이 황건과 한통속이라더라.")


def _lushi_arrest(world):
    ls = K(world, "lushi")
    la = army_of_key(world, "lushi")
    if la:
        la["commander"] = None
        la["morale"] = max(0, la["morale"] - 10)
    ls["army"] = None
    OF.dismiss(world, ls["id"], "모함으로 압송됨", quiet=True)
    move(world, "lushi", "hanam")
    world.log_event("secret", [ls["id"]], ["감찰하러 온 환관 좌풍이 뇌물을 요구했으나 노식이 거절하자, 좌풍이 노식을 모함함"],
                    visibility="secret", source="정사")
    return ("광종에서 장각을 에워싸고 있던 노식이 함거에 실려 낙양으로 압송되었다. 싸울 뜻이 없다는 참소를 받았다고 한다.",
            "노식 장군이 황건과 내통하다 붙잡혔다더라.")


def _dongzhuo_in(world):
    dz = K(world, "dongzhuo")
    OF.appoint(world, dz["id"], "junglangjang", "원정군", appointer="조정", legal="임시", title="동중랑장", quiet=True)
    move(world, "dongzhuo", "georok")
    la = next((x for x in world.armies if x["alive"] and x["name"].startswith("북중랑장")), None)
    if la:
        la["commander"] = dz["id"]
        la["name"] = "동중랑장 동탁의 관군"
        dz["army"] = la["id"]
    return ("하동태수 동탁이 노식을 대신해 동중랑장이 되어 장각을 치러 나섰다.", "서량의 사나운 장수가 기주로 온다더라.")


def _dongzhuo_out(world):
    dz = K(world, "dongzhuo")
    da = army_of_key(world, "dongzhuo")
    if da:
        da["commander"] = None
    dz["army"] = None
    OF.dismiss(world, dz["id"], "싸움에 지고 죄를 받음", quiet=True)
    move(world, "dongzhuo", "hedong")
    return ("동탁이 하곡양에서 장각을 치다 패하여 벼슬을 잃었다고 한다.", "동탁이 황건에게 쫓겨 달아났다더라.")


def _huangfu_north(world):
    ha = army_of_key(world, "huangfusong")
    if ha:
        ha["route"] = [{"date": world.date, "dest": "georok"}]
        # 주인을 잃은 기주의 관군을 거두어 합친다
        for x in world.armies:
            if x["alive"] and x is not ha and x["faction"] == "관군" and x["commander"] is None:
                ha["troops"] += x["troops"]
                x["alive"] = False
                for c in world.characters.values():
                    if c.get("army") == x["id"]:
                        c["army"] = ha["id"]
    else:
        move(world, "huangfusong", "georok")
    return ("황보숭이 군사를 돌려 북으로 올라가 기주의 황건을 치러 나섰다.", "황보숭의 군사가 지나간 자리에 황건 시체가 산을 이룬다더라.")


def _zhangjue_death(world):
    kill(world, "zhangjue", "병으로 세상을 떠났다")
    return ("황건의 우두머리 장각이 병으로 죽었다. 아우 장량이 무리를 이끈다.", "장각은 죽은 게 아니라 하늘로 올라갔다더라.")


def _guangzong(world):
    ya = next((x for x in world.armies if x["alive"] and x["name"] == "장각의 황건 본대"), None)
    if ya:
        ya["troops"] = int(ya["troops"] * 0.2)
        ya["morale"] = 15
    kill(world, "zhangliang", "광종 싸움에서 죽었다")
    sec(world, ["georok", "anpyeong", "cheongha"], 20)
    text = "황보숭이 광종에서 장량을 쳐서 크게 이겼다. 죽은 황건이 삼만, 강에 빠져 죽은 자가 오만이라 한다."
    if fired(world, "zhangjue_death"):
        text += " 관군은 장각의 관을 부수고 그 머리를 낙양으로 보냈다."
    return (text, "광종 싸움에서 죽은 자가 십만이라 강물이 붉게 흘렀다더라.")


def _xiaquyang(world):
    for x in world.armies:
        if x["alive"] and x["faction"] == "황건" and x["location"] == "georok":
            x["alive"] = False
    kill(world, "zhangbao", "하곡양 싸움에서 죽었다")
    sec(world, YELLOW_REGIONS, 10)
    return ("황보숭이 하곡양에서 장보마저 베었다. 장각 삼형제가 모두 죽고, 큰 황건의 무리는 무너졌다.",
            "황건은 끝났다는데, 산마다 도적은 더 늘었다더라.")


def _liangzhou(world):
    hs = K(world, "hansui")
    if hs.get("office"):
        OF.dismiss(world, hs["id"], "반란군에 붙들림", quiet=True)
    hs["faction"] = "양주 반란군"
    sec(world, ["geumseong", "nongseo", "hanyang", "anjeong"], -20)
    return ("양주에서 북궁백옥과 이문후가 강족과 함께 반란을 일으켜, 금성의 변장과 한수를 붙잡아 우두머리로 떠받들었다.",
            "서량의 오랑캐가 장안까지 쳐들어온다더라.")


def _zhongping(world):
    from engine import military as M
    pl = world.player
    for a in list(world.armies):
        if not a["alive"] or a["faction"] != "관군":
            continue
        mine = pl.get("army") == a["id"]
        if mine:
            _player_award(world, a)
        M.disband(world, a, "황건을 평정하여 조정이 군사를 거둠")
        if mine:
            pl["army"] = None
            if not pl.get("location"):
                pl["location"] = a["location"]
            world.witnessed.append({"text": "싸움이 끝났다. 조정이 관군을 거두어, 모병으로 들어온 병사들은 받은 창과 옷을 돌려주고 "
                                            "저마다 고향으로 흩어졌다. 당신도 군적에서 이름이 지워졌다. 고향까지는 이제 제 발로 돌아가야 한다.", "raw": True})
    if pl.get("faction") == "황건" and not pl.get("army") and pl.get("alive"):
        # 무리에 끼지 못하고 두건만 품었던 사람: 대사면으로 지난 일이 덮인다 (평생 '황건' 꼬리표로 관군 모병이 막히지 않게)
        pl["faction"] = None
        world.witnessed.append({"text": "대사면 소식에 품속에 감춰 두었던 누런 두건을 꺼내 아궁이에 넣었다. 두건은 금세 재가 되었다. "
                                        "무리에 끼어 싸운 적도 없으니, 이제 그 일을 아는 사람만 입을 다물면 그만이다.", "plain": True})
        world.add_chronicle("대사면이 내려, 황건에 몸담았던 일이 덮였다.")
    return ("황건을 평정했다 하여 연호를 중평(中平)으로 바꾸고, 천하에 대사면을 내렸다.", "연호를 바꾸었다는데 세상은 하나도 평안하지 않다더라.")


def _anxi(world):
    from engine import military as M
    lb = K(world, "liubei")
    a = army_of_key(world, "liubei")
    pl = world.player
    award = None
    if a:
        award = _player_award(world, a)
        M.disband(world, a, "원정이 끝남")
    for k in ("liubei", "guanyu", "zhangfei"):
        move(world, k, "jungsan", 0)
    OF.appoint(world, lb["id"], "hyeonwi", "jungsan", appointer="조정(황건 토벌의 공)", title="중산국 안희현위", quiet=True)
    for c in world.characters.values():
        if c.get("away") and c["alive"] and not c.get("historical") and "의용군" in c["away"]["why"]:
            c["away"] = None
            c["location"] = c.get("home") or "takgun"
    if pl.get("location") is None:
        pl["location"] = "jungsan"
    if award:
        world.visit = award
    return ("황건 토벌의 공으로 유비가 중산국 안희현의 현위가 되었다. 함께 싸운 탁현 젊은이들 가운데 살아남은 이들은 고향으로 돌아왔다.",
            "그 많은 공을 세우고 겨우 현위라니, 조정에 줄이 없으면 다 소용없다더라.")


def _zmc_death(world):
    a = army_of_key(world, "zhangmancheng")
    if a:
        a["commander"] = None
        a["name"] = "완성의 황건"
    kill(world, "zhangmancheng", "남양태수 진힐에게 죽었다")
    return ("남양태수 진힐이 황건의 우두머리 장만성을 베었다. 그러나 남은 무리가 새 우두머리를 세우고 완성(宛城)에 들어앉았다.",
            "장만성의 목이 떨어졌는데도 남양의 황건은 줄지 않는다더라.")


def _wan_march(world):
    za = army_of_key(world, "zhujun")
    za["route"] = [{"date": world.date, "dest": "namyang"}]
    return ("우중랑장 주준이 군사를 이끌고 남양으로 내려가 완성의 황건을 치러 나섰다.", "관군이 완성을 친다더라.")


def _wan_siege(world):
    from engine import siege
    za = army_of_key(world, "zhujun")
    wa = next((x for x in world.armies if x["alive"] and x["name"] == "완성의 황건"), None)
    siege.start(world, za["id"], "namyang", defender_aid=wa["id"] if wa else None, walls=75, food=120,
                garrison=wa["troops"] if wa else 20000)
    return ("주준이 완성을 겹겹이 에워쌌다. 성안의 황건은 수만이라 한다. 싸움은 길어질 것 같다.", "완성 포위가 몇 달은 갈 거라더라.")


def _player_award(world, a):
    """원정이 끝날 때 장수가 조정에 올린 공로자 명단에 플레이어가 들었는지. 정식 관직은 조정이 내린다.
    185년부터는 관직을 받으려면 수궁전(修宮錢)을 바쳐야 했다(정사)."""
    from engine import military as M
    from engine.creation import make_npc
    pl = world.player
    if pl.get("army") != a["id"]:
        return None
    total = M.merit_total(world, pl["id"])
    cmd = world.characters.get(a["commander"])
    if total < 8 or not cmd:
        world.log_event("award_none", [pl["id"]], [f"공로자 명단에 오르지 못함 (쌓인 공: {total})"], visibility="secret")
        return None
    r = world.rel(cmd["id"], pl["id"])
    if r["affection"] < 10 and r["trust"] < 20:
        world.log_event("award_none", [pl["id"], cmd["id"]], [f"{{p:{cmd['id']}|이/가}} 플레이어를 명단에 올리지 않음"],
                        visibility="secret")
        return None
    pos = "hyeonwi" if total < 30 else "gunhu"
    region = pl.get("home") if pl.get("home") in REGIONS_IDS() else a["location"]
    from data.offices import OFFICES
    title = f"{REGIONS_LABEL(region)} {'현위' if pos == 'hyeonwi' else OFFICES[pos]['name']}"
    messenger = make_npc(world, gender="male", age=40, family_type="명문", role="현리", location=pl.get("location") or a["location"],
                         importance=3)
    messenger["title"] = "조정의 사자"
    messenger["accessible"] = False
    fee = 1000 if pos == "hyeonwi" else 3000
    return {"type": "office_fee", "npc": messenger["id"], "pos": pos, "where": region, "title": title, "fee": fee,
            "appointer": f"조정 ({cmd['name']}의 추천)", "asked": False, "day": world.date}


def all_events():
    """184~220년의 역사 사건 전부 (engine/talents.py: 세상 형편을 헤아릴 때)."""
    from engine import history2, history3, history4, history5
    return EVENTS + history2.EVENTS2 + history3.EVENTS3 + history4.EVENTS4 + history5.EVENTS5


def REGIONS_IDS():
    from data.regions import REGIONS
    return REGIONS


def REGIONS_LABEL(rid):
    from data.regions import region_label
    return region_label(rid)


E = lambda eid, ymd, grace, origin, src, req, fn: {  # noqa: E731
    "id": eid, "start": calendar.to_ord(*ymd), "grace": grace, "origin": origin, "source": src, "req": req, "apply": fn}

EVENTS = [
    E("uprising", (184, 2, 5), 20, "georok", "정사", lambda w: alive(w, "zhangjue"), _uprising),
    E("hejin", (184, 3, 3), 30, "hanam", "정사", lambda w: alive(w, "hejin", "lingdi"), _hejin),
    E("recruit", (184, 3, 5), 20, "takgun", "연의", lambda w: fired(w, "uprising") and alive(w, "liuyan"), _recruit),
    E("danggo", (184, 3, 10), 30, "hanam", "정사", lambda w: alive(w, "huangfusong", "lingdi"), _danggo),
    E("nanyang", (184, 3, 16), 30, "namyang", "정사", lambda w: alive(w, "zhangmancheng") and fired(w, "uprising"), _nanyang),
    E("taoyuan", (184, 3, 20), 40, "takgun", "연의", lambda w: fired(w, "recruit") and _trio_ok(w), _taoyuan),
    E("expedition", (184, 4, 1), 30, "hanam", "정사",
      lambda w: fired(w, "uprising") and (alive(w, "lushi") or alive(w, "huangfusong") or alive(w, "zhujun")), _expedition),
    E("cyz_appear", (184, 4, 15), 10, "takgun", "연의", lambda w: fired(w, "uprising") and alive(w, "chengyuanzhi"), _cyz_appear),
    E("changshe_siege", (184, 4, 20), 30, "yeongcheon", "정사",
      lambda w: alive(w, "bocai") and at(w, "huangfusong", "yeongcheon"), _siege),
    E("daxing", (184, 4, 25), 20, "takgun", "연의",
      lambda w: fired(w, "taoyuan") and fired(w, "cyz_appear") and _trio_ok(w) and w.flags.get("battle_daxing") != "loss"
      and not w.battle and not w.pending_battle, _daxing),
    E("daxing_alt", (184, 5, 20), 10, "takgun", "게임",
      lambda w: fired(w, "cyz_appear") and alive(w, "chengyuanzhi") and not fired(w, "daxing"), _daxing_alt),
    E("depart", (184, 5, 5), 30, "takgun", "연의",
      lambda w: fired(w, "taoyuan") and _trio_ok(w) and (army_of_key(w, "liubei") or {}).get("alive")
      and not fired(w, "daxing_alt"), _depart),
    E("wangyun_letter", (184, 5, 1), 60, "paeguk", "정사",
      lambda w: alive(w, "wangyun", "zhangrang") and (K(w, "wangyun").get("office") or {}).get("pos") == "jasa", _wangyun_letter),
    E("changshe_fire", (184, 5, 15), 40, "yeongcheon", "정사",
      lambda w: fired(w, "changshe_siege") and alive(w, "huangfusong", "bocai"), _fire),
    E("bocai_end", (184, 6, 10), 30, "yeongcheon", "정사",
      lambda w: fired(w, "changshe_fire") and alive(w, "bocai") and (alive(w, "huangfusong") or alive(w, "zhujun")), _bocai_end),
    E("zmc_death", (184, 6, 10), 30, "namyang", "정사", lambda w: alive(w, "zhangmancheng") and fired(w, "uprising"), _zmc_death),
    E("wan_march", (184, 6, 25), 40, "yeongcheon", "정사",
      lambda w: fired(w, "bocai_end") and (army_of_key(w, "zhujun") or {}).get("alive"), _wan_march),
    E("wan_siege", (184, 7, 1), 60, "namyang", "정사",
      lambda w: fired(w, "wan_march") and (army_of_key(w, "zhujun") or {}).get("location") == "namyang"
      and not (army_of_key(w, "zhujun") or {}).get("marching"), _wan_siege),
    E("lushi_arrest", (184, 6, 20), 30, "georok", "정사",
      lambda w: alive(w, "lushi", "zhangjue") and at(w, "lushi", "georok")
      and (K(w, "lushi").get("office") or {}).get("pos") == "junglangjang", _lushi_arrest),
    E("dongzhuo_in", (184, 8, 1), 30, "georok", "정사", lambda w: fired(w, "lushi_arrest") and alive(w, "dongzhuo"), _dongzhuo_in),
    E("dongzhuo_out", (184, 9, 1), 30, "georok", "정사", lambda w: fired(w, "dongzhuo_in") and alive(w, "dongzhuo"), _dongzhuo_out),
    E("huangfu_north", (184, 9, 5), 40, "hanam", "정사", lambda w: alive(w, "huangfusong") and fired(w, "changshe_fire"), _huangfu_north),
    E("zhangjue_death", (184, 10, 5), 30, "georok", "정사", lambda w: alive(w, "zhangjue"), _zhangjue_death),
    E("guangzong", (184, 10, 25), 40, "georok", "정사",
      lambda w: alive(w, "huangfusong", "zhangliang") and at(w, "huangfusong", "georok"), _guangzong),
    E("liangzhou", (184, 11, 1), 40, "geumseong", "정사", lambda w: alive(w, "hansui"), _liangzhou),
    E("xiaquyang", (184, 11, 20), 40, "georok", "정사",
      lambda w: fired(w, "guangzong") and alive(w, "huangfusong", "zhangbao"), _xiaquyang),
    E("zhongping", (184, 12, 1), 60, "hanam", "정사",
      lambda w: fired(w, "guangzong") or fired(w, "zhangjue_death"), _zhongping),
    E("anxi", (185, 3, 1), 90, "jungsan", "정사", lambda w: fired(w, "depart") and alive(w, "liubei"), _anxi),
]


_EYE_WORDS = ("싸움", "싸웠", "깨뜨", "에워", "쳐들", "들이쳤", "불을 놓", "불태", "베었", "베어", "목을", "무찔", "함락", "성을 ",
              "성문", "쳐서", "치러", "달아나", "쫓겨", "흩어", "진을 치", "진을 쳤", "군사를 이끌", "불길", "처형", "거열", "죽였", "죽이", "끌어내",
              "들어왔", "입성", "불살", "약탈", "옮겼", "떠났")


def _seen_with_eyes(text):
    """그 고을 사람이 제 눈으로 볼 수 있는 일인가 (싸움·행군·처형·불길·천도). 아니면 조정의 결정처럼 '말로 듣는' 일이다."""
    return any(k in text for k in _EYE_WORDS)


def check(world, day):
    """매일 불러서, 때가 된 사건의 조건을 본다."""
    from engine.simulation import world_event
    from engine import history2, history3, history4, history5
    history2.ensure_figures(world)
    history3.ensure_figures(world)
    history4.ensure_figures(world)
    history5.ensure_figures(world)
    st = world.history
    from engine import crossroads
    for ev in EVENTS + history2.EVENTS2 + history3.EVENTS3 + history4.EVENTS4 + history5.EVENTS5:
        if ev["id"] in st["fired"] or ev["id"] in st["failed"] or day < ev["start"]:
            continue
        ov = crossroads.override(world, ev["id"])  # 주인공이 갈림길에서 막았거나 비튼 사건
        if ov == "block":
            st["failed"].append(ev["id"])
            world.log_event("history_failed", [], [f"역사 사건 '{ev['id']}'은(는) 주인공의 손으로 일어나지 않았다"],
                            visibility="secret", source="갈림길")
            continue
        if ev["req"](world):
            text, distorted = (ov or ev["apply"])(world)
            st["fired"].append(ev["id"])
            # 그 자리에 있으면 직접 보고, 아니면 소식이 거리만큼 늦게 퍼진다
            p = world.player
            here = p.get("location") == ev["origin"] and not world.flags.get("player_traveling")
            e = world.log_event("history", [], [text], cause=f"역사 사건({ev['source']}): {ev['id']}",
                                region=ev["origin"], source=ev["source"])
            if here:
                # 소문이 아니라 그 자리에서 본 일이다 (지시문을 화면에 내보내지 않고, 사실 문장으로 쓴다)
                body = world.render(text)
                if _seen_with_eyes(body):
                    fought = any(k in body for k in ("싸움", "깨뜨", "무찔", "에워", "베었", "들이쳤", "함락", "쳐들"))
                    lead = ("바로 이 고을에서 벌어진 일이다. 당신도 그 자리에서 두 눈으로 보았다"
                            + (" (당신의 군도 그 싸움에 함께했다)" if p.get("army") and fought else "") + ": ")
                else:
                    # 조정의 임명·조서·금령 같은 일은 '눈으로 본' 일이 아니다. 같은 고을이라 그날로 성안에 쫙 퍼진다
                    lead = "바로 이 고을에서 난 일이라, 그날로 온 고을에 말이 퍼졌다: "
                world.witnessed.append({"text": lead + body, "here": True})
                world.add_chronicle(world.render(text))
                world.heard_news.append({"id": ev["id"], "distorted": False, "date": day})
                world.flags["history_here"] = True  # 내 고을에서 일어난 역사 사건: 한 달을 지내던 중이라도 그날 멈춘다
            world.news.append({"id": ev["id"], "date": day, "origin": ev["origin"], "source": ev["source"],
                               "text": text, "distorted": distorted})
        elif day > ev["start"] + ev["grace"]:
            st["failed"].append(ev["id"])
            world.log_event("history_failed", [], [f"역사 사건 '{ev['id']}'은(는) 조건이 맞지 않아 일어나지 않았다"],
                            visibility="secret", source=ev["source"])
    # 역사가 갈라졌거나 정해진 사건이 끝난 뒤에는 AI 역사 연출가가 빈자리를 채운다
    from engine import director
    director.tick(world, day)
