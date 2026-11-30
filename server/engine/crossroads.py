"""역사의 갈림길 — 연의대로 흘러가되, 주인공이 그 자리에 있으면 끼어들 수 있다.

- 조짐: 큰 사건 며칠 앞, 그 자리에 있는 사람만 보고 듣는 낌새가 먼저 온다 (미래를 아는 것이 아니라 눈치로 안다).
- 그 자리에 있어야 한다: 그 고을(또는 바로 옆)에 있거나, 그 세력에 몸담았거나, 당사자와 아는 사이이거나, 이름이 높아야 한다.
- 갈림길: 처지에 맞는 선택 (장교는 아뢰고, 무력이 높으면 몸으로 막고, 눈치가 좋으면 먼저 살핀다).
  역사 인물은 연의 성격대로 듣는다: 하진은 우유부단, 손견·손책은 자신만만, 관우는 오만, 조조는 의심 많되 여색과 기쁨에 눈이 가린다.
- 결과
  block  — 그 사건이 일어나지 않는다. 뒤 사건들은 조건이 안 맞으면 저절로 사라지고, AI 역사 연출가가 빈자리를 채운다.
  asis   — 연의대로 일어난다 (주인공이 함께 있었다는 기록만 남는다).
  branch — 일어나되 다르게 끝난다 (전위는 죽어도 조앙은 산다 따위).
- 사건 쪽 고리: history.check()가 override()를 물어 막힌 사건은 건너뛰고, 비튼 사건은 다른 함수로 일으킨다.
- 숫자는 드러내지 않는다. 주인공이 죽으면 끝.
"""

from contextlib import contextmanager

from data.regions import REGIONS
from engine.world import clamp, josa

PHASE = "fork"
SCENE = "fork_scene"


def _p(world):
    return world.player


def K(world, key):
    from engine.history import K as _K
    return _K(world, key)


def alive(world, *keys):
    from engine.history import alive as _a
    return _a(world, *keys)


def fired(world, eid):
    return eid in world.history["fired"]


def _xr(world):
    return world.history.setdefault("xr", {})


def _attr(world, k):
    return _p(world)["attributes"][k]


def _roll(world, odds):
    return world.rng.random() < clamp(odds, 0.03, 0.92)


def _serves(world, key):
    """주인공이 그 사람의 군(세력)에 몸담고 있는가."""
    from engine import military as M
    c = K(world, key)
    a = M.army_of(world, world.player_id)
    if not c or not a or not a["alive"]:
        return False
    return a.get("commander") == c["id"] or (c.get("faction") and a.get("faction") == c.get("faction"))


def _near(world, rid, n=1):
    from engine import wanted
    loc = _p(world).get("location")
    return bool(loc) and wanted.hops(loc, rid) <= n


def _knows(world, key):
    c = K(world, key)
    return bool(c) and world.rel(world.player_id, c["id"]).get("met")


def _standing(world):
    from engine import edicts
    return edicts.standing(world)


def _trust(world, key):
    c = K(world, key)
    return world.rel(c["id"], world.player_id)["trust"] if c else 0


def _nm(world, key):
    c = K(world, key)
    if c:
        world.rel(world.player_id, c["id"]).update({"knows_name": True})
    return c["name"] if c else key


@contextmanager
def _hidden(world, *keys):
    """원래 사건 함수를 돌리되, 이 사람들은 그 자리에 없었던 것처럼 (죽이지도, 글에 쓰지도 않게) 한다."""
    saved = []
    for k in keys:
        c = K(world, k)
        if c and c["alive"]:
            c["alive"] = False
            saved.append(c)
    try:
        yield
    finally:
        for c in saved:
            c["alive"] = True


def _credit(world, key, merit, what, deed):
    """역사를 바꾼 공: 공과 고마움, 그리고 세상에 남는 기록."""
    from engine import military as M
    p = _p(world)
    if merit:
        M.add_merit(world, p["id"], merit, what)
    c = K(world, key) if key else None
    if c and c["alive"]:
        world.adjust(c["id"], p["id"], affection=25, trust=25, respect=20)
        world.rel(c["id"], p["id"]).update({"met": True, "knows_name": True})
        world.rel(p["id"], c["id"]).update({"met": True, "knows_name": True})
    world.add_chronicle(deed)
    world.log_event("history_changed", [p["id"]] + ([c["id"]] if c else []), [deed], visibility="public", source="갈림길")


def _hurt(world, lo, hi, what):
    from engine import towns
    towns._hurt(world, lo, hi, what)


# ================================================================ 갈림길들

# ---------------------------------------------------------------- 189 하진의 입궁
def _hejin_who(w):
    if not (_near(w, "hanam", 0)):
        return None
    if _knows(w, "hejin") or _serves(w, "hejin") or _standing(w) >= 1 or _knows(w, "yuanshao") or _knows(w, "caocao"):
        return "near"
    return None


def _hejin_omen(w, role):
    return ("궁에서 흘러나온 말이 낙양 저잣거리를 돌았다. 하태후가 대장군 하진을 궁으로 부른다고 했다. "
            "그런데 장양·단규의 무리가 며칠째 가덕전 문 뒤로 칼 찬 자들을 들인다는 말이 함께 돌았다. 환관을 없애겠다고 장수들을 불러 모은 대장군이, "
            "이제 그 환관들이 있는 궁 안으로 홀로 들어간다는 것이다.")


def _hejin_choices(w, role):
    out = []
    if _knows(w, "hejin") or _standing(w) >= 1:
        out.append(("x_warn", "대장군을 찾아가 궁에 들지 말라고 말린다", "하진은 우유부단하다. 말을 들을지 모른다"))
    if _knows(w, "yuanshao") or _knows(w, "caocao"):
        out.append(("x_ally", "원소·조조에게 알려 군사를 이끌고 궁문을 지키게 한다", "궁문 밖에서 기다리다 일이 나면 쳐들어간다"))
    if _attr(w, "무력") >= 70:
        out.append(("x_guard", "칼을 차고 대장군을 따라 궁문 안까지 들어간다", "무력으로 막는다. 목숨이 걸린 일이다"))
    out.append(("x_none", "궁 안의 일이다. 몸을 사린다", ""))
    return out


def _hejin_resolve(w, cid, role):
    hj = _nm(w, "hejin")
    if cid == "x_warn":
        if _roll(w, 0.15 + _attr(w, "매력") / 350 + _attr(w, "지력") / 400 + _trust(w, "hejin") / 200):
            _credit(w, "hejin", 12, "하진의 입궁을 말림", "하진을 말려 궁에 들지 않게 했다. 십상시가 꾸민 덫은 비었다.")
            return ([f"{josa(hj, '을/를')} 찾아가 무릎을 꿇었다. '궁 안은 환관들의 소굴입니다. 부르시는 것이 태후의 뜻인지 장양의 뜻인지 누가 압니까.' "
                     f"{josa(hj, '은/는')} 한참 망설이다가 끝내 입궁을 미루었다. 그리고 그 대신 원소에게 군사를 주어 궁을 치게 했다."], "branch:hejin_death")
        return ([f"{josa(hj, '을/를')} 찾아가 말렸다. '태후께서 부르시는데 무슨 일이 있겠는가.' {josa(hj, '은/는')} 웃어넘겼다."], "asis")
    if cid == "x_ally":
        if _roll(w, 0.3 + _attr(w, "지력") / 300):
            _credit(w, "yuanshao", 10, "궁문을 지키게 함", "원소에게 알려 궁문을 지키게 했다. 칼이 떨어지기 전에 문이 부서졌다.")
            return ["원소를 찾아가 일렀다. 원소가 날랜 군사 오백을 이끌고 궁문 밖을 지켰다. 하진이 들어간 지 얼마 안 되어 안에서 비명이 들리자 "
                    "원소의 군사가 문을 부수고 쳐들어갔다. 칼이 하진의 목에 닿기 직전이었다."], "branch:hejin_death"
        return (["원소에게 알렸다. 원소는 군사를 이끌고 궁문 밖을 지켰지만, 문이 닫힌 뒤였다. 안에서 무슨 일이 벌어지는지 알 길이 없었다."], "asis")
    if cid == "x_guard":
        if _roll(w, (_attr(w, "무력") - 50) / 60):
            _credit(w, "hejin", 15, "가덕전에서 하진을 구함", "가덕전 문 앞에서 환관의 칼을 막아 하진을 구했다.")
            return (["대장군의 수레 뒤를 따라 궁문 안으로 들어갔다. 가덕전 앞에서 문이 닫히자마자 휘장 뒤에서 칼 든 자들이 뛰쳐나왔다. "
                     f"맨 앞의 칼을 쳐내고 {josa(hj, '을/를')} 등 뒤로 감싼 채 문짝을 걷어찼다. 문밖의 군사들이 함성을 지르며 몰려들어왔다."], "branch:hejin_death")
        _hurt(w, 20, 35, "칼에 베인 상처")
        return (["대장군을 따라 들어가려 했지만 궁문에서 가로막혔다. 억지로 밀고 들어가다 환관의 무리에게 칼을 맞고 쓰러졌다. 정신을 잃기 전, 문 안쪽에서 비명이 들렸다."], "asis")
    return (["궁 안의 일에 끼어들 처지가 아니었다. 문을 걸어 잠그고 밖을 살폈다."], "ignore")


def _br_hejin(world):
    """하진이 산다: 십상시가 먼저 쓸려 나간다."""
    from engine.history import kill, move, sec
    kill(world, "zhangrang", "궁에 쳐들어온 원소의 군사에게 쫓겨 강에 몸을 던져 죽었다")
    sec(world, ["hanam"], -15)
    for k in ("yuanshao", "yuanshu"):
        move(world, k, "hanam")
    # 하진은 도성의 군사를 쥔 군웅이 되고, 부름을 받고 왔던 동탁은 도성에 들지 못한 채 하동에 눌러앉는다
    from engine.history import make_army
    from engine.history3 import _army, _fac, _war, _relocate, _set_faction, _land
    if alive(world, "hejin") and not _army(world, "hejin"):
        make_army(world, "hejin", "대장군의 군", "하진군", "hanam", 30000, training=50, morale=60)
    K(world, "hejin")["faction"] = "하진군"
    _land(world, "사례", "하진군")  # 도성 둘레(사례)는 대장군의 땅, 서량(양주)은 동탁의 뒷배
    if alive(world, "dongzhuo"):
        _land(world, "양주(涼州)", "동탁군")
    text_dz = ""
    if alive(world, "dongzhuo"):
        dza = _army(world, "dongzhuo") or make_army(world, "dongzhuo", "동탁군", "동탁군", "hedong", 20000, training=70, morale=70)
        _set_faction(world, dza, "동탁군", "동탁군")
        _relocate(world, dza, "hedong")
        K(world, "dongzhuo")["faction"] = "동탁군"
        _fac(world, "동탁군", "lijue", "guosi", "zhangji", "huaxiong", "liru", to="hedong")
        _war(world, "하진군", "동탁군")
        text_dz = " 부름을 받고 오던 동탁은 물러가라는 조서를 받고도 군사를 돌리지 않고, 하동에 눌러앉아 낙양을 노려본다."
    return ("하진을 죽이려던 장양·단규의 덫이 빗나갔다. 원소와 원술이 군사를 이끌고 궁에 쳐들어가 환관을 보이는 대로 죽였다. "
            "장양은 소제와 진류왕을 끌고 북망산으로 달아나다 강물에 몸을 던졌다. 대장군 하진은 살아남아 조정을 쥐었다." + text_dz,
            "십상시가 씨가 말랐다더라. 대장군은 멀쩡하고.")


# ---------------------------------------------------------------- 189 여포와 적토마
def _lvbu_who(w):
    if not _near(w, "hanam", 0) or not alive(w, "dingyuan", "lvbu"):
        return None
    if _serves(w, "dingyuan") or _knows(w, "dingyuan") or _knows(w, "lvbu"):
        return "near"
    return None


def _lvbu_omen(w, role):
    return ("밤마다 동탁 쪽 사람 하나가 정원의 군영을 드나들었다. 여포와 같은 고을 사람 이숙이라 했다. 오늘은 불덩이처럼 붉은 말 한 필을 끌고 왔다. "
            "하루에 천 리를 간다는 말이었다. 수레에는 금과 구슬이 실려 있었다. 여포의 군막에서 늦도록 웃음소리가 새어 나왔다.")


def _lvbu_choices(w, role):
    out = [("x_warn", "정원에게 이숙이 드나드는 일을 알린다", "정원은 여포를 아들처럼 믿는다")]
    if _attr(w, "무력") >= 65:
        out.append(("x_cut", "돌아가는 이숙을 길목에서 붙잡는다", "이숙을 잡으면 꾀가 드러난다"))
    if _knows(w, "lvbu"):
        out.append(("x_talk", "여포를 찾아가 의리를 들어 마음을 돌린다", "여포는 재물과 말에 약하다"))
    out.append(("x_none", "남의 군영 일이다. 모른 척한다", ""))
    return out


def _lvbu_resolve(w, cid, role):
    dy, lb = _nm(w, "dingyuan"), _nm(w, "lvbu")
    if cid == "x_warn":
        if _roll(w, 0.2 + _attr(w, "지력") / 300 + _trust(w, "dingyuan") / 200):
            _credit(w, "dingyuan", 12, "정원에게 여포의 일을 알림", "이숙의 꾀를 정원에게 알려 정원이 살았다.")
            return ([f"{dy}에게 고했다. {josa(dy, '은/는')} 처음엔 믿지 않다가, 여포의 군막 앞에 묶인 붉은 말을 보고 낯빛이 변했다. "
                     "그날 밤 군막 둘레에 믿을 만한 군사를 세우고 여포를 불러 꾸짖었다. 여포는 고개를 숙였지만 눈빛은 차가웠다."], "branch:dongzhuo_luoyang")
        return ([f"{dy}에게 고했지만 {josa(dy, '은/는')} 웃었다. '봉선은 내 아들이나 다름없다. 쓸데없는 말을 하지 마라.'"], "asis")
    if cid == "x_cut":
        if _roll(w, (_attr(w, "무력") - 40) / 70):
            _credit(w, "dingyuan", 12, "이숙을 붙잡음", "길목에서 이숙을 붙잡아 동탁의 꾀를 드러냈다.")
            return (["새벽 길목에 숨어 있다가 돌아가는 이숙의 말고삐를 낚아챘다. 품에서 동탁의 글이 나왔다. 정원을 베어 오면 벼슬을 주겠다는 글이었다. "
                     f"그 글을 들고 {dy}에게 갔다. 여포의 일은 그날로 끝났다."], "branch:dongzhuo_luoyang")
        _hurt(w, 10, 20, "몽둥이에 맞은 멍")
        return (["길목에서 이숙을 막아섰지만, 호위하던 자들에게 둘러싸여 얻어맞고 쓰러졌다. 이숙은 유유히 낙양으로 돌아갔다."], "asis")
    if cid == "x_talk":
        if _roll(w, 0.06 + _attr(w, "매력") / 600):
            _credit(w, "lvbu", 15, "여포의 마음을 돌림", "여포를 설득해 적토마를 돌려보내게 했다.")
            return ([f"{josa(lb, '을/를')} 찾아가 술잔을 나누며 의리를 말했다. 아비를 판 자를 천하가 무어라 부르겠느냐고. "
                     f"{josa(lb, '은/는')} 오래 말이 없다가, 이튿날 붉은 말을 이숙에게 돌려보냈다."], "branch:dongzhuo_luoyang")
        return ([f"{josa(lb, '은/는')} 술잔을 내려놓고 코웃음을 쳤다. '의리로 배가 부르던가?' 그 눈은 문밖에 묶인 붉은 말에 가 있었다."], "asis")
    return (["남의 군영 일에 끼어들 까닭이 없었다."], "ignore")


def _br_dongzhuo_luoyang(world):
    """동탁은 낙양에 들되, 정원은 산다 (여포는 정원 곁에 남는다)."""
    from engine.history2 import _dongzhuo_luoyang
    with _hidden(world, "lvbu"):
        text, rumor = _dongzhuo_luoyang(world)
    return (text + " 그러나 동탁이 정원의 주부 여포를 꾀어 정원을 죽이려던 일은 미리 드러났다. 정원은 병주의 군사를 거느린 채 동탁과 맞서고 있다.",
            "동탁이 도성에 들었지만, 병주의 정원이 아직 버틴다더라.")


# ---------------------------------------------------------------- 189 조조의 칠성검
def _cc_who(w):
    if not _near(w, "hanam", 0) or not alive(w, "caocao", "dongzhuo"):
        return None
    return "near" if (_knows(w, "caocao") or _knows(w, "wangyun")) else None


def _cc_omen(w, role):
    return ("사도 왕윤의 생일 잔치에서 대신들이 동탁의 일을 두고 얼굴을 가리고 울었다는 말이 돌았다. 그 자리에서 홀로 웃은 사람이 있었다. 효기교위 조조였다. "
            "며칠 뒤 조조가 왕윤에게서 칠성보도를 빌려 갔다는 이야기를 들었다. 그러고는 당신을 찾아와 눈짓으로 사람을 물렸다. '내일 아침 상부에 들어가오.'")


def _cc_choices(w, role):
    out = []
    if _attr(w, "무력") >= 60:
        out.append(("x_join", "조조와 함께 동탁의 침소에 들어간다", "동탁 곁에는 여포가 있다"))
    out.append(("x_stop", "조조를 말린다. 때가 아니다", ""))
    out.append(("x_betray", "동탁에게 이 일을 고한다", "조조는 죽거나 달아난다. 동탁은 상을 내린다"))
    out.append(("x_none", "들은 것을 잊는다", ""))
    return out


def _cc_resolve(w, cid, role):
    from engine import life, wanted
    from engine.history import kill
    p = _p(w)
    if cid == "x_join":
        if _roll(w, 0.08 + _attr(w, "무력") / 500):
            kill(w, "dongzhuo", f"상부 침소에서 {josa(p['name'], '과/와')} 조조의 칼에 죽었다")
            dz = K(w, "dongzhuo")
            from engine import death
            death.record(w, dz, kind="살해", killer=p["id"])
            _credit(w, "caocao", 40, "동탁을 벰", "조조와 함께 상부에 들어가 동탁을 베었다.")
            wanted.post(w, "관원 살해", "hanam", reach=2, case_id=None)  # 동탁의 무리(여포·이각·곽사)가 낙양에 남아 있다
            return (["이튿날 아침 조조와 함께 상부에 들었다. 여포가 말을 고르러 나간 사이, 동탁은 침상에 돌아누워 있었다. 조조가 칠성보도를 빼는 순간 "
                     "동탁이 거울 속에서 그것을 보고 몸을 돌렸다. 그 틈에 당신이 뛰어들어 칼을 그의 가슴에 꽂았다. 살찐 몸이 침상에서 굴러떨어졌다. "
                     "둘은 피 묻은 칼을 감추고 말을 달려 성을 빠져나왔다. 뒤에서 동탁이 죽었다는 고함이 퍼졌다."], "block")
        wanted.post(w, "관원 살해", "hanam", reach=4, case_id=None)
        if _attr(w, "무력") + w.rng.randrange(-20, 21) < 55:
            life.player_dies(w, "동탁을 찌르려다 여포에게 붙잡혀 죽음")
            return (["조조와 함께 침소에 들었지만, 동탁이 거울로 칼을 보았다. 조조는 칼을 바치는 척 무릎을 꿇었고, 당신은 그만 뒤에 남았다. "
                     "돌아온 여포의 창이 당신의 가슴을 꿰뚫었다."], "asis")
        return (["침소에 들었지만 동탁이 거울로 칼을 보았다. 조조는 '보도를 바치러 왔습니다' 하며 무릎을 꿇었고, 둘은 말을 시험해 보겠다며 그대로 성을 빠져나왔다. "
                 "이제 당신도 조조와 함께 쫓기는 몸이다."], "asis")
    if cid == "x_stop":
        return (["조조를 말렸다. 조조는 웃기만 했다. '그대는 그대의 길을 가시오.'"], "asis")
    if cid == "x_betray":
        cc = K(w, "caocao")
        dz = K(w, "dongzhuo")
        w.adjust(dz["id"], p["id"], trust=25, respect=10)
        from engine import military as M
        M.add_merit(w, p["id"], 10, "조조의 꾀를 고함")
        w.adjust(cc["id"], p["id"], resentment=60, trust=-60)
        w.log_event("betrayal", [p["id"], cc["id"]], ["주인공이 조조가 동탁을 찌르려는 일을 동탁에게 고함"], visibility="public", source="갈림길")
        if _roll(w, 0.35):
            kill(w, "caocao", "동탁을 찌르려던 일이 고발되어 붙잡혀 목이 베였다")
            w.add_chronicle("조조의 꾀를 동탁에게 고했다. 조조는 붙잡혀 죽었다.")
            return (["상부에 들어가 고했다. 동탁의 눈이 가늘어졌다. 이튿날 아침, 칠성보도를 품고 들어오던 조조는 문 앞에서 여포에게 붙잡혔다. "
                     "그날 낮 저잣거리에서 조조의 목이 떨어졌다. 동탁은 당신에게 금을 내렸다. 낙양의 선비들은 당신을 보면 침을 뱉었다."], "block")
        w.add_chronicle("조조의 꾀를 동탁에게 고했으나 조조는 달아났다.")
        return (["상부에 들어가 고했다. 그러나 낌새를 챈 조조는 이미 성을 빠져나간 뒤였다. 동탁은 방을 붙여 조조를 쫓게 하고 당신에게 상을 내렸다. "
                 "조조는 이 일을 잊지 않을 것이다."], "asis")
    return (["들은 것을 잊기로 했다."], "ignore")


# ---------------------------------------------------------------- 191 손견의 현산
def _sj_who(w):
    if not alive(w, "sunjian"):
        return None
    if _serves(w, "sunjian") or (_near(w, "namgun", 1) and _knows(w, "sunjian")):
        return "inside" if _serves(w, "sunjian") else "near"
    return None


def _sj_omen(w, role):
    return ("유표를 치는 싸움이 길어졌다. 손견은 이기는 싸움마다 몸소 말을 달려 앞장섰다. 오늘은 황조가 현산으로 달아났다는 말에 몇십 기만 이끌고 쫓겠다고 한다. "
            "그런데 정찰병 하나가 고개를 갸웃했다. 현산 숲이 너무 조용하고, 산 위에 돌무더기가 쌓여 있더라는 것이다.")


def _sj_choices(w, role):
    out = [("x_warn", "손견에게 현산에 매복이 있다고 아뢴다", "손견은 대담하다. 쉽게 멈추지 않는다")]
    if _attr(w, "무력") >= 65:
        out.append(("x_guard", "손견의 곁에 붙어 함께 말을 달린다", "몸으로 막는다"))
    out.append(("x_scout", "먼저 날랜 군사 몇과 현산 숲을 살핀다", "눈치로 찾아낸다"))
    out.append(("x_none", "명을 따라 뒤에서 기다린다", ""))
    return out


def _sj_resolve(w, cid, role):
    sj = _nm(w, "sunjian")
    if cid == "x_warn":
        if _roll(w, 0.15 + _attr(w, "매력") / 400 + _attr(w, "지력") / 400 + _trust(w, "sunjian") / 200):
            _credit(w, "sunjian", 12, "현산의 매복을 알림", "현산의 매복을 아뢰어 손견이 살았다.")
            return ([f"{sj}의 말고삐를 잡고 아뢰었다. {josa(sj, '은/는')} 눈살을 찌푸리다가 정찰병을 다시 보냈다. 숲 속에서 활과 돌을 든 군사들이 튀어나와 달아났다. "
                     "손견은 한참 말이 없다가 당신의 어깨를 쳤다."], "block")
        return ([f"{josa(sj, '은/는')} 웃었다. '황조 따위가 무슨 꾀를 부리겠느냐.' 그러고는 말을 달려 나갔다."], "asis")
    if cid == "x_guard":
        if _roll(w, (_attr(w, "무력") - 45) / 60):
            _credit(w, "sunjian", 15, "현산에서 손견을 구함", "현산에서 날아드는 돌과 화살을 막아 손견을 구했다.")
            _hurt(w, 5, 15, "돌에 맞은 멍")
            return ([f"{sj}의 곁에 붙어 현산 고갯길을 달렸다. 숲에서 북소리가 울리고 돌과 화살이 쏟아졌다. {sj}의 말 앞으로 몸을 날려 방패로 막고, "
                     "고삐를 잡아채 비탈 아래로 끌어내렸다. 어깨가 돌에 맞아 욱신거렸지만 강동의 범은 살았다."], "block")
        _hurt(w, 20, 35, "돌과 화살에 맞은 상처")
        return (["곁에 붙어 달렸지만, 쏟아지는 돌에 말이 거꾸러졌다. 흙바닥에 나뒹굴며 앞을 보니 손견의 머리 위로 돌무더기가 굴러떨어지고 있었다."], "asis")
    if cid == "x_scout":
        if _roll(w, 0.2 + _attr(w, "지력") / 200):
            _credit(w, "sunjian", 10, "현산의 매복을 찾아냄", "현산 숲에 숨은 황조의 군사를 먼저 찾아냈다.")
            return (["새벽에 날랜 군사 몇과 숲을 헤쳤다. 덤불 아래 숨은 궁수들과, 밧줄로 묶어 둔 돌무더기가 보였다. 군사를 돌려 뒤에서 덮치니 매복은 흩어졌다. "
                     "손견이 그 자리에 와 보고는 한동안 말이 없었다."], "block")
        return (["숲을 살폈지만 아무것도 찾지 못하고 돌아왔다. 그사이 손견은 이미 말을 달려 현산으로 들어간 뒤였다."], "asis")
    return (["명대로 뒤에서 기다렸다."], "ignore")


# ---------------------------------------------------------------- 192 연환계
def _lh_who(w):
    if not _near(w, "gyeongjo", 0) or not alive(w, "dongzhuo", "lvbu", "wangyun"):
        return None
    if _serves(w, "dongzhuo"):
        return "dong"
    if _knows(w, "wangyun") or _knows(w, "lvbu") or _standing(w) >= 1:
        return "near"
    return None


def _lh_omen(w, role):
    return ("장안에 이상한 말이 돌았다. 사도 왕윤의 집 가기 초선을 두고 동탁과 여포 사이가 틀어졌다는 것이다. 봉의정에서 여포가 초선을 안고 있다가 "
            "동탁이 던진 화극에 쫓겨났다고도 했다. 그 뒤로 왕윤이 여포를 자주 집으로 부른다. 천자의 병이 나아 동탁이 곧 궁에 하례하러 든다고 한다.")


def _lh_choices(w, role):
    out = []
    if role == "dong":
        out.append(("x_warn", "동탁에게 왕윤과 여포를 조심하라고 아뢴다", "동탁은 여포를 아들로 믿는다"))
    out.append(("x_help", "왕윤을 찾아가 거사를 돕겠다고 한다", "동탁이 죽으면 공이 된다. 뒤탈도 있다"))
    out.append(("x_none", "끼어들지 않는다", ""))
    return out


def _lh_resolve(w, cid, role):
    from engine.history import kill
    p = _p(w)
    if cid == "x_warn":
        if _roll(w, 0.12 + _attr(w, "지력") / 400 + _trust(w, "dongzhuo") / 200):
            kill(w, "wangyun", "여포를 꾀어 동탁을 죽이려던 일이 드러나 목이 베였다")
            lb = K(w, "lvbu")
            if lb and lb["alive"]:
                lb["faction"] = None
                lb["army"] = None
            _credit(w, "dongzhuo", 15, "왕윤의 꾀를 고함", "왕윤의 꾀를 동탁에게 고해 동탁이 살았다. 왕윤은 죽고 여포는 달아났다.")
            return (["동탁에게 아뢰었다. 동탁은 처음엔 화를 냈지만, 곁에 있던 모사 이유가 '사도의 집에서 여포가 밤늦게 나오더라'는 말을 보태자 낯빛이 변했다. "
                     "그날 밤 왕윤의 집에 서량병이 들이닥쳤다. 왕윤은 끌려 나와 목이 베였고, 여포는 창 한 자루를 들고 장안을 빠져나갔다."], "block")
        return (["동탁에게 아뢰었지만 동탁은 손을 저었다. '봉선은 내 아들이다. 다시는 그런 말을 하지 마라.'"], "asis")
    if cid == "x_help":
        _credit(w, "wangyun", 15, "동탁을 없애는 거사에 함께함", "왕윤의 거사에 함께하여 북액문에서 동탁을 쳤다.")
        return (["왕윤을 찾아가 뜻을 밝혔다. 왕윤은 눈물을 흘리며 당신의 손을 잡았다. 거사의 날, 북액문 곁에 군사들과 함께 숨어 동탁의 수레를 기다렸다."], "asis")
    return (["끼어들지 않았다."], "ignore")


# ---------------------------------------------------------------- 193 조숭의 피살
def _cs_who(w):
    if not alive(w, "caosong", "caocao"):
        return None
    if _near(w, "nangya", 1) or (_serves(w, "caocao") and _near(w, "nangya", 3)):
        return "inside" if _serves(w, "caocao") else "near"
    return None


def _cs_omen(w, role):
    return ("낭야에 피난해 있던 조조의 아버지 조숭이 아들이 있는 연주로 떠난다고 했다. 재물을 실은 수레가 백 대가 넘었다. "
            "서주목 도겸이 도위 장개에게 군사 오백을 주어 호위하게 했는데, 장개는 본디 황건의 무리였다 한다. 장개의 군사들이 수레를 보는 눈빛이 심상치 않았다.")


def _cs_choices(w, role):
    out = []
    if _attr(w, "무력") >= 60:
        out.append(("x_guard", "조숭의 수레 행렬을 몸소 따라가 지킨다", "장개의 군사 오백과 함께 간다"))
    out.append(("x_warn", "조숭에게 장개를 믿지 말고 조조의 호위를 기다리라 한다", "조숭은 서두르고 있다"))
    if role == "inside":
        out.append(("x_tell", "조조에게 급히 알려 호위군을 보내게 한다", "조조는 응소를 보냈다"))
    out.append(("x_none", "남의 집 일이다", ""))
    return out


def _cs_resolve(w, cid, role):
    if cid == "x_guard":
        if _roll(w, (_attr(w, "무력") - 40) / 70):
            _credit(w, "caocao", 18, "조숭을 지킴", "장개의 무리를 막아 조조의 아버지 조숭을 살렸다.")
            return (["행렬을 따라갔다. 비가 쏟아지던 밤, 낡은 절에서 묵는데 장개의 군사들이 칼을 빼 들고 몰려들었다. 조숭의 방문 앞을 막아서서 앞장선 자를 베자 "
                     "나머지는 머뭇거리다 수레 몇 대만 끌고 어둠 속으로 달아났다. 조숭 일가는 무사히 연주에 닿았다."], "block")
        _hurt(w, 20, 35, "칼에 베인 상처")
        return (["행렬을 따라갔다. 비 오는 밤 절에서 장개의 군사들이 들이닥쳤다. 혼자서 오백을 당할 수는 없었다. 칼을 맞고 담 밖으로 굴러떨어졌다."], "asis")
    if cid == "x_warn":
        if _roll(w, 0.15 + _attr(w, "매력") / 350 + _attr(w, "지력") / 400):
            _credit(w, "caocao", 12, "조숭을 말림", "조숭을 말려 장개를 따라가지 않게 했다.")
            return (["조숭을 찾아가 장개를 믿지 말라고 일렀다. 조숭은 망설이다가 떠나는 날을 미루었다. 며칠 뒤 장개의 군사들은 빈손으로 돌아갔고, "
                     "조조가 보낸 군사들이 조숭 일가를 맞으러 왔다."], "block")
        return (["조숭은 고개를 저었다. '도겸이 붙여 준 호위인데 무슨 일이 있겠소.' 수레 행렬은 예정대로 떠났다."], "asis")
    if cid == "x_tell":
        if _roll(w, 0.45 + _attr(w, "지력") / 300):
            _credit(w, "caocao", 15, "조숭의 위험을 알림", "조조에게 급히 알려 호위군이 조숭을 맞게 했다.")
            return (["조조에게 달려가 아뢰었다. 조조는 바로 날랜 기병을 보냈다. 기병들이 장개의 무리보다 반나절 먼저 행렬에 닿았다. 조숭 일가는 무사했다."], "block")
        return (["조조에게 아뢰었고, 조조는 태산태수 응소에게 맞으러 가라 했다. 그러나 응소의 군사는 하루가 늦었다."], "asis")
    return (["남의 집 일이었다."], "ignore")


# ---------------------------------------------------------------- 197 완성의 밤
def _wc_who(w):
    if not alive(w, "caocao", "zhangxiu"):
        return None
    if _serves(w, "caocao") and _near(w, "namyang", 1):
        return "inside"
    if _near(w, "namyang", 0) and (_knows(w, "caocao") or _knows(w, "dianwei")):
        return "near"
    return None


def _wc_omen(w, role):
    return ("완성에서 장수가 항복한 뒤로 조조는 장제의 미망인 추씨를 곁에 두고 군영 밖으로 나오지 않았다. 장수의 장수 호거아가 전위와 술을 마시며 "
            "그의 쌍철극을 만지작거리더라는 말이 들렸다. 밤이면 장수의 진영 쪽에서 수레 바퀴 소리가 그치지 않았다.")


def _wc_choices(w, role):
    out = [("x_warn", "조조에게 장수가 딴마음을 품었다고 아뢴다", "조조는 지금 여색에 빠져 있다"),
           ("x_dianwei", "전위에게 오늘 밤 극을 곁에 두라고 이른다", "전위는 사람을 잘 믿는다")]
    if _attr(w, "무력") >= 65:
        out.append(("x_guard", "조조의 군막 곁에서 밤을 새운다", "몸으로 막는다"))
    out.append(("x_none", "모른 척한다", ""))
    return out


def _wc_resolve(w, cid, role):
    cc = _nm(w, "caocao")
    if cid == "x_warn":
        if _roll(w, 0.15 + _attr(w, "지력") / 300 + _trust(w, "caocao") / 250):
            _credit(w, "caocao", 15, "완성의 기습을 알림", "장수의 기습을 미리 아뢰어 조조가 대비했다.")
            return ([f"{cc}에게 아뢰었다. {josa(cc, '은/는')} 한동안 말없이 당신을 보다가 장막을 나섰다. 그날 밤 군영 둘레에 군사가 배로 늘었다. "
                     "자정이 넘어 장수의 군사가 몰려왔지만, 깨어 있던 군영을 뚫지 못하고 물러갔다."], "branch:wancheng_ready")
        return ([f"{josa(cc, '은/는')} 웃었다. '항복한 자를 의심하면 누가 내게 오겠는가.'"], "asis")
    if cid == "x_dianwei":
        if _roll(w, 0.55):
            _credit(w, "dianwei", 8, "전위에게 일러 둠", "전위에게 일러 쌍철극을 지키게 했다.")
            return (["전위에게 일렀다. 전위는 허허 웃었지만, 그날 밤 술을 마다하고 쌍철극을 베고 잤다."], "branch:wancheng_dianwei")
        return (["전위에게 일렀지만, 그날 밤도 호거아가 술병을 들고 찾아왔다. 전위는 거절하지 못했다."], "asis")
    if cid == "x_guard":
        if _roll(w, (_attr(w, "무력") - 45) / 60):
            _credit(w, "caocao", 15, "완성에서 조조 부자를 지킴", "완성의 밤, 조조의 군막을 지켜 조앙을 살렸다.")
            return (["조조의 군막 곁에서 밤을 새웠다. 자정 무렵 불길이 솟고 함성이 터졌다. 맨발로 뛰쳐나온 조조를 말에 태우고, 뒤따르던 조앙의 말고삐를 잡아 "
                     "함께 화살비를 뚫었다."], "branch:wancheng_caoang")
        _hurt(w, 20, 35, "화살 맞은 상처")
        return (["군막 곁에서 밤을 새웠지만, 불길과 함께 밀려든 적병에 휩쓸려 쓰러졌다."], "asis")
    return (["모른 척했다."], "ignore")


def _br_wancheng(world, save):
    from engine.history3 import _wancheng
    with _hidden(world, *save):
        text, _ = _wancheng(world)
    return text


def _br_wancheng_ready(world):
    from engine.history3 import _war, _army
    _war(world, "조조군", "장수군")
    cc = _army(world, "caocao")
    if cc:
        cc["troops"] = int(cc["troops"] * 0.9)
        cc["route"] = [{"date": world.date + 10, "dest": "yeongcheon"}]
    return ("완성에서 장수가 가후의 꾀를 따라 밤에 조조의 군영을 들이쳤으나, 미리 대비하고 있던 조조군을 뚫지 못했다. 장수는 양성으로 물러가 다시 조조와 맞섰다. "
            "전위도 조앙도 무사했다.", "장수가 조조를 치려다 되레 물러났다더라.")


def _br_wancheng_dianwei(world):
    text = _br_wancheng(world, ("dianwei",))
    return (text + " 그 밤 전위는 쌍철극을 놓지 않고 군영 문을 막아, 끝내 살아서 조조 곁으로 돌아왔다.", "완성에서 조조가 맏아들을 잃었다더라. 전위는 살았고.")


def _br_wancheng_caoang(world):
    text = _br_wancheng(world, ("caoang",))
    text = text.replace("조조는 뒤에 '아들을 잃은 것보다 전위를 잃은 것이 더 아프다'며 소리 내어 울었다.", "조조는 뒤에 전위의 제사를 몸소 지내며 소리 내어 울었다.")
    return (text +" 그러나 조조의 맏아들 조앙은 누군가의 손에 끌려 화살비를 빠져나와 살았다.", "완성에서 조조가 전위를 잃었다더라. 아들은 건졌고.")


# ---------------------------------------------------------------- 198 백문루
def _bm_who(w):
    if not alive(w, "lvbu", "caocao"):
        return None
    if _serves(w, "caocao") and _near(w, "habi", 0):
        return "cao"
    if _serves(w, "lvbu"):
        return "lv"
    return None


def _bm_omen(w, role):
    if role == "lv":
        return ("물에 잠긴 하비성 안에서 장수들 사이에 이상한 기운이 돌았다. 후성·송헌·위속이 밤마다 모여 수군거렸다. 여포는 술을 끊으라 해 놓고 "
                "제가 먼저 마시고, 처첩의 말만 듣는다. 진궁이 이를 두고 탄식하는 소리를 몇 번이고 들었다.")
    return ("하비성이 물에 잠긴 지 한 달, 성안이 흔들린다는 말이 들어왔다. 여포의 장수들이 진궁을 묶어 바치고 항복할 낌새라고 했다. "
            "성이 떨어지면 여포를 어찌할지, 조조의 막사에서 말이 갈렸다.")


def _bm_choices(w, role):
    if role == "lv":
        return [("x_alert", "후성·송헌의 낌새를 여포에게 알린다", "여포는 장수들을 믿지 않으면서도 처첩의 말만 듣는다"),
                ("x_none", "끝까지 성을 지킨다", "")]
    return [("x_spare", "여포를 살려 기병을 맡기자고 아뢴다", "유비가 곁에 있다. 정원과 동탁의 일을 들 것이다"),
            ("x_chengong", "진궁만은 살려 달라고 청한다", "진궁은 스스로 죽기를 바란다"),
            ("x_none", "말없이 지켜본다", "")]


def _bm_resolve(w, cid, role):
    if role == "lv" and cid == "x_alert":
        if _roll(w, 0.2 + _attr(w, "지력") / 400 + _trust(w, "lvbu") / 200):
            from engine.history import kill
            _credit(w, "lvbu", 12, "하비의 모반을 알림", "하비성 안의 모반을 여포에게 알렸다. 백문루의 일은 일어나지 않았다.")
            return (["여포에게 아뢰었다. 여포는 화극을 들고 후성의 막사로 쳐들어갔다. 후성·송헌·위속은 묶여 끌려 나왔다. 성은 더 버티게 되었다. "
                     "얼마나 더 버틸지는 아무도 몰랐다."], "block")
        return (["여포에게 아뢰었지만 여포는 술잔을 든 채 고개를 저었다. '내 장수들이 나를 배신할 리 있나.'"], "asis")
    if cid == "x_spare":
        odds = 0.1 + _attr(w, "매력") / 400 + _trust(w, "caocao") / 300 - (0.08 if alive(w, "liubei") else 0)
        if _roll(w, odds):
            _credit(w, "caocao", 10, "여포를 살리자고 아룀", "백문루에서 여포를 살려 조조의 장수가 되게 했다.")
            return (["묶인 여포 앞에서 조조가 망설일 때, 앞으로 나아가 아뢰었다. '천하에 이만한 기병 장수는 없습니다. 고삐를 늘 승상께서 쥐시면 됩니다.' "
                     "조조는 오래 수염을 쓰다듬다가 손을 들었다. '밧줄을 풀어라.'"], "branch:baimenlou_lvbu")
        return (["여포를 살리자고 아뢰었다. 그때 유비가 '정건양과 동태사의 일을 잊으셨습니까' 하자 조조는 고개를 끄덕였다."], "asis")
    if cid == "x_chengong":
        if _roll(w, 0.25 + _attr(w, "매력") / 400):
            _credit(w, None, 6, "진궁을 살려 달라 청함", "백문루에서 진궁의 목숨을 청해 진궁이 살았다.")
            return (["진궁이 형장으로 걸어 나가려 할 때, 그의 소매를 붙잡고 조조에게 청했다. '노모를 생각하시오.' 진궁은 끝내 눈물을 보였다. 조조는 그를 옥에 가두라고만 했다."],
                    "branch:baimenlou_chengong")
        return (["진궁을 살려 달라 청했지만, 진궁은 돌아보지 않고 형장으로 걸어 나갔다."], "asis")
    return (["말없이 지켜보았다."], "ignore")


def _br_baimenlou(world, keep):
    from engine.history3 import _baimenlou
    with _hidden(world, *keep):
        text, rumor = _baimenlou(world)
    return text, rumor


def _br_baimenlou_lvbu(world):
    from engine import military as M
    from engine.history3 import _army
    text, _ = _br_baimenlou(world, ("lvbu", "chengong", "gaoshun"))
    lb = K(world, "lvbu")
    if lb and lb["alive"]:
        lb["faction"] = "조조군"
        lb["army"] = None
        cc = _army(world, "caocao")
        if cc:
            M.set_rank(world, cc["id"], lb["id"], "군사마", appointer="조조")
    for k in ("chengong", "gaoshun"):
        c = K(world, k)
        if c and c["alive"]:
            c["faction"] = None
    text = text.split("여포는 백문루에")[0] + ("여포는 백문루에 올라 버티다가 에워싸이자 내려와 항복했다. 조조는 망설인 끝에 그를 살려 기병을 맡겼다. "
                                              "진궁과 고순은 끝내 조조를 섬기지 않겠다며 옥에 갇혔다.")
    return text, "여포가 조조 밑에 들어갔다더라. 범에게 날개를 달아 준 셈이라고."


def _br_baimenlou_chengong(world):
    text, rumor = _br_baimenlou(world, ("chengong",))
    c = K(world, "chengong")
    if c and c["alive"]:
        c["faction"] = None
    return text + " 진궁만은 죽지 않고 옥에 갇혔다.", rumor


# ---------------------------------------------------------------- 200 손책의 사냥
def _sc_who(w):
    if not alive(w, "sunce"):
        return None
    if _serves(w, "sunce"):
        return "inside"
    if _near(w, "ogun", 0) and _knows(w, "sunce"):
        return "near"
    return None


def _sc_omen(w, role):
    return ("사냥터 근처 주막에 낯선 사내 셋이 묵고 있다는 말을 들었다. 활을 지녔는데 사냥꾼 같지 않다. 주막 주인은 그들이 지난날 손책이 죽인 "
            "오군태수 허공의 집에서 밥을 먹던 식객이라 수군거렸다. 그런데 손책은 내일 단도 서산으로 홀로 말을 달려 사냥을 나간다고 한다.")


def _sc_choices(w, role):
    out = [("x_warn", "손책에게 사냥을 거두라고 아뢴다", "손책은 자신만만하다. 듣지 않을 수 있다")]
    if _attr(w, "무력") >= 65:
        out.append(("x_guard", "몰래 손책의 뒤를 따라 호위한다", "무력으로 막는다"))
    out.append(("x_seize", "그 사내들을 먼저 붙잡는다", "헛짚으면 애먼 사람을 잡은 셈"))
    out.append(("x_none", "내 일이 아니다", ""))
    return out


def _sc_resolve(w, cid, role):
    sc = _nm(w, "sunce")
    if cid == "x_warn":
        if _roll(w, 0.12 + _attr(w, "매력") / 400 + _trust(w, "sunce") / 200):
            _credit(w, "sunce", 15, "손책의 사냥을 말림", "허공의 식객을 알려 손책이 사냥을 거두었다.")
            return ([f"{sc}에게 아뢰었다. {josa(sc, '은/는')} 코웃음을 쳤다가, 장소까지 거들고 나서자 마지못해 활을 내려놓았다. "
                     "이튿날 사냥터 덤불에서 활을 든 사내 셋이 붙잡혔다."], "block")
        return ([f"{josa(sc, '은/는')} 웃었다. '강동에서 누가 나를 쏜단 말이냐.' 그러고는 말에 올랐다."], "asis")
    if cid == "x_guard":
        if _roll(w, (_attr(w, "무력") - 45) / 60):
            _credit(w, "sunce", 18, "단도에서 손책을 구함", "단도 서산에서 허공의 식객들을 베어 손책을 구했다.")
            return ([f"멀찍이 {sc}의 뒤를 따랐다. 사슴을 쫓던 {josa(sc, '이/가')} 홀로 앞서 나가자 덤불에서 활시위 소리가 났다. 말을 몰아 사이로 뛰어들었다. "
                     "화살이 투구를 스쳤다. 칼을 빼 하나를 베고, 손책이 다른 하나를 창으로 꿰었다. 남은 하나는 달아나다 붙잡혔다."], "block")
        _hurt(w, 15, 30, "화살 맞은 상처")
        return (["뒤를 따랐지만 숲에서 길을 잃었다. 화살 소리를 듣고 달려갔을 때, 손책은 이미 얼굴에 화살을 맞고 쓰러져 있었다."], "asis")
    if cid == "x_seize":
        if _roll(w, 0.25 + _attr(w, "지력") / 250):
            _credit(w, "sunce", 12, "허공의 식객을 붙잡음", "사냥 전날 밤 허공의 식객 셋을 붙잡았다.")
            return (["군사 몇과 주막을 덮쳤다. 사내들의 짐에서 독을 바른 화살촉이 나왔다. 셋 다 묶어 손책 앞에 끌고 갔다."], "block")
        return (["주막을 덮쳤지만 사내들은 이미 떠난 뒤였다. 엉뚱한 나그네만 붙잡았다가 풀어 주었다."], "asis")
    return (["내 일이 아니었다."], "ignore")


# ---------------------------------------------------------------- 200 허유와 오소
def _wu_who(w):
    if not alive(w, "yuanshao", "xuyou"):
        return None
    if _serves(w, "yuanshao") and _near(w, "hanam", 1):
        return "inside"
    return None


def _wu_omen(w, role):
    return ("관도의 대치가 길어지자 원소의 진영이 어수선했다. 허유의 집안사람이 법을 어겨 심배에게 붙잡혔다는 말이 돌았고, 허유는 밤마다 장막 안에서 이를 갈았다. "
            "한편 곡식 수레 만여 대가 쌓인 오소는 순우경이 지키는데, 그는 날마다 술에 취해 있다고 했다.")


def _wu_choices(w, role):
    return [("x_xuyou", "원소에게 허유의 가족을 풀어 주고 그를 달래라 아뢴다", "원소는 결단이 느리다"),
            ("x_guard", "오소에 군사를 더 보내자고 아뢴다 (저수의 말처럼)", "원소는 저수의 말을 듣지 않았다"),
            ("x_go", "자청해 오소를 지키러 간다", "조조가 오면 맞서야 한다"),
            ("x_none", "명을 기다린다", "")]


def _wu_resolve(w, cid, role):
    ys = _nm(w, "yuanshao")
    if cid == "x_xuyou":
        if _roll(w, 0.15 + _attr(w, "매력") / 400 + _trust(w, "yuanshao") / 250):
            _credit(w, "yuanshao", 15, "허유를 붙잡아 둠", "원소를 설득해 허유를 달래 두었다. 허유는 조조에게 가지 않았다.")
            return ([f"{ys}에게 아뢰었다. {josa(ys, '은/는')} 한참 망설이다가 심배에게 허유의 집안사람을 풀어 주라 했다. 허유는 그날 밤 장막을 나서지 않았다."], "block")
        return ([f"{josa(ys, '은/는')} 손을 저었다. '허유 따위가 무슨 일을 하겠느냐.'"], "asis")
    if cid == "x_guard":
        if _roll(w, 0.15 + _attr(w, "지력") / 300):
            _credit(w, "yuanshao", 12, "오소의 수비를 늘림", "오소에 군사를 더 두게 하여 조조의 기습을 막았다.")
            return ([f"{josa(ys, '은/는')} 마지못해 장기에게 군사를 주어 오소 곁에 진을 치게 했다. 며칠 뒤 밤, 원소군의 깃발을 든 기병 오천이 오소로 달려왔다가 "
                     "진을 보고 물러갔다."], "block")
        return ([f"{josa(ys, '은/는')} 고개를 저었다. '오소는 순우경이면 충분하다.'"], "asis")
    if cid == "x_go":
        from engine import military as M
        lead = _attr(w, "통솔") + _attr(w, "무력")
        if _roll(w, (lead - 110) / 90):
            _credit(w, "yuanshao", 20, "오소를 지켜 냄", "오소에서 조조의 기습을 막아 냈다.")
            return (["군사를 이끌고 오소에 갔다. 사흘째 밤, 원소군의 깃발을 든 기병들이 다가왔다. 깃발은 우리 것인데 말발굽 소리가 낯설었다. "
                     "불화살을 쏘아 올려 진을 깨우고 곡식 창고 앞을 막았다. 기병들은 불을 몇 군데 놓았을 뿐 물러갔다. 오소는 무너지지 않았다."], "block")
        _hurt(w, 20, 40, "불에 덴 상처와 칼자국")
        return (["오소에 갔지만, 그 밤 원소군의 깃발을 든 기병이 들이닥쳤다. 불길 속에서 싸우다 쓰러졌다."], "asis")
    return (["명을 기다렸다."], "ignore")


# ---------------------------------------------------------------- 208 적벽의 거짓 항복
def _cb_who(w):
    if not alive(w, "caocao", "zhouyu"):
        return None
    if _serves(w, "caocao") and (_near(w, "gangha", 1)):
        return "inside"
    return None


def _cb_omen(w, role):
    return ("강동에서 황개가 주유에게 곤장 오십 대를 맞았다는 소식이 건너왔다. 며칠 뒤 감택이라는 자가 황개의 항복 편지를 들고 왔다. "
            "조조는 크게 기뻐했다. 그사이 방통이 다녀간 뒤로 배들은 쇠사슬로 묶여 평지처럼 흔들리지 않게 되었다. 장수들은 이제 멀미를 하지 않는다며 좋아했다.")


def _cb_choices(w, role):
    return [("x_fake", "황개의 항복은 거짓이라고 아뢴다", "조조는 기쁨에 눈이 가려 있다"),
            ("x_chain", "배를 묶은 쇠사슬을 풀어 두자고 아뢴다", "정욱도 불을 걱정했다. 조조는 겨울엔 동남풍이 없다 했다"),
            ("x_self", "내 배 몇 척만 쇠사슬에서 몰래 풀어 둔다", "적벽은 막지 못해도 내 군사는 살린다"),
            ("x_none", "명을 따른다", "")]


def _cb_resolve(w, cid, role):
    from engine import military as M
    cc = _nm(w, "caocao")
    if cid == "x_fake":
        if _roll(w, 0.08 + _attr(w, "지력") / 400 + _trust(w, "caocao") / 300):
            _credit(w, "caocao", 25, "황개의 거짓 항복을 꿰뚫음", "적벽에서 황개의 거짓 항복을 꿰뚫어 아뢰었다.")
            return ([f"{cc}에게 아뢰었다. 매를 맞고 항복하는 자의 편지에 날짜까지 박혀 있는 것이 이상하다고. {josa(cc, '은/는')} 한참 웃음을 거두고 편지를 다시 읽었다. "
                     "그날 밤 황개의 배가 오거든 가까이 들이지 말고 멀리서 화살로 맞으라는 명이 내려졌다."], "branch:chibi")
        return ([f"{josa(cc, '은/는')} 웃었다. '내가 사람을 볼 줄 모르겠는가. 황개는 진심이다.'"], "asis")
    if cid == "x_chain":
        if _roll(w, 0.1 + _attr(w, "지력") / 400 + _trust(w, "caocao") / 300):
            _credit(w, "caocao", 20, "쇠사슬을 풀게 함", "적벽에서 배의 쇠사슬을 풀게 하여 불길이 번지지 않았다.")
            return ([f"{cc}에게 불로 치면 배가 한꺼번에 탄다고 아뢰었다. {josa(cc, '은/는')} 처음엔 겨울에 무슨 동남풍이냐며 웃었지만, 끝내 앞줄 배의 쇠사슬을 풀게 했다."],
                    "branch:chibi")
        return ([f"{josa(cc, '은/는')} 웃었다. '지금은 겨울이다. 바람은 서북에서 분다. 불로 치면 저들이 탈 것이다.'"], "asis")
    if cid == "x_self":
        M.add_merit(w, _p(w)["id"], 2, "적벽에서 맡은 배를 건짐")
        w.flags["chibi_saved_own"] = True
        return (["밤에 맡은 배 몇 척의 쇠사슬을 몰래 풀어 두었다. 들키면 군령을 어긴 것이다. 그러나 무슨 일이 나도, 이 배들은 빠져나갈 수 있다."], "asis")
    return (["명을 따랐다."], "ignore")


def _br_chibi(world):
    """불길이 번지지 않았다: 적벽에서 크게 지지 않고, 양쪽이 강을 사이에 두고 버틴다."""
    from engine.history3 import _army, _relocate
    cc, a = _army(world, "caocao"), _army(world, "sunquan") or _army(world, "zhouyu")
    if cc:
        _relocate(world, cc, "gangha")
        cc["troops"] = int(cc["troops"] * 0.85)
    if a:
        a["troops"] = int(a["troops"] * 0.8)
        a["morale"] = max(20, a["morale"] - 15)
    world.flags["chibi"] = "대치"
    from engine import director
    director.rest(world, "조조군", 120)
    return ("적벽에서 황개가 불배를 몰고 왔으나, 조조군은 미리 앞줄 배의 쇠사슬을 풀고 멀리서 화살을 퍼부었다. 불배 몇 척이 물 위에서 홀로 타올랐을 뿐, "
            "불길은 조조의 수채로 번지지 못했다. 두 군은 장강을 사이에 두고 다시 마주 섰다. 북쪽 군사들의 역병은 그치지 않았다.",
            "적벽에 불이 났는데 조조의 배는 멀쩡했다더라.")


# ---------------------------------------------------------------- 219 여몽의 백의도강
def _jz_who(w):
    if not alive(w, "guanyu", "lumeng"):
        return None
    if _serves(w, "guanyu") or _serves(w, "liubei") and _near(w, "namgun", 1):
        return "inside"
    if _near(w, "namgun", 0) and _knows(w, "guanyu"):
        return "near"
    return None


def _jz_omen(w, role):
    return ("관우가 번성의 조인을 에워싼 지 오래였다. 강동에서는 여몽이 병이 깊어 물러나고 이름 없는 서생 육손이 대신 왔다고 했다. 육손은 관우를 한껏 치켜세우는 "
            "편지를 보냈다. 그런데 요 며칠 강가의 봉화대 몇 곳에서 연기가 오르지 않았다. 흰 옷을 입은 장사꾼 배가 유난히 많이 강을 거슬러 올라온다는 말도 들렸다. "
            "강릉의 미방과 공안의 부사인은 군량을 늦게 댔다고 관우에게 크게 꾸지람을 들은 뒤였다.")


def _jz_choices(w, role):
    out = [("x_warn", "관우에게 형주의 뒤를 단단히 하라고 아뢴다", "관우는 오만하다. 강동을 얕본다")]
    out.append(("x_beacon", "봉화대를 직접 살피러 간다", "눈치와 몸으로 알아낸다"))
    out.append(("x_mifang", "강릉의 미방을 찾아가 마음을 다잡게 한다", "미방은 관우를 원망한다"))
    out.append(("x_none", "번성의 싸움에만 힘쓴다", ""))
    return out


def _jz_resolve(w, cid, role):
    gy = _nm(w, "guanyu")
    if cid == "x_warn":
        if _roll(w, 0.06 + _attr(w, "지력") / 500 + _trust(w, "guanyu") / 250):
            _credit(w, "guanyu", 25, "형주의 위험을 알림", "관우에게 아뢰어 형주의 뒤를 지키게 했다. 백의도강은 실패했다.")
            return ([f"{gy}에게 아뢰었다. {josa(gy, '은/는')} 수염을 쓰다듬으며 눈을 가늘게 떴다. '쥐새끼 같은 놈들이 감히.' "
                     "그날로 강릉과 공안에 사람을 보내 봉화대를 다시 세우게 했다."], "block")
        return ([f"{josa(gy, '은/는')} 눈을 감은 채 말했다. '강동의 쥐새끼들이 무엇을 하겠느냐. 번성이 곧 떨어진다.'"], "asis")
    if cid == "x_beacon":
        if _roll(w, 0.15 + (_attr(w, "지력") + _attr(w, "무력")) / 400):
            _credit(w, "guanyu", 25, "백의도강을 찾아냄", "흰 옷 입은 장사꾼 배에 숨은 강동의 군사를 찾아냈다.")
            return (["말을 달려 강가 봉화대로 갔다. 지키던 군사는 보이지 않고, 둑 아래에 흰 옷을 입은 장사꾼들이 배를 대고 있었다. 장사꾼치고는 손이 굳었고 "
                     "배 밑에서 창날이 번뜩였다. 봉화에 불을 붙이고 달아났다. 연기가 줄지어 오르자 강을 건너던 배들이 뱃머리를 돌렸다."], "block")
        _hurt(w, 15, 30, "칼에 베인 상처")
        return (["봉화대에 닿기도 전에 흰 옷 입은 자들에게 둘러싸였다. 겨우 빠져나왔을 때는 이미 공안 쪽 하늘에 연기가 오르고 있었다."], "asis")
    if cid == "x_mifang":
        if _roll(w, 0.12 + _attr(w, "매력") / 350):
            _credit(w, None, 15, "미방의 마음을 붙잡음", "미방을 달래 강릉을 내주지 않게 했다.")
            return (["강릉의 미방을 찾아가 밤새 술잔을 나누었다. 형님 미축과 유황숙의 은혜를 이야기하자 미방은 끝내 울었다. 며칠 뒤 강동의 사자가 오자, "
                     "미방은 성문을 열지 않고 사자를 돌려보냈다."], "block")
        return (["미방을 찾아갔지만 그는 말을 돌리기만 했다. 관우가 돌아오면 벌을 받을 것이라는 두려움이 그 얼굴에 가득했다."], "asis")
    return (["번성의 싸움에만 힘썼다."], "ignore")


# ================================================================ 표

SPECS = [
    {"id": "hejin_death", "lead": 7, "who": _hejin_who, "omen": _hejin_omen, "choices": _hejin_choices, "resolve": _hejin_resolve},
    {"id": "dongzhuo_luoyang", "lead": 8, "who": _lvbu_who, "omen": _lvbu_omen, "choices": _lvbu_choices, "resolve": _lvbu_resolve},
    {"id": "caocao_flee", "lead": 10, "who": _cc_who, "omen": _cc_omen, "choices": _cc_choices, "resolve": _cc_resolve},
    {"id": "sunjian_death", "lead": 6, "who": _sj_who, "omen": _sj_omen, "choices": _sj_choices, "resolve": _sj_resolve},
    {"id": "lianhuan", "also": ["dongzhuo_slain"], "lead": 10, "who": _lh_who, "omen": _lh_omen, "choices": _lh_choices, "resolve": _lh_resolve},
    {"id": "caosong_death", "lead": 6, "who": _cs_who, "omen": _cs_omen, "choices": _cs_choices, "resolve": _cs_resolve},
    {"id": "wancheng", "lead": 6, "who": _wc_who, "omen": _wc_omen, "choices": _wc_choices, "resolve": _wc_resolve},
    {"id": "baimenlou", "lead": 8, "who": _bm_who, "omen": _bm_omen, "choices": _bm_choices, "resolve": _bm_resolve},
    {"id": "sunce_death", "lead": 3, "who": _sc_who, "omen": _sc_omen, "choices": _sc_choices, "resolve": _sc_resolve},
    {"id": "wuchao", "lead": 10, "who": _wu_who, "omen": _wu_omen, "choices": _wu_choices, "resolve": _wu_resolve},
    {"id": "chibi", "lead": 10, "who": _cb_who, "omen": _cb_omen, "choices": _cb_choices, "resolve": _cb_resolve},
    {"id": "jingzhou_lost", "lead": 10, "who": _jz_who, "omen": _jz_omen, "choices": _jz_choices, "resolve": _jz_resolve},
]
SPEC_BY_ID = {s["id"]: s for s in SPECS}

BRANCH = {"hejin_death": _br_hejin, "dongzhuo_luoyang": _br_dongzhuo_luoyang,
          "wancheng_ready": _br_wancheng_ready, "wancheng_dianwei": _br_wancheng_dianwei, "wancheng_caoang": _br_wancheng_caoang,
          "baimenlou_lvbu": _br_baimenlou_lvbu, "baimenlou_chengong": _br_baimenlou_chengong, "chibi": _br_chibi}


def changed(world, sid):
    """역사가 바뀐 그날: AI 역사 연출가가 곧 이어받게 적어 두고, 살아남은 사람을 제 세력의 군웅으로 세운다."""
    world.flags.setdefault("xr_changed", world.date)
    from engine import director
    if sid == "sunjian_death":
        from engine.history3 import sunjian_lord
        sunjian_lord(world)
    elif sid == "sunce_death":
        # 손책이 살았다: 관도의 틈을 타 허도를 치려던 뜻(정사·연의)이 살아 있다. 조조와는 원수다
        from engine.history3 import _war
        _war(world, "손책군", "조조군")
        director.rest(world, "조조군", 180)  # 조조는 관도에서 원소와 맞서느라 강동까지 먼저 칠 틈이 없다
    elif sid == "wuchao":
        # 오소가 살았다: 관도의 두 군은 한동안 그대로 마주 버틴다 (곡식이 다한 조조가 먼저 물러나는 것은 정해진 갈래가 그린다)
        director.rest(world, "조조군", 150)
        director.rest(world, "원소군", 150)
    elif sid == "jingzhou_lost":
        # 형주를 지켰다: 관우는 번성의 포위를 풀고 강릉으로 돌아와 뒤를 다진다. 위·오도 한동안 섣불리 움직이지 않는다
        from engine.history3 import _army, _relocate, _land
        gy = _army(world, "guanyu")
        if gy:
            _relocate(world, gy, "namgun")
        fac = (K(world, "guanyu") or {}).get("faction")
        if fac:
            _land(world, "형주", fac)
        for f in ("조조군", "위", "손권군"):
            director.rest(world, f, 180)


def _events():
    from engine import history, history2, history3, history4, history5
    return {e["id"]: e for e in history.EVENTS + history2.EVENTS2 + history3.EVENTS3 + history4.EVENTS4 + history5.EVENTS5}


# ================================================================ 사건 쪽 고리

def override(world, eid):
    """history.check가 사건을 일으키기 직전에 묻는다. None: 원래대로 / "block": 일어나지 않음 / 함수: 그 함수로 일으킨다."""
    X = _xr(world)
    for sid, R in X.items():
        out = R.get("out") or ""
        spec = SPEC_BY_ID.get(sid) or {}
        if eid != sid and eid not in spec.get("also", []):
            continue
        if out == "block":
            return "block"
        if out.startswith("branch:"):
            fn = BRANCH.get(out.split(":", 1)[1])
            if fn and eid == sid:
                return fn
    return None


# ================================================================ 날마다: 조짐이 온다

def daily(world, day):
    p = _p(world)
    if world.phase != "world" or not p.get("alive") or world.flags.get(SCENE) or world.visit or world.talking_to \
            or world.battle or world.pending_battle or world.flags.get("player_traveling"):
        return
    X = _xr(world)
    st = world.history
    evs = None
    for spec in SPECS:
        sid = spec["id"]
        if sid in X or sid in st["fired"] or sid in st["failed"]:
            continue
        if evs is None:
            evs = _events()
        ev = evs.get(sid)
        if not ev or not (ev["start"] - spec["lead"] <= day <= ev["start"] + 3):
            continue
        ids = [sid] + spec.get("also", [])
        if any(i in st["fired"] for i in ids):
            continue
        try:
            if not any(evs[i]["req"](world) for i in ids if i in evs):
                continue
        except Exception:  # noqa: BLE001 — 사건 조건이 아직 맞출 수 없는 상태(인물 미등장 등)
            continue
        role = spec["who"](world)
        if not role:
            continue
        X[sid] = {"offered": day, "role": role, "out": None}
        world.flags[SCENE] = {"id": sid, "role": role, "day": day}
        world.phase = PHASE
        world.witnessed.append({"text": spec["omen"](world, role), "raw": True, "stop": True})
        world.add_chronicle("심상치 않은 낌새를 보았다.")
        return


def candidates(world):
    D = world.flags.get(SCENE) or {}
    spec = SPEC_BY_ID.get(D.get("id"))
    if not spec:
        world.phase = "world"
        return []
    return [{"id": c, "label": l, "hint": h or "갈림길"} for c, l, h in spec["choices"](world, D["role"])]


def resolve(world, aid):
    from engine.simulation import pass_days
    D = world.flags.get(SCENE) or {}
    spec = SPEC_BY_ID.get(D.get("id"))
    world.flags.pop(SCENE, None)
    world.phase = "world"
    if not spec:
        return {"scene_type": "routine", "facts": ["이미 지난 일이었다."]}
    facts, out = spec["resolve"](world, aid, D["role"])
    _xr(world)[spec["id"]]["out"] = out
    _xr(world)[spec["id"]]["choice"] = aid
    world.log_event("crossroads", [world.player_id], [f"갈림길 {spec['id']}: {aid} → {out}"], visibility="secret", source="갈림길")
    if world.phase == "dead":
        return {"scene_type": "death", "facts": facts}
    if out == "block" or out.startswith("branch"):
        changed(world, spec["id"])
    if out != "ignore":
        # 그날이 올 때까지 곁을 지킨다 (그날 사건이 일어나거나, 막혀서 조용히 지나간다)
        ev = _events().get(spec["id"])
        left = ev["start"] - world.date if ev else 0
        if 0 < left <= 15:
            pass_days(world, left)
    return {"scene_type": "news" if out in ("block",) or out.startswith("branch") else "routine", "facts": facts}


def context_line(world):
    """AI에게: 주인공이 바꾼 역사."""
    X = world.history.get("xr") or {}
    done = [k for k, R in X.items() if R.get("out") in ("block",) or (R.get("out") or "").startswith("branch")]
    if not done:
        return ""
    names = {"hejin_death": "하진이 궁에서 죽지 않았다", "dongzhuo_luoyang": "정원이 여포에게 죽지 않았다",
             "caocao_flee": "동탁(또는 조조)의 운명이 바뀌었다", "sunjian_death": "손견이 현산에서 죽지 않았다",
             "lianhuan": "연환계가 이루어지지 않았다", "caosong_death": "조숭이 죽지 않아 서주 대학살이 없었다",
             "wancheng": "완성의 밤이 다르게 끝났다", "baimenlou": "백문루의 일이 다르게 끝났다", "sunce_death": "손책이 단도에서 죽지 않았다",
             "wuchao": "오소가 불타지 않았다", "chibi": "적벽의 불길이 번지지 않았다", "jingzhou_lost": "형주를 잃지 않았다"}
    return "주인공의 손으로 바뀐 역사: " + ", ".join(names.get(k, k) for k in done) + ". (연의와 다르게 흘러가는 중이다. 연의대로 서술하지 말 것)"
