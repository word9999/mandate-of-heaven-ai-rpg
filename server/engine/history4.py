"""큰 역사 이어 붙이기 3: 201년 창정 ~ 208년 적벽.

앞과 같은 방식(가장 이른 날 + 기다리는 기간 + 조건, 불발과 다른 갈래). 주요 인물이 살아 있으면 역사대로 흐르고,
일찍 죽었으면 그 사건은 불발되며 빈자리는 AI 역사 연출가(engine/director.py)가 채운다.
연출가는 이 사건들이 끝나는 209년부터(역사가 갈라졌으면 그 전부터) 움직인다.

갈래 예
- 주유가 없으면 적벽의 화공은 없고, 조조의 수군이 강을 건너 강동이 흔들린다(게임의 갈래).
- 제갈량이 없으면 삼고초려도 없고, 손권을 설득하는 것은 노숙 혼자다.
- 서서가 없으면 사마휘가 '와룡과 봉추'를 일러 준다.
"""

from engine import calendar
from engine.world import josa
from engine.history import K, alive, fired, move, kill, sec, make_army, E
from engine.history3 import (_wu, _standoff, _office, _fac, _set_faction, _war, _peace, _army, _relocate, _clash, _note, _collapse, _shock)


# ------------------------------------------------------------ 준비

def ensure_figures(world):
    from data.figures201 import FIGURES_201, LATE_201
    from engine.creation import spawn_historical
    if not world.flags.get("fig201"):
        world.flags["fig201"] = True
        missing = [h for h in FIGURES_201 if not K(world, h["key"])]
        if missing:
            spawn_historical(world, missing)
    # 184년 뒤에 태어난 인물(조비·유종)은 200년이 되면 그 나이에 맞게 세상에 들인다
    if not world.flags.get("fig201late") and world.date >= calendar.to_ord(200, 1, 1):
        world.flags["fig201late"] = True
        y = calendar.from_ord(world.date)[0]
        for h in LATE_201:
            if K(world, h["key"]):
                continue
            h2 = dict(h)
            h2["birth_year"] = 184 - (y - h["birth_year"])  # 외모를 지금 나이에 맞게 만들려고 잠시 옮긴다
            spawn_historical(world, [h2])
            c = K(world, h["key"])
            c["birth"] = calendar.to_ord(h["birth_year"], 6, 1)


def _move_people(world, faction, keys, to):
    _fac(world, faction, *keys, to=to)


# ------------------------------------------------------------ 201

def _cangting(world):
    cc, ys = _army(world, "caocao"), _army(world, "yuanshao")
    if cc:
        _relocate(world, cc, "donggun")
    fought = _clash(world, cc, ys, "cangting")
    if ys and not fought:
        ys["troops"] = int(ys["troops"] * 0.6)
    return ("원소가 흩어진 군사를 다시 모아 황하 가의 창정에 진을 쳤으나, 조조가 들이쳐 또 크게 깨뜨렸다. 기주의 여러 고을이 술렁인다.",
            "원소의 운이 다했다더라.")


def _liubei_jingzhou(world):
    lb = _army(world, "liubei")
    if lb:
        lb["troops"] = max(2000, int(lb["troops"] * 0.6))
        _relocate(world, lb, "namyang")
    for k in ("liubei", "guanyu", "zhangfei", "zhaoyun", "jianyong", "sunqian", "mizhu"):
        c = K(world, k)
        if c and c["alive"] and not c.get("army") and c["id"] != world.player_id:
            c["faction"] = "유비군"
            move(world, k, "namyang")
    _peace(world, "유표군", "유비군")
    _war(world, "조조군", "유비군")
    return ("조조가 몸소 여남으로 내려와 유비를 치자, 유비는 형주의 유표에게 몸을 맡겼다. 유표는 성 밖까지 나와 상빈의 예로 맞고, "
            "군사를 보태어 신야에 머물게 했다. 형주의 호걸들이 하나둘 유비를 찾아오자 유표는 속으로 그를 꺼리기 시작했다.",
            "유황숙이 형주에 몸을 맡겼다더라.")


# ------------------------------------------------------------ 202~205 원씨의 몰락

def _yuanshao_death(world):
    kill(world, "yuanshao", "관도에서 진 뒤 병이 깊어져 피를 토하고 죽었다")
    ys = _army(world, "yuanshang") or next((a for a in world.armies if a["alive"] and a["faction"] == "원소군"), None)
    sh = K(world, "yuanshang")
    if ys and sh and sh["alive"]:
        ys["commander"] = sh["id"]
        sh["army"] = ys["id"]
    _move_people(world, "원소군", ("yuanshang", "shenpei"), "wigun")
    _move_people(world, "원소군", ("yuanxi",), "gwangyang")
    _office(world, "yuanxi", "jasa", "유주", appointer="원소")
    tan = K(world, "yuantan")
    if tan and tan["alive"]:
        tan["faction"] = "원담군"
        make_army(world, "yuantan", "원담군", "원담군", "jeguk", 15000, training=50, morale=55)
        _office(world, "yuantan", "jasa", "청주", appointer="원소")
        _fac(world, "원담군", "guotu", to="jeguk")
    _war(world, "조조군", "원담군")
    text = ("관도에서 진 뒤로 시름시름 앓던 원소가 피를 토하고 죽었다. 원소는 생김이 빼어난 막내 원상을 아꼈으나 뒤를 정하지 못한 채 눈을 감았다. "
            "심배와 봉기가 원소의 유명이라며 원상을 세우니, 맏아들 원담은 스스로 거기장군이라 칭하고 여양에 진을 쳤다. 형제 사이에 금이 갔다.")
    return (text, "하북의 큰 별이 떨어졌다더라. 아들들이 벌써 서로 눈을 흘긴다고.")


def _liyang(world):
    cc = _army(world, "caocao")
    if cc:
        _relocate(world, cc, "wigun")
    gj = " 곽가가 '급하게 몰면 서로 돕고, 늦추면 서로 다툴 것'이라며 군사를 물리자고 했다. 조조는 유표를 치는 척 남쪽으로 돌아섰다." if alive(world, "guojia") else \
        " 조조는 군사를 물려 형제가 저희끼리 다투기를 기다렸다."
    return ("조조가 여양에서 원담·원상 형제를 깨뜨리고 업 가까이까지 쳐들어갔다." + gj,
            "조조가 업 문턱까지 왔다가 돌아갔다더라.")


def _yuan_brothers(world):
    tan = _army(world, "yuantan")
    if tan:
        tan["troops"] = max(3000, int(tan["troops"] * 0.6))
        _relocate(world, tan, "pyeongwon")
    _peace(world, "조조군", "원담군")
    _war(world, "원담군", "원소군")
    return ("조조가 물러나자 과연 원담과 원상이 서로 칼을 겨누었다. 업 문 밖에서 진 원담은 평원으로 달아나 에워싸였고, 신비를 조조에게 보내 "
            "항복하고 구원을 청했다. 조조는 이를 받아들여 다시 북쪽으로 올라왔다.",
            "형이 아우를 치려고 원수에게 무릎을 꿇었다더라.")


def _ye_fall(world):
    cc, ys = _army(world, "caocao"), next((a for a in world.armies if a["alive"] and a["faction"] == "원소군"), None)
    if cc:
        _relocate(world, cc, "wigun")
    fought = _clash(world, cc, ys, "ye")
    sp = alive(world, "shenpei")
    if sp:
        kill(world, "shenpei", "업이 떨어지자 사로잡혀 북쪽을 향해 꿇어앉은 채 목이 베였다")
    if ys and not fought:
        ys["troops"] = max(3000, int(ys["troops"] * 0.35))
        _relocate(world, ys, "jungsan")
    from engine import director
    director._take(world, "기주", "조조군")
    sec(world, ["wigun"], 10)
    text = ("조조가 장수(漳水)의 물길을 돌려 업성을 에워싸고 성안을 물에 잠기게 했다. 반년 넘게 버티던 업은, 심배의 조카가 밤에 동문을 열어 마침내 떨어졌다.")
    if sp:
        text += " 사로잡힌 심배는 끝내 무릎을 꿇지 않고 '내 주인은 북쪽에 계시다' 하며 북쪽을 향해 앉아 목을 내밀었다."
    text += " 조조는 원소의 무덤에 제사를 지내며 울었고, 스스로 기주목이 되었다."
    return (text, "업이 떨어졌다더라. 원씨의 하북은 이제 끝이다.")


def _nanpi(world):
    kill(world, "yuantan", "남피 싸움에서 조조군에게 죽었다")
    if alive(world, "guotu"):
        kill(world, "guotu", "남피에서 원담과 함께 죽었다")
    _collapse(world, _army(world, "yuantan") or next((a for a in world.armies if a["alive"] and a["faction"] == "원담군"), None))
    from engine import director
    director._take(world, "청주", "조조군")
    return ("조조와 손잡았던 원담이 기주의 고을들을 빼앗으며 다시 등을 돌리자, 조조가 남피로 쳐들어갔다. 원담은 몸소 북을 치며 싸웠으나 "
            "끝내 목이 떨어졌다. 청주가 평정되었다.",
            "원씨의 맏아들도 죽었다더라.")


def _bailang(world):
    kill(world, "yuanshang", "요동으로 달아났다가 공손강에게 목이 베였다")
    kill(world, "yuanxi", "요동으로 달아났다가 공손강에게 목이 베였다")
    _collapse(world, next((a for a in world.armies if a["alive"] and a["faction"] == "원소군"), None))
    from engine import director
    for p in ("유주", "병주"):
        director._take(world, p, "조조군")
    zl = " 장료가 선봉이 되어 산 위에서 내리달려 오환의 선우 답돈을 베었다." if alive(world, "zhangliao") else " 조조의 선봉이 산 위에서 내리달려 오환의 선우 답돈을 베었다."
    gk = " 공손강은 처음에 원씨 형제를 반기는 척하다가, 뜰에 앉히기도 전에 둘의 목을 베어 조조에게 보냈다. 조조는 '내가 가만히 있으면 저들끼리 죽일 것'이라 했었다." \
        if alive(world, "gongsunkang") else " 요동으로 달아난 원씨 형제는 그곳에서 목이 베였다."
    return ("조조가 사막을 건너 오환을 쳤다. 길이 막히자 전주가 이끄는 옛길로 수백 리 산골짜기를 넘어 백랑산에 이르렀다." + zl + gk,
            "조조가 오랑캐 땅 끝까지 가서 원씨의 씨를 말렸다더라.")


def _guojia_death(world):
    kill(world, "guojia", "북방 원정에서 돌아오다 병을 얻어 서른여덟에 세상을 떠났다")
    return ("오환 원정에서 돌아오던 길에 곽가가 병들어 죽었다. 서른여덟이었다. 조조는 '천하의 일이 끝나면 뒷일을 그에게 맡기려 했다' 하며 몹시 슬퍼했다.",
            "조조의 귀신같은 책사가 죽었다더라.")


# ------------------------------------------------------------ 207~208 형주

def _sangu(world):
    zg = K(world, "zhugeliang")
    # 세 살 아이로 들어온 제갈량이 스물일곱의 와룡이 되었다 (능력은 기록과 평판에 맞춰 이때 정한다)
    zg["attributes"] = {"통솔": 92, "무력": 38, "지력": 100, "정치": 96, "매력": 92}
    zg["personality"] = {"도덕": 90, "야망": 60, "충성": 98, "사교": 60, "대담": 75}
    zg["traits"] = ["책략가", "신중", "충직", "청렴"]
    zg["speech"] = "말이 차분하고 비유가 많다. 형세를 손바닥 보듯 풀어낸다. 스스로를 관중과 악의에 견준다."
    zg["title"] = "와룡"
    zg["bio"] = "낭야 양도 사람. 숙부 제갈현을 따라 형주에 와서 양양 서쪽 융중에 엎드려 밭을 갈며 지냈다. 사람들이 '와룡(누운 용)'이라 불렀다."
    zg["faction"] = "유비군"
    zg["accessible"] = True
    move(world, "zhugeliang", "namyang")
    lb = K(world, "liubei")
    r1, r2 = world.rel(lb["id"], zg["id"]), world.rel(zg["id"], lb["id"])
    for r in (r1, r2):
        r.update({"met": True, "knows_name": True})
        r["affection"], r["trust"], r["respect"] = 80, 85, 85
    a = _army(world, "liubei")
    if a:
        from engine import military as M
        M.set_rank(world, a["id"], zg["id"], "군사마", appointer="유비")
    xs = K(world, "xushu")
    who = "서서가 '제갈공명은 와룡이니, 장군께서 몸을 굽혀 찾아가셔야 합니다' 했다." if xs and xs["alive"] else \
        "사마휘가 '복룡과 봉추 가운데 하나만 얻어도 천하를 안정시킬 수 있다'고 일러 주었다."
    if xs and xs["alive"]:
        xs["faction"] = "유비군"
        move(world, "xushu", "namyang")
    # 손책이 단도에서 죽지 않았으면 강동의 주인은 아직 손책이다
    wu, wu_how = ("손권", "강동을 3대째 다스려") if _wu(world) else ("손책", "아버지의 터전을 이어 강동을 굳게 쥐고 있어")
    text = ("신야의 유비에게 " + who + " 유비는 융중의 초가를 세 번 찾아가서야 제갈량을 만났다. 제갈량은 '조조는 천자를 끼고 있어 다툴 수 없고, "
            f"{josa(wu, '은/는')} {wu_how} 도움을 받을 수는 있어도 도모할 수는 없습니다. 형주와 익주를 차지해 험한 땅을 지키고, {josa(wu, '과/와')} 손잡고, "
            "천하에 변이 생기면 두 길로 나아가십시오' 했다. 유비는 그를 군사로 삼았다. 관우와 장비가 못마땅해하자 유비는 "
            "'내가 공명을 얻은 것은 물고기가 물을 얻은 것과 같다' 했다.")
    _note(world, ["zhugeliang", "liubei"], "삼고초려는 정사(출사표 '三顧臣於草廬之中')에도 있다. 문지기·눈보라 등 세부는 연의", "정사+연의")
    return (text, "유황숙이 초가집 젊은 서생에게 세 번이나 찾아가 절을 했다더라.")


def _huangzu_death(world):
    kill(world, "huangzu", "강하에서 손권의 군에게 쫓기다 목이 베였다")
    a = _army(world, "sunquan")
    if a:
        _relocate(world, a, "gangha")
    gn = K(world, "ganning")
    extra = ""
    if gn and gn["alive"] and gn["id"] != world.player_id:
        gn["faction"] = "손권군"
        move(world, "ganning", "gangha")
        if a:
            from engine import military as M
            M.set_rank(world, a["id"], gn["id"], "군사마", appointer="손권")
        extra = " 황조 밑에서 푸대접을 받던 감녕이 손권에게 와서, 먼저 황조를 쳐 형주로 가는 문을 열자고 했다."
    _war(world, "손권군", "유표군")
    return ("손권이 아버지 손견의 원수 황조를 쳤다. 강하성이 떨어지고, 달아나던 황조는 목이 베였다." + extra,
            "손씨 형제가 마침내 아비의 원수를 갚았다더라.")


def _chengxiang(world):
    for pos in ("taewi", "sado", "sagong"):
        from engine import offices as OF
        h = OF.holder(world, pos, "천하")
        if h and h.get("key") != "caocao":
            OF.dismiss(world, h["id"], "삼공을 없앰", quiet=True)
    _office(world, "caocao", "seungsang", "천하", appointer="천자")
    return ("조정이 삼공을 없애고 승상과 어사대부를 두었다. 조조가 승상이 되어 나라의 모든 일을 쥐었다.",
            "이제 조조가 곧 조정이라더라.")


def _kongrong_death(world):
    kill(world, "kongrong", "조조를 거스른 죄로 저잣거리에서 목이 베였다")
    return ("조조를 번번이 비꼬고 거스르던 공융이 대역죄로 몰려 저잣거리에서 목이 베였다. 그 집안도 화를 면치 못했다. "
            "잡혀가는 날, 아이들은 '엎어진 둥지 아래 성한 알이 있겠습니까' 했다고 한다.",
            "공자의 후손이 조조에게 죽었다더라.")


def _liubiao_death(world):
    kill(world, "liubiao", "등창이 터져 세상을 떠났다")
    lc = K(world, "liucong")
    a = next((x for x in world.armies if x["alive"] and x["faction"] == "유표군"), None)
    if lc and lc["alive"] and a:
        a["commander"] = lc["id"]
        lc["army"] = a["id"]
        lc["faction"] = "유표군"
        _office(world, "liucong", "jumok", "형주", appointer="채모 등의 옹립")
    _fac(world, "유표군", "caimao", "kuaiyue", to="namgun")
    qi = K(world, "liuqi")
    extra = ""
    if qi and qi["alive"]:
        qi["faction"] = "유표군"
        move(world, "liuqi", "gangha")
        _office(world, "liuqi", "taesu", "gangha", appointer="유표")
        extra = " 계모 채씨에게 미움받던 맏아들 유기는 제갈량의 꾀를 따라 강하태수로 나가 있었다."
    return ("형주목 유표가 등창이 터져 죽었다. 채모와 장윤이 작은아들 유종을 세웠다." + extra,
            "형주의 늙은 주인이 죽었다. 조조가 곧 내려온다더라.")


def _jingzhou_surrender(world):
    cc = _army(world, "caocao")
    lb = next((x for x in world.armies if x["alive"] and x["faction"] == "유표군"), None)
    if cc and lb:
        cc["troops"] += lb["troops"]
        lb["alive"] = False
        for c in world.characters.values():
            if c.get("army") == lb["id"]:
                c["army"] = cc["id"]
                c["faction"] = "조조군"
    if cc:
        _relocate(world, cc, "namgun")
        cc["troops"] = max(cc["troops"], 150000)
    _fac(world, "조조군", "liucong", "caimao", "kuaiyue")
    _office(world, "liucong", "jasa", "청주", appointer="조조")
    from engine import director
    director._take(world, "형주", "조조군")
    return ("조조가 대군을 이끌고 남으로 내려오자, 유종은 괴월·채모의 말을 따라 싸우지도 않고 형주를 들어 항복했다. "
            "조조는 양양에 들어가 형주의 수군과 군량을 모두 손에 넣었다.",
            "형주가 싸움 한 번 없이 조조에게 넘어갔다더라.")


def _changban(world):
    cc, lb = _army(world, "caocao"), _army(world, "liubei")
    if lb:
        _relocate(world, lb, "namgun")
    fought = _clash(world, cc, lb, "changban")
    if lb and not fought:
        lb["troops"] = max(2000, int(lb["troops"] * 0.3))
        lb["route"] = [{"date": world.date + 10, "dest": "gangha"}]
    elif lb:
        lb["route"] = [{"date": world.date + 20, "dest": "gangha"}]
    for k in ("liubei", "guanyu", "zhangfei", "zhaoyun", "zhugeliang", "jianyong", "sunqian", "mizhu"):
        c = K(world, k)
        if c and c["alive"] and not c.get("army") and c["id"] != world.player_id:
            move(world, k, "gangha")
    text = ("유비는 항복 소식을 듣고 남쪽 강릉으로 내려갔다. 그를 따르는 백성이 십만이 넘어 하루에 십여 리밖에 가지 못했다. "
            "누군가 백성을 버리고 서두르자 하자 유비는 '큰일을 하려면 사람을 근본으로 삼아야 하는데, 나를 따르는 사람을 어찌 버리겠는가' 했다. "
            "조조는 날랜 기병 오천으로 하루 밤낮에 삼백 리를 달려 당양 장판에서 따라잡았다. 유비는 처자마저 버리고 몇십 기와 달아났다.")
    if alive(world, "zhaoyun"):
        text += " 조운은 어린 아들 아두를 품에 안고 감부인을 지켜 적진을 빠져나왔다."
        _note(world, ["zhaoyun"], "조운이 홀로 적진을 일곱 번 들고 났다(칠진칠출)는 것은 연의. 아두를 안고 감부인을 지킨 것은 정사", "정사+연의")
    if alive(world, "zhangfei"):
        text += " 장비는 기병 스무 명으로 뒤를 끊고, 다리를 부순 뒤 물가에서 눈을 부릅뜨고 창을 비껴 들어 '내가 장익덕이다! 와서 함께 죽기를 겨루자!' 외쳤다. 조조의 군사 누구도 감히 다가오지 못했다."
    xs = K(world, "xushu")
    if xs and xs["alive"] and xs.get("faction") == "유비군" and xs["id"] != world.player_id:
        xs["faction"] = "조조군"
        xs["army"] = None
        move(world, "xushu", "namgun")
        text += " 이 난리 통에 서서는 어머니가 조조에게 사로잡혔다는 말을 듣고, 가슴을 가리키며 '이 마음이 어지러워졌다'고 유비에게 하직하고 조조에게 갔다."
    qi = K(world, "liuqi")
    if qi and qi["alive"] and qi["id"] != world.player_id:
        qi["faction"] = "유비군"
    text += " 유비는 한진에서 관우의 수군을 만나 강을 건너 하구의 유기에게 몸을 맡겼다."
    return (text, "장판에서 유비가 처자를 버리고 달아났다더라. 그 와중에 장수 하나가 갓난아이를 품고 적진을 뚫었다고.")


def _sunliu_alliance(world):
    _peace(world, "손권군", "유비군")
    _war(world, "손권군", "조조군")
    _office(world, "zhouyu", "janggun", "천하", title="좌도독", appointer="손권")
    _office(world, "chengpu", "janggun", "천하", title="우도독", appointer="손권")
    a = _army(world, "sunquan")
    if a:
        _relocate(world, a, "gangha")
        a["recruiting"] = True
        zy = K(world, "zhouyu")
        if zy and zy["alive"] and zy["id"] != world.player_id and not zy.get("army"):
            from engine import military as M
            M.set_rank(world, a["id"], zy["id"], "군사마", appointer="손권")  # 군주는 손권 그대로, 싸움은 도독 주유가 맡는다
    ls, zg = alive(world, "lusu"), alive(world, "zhugeliang")
    text = ""
    if ls:
        text += "유표의 조문을 핑계로 형주로 온 노숙이 당양에서 유비를 만나 손권과 손잡기를 권했다. "
    if zg:
        text += ("제갈량이 노숙을 따라 시상으로 가서 손권에게 '장군께서 오월의 무리로 중원과 맞설 수 있다면 일찍 조조와 끊으시고, 그렇지 않다면 "
                 "어찌 갑옷을 벗고 북면하여 섬기지 않으십니까' 하며 마음을 떠보았다. ")
    text += ("강동의 신하들은 장소를 비롯해 모두 항복하자 했으나, " + ("주유가 '조조는 한의 역적이고, 북쪽 군사는 물에 익숙지 않으며 역병까지 돌고 있다'며 "
             "싸우자고 했다. " if alive(world, "zhouyu") else "") +
             "손권은 칼을 뽑아 책상 모서리를 내리치며 '다시 항복을 말하는 자는 이 책상과 같으리라' 했다. ")
    if alive(world, "zhouyu"):
        text += "주유를 좌도독, 정보를 우도독으로 삼아 삼만 군사를 주고 유비와 힘을 합쳐 조조를 막게 했다."
    _note(world, ["zhugeliang"], "제갈량이 강동의 선비들과 설전을 벌였다(설전군유)는 것은 연의", "연의")
    return (text, "강동이 조조와 싸우기로 했다더라. 손권이 책상을 베었다고.")


def _chibi(world):
    cc, a = _army(world, "caocao"), _army(world, "sunquan") or _army(world, "zhouyu")
    if cc:
        _relocate(world, cc, "gangha")
    fought = _clash(world, cc, a, "chibi")
    if cc:
        cc["troops"] = max(20000, int(cc["troops"] * 0.45))
        cc["route"] = [{"date": world.date + (25 if fought else 5), "dest": "yeongcheon"}]
    _fac(world, "조조군", "caoren", to="namgun")
    _shock(world, ["gangha", "namgun"], 1.6)
    hg = alive(world, "huanggai")
    text = "조조의 수십만 대군이 장강을 따라 내려와 적벽에서 주유·유비의 연합군과 마주쳤다. 북쪽 군사들은 배 멀미와 역병에 시달려 첫 싸움에서 밀렸다. "
    if hg:
        text += ("황개가 '적은 많고 우리는 적으니, 저들의 배가 서로 이어져 있음을 노려 불로 치자' 하고 거짓 항복의 글을 보냈다. "
                 "마른 섶과 기름을 실은 배 열 척이 동남풍을 타고 다가가 불을 놓으니, 불길이 조조의 배와 강가 진영까지 번져 하늘을 덮었다. ")
        _note(world, ["huanggai"], "고육계(매를 맞고 거짓 항복)와 제갈량의 동남풍 빌기, 방통의 연환계는 연의", "연의")
    else:
        text += "주유가 날랜 배에 섶과 기름을 싣고 바람을 타 불을 놓으니, 불길이 조조의 배와 진영을 삼켰다. "
    text += "타 죽고 물에 빠져 죽은 자가 헤아릴 수 없었다. 조조는 화용도의 진창길로 달아나며 군사들에게 풀을 지고 가 길을 메우게 했다."
    if alive(world, "guanyu"):
        text += " 연의에서는 화용도에서 길을 막은 관우가 옛 은혜를 생각해 조조를 놓아주었다고 한다."
    if alive(world, "caoren"):
        text += " 조조는 조인을 강릉에 남겨 지키게 하고 북으로 돌아갔다."
    world.flags["chibi"] = "연합군"
    from engine import director
    director.rest(world, "조조군", 330)  # 적벽에서 진 조조는 북으로 돌아가 한 해 가까이 수군을 다시 기른다(정사: 209년 현무지 훈련)
    return (text, "적벽에서 조조의 백만 대군이 하룻밤에 불타 버렸다더라. 바람이 거꾸로 불었다고.")


def _chibi_alt(world):
    cc, a = _army(world, "caocao"), _army(world, "sunquan")
    if cc:
        _relocate(world, cc, "gangha")
    if a:
        a["troops"] = int(a["troops"] * 0.6)
        a["morale"] = max(20, a["morale"] - 25)
    world.flags["chibi"] = "조조"
    return ("주유가 없는 강동군은 조조의 수군을 막아 내지 못했다. 조조의 배들이 장강을 가득 메우고 내려와 강하를 지나 시상으로 다가간다. "
            "강동에서는 다시 항복하자는 말이 힘을 얻고 있다.",
            "조조의 배가 장강을 덮었다더라. 강동도 끝이라고.")


# ------------------------------------------------------------ 사건표

def _on_track(w):
    return fired(w, "wuchao") or fired(w, "guandu_retreat")


EVENTS4 = [
    E("cangting", (201, 4, 1), 90, "donggun", "정사", lambda w: fired(w, "wuchao") and alive(w, "caocao", "yuanshao") and not w.battle, _cangting),
    E("liubei_jingzhou", (201, 9, 1), 120, "namyang", "정사",
      lambda w: _on_track(w) and alive(w, "liubei", "liubiao", "caocao") and (K(w, "liubei") or {}).get("faction") == "유비군", _liubei_jingzhou),
    E("yuanshao_death", (202, 5, 28), 60, "wigun", "정사", lambda w: fired(w, "wuchao") and alive(w, "yuanshao"), _yuanshao_death),
    E("liyang", (203, 3, 1), 90, "wigun", "정사", lambda w: fired(w, "yuanshao_death") and alive(w, "caocao") and not w.battle, _liyang),
    E("yuan_brothers", (203, 8, 1), 90, "pyeongwon", "정사", lambda w: fired(w, "liyang") and alive(w, "yuantan", "yuanshang"), _yuan_brothers),
    E("ye_fall", (204, 8, 1), 90, "wigun", "정사",
      lambda w: fired(w, "yuanshao_death") and alive(w, "caocao") and (alive(w, "yuanshang") or alive(w, "shenpei")) and not w.battle, _ye_fall),
    E("nanpi", (205, 1, 1), 90, "balhae", "정사", lambda w: fired(w, "ye_fall") and alive(w, "caocao", "yuantan"), _nanpi),
    E("bailang", (207, 8, 1), 90, "ubukpyeong", "정사",
      lambda w: fired(w, "ye_fall") and alive(w, "caocao") and (alive(w, "yuanshang") or alive(w, "yuanxi")), _bailang),
    E("guojia_death", (207, 10, 1), 60, "yeongcheon", "정사", lambda w: fired(w, "bailang") and alive(w, "guojia"), _guojia_death),
    E("sangu", (207, 11, 1), 120, "namyang", "정사+연의",
      lambda w: fired(w, "liubei_jingzhou") and alive(w, "liubei", "zhugeliang") and (K(w, "zhugeliang") or {}).get("faction") != "유비군",
      _sangu),
    E("huangzu_death", (208, 2, 1), 90, "gangha", "정사", lambda w: alive(w, "sunquan", "huangzu") and fired(w, "sunce_death"), _huangzu_death),
    E("chengxiang", (208, 6, 1), 60, "yeongcheon", "정사", lambda w: fired(w, "fengtianzi") and alive(w, "caocao"), _chengxiang),
    E("liubiao_death", (208, 8, 1), 60, "namgun", "정사", lambda w: alive(w, "liubiao") and fired(w, "warlords"), _liubiao_death),
    E("kongrong_death", (208, 8, 29), 30, "yeongcheon", "정사", lambda w: alive(w, "kongrong", "caocao") and fired(w, "chengxiang"), _kongrong_death),
    E("jingzhou_surrender", (208, 9, 1), 60, "namgun", "정사",
      lambda w: fired(w, "liubiao_death") and alive(w, "caocao") and not w.battle, _jingzhou_surrender),
    E("changban", (208, 9, 10), 60, "namgun", "정사+연의",
      lambda w: fired(w, "jingzhou_surrender") and alive(w, "liubei", "caocao") and not w.battle, _changban),
    E("sunliu_alliance", (208, 10, 1), 60, "yeogang", "정사+연의",
      lambda w: fired(w, "jingzhou_surrender") and _wu(w) and (alive(w, "lusu") or alive(w, "zhugeliang") or alive(w, "zhouyu")),
      _sunliu_alliance),
    E("chibi", (208, 12, 1), 60, "gangha", "정사+연의",
      lambda w: fired(w, "sunliu_alliance") and _wu(w) and alive(w, "caocao", "zhouyu") and not w.battle, _chibi),
    E("chibi_alt", (208, 12, 20), 60, "gangha", "게임",
      lambda w: fired(w, "jingzhou_surrender") and not fired(w, "chibi") and _wu(w) and alive(w, "caocao") and not alive(w, "zhouyu"), _chibi_alt),
]
