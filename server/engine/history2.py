"""큰 역사 이어 붙이기: 185년 봄 ~ 192년.

3단계와 같은 방식의 조건부 사건이다 (가장 이른 날 + 기다리는 기간 + 조건). 조건이 끝내 맞지 않으면 불발되고,
다른 갈래가 일어나기도 한다. 정사와 연의를 섞되, 출처는 내부 기록에만 둔다.

갈래 예
- 관우가 살아서 연합군에 있으면 화웅은 사수관에서 관우에게 목이 떨어지고(연의), 아니면 양인에서 손견에게 죽는다(정사).
- 초선이 살아 있고 성인이면 왕윤의 연환계로 동탁이 죽고(연의), 아니면 여포와 동탁의 틈을 왕윤이 파고든다(정사).
- 날짜는 정사(후한서·삼국지)를 따랐다. 기록마다 다른 것(손견의 죽음 등)은 note에 적었다.
"""

from engine import offices as OF
from engine.history import K, alive, at, fired, move, kill, sec, make_army, army_of_key, E


# ------------------------------------------------------------ 준비: 새 인물

def ensure_figures(world):
    """예전 저장 파일에도 185년 이후 사건에 필요한 인물을 넣는다. 초선의 태어난 해(추정)도 맞춘다."""
    if world.flags.get("fig189"):
        return
    world.flags["fig189"] = True
    from data.historical import HISTORICAL_FIGURES
    from engine.creation import spawn_historical
    # 1·2단계 무렵의 저장 파일에는 3단계 역사 인물도 없다. 빠진 인물은 모두 넣는다 (184년 기준 자리에)
    missing = [h for h in HISTORICAL_FIGURES if not K(world, h["key"])]
    if missing:
        spawn_historical(world, missing)
    from engine import calendar
    dc = K(world, "diaochan")
    if dc and dc["alive"] and world.date < calendar.to_ord(189, 1, 1) and dc["birth"] > calendar.to_ord(173, 12, 30):
        dc["birth"] = calendar.to_ord(173, 6, 1)  # 기록에 없는 추정값. 연환계(192) 때 성인이 되도록 맞춤


def _army_named(world, name):
    return next((a for a in world.armies if a["alive"] and a["name"] == name), None)


def _office(world, key, pos, where, title=None, appointer="조정", legal=None, note=""):
    ch = K(world, key)
    if ch and ch["alive"]:
        OF.appoint(world, ch["id"], pos, where, appointer=appointer, legal=legal, note=note, quiet=True, title=title)


def _player_in(world, army):
    p = world.player
    return army and p.get("army") == army["id"]


# ------------------------------------------------------------ 185~188

def _zhangwen_west(world):
    _office(world, "zhangwen", "janggun", "천하", title="거기장군")
    _office(world, "dongzhuo", "janggun", "천하", title="파로장군")
    a = make_army(world, "zhangwen", "장온의 관군", "관군", "upung", 30000, recruiting=True, training=55, morale=55)
    move(world, "dongzhuo", "upung")
    move(world, "sunjian", "upung")
    if K(world, "sunjian") and K(world, "sunjian")["alive"]:
        world.flags["sunjian_westcamp"] = True
    return ("사공 장온이 거기장군이 되어 서량의 변장·한수를 치러 나섰다. 동탁이 파로장군으로 따르고, 손견이 군사에 참여했다. "
            "장안 서쪽 우부풍에서 군사를 모은다고 한다.",
            "서량 오랑캐가 장안을 노린다는데, 조정은 늙은 대신에게 군을 맡겼다더라.")


def _meiyang(world):
    sec(world, ["upung", "gyeongjo", "jwapung"], 10)
    sec(world, ["geumseong", "hanyang"], -5)
    sj = "" if not alive(world, "sunjian") else " 손견은 장온에게, 군령을 우습게 아는 동탁을 베어야 한다고 귀엣말했으나 장온은 듣지 않았다고 한다."
    return ("미양에서 변장·한수의 무리가 밤에 떨어진 별똥별에 놀라 흩어지자, 동탁 등이 쫓아가 크게 깨뜨렸다. 반란군은 금성으로 물러났다." + sj,
            "하늘에서 불덩이가 떨어져 서량 오랑캐가 혼비백산했다더라.")


def _zhangwen_taewi(world):
    _office(world, "zhangwen", "taewi", "천하")
    a = _army_named(world, "장온의 관군")
    if a:
        from engine import military as M
        M.disband(world, a, "서쪽 원정이 끝남")
    move(world, "zhangwen", "hanam")
    move(world, "sunjian", "hanam")
    return ("장온이 돌아와 태위가 되었다. 서량은 아직 평정되지 않았지만, 조정은 군을 거두었다.",
            "서쪽 싸움은 흐지부지 끝났다더라.")


def _zhangchun(world):
    sec(world, ["eoyang", "ubukpyeong", "yoseo", "gwangyang"], -20)
    sec(world, ["takgun", "sanggok"], -8)
    from engine import military as M
    lead = K(world, "gongsunzan")
    reb = M.new_army(world, "장순·장거의 반란군", "장순 반란군", None, "eoyang", 25000, training=40, morale=65, legal="비공식")
    if lead and lead["alive"]:
        _office(world, "gongsunzan", "gidoui", "천하", title="기도위")
        make_army(world, "gongsunzan", "공손찬의 백마 기병", "관군", "yoseo", 3000, recruiting=True, training=70, morale=70,
                  route=[{"date": world.date + 15, "dest": "eoyang"}])
    return ("어양의 장순과 장거가 오환의 구력거와 손잡고 반란을 일으켰다. 장거는 스스로 천자라 칭하고, 장순은 미천장군이라 칭했다. "
            "유주와 기주 북쪽이 들끓는다. 공손찬이 흰 말 탄 기병을 이끌고 토벌에 나섰다.",
            "오환이 장성을 넘어 탁군까지 내려온다더라.")


def _quxing(world):
    _office(world, "sunjian", "taesu", "jangsa", appointer="조정")
    move(world, "sunjian", "jangsa")
    sec(world, ["jangsa"], 15)
    return ("장사의 구성이 무리 만여 명을 모아 스스로 장군이라 칭하고 성읍을 쳤다. 조정이 손견을 장사태수로 삼으니, "
            "손견은 부임한 지 한 달 남짓에 구성을 깨뜨리고 그 무리를 평정했다. 이 공으로 오정후에 봉해졌다.",
            "장사에 범 같은 태수가 왔다더라.")


def _zhoumu(world):
    _office(world, "liuyan", "jumok", "익주", note="188년 유언의 건의로 주목 제도가 생김")
    move(world, "liuyan", "gwanghan")
    _office(world, "liuyu", "jumok", "유주")
    move(world, "liuyu", "gwangyang")
    _office(world, "taoqian", "jasa", "서주")
    move(world, "taoqian", "donghae")
    _office(world, "dingyuan", "jasa", "병주")
    move(world, "dingyuan", "taewon")
    lb = K(world, "lvbu")
    if lb and lb["alive"] and not lb.get("army"):
        move(world, "lvbu", "taewon")
        lb["occupation"] = "병주자사 정원의 주부"
    return ("유언의 건의로 자사를 주목(州牧)으로 고쳐, 한 주의 군사와 행정을 모두 맡기게 되었다. 유언은 익주목, 종정 유우는 유주목이 되었다. "
            "병주자사 정원은 여포를 주부로 삼아 곁에 두었다고 한다.",
            "주목이란 한 주의 왕이나 다름없다더라. 천하가 쪼개질 징조라고 수군대는 이도 있다.")


def _baibo(world):
    sec(world, ["seoha", "taewon", "hedong", "sanggun"], -20)
    from engine import military as M
    M.new_army(world, "백파적", "백파적", None, "seoha", 30000, training=30, morale=60, legal="비공식")
    return ("황건의 남은 무리 곽태 등이 서하 백파곡에서 일어나 태원과 하동을 휩쓸었다. 사람들은 이들을 백파적이라 부른다.",
            "백파적이 십만이라 하동 사람들이 다 짐을 싼다더라.")


def _yellow_again(world):
    sec(world, ["bukhae", "jenam", "nagan", "pyeongwon", "taesan", "yeonam"], -15)
    from engine import military as M
    M.new_army(world, "청주의 황건", "황건", None, "bukhae", 60000, training=25, morale=55, legal="비공식")
    return ("청주와 서주, 여남 갈피에서 황건의 남은 무리가 다시 일어났다. 누런 두건이 또 보인다.",
            "장각이 죽은 줄 알았더니 다시 살아났다는 말까지 돈다.")


def _xiyuan(world):
    _office(world, "jianshuo", "gyowi", "궁중", title="서원 상군교위", appointer="황제")
    _office(world, "yuanshao", "gyowi", "궁중", title="서원 중군교위", appointer="황제")
    _office(world, "caocao", "gyowi", "궁중", title="서원 전군교위", appointer="황제")
    for k in ("yuanshao", "caocao"):
        move(world, k, "hanam")
    return ("천자가 서원에 여덟 교위를 두어 금군을 맡겼다. 소황문 건석이 상군교위로 으뜸이 되어 대장군 하진까지 거느리게 했고, "
            "원소는 중군교위, 조조는 전군교위가 되었다.",
            "환관이 대장군 위에 섰다더라. 하진의 속이 편할 리 없다.")


# ------------------------------------------------------------ 189

def _lingdi_death(world):
    kill(world, "lingdi", "가덕전에서 붕어했다")
    _office(world, "liubian", "emperor", "천하", appointer="세습")
    lbn = K(world, "liubian")
    if lbn:
        lbn["title"] = "천자"
    js = K(world, "jianshuo")
    extra = ""
    if js and js["alive"] and alive(world, "hejin"):
        kill(world, "jianshuo", "하진을 죽이려다 들켜 하진에게 죽었다")
        extra = " 건석이 하진을 죽이고 진류왕을 세우려 꾀했으나, 일이 새어 오히려 하진에게 죽었다."
    sec(world, ["hanam"], -10)
    return ("영제가 가덕전에서 붕어했다. 황자 유변이 즉위하고, 하태후가 조정에 나왔다. 대장군 하진이 정사를 쥐었다." + extra,
            "황제께서 돌아가셨는데 궁 안이 피바람 직전이라더라.")


def _dingyuan_called(world):
    move(world, "dingyuan", "hanam")
    lb = K(world, "lvbu")
    if lb and lb["alive"] and not lb.get("army"):
        move(world, "lvbu", "hanam")
    move(world, "dongzhuo", "hongnong")
    return ("대장군 하진이 환관을 없애려고 사방의 장수를 불러들였다. 병주의 정원이 맹진을 불태우며 다가오고, 동탁도 군사를 이끌고 낙양으로 오고 있다.",
            "변방 군대가 도성으로 몰려온다더라. 조정의 일을 칼로 풀려 한다니 끝이 좋을 리 없다.")


def _hejin_death(world):
    kill(world, "hejin", "궁에 들어갔다가 장양·단규 등에게 죽었다")
    killed_rang = alive(world, "zhangrang")
    kill(world, "zhangrang", "황제를 끌고 달아나다가 강에 몸을 던져 죽었다")
    sec(world, ["hanam"], -25)
    for k in ("yuanshao", "yuanshu"):
        move(world, k, "hanam")
    text = ("하진이 장락궁에 들어갔다가 가덕전 문 앞에서 장양·단규 등에게 목이 베였다. 원소와 원술이 군사를 이끌고 궁에 쳐들어가 "
            "환관을 보이는 대로 죽이니, 수염이 없어 환관으로 몰려 죽은 사람까지 이천이 넘었다.")
    if killed_rang:
        text += " 장양은 소제와 진류왕을 끌고 북망산으로 달아나다가, 쫓기자 강물에 몸을 던졌다."
    return (text, "궁 안이 피바다가 되었다더라. 수염 없는 사내는 바지를 내려 보여야 살았다고.")


def _dongzhuo_luoyang(world):
    from engine import military as M
    dz = K(world, "dongzhuo")
    move(world, "dongzhuo", "hanam", 0)
    a = army_of_key(world, "dongzhuo")
    if not a or not a["alive"]:
        a = make_army(world, "dongzhuo", "동탁군", "동탁군", "hanam", 30000, training=70, morale=70, recruiting=True)
    else:
        a["name"], a["faction"], a["location"] = "동탁군", "동탁군", "hanam"
    _office(world, "dongzhuo", "sagong", "천하", appointer="동탁 스스로 조정을 움직임")
    for k in ("lijue", "guosi", "xurong", "huaxiong", "liru"):
        move(world, k, "hanam")
        c = K(world, k)
        if c and c["alive"]:
            c["faction"] = "동탁군"
    dz["faction"] = "동탁군"
    lb = K(world, "lvbu")
    text = "동탁이 북망산에서 소제를 맞아 낙양으로 들어왔다. 하진과 하묘의 군사를 모두 거두어 도성의 병권을 손에 넣었다."
    if lb and lb["alive"] and alive(world, "dingyuan"):
        kill(world, "dingyuan", "주부 여포에게 죽었다")
        lb["faction"] = "동탁군"
        _office(world, "lvbu", "gidoui", "천하", appointer="동탁")
        move(world, "lvbu", "hanam", 0)
        # 정사: 동탁이 여포를 꾀어 정원을 죽이게 함. 적토마와 이숙의 설득은 연의의 이야기
        text += " 병주의 정원은 주부 여포에게 목이 떨어졌다. 동탁이 보낸 적토마와 금은보화에 마음이 흔들렸다고들 한다. 여포는 그 머리를 들고 동탁에게 가 의붓아들이 되었다."
    return (text, "서량의 늑대가 도성에 들어왔다더라. 여포라는 자는 제 주인의 목을 베어 바쳤다고.")


def _deposition(world):
    lbn = K(world, "liubian")
    if lbn and lbn["alive"]:
        OF.dismiss(world, lbn["id"], "폐위되어 홍농왕이 됨", quiet=True)
        lbn["title"] = "홍농왕"
    _office(world, "liuxie", "emperor", "천하", appointer="동탁의 옹립")
    lx = K(world, "liuxie")
    if lx:
        lx["title"] = "천자"
    kill(world, "empress_he", "동탁에게 핍박받다 독살되었다")
    _office(world, "dongzhuo", "sangguk", "천하", appointer="동탁 스스로")
    text = ("동탁이 여러 신하를 모아 놓고 소제를 폐해 홍농왕으로 삼고, 아홉 살 진류왕 유협을 천자로 세웠다. 하태후는 곧 독살되었다. "
            "동탁은 스스로 상국이 되어 칼을 차고 신을 신은 채 전각에 올랐다.")
    if alive(world, "yuanshao"):
        move(world, "yuanshao", "balhae")
        _office(world, "yuanshao", "taesu", "balhae", appointer="동탁(달래려고 내림)")
        text += " 이를 반대하던 원소는 칼을 비껴 들고 나가 기주로 달아났다. 동탁은 그를 달래려 발해태수로 삼았다."
    if alive(world, "yuanshu"):
        move(world, "yuanshu", "namyang")
    if alive(world, "caiyong"):
        _office(world, "caiyong", "sijung", "궁중", appointer="동탁")
        move(world, "caiyong", "hanam")
        text += " 동탁은 귀양 가 있던 대학자 채옹을 억지로 불러 올렸다."
    _office(world, "hanfu", "jumok", "기주", appointer="동탁")
    move(world, "hanfu", "wigun")
    _office(world, "zhangmiao", "taesu", "jinryu", appointer="동탁")
    move(world, "zhangmiao", "jinryu")
    _office(world, "kongrong", "guksang", "bukhae", appointer="동탁")
    move(world, "kongrong", "bukhae")
    return (text, "천자를 갈아 치웠다더라. 도성 사람들은 밤에 문을 걸어 잠근다.")


def _caocao_flee(world):
    cc = K(world, "caocao")
    if cc.get("office"):
        OF.dismiss(world, cc["id"], "동탁을 피해 달아남", quiet=True)
    move(world, "caocao", "jinryu", 0)
    cc["faction"] = "관동군"
    a = make_army(world, "caocao", "조조의 의병", "관동군", "jinryu", 5000, recruiting=True, training=40, morale=70, legal="비공식")
    if alive(world, "chengong"):
        cg = K(world, "chengong")
        text = ("조조가 동탁의 벼슬을 마다하고 이름을 바꾸어 동쪽으로 달아났다. 중모현에서 붙잡혔으나, 현령 진궁이 그 뜻을 알아보고 벼슬을 버린 채 함께 달아났다. "
                "도중에 아버지의 벗 여백사의 집에 들렀다가, 칼 가는 소리를 오해해 그 식구를 모두 베었다는 말이 뒤따랐다. "
                "조조는 진류 기오에서 가산을 털어 의병을 일으켰다.")
        cg["faction"] = "관동군"
        move(world, "chengong", "jinryu", 0)
        world.log_event("history_note", [cc["id"]], ["여백사 일가 사건과 진궁의 동행은 연의의 이야기다"], visibility="secret", source="연의")
    else:
        text = ("조조가 동탁의 벼슬을 마다하고 이름을 바꾸어 동쪽으로 달아났다. 중모현에서 붙잡혔으나 공조가 알아보고 풀어 주었다. "
                "조조는 진류 기오에서 가산을 털어 의병을 일으켰다.")
    text += " 의병을 모은다는 방이 진류에 나붙었다."
    return (text, "조조가 칼로 동탁을 찌르려다 들켜 달아났다더라. 칠성보도를 바치는 척했다나.")


# ------------------------------------------------------------ 190~192

def _coalition(world):
    from engine import military as M
    world.flags["coalition"] = True
    for k, name, reg, n in (("yuanshao", "원소의 관동군", "hanae", 30000), ("yuanshu", "원술의 관동군", "namyang", 20000),
                            ("zhangmiao", "산조의 관동군", "jinryu", 25000), ("hanfu", "한복의 관동군", "wigun", 15000)):
        c = K(world, k)
        if c and c["alive"]:
            c["faction"] = "관동군"
            make_army(world, k, name, "관동군", reg, n, recruiting=(k == "yuanshao"), training=45, morale=60)
    _office(world, "yuanshao", "janggun", "천하", title="행거기장군(맹주)", appointer="관동 제후의 추대", legal="임시")
    _office(world, "caocao", "janggun", "천하", title="행분무장군", appointer="원소", legal="임시")
    for k in ("baoxin",):
        c = K(world, k)
        if c and c["alive"]:
            c["faction"] = "관동군"
            move(world, k, "jinryu")
    text = ("관동의 주목·태수들이 함께 군사를 일으켜 동탁을 치기로 했다. 원소가 맹주가 되어 하내에 머물고, 장막·유대·교모·포신과 조조는 산조에, "
            "원술은 남양 노양에, 한복은 업에 진을 쳤다. 수십만이라 일컫는다.")
    if alive(world, "sunjian"):
        K(world, "sunjian")["faction"] = "관동군"
        make_army(world, "sunjian", "손견의 군", "관동군", "jangsa", 10000, recruiting=True, training=65, morale=75,
                  route=[{"date": world.date + 20, "dest": "namyang"}])
        _office(world, "sunjian", "janggun", "천하", title="행파로장군", appointer="원술의 표주", legal="임시")
        text += " 장사태수 손견도 북쪽으로 올라오며, 길에서 형주자사 왕예와 남양태수 장자를 베었다."
    trio = all(alive(world, k) for k in ("liubei", "guanyu", "zhangfei"))
    if trio and alive(world, "gongsunzan"):
        for k in ("liubei", "guanyu", "zhangfei"):
            c = K(world, k)
            if not c.get("army"):
                move(world, k, "jinryu")
                c["faction"] = "관동군"
        world.flags["trio_coalition"] = True
        text += " 연의에 따르면, 북평의 공손찬과 함께 유비·관우·장비 삼형제도 연합군에 이름을 올렸다."
    return (text, "열여덟 제후가 들고일어났다더라. 이제 동탁의 목은 시간문제라고들 한다.")


def _hongnong_poison(world):
    kill(world, "liubian", "이유가 올린 독주를 마시고 죽었다")
    return ("폐위된 홍농왕 유변이 동탁이 보낸 낭중령 이유의 독주를 마시고 죽었다. 열다섯이었다.",
            "폐위된 어린 황제가 독살되었다더라.")


def _changan_move(world):
    lx = K(world, "liuxie")
    if lx and lx["alive"]:
        move(world, "liuxie", "gyeongjo")
    sec(world, ["hanam"], -40)
    world.regions["hanam"]["prosperity"] = max(10, world.regions["hanam"].get("prosperity", 80) - 50)
    from engine import economy
    economy._shock(world, "hanam", "grain", 2.5)
    for c in world.characters.values():
        if c["alive"] and not c.get("historical") and c.get("location") == "hanam" and c["id"] != world.player_id \
                and not c.get("family", {}).get("of_player") and world.rng.random() < 0.6:  # 주인공의 식구는 주인공과 함께 정한다
            c["location"] = "gyeongjo"
    # 낙양에 사는 주인공: 끌려갈지·숨을지·달아날지 고르는 장면 (forced.py)
    from engine import forced
    forced.maybe_start(world)
    return ("동탁이 천자를 끼고 장안으로 도읍을 옮겼다. 낙양의 백성 수백만을 강제로 서쪽으로 몰아갔고, 길에서 쓰러져 죽은 이가 헤아릴 수 없었다. "
            "떠나며 궁궐과 종묘, 관청과 민가에 모두 불을 질러 이백 리 안에 닭 우는 소리조차 끊겼다. 여포는 황제와 공경의 무덤을 파헤쳐 보물을 거두었다.",
            "낙양이 잿더미가 되었다더라. 불길이 사흘 밤낮 꺼지지 않았다고.")


def _bianshui(world):
    from engine import military as M
    cca = army_of_key(world, "caocao")
    xr = K(world, "xurong")
    if cca and cca["alive"] and _player_in(world, cca) and xr and xr["alive"]:
        cca["location"] = "hanam"
        foe = make_army(world, "xurong", "서영의 군", "동탁군", "hanam", 20000, training=75, morale=75)
        world.pending_battle = {"a": cca["id"], "b": foe["id"], "hook": "bianshui"}
        return ("산조의 제후들이 날마다 술자리만 벌이자, 조조가 홀로 군사를 이끌고 서쪽으로 나아갔다. 형양 변수에서 동탁의 장수 서영의 군과 마주쳤다.",
                "조조 혼자 동탁을 치러 갔다더라.")
    if cca and cca["alive"]:
        cca["troops"] = max(300, int(cca["troops"] * 0.25))
        cca["morale"] = 30
    return ("산조의 제후들이 날마다 술자리만 벌이자, 조조가 홀로 서쪽으로 나아갔다가 형양 변수에서 서영에게 크게 졌다. "
            "화살에 맞고 말을 잃은 조조에게 사촌 아우 조홍이 자기 말을 내주며 '천하에 홍은 없어도 되지만 공은 없어서는 안 됩니다' 했다고 한다.",
            "조조가 죽었다는 말이 돌았는데 살아 돌아왔다더라.")


def _huaxiong_yanyi(world):
    kill(world, "huaxiong", "사수관 앞에서 관우에게 목이 떨어졌다")
    gy = K(world, "guanyu")
    world.flags.setdefault("fame", {}).setdefault("jinryu", 0)
    world.flags["fame"]["jinryu"] += 10
    return ("사수관의 화웅이 연합군의 장수를 잇달아 베어 넘기자 제후들이 낯빛을 잃었다. 그때 공손찬 곁에 서 있던 붉은 얼굴의 마궁수가 나섰다. "
            "조조가 데운 술 한 잔을 따라 주었으나 그는 다녀와서 마시겠다며 말에 올랐다. 북소리가 채 그치기도 전에 그는 화웅의 머리를 들고 돌아왔고, 술은 아직 식지 않았다.",
            "이름도 없던 마궁수 하나가 화웅을 단칼에 베었다더라. 붉은 얼굴에 수염이 길다나.")


def _huaxiong_sunjian(world):
    kill(world, "huaxiong", "양인 싸움에서 손견에게 죽었다")
    return ("손견이 양인에서 동탁의 군사를 크게 깨뜨리고 도독 화웅을 베었다.",
            "강동의 범이 서량 놈들을 찢어발겼다더라.")


def _hulao(world):
    for k in ("liubei", "guanyu", "zhangfei"):
        world.flags.setdefault("fame", {}).setdefault("jinryu", 0)
    world.flags["fame"]["jinryu"] += 10
    return ("호뢰관 앞에서 여포가 적토마를 타고 방천화극을 휘두르자 연합군의 장수들이 추풍낙엽처럼 쓰러졌다. 장비가 고리눈을 부릅뜨고 뛰쳐나가 수십 합을 겨루고, "
            "관우가 청룡도를 들고, 유비가 쌍고검을 뽑아 셋이 함께 에워싸니 여포도 끝내 말머리를 돌렸다.",
            "삼형제가 여포 하나를 이기지 못했다더라. 아니, 여포가 셋을 못 당해 달아났다더라.")


def _sunjian_luoyang(world):
    move(world, "sunjian", "hanam")
    a = army_of_key(world, "sunjian")
    if a and a["alive"]:
        a["location"] = "hanam"
    dz = army_of_key(world, "dongzhuo")
    if dz and dz["alive"]:
        dz["location"] = "gyeongjo"
    move(world, "dongzhuo", "gyeongjo")
    world.flags["imperial_seal"] = "sunjian"
    return ("손견이 동탁을 쫓아 불타 버린 낙양에 맨 먼저 들어갔다. 파헤쳐진 능묘를 메우고 종묘를 쓸었다. "
            "성 남쪽 견관정의 우물에서 오색 기운이 올라 사람을 시켜 건져 보니, 궁녀의 시신이 품은 상자 속에 '수명어천 기수영창'이 새겨진 옥새가 있었다고 한다.",
            "손견이 전국옥새를 몰래 감추었다더라.")


def _dongzhuo_changan(world):
    _office(world, "dongzhuo", "taesa", "천하", appointer="동탁 스스로")
    move(world, "dongzhuo", "gyeongjo")
    return ("동탁이 장안으로 돌아와 스스로 태사라 칭하고, 미현에 성을 쌓아 삼십 년 먹을 곡식을 쌓았다. '일이 되면 천하를 차지하고, 안 되면 여기서 늙어 죽으면 된다'고 했다 한다.",
            "동탁이 미오라는 성에 금은을 산처럼 쌓았다더라.")


def _coalition_break(world):
    from engine import military as M
    for name in ("산조의 관동군", "한복의 관동군"):
        a = _army_named(world, name)
        if a:
            M.disband(world, a, "연합군이 흩어짐")
    world.flags["coalition"] = False
    text = "산조의 곡식이 떨어지자 제후들은 흩어졌다. 연주자사 유대는 동군태수 교모와 다투다 그를 죽였다. 동탁을 치자던 맹세는 서로를 치는 칼이 되었다."
    # 유비 삼형제가 193년까지 진류에 그대로 머물던 것: 연합이 흩어지면 옛 벗 공손찬에게 돌아가 평원으로 간다
    trio = [k for k in ("liubei", "guanyu", "zhangfei", "jianyong") if alive(world, k)]
    if alive(world, "liubei", "gongsunzan") and K(world, "liubei").get("location") != "pyeongwon":
        from engine.history3 import _fac, _relocate, _set_faction
        a = army_of_key(world, "liubei")
        if a and a["alive"] and a["commander"] == K(world, "liubei")["id"]:
            _set_faction(world, a, "공손찬군")
            _relocate(world, a, "pyeongwon")  # 플레이어가 그 군에 있으면 함께 간다
        _fac(world, "공손찬군", *trio, to="pyeongwon")
        text += " 유비 삼형제는 옛 동문 공손찬에게로 돌아갔고, 공손찬은 유비를 평원에 두어 원소를 막게 했다."
    return (text, "제후들이 동탁은 안 치고 저희끼리 땅을 다툰다더라.")


def _yuanshao_jizhou(world):
    hf = K(world, "hanfu")
    if hf and hf.get("office"):
        OF.dismiss(world, hf["id"], "원소에게 기주를 넘김", quiet=True)
    _office(world, "yuanshao", "jumok", "기주", appointer="한복의 양위")
    move(world, "yuanshao", "wigun")
    a = army_of_key(world, "yuanshao")
    if a and a["alive"]:
        a["route"] = [{"date": world.date, "dest": "wigun"}]
    return ("원소가 공손찬의 남하를 핑계로 한복을 을러, 끝내 기주를 넘겨받았다. 원소는 기주목이 되어 업에 들어앉았다. 한복은 두려움에 떨다 장막에게 몸을 의탁했다.",
            "원소가 피 한 방울 안 흘리고 기주를 삼켰다더라.")


def _sunjian_death(world):
    kill(world, "sunjian", "현산에서 황조의 군사에게 죽었다")
    a = army_of_key(world, "sunjian")
    if a:
        a["name"] = "손견의 남은 군사"
        a["commander"] = None
    sc = K(world, "sunce")
    if sc and sc["alive"]:
        sc["occupation"] = "손견의 맏아들"
    from engine.history3 import add_feud
    for fac in ("손책군", "손권군"):  # 아버지를 죽인 황조: 황조가 살아 있는 동안 손씨는 그를 품은 유표와 화친하지 않는다
        add_feud(world, fac, "유표군", "huangzu")
    world.log_event("history_note", [], ["손견이 죽은 해는 191년·192년 설이 갈린다. 연의는 돌에 맞아 죽었다고 한다"], visibility="secret", source="정사+연의")
    return ("원술의 명으로 형주의 유표를 치던 손견이 양양 현산에서 혼자 말을 달리다 황조의 군사가 쏜 화살에 맞아 죽었다. 서른일곱이었다. "
            "열일곱 맏아들 손책이 아버지의 영구를 모시고 돌아갔다.",
            "강동의 범이 현산에서 돌에 맞아 죽었다더라.")


def _lianhuan_ok(world):
    dc = K(world, "diaochan")
    from engine import life
    return bool(dc and dc["alive"] and life.adult(world, dc) and world.age_of(dc["id"]) >= 18)


def _dongzhuo_slain(world, lianhuan):
    kill(world, "dongzhuo", "미앙궁 북액문에서 여포의 창에 죽었다")
    _office(world, "lvbu", "janggun", "천하", title="분무장군 온후", appointer="왕윤의 조정")
    _office(world, "wangyun", "sado", "천하")
    for k in ("lvbu", "wangyun"):
        c = K(world, k)
        if c:
            c["faction"] = "장안 조정"
    a = army_of_key(world, "dongzhuo")
    if a:
        a["name"] = "동탁의 남은 군사"
        a["commander"] = None
    cy = K(world, "caiyong")
    extra = ""
    if cy and cy["alive"]:
        kill(world, "caiyong", "동탁의 죽음에 탄식한 죄로 옥에 갇혀 죽었다")
        extra = " 동탁의 죽음을 듣고 탄식한 채옹은 왕윤의 노여움을 사 옥에서 죽었다."
    if lianhuan:
        dc = K(world, "diaochan")
        dc["location"] = "gyeongjo"
        text = ("사도 왕윤이 집안의 가기 초선을 여포에게 주기로 약조하고는, 다시 동탁에게 바쳤다. 여포와 동탁 사이가 갈라지자 왕윤이 여포를 설득했다. "
                "천자의 병이 나은 것을 하례하러 동탁이 수레를 타고 입궁하던 날, 북액문에서 이숙이 창을 내지르고 여포가 '조서가 있다!' 외치며 그의 목을 찔렀다.")
    else:
        text = ("동탁이 사소한 일로 성이 나 여포에게 수극을 던진 뒤로 여포는 앙심을 품고 있었다. 사도 왕윤이 그 틈을 파고들어 여포를 끌어들였다. "
                "천자의 병이 나은 것을 하례하러 동탁이 입궁하던 날, 북액문에서 여포가 '조서가 있다!' 외치며 그의 목을 찔렀다.")
    text += " 장안 사람들은 길에서 춤을 추었고, 저잣거리에 내던져진 동탁의 배꼽에 심지를 꽂으니 기름이 많아 며칠을 탔다고 한다." + extra
    return (text, "동탁이 죽었다! 장안 사람들이 옷과 패물을 팔아 술과 고기를 샀다더라.")


def _lianhuan(world):
    return _dongzhuo_slain(world, True)


def _dongzhuo_slain_shi(world):
    return _dongzhuo_slain(world, False)


def _lijue_changan(world):
    kill(world, "wangyun", "이각·곽사가 장안을 함락하자 죽임을 당했다")
    lb = K(world, "lvbu")
    if lb and lb["alive"]:
        if lb.get("office"):
            OF.dismiss(world, lb["id"], "장안을 잃고 달아남", quiet=True)
        move(world, "lvbu", "namyang")
        lb["faction"] = None
    a = _army_named(world, "동탁의 남은 군사")
    if a:
        a["name"] = "이각·곽사의 군"
        lj = K(world, "lijue")
        a["commander"] = lj["id"] if lj and lj["alive"] else None
        a["location"] = "gyeongjo"
    jx = " 동탁의 장수들이 흩어지려 할 때, 가후가 '여기서 흩어지면 정장 하나가 와도 붙잡힌다'며 장안을 치자고 부추겼다." if alive(world, "jiaxu") else ""
    sec(world, ["gyeongjo", "jwapung", "upung"], -30)
    return ("동탁의 옛 부장 이각과 곽사가 무리를 모아 장안을 에워쌌다." + jx +
            " 여드레 만에 성이 떨어지니 사도 왕윤은 죽고, 여포는 몇백 기를 이끌고 무관을 빠져나가 남양의 원술에게로 달아났다. 장안은 다시 늑대들의 손에 들어갔다.",
            "동탁이 죽고 나니 더한 놈들이 왔다더라.")


def _caocao_yanzhou(world):
    _office(world, "caocao", "jumok", "연주", appointer="연주 관리들의 추대(포신 등)", legal="임시")
    move(world, "caocao", "dongpyeong")
    a = army_of_key(world, "caocao")
    yt = _army_named(world, "청주의 황건")
    extra = ""
    if yt:
        yt["alive"] = False
    if a and a["alive"]:
        a["troops"] += 30000
        a["name"] = "조조의 군(청주병)"
        a["location"] = "dongpyeong"
        a["recruiting"] = True
    bx = K(world, "baoxin")
    if bx and bx["alive"]:
        kill(world, "baoxin", "수장에서 황건과 싸우다 전사했다")
        extra = " 제북상 포신은 수장 싸움에서 조조를 구하다 전사했다. 시신조차 찾지 못해, 조조는 나무로 포신의 모습을 깎아 놓고 울었다."
    sec(world, ["dongpyeong", "imseong", "jebuk", "taesan"], 15)
    return ("청주의 황건 백만이 연주로 쏟아져 들어와 연주자사 유대를 죽였다. 연주의 관리들이 조조를 맞아 연주목으로 삼았다. "
            "조조는 겨울까지 황건을 쫓아 제북에서 항복을 받으니, 군사 삼십만에 남녀 백만이었다. 그 날랜 자를 가려 '청주병'이라 불렀다." + extra,
            "조조가 황건 백만을 삼켰다더라. 이제 연주는 조조의 것이다.")


# ------------------------------------------------------------ 사건표

EVENTS2 = [
    E("zhangwen_west", (185, 8, 1), 60, "upung", "정사", lambda w: fired(w, "liangzhou") and alive(w, "zhangwen"), _zhangwen_west),
    E("meiyang", (185, 11, 1), 60, "upung", "정사", lambda w: fired(w, "zhangwen_west") and alive(w, "dongzhuo"), _meiyang),
    E("zhangwen_taewi", (186, 2, 1), 60, "hanam", "정사", lambda w: fired(w, "zhangwen_west") and alive(w, "zhangwen"), _zhangwen_taewi),
    E("zhangchun", (187, 6, 1), 60, "eoyang", "정사", lambda w: True, _zhangchun),
    E("quxing", (187, 10, 1), 60, "jangsa", "정사", lambda w: alive(w, "sunjian"), _quxing),
    E("zhoumu", (188, 3, 1), 60, "hanam", "정사", lambda w: alive(w, "liuyan"), _zhoumu),
    E("baibo", (188, 2, 1), 60, "seoha", "정사", lambda w: True, _baibo),
    E("yellow_again", (188, 6, 1), 60, "bukhae", "정사", lambda w: True, _yellow_again),
    E("xiyuan", (188, 8, 1), 60, "hanam", "정사", lambda w: alive(w, "lingdi") and alive(w, "jianshuo"), _xiyuan),
    E("lingdi_death", (189, 4, 11), 10, "hanam", "정사", lambda w: alive(w, "lingdi"), _lingdi_death),
    E("dingyuan_called", (189, 6, 1), 60, "hanam", "정사", lambda w: fired(w, "lingdi_death") and alive(w, "hejin"), _dingyuan_called),
    E("hejin_death", (189, 8, 25), 30, "hanam", "정사+연의",
      lambda w: fired(w, "lingdi_death") and alive(w, "hejin") and alive(w, "zhangrang"), _hejin_death),
    E("dongzhuo_luoyang", (189, 8, 27), 30, "hanam", "정사+연의", lambda w: fired(w, "hejin_death") and alive(w, "dongzhuo") and not alive(w, "hejin"), _dongzhuo_luoyang),
    E("deposition", (189, 9, 1), 30, "hanam", "정사", lambda w: fired(w, "dongzhuo_luoyang") and alive(w, "liuxie"), _deposition),
    E("caocao_flee", (189, 10, 1), 60, "jinryu", "정사+연의", lambda w: fired(w, "dongzhuo_luoyang") and alive(w, "caocao"), _caocao_flee),
    E("coalition", (190, 1, 1), 60, "jinryu", "정사+연의", lambda w: fired(w, "deposition") and alive(w, "dongzhuo") and alive(w, "yuanshao"), _coalition),
    E("hongnong_poison", (190, 1, 15), 30, "hanam", "정사", lambda w: fired(w, "coalition") and alive(w, "liubian"), _hongnong_poison),
    E("changan_move", (190, 2, 15), 40, "hanam", "정사", lambda w: fired(w, "coalition") and alive(w, "dongzhuo"), _changan_move),
    E("bianshui", (190, 3, 10), 40, "hanam", "정사", lambda w: fired(w, "coalition") and alive(w, "caocao") and alive(w, "dongzhuo"), _bianshui),
    E("huaxiong_yanyi", (190, 4, 1), 40, "jinryu", "연의",
      lambda w: w.flags.get("trio_coalition") and alive(w, "guanyu", "huaxiong"), _huaxiong_yanyi),
    E("hulao", (190, 5, 1), 40, "jinryu", "연의",
      lambda w: w.flags.get("trio_coalition") and alive(w, "liubei", "guanyu", "zhangfei", "lvbu"), _hulao),
    E("huaxiong_sunjian", (191, 2, 1), 60, "namyang", "정사",
      lambda w: not fired(w, "huaxiong_yanyi") and alive(w, "sunjian", "huaxiong") and fired(w, "coalition"), _huaxiong_sunjian),
    E("sunjian_luoyang", (191, 4, 1), 60, "hanam", "정사+연의", lambda w: fired(w, "changan_move") and alive(w, "sunjian"), _sunjian_luoyang),
    E("dongzhuo_changan", (191, 4, 15), 60, "gyeongjo", "정사", lambda w: fired(w, "changan_move") and alive(w, "dongzhuo"), _dongzhuo_changan),
    E("coalition_break", (191, 5, 1), 60, "jinryu", "정사", lambda w: fired(w, "coalition"), _coalition_break),
    E("yuanshao_jizhou", (191, 7, 1), 60, "wigun", "정사", lambda w: alive(w, "yuanshao") and fired(w, "coalition"), _yuanshao_jizhou),
    E("sunjian_death", (191, 12, 1), 60, "namgun", "정사+연의", lambda w: alive(w, "sunjian") and fired(w, "coalition"), _sunjian_death),
    E("lianhuan", (192, 4, 23), 20, "gyeongjo", "연의",
      lambda w: alive(w, "dongzhuo", "lvbu", "wangyun") and _lianhuan_ok(w) and fired(w, "changan_move"), _lianhuan),
    E("dongzhuo_slain", (192, 4, 23), 30, "gyeongjo", "정사",
      lambda w: not fired(w, "lianhuan") and alive(w, "dongzhuo", "lvbu", "wangyun") and fired(w, "changan_move"), _dongzhuo_slain_shi),
    E("lijue_changan", (192, 6, 1), 60, "gyeongjo", "정사",
      lambda w: (fired(w, "lianhuan") or fired(w, "dongzhuo_slain")) and alive(w, "lijue"), _lijue_changan),
    E("caocao_yanzhou", (192, 5, 1), 120, "dongpyeong", "정사", lambda w: alive(w, "caocao") and fired(w, "coalition"), _caocao_yanzhou),
]
