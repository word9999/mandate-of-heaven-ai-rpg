"""AI 역사 연출가.

주요 인물이 살아 있으면 역사는 정해진 사건(history·history2·history3)대로 흐른다.
주요 인물이 제 때보다 일찍 죽어 역사가 갈라졌거나, 정해진 사건이 끝난 뒤(201년~)에는 이 연출가가 빈자리를 채운다.

나눠 맡기
- 엔진: 지금 판을 정리하고, **실제로 가능한 행동 후보만** 만든다 (공격, 빈 주 차지, 화친, 모병, 장수의 귀순).
         고른 행동을 검사해 반영하고, 싸움의 승패도 엔진이 셈한다. 죽은 사람을 살리거나 없는 군대를 만들지 못한다.
- AI: 후보 가운데 그 인물다운 것을 0~2개 고르고, 소식 글을 쓴다. 키가 없으면 엔진이 규칙으로 고른다.
- 군주가 죽어 주인 잃은 군은 엔진이 규칙대로 그 세력의 가장 나은 장수에게 넘긴다(계승).
"""

from data.regions import REGIONS, travel_days
from engine import calendar
from engine import offices as OF
from engine.world import clamp, josa

INTERVAL = 75          # 며칠마다 한 번 움직이나
SCRIPT_END = calendar.to_ord(221, 1, 1)   # 정해진 역사(220년 한의 끝까지)가 끝나는 때. 이때부터는 갈라지지 않았어도 연출가가 움직인다
NOT_LORDS = {"관군", "황건", "백파적", "사병", "반란군", "천자 호위군", "장순 반란군", "양주 반란군", "구성의 무리", "흑산적", "산월",
             "관동군", "탁현 의용군"}   # 동탁군은 군웅이다 (동탁이 살아남은 판에서 연출가가 움직인다)
# 주요 인물이 역사에서 죽은 해. 이보다 일찍 죽으면 '역사가 갈라졌다'
HIST_DEATH = {"caocao": 220, "liubei": 223, "yuanshao": 202, "sunce": 200, "sunquan": 252, "lvbu": 198, "yuanshu": 199,
              "liubiao": 208, "gongsunzan": 199, "taoqian": 194, "guanyu": 219, "zhangfei": 221, "dongzhuo": 192,
              "sunjian": 191, "zhangxiu": 207, "liuzhang": 219, "mateng": 212, "zhugeliang": 234, "zhouyu": 210,
              "guojia": 207, "yuantan": 205, "yuanshang": 207, "yuanxi": 207, "kongrong": 208, "huangzu": 208, "lusu": 217,
              "zhaoyun": 229, "xiahoudun": 220, "caoren": 223, "zhangliao": 222,
              "pangtong": 214, "xunyu": 212, "xiahouyuan": 219, "liuqi": 209, "huangzhong": 220, "fazheng": 220, "lumeng": 219,
              "pangde": 219, "caopi": 226, "liuxie": 234, "machao": 222, "simayi": 251}
COURT = {"하진군"}     # 조정을 쥔 세력: 도성을 지킬 뿐, 스스로 목을 칭하며 주를 차지하지 않는다
PROV_SEAT = {"예주": "paeguk", "기주": "wigun", "연주": "jeeum", "서주": "habi", "청주": "jeguk", "형주": "namgun",
             "양주(揚州)": "gugang", "익주": "chokgun", "양주(涼州)": "hanyang", "병주": "taewon", "유주": "gwangyang", "교주": "namhae"}


# ------------------------------------------------------------ 판 정리

def _K(world, key):
    from engine.history import K
    return K(world, key)


def diverged(world):
    """주요 인물이 제 때보다 일찍 죽었거나, 주인공이 갈림길에서 역사를 바꿨으면 True (역사가 갈라짐)."""
    if world.flags.get("diverged"):
        return True
    if world.flags.get("xr_changed") is not None:
        world.flags["diverged"] = "갈림길"
        return True
    for key, year in HIST_DEATH.items():
        c = _K(world, key)
        if c and not c["alive"]:
            d = (c.get("death") or {}).get("date")
            if d is not None and calendar.from_ord(d)[0] < year:
                world.flags["diverged"] = key
                return True
    return False


def lords(world):
    """세력마다 군주와 주력군. {세력: {"leader": ch, "army": army, "armies": [...], "troops": n}}"""
    out = {}
    dz = _K(world, "dongzhuo")
    for a in world.armies:
        if not a["alive"] or a["faction"] in NOT_LORDS or a["faction"] is None:
            continue
        if a["faction"] == "동탁군" and not (dz and dz["alive"]):
            continue  # 동탁이 죽은 뒤 남은 서량의 군은 정해진 역사(이각·곽사)가 거둔다
        if a["faction"] == "동탁군" and dz["id"] != a["commander"] and not any(
                x["alive"] and x["faction"] == "동탁군" and x["commander"] == dz["id"] for x in world.armies):
            continue
        f = out.setdefault(a["faction"], {"armies": [], "troops": 0})
        f["armies"].append(a)
        f["troops"] += a["troops"]
    for fac, f in out.items():
        f["armies"].sort(key=lambda a: -a["troops"])
        f["army"] = f["armies"][0]
        cmd = world.characters.get(f["army"]["commander"])
        f["leader"] = cmd if cmd and cmd["alive"] else None
    return out


def provinces(world):
    """주마다 그 주를 쥔 세력 {주: 세력 이름(세력이 없는 목·자사는 그 사람 이름)}.
    관직은 한 사람에 하나뿐이라, 한 세력이 여러 주를 가지는 것은 따로 적어 둔다(world.flags["territory"])."""
    L = lords(world)
    held = {}
    for c in world.characters.values():
        o = c.get("office")
        if c["alive"] and o and o["pos"] in ("jumok", "jasa"):
            if c.get("faction") and c["faction"] not in L:
                continue  # 세력이 무너진 사람(유요 등)의 관직은 이름뿐이다
            held.setdefault(o["where"], c.get("faction") if c.get("faction") in L else c["name"])
    for p, fac in (world.flags.get("territory") or {}).items():
        if fac in L:
            held[p] = fac
    return held


# 그때까지 일어난 역사로 땅 주인을 정한다: (주, 군주, 이 사건들 가운데 하나가 일어났으면)
HIST_LAND = [  # 일어난 차례대로. 뒤의 것이 앞의 것을 덮는다
    ("기주", "yuanshao", ("yuanshao_jizhou", "warlords")), ("형주", "liubiao", ("warlords",)), ("서주", "taoqian", ("warlords",)),
    ("연주", "caocao", ("caocao_yanzhou",)), ("양주(揚州)", "yuanshu", ("yuanshu_huainan",)), ("유주", "gongsunzan", ("liuyu_death",)),
    ("익주", "liuzhang", ("liuyan_death",)), ("서주", "liubei", ("taoqian_death",)), ("양주(揚州)", "sunce", ("sunce_kuaiji",)),
    ("서주", "lvbu", ("lvbu_xiapi", "lvbu_xuzhou_alt")), ("예주", "caocao", ("fengtianzi",)), ("서주", "caocao", ("baimenlou",)),
    ("청주", "yuanshao", ("yijing",)), ("유주", "yuanshao", ("yijing",)), ("병주", "yuanshao", ("yijing",)),
    ("서주", "caocao", ("caocao_east",)), ("양주(揚州)", "sunquan", ("sunce_death",)),
    ("형주", "liubei", ("jingzhou_loan",)), ("익주", "liubei", ("chengdu",)), ("형주", "sunquan", ("jingzhou_lost",)),
]


def seed_territory(world):
    """연출가가 처음 움직일 때 한 번: 이미 흘러간 역사대로 각 주의 주인을 적는다 (나중 사건이 앞의 것을 덮는다)."""
    if world.flags.get("territory_seeded"):
        return
    world.flags["territory_seeded"] = True
    L = lords(world)
    terr = world.flags.setdefault("territory", {})
    seed = {}
    for prov, key, evs in HIST_LAND:
        if not any(e in world.history["fired"] for e in evs):
            continue
        c = _K(world, key)
        if c and c["alive"] and c.get("faction") in L:
            seed[prov] = c["faction"]
    for prov, fac in seed.items():
        terr.setdefault(prov, fac)  # 역사 사건이 이미 적어 둔 땅 주인(_take)이 먼저다


def rest(world, fac, days):
    """그 세력은 days일 동안 먼저 쳐들어가지 않는다 (큰 싸움 뒤 군을 추스름)."""
    r = world.flags.setdefault("rest", {})
    r[fac] = max(r.get(fac, 0), world.date + days)


def capacity(world, fac, held=None):
    """그 세력의 땅이 먹여 살릴 수 있는 군사 수 (주 하나에 3만, 땅이 없어도 떠돌이 군 1만 5천)."""
    held = held if held is not None else provinces(world)
    return 15000 + 30000 * sum(1 for owner in held.values() if owner == fac)


def _take(world, prov, fac):
    """그 주를 그 세력의 땅으로 적고, 진 쪽 사람이 쥐고 있던 목·자사 자리는 비운다."""
    world.flags.setdefault("territory", {})[prov] = fac
    for c in world.characters.values():
        o = c.get("office")
        if c["alive"] and o and o["pos"] in ("jumok", "jasa") and o["where"] == prov and c.get("faction") != fac:
            OF.dismiss(world, c["id"], "주를 빼앗김", quiet=True)


def _loc(a):
    return a.get("location") or (a.get("marching") or {}).get("dest")


def _power(world, a):
    cmd = world.characters.get(a["commander"]) or {}
    tong = (cmd.get("attributes") or {}).get("통솔", 50)
    return a["troops"] * (0.5 + a["training"] / 200) * (0.4 + a["morale"] / 160) * (0.7 + tong / 250)


def feud(world, fa, fb):
    """피맺힌 원한(아버지를 죽인 원수 등)이 아직 살아 있는가. 그동안은 화친하지 않는다."""
    for x in world.flags.get("feud", []):
        a, b, key = x
        if {a, b} == {fa, fb}:
            c = _K(world, key) if key else None
            if not key or (c and c["alive"]):
                return True
    return False


def fought_lately(world, fa, fb, days=365):
    """두 세력이 days일 안에 싸웠는가 (연출가의 싸움과 정해진 역사의 큰 싸움 모두)."""
    pair = "|".join(sorted((fa, fb))) + "@"
    if any(k.startswith(pair) and world.date - d < days for k, d in (world.flags.get("clash_seen") or {}).items()):
        return True
    return world.date - (world.flags.get("hist_clash") or {}).get("|".join(sorted((fa, fb))), -9999) < days


_KN = "영일이삼사오육칠팔구"


def _kn(n):
    """1~99를 한글 수로 (1은 '천·만' 앞에서 뺀다: 천, 만, 이만, 십오만)."""
    t, o = divmod(n, 10)
    s = ("" if t <= 1 else _KN[t]) + ("십" if t else "") + ("" if o == 0 else _KN[o])
    return "" if s == "일" else s


def rough(n):
    """소식에 쓰는 군사 수: 그 시대 사람이 듣는 대로 어림한다 (10368명 → 만여 명, 15000명 → 만 오천여 명)."""
    n = int(n)
    if n < 100:
        return "수십 명"
    if n < 1000:
        return f"{_kn(n // 100)}백여 명"
    if n < 10000:
        return f"{_kn(n // 1000)}천여 명"
    man, ch = divmod(n, 10000)
    ch //= 1000
    return f"{_kn(man) if man < 100 else man}만{(' ' + _kn(ch) + '천') if ch else ''}여 명"


def fname(world, fac, L=None):
    """소식에 쓰는 세력 이름. '원소군'처럼 죽은 사람의 이름을 단 세력을 다른 사람이 이끌면 그 사람의 이름으로 (원상군).
    세력의 속 이름(fac)은 그대로 둔다 — 정해진 역사 사건들이 그 이름으로 세력을 찾는다."""
    if not fac or not fac.endswith("군") or len(fac) < 3:
        return fac
    L = L if L is not None else lords(world)
    ld = (L.get(fac) or {}).get("leader")
    base = fac[:-1]
    if not ld or ld["name"] == base:
        return fac
    dead = any(c["name"] == base and c.get("historical") and not c["alive"] for c in world.characters.values())
    return f"{ld['name']}군" if dead else fac


# ------------------------------------------------------------ 계승 (규칙)

def succession(world):
    """군주가 죽어 주인 잃은 세력의 군을 그 세력의 가장 나은 장수가 잇는다. 아무도 없으면 군이 흩어진다."""
    news = []
    for fac, f in lords(world).items():
        a = f["army"]
        if f["leader"]:
            continue
        cands = [c for c in world.characters.values() if c["alive"] and c.get("faction") == fac and c["id"] != world.player_id
                 and world.age_of(c["id"]) >= 16]
        if not cands:
            from engine import military as M
            M.collapse(world, a)
            news.append((f"{josa(fac, '은/는')} 이끌 사람을 잃고 흩어졌다. 군사들은 저마다 고향으로 돌아가거나 이웃 군웅에게 몸을 맡겼다.", a.get("location")))
            continue
        best = max(cands, key=lambda c: (bool(c.get("historical")), c["attributes"]["통솔"] + c["attributes"]["매력"] // 2))
        a["commander"] = best["id"]
        best["army"] = a["id"]
        a["morale"] = max(20, a["morale"] - 15)
        news.append((f"주인을 잃은 {fac}의 무리는 {josa(best['name'], '이/가')} 거두어 이끌게 되었다.", _loc(a)))
        world.log_event("succession", [best["id"]], [f"{{p:{best['id']}|이/가}} {josa(fac, '을/를')} 이어받음"], source="연출가")
    return news


# ------------------------------------------------------------ 후보 만들기

def options(world):
    """지금 판에서 실제로 할 수 있는 일들. 엔진이 만든 것만 AI가 고를 수 있다."""
    from engine.battle import hostile
    L = lords(world)
    held = provinces(world)
    # 군웅 할거(193) 앞에는 각 주에 아직 조정이 세운 목·자사가 있다. '주인 없는 주'를 차지하는 일은 그 뒤부터다
    split = "warlords" in world.history["fired"]
    out = []
    for fac, f in L.items():
        ld, a = f["leader"], f["army"]
        if not ld or not _loc(a) or a.get("marching") or a["status"] == "포위":
            continue
        here = _loc(a)
        resting = (world.flags.get("rest") or {}).get(fac, 0) > world.date  # 큰 싸움 뒤 군을 추스르는 중
        # 도성을 지키는 조정의 군(하진), 장안에서 천자를 끼고 있는 동탁: 멀리 치러 나가거나 주를 차지하지 않는다
        court = fac in COURT or (fac == "동탁군" and "changan_move" in world.history["fired"])
        reach = 8 if fac in COURT else 20  # 동탁은 장안을 비우지 않되, 관중 밖의 원수를 치러 군사는 낸다
        # 1) 공격: 스무 날 길 안의 원수
        for g, gf in L.items():
            if g == fac or resting:
                continue
            for b in gf["armies"]:
                there = _loc(b)
                if not there or not hostile(fac, g, world):
                    continue
                d = travel_days(here, there)
                if d is None or d > reach:
                    continue
                out.append({"kind": "attack", "actor": fac, "target": g, "army": a["id"], "foe": b["id"], "region": there,
                            "desc": f"{fname(world, fac, L)}({ld['name']}, {a['troops']}명)이 {REGIONS[there]['name']}의 {fname(world, g, L)}({b['troops']}명)을 친다",
                            "ratio": round(_power(world, a) / max(1, _power(world, b)), 2), "days": d})
        # 2) 빈 주 차지: 주인 없는 주의 치소가 가깝고(열이틀 길), 원수의 군이 거기 없을 때.
        #    지금 원수와 맞붙어 있는 군(엿새 길 안에 원수의 군)은 싸움터를 버리고 먼 땅을 집으러 가지 않는다
        engaged = any(hostile(fac, gg, world) and (travel_days(here, _loc(b)) or 99) <= 6
                      for gg, gf in L.items() if gg != fac for b in gf["armies"] if _loc(b))
        for prov, seat in PROV_SEAT.items():
            if not split or court or engaged or prov in held or seat not in REGIONS:
                continue
            d = travel_days(here, seat)
            if d is None or d > 12:
                continue
            if any(_loc(b) == seat and hostile(fac, gg, world) for gg, gf in L.items() for b in gf["armies"]):
                continue
            out.append({"kind": "occupy", "actor": fac, "province": prov, "army": a["id"], "region": seat,
                        "desc": f"{fname(world, fac, L)}({ld['name']})이 주인 없는 {prov}에 들어가 {REGIONS[seat]['name']}을 차지한다", "days": d})
        # 3) 화친: 서로 원수인데 둘 다 셋째 세력에 밀릴 때
        for g, gf in L.items():
            if g <= fac or not hostile(fac, g, world) or not gf["leader"] or feud(world, fac, g) or fought_lately(world, fac, g):
                continue  # 아버지를 죽인 원수와는, 또 한 해 안에 피를 본 사이와는 화친하지 않는다 (관도 직후 원소·조조의 화친)
            strongest = max(x["troops"] for x in L.values())
            if f["troops"] < strongest * 0.6 and gf["troops"] < strongest * 0.6:
                out.append({"kind": "truce", "actor": fac, "target": g,
                            "desc": f"{josa(fname(world, fac, L), '과/와')} {fname(world, g, L)}이 더 큰 세력에 맞서려고 화친한다"})
        # 4) 군사를 모은다: 다스리는 땅이 먹여 살릴 수 있는 만큼만
        cap = capacity(world, fac, held)
        if f["troops"] < cap * 0.7:
            out.append({"kind": "recruit", "actor": fac, "army": a["id"], "region": here, "cap": cap,
                        "desc": f"{fname(world, fac, L)}이 {REGIONS[here]['name']}에서 군사를 더 모으고 둔전을 일군다 (땅이 먹일 수 있는 군사 {cap}명 남짓)"})
        # 5) 장수의 귀순: 충성이 낮은 역사 인물 장수가 더 큰 군웅에게
        for c in world.characters.values():
            if not (c["alive"] and c.get("historical") and c.get("faction") == fac and c["id"] != ld["id"] and c["id"] != world.player_id):
                continue
            if c["personality"]["충성"] >= 45 or c.get("defected") is not None:
                continue  # 충성이 높거나, 연출가 손으로 이미 한 번 주인을 바꾼 사람은 아니다 (진규가 네 주인을 갈아타던 것)
            # 기울어 가는 세력에서, 가까이 있는 훨씬 큰 군웅에게로만 (서량의 이각·곽사가 하북의 원소에게 가던 것)
            bigger = [g for g, gf in L.items() if g != fac and gf["leader"] and gf["troops"] > f["troops"] * 2
                      and (travel_days(c.get("location") or here, _loc(gf["army"])) or 99) <= 12]
            for g in bigger[:1]:
                out.append({"kind": "defect", "actor": fac, "target": g, "who": c["id"],
                            "desc": f"{fname(world, fac, L)}의 {josa(c['name'], '이/가')} {fname(world, g, L)}({L[g]['leader']['name']})에게 몸을 의탁한다"})
    for i, o in enumerate(out):
        o["id"] = f"o{i + 1}"
    return out[:40]


# ------------------------------------------------------------ 반영 (엔진)

def apply(world, o):
    """고른 행동을 실제로 반영한다. 반환: (엔진이 정한 결과 한 줄, 주요 사건인가)"""
    from engine import military as M
    from engine.history3 import _war, _peace, _relocate, _clash
    L = lords(world)
    f = L.get(o["actor"])
    if not f or not f["leader"]:
        return None, False
    ld = f["leader"]
    if o["kind"] == "attack":
        a, b = M.army(world, o["army"]), M.army(world, o["foe"])
        if not (a and b and a["alive"] and b["alive"]):
            return None, False
        _war(world, o["actor"], o["target"])
        _relocate(world, a, _loc(b))
        if _clash(world, a, b, f"ai_{world.flags.get('ai_seq', 0)}"):
            return f"{fname(world, o['actor'], L)}의 {josa(ld['name'], '이/가')} {REGIONS[_loc(b)]['name']} 쪽으로 쳐들어갔다. 들판에서 두 군이 마주쳤다.", True
        rng = world.rng
        pa, pb = _power(world, a), _power(world, b)
        win = rng.random() < pa / (pa + pb)
        w_, l_ = (a, b) if win else (b, a)
        lost = int(l_["troops"] * rng.uniform(0.3, 0.6))
        l_["troops"] -= lost
        # 이긴 쪽의 잃은 군사는 제 군사의 절반을 넘지 않는다 (작은 군이 큰 군을 이겨 군사 수가 0 아래로 떨어지던 것)
        w_["troops"] = max(500, w_["troops"] - min(int(lost * rng.uniform(0.3, 0.6)), w_["troops"] // 2))
        l_["morale"] = max(5, l_["morale"] - 30)
        w_["morale"] = min(95, w_["morale"] + 8)
        wl = world.characters.get(w_["commander"]) or {}
        ll = world.characters.get(l_["commander"]) or {}
        rest(world, l_["faction"], 150)  # 진 쪽은 다섯 달, 이긴 쪽도 석 달은 군을 추스른다
        rest(world, w_["faction"], 90)
        place = REGIONS[_loc(b)]["name"]
        text = _battle_text(world, w_, l_, lost, place, L)
        # 역사에서 아직 살아 있을 큰 인물은 주사위로 죽이지 않고, 그 군도 흩어지지 않는다 (남은 군사를 추슬러 물러난다)
        protected = ll and HIST_DEATH.get(ll.get("key"), 0) > calendar.from_ord(world.date)[0]
        minor = lost < 800 or lost / max(1, l_["troops"] + lost) < 0.15
        if protected and l_["troops"] < 2000:
            l_["troops"] = 2000
            if not minor:  # 작은 싸움 글은 이미 '물러났다'로 끝난다 ('물러났다'가 두 번 나오던 것)
                text += f" {josa(ll['name'], '은/는')} 흩어진 군사를 겨우 추슬러 물러났다."
        if l_["troops"] < 2000:
            if ll and ll.get("alive") and ll.get("historical") and not protected and rng.random() < 0.1:
                from engine.history import kill
                if ll.get("key"):
                    kill(world, ll["key"], f"{place} 싸움에서 {wl.get('name', '적')}의 군에게 죽었다")
                    from engine import death
                    death.record(world, ll, kind="전사", killer=wl.get("id"))
                text += f" 패주하던 {josa(ll['name'], '은/는')} 끝내 목숨을 잃었다."
            M.collapse(world, l_)
            text += f" {fname(world, l_['faction'], L)}의 군사는 무너져 흩어졌다."
        else:
            # 진 쪽은 제 땅 가운데 가장 가까운 치소로 물러난다 (땅이 없으면 그 자리에서 버틴다)
            own = [PROV_SEAT[p] for p, owner in provinces(world).items() if owner == l_["faction"] and p in PROV_SEAT]
            here2 = _loc(l_)
            own = [s for s in own if s != here2 and travel_days(here2, s) is not None]
            if own:
                l_["route"] = [{"date": world.date + 3, "dest": min(own, key=lambda s: travel_days(here2, s))}]
        # 진 쪽이 그 주를 쥐고 있었고 이긴 쪽 군주가 거기 있으면 주를 빼앗는다
        prov = REGIONS[_loc(w_)]["province"]
        # 주가 넘어가려면: 그 주에 진 쪽 군이 하나도 남지 않고, 이긴 쪽 군세가 진 쪽 세력 전체의 3할은 넘어야 한다
        loser_left = [x for x in world.armies if x["alive"] and x["faction"] == l_["faction"] and _loc(x)
                      and REGIONS[_loc(x)]["province"] == prov and x["id"] != l_["id"]]
        loser_total = sum(x["troops"] for x in world.armies if x["alive"] and x["faction"] == l_["faction"])
        decisive = not minor and not loser_left and (not l_["alive"] or l_.get("route")) and w_["troops"] >= loser_total * 0.3
        if decisive and provinces(world).get(prov) == l_["faction"] and wl and wl.get("faction") == w_["faction"] and prov in PROV_SEAT:
            _take(world, prov, w_["faction"])
            if not (wl.get("office") or {}).get("pos") in ("jumok", "jasa"):
                OF.appoint(world, wl["id"], "jumok", prov, appointer="자칭", legal="자칭", quiet=True)
            text += f" {josa(wl['name'], '이/가')} {josa(prov, '을/를')} 차지했다."
        return text, True
    if o["kind"] == "occupy":
        a = M.army(world, o["army"])
        if not a or not a["alive"] or o["province"] in provinces(world):
            return None, False
        _relocate(world, a, o["region"])
        _take(world, o["province"], o["actor"])
        if not (ld.get("office") or {}).get("pos") in ("jumok", "jasa"):  # 첫 주만 목의 이름을 쓴다 (관직은 하나)
            OF.appoint(world, ld["id"], "jumok", o["province"], appointer="자칭", legal="자칭", quiet=True)
        return f"{josa(ld['name'], '이/가')} 주인 없는 {o['province']}에 들어가 {REGIONS[o['region']]['name']}에 자리 잡고, 스스로 {o['province']}목이라 칭했다.", True
    if o["kind"] == "truce":
        if feud(world, o["actor"], o["target"]):
            return None, False
        _peace(world, o["actor"], o["target"])
        fa, fb = fname(world, o["actor"], L), fname(world, o["target"], L)
        return world.rng.choice([
            f"{josa(fa, '과/와')} {josa(fb, '이/가')} 사자를 주고받아 서로 치지 않기로 했다.",
            f"{josa(fa, '이/가')} {fb}에 사자를 보내 화친을 청했고, {josa(fb, '이/가')} 이를 받아들였다.",
            f"{josa(fa, '과/와')} {fb} 사이에 사자가 오가더니, 두 집안이 당분간 칼을 거두기로 했다는 말이 돌았다.",
        ]), False
    if o["kind"] == "recruit":
        a = M.army(world, o["army"])
        if not a or not a["alive"]:
            return None, False
        total = sum(x["troops"] for x in L[o["actor"]]["armies"])
        n = int(min(15000, a["troops"] * 0.2 + 1000, capacity(world, o["actor"]) - total))
        if n < 500:
            return None, False
        a["troops"] += n
        a["recruiting"] = True
        rn = world.flags.setdefault("recruit_news", {})
        if n < 4000 or world.date - rn.get(o["actor"], -9999) < 540:
            return QUIET, False  # 자잘한 모병, 또 한 세력의 모병은 한 해 반에 한 번만 소식이 된다 (같은 모병 소식이 줄줄이 나오던 것)
        rn[o["actor"]] = world.date
        fa, place, num = fname(world, o["actor"], L), REGIONS[_loc(a)]["name"], rough(n)
        return world.rng.choice([
            f"{josa(fa, '이/가')} {place}에서 군사 {josa(num, '을/를')} 새로 모았다.",
            f"{josa(fa, '이/가')} {place} 일대 고을마다 방을 붙여 장정 {josa(num, '을/를')} 모았다.",
            f"{josa(fa, '이/가')} {place}에서 둔전을 넓히고 군사 {josa(num, '을/를')} 더 길렀다.",
        ]), False
    if o["kind"] == "defect":
        c = world.characters.get(o["who"])
        g = L.get(o["target"])
        if not (c and c["alive"] and g and g["leader"]) or c.get("faction") != o["actor"]:
            return None, False
        if c.get("army"):
            M.leave(world, c["id"], "다른 군웅에게 감")
        c["faction"] = o["target"]
        c["defected"] = world.date
        M.set_rank(world, g["army"]["id"], c["id"], "군사마", appointer=g["leader"]["name"])
        c["location"] = _loc(g["army"])
        return f"기울어 가는 {fname(world, o['actor'], L)}에서 {josa(c['name'], '이/가')} 무리를 떠나 {g['leader']['name']}에게 몸을 맡겼다.", True
    return None, False


QUIET = "#quiet"  # 반영은 했으나 소식으로 내지 않는 일


def _battle_text(world, w_, l_, lost, place, L):
    """싸움 소식: 잃은 군사의 몫으로 말의 세기를 정하고(수십 명에 '크게 깨뜨렸다'가 붙던 것), 수는 어림하고, 같은 싸움이 되풀이되면 말을 바꾼다."""
    rng = world.rng
    W, Lo = fname(world, w_["faction"], L), fname(world, l_["faction"], L)
    before = l_["troops"] + lost
    frac = lost / max(1, before)
    num = rough(lost)
    key = "|".join(sorted((w_["faction"], l_["faction"]))) + "@" + place
    seen = world.flags.setdefault("clash_seen", {})
    again = world.date - seen.get(key, -9999) < 400
    seen[key] = world.date
    head = rng.choice([f"{place}에서 두 군이 또 맞붙었다. ", f"{place}의 싸움이 다시 붙었다. "]) if again else ""
    if lost < 800 or frac < 0.15:
        body = rng.choice([
            f"{place}에서 {josa(W, '이/가')} {josa(Lo, '을/를')} 물리쳤다. {josa(Lo, '은/는')} {josa(num, '을/를')} 잃고 물러났다.",
            f"{place}에서 {josa(W, '과/와')} {Lo}의 작은 싸움이 있었다. {josa(Lo, '이/가')} {josa(num, '을/를')} 잃고 밀려났다.",
            f"{place} 들판에서 {Lo}의 선봉이 {W}에게 꺾였다. 잃은 군사는 {num}이라 한다.",
        ])
    elif frac < 0.4:
        body = rng.choice([
            f"{place}에서 {josa(W, '이/가')} {josa(Lo, '을/를')} 깨뜨렸다. {josa(Lo, '은/는')} {josa(num, '을/를')} 잃었다.",
            f"{place}에서 {josa(W, '과/와')} {josa(Lo, '이/가')} 맞붙어 {josa(Lo, '이/가')} 졌다. 죽거나 흩어진 군사가 {num}이었다.",
        ])
    else:
        body = rng.choice([
            f"{place}에서 {josa(W, '이/가')} {josa(Lo, '을/를')} 크게 깨뜨렸다. {josa(Lo, '은/는')} {josa(num, '을/를')} 잃었다.",
            f"{place}에서 {Lo}의 진이 무너졌다. {josa(W, '이/가')} 달아나는 적을 쫓아 {josa(num, '을/를')} 베거나 사로잡았다.",
        ])
    if again:
        body = body.replace(f"{place}에서 ", "", 1).replace(f"{place} 들판에서 ", "", 1)
    return head + body


def _prov_of(world, ch):
    o = (ch or {}).get("office") or {}
    return o.get("where") if o.get("pos") in ("jumok", "jasa") else None


# ------------------------------------------------------------ 고르기 (AI / 규칙)

SYSTEM = """너는 삼국지 역사 시뮬레이션의 '역사 연출가'다. 정사와 연의를 깊이 안다.
엔진이 지금 천하의 판과, 실제로 할 수 있는 행동 후보(id)를 준다. 너는 그 가운데 각 인물의 성격·야심·처지로 보아
가장 그 인물다운 일을 0~2개 고르고, 그 일이 일어났다는 소식 글을 쓴다.
규칙
- 후보에 없는 일은 일어나지 않는다. 죽은 사람을 살리거나, 없는 군대·인물을 지어내지 마라. 싸움의 승패는 엔진이 정하니 승패를 단정하지 말고 '나섰다·쳐들어갔다'까지만 써라.
- 인물은 연의를 아는 사람이 보아도 '그 사람답게': 조조는 과감하고 냉철, 원소는 명문의 체면과 우유부단, 유비는 인의와 백성, 손권은 신중, 여포는 이익을 좇는다 등.
- 소식 글은 그 시대 말투로 2~3문장. 현대어·외래어 금지. 군사 수·잃은 수 같은 숫자는 쓰지 마라 (엔진이 결과 글을 뒤에 붙인다).
- 최근 소식과 같은 말을 되풀이하지 마라. 같은 두 세력이 또 싸우면 그 까닭(원한·땅·곡식)이나 장수의 모습을 새로 그려라.
- 아버지·형제를 죽인 원수 사이는 화친하지 않는다. 화친은 둘 다 셋째 세력에 밀릴 때의 계산된 일로 그려라.
- 소문(rumor)은 저잣거리에서 부풀려진 한 문장.
- 너는 연의를 알지만, 이 판의 역사는 이미 갈라졌을 수 있다. '이미 일어난 큰일'과 '최근 소식'에 있는 것만 사실로 써라.
  아직 일어나지 않은 연의의 일(천자를 허도에 모심, 황제를 칭함, 누구의 죽음 등)을 미리 쓰거나 기정사실로 말하지 마라. 천자가 어디 있는지는 판에 적힌 대로다.
- 아무것도 하지 않는 편이 그럴듯하면 빈 목록을 내도 된다."""


def _schema(ids):
    return {"type": "object", "properties": {"moves": {"type": "array", "items": {
        "type": "object", "properties": {"option": {"type": "string", "enum": ids}, "news": {"type": "string"}, "rumor": {"type": "string"},
                                         "why": {"type": "string"}},
        "required": ["option", "news", "rumor", "why"], "additionalProperties": False}}},
        "required": ["moves"], "additionalProperties": False}


def snapshot(world, opts):
    L = lords(world)
    held = provinces(world)
    lines = [f"때: {calendar.format_date(world.date, False)}"]
    lines.append("천하의 군웅:")
    for fac, f in sorted(L.items(), key=lambda x: -x[1]["troops"]):
        ld = f["leader"]
        prov = [p for p, owner in held.items() if owner == fac]
        p = ld["personality"] if ld else {}
        lines.append(f"- {fname(world, fac, L)}: 군주 {ld['name'] + '(자 ' + ld['courtesy'] + ')' if ld and ld.get('courtesy') else (ld['name'] if ld else '없음')}, "
                     f"군사 {f['troops']}명, 주력은 {REGIONS.get(_loc(f['army']), {}).get('name', '?')}, 다스리는 주: {', '.join(prov) or '없음'}"
                     + (f", 성품: 야망 {p.get('야망')}·대담 {p.get('대담')}·도덕 {p.get('도덕')}, 특성 {','.join(ld['traits'])}" if ld else ""))
    dead = [c["name"] for c in world.characters.values() if c.get("historical") and not c["alive"] and c.get("key") in HIST_DEATH]
    lines.append("이미 죽은 주요 인물: " + (", ".join(dead) or "없음"))
    war = world.flags.get("war", [])
    fe = [f"{fname(world, x[0], L)}-{fname(world, x[1], L)}" for x in world.flags.get("feud", []) if feud(world, x[0], x[1])]
    lines.append("풀 수 없는 원한(화친 없음): " + ("; ".join(fe) or "없음"))
    lines.append("싸우는 사이: " + ("; ".join("-".join(x) for x in war[-12:]) or "없음"))
    emp = _K(world, "liuxie")
    if emp and emp["alive"]:
        lines.append(f"천자(헌제): {REGIONS.get(emp.get('location'), {}).get('name', '알 수 없음')}에 있다")
    from engine import crossroads
    xr = crossroads.context_line(world)
    if xr:  # 갈림길로 바뀐 역사 (적벽에서 불이 번지지 않았는데 '적벽에서 꺾인 조조'라 쓰던 것)
        lines.append(xr)
    big = [n["text"] for n in world.news if n.get("source") != "연출가" and n.get("major", True) and not n["id"].startswith("harvest")][-10:]
    lines.append("이미 일어난 큰일(오래된 것부터): " + " / ".join(t[:70] for t in big))
    recent = [n["text"] for n in world.news[-6:] if not n["id"].startswith("harvest")]
    lines.append("최근 소식: " + " / ".join(t[:80] for t in recent))
    lines.append("\n할 수 있는 일(후보):")
    for o in opts:
        extra = f" (힘의 비 {o['ratio']}, 길 {o['days']}일)" if o["kind"] == "attack" else ""
        lines.append(f"{o['id']}: {o['desc']}{extra}")
    return "\n".join(lines)


def choose_rule(world, opts):
    """키가 없을 때: 성품과 힘의 비로 점수를 매겨 하나(가끔 둘) 고른다."""
    L = lords(world)
    scored = []
    for o in opts:
        ld = (L.get(o["actor"]) or {}).get("leader")
        if not ld:
            continue
        amb = ld["personality"]["야망"] / 100
        # 성품: 신중·우유부단한 군주(유표 등)는 먼저 치기를 꺼리고, 용맹·충동·대담한 군주는 더 쉽게 칼을 뽑는다
        agg = 0.4 + ld["personality"]["대담"] / 250 + amb * 0.4
        tr = ld["traits"]
        agg += 0.15 * any(t in tr for t in ("용맹", "충동", "전투광")) + 0.1 * ("오만" in tr)
        agg -= 0.25 * ("신중" in tr) + 0.3 * ("우유부단" in tr)
        if o["kind"] == "attack":
            s = (o["ratio"] - 1.2) * max(0.05, agg) - o["days"] / 60
        elif o["kind"] == "occupy":
            s = 0.6 + amb * 0.5 - o["days"] / 40
        elif o["kind"] == "truce":
            s = 0.2
        elif o["kind"] == "recruit":
            s = 0.15
        else:
            s = 0.25
        scored.append((s + world.rng.random() * 0.3, o))
    scored.sort(key=lambda x: -x[0])
    picked, actors = [], set()
    for s, o in scored:
        if s <= 0.2 or o["actor"] in actors:
            continue
        picked.append({"option": o["id"], "news": "", "rumor": ""})
        actors.add(o["actor"])
        if len(picked) >= 2:
            break
    return picked


def _ai_choose(world, opts):
    from narrator import claude
    import settings
    if not settings.public_settings()["has_key"]:
        return None
    try:
        data, _ = claude.ask_json(SYSTEM, snapshot(world, opts), _schema([o["id"] for o in opts]))
        world.log_event("director_ai", [], ["AI가 고름: " + "; ".join(f"{m['option']} ({m.get('why', '')})" for m in data.get("moves", []))],
                        visibility="secret", source="연출가")
        return data.get("moves", [])[:2]
    except claude.NarratorError as e:
        world.log_event("director_ai", [], [f"AI 호출 실패, 규칙으로 고름: {e}"], visibility="secret", source="연출가")
        return None


# ------------------------------------------------------------ 하루치

def tick(world, day):
    """history.check가 날마다 부른다. 역사가 갈라졌거나 201년 이후일 때, INTERVAL일마다 움직인다."""
    xr = world.flags.get("xr_changed")
    # 193년 앞은 정해진 역사가 촘촘하다. 갈림길로 역사가 바뀌었을 때만 한 달 뒤부터 움직인다
    if day < calendar.to_ord(193, 1, 1) and (xr is None or day < xr + 30):
        return
    if not (diverged(world) or day >= SCRIPT_END):
        return
    last = world.flags.get("director_last", 0)
    if day - last < INTERVAL or world.battle or world.pending_battle:
        return
    world.flags["director_last"] = day
    seed_territory(world)
    events = [(t, r) for t, r in succession(world)]
    opts = options(world)
    moves = (_ai_choose(world, opts) if opts else []) or (choose_rule(world, opts) if opts else [])
    byid = {o["id"]: o for o in opts}
    used = set()
    for m in moves:
        o = byid.get(m.get("option"))
        if not o or o["actor"] in used:
            continue
        fact, major = apply(world, o)
        if not fact:
            continue
        used.add(o["actor"])
        if fact == QUIET:
            continue
        # AI 글 뒤에 엔진이 정한 결과를 붙인다 (승패·숫자는 엔진의 것)
        text = ((m.get("news") or "").strip() + " " + fact).strip()
        _publish(world, text, m.get("rumor") or "", o.get("region"), major)
    for t, r in events:
        _publish(world, t, "", r, True)


def _publish(world, text, rumor, region, major):
    n = world.flags.get("ai_seq", 0) + 1
    world.flags["ai_seq"] = n
    nid = f"ai_{n}"
    region = region if region in REGIONS else (world.player.get("location") or "hanam")
    e = world.log_event("history", [], [text], cause=f"역사 사건(연출가): {nid}", region=region, source="연출가")
    p = world.player
    if p.get("location") == region and not world.flags.get("player_traveling"):
        world.witnessed.append(e["id"])
        world.heard_news.append({"id": nid, "distorted": False, "date": world.date})
    world.news.append({"id": nid, "date": world.date, "origin": region, "source": "연출가", "text": text,
                       "distorted": rumor or text, "major": major})
