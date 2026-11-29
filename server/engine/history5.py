"""큰 역사 이어 붙이기 4: 209년 형남 4군 ~ 220년 조조의 죽음과 한의 끝.

앞과 같은 방식. 주요 인물이 살아 있으면 역사대로 흐르고, 일찍 죽었으면 그 사건은 불발되며 빈자리는 AI 역사 연출가가 채운다.
연출가는 이 사건들이 끝나는 221년부터(역사가 갈라졌으면 그 전부터) 움직인다.

갈래 예
- 여몽이 없으면 백의도강도 없고, 관우는 형주를 지킨다.
- 황충이 없으면 정군산에서 하후연을 벤 것은 유비의 군사들이다.
- 장료가 없으면 합비는 다른 장수들이 버틴다.
"""

from engine import calendar
from engine.history import K, alive, fired, move, kill, make_army, E
from engine.history3 import _wu, _standoff, _office, _fac, _war, _peace, _army, _relocate, _clash, _note, _collapse, _wed


# ------------------------------------------------------------ 준비: 새 인물, 늦게 태어난 인물, 어른이 된 인물

def ensure_figures(world):
    from data.figures209 import FIGURES_209, LATE_209, GROWN
    from engine.creation import spawn_historical
    if not world.flags.get("fig209"):
        world.flags["fig209"] = True
        missing = [h for h in FIGURES_209 if not K(world, h["key"])]
        if missing:
            spawn_historical(world, missing)
    y = calendar.from_ord(world.date)[0]
    for h in LATE_209:
        if y >= h["birth_year"] + 10 and not K(world, h["key"]):
            h2 = dict(h)
            h2["birth_year"] = 184 - (y - h["birth_year"])
            spawn_historical(world, [h2])
            K(world, h["key"])["birth"] = calendar.to_ord(h["birth_year"], 6, 1)
    # 184년에 아이였던 인물은 만 18세가 되면 기록에 맞는 어른의 능력과 성품을 갖춘다
    grown = world.flags.setdefault("grown", [])
    for key, g in GROWN.items():
        if key in grown:
            continue
        c = K(world, key)
        if not c or not c["alive"] or world.age_of(c["id"]) < 18:
            continue
        grown.append(key)
        c["attributes"] = dict(zip(["통솔", "무력", "지력", "정치", "매력"], g["attributes"]))
        if g.get("traits"):
            c["traits"] = list(dict.fromkeys(c.get("traits", []) + g["traits"]))
        if g.get("speech"):
            c["speech"] = g["speech"]
        if g.get("title"):
            c["title"] = g["title"]
    # 아이로 들어온 역사 인물이 어른이 되면, 모르는 사람이 부르는 말('아이', '소년')도 어른의 것으로 (한 달에 한 번 살핀다)
    if calendar.from_ord(world.date)[2] == 1:
        kid = ("아이", "아기", "소년", "소녀", "젖먹이")
        for c in world.characters.values():
            if c.get("historical") and c["alive"] and any(k in (c.get("title") or "") for k in kid) and world.age_of(c["id"]) >= 18:
                c["title"] = "젊은 사내" if c["gender"] == "male" else "젊은 여인"
                if c.get("occupation") in kid:
                    c["occupation"] = ""


def rename_faction(world, old, new):
    """세력의 이름이 바뀐다 (예: 조조군 → 위). 군·사람·땅·전쟁 기록을 함께 고친다."""
    for a in world.armies:
        if a["faction"] == old:
            a["faction"] = new
    for c in world.characters.values():
        if c.get("faction") == old:
            c["faction"] = new
    terr = world.flags.get("territory") or {}
    for p, f in list(terr.items()):
        if f == old:
            terr[p] = new
    for key in ("war", "peace"):
        world.flags[key] = [[new if f == old else f for f in pair] for pair in world.flags.get(key, [])]
    rest = world.flags.get("rest") or {}
    if old in rest:
        rest[new] = rest.pop(old)


def _take(world, prov, fac):
    from engine import director
    director._take(world, prov, fac)


# ------------------------------------------------------------ 209~210

def _jingnan(world):
    if alive(world, "liuqi"):
        kill(world, "liuqi", "강하에서 병으로 세상을 떠났다")
    a = _army(world, "liubei")
    if a:
        a["troops"] += 20000
        a["recruiting"] = True
        _relocate(world, a, "jangsa")
    _office(world, "liubei", "jumok", "형주", appointer="여러 장수의 추대")
    _fac(world, "유비군", "huangzhong", "weiyan", to="jangsa")
    hz = " 장사의 노장 황충도 이때 유비에게 왔다." if alive(world, "huangzhong") else ""
    _note(world, ["huangzhong", "weiyan"], "관우와 황충의 장사 싸움, 위연이 한현을 벤 것은 연의", "연의")
    return (("적벽에서 두 군이 강을 사이에 두고 맞선 사이, " if _standoff(world) else "적벽 싸움 뒤 ") + "유비가 강남으로 내려가 무릉·장사·계양·영릉 네 군을 거두었다. 태수 김선·한현·조범·유도가 모두 항복했다." + hz +
            " 유기가 병으로 죽자 여러 장수가 유비를 형주목으로 받들었다.",
            "유황숙이 강남 네 군을 피 한 방울 안 흘리고 얻었다더라.")


def _jiangling(world):
    a = _army(world, "sunquan")
    if a:
        _relocate(world, a, "namgun")
    _office(world, "zhouyu", "taesu", "namgun", appointer="손권", title="남군태수 편장군")
    move(world, "caoren", "namyang")
    return ("주유가 강릉의 조인과 한 해 넘게 맞섰다. 싸움 중에 주유는 오른쪽 옆구리에 화살을 맞았으나, 상처를 싸매고 일어나 군영을 돌며 군사들을 북돋웠다. "
            "조인은 끝내 강릉을 버리고 물러났고, 주유는 남군태수가 되었다.",
            "주유가 화살을 맞고도 강릉을 빼앗았다더라.")


def _liubei_marriage(world):
    wed = _wed(world, "liubei", "sunshangxiang")
    text = "손권이 누이를 유비에게 시집보내 두 집안의 맺음을 굳게 했다."
    if wed:
        text += (" 손부인은 재주와 기개가 오라비들을 닮아, 시녀 백여 명이 모두 칼을 차고 곁을 지켰다. "
                 "유비는 방에 들 때마다 마음이 서늘했다고 한다.")
    return (text, "강동의 공주가 유황숙에게 시집갔다더라. 신방에 칼 찬 시녀가 늘어섰다고.")


def _pangtong_joins(world):
    pt = K(world, "pangtong")
    pt["faction"] = "유비군"
    move(world, "pangtong", "jangsa")
    a = _army(world, "liubei")
    if a:
        from engine import military as M
        M.set_rank(world, a["id"], pt["id"], "군사마", appointer="유비")
    return ("뇌양현령으로 있던 방통이 고을 일을 돌보지 않아 벼슬에서 쫓겨났다. 노숙이 '방사원은 백 리 고을을 맡길 그릇이 아니다'라고 글을 보내고 "
            "제갈량도 같은 말을 하자, 유비는 그와 크게 이야기를 나눈 뒤 군사중랑장으로 삼았다.",
            "봉추가 유황숙에게 왔다더라. 이제 와룡과 봉추를 다 얻었다고.")


def _zhouyu_death(world):
    kill(world, "zhouyu", "익주를 치러 가려고 준비하다가 파구에서 병들어 서른여섯에 세상을 떠났다")
    ls = K(world, "lusu")
    if ls and ls["alive"]:
        ls["faction"] = "손권군"
        move(world, "lusu", "namgun")
        _office(world, "lusu", "janggun", "천하", title="분무교위", appointer="손권")
    return ("주유가 익주를 치러 갈 채비를 하다가 파구에서 병으로 죽었다. 서른여섯이었다. 손권은 소복을 입고 울며 '공근은 왕을 도울 재목이었는데' 했다. "
            "주유는 죽으며 노숙에게 뒤를 맡기라 했다." + (" 연의에서는 제갈량에게 세 번 속아 '하늘은 주유를 낳고 어찌 또 제갈량을 낳았는가' 외치고 죽었다고 한다."
                                                    if alive(world, "zhugeliang") else ""),
            "미주랑이 죽었다더라. 강동의 기둥이 무너졌다고.")


def _jingzhou_loan(world):
    _take(world, "형주", "유비군")
    a = _army(world, "liubei")
    if a:
        _relocate(world, a, "namgun")
    _office(world, "guanyu", "taesu", "namyang", title="양양태수 탕구장군", appointer="유비")
    return ("노숙이 '조조와 맞서려면 유비에게 땅을 빌려주어 적을 하나 더 만들게 해야 한다'고 권하니, 손권은 남군을 유비에게 빌려주었다. "
            "유비는 형주의 대부분을 손에 넣었다. 조조는 이 소식을 듣고 붓을 떨어뜨렸다고 한다.",
            "손권이 유비에게 형주를 빌려줬다더라. 돌려받을 수나 있을지.")


# ------------------------------------------------------------ 211~214

def _tongguan(world):
    mc = K(world, "machao")
    mc["faction"] = "서량군"
    xl = make_army(world, "machao", "마초·한수의 서량군", "서량군", "hongnong", 100000, training=70, morale=80)
    hs = K(world, "hansui")
    if hs and hs["alive"]:
        hs["faction"] = "서량군"
        move(world, "hansui", "hongnong")
    _fac(world, "서량군", "pangde", to="hongnong")
    _war(world, "조조군", "서량군")
    cc = _army(world, "caocao")
    if cc:
        _relocate(world, cc, "hongnong")
    fought = _clash(world, cc, xl, "tongguan")
    xc = " 위수를 건널 때 마초가 덮쳐 화살이 비 오듯 쏟아지자, 허저가 왼손으로 말안장을 들어 조조를 가리고 배를 저어 빠져나갔다." if alive(world, "xuchu") else ""
    jx = " 가후가 '이간하면 될 뿐'이라 하자, 조조는 한수와 말을 나란히 하고 옛이야기만 하다 돌아가고, 여기저기 지우고 고친 편지를 한수에게 보냈다. 마초는 한수를 의심하게 되었다." \
        if alive(world, "jiaxu") else ""
    text = "마초와 한수가 관중의 장수 열 갈래와 함께 십만 군사로 일어나 동관을 막았다." + xc + jx
    if not fought:
        _collapse(world, xl)
        move(world, "machao", "nongseo")
        move(world, "hansui", "geumseong")
        text += " 조조가 날랜 기병으로 들이쳐 크게 깨뜨리니, 마초는 양주로 달아나고 한수는 금성으로 돌아갔다."
        _note(world, ["machao"], "조조가 수염을 자르고 전포를 벗어 던지며 달아났다는 것은 연의", "연의")
    return (text, "서량의 금마초가 조조를 죽기 직전까지 몰았다더라.")


def _liubei_into_shu(world):
    a = _army(world, "liubei")
    gy = K(world, "guanyu")
    if a and gy and gy["alive"] and gy["id"] != world.player_id:
        a["commander"] = gy["id"]  # 형주의 군은 관우가 맡는다
        gy["army"] = a["id"]
        K(world, "liubei")["army"] = None
        a["name"] = "관우의 형주군"
        a["troops"] = max(10000, a["troops"] - 30000)
    shu = make_army(world, "liubei", "유비의 입촉군", "유비군", "gwanghan", 30000, training=65, morale=75)
    for k in ("pangtong", "huangzhong", "weiyan", "fazheng"):
        c = K(world, k)
        if c and c["alive"] and c["id"] != world.player_id and shu:
            from engine import military as M
            M.set_rank(world, shu["id"], c["id"], "군사마", appointer="유비")
            c["faction"] = "유비군"
            c["location"] = "gwanghan"
    lz = K(world, "liuzhang")
    if lz and lz["alive"] and not _army(world, "liuzhang"):
        lz["faction"] = "유장군"
        make_army(world, "liuzhang", "유장군", "유장군", "chokgun", 50000, training=45, morale=50)
    return ("익주의 유장이 한중의 장로를 두려워하자, 별가 장송과 법정이 유비를 불러들여 장로를 막게 하자고 했다. 유비는 제갈량·관우·장비·조운에게 형주를 맡기고, "
            "방통·황충·위연과 함께 군사 수만을 이끌고 강을 거슬러 촉으로 들어갔다. 유장은 부현까지 나와 백여 일 잔치를 벌였다.",
            "유황숙이 촉으로 들어갔다더라. 손님인지 주인이 될지 모르겠다고.")


def _mateng_executed(world):
    kill(world, "mateng", "아들 마초가 반란을 일으킨 죄로 업에서 삼족과 함께 목이 베였다")
    return ("업에 머물던 마등이 아들 마초가 반란을 일으킨 죄로 삼족과 함께 처형되었다.", "마씨 일가가 몰살되었다더라.")


def _xunyu_death(world):
    kill(world, "xunyu", "수춘에서 근심 끝에 세상을 떠났다")
    _note(world, ["xunyu"], "조조가 빈 찬합을 보내자 독을 마셨다는 것은 위씨춘추·연의의 이야기. 정사는 근심 끝에 죽었다고 함", "정사+연의")
    return ("조조가 위공에 오르고 구석을 받으려 하자, 순욱은 '군자는 덕으로 사람을 아낀다'며 반대했다. 조조는 마음이 상했고, "
            f"순욱은 {'손권' if _wu(world) else '강동'} 원정길에 수춘에 남아 근심 끝에 죽었다. 쉰이었다.",
            "조조의 왕좌지재가 죽었다더라. 빈 그릇을 받았다는 말도 돈다.")


def _liubei_turns(world):
    _war(world, "유비군", "유장군")
    shu = _army(world, "liubei")
    if shu:
        _relocate(world, shu, "gwanghan")
    return ("조조가 손권을 치자 유비가 형주를 구하러 간다며 유장에게 군사와 곡식을 청했으나, 유장은 그 반만 주었다. 그 사이 장송이 유비와 몰래 주고받은 일이 드러나 "
            "목이 베였다. 유비는 백수관을 지키던 양회와 고패를 베고 부수관을 차지한 뒤 성도로 나아갔다.",
            "유비가 유장의 등에 칼을 꽂았다더라.")


def _ruxukou(world):
    return ("조조가 사십만 군사로 유수구에 나와 손권과 한 달 넘게 맞섰다. 손권이 몸소 배를 타고 조조의 진영 앞을 지나가며 살피자, "
            "조조는 그 대오가 엄정한 것을 보고 '아들을 낳으려면 손중모 같아야 한다' 하고 군사를 거두었다.",
            "조조가 손권을 보고 감탄하고 돌아갔다더라.")


def _weigong(world):
    K(world, "caocao")["title"] = "위공"
    return ("천자가 조조를 위공으로 삼고 구석을 내렸다. 업에 위나라의 사직과 종묘가 세워졌다.",
            "조조가 공이 되었다더라. 다음은 왕, 그다음은...")


def _pangtong_death(world):
    kill(world, "pangtong", "낙성을 치다가 날아온 화살에 맞아 서른여섯에 세상을 떠났다")
    _note(world, ["pangtong"], "낙봉파에서 유비의 백마를 탔다가 매복에 죽었다는 것은 연의", "연의")
    return ("유비의 군사가 낙성을 일 년 가까이 에워쌌다. 성을 치던 방통이 날아온 화살에 맞아 죽었다. 서른여섯이었다. 유비는 그의 이야기만 나오면 눈물을 흘렸다.",
            "봉추가 떨어졌다더라. 연의에서는 낙봉파라는 이름이 불길했다고.")


def _chengdu(world):
    shu = _army(world, "liubei")
    lz = _army(world, "liuzhang")
    if shu and lz:
        shu["troops"] += lz["troops"] // 2
        lz["alive"] = False
        for c in world.characters.values():
            if c.get("army") == lz["id"]:
                c["army"] = shu["id"]
                c["faction"] = "유비군"
    if shu:
        _relocate(world, shu, "chokgun")
    lzc = K(world, "liuzhang")
    if lzc and lzc["alive"]:
        if lzc.get("office"):
            from engine import offices as OF
            OF.dismiss(world, lzc["id"], "익주를 바침", quiet=True)
        lzc["faction"] = None
        move(world, "liuzhang", "namgun")
    _take(world, "익주", "유비군")
    K(world, "liubei")["title"] = "익주목"
    for k in ("zhugeliang", "zhangfei", "zhaoyun"):
        c = K(world, k)
        if c and c["alive"] and not c.get("army") and c["id"] != world.player_id:
            move(world, k, "chokgun")
    mc = K(world, "machao")
    extra = ""
    if mc and mc["alive"] and mc["id"] != world.player_id:
        mc["faction"] = "유비군"
        move(world, "machao", "chokgun")
        extra = " 장로에게 몸을 맡겼던 마초도 유비에게 와서, 그가 성 밑에 나타나자 성안이 떨었다."
    return ("제갈량·장비·조운이 강을 거슬러 올라와 유비와 합쳤다." + extra + " 성도를 열흘 남짓 에워싸자 유장은 '백성이 더 피를 흘리게 할 수 없다'며 "
            "성문을 열고 항복했다. 유비는 익주목이 되었고, 유장은 공안으로 보내졌다.",
            "유비가 마침내 촉을 얻었다더라.")


# ------------------------------------------------------------ 215~217

def _hanzhong_zhanglu(world):
    xy = K(world, "xiahouyuan")
    if xy and xy["alive"] and xy["id"] != world.player_id:
        xy["faction"] = "조조군"
        make_army(world, "xiahouyuan", "하후연의 한중군", "조조군", "hanjung", 30000, training=65, morale=70)
    _fac(world, "조조군", "zhanghe", to="hanjung")
    return ("조조가 몸소 양평관을 넘어 한중을 쳤다. 오두미도의 장로는 창고를 봉해 두고 달아났다가 항복했다. "
            "조조는 하후연과 장합을 남겨 한중을 지키게 했다. 사마의가 '이 틈에 촉을 치자' 했으나 조조는 '농을 얻고 또 촉을 바라는가' 하고 돌아섰다.",
            "조조가 한중을 먹었다더라. 촉이 코앞이다.")


def _xiangshui(world):
    _note(world, ["guanyu", "lusu"], "관우가 칼 한 자루만 차고 노숙과 만났다(단도회)는 정사 노숙전에도 있다", "정사")
    return ("손권이 형주를 돌려 달라 하자 유비가 '양주를 얻으면 주겠다' 했다. 손권은 여몽을 보내 장사·계양·영릉을 빼앗았고, 관우와 노숙이 칼 한 자루씩만 차고 만나 따졌다. "
            "마침 조조가 한중을 쳤다는 소식에 유비는 상수를 경계로 형주를 나누기로 했다.",
            "형주를 두고 손유가 칼을 맞댔다더라.")


def _hefei(world):
    sa = _army(world, "sunquan")
    zl = alive(world, "zhangliao")
    if sa:
        _relocate(world, sa, "gugang")
    hf = make_army(world, "zhangliao", "합비의 수비군", "조조군", "gugang", 7000, training=85, morale=85) if zl else None
    fought = _clash(world, sa, hf, "hefei") if hf else False
    if sa and not fought:
        sa["troops"] = int(sa["troops"] * 0.75)
        sa["morale"] = max(20, sa["morale"] - 25)
    if zl:
        text = ("손권이 십만 군사로 합비를 에워쌌다. 성을 지키던 장료는 날랜 군사 팔백을 뽑아 소를 잡아 먹이고, 새벽에 갑옷을 입고 앞장서 적진으로 뛰어들어 "
                "'장료가 여기 있다!' 외치며 수십 명을 베고 손권의 깃발 아래까지 쳐들어갔다. 손권은 무덤 위로 올라가 긴 창으로 몸을 지켰다. "
                "열흘 넘게 성을 떨어뜨리지 못한 손권이 물러나다 소요진에서 장료에게 다시 덮쳐져, 다리가 끊긴 물을 말을 달려 뛰어넘어 겨우 살았다.")
        _note(world, ["zhangliao"], "강동에서 아이 울음을 그치게 할 때 '장료가 온다' 했다는 것은 후대의 이야기", "연의")
    else:
        text = "손권이 십만 군사로 합비를 에워쌌으나, 성을 지키던 조조의 장수들이 굳게 버티자 열흘 만에 물러났다."
    return (text, "합비에서 팔백 명이 십만을 흔들었다더라.")


def _weiwang(world):
    K(world, "caocao")["title"] = "위왕"
    return ("천자가 조조를 위왕으로 높였다. 조조는 천자의 깃발을 세우고 드나들 때 길을 비우게 했다.", "조조가 왕이 되었다더라. 이제 한 걸음 남았다.")


def _lusu_death(world):
    kill(world, "lusu", "병으로 마흔여섯에 세상을 떠났다")
    lm = K(world, "lumeng")
    if lm and lm["alive"] and lm["id"] != world.player_id:
        lm["faction"] = "손권군"
        move(world, "lumeng", "gangha")
        _office(world, "lumeng", "janggun", "천하", title="한창태수 좌호군", appointer="손권")
    return ("노숙이 병으로 죽었다. 손권은 몸소 상을 치르며 울었다. 그 자리는 여몽이 이었다. 일찍이 노숙은 글을 읽어 사람이 달라진 여몽을 보고 "
            "'이제는 오하의 아몽이 아니다' 했고, 여몽은 '선비는 사흘을 떨어져 있으면 눈을 비비고 다시 보아야 한다' 했었다.",
            "강동의 노숙이 죽었다더라. 이제 형주가 시끄러워지겠다.")


def _caopi_heir(world):
    cp = K(world, "caopi")
    cp["faction"] = "조조군"
    move(world, "caopi", "wigun")
    cp["title"] = "위의 태자"
    return ("조조가 오래 망설인 끝에 맏아들 조비를 태자로 세웠다. 글재주로 아버지의 사랑을 받던 조식은 술에 빠져 일을 그르친 뒤 밀려났다.",
            "위의 뒤는 조비로 정해졌다더라.")


# ------------------------------------------------------------ 218~220

def _dingjunshan(world):
    shu = _army(world, "liubei")
    hz = _army(world, "xiahouyuan")
    if shu:
        _relocate(world, shu, "hanjung")
    fought = _clash(world, shu, hz, "dingjunshan")
    by = alive(world, "huangzhong")
    kill(world, "xiahouyuan", "정군산에서 " + ("황충의 칼에" if by else "유비의 군사들에게") + " 목이 베였다")
    if by:
        from engine import death
        death.record(world, K(world, "xiahouyuan"), kind="전사", killer=K(world, "huangzhong")["id"])
    if hz and not fought:
        _collapse(world, hz)
    fz = "법정의 꾀대로 " if alive(world, "fazheng") else ""
    return (f"유비가 한중으로 나아가 정군산에 진을 쳤다. {fz}높은 곳에서 기다리다 하후연이 녹각(목책)을 고치러 나온 틈에 북을 울려 내리치니, "
            + ("노장 황충이 앞장서 하후연을 베었다." if by else "하후연이 목이 떨어졌다.") + " 위의 장수들은 장합을 우두머리로 삼아 겨우 물러났다.",
            "정군산에서 하후연이 죽었다더라. 늙은 장수 하나가 백정처럼 베었다고.")


def _hanzhong_king(world):
    _take(world, "익주", "유비군")
    K(world, "liubei")["title"] = "한중왕"
    _office(world, "guanyu", "janggun", "천하", title="전장군", appointer="한중왕")
    return ("조조가 몸소 장안에서 사곡을 넘어 왔으나, 유비는 험한 곳을 지키며 싸우지 않았다. 조조는 '계륵'이라는 말만 남기고 군사를 거두었다. "
            "유비는 한중왕이 되었다. 관우를 전장군, 장비를 우장군, 마초를 좌장군, 황충을 후장군으로 삼았다.",
            "유비가 왕이 되었다더라. 조조와 같은 자리에 섰다고.")


def _fancheng(world):
    gy = _army(world, "guanyu") or next((a for a in world.armies if a["alive"] and a["faction"] == "유비군" and a.get("name") == "관우의 형주군"), None)
    if gy:
        _relocate(world, gy, "namyang")
    yj = alive(world, "yujin")
    pd = alive(world, "pangde")
    text = "관우가 형주의 군사를 이끌고 북으로 올라가 번성의 조인을 에워쌌다. 가을 장마에 한수가 넘쳐"
    if yj:
        K(world, "yujin")["faction"] = None
        move(world, "yujin", "namgun")
        text += " 구원 온 우금의 일곱 군이 모두 물에 잠기니, 우금은 항복했다."
    else:
        text += " 구원 온 위의 일곱 군이 모두 물에 잠겼다."
    if pd:
        kill(world, "pangde", "번성 싸움에서 관우에게 사로잡혀 끝내 무릎을 꿇지 않고 목이 베였다")
        text += " 방덕은 둑 위에서 활이 다하도록 싸우다 사로잡혀 '나는 나라를 위해 죽을 귀신이 될지언정 적의 장수가 되지 않겠다' 하며 목을 내밀었다."
    text += (" 관우의 이름이 중원을 흔들어 조조는 허도를 옮길 생각까지 했으나, 사마의와 장제가 '손권은 관우가 뜻을 이루는 것을 반기지 않을 것'이라며 손권과 손잡자고 했다. "
             "이 무렵 관우는 팔에 맞은 독화살 때문에 의원이 살을 째고 뼈를 긁었는데, 술을 마시고 고기를 베어 먹으며 태연히 이야기를 나누었다.")
    _note(world, ["guanyu"], "뼈를 긁은 의원이 화타라는 것은 연의. 정사에는 의원의 이름이 없다", "연의")
    return (text, "관운장이 칠군을 물에 빠뜨렸다더라. 조조가 도읍을 옮긴다는 말까지 돈다.")


def _jingzhou_lost(world):
    kill(world, "guanyu", "맥성에서 달아나다 임저에서 손권의 군에게 사로잡혀 아들 관평과 함께 목이 베였다")
    from engine import death
    lm = K(world, "lumeng")
    death.record(world, K(world, "guanyu"), note="여몽이 백의도강으로 형주를 빼앗아 퇴로를 끊은 일이었다.", behind=lm["id"] if lm else None)
    gy = next((a for a in world.armies if a["alive"] and a.get("name") == "관우의 형주군"), None)
    _collapse(world, gy)
    _take(world, "형주", "손권군")
    _war(world, "손권군", "유비군")
    _peace(world, "손권군", "조조군")
    from engine.history3 import add_feud
    add_feud(world, "유비군", "손권군", "liubei")  # 의형제의 원수: 유비가 살아 있는 동안 (이릉으로 이어지는 원한)
    return ("관우가 번성에 매여 있는 사이, 여몽이 병을 핑계로 물러난 척하고 정병을 상인의 옷으로 꾸며 배에 숨겨 강을 건넜다. 강가의 봉화대를 하나씩 덮쳐 "
            "소식이 닿지 못하게 하고, 공안의 사인과 강릉의 미방이 항복하니 형주가 하룻밤에 손권의 것이 되었다. 여몽은 성안 백성의 물건 하나 건드리지 않아, "
            "관우의 군사들은 집이 무사하다는 소식에 싸울 뜻을 잃고 흩어졌다. 관우는 맥성으로 달아났다가 임저에서 사로잡혀 아들 관평과 함께 목이 베였다.",
            "관운장이 죽었다더라. 형주가 강동의 것이 되었다고.")


def _lumeng_death(world):
    kill(world, "lumeng", "형주를 빼앗고 얼마 안 되어 병으로 세상을 떠났다")
    _note(world, ["lumeng"], "관우의 혼령이 씌어 죽었다는 것은 연의", "연의")
    return ("형주를 빼앗은 공으로 남군태수가 된 여몽이 얼마 안 되어 병으로 죽었다. 손권은 몹시 슬퍼했다.", "여몽이 관공의 원혼에 씌어 죽었다더라.")


def _caocao_death(world):
    kill(world, "caocao", "낙양에서 병으로 예순여섯에 세상을 떠났다")
    cp = K(world, "caopi")
    a = next((x for x in world.armies if x["alive"] and x["faction"] == "조조군" and x.get("name", "").startswith("조조의 군")), None) \
        or max((x for x in world.armies if x["alive"] and x["faction"] == "조조군"), key=lambda x: x["troops"], default=None)
    if cp and cp["alive"] and a:
        a["commander"] = cp["id"]
        cp["army"] = a["id"]
        a["name"] = "위의 군"
        cp["title"] = "위왕"
        _office(world, "caopi", "seungsang", "천하", appointer="천자")
    _note(world, ["caocao"], "관우의 머리를 받은 뒤 두통이 심해졌고 화타를 죽였다는 것은 연의의 순서", "연의")
    return ("위왕 조조가 낙양에서 병으로 죽었다. 예순여섯이었다. 그는 '천하가 아직 안정되지 않았으니 옛 법대로 장례를 치르지 말고, 금은보화를 묻지 말라' 했다. "
            "태자 조비가 위왕과 승상의 자리를 이었다.",
            "조조가 죽었다! 천하의 간웅이 마침내 눈을 감았다더라.")


def _han_end(world):
    from engine import offices as OF
    lx = K(world, "liuxie")
    if lx and lx["alive"]:
        if lx.get("office"):
            OF.dismiss(world, lx["id"], "선양함", quiet=True)
        lx["title"] = "산양공"
    _office(world, "caopi", "emperor", "천하", title="위 황제", appointer="한의 선양")
    rename_faction(world, "조조군", "위")
    return ("한의 천자가 조비에게 자리를 물려주었다. 조비는 번양의 수선대에 올라 황제가 되고 나라 이름을 위, 연호를 황초라 했다. 도읍은 낙양이다. "
            "헌제는 산양공이 되었다. 고조가 나라를 연 지 사백여 년, 한은 이렇게 끝났다.",
            "한나라가 끝났다더라. 이제 천하에는 위가 있다.")


# ------------------------------------------------------------ 사건표

EVENTS5 = [
    E("jingnan", (209, 1, 15), 120, "jangsa", "정사+연의", lambda w: fired(w, "chibi") and alive(w, "liubei"), _jingnan),
    E("pangtong_joins", (209, 6, 1), 180, "jangsa", "정사", lambda w: fired(w, "jingnan") and alive(w, "pangtong", "liubei"), _pangtong_joins),
    E("jiangling", (209, 12, 1), 90, "namgun", "정사", lambda w: fired(w, "chibi") and not _standoff(w) and alive(w, "zhouyu"), _jiangling),
    E("liubei_marriage", (209, 12, 15), 120, "jangsa", "정사+연의",
      lambda w: fired(w, "jingnan") and _wu(w) and alive(w, "liubei", "sunshangxiang"), _liubei_marriage),
    E("zhouyu_death", (210, 12, 1), 60, "pagun", "정사+연의", lambda w: (fired(w, "jiangling") or _standoff(w)) and alive(w, "zhouyu"), _zhouyu_death),
    E("jingzhou_loan", (210, 12, 20), 120, "namgun", "정사",
      lambda w: fired(w, "jingnan") and _wu(w) and not _standoff(w) and alive(w, "liubei") and not alive(w, "zhouyu") and alive(w, "lusu"), _jingzhou_loan),
    E("tongguan", (211, 7, 1), 90, "hongnong", "정사+연의", lambda w: alive(w, "caocao", "machao") and fired(w, "chengxiang") and not w.battle,
      _tongguan),
    E("liubei_into_shu", (211, 12, 1), 120, "gwanghan", "정사",
      lambda w: (fired(w, "jingzhou_loan") or fired(w, "jingnan")) and alive(w, "liubei", "liuzhang"), _liubei_into_shu),
    E("mateng_executed", (212, 5, 1), 60, "wigun", "정사", lambda w: fired(w, "tongguan") and alive(w, "mateng", "caocao"), _mateng_executed),
    E("xunyu_death", (212, 10, 1), 90, "gugang", "정사+연의", lambda w: alive(w, "xunyu", "caocao") and fired(w, "chengxiang"), _xunyu_death),
    E("liubei_turns", (212, 12, 1), 90, "gwanghan", "정사", lambda w: fired(w, "liubei_into_shu") and alive(w, "liubei", "liuzhang"), _liubei_turns),
    E("ruxukou", (213, 1, 15), 60, "gugang", "정사", lambda w: alive(w, "caocao") and _wu(w) and fired(w, "chibi"), _ruxukou),
    E("weigong", (213, 5, 1), 60, "wigun", "정사", lambda w: alive(w, "caocao") and fired(w, "chengxiang"), _weigong),
    E("pangtong_death", (214, 4, 1), 60, "gwanghan", "정사+연의", lambda w: fired(w, "liubei_turns") and alive(w, "pangtong"), _pangtong_death),
    E("chengdu", (214, 6, 1), 120, "chokgun", "정사", lambda w: fired(w, "liubei_turns") and alive(w, "liubei", "liuzhang") and not w.battle,
      _chengdu),
    E("xiangshui", (215, 5, 1), 90, "jangsa", "정사", lambda w: fired(w, "chengdu") and fired(w, "jingzhou_loan") and _wu(w) and alive(w, "liubei"),
      _xiangshui),
    E("hanzhong_zhanglu", (215, 7, 1), 90, "hanjung", "정사", lambda w: alive(w, "caocao") and fired(w, "chengxiang"), _hanzhong_zhanglu),
    E("hefei", (215, 8, 1), 90, "gugang", "정사+연의", lambda w: _wu(w) and alive(w, "caocao") and fired(w, "chibi") and not w.battle, _hefei),
    E("weiwang", (216, 5, 1), 60, "wigun", "정사", lambda w: alive(w, "caocao") and fired(w, "weigong"), _weiwang),
    E("lusu_death", (217, 6, 1), 120, "gangha", "정사", lambda w: alive(w, "lusu") and fired(w, "chibi"), _lusu_death),
    E("caopi_heir", (217, 10, 1), 90, "wigun", "정사", lambda w: alive(w, "caocao", "caopi") and fired(w, "weiwang"), _caopi_heir),
    E("dingjunshan", (219, 1, 15), 90, "hanjung", "정사+연의",
      lambda w: fired(w, "chengdu") and fired(w, "hanzhong_zhanglu") and alive(w, "liubei", "xiahouyuan") and not w.battle, _dingjunshan),
    E("hanzhong_king", (219, 7, 1), 90, "hanjung", "정사", lambda w: fired(w, "dingjunshan") and alive(w, "liubei"), _hanzhong_king),
    E("fancheng", (219, 8, 1), 90, "namyang", "정사+연의", lambda w: fired(w, "jingzhou_loan") and alive(w, "guanyu") and not w.battle, _fancheng),
    E("jingzhou_lost", (219, 12, 1), 60, "namgun", "정사+연의",
      lambda w: fired(w, "fancheng") and _wu(w) and alive(w, "guanyu", "lumeng") and not w.battle, _jingzhou_lost),
    E("lumeng_death", (219, 12, 25), 60, "namgun", "정사+연의", lambda w: fired(w, "jingzhou_lost") and alive(w, "lumeng"), _lumeng_death),
    E("caocao_death", (220, 1, 23), 30, "hanam", "정사+연의", lambda w: alive(w, "caocao") and fired(w, "weiwang"), _caocao_death),
    E("han_end", (220, 10, 28), 90, "hanam", "정사", lambda w: fired(w, "caocao_death") and alive(w, "caopi", "liuxie"), _han_end),
]
