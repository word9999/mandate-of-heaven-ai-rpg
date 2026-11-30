"""고을의 자잘한 사건 — 초반이 '시장 왔다 갔다'로 끝나지 않게.

저잣거리를 돌거나 일을 나가면, 그 시절 고을에서 있었을 법한 일이 눈앞에서 벌어진다.
- 사건마다 선택지가 붙는다 (같은 날만, 또는 사흘). 결과는 엔진이 정한다 (숨은 수치로).
- 한 번 본 사건은 한동안 다시 나오지 않는다 (같은 것 되풀이 금지).
- 184년 봄에만 있는 일(태평도 도인, 봉기 직후 징발 등)과 언제든 있는 일이 섞여 있다.
- 상대가 얼마나 센지는 숫자가 아니라 눈대중으로만 (urges.sizing_up).
"""

from data.regions import REGIONS
from engine import calendar
from engine.world import clamp, josa

LIFE = 3          # 사건이 눈앞에 머무는 날 수
REPEAT_GAP = 150  # 같은 사건이 다시 나오기까지 (날)


def _p(world):
    return world.player


def _fame(world, n):
    loc = _p(world).get("location") or ""
    f = world.flags.setdefault("fame", {})
    f[loc] = f.get(loc, 0) + n


def _infamy(world, n):
    loc = _p(world).get("location") or ""
    f = world.flags.setdefault("infamy", {})
    f[loc] = f.get(loc, 0) + n


def _npc(world, role, gender=None, age=None, ft=None):
    from engine.creation import make_npc
    rng = world.rng
    return make_npc(world, gender=gender or rng.choice(["male", "female"]), age=age or rng.randrange(20, 55),
                    family_type=ft or rng.choice(["농민", "상인", "군인"]), role=role, location=_p(world)["location"],
                    importance=2)


def _fired(world, eid):
    from engine.history import fired
    return fired(world, eid)


def _seat(world):
    return REGIONS[_p(world)["location"]]["seat"]


def _days(world, n):
    """고을 사건의 며칠짜리 일(호위·부역·배움)은 끝까지 간다. 그사이 고을에서 벌어진 일은 돌아와서 듣는다."""
    from engine.simulation import pass_days
    done = 0
    for _ in range(n + 2):
        if done >= n or world.phase != "world":
            break
        done += max(1, pass_days(world, n - done))
    return done


def _won_fight(world, foe_mu, spread=15):
    p = _p(world)
    return p["attributes"]["무력"] + world.rng.randrange(-spread, spread + 1) >= foe_mu + world.rng.randrange(-spread, spread + 1)


def _hurt(world, lo, hi, what):
    from engine.battle import _injure
    p = _p(world)
    _injure(world, p, lo, hi, what)
    p["health"] = max(p["health"], 5)


# ------------------------------------------------------------ 사건들
# 각 사건: when(world) → 일어날 수 있나 / start(world) → (글, 자료) / opts(world, d) → [(id, 글, 힌트)] / done(world, d, oid) → 글 목록

def _when_taiping(w):
    return w.date < calendar.to_ord(184, 6, 1) and not _p(w).get("faction")


def _start_taiping(w):
    n = _npc(w, "태평도 도인", gender="male", age=w.rng.randrange(30, 55), ft="농민")
    n["title"] = "누런 두건의 도인"
    # 주인공이 봉기 소식을 아직 못 들었으면 '봉기 소식이 돈 뒤인데도'라 쓰지 않는다 (그 장면 뒤에 소식이 처음 닿던 것)
    before = not _fired(w, "uprising") or not any(h["id"] == "uprising" for h in w.heard_news)
    text = (f"저잣거리 한쪽에 사람들이 둘러서 있다. {n['title']} 하나가 부적을 태운 물을 사발에 받아 앓는 이들에게 먹이며 나지막이 읊조린다. "
            + ("'푸른 하늘은 이미 죽었으니, 누런 하늘이 서리라…' 듣는 이들의 눈빛이 이상하게 번들거린다." if before
               else "봉기 소식이 돈 뒤인데도 그는 거리낌이 없다. 관아 쪽을 힐끔거리는 사람이 많다."))
    return text, {"npc": n["id"], "before": before}


def _opts_taiping(w, d):
    return [("drink", "부적 물을 받아 마시고 가르침을 청한다", "태평도에 다가선다"),
            ("ask", "도인에게 넌지시 이 일의 속내를 캐묻는다", "말로 떠본다"),
            ("report", "관아에 달려가 수상한 도인이 있다고 알린다", "관아의 눈에 든다. 원한을 살 수도"),
            ("pass", "얽히지 않으려 발길을 돌린다", "")]


def _done_taiping(w, d, oid):
    p = _p(w)
    n = w.characters[d["npc"]]
    rng = w.rng
    if oid == "drink":
        w.adjust(n["id"], p["id"], affection=15, trust=15)
        w.flags["taiping_contact"] = n["id"]
        if p.get("illness"):
            p["health"] = clamp(p["health"] + 3, 0, 100)
        return ["부적 물은 쓰고 텁텁했다. 도인은 당신의 손을 꼭 잡더니, 갑자년이 오면 누런 두건을 두르고 모이라고 귓속말을 했다.",
                "둘러선 사람들이 당신을 '형제'라고 불렀다."]
    if oid == "ask":
        if rng.random() < 0.3 + p["attributes"]["지력"] / 200 + p["attributes"]["매력"] / 400:
            w.add_chronicle("태평도 도인에게서 거사가 머지않았다는 낌새를 읽었다.")
            return ["말을 돌려 가며 떠보자, 도인은 기주의 대현량사(大賢良師)를 섬기는 무리가 고을마다 있다는 것을 흘렸다. "
                    "글자 '갑자(甲子)'를 성문과 관아 벽에 흰 흙으로 써 둔 것도 그들의 짓이라 했다.",
                    "이것은 그냥 약장수가 아니다. 큰일이 날 것 같은 예감이 들었다."]
        w.adjust(n["id"], p["id"], trust=-10)
        return ["도인은 빙그레 웃기만 할 뿐 말을 아꼈다. 그 눈빛이 당신을 오래 훑었다."]
    if oid == "report":
        if rng.random() < 0.55:
            n["location"] = None
            n["alive"] = rng.random() < 0.5
            if not n["alive"]:
                n["death_cause"] = "처형"
            _fame(w, 2)
            p["wealth"] += 200
            w.log_event("report_taiping", [p["id"], n["id"]], ["플레이어가 태평도 도인을 관아에 알림"], source="고을")
            return ["관아의 아전이 병졸 둘을 데리고 나와 도인을 끌고 갔다. 아전은 당신에게 상으로 200전을 쥐여 주었다.",
                    "그러나 둘러섰던 사람들 몇이 당신을 차갑게 노려보며 흩어졌다."]
        return ["관아에서는 '요즘 그런 자가 한둘이냐'며 귀찮다는 듯 손을 내저었다. 돌아와 보니 도인은 이미 자리를 뜬 뒤였다."]
    return ["괜히 엮일 일이 아니라고 생각하고 발길을 돌렸다. 등 뒤에서 읊조리는 소리가 오래 따라왔다."]


def _when_caravan(w):
    return not _p(w).get("army")


def _start_caravan(w):
    n = _npc(w, "상단 행수", gender="male", age=w.rng.randrange(35, 58), ft="상인")
    n["title"] = "상단의 행수"
    pay = w.rng.randrange(25, 45) * 10
    return (f"말과 수레를 줄줄이 세운 상단이 저잣거리 어귀에 멈췄다. {josa(n['title'], '이/가')} 목청을 높인다. "
            f"'이웃 고을까지 짐을 지킬 장정을 구하오! 엿새에 {pay}전!' 요즘 길에 도적이 들끓는다는 말에 선뜻 나서는 이가 없다."), {"npc": n["id"], "pay": pay}


def _opts_caravan(w, d):
    return [("go", f"호위로 따라나선다 ({d['pay']}전)", "엿새. 길에서 무슨 일이 생길 수 있다"),
            ("haggle", "따라가는 대신 삯을 더 달라고 흥정한다", "말재주"),
            ("pass", "목숨 걸 일은 아니다 싶어 지나친다", "")]


def _done_caravan(w, d, oid):
    p = _p(w)
    rng = w.rng
    n = w.characters[d["npc"]]
    pay = d["pay"]
    if oid == "haggle":
        if rng.random() < 0.25 + p["attributes"]["매력"] / 200:
            pay = int(pay * 1.5)
            oid = "go"
            out = [f"행수는 혀를 찼지만, 당신의 차림과 말투를 훑어보더니 {pay}전으로 올려 주었다."]
        else:
            return ["행수는 '그 값이면 딴 사람 쓰겠소' 하고 돌아섰다."]
    else:
        out = []
    if oid == "go":
        _days(w, 6)
        w.rel(p["id"], n["id"]).update({"met": True, "knows_name": True})
        p.setdefault("exp", {})["무예"] = p["exp"].get("무예", 0) + 10
        if rng.random() < 0.4:
            if _won_fight(w, rng.randrange(35, 65)):
                pay += pay // 2
                _fame(w, 2)
                w.adjust(n["id"], p["id"], affection=20, trust=20, respect=15)
                out.append(f"사흘째 고갯길에서 도적 떼가 덤볐다. 맨 앞의 놈을 쓰러뜨리자 나머지가 흩어졌다. 행수는 웃돈까지 얹어 {pay}전을 내주었다.")
            else:
                _hurt(w, 10, 30, "칼에 베인 팔")
                pay //= 2
                out.append(f"고갯길에서 도적 떼에 짐 몇 짐을 빼앗기고 팔을 베였다. 행수는 투덜거리며 약속한 삯의 반, {pay}전만 내주었다.")
        else:
            w.adjust(n["id"], p["id"], affection=10, trust=10)
            out.append(f"엿새 길은 무사했다. 밤마다 모닥불 곁에서 장사꾼들이 들려준 먼 고을 이야기가 귀에 남았다. 삯 {pay}전을 받았다.")
        p["wealth"] += pay
        return out
    return ["목숨 걸 일은 아니다 싶어 지나쳤다. 저녁 무렵 상단은 결국 사람을 못 구하고 떠났다고 했다."]


def _start_wrestle(w):
    n = _npc(w, "씨름꾼", gender="male", age=w.rng.randrange(20, 35), ft="농민")
    n["title"] = "어깨가 떡 벌어진 장정"
    n["appearance"]["physique"] = "어깨가 넓은 건장한 몸"
    mu = w.rng.randrange(50, 80)
    n["attributes"]["무력"] = mu
    prize = w.rng.randrange(10, 25) * 10
    return (f"장터 공터에 사람들이 빙 둘러섰다. 힘겨루기(각저) 판이다. {n['title']} 하나가 벌써 셋을 내리 메다꽂고 웃통을 벗은 채 서 있다. "
            f"'나를 넘기는 자에게 {prize}전!' 구경꾼들이 저마다 판돈을 건다."), {"npc": n["id"], "prize": prize}


def _opts_wrestle(w, d):
    from engine import urges
    label, _ = urges.sizing_up(w, w.player_id, d["npc"])
    return [("join", f"판에 뛰어든다 (눈대중으로는 {label.replace('보인다', '보이는')} 상대다)", "힘겨루기"),
            ("bet", "100전을 걸고 구경한다", "운"),
            ("pass", "구경만 하다 자리를 뜬다", "")]


def _done_wrestle(w, d, oid):
    p = _p(w)
    rng = w.rng
    n = w.characters[d["npc"]]
    if oid == "join":
        w.rel(p["id"], n["id"])["met"] = True
        if _won_fight(w, n["attributes"]["무력"], 12):
            p["wealth"] += d["prize"]
            _fame(w, 3)
            w.adjust(n["id"], p["id"], respect=20)
            from engine import urges
            urges.satisfy(w, "fight", 40)
            return [f"샅바를 맞잡고 한참을 버티다 허리를 틀어 상대를 모래판에 메다꽂았다. 함성이 터졌다. 상금 {d['prize']}전을 받았다.",
                    "그날 저녁 주막에서 당신 이야기를 하는 사람들이 있었다."]
        _hurt(w, 3, 12, "모래판에 찧은 어깨")
        return ["맞잡자마자 몸이 붕 떴다. 정신을 차려 보니 하늘이 보였다. 구경꾼들이 웃었다."]
    if oid == "bet":
        if p["wealth"] < 100:
            return ["걸 돈이 없어 구경만 했다."]
        if rng.random() < 0.45:
            p["wealth"] += 100
            return ["건 쪽이 이겼다. 100전을 더 받았다."]
        p["wealth"] -= 100
        return ["건 쪽이 졌다. 100전이 날아갔다."]
    return ["한참 구경하다 자리를 떴다. 그 장정은 해가 질 때까지 아무에게도 지지 않았다."]


def _start_fire(w):
    n = _npc(w, "이웃", ft="농민")
    w.part = 3
    return (f"밤중에 '불이야!' 소리가 터졌다. 골목 안쪽 초가 지붕에서 불길이 치솟는다. "
            f"{n['title']} 하나가 '안에 아이가 있소!' 하고 울부짖는다."), {"npc": n["id"]}


def _opts_fire(w, d):
    return [("rush", "젖은 거적을 뒤집어쓰고 불 속으로 뛰어든다", "목숨을 건다"),
            ("bucket", "우물로 달려가 물동이를 나르는 줄에 선다", "다 함께"),
            ("watch", "멀찍이서 지켜본다", "")]


def _done_fire(w, d, oid):
    p = _p(w)
    rng = w.rng
    n = w.characters[d["npc"]]
    if oid == "rush":
        if rng.random() < 0.45 + p["attributes"]["무력"] / 300 + p["personality"]["대담"] / 400:
            _hurt(w, 5, 20, "불에 덴 손등")
            w.adjust(n["id"], p["id"], affection=40, trust=30, respect=20)
            _fame(w, 5)
            w.add_chronicle("불난 집에 뛰어들어 아이를 업고 나왔다.")
            return ["연기 속에서 우는 소리를 따라가 아이를 품에 안고 뛰쳐나왔다. 등 뒤로 서까래가 무너졌다.",
                    "아이 어미가 땅바닥에 엎드려 몇 번이고 절을 했다. 이튿날 온 동네가 그 이야기뿐이었다."]
        _hurt(w, 20, 40, "온몸의 화상")
        w.adjust(n["id"], p["id"], affection=15)
        return ["불길이 너무 거셌다. 아이는 다른 장정이 뒷문으로 끌어냈고, 당신은 연기를 잔뜩 마시고 끌려 나왔다. 온몸이 쓰라렸다."]
    if oid == "bucket":
        w.adjust(n["id"], p["id"], affection=10)
        _fame(w, 1)
        return ["물동이를 날랐다. 새벽녘에야 불길이 잡혔다. 집 한 채가 재가 되었지만 아이는 살았다고 했다."]
    return ["멀찍이서 지켜보았다. 새벽녘에야 불길이 잡혔다."]


def _when_corvee(w):
    return _fired(w, "uprising") and not _p(w).get("office") and _p(w)["gender"] == "male" and not _p(w).get("army")


def _start_corvee(w):
    return ("관아의 아전이 병졸들을 거느리고 골목을 돈다. '황건 도적을 막을 성벽을 고친다! 집집마다 장정 하나씩 나오너라!' "
            "끌려가지 않으려 뒷문으로 빠지는 사내들이 보인다."), {}


def _opts_corvee(w, d):
    return [("go", "순순히 부역에 나간다", "열흘. 품삯은 거의 없다"),
            ("bribe", "아전의 소매에 100전을 넣어 준다", "100전"),
            ("hide", "뒷문으로 빠져 숨는다", "들키면 매를 맞는다")]


def _done_corvee(w, d, oid):
    p = _p(w)
    rng = w.rng
    if oid == "bribe" and p["wealth"] >= 100:
        p["wealth"] -= 100
        return ["아전은 소매를 슬쩍 털더니 못 본 척 다음 집으로 갔다."]
    if oid == "hide":
        if rng.random() < 0.4 + p["attributes"]["지력"] / 250:
            return ["헛간 볏짚 속에 숨어 숨을 죽였다. 병졸들의 발소리가 멀어졌다."]
        _hurt(w, 5, 15, "매 맞은 등")
        oid = "go"
        head = ["볏짚 속에 숨었다가 끌려 나와 매를 맞았다."]
    else:
        head = []
    _days(w, 10)
    p["wealth"] += 30
    p.setdefault("exp", {})["노동"] = p["exp"].get("노동", 0) + 10
    others = [c for c in w.present_npcs() if c["gender"] == "male" and w.age_of(c["id"]) >= 16][:2]
    for c in others:
        w.adjust(c["id"], p["id"], affection=6)
        w.rel(p["id"], c["id"])["met"] = True
    return head + ["열흘 동안 돌을 나르고 흙을 다졌다. 손에 쥔 것은 30전과 굳은살뿐이었지만, 함께 땀 흘린 사내들과는 말을 트게 되었다."]


def _start_scholar(w):
    n = _npc(w, "떠돌이 선비", gender="male", age=w.rng.randrange(30, 60), ft="명문")
    n["title"] = "낡은 도포의 선비"
    return (f"주막 앞 느티나무 그늘에서 {n['title']} 하나가 사람들을 모아 놓고 이야기를 한다. "
            "'어찌하여 나라가 이 지경이 되었는가…' 환관과 외척 이야기, 매관매직 이야기에 듣는 이들이 고개를 끄덕인다."), {"npc": n["id"]}


def _opts_scholar(w, d):
    return [("listen", "끝까지 앉아 귀를 기울인다", "반나절"),
            ("debate", "손을 들어 반론을 편다", "말과 식견"),
            ("follow", "선비를 따라가 며칠 글을 배우기를 청한다", "닷새")]


def _done_scholar(w, d, oid):
    p = _p(w)
    rng = w.rng
    n = w.characters[d["npc"]]
    w.rel(p["id"], n["id"])["met"] = True
    if oid == "debate":
        if rng.random() < 0.2 + p["attributes"]["지력"] / 150:
            _fame(w, 2)
            w.adjust(n["id"], p["id"], respect=25, affection=10)
            w.rel(p["id"], n["id"])["knows_name"] = True
            return ["몇 마디가 오간 끝에 선비가 껄껄 웃으며 '젊은이, 제법이로군' 하고 이름을 물었다. 구경꾼들이 당신을 다시 보았다."]
        w.adjust(n["id"], p["id"], respect=-5)
        return ["반론을 폈지만 선비의 말 몇 마디에 말문이 막혔다. 얼굴이 화끈거렸다."]
    if oid == "follow":
        _days(w, 5)
        from engine import growth
        p.setdefault("exp", {})["학문"] = p["exp"].get("학문", 0) + 30
        if rng.random() < 0.5 and p["attributes"]["지력"] < growth.ceiling(p, "지력"):
            p["attributes"]["지력"] += 1
        w.rel(p["id"], n["id"])["knows_name"] = True
        w.adjust(n["id"], p["id"], affection=15)
        return ["닷새 동안 선비의 객사를 드나들며 글을 배웠다. 떠나는 날 그는 낡은 죽간 한 묶음을 쥐여 주었다."]
    p.setdefault("exp", {})["학문"] = p["exp"].get("학문", 0) + 8
    w.advance_parts(1)
    return ["해가 기울 때까지 들었다. 세상이 왜 이리 돌아가는지, 전보다 조금은 보이는 것 같았다."]


def _start_debt(w):
    a = _npc(w, "빚쟁이", gender="male", age=w.rng.randrange(30, 55), ft="상인")
    a["title"] = "비단옷 입은 사내"
    b = _npc(w, "농사꾼", ft="농민")
    debt = w.rng.randrange(15, 40) * 10
    return (f"{josa(a['title'], '이/가')} 하인들을 시켜 {b['title']} 하나를 길바닥에 꿇려 놓고 있다. '{debt}전! 오늘 못 갚으면 네 논문서를 내놓아라!' "
            f"{josa(b['title'], '은/는')} 이마를 땅에 찧으며 빈다."), {"a": a["id"], "b": b["id"], "debt": debt}


def _opts_debt(w, d):
    out = []
    if _p(w)["wealth"] >= d["debt"]:
        out.append(("pay", f"대신 {d['debt']}전을 갚아 준다", "돈이 든다"))
    out += [("talk", "사이에 끼어들어 말로 사정을 늦춰 본다", "말재주"),
            ("pass", "남의 빚 문제다. 지나친다", "")]
    return out


def _done_debt(w, d, oid):
    p = _p(w)
    rng = w.rng
    a, b = w.characters[d["a"]], w.characters[d["b"]]
    if oid == "pay" and p["wealth"] >= d["debt"]:
        p["wealth"] -= d["debt"]
        w.adjust(b["id"], p["id"], affection=50, trust=40, respect=20)
        w.rel(p["id"], b["id"]).update({"met": True, "knows_name": True})
        b["title"] = "목숨 빚을 진 농사꾼"
        _fame(w, 2)
        return [f"말없이 {d['debt']}전을 내밀었다. 빚쟁이는 코웃음을 치고 돈을 챙겨 갔다.",
                f"농사꾼은 당신의 발치에 엎드려 '이 은혜는 죽어서도 갚겠습니다' 하고 울었다. 그의 이름은 {b['name']}였다."]
    if oid == "talk":
        if rng.random() < 0.2 + p["attributes"]["매력"] / 200 + p["attributes"]["정치"] / 400:
            w.adjust(b["id"], p["id"], affection=25, trust=15)
            return ["'사람을 잡아가면 빚을 누가 갚소. 가을걷이 뒤로 미뤄 주면 이자를 얹어 받을 것 아니오.' 빚쟁이가 셈을 해 보더니 마지못해 물러갔다."]
        w.adjust(a["id"], p["id"], resentment=15)
        return ["빚쟁이가 '네가 뭔데 끼어드느냐'며 하인들을 돌아보았다. 더 버텼다가는 험한 꼴을 볼 것 같아 물러섰다."]
    return ["남의 빚 문제라고 생각하고 지나쳤다. 뒤에서 울음소리가 오래 들렸다."]


def _start_deserter(w):
    n = _npc(w, "탈영병", gender="male", age=w.rng.randrange(18, 30), ft="군인")
    n["title"] = "피 묻은 군복의 젊은이"
    return (f"헛간 뒤에서 {n['title']} 하나가 웅크리고 있다가 당신과 눈이 마주쳤다. "
            "'제발… 살려 주시오. 황건 놈들한테 부대가 깨져서 도망쳐 왔소. 잡히면 목이 날아가오.'"), {"npc": n["id"]}


def _when_deserter(w):
    return _fired(w, "uprising")


def _opts_deserter(w, d):
    return [("hide", "먹을 것을 주고 며칠 숨겨 준다", "들키면 같이 벌을 받는다"),
            ("report", "관아에 알린다", "상이 있을 것이다"),
            ("away", "못 본 것으로 하고 돌아선다", "")]


def _done_deserter(w, d, oid):
    p = _p(w)
    rng = w.rng
    n = w.characters[d["npc"]]
    if oid == "hide":
        if rng.random() < 0.8:
            w.adjust(n["id"], p["id"], affection=40, trust=40)
            w.rel(p["id"], n["id"]).update({"met": True, "knows_name": True})
            p.setdefault("exp", {})["무예"] = p["exp"].get("무예", 0) + 10
            return [f"사흘 동안 헛간에 숨겨 주었다. 떠나기 전날 밤, 그는 군영에서 배운 창 쓰는 법 몇 가지를 보여 주었다. 이름은 {n['name']}라 했다.",
                    "'언젠가 꼭 갚겠소.'"]
        _hurt(w, 5, 15, "매 맞은 등")
        n["alive"] = False
        n["death_cause"] = "처형"
        n["location"] = None
        return ["이틀째 되던 날 병졸들이 들이닥쳤다. 젊은이는 끌려가 목이 베였고, 당신은 곤장을 맞고 풀려났다."]
    if oid == "report":
        n["alive"] = False
        n["death_cause"] = "처형"
        n["location"] = None
        p["wealth"] += 100
        return ["관아에 알렸다. 젊은이는 끌려갔고, 이튿날 저잣거리에 그의 머리가 걸렸다. 손에 쥔 100전이 무거웠다."]
    n["location"] = None
    return ["못 본 것으로 하고 돌아섰다. 이튿날 헛간 뒤는 비어 있었다."]


def _start_salt(w):
    n = _npc(w, "소금 장수", gender="male", age=w.rng.randrange(28, 50), ft="상인")
    n["title"] = "눈치 빠른 장사꾼"
    return (f"주막 구석에서 {n['title']} 하나가 목소리를 낮춘다. '관염(官鹽) 말고 바닷가에서 몰래 들여온 소금이 있소. "
            "500전만 대면 보름 안에 곱절로 돌려드리리다. 들키면… 뭐, 그건 운이고.'"), {"npc": n["id"]}


def _opts_salt(w, d):
    out = []
    if _p(w)["wealth"] >= 500:
        out.append(("in", "500전을 대고 한몫 낀다", "사사로운 소금 거래는 나라가 금한다"))
    out += [("report", "관아에 밀매꾼이 있다고 알린다", ""), ("no", "고개를 젓는다", "")]
    return out


def _done_salt(w, d, oid):
    p = _p(w)
    rng = w.rng
    n = w.characters[d["npc"]]
    if oid == "in" and p["wealth"] >= 500:
        p["wealth"] -= 500
        r = rng.random()
        if r < 0.55:
            w.flags.setdefault("pending_pay", []).append({"day": w.date + 15, "amount": 1000, "text": "소금 장수가 약속대로 1000전을 들고 찾아왔다."})
            w.rel(p["id"], n["id"]).update({"met": True, "knows_name": True})
            return ["500전을 건넸다. 장사꾼은 보름 뒤에 찾아오겠다며 사라졌다."]
        if r < 0.85:
            n["location"] = None
            return ["500전을 건넸다. 보름이 지나고 한 달이 지나도 장사꾼은 나타나지 않았다. 속았다."]
        _infamy(w, 2)
        p["wealth"] = max(0, p["wealth"] - 200)
        _hurt(w, 5, 15, "곤장 자국")
        return ["500전을 건넨 지 열흘 만에 밀매꾼 무리가 관아에 붙잡혔다. 당신 이름도 나왔다. 곤장을 맞고 벌금 200전까지 물었다."]
    if oid == "report":
        n["location"] = None
        p["wealth"] += 80
        return ["관아에 알렸다. 아전이 80전을 주었다. 장사꾼은 그날 밤 고을을 떴다고 했다."]
    return ["고개를 젓자 장사꾼은 어깨를 으쓱하고 다른 손님 쪽으로 갔다."]


def _start_lost(w):
    n = _npc(w, "어미", gender="female", age=w.rng.randrange(22, 40), ft="농민")
    return (f"장터 인파 속에서 {n['title']} 하나가 넋이 나간 얼굴로 이 사람 저 사람 붙잡고 묻는다. '우리 아이 못 봤소? 여섯 살, 붉은 댕기를 맸는데…'"), {"npc": n["id"]}


def _opts_lost(w, d):
    return [("search", "같이 장터를 샅샅이 뒤진다", "반나절"),
            ("guess", "아이들이 잘 가는 곳(개울가, 엿장수 곁)을 떠올려 먼저 가 본다", "눈치"),
            ("pass", "바쁜 길이라 지나친다", "")]


def _done_lost(w, d, oid):
    p = _p(w)
    rng = w.rng
    n = w.characters[d["npc"]]
    if oid == "pass":
        return ["지나쳤다. 해 질 녘에 아이를 찾았다는 소리가 들렸다."]
    w.advance_parts(1)
    ok = rng.random() < (0.5 if oid == "search" else 0.25 + p["attributes"]["지력"] / 130)
    if ok:
        w.adjust(n["id"], p["id"], affection=30, trust=25)
        w.rel(p["id"], n["id"]).update({"met": True, "knows_name": True})
        return ["개울가 둑 밑에서 울다 지쳐 잠든 아이를 찾았다. 어미는 아이를 끌어안고 한참을 울더니, 당신에게 거듭 고개를 숙였다."]
    return ["해가 질 때까지 찾았지만 보이지 않았다. 늦은 밤, 다른 사람이 아이를 데려왔다는 말을 들었다. 어미는 그래도 당신에게 고맙다고 했다."]


def _start_youxia(w):
    n = _npc(w, "협객", gender="male", age=w.rng.randrange(22, 38), ft="군인")
    n["title"] = "칼을 찬 협객"
    return (f"주막에서 {n['title']} 하나가 술잔을 내려놓으며 당신을 훑어본다. '이 고을에 쓸 만한 사내가 있다더니… "
            "우리 형제들은 의리 하나로 산다. 억울한 놈 대신 칼을 뽑고, 관아도 못 하는 일을 한다. 한 잔 받겠나?'"), {"npc": n["id"]}


def _opts_youxia(w, d):
    return [("drink", "술잔을 받고 형제의 연을 맺는다", "협객 무리에 든다"),
            ("test", "말보다 솜씨를 보자며 겨루기를 청한다", "겨루기"),
            ("no", "정중히 사양한다", "")]


def _done_youxia(w, d, oid):
    p = _p(w)
    n = w.characters[d["npc"]]
    w.rel(p["id"], n["id"]).update({"met": True, "knows_name": True})
    if oid == "drink":
        w.adjust(n["id"], p["id"], affection=25, trust=20)
        w.flags["youxia"] = n["id"]
        _fame(w, 1)
        p["personality"]["대담"] = clamp(p["personality"]["대담"] + 2, 0, 100)
        return [f"술잔을 단숨에 비웠다. {josa(n['name'], '이라는/라는')} 그 사내가 껄껄 웃으며 어깨를 쳤다. '이제부터 형제다.'",
                "그날 밤 형제들과 어울려 새벽까지 마셨다. 고을 뒷골목의 사정이 하나둘 귀에 들어오기 시작했다."]
    if oid == "test":
        n["attributes"]["무력"] = max(n["attributes"]["무력"], 55)
        if _won_fight(w, n["attributes"]["무력"]):
            w.adjust(n["id"], p["id"], respect=30, affection=15)
            _fame(w, 2)
            return ["목검을 맞대고 열댓 합. 사내의 목검이 먼저 땅에 떨어졌다. 그는 고개를 숙이며 '형님'이라 불렀다."]
        _hurt(w, 3, 10, "목검에 맞은 손목")
        w.adjust(n["id"], p["id"], respect=5)
        return ["몇 합 만에 손목을 맞고 목검을 놓쳤다. 사내는 웃으며 '배짱은 쓸 만하군' 하고 술잔을 밀어 주었다."]
    return ["정중히 사양했다. 사내는 '마음 바뀌면 찾아오게' 하고 자리를 떴다."]


def _start_sick(w):
    n = _npc(w, "나그네", gender="male", age=w.rng.randrange(40, 65), ft="상인")
    n["title"] = "행색이 초라한 나그네"
    n["health"] = 20
    return (f"고갯길 어귀에 {n['title']} 하나가 쓰러져 있다. 열이 펄펄 끓고 숨이 가쁘다. 옆에는 묵직해 보이는 봇짐이 놓여 있다. 지나가는 이는 아무도 없다."), {"npc": n["id"]}


def _opts_sick(w, d):
    out = [("carry", "업고 가까운 의원에게 데려간다", "의원 삯이 든다"),
           ("water", "물을 먹이고 그늘에 눕혀 준다", "")]
    if _p(w)["personality"]["도덕"] < 45:
        out.append(("take", "봇짐을 슬쩍 챙긴다", "악행"))
    out.append(("pass", "괜히 병이 옮을까 지나친다", ""))
    return out


def _done_sick(w, d, oid):
    p = _p(w)
    rng = w.rng
    n = w.characters[d["npc"]]
    if oid == "carry":
        cost = min(p["wealth"], 80)
        p["wealth"] -= cost
        n["health"] = 60
        w.adjust(n["id"], p["id"], affection=40, trust=30)
        w.rel(p["id"], n["id"]).update({"met": True, "knows_name": True})
        reward = rng.choice([0, 0, 300, 500])
        p["wealth"] += reward
        return [f"나그네를 업고 의원 집까지 갔다. 의원 삯 {cost}전은 당신이 냈다."] + (
            [f"사흘 뒤 몸을 추스른 나그네가 찾아와 {reward}전을 내밀었다. 먼 고을의 비단 장수였다."] if reward else
            ["나그네는 고맙다는 말을 거듭하며, 먼 고을에 오면 꼭 자기를 찾으라고 했다."])
    if oid == "water":
        n["health"] = 35
        w.adjust(n["id"], p["id"], affection=15)
        return ["물을 먹이고 그늘에 눕혀 주었다. 저녁 무렵 지나가던 수레가 그를 실어 갔다."]
    if oid == "take":
        got = rng.randrange(150, 450)
        p["wealth"] += got
        n["alive"] = rng.random() < 0.5
        if not n["alive"]:
            n["death_cause"] = "병"
            n["location"] = None
        w.log_event("crime_truth", [p["id"], n["id"]], [f"[진실] 플레이어가 쓰러진 나그네의 봇짐을 훔침 ({got}전)"], visibility="secret", source="고을")
        return [f"주위를 둘러보고 봇짐을 챙겼다. 안에는 {got}전어치 돈과 비단이 들어 있었다. 나그네는 눈을 뜨지 못했다."]
    return ["지나쳤다. 이튿날 고갯길에 시신이 하나 나왔다는 말이 돌았다." if rng.random() < 0.5 else "지나쳤다."]


TALENT_WORDS = {
    "무력": "팔다리에 장수의 기운이 서려 있소. 칼과 창을 잡으면 이름을 떨칠 상이오",
    "통솔": "눈썹 사이에 사람을 부릴 기운이 있소. 무리를 거느릴 상이오",
    "지력": "이마가 맑고 눈이 깊소. 머리로 천하를 셈할 상이오",
    "정치": "귀가 두텁고 입매가 단정하오. 고을을 다스릴 상이오",
    "매력": "얼굴에 사람을 끄는 빛이 있소. 사람이 절로 따를 상이오",
}


def _start_physio(w):
    n = _npc(w, "관상쟁이", gender="male", age=w.rng.randrange(50, 70), ft="고아")
    n["title"] = "눈이 반쯤 먼 관상쟁이"
    return (f"길모퉁이 돗자리에 앉은 {josa(n['title'], '이/가')} 지나가는 당신의 소매를 붙든다. '허, 그냥 지나칠 얼굴이 아닌데… 20전만 내시오. 타고난 그릇을 봐 드리리다.'"), {"npc": n["id"]}


def _opts_physio(w, d):
    return [("pay", "20전을 내고 얼굴을 내민다", "20전"), ("no", "웃어넘기고 지나간다", "")]


def _done_physio(w, d, oid):
    p = _p(w)
    if oid != "pay" or p["wealth"] < 20:
        return ["웃어넘기고 지나갔다. 등 뒤에서 '아까운 그릇이로고…' 하는 중얼거림이 들렸다."]
    p["wealth"] -= 20
    tal = p.get("talent") or p["attributes"]
    top = max(tal, key=tal.get)
    # 타고난 그릇은 맞히지만(재능), 지금 얼마나 닦았는지는 모른다 — 숫자는 말하지 않는다
    lines = [f"관상쟁이가 한참 얼굴을 더듬더니 말했다. '{TALENT_WORDS[top]}.'"]
    if p.get("talent") and p["attributes"][top] < tal[top] * 0.8:
        lines.append("'…헌데 그 그릇을 아직 반도 채우지 못했구려. 닦지 않은 칼은 녹이 스는 법이오.'")
    else:
        lines.append("'그릇을 제법 채웠구려. 때를 만나면 크게 쓰이겠소.'")
    return lines


def _start_veteran(w):
    n = _npc(w, "늙은 병졸", gender="male", age=w.rng.randrange(52, 66), ft="군인")
    n["title"] = "한쪽 다리를 저는 늙은 병졸"
    n["attributes"]["무력"] = max(n["attributes"]["무력"], 60)
    return (f"대장간 앞에서 {josa(n['title'], '이/가')} 창날을 갈고 있다. 서량에서 강족과 싸웠다는 그는 당신의 손을 보더니 말한다. "
            "'창 쥐는 법부터 틀렸군. 300전이면 열흘 동안 제대로 가르쳐 주지.'"), {"npc": n["id"]}


def _opts_veteran(w, d):
    out = []
    if _p(w)["wealth"] >= 300:
        out.append(("learn", "300전을 내고 열흘 동안 배운다", "열흘. 혼자 닦는 것보다 낫다"))
    out += [("ask", "싸움터 이야기를 청해 듣는다", "반나절"), ("no", "됐다며 지나간다", "")]
    return out


def _done_veteran(w, d, oid):
    p = _p(w)
    n = w.characters[d["npc"]]
    w.rel(p["id"], n["id"]).update({"met": True})
    if oid == "learn" and p["wealth"] >= 300:
        from engine import actions, growth
        p["wealth"] -= 300
        actions.train(w, "무예", 10)
        top = growth.ceiling(p, "무력")
        gain = 0
        for _ in range(3):  # 스승에게 배우면 혼자보다 빨리 는다
            if p["attributes"]["무력"] < top and w.rng.random() < 0.5:
                p["attributes"]["무력"] += 1
                gain += 1
        w.rel(p["id"], n["id"])["knows_name"] = True
        w.adjust(n["id"], p["id"], affection=15, respect=10)
        return ["열흘 동안 늙은 병졸의 호통을 들으며 창을 찔렀다. 발 디딤, 허리 비틀기, 창끝을 거두는 법.",
                "창이 전과 다르게 손에 붙는다." if gain else "아직 몸이 말을 듣지 않지만, 무엇이 틀렸는지는 알게 되었다."]
    if oid == "ask":
        w.advance_parts(1)
        p.setdefault("exp", {})["무예"] = p["exp"].get("무예", 0) + 5
        return ["늙은 병졸은 서량의 바람과 강족 기병 이야기를 늘어놓았다. 진(陣)이 무너지는 순간에 가장 많이 죽는다는 말이 귀에 박혔다."]
    return ["지나쳤다. 등 뒤에서 쇠 가는 소리가 계속 들렸다."]


# ------------------------------------------------------------ 봉기 뒤: 내 눈앞에서 벌어지는 일 (한 번은 반드시)

def _friend(w):
    from engine import opening
    return opening.pal(w, "friend")


def _start_raid(w):
    p = _p(w)
    f = _friend(w)
    text = ("새벽, 고을 어귀에서 징이 미친 듯이 울렸다. 누런 두건을 두른 무리 수백이 죽창과 낫을 들고 몰려와 관아 쪽으로 내달린다. "
            "불길이 치솟고, 문을 닫아건 집마다 아낙들이 아이 입을 틀어막았다.")
    if f and f.get("faction") == "황건" and f.get("location") == p.get("location"):
        text += f" 무리의 앞줄에서 죽창을 쥔 {josa(f['name'], '을/를')} 보았다. 어릴 적 그 얼굴이 낯설게 일그러져 있었다."
    if p.get("faction") == "황건":
        text += " 품속의 두건이 뜨겁게 느껴졌다."
    return text, {"friend": f["id"] if f else None}


def _opts_raid(w, d):
    p = _p(w)
    out = [("flee", "식구들을 데리고 뒷산으로 피한다", "목숨부터"),
           ("defend", "마을 장정들과 몽둥이를 들고 어귀를 막는다", "싸움")]
    out.append(("join", "두건을 두르고 무리에 섞여 관아로 간다" if p.get("faction") == "황건" else "그들 편에 서서 관아로 따라간다",
                "돌이킬 수 없는 길"))
    out.append(("hide", "문을 걸어 잠그고 숨어서 지켜본다", ""))
    return out


def _done_raid(w, d, oid):
    p = _p(w)
    rng = w.rng
    f = w.characters.get(d.get("friend")) if d.get("friend") else None
    if oid == "flee":
        return ["어린 식구를 업고 늙은 어른의 손을 끌며 뒷산으로 올랐다. 산마루에서 내려다본 고을에는 관아 지붕이 불타고 있었다.",
                "이틀 뒤 내려왔을 때, 무리는 곳간을 털어 다른 고을로 떠난 뒤였다. 집은 그대로였지만 이웃 몇 집은 잿더미가 되어 있었다."]
    if oid == "defend":
        from engine import growth
        if _won_fight(w, 52):
            growth.combat(w, foe_mu=50, won=True, weight=1.2)
            _fame(w, 4)
            out = ["장정 스무 명과 함께 마을 어귀에 수레를 엎어 막고 몽둥이를 휘둘렀다. 죽창 하나가 귀를 스쳤다. "
                   "두어 놈을 쓰러뜨리자 무리는 마을을 비켜 관아 쪽으로 흘러갔다.",
                   "마을은 무사했다. 장정들이 당신 이름을 부르며 어깨를 두드렸다."]
            if f and f.get("faction") == "황건":
                out.append(f"흩어지는 무리 속에서 {josa(f['name'], '이/가')} 한 번 돌아보았다. 그 눈길을 오래 잊지 못했다.")
                w.adjust(f["id"], p["id"], affection=-15, resentment=10)
            return out
        growth.combat(w, foe_mu=50, won=False, weight=0.8)
        _hurt(w, 10, 25, "어깨의 죽창 자국")
        return ["어귀를 막아섰지만 무리는 너무 많았다. 죽창에 어깨가 찔려 쓰러졌고, 이웃들이 끌어내 주었다.",
                "무리는 마을 곳간 두 곳을 털고 관아 쪽으로 몰려갔다."]
    if oid == "join":
        from data import appearance as A
        p["faction"] = "황건"
        p["faction_since"] = w.date
        A.change_current(p["appearance"], "clothing", (p["appearance"].get("current") or {}).get("clothing", "") + ", 머리에 누런 두건",
                         "황건에 가담", w.date_text(False))
        _infamy(w, 4)
        from engine import military as M
        camp = sorted(M.armies_at(w, p["location"], "황건"), key=lambda a: -a["troops"])
        out = ["두건을 머리에 두르고 무리에 섞였다. 관아 문이 부서지고, 아전들이 달아나고, 곳간에서 곡식 자루가 쏟아졌다. "
               "누군가 장부 더미에 불을 질렀다. 빚 문서가 타오르자 무리가 함성을 질렀다."]
        if camp and not p.get("army"):
            M.join(w, p["id"], camp[0]["id"], appointer="고을의 황건 무리")
            out.append("그날 밤 무리의 우두머리가 이름을 묻고 죽창 한 자루를 쥐여 주었다. 이제 황건의 무리다.")
        else:
            out.append("무리는 이튿날 곡식을 싣고 큰 무리가 있는 쪽으로 떠났다. 당신은 두건을 감추고 고을에 남아 때를 기다렸다.")
        if f and f.get("faction") == "황건":
            w.adjust(f["id"], p["id"], affection=15, trust=15)
            out.append(f"{josa(f['name'], '이/가')} 당신을 보고 씩 웃었다. '올 줄 알았다.'")
        w.add_chronicle("황건 무리를 따라 관아를 쳤다.")
        return out
    grain_loss = rng.random() < 0.5
    return ["문을 걸어 잠그고 문틈으로 내다보았다. 횃불을 든 무리가 골목을 휩쓸고 지나갔다.",
            "날이 밝자 관아는 불타 있었다." + (" 집 곳간의 곡식 몇 자루가 사라져 있었다." if grain_loss else " 다행히 집은 건드리지 않았다.")]


def _start_refugees(w):
    text = ("기주 쪽에서 피난민이 몰려왔다. 성문 밖 들판에 거적을 친 사람들이 수백이다. 아이를 안은 아낙들이 문간마다 먹을 것을 구걸하고, "
            "관아는 황건이 섞여 들까 봐 성문을 닫아걸었다. 굶주린 사람들의 눈길이 고을 곳간 쪽으로 쏠렸다.")
    return text, {}


def _opts_refugees(w, d):
    return [("feed", "집 곳간을 조금 열어 죽을 쑤어 나눈다", "인심"),
            ("take", "갈 곳 없는 한 집을 헛간에 들인다", "식구가 는다"),
            ("hire", "품삯을 싸게 쳐서 피난민을 일꾼으로 부린다", "이문"),
            ("shut", "문을 닫아걸고 모른 척한다", "")]


def _done_refugees(w, d, oid):
    p = _p(w)
    from engine import economy
    head = economy.home_head(w) or p
    if oid == "feed":
        head["wealth"] = max(0, head.get("wealth", 0) - 200)
        _fame(w, 3)
        return ["가마솥에 죽을 쑤어 성문 밖에 내갔다. 줄은 끝이 없었다. 솥이 바닥을 드러냈을 때, 늙은 사내 하나가 땅에 이마를 대고 절했다.",
                "그날 뒤로 고을 사람들은 당신 집을 두고 '인심 좋은 집'이라 불렀다."]
    if oid == "take":
        n = _npc(w, "피난민", gender="male", age=w.rng.randrange(25, 45), ft="농민")
        n["title"] = "기주에서 온 피난민"
        w.rel(p["id"], n["id"]).update({"met": True, "seen": True})
        w.adjust(n["id"], p["id"], affection=40, trust=30)
        head["wealth"] = max(0, head.get("wealth", 0) - 100)
        return [f"헛간을 치우고 기주에서 왔다는 {n['name']}네 식구를 들였다.",
                "사내는 밤마다 거록 이야기를 들려주었다. 장각의 무리가 어떻게 일어났는지, 관군이 어떻게 마을을 불태웠는지. 들을수록 바깥 세상이 무서웠다."]
    if oid == "hire":
        p["wealth"] += 120
        _infamy(w, 1)
        return ["굶주린 사내 다섯을 하루 열 전에 부렸다. 남들 반값이었다. 일은 빨리 끝났고 당신 손에는 120전이 남았다.",
                "사내 하나가 삯을 받으며 중얼거렸다. '사람 목숨값이 이리 싸구나.'"]
    return ["문을 닫아걸었다. 밤새 문밖에서 아이 우는 소리가 끊이지 않았다. 아침에 보니 문간에 누군가 쓰러져 있었다."]


def _start_caught(w):
    f = _friend(w)
    if (f.get("away") or {}).get("why") == "관아에 끌려감":
        # 첫 사건 때 당신이 고발해 옥에 갇힌 벗: 봉기가 터지자 관아가 본보기로 끌어낸다
        f["away"] = None
        f["location"] = _p(w)["location"]
        text = (f"봉기 소식이 닿자 관아는 옥에 가둬 두었던 태평도 무리를 저잣거리로 끌어냈다. 본보기로 목을 벤다는 방이 붙었다. "
                f"밧줄에 묶인 무리 속에 {josa(f['name'], '이/가')} 있었다. 당신이 고발한 그 벗이었다. 눈이 마주쳤다.")
    else:
        text = (f"관아 병졸들이 마을을 뒤져 태평도에 든 사람들을 끌어냈다. 밧줄에 줄줄이 묶여 끌려가는 무리 속에 벗 {josa(f['name'], '이/가')} 있었다. "
                "얼굴이 퉁퉁 부어 있었다. 눈이 마주쳤다. 입술이 달싹였지만 소리는 나오지 않았다.")
    f["held"] = "관아"  # 옥에 갇혔다: 풀려나기 전에는 찾아오거나 말을 섞을 수 없다 (묶여 간 벗이 이튿날 두건을 두르고 찾아오던 것)
    return text, {"friend": f["id"]}


def _opts_caught(w, d):
    out = [("plead", "관아로 따라가 꾐에 넘어간 것뿐이라고 빈다", "말솜씨"),
           ("bribe", "옥졸에게 돈을 쥐여 밤에 몰래 빼낸다", "300전")]
    out.append(("break", "밤에 옥 담을 넘어 벗을 꺼낸다", "목숨을 건 일"))
    out.append(("away", "고개를 돌린다", ""))
    return out


def _done_caught(w, d, oid):
    p = _p(w)
    rng = w.rng
    f = w.characters[d["friend"]]
    fn = f["name"]
    if oid == "plead" and rng.random() < 0.3 + p["attributes"]["매력"] / 250:
        f["faction"] = None
        f.pop("held", None)
        w.adjust(f["id"], p["id"], affection=30, trust=30)
        return ["관아 마당에 무릎을 꿇고 빌었다. 어려서부터 아는 순한 녀석이라고, 굶다 못해 죽 한 그릇에 넘어간 것뿐이라고.",
                f"현위는 한참 당신을 내려다보더니 곤장 스무 대로 끝내라고 했다. 피투성이가 되어 나온 {josa(fn, '은/는')} 당신 어깨에 기대 울었다."]
    if oid == "bribe" and p["wealth"] >= 300:
        p["wealth"] -= 300
        f["location"] = "georok"
        f["away"] = None
        f.pop("held", None)
        w.adjust(f["id"], p["id"], affection=40, trust=40)
        return ["옥졸의 소매에 300전을 밀어 넣었다. 그날 밤 옥문 빗장이 슬그머니 풀려 있었다.",
                f"{josa(fn, '은/는')} 당신 손을 한 번 꽉 쥐고 어둠 속으로 사라졌다. '이 빚은 꼭 갚는다.' 거록 쪽으로 간다고 했다."]
    if oid == "break":
        from engine import growth
        if _won_fight(w, 55, spread=20):
            growth.combat(w, foe_mu=55, won=True, weight=1.0)
            f["location"] = "georok"
            f.pop("held", None)
            w.adjust(f["id"], p["id"], affection=50, trust=50)
            _infamy(w, 3)
            return ["달 없는 밤, 옥 담을 넘었다. 졸던 옥졸의 뒤통수를 몽둥이로 내리치고 열쇠를 빼앗았다.",
                    f"{josa(fn, '은/는')} 맨발로 담을 넘어 달아났다. 이튿날 관아는 범인을 찾는다며 마을을 뒤집었다. 당신 이름을 입에 올리는 사람은 없었지만, 몇몇은 알고 있는 눈치였다."]
        _hurt(w, 15, 30, "옥졸의 몽둥이에 맞은 머리")
        _infamy(w, 2)
        oid = "away"
        lead = ["옥 담을 넘다 옥졸에게 들켰다. 몽둥이찜질을 당하고 간신히 달아났다. 얼굴은 보이지 않은 것 같았다."]
    else:
        lead = ["돈도 말도 소용이 없었다." if oid in ("plead", "bribe") else "고개를 돌렸다. 밧줄에 끌려가는 발소리가 오래 귓가에 남았다."]
    f["alive"] = False
    f["location"] = None
    f["death_cause"] = "황건에 든 죄로 처형됨"
    w.log_event("death", [f["id"]], [f"{{p:{f['id']}|이/가}} 황건에 든 죄로 저잣거리에서 목이 베였다"], cause="처형", region=p.get("location"))
    w.add_chronicle(f"어릴 적 벗 {josa(fn, '이/가')} 황건에 든 죄로 처형되었다.")
    return lead + [f"사흘 뒤, 저잣거리에서 태평도에 든 자들의 목이 베였다. 그 가운데 {josa(fn, '이/가')} 있었다. "
                   "어릴 적 함께 산을 뛰어다니던 그 얼굴이 장대 끝에 걸렸다."]


def _start_manhunt(w):
    text = ("관아 병졸들이 마을을 돌며 태평도에 든 자들을 잡아들인다. 아전이 들고 다니는 명부에, 그날 밤 모임에 있던 사람들 이름이 적혀 있다고 했다. "
            "누군가 밀고를 한 것이다. 당신 이름도 그 명부에 있을지 모른다.")
    return text, {}


def _opts_manhunt(w, d):
    return [("run", "밤을 틈타 고을을 빠져나가 무리가 있는 쪽으로 달아난다", "고향을 떠난다"),
            ("burn", "두건을 아궁이에 태우고 아무 일 없던 척한다", "운에 맡긴다"),
            ("give", "관아에 나가 스스로 고하고 용서를 빈다", "벌을 받는다")]


def _done_manhunt(w, d, oid):
    p = _p(w)
    rng = w.rng
    if oid == "run":
        from data.regions import travel_days
        dest = min(("georok", "yeongcheon"), key=lambda r: travel_days(p["location"], r) or 99)
        w.flags["route_to"] = dest
        lead = ["식구들이 잠든 틈에 짐 하나를 꾸려 사립문을 나섰다. 뒤를 돌아보지 않으려 애썼다.",
                f"무리가 모여 있다는 {REGIONS[dest]['name']} 쪽으로 길을 잡았다. 이제 고향에는 돌아오기 어려울 것이다."]
        from engine import actions
        hop = actions.next_hop(p["location"], dest)
        if hop:
            res = actions.start_travel(w, hop)  # 말로만 떠나지 않는다: 그 밤으로 길에 오른다
            return lead + list(res.get("facts", []))
        return lead
    if oid == "burn":
        from data import appearance as A
        p["faction"] = None
        cur = (p["appearance"].get("current") or {}).get("clothing", "")
        A.change_current(p["appearance"], "clothing", cur.replace(", 품속에 감춘 누런 두건", ""), "두건을 태움", w.date_text(False))
        if rng.random() < 0.7:
            return ["두건을 아궁이에 넣었다. 누런 천이 오그라들며 타는 냄새가 났다.",
                    "병졸들은 당신 집 앞을 지나쳐 갔다. 명부에 이름이 없었던 것인지, 아전이 그냥 넘어간 것인지는 알 수 없었다."]
        _hurt(w, 10, 20, "곤장 자국")
        return ["두건을 태웠지만 늦었다. 병졸들이 문을 걷어차고 들어와 당신을 끌고 갔다.",
                "관아 마당에서 곤장 스무 대를 맞았다. 다시는 요사스러운 무리와 어울리지 않겠다는 다짐을 받고서야 풀려났다."]
    _hurt(w, 8, 15, "곤장 자국")
    p["faction"] = None
    return ["관아에 나가 스스로 고했다. 현위는 뜻밖이라는 얼굴로 당신을 보더니 곤장 열 대로 끝냈다.",
            "'제 발로 온 놈은 처음이다. 다음에 또 보면 그땐 목이다.'"]


AFTERSHOCK = {
    "caught": (_start_caught, _opts_caught, _done_caught),
    "raid": (_start_raid, _opts_raid, _done_raid),
    "manhunt": (_start_manhunt, _opts_manhunt, _done_manhunt),
    "refugees": (_start_refugees, _opts_refugees, _done_refugees),
}


def aftershock(world, day):
    """봉기 뒤 며칠~한 달 반 사이, 고향에 있는 주인공의 눈앞에서 한 번은 반드시 일이 벌어진다 (남의 일이 아니게)."""
    p = _p(world)
    if world.flags.get("aftershock_done") or not _fired(world, "uprising") or world.phase != "world" \
            or p.get("army") or world.flags.get("player_traveling") or active(world) or world.visit:
        return
    start = next((h["date"] for h in world.heard_news if h["id"] == "uprising"), None)
    if start is None or not (start + 2 <= day <= start + 45) or world.rng.random() > 0.12:
        return
    from engine import opening
    f = opening.pal(world, "friend")
    home = p.get("location") == p.get("home")
    jailed = f and f["alive"] and (f.get("away") or {}).get("why") == "관아에 끌려감" and home
    if f and f["alive"] and f.get("faction") == "황건" and (f.get("location") == p.get("location") or jailed) \
            and p.get("faction") != "황건":
        k = "caught"
    elif home and p.get("home") in opening.YELLOW_HOME:
        k = "raid"
    elif p.get("faction") == "황건":
        k = "manhunt"
    elif p.get("location") not in opening.YELLOW_HOME:
        k = "refugees"
    else:
        return
    world.flags["aftershock_done"] = True
    text, data = AFTERSHOCK[k][0](world)
    world.flags["incident"] = {"kind": "as_" + k, "data": data, "until": day + LIFE, "loc": p["location"], "text": text}
    world.witnessed.append({"text": text, "here": True, "stop": True})
    world.flags["history_here"] = True  # 하던 일을 그날 멈춘다


INCIDENTS = {
    "physio": (lambda w: True, _start_physio, _opts_physio, _done_physio),
    "veteran": (lambda w: True, _start_veteran, _opts_veteran, _done_veteran),
    "taiping": (_when_taiping, _start_taiping, _opts_taiping, _done_taiping),
    "caravan": (_when_caravan, _start_caravan, _opts_caravan, _done_caravan),
    "wrestle": (lambda w: True, _start_wrestle, _opts_wrestle, _done_wrestle),
    "fire": (lambda w: True, _start_fire, _opts_fire, _done_fire),
    "corvee": (_when_corvee, _start_corvee, _opts_corvee, _done_corvee),
    "scholar": (lambda w: True, _start_scholar, _opts_scholar, _done_scholar),
    "debt": (lambda w: True, _start_debt, _opts_debt, _done_debt),
    "deserter": (_when_deserter, _start_deserter, _opts_deserter, _done_deserter),
    "salt": (lambda w: True, _start_salt, _opts_salt, _done_salt),
    "lost": (lambda w: True, _start_lost, _opts_lost, _done_lost),
    "youxia": (lambda w: "youxia" not in w.flags, _start_youxia, _opts_youxia, _done_youxia),
    "sick": (lambda w: True, _start_sick, _opts_sick, _done_sick),
}
# 봉기 뒤의 일은 저절로 뜨는 고을 사건 고르기에는 끼지 않는다 (aftershock가 한 번 띄운다)
for _k, (_s, _o, _d) in AFTERSHOCK.items():
    INCIDENTS["as_" + _k] = (lambda w: False, _s, _o, _d)


# ------------------------------------------------------------ 굴리기

def active(world):
    inc = world.flags.get("incident")
    if inc and (world.date > inc["until"] or inc.get("loc") != _p(world).get("location")):
        world.flags.pop("incident", None)
        return None
    return inc


def maybe_start(world, chance):
    """사건을 하나 띄운다. 띄웠으면 그 글을 돌려준다."""
    if active(world) or world.phase != "world" or _p(world).get("army") or world.rng.random() >= chance:
        return None
    seen = world.flags.setdefault("inc_seen", {})
    pool = [k for k, (when, *_rest) in INCIDENTS.items()
            if (world.date - seen.get(k, -10 ** 6)) >= REPEAT_GAP and when(world)]
    if not pool:
        return None
    # 그 시절에만 있는 일을 먼저 (태평도 도인은 184년 봄에)
    k = "taiping" if "taiping" in pool and world.rng.random() < 0.5 else world.rng.choice(pool)
    text, data = INCIDENTS[k][1](world)
    seen[k] = world.date
    world.flags["incident"] = {"kind": k, "data": data, "until": world.date + LIFE, "loc": _p(world)["location"], "text": text}
    world.log_event("town_incident", [world.player_id], [text], visibility="private", source="고을")
    return text


def candidates(world):
    inc = active(world)
    if not inc or world.phase != "world" or world.talking_to:
        return []
    opts = INCIDENTS[inc["kind"]][2](world, inc["data"])
    return [{"id": f"inc:{oid}", "label": label, "hint": hint or "눈앞의 일"} for oid, label, hint in opts]


def resolve(world, aid):
    inc = world.flags.pop("incident", None)
    if not inc:
        return {"scene_type": "routine", "facts": ["이미 지나간 일이었다."]}
    oid = aid.split(":", 1)[1]
    facts = INCIDENTS[inc["kind"]][3](world, inc["data"], oid)
    world.add_chronicle(facts[0][:60])
    return {"scene_type": "routine", "facts": facts}


def daily(world, day):
    """약속된 돈 받기 등 (소금 거래). 봉기 뒤의 일."""
    aftershock(world, day)
    pend = world.flags.get("pending_pay")
    if not pend:
        return
    keep = []
    for x in pend:
        if day >= x["day"]:
            _p(world)["wealth"] += x["amount"]
            world.witnessed.append({"text": x["text"]})
            world.add_chronicle(x["text"])
        else:
            keep.append(x)
    world.flags["pending_pay"] = keep
