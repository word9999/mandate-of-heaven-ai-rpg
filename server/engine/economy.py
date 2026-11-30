"""5단계-A: 경제 — 물가, 장사, 땅과 농사, 세금, 기근.

엔진이 값과 소출과 세금을 정하고, AI는 그 사실을 글로 옮길 뿐이다.
땅의 기름진 정도, 소작인의 정직함 같은 숨겨진 값은 화면에 숫자로 나오지 않는다.

세계 쪽 상태(world.economy)
- year:   {"185": {주 이름: [농사 형편, 배수]}}   그해 농사 (5월에 정해짐)
- shock:  {고을: {물건: 배수}}                  흉년·전쟁 등으로 생긴 값의 흔들림 (달마다 가라앉음)
- famine: {고을: 끝나는 날}                     기근
- damage: {고을: 배수}                          그해 군대에 짓밟힌 들판

플레이어 쪽 상태
- goods:    지고 다니는 짐 {물건: 수량}  (소·말도 여기)
- granary:  고을별 곳간의 곡식 {고을: 곡}
- land:     고을별 땅 {고을: {...}}
- price_seen: 보거나 들은 물가 {고을: {"date", "how", "prices"}}
- ledger:   집안 장부에 남길 일 (최근 것만)
"""

import math
import zlib

from data.goods import (GOODS, TRADE_GOODS, PROVINCE_FACTOR, REGION_FACTOR, GRAIN_SEASON, HARVESTS, HARVEST_NEWS,
                        LAND_BASE, YIELD_PER_MU, SEED_PER_MU, GRAIN_PER_DAY, OTHER_COST, ADULT_POLL_TAX,
                        CHILD_POLL_TAX, CORVEE_FEE, HIRE_SEASON)
from data.regions import REGIONS, travel_days
from engine import calendar
from engine.world import clamp, josa

VISIT_TYPES = ("tax", "land_sale")
PROVINCES = sorted({r["province"] for r in REGIONS.values()})


# ------------------------------------------------------------ 준비

def ensure(world):
    e = getattr(world, "economy", None)
    if not isinstance(e, dict):
        e = {}
        world.economy = e
    for k in ("year", "shock", "famine", "damage"):
        e.setdefault(k, {})
    e.setdefault("tax", None)
    if world.player_id and world.player_id in world.characters:
        ensure_player(world.player)
        if not world.player.get("econ_init") and world.phase not in ("childhood", "none"):
            _init_player_estate(world)
    return e


# 집안이 원래 가진 땅 (무, 직접 짓는 몫). 호족은 대부분을 여러 소작인에게 맡겨 둔다.
START_ESTATE = {"농민": (18, 18), "호족": (320, 25), "군인": (6, 6), "상인": (0, 0), "명문": (15, 0), "고아": (0, 0)}


def _init_player_estate(world):
    """처음 5단계에 들어설 때(새 게임이든 예전 저장이든) 집안의 땅과 곳간을 마련한다."""
    p = world.player
    p["econ_init"] = True
    rng = world.rng
    home = p.get("home")
    if home not in REGIONS:
        return
    mu, own = START_ESTATE.get(p.get("family_type"), (0, 0))
    if mu:
        add_land(world, home, mu, rng.uniform(0.9, 1.1))
        L = p["land"][home]
        L["fert_known"] = True  # 제 집 땅은 어려서부터 안다
        if mu > own:
            L["lease"] = mu - own
            L["tenant"] = -1  # 여러 소작인 (집사가 관리)
    add_granary(p, home, {"농민": 6, "호족": 80, "군인": 4, "상인": 10, "명문": 5}.get(p.get("family_type"), 0))
    if p.get("family_type") == "호족":
        add_goods(p, "ox", 1)
    if p.get("family_type") == "상인":
        add_goods(p, "cloth", 4)
        add_goods(p, "salt", 1)


def ensure_player(p):
    p.setdefault("goods", {})
    p.setdefault("granary", {})
    p.setdefault("land", {})
    p.setdefault("price_seen", {})
    p.setdefault("ledger", [])
    p.setdefault("hunger", 0)
    p.setdefault("tax_arrears", 0)
    p.setdefault("hired", 0)
    p.setdefault("_frac", 0.0)


def ledger(world, text):
    p = world.player
    p.setdefault("ledger", []).append({"date": calendar.format_date(world.date, False).split(" (")[0], "text": text})
    del p["ledger"][:-30]


def _ymd(world):
    return calendar.from_ord(world.date)


def _fmt(n):
    return f"{int(n):,}"


# ------------------------------------------------------------ 물가

def _noise(world, rid, good):
    y, m, _ = _ymd(world)
    h = zlib.crc32(f"{world.seed}:{rid}:{good}:{y}:{m}".encode()) % 1000
    return 0.92 + 0.16 * h / 1000


def harvest_of(world, province, year=None):
    """그해(또는 지난해 가을부터 이어지는) 농사 형편. 5월 전에는 지난해 것을 쓴다."""
    e = ensure(world)
    y, m, _ = _ymd(world)
    if year is None:
        year = y if m >= 9 else y - 1
    got = e["year"].get(str(year), {}).get(province)
    return got if got else ["평년", 1.0]


def famine_at(world, rid):
    e = ensure(world)
    return e["famine"].get(rid, -1) >= world.date


def price(world, rid, good):
    g = GOODS[good]
    r = REGIONS[rid]
    e = ensure(world)
    f = g["base"] * PROVINCE_FACTOR.get(r["province"], {}).get(good, 1.0) * REGION_FACTOR.get(rid, {}).get(good, 1.0)
    f *= _noise(world, rid, good)
    sec = world.regions[rid]["security"]
    _, m, _ = _ymd(world)
    if good == "grain":
        f *= GRAIN_SEASON[m - 1]
        f *= 1 + max(0, 50 - sec) / 60
        f *= 1.12 - r.get("prosperity", 50) / 500
    elif good in ("silk", "horse"):
        f *= 0.8 + sec / 250
    f *= e["shock"].get(rid, {}).get(good, 1.0)
    return max(1, int(round(f)))


def buy_price(world, rid, good):
    return int(math.ceil(price(world, rid, good) * 1.06))


def sell_price(world, rid, good):
    return max(1, int(price(world, rid, good) * 0.9))


def _shock(world, rid, good, mult, cap=6.0):
    e = ensure(world)
    s = e["shock"].setdefault(rid, {})
    s[good] = clamp(s.get(good, 1.0) * mult, 0.5, cap)


def see_prices(world, rid, how="봄", goods=None):
    p = world.player
    ensure_player(p)
    goods = goods or list(GOODS)
    rec = p["price_seen"].get(rid) or {"date": world.date, "how": how, "prices": {}}
    for g in goods:
        rec["prices"][g] = price(world, rid, g)
    rec["date"] = world.date
    rec["how"] = how
    p["price_seen"][rid] = rec


def hear_price_rumor(world, region):
    """주막에서 가까운 고을의 물가를 얻어듣는다. 들은 값은 조금 부풀거나 줄어 있을 수 있다."""
    rng = world.rng
    nbs = list(REGIONS[region]["neighbors"])
    if not nbs:
        return None
    rid = rng.choice(nbs)
    good = rng.choice(["grain", "grain"] + TRADE_GOODS)
    true = price(world, rid, good)
    heard = int(true * rng.uniform(0.85, 1.18))
    p = world.player
    rec = p["price_seen"].get(rid)
    if not rec or rec.get("how") != "봄" or world.date - rec["date"] > 20:
        rec = rec if rec else {"date": world.date, "how": "들음", "prices": {}}
        rec["prices"][good] = heard
        rec["date"] = world.date
        rec["how"] = "들음"
        p["price_seen"][rid] = rec
    g = GOODS[good]
    name = REGIONS[rid]["name"]
    if good == "grain":
        if heard >= 200:
            return f"{name}에서는 곡식 한 곡에 {heard}전을 불러도 사람들이 줄을 선다더라."
        return f"{name} 장터에서는 곡식 한 곡이 {heard}전쯤 한다더라."
    return f"{name}에서는 {g['name']} 한 {g['unit']}에 {heard}전 한다더라."


# ------------------------------------------------------------ 짐과 곳간

def load_of(p):
    return sum(GOODS[g]["weight"] * q for g, q in p.get("goods", {}).items())


def capacity(p):
    gd = p.get("goods", {})
    return 3 + (22 if gd.get("ox", 0) >= 1 else 0) + 6 * min(gd.get("horse", 0), 3)


def add_goods(p, good, qty):
    gd = p.setdefault("goods", {})
    gd[good] = round(gd.get(good, 0) + qty, 2)
    if gd[good] <= 0.001:
        gd.pop(good, None)


def granary(p, rid):
    return p.setdefault("granary", {}).get(rid, 0)


def add_granary(p, rid, qty):
    gr = p.setdefault("granary", {})
    gr[rid] = round(gr.get(rid, 0) + qty, 2)
    if gr[rid] <= 0.001:
        gr.pop(rid, None)


def lose_goods(world, frac, keep_animals=True):
    """길에서 짐을 잃는다. 잃은 것을 글로 돌려준다."""
    p = world.player
    lost = []
    for g, q in list(p.get("goods", {}).items()):
        if keep_animals and g in ("ox", "horse"):
            continue
        n = round(q * frac, 1) if GOODS[g]["unit"] in ("곡",) else int(round(q * frac))
        if n <= 0:
            continue
        add_goods(p, g, -n)
        lost.append(f"{GOODS[g]['name']} {n}{GOODS[g]['unit']}")
    return lost


# ------------------------------------------------------------ 식구와 살림

def household(world):
    """플레이어와 한 솥밥을 먹는 식구 (어른 수, 아이 수, 명단)."""
    p = world.player
    members = []
    sp = world.characters.get(p.get("spouse")) if p.get("spouse") else None
    if sp and sp["alive"]:
        members.append(sp)
    for cid in p.get("children", []):
        c = world.characters.get(cid)
        if c and c["alive"] and c.get("household", True):
            members.append(c)
    for cid in p.get("concubines", []):  # 첩
        c = world.characters.get(cid)
        if c and c["alive"] and c not in members:
            members.append(c)
    for c in world.characters.values():  # 며느리처럼 우리 집에 들어와 사는 식구
        if c["alive"] and c.get("household") and c.get("family", {}).get("of_player") == "며느리" and c not in members:
            members.append(c)
    adults, kids = 1, 0
    for c in members:
        if world.age_of(c["id"]) >= 15:
            adults += 1
        else:
            kids += 1
    return adults, kids, members


def player_daily(world):
    p = world.player
    if not p["alive"] or world.phase in ("childhood", "dead", "captive", "jail") or p.get("location") is None and not world.flags.get("player_traveling"):
        return
    from engine import military as M
    if M.army_of(world, p["id"]):
        return  # 군에 있는 동안은 군량을 먹는다
    ensure_player(p)
    if p.get("_daily_income"):
        # 일하거나 평소처럼 지내는 동안의 품삯은 그날그날 들어온다
        p["wealth"] += int(p["_daily_income"])
        p["_earned_acc"] = p.get("_earned_acc", 0) + int(p["_daily_income"])
    adults, kids, members = household(world)
    traveling = world.flags.get("player_traveling")
    mouths = 1.0 if traveling else adults + 0.5 * kids
    need = GRAIN_PER_DAY * mouths * (1.3 if traveling else 1.0)
    rid = p.get("location") or p.get("home")
    money = OTHER_COST * mouths + (8 if traveling else 0)
    if p.get("family_type") == "호족" and not traveling:
        money += 60  # 호족 집안은 노비·식객·집사를 먹이고 부리는 데 날마다 돈이 든다
    elif p.get("family_type") == "명문" and not traveling:
        money += 6   # 체면치레(손님 대접, 제사)
    # 곳간 → 지고 다니는 곡식 → 사 먹기
    take = min(need, granary(p, rid)) if not traveling else 0
    if take:
        add_granary(p, rid, -take)
        need -= take
    carry = p.get("goods", {}).get("grain", 0)
    if need > 0 and carry > 0:
        t = min(need, carry)
        add_goods(p, "grain", -t)
        need -= t
    food_money = need * price(world, rid, "grain") if need > 0 and rid in REGIONS else 0
    # 소금·땔감 값(money)은 돈이 없으면 그냥 아끼고 견딘다. 굶주림은 먹을 것이 없을 때만 생긴다.
    if p["wealth"] < food_money + money:
        money = max(0, p["wealth"] - food_money)
    money += food_money
    p["_frac"] = p.get("_frac", 0.0) + money
    whole = int(p["_frac"])
    p["_frac"] -= whole
    head = home_head(world) if not traveling and rid == p.get("home") else None
    if head and head.get("wealth", 0) >= whole:
        head["wealth"] -= whole  # 집 살림은 집안 어른의 돈으로 꾸린다
        whole = 0
    if p["wealth"] < whole and not traveling:
        # 한집에 사는 부모·형제가 있으면 굶게 두지는 않는다
        helper = next((c for c in world.characters.values() if c["alive"] and c.get("location") == rid
                       and c.get("family", {}).get("of_player") in ("아버지", "어머니", "형", "오라버니", "누이", "언니")
                       and c.get("wealth", 0) >= whole * 3), None)
        if helper:
            helper["wealth"] -= whole - p["wealth"]
            p["wealth"] = whole
            if world.rng.random() < 0.02:
                world.adjust(helper["id"], p["id"], affection=-1)
    if p["wealth"] >= whole:
        p["wealth"] -= whole
        if p.get("hunger"):
            p["hunger"] = max(0, p["hunger"] - 2)
            if p["hunger"] == 0:
                from data import appearance as A
                A.change_current(p["appearance"], "expression", "제 얼굴빛을 되찾음", "끼니를 되찾음", world.date_text(False))
    else:
        p["wealth"] = 0
        p["hunger"] = p.get("hunger", 0) + 1
        if p["hunger"] >= 3:
            p["health"] = clamp(p["health"] - 1, 0, 100)
        if p["hunger"] == 5:
            from data import appearance as A
            A.change_current(p["appearance"], "expression", "굶주려 볼이 꺼지고 눈이 퀭한 얼굴", "끼니를 잇지 못함", world.date_text(False))
            world.witnessed.append({"text": "가진 돈이 바닥나 며칠째 끼니를 제대로 잇지 못했다. 허리띠를 졸라매도 배 속이 쓰리다.", "plain": True})
        elif p["hunger"] >= 30 and p["hunger"] % 30 == 0 and (p["hunger"] // 30 in (1, 2, 4) or p["hunger"] // 30 % 6 == 0):
            # 몇 해를 굶으면서도 장면에는 처음 한 번만 나오던 것: 굶주림이 길어지면 달마다 몸에 드러난다
            months = p["hunger"] // 30
            text = ("한 달 넘게 죽 한 그릇으로 하루를 버텼다. 광대뼈가 불거지고 걸을 때마다 눈앞이 아찔하다." if months == 1 else
                    "굶주림이 몇 달째 이어졌다. 나무껍질과 풀뿌리를 삶아 먹으며 버틴다. 손발이 붓고 기운이 하나도 없다." if months <= 3 else
                    "오랜 굶주림에 몸이 뼈만 남았다. 이대로 가다가는 길가에 쓰러진 사람들처럼 될 것이다.")
            world.witnessed.append({"text": text, "plain": True})
        if members and p["hunger"] in (5, 15):
            world.witnessed.append({"text": "식구들이 굶주린 얼굴로 밥상을 내려다본다. 죽 그릇에 쌀알이 셀 만큼만 떠 있다.", "plain": True})


def home_head(world):
    """고향 집에서 살림을 쥔 집안 어른 (아버지, 없으면 어머니). 주인공이 고향 집에 있을 때만."""
    p = world.player
    if p.get("location") != p.get("home"):
        return None
    fam = p.get("family") or {}
    for cid in (fam.get("father"), fam.get("mother")):
        c = world.characters.get(cid) if cid else None
        if c and c["alive"] and c.get("location") == p.get("home"):
            return c
    return None


# ------------------------------------------------------------ NPC 살림과 연결

def ensure_npc_land(world, ch):
    if "land_mu" in ch:
        return
    rng = world.rng
    ft = ch.get("family_type")
    if ch.get("historical") or ch.get("role") in ("아이",) or world.age_of(ch["id"]) < 16:
        ch["land_mu"] = 0
    elif ft == "농민":
        ch["land_mu"] = rng.randrange(8, 50)
    elif ft == "호족":
        ch["land_mu"] = rng.randrange(300, 2500)
    elif ft == "상인":
        ch["land_mu"] = rng.choice([0, 0, 10, 30])
    else:
        ch["land_mu"] = rng.choice([0, 0, 0, 5, 15])


def npc_adjust(world, ch, inc, cost):
    """곡식 값과 그해 농사가 NPC 살림에 미치는 영향."""
    rid = ch.get("location")
    if rid not in REGIONS:
        return inc, cost
    ensure_npc_land(world, ch)
    gi = clamp(price(world, rid, "grain") / 100.0, 0.6, 6.0)
    cost = cost * (0.45 + 0.55 * gi)
    if ch.get("land_mu", 0) > 0 and ch.get("family_type") in ("농민", "호족"):
        _, q = harvest_of(world, REGIONS[rid]["province"])
        dmg = ensure(world)["damage"].get(rid, 1.0)
        inc = inc * (0.35 + 0.65 * q * dmg)
        if ch.get("family_type") == "호족":
            inc *= 0.6 + 0.4 * gi  # 곡식을 내다 파는 쪽
    return inc, cost


# ------------------------------------------------------------ 하루치 (세계)

def daily(world, day):
    e = ensure(world)
    y, m, d = calendar.from_ord(day)
    if d == 1:
        _monthly(world, y, m)
    if (m, d) == (5, 1):
        _roll_year(world, y)
    if (m, d) == (9, 15):
        _harvest_prices(world, y)
    if (m, d) == (9, 30):
        _rents(world, y)
    if (m, d) in ((3, 28), (6, 15), (9, 20)):
        _kin_farm(world, m)
    if (m, d) == (11, 1):
        _unharvested(world, y)
    if (m, d) == (10, 20):
        _tax_start(world, y)
    if e.get("tax"):
        _tax_tick(world, y, m, d)
    if (m, d) == (1, 1):
        world.player["hired"] = 0
    if world.player_id:
        player_daily(world)


def _monthly(world, y, m):
    e = ensure(world)
    rng = world.rng
    from engine import military as M
    from engine.battle import hostile
    from engine.simulation import world_event, _die
    # 값의 흔들림이 가라앉는다 (기근 중인 고을의 곡식은 그대로)
    for rid, s in list(e["shock"].items()):
        for g in list(s):
            if g == "grain" and famine_at(world, rid):
                continue
            s[g] = 1 + (s[g] - 1) * 0.88
            if abs(s[g] - 1) < 0.02:
                del s[g]
        if not s:
            del e["shock"][rid]
    # 전쟁: 적대하는 군대가 함께 있거나 공성 중인 고을
    warzones = set()
    alive = [a for a in world.armies if a["alive"] and a.get("location")]
    for a in alive:
        for b in alive:
            if a["id"] < b["id"] and a["location"] == b["location"] and hostile(a["faction"], b["faction"], world):
                warzones.add(a["location"])
    for sg in world.sieges:
        if not sg.get("over"):
            warzones.add(sg["region"])
    for rid in warzones:
        _shock(world, rid, "grain", 1.18)
        _shock(world, rid, "horse", 1.1)
        _shock(world, rid, "herb", 1.1)
        if 3 <= m <= 9:
            e["damage"][rid] = round(e["damage"].get(rid, 1.0) * 0.8, 3)
    # 기근: 굶어 죽고, 떠난다
    for rid, until in list(e["famine"].items()):
        if until < world.date:
            del e["famine"][rid]
            continue
        for ch in list(world.characters.values()):
            if (ch["id"] == world.player_id or not ch["alive"] or ch.get("location") != rid or ch.get("historical")
                    or ch.get("army")):
                continue
            age = world.age_of(ch["id"])
            weak = age < 6 or age >= 60
            if ch.get("family", {}).get("of_player") and ch.get("location") == world.player.get("location") \
                    and world.player.get("wealth", 0) >= 300:
                continue  # 한집 식구는 주인공 손에 돈이 있는 한 굶어 죽지 않는다 (7천 전을 쥔 아들 곁에서 아버지가 굶어 죽던 것)
            if ch.get("poor_days", 0) > 20 or (weak and ch.get("wealth", 0) < 300):
                if rng.random() < (0.05 if weak else 0.025):
                    kin = ch.get("family", {}).get("of_player")  # 식구는 장례를 따로 치른다 ('거적에 싸여 묻혔다' 뒤에 장례가 오지 않게)
                    _die(world, ch, "기근에 굶주려 죽음",
                         text=f"{{p:{ch['id']}|이/가}} 끝내 굶주림을 이기지 못하고 숨을 거두었다."
                              + ("" if kin else " 거적 한 장에 싸여 묻혔다."))
                elif rng.random() < 0.08 and not ch.get("office") and not ch.get("traveling") and age >= 15 \
                        and not ch.get("family", {}).get("of_player"):  # 갓난아이가 '식구를 이끌고' 떠나던 것
                    dest = min(REGIONS[rid]["neighbors"], key=lambda r: (famine_at(world, r), -world.regions[r]["security"]))
                    dd = travel_days(rid, dest) or 5
                    ch["traveling"] = {"dest": dest, "arrive": world.date + dd, "from": rid}
                    ch["location"] = None
                    if ch.get("importance", 3) <= 2:
                        world_event(world, "travel", [ch["id"]],
                                    f"{{p:{ch['id']}|이/가}} 굶주림을 견디다 못해 식구를 이끌고 {REGIONS[dest]['name']} 쪽으로 떠났다.", rid)
    # 1월에 그해 들판 피해를 되돌린다
    if m == 1:
        e["damage"] = {}
    # 가난한 NPC가 땅을 내놓는다 (토지 겸병)
    _land_market(world)


def _roll_year(world, y):
    e = ensure(world)
    rng = world.rng
    from engine.simulation import world_event
    out = {}
    kinds, weights = [h[0] for h in HARVESTS], [h[2] for h in HARVESTS]
    qmap = {h[0]: h[1] for h in HARVESTS}
    for prov in PROVINCES:
        k = rng.choices(kinds, weights)[0]
        out[prov] = [k, qmap[k]]
    e["year"][str(y)] = out
    for prov, (k, q) in out.items():
        if k == "평년":
            continue
        rids = [rid for rid, r in REGIONS.items() if r["province"] == prov]
        origin = max(rids, key=lambda r: REGIONS[r].get("prosperity", 50))
        text, distorted = HARVEST_NEWS[k]
        pname = prov.split("(")[0]
        nid = f"harvest_{y}_{prov}"
        world.news.append({"id": nid, "date": world.date, "origin": origin, "source": "게임",
                           "text": text.format(p=pname), "distorted": distorted.format(p=pname)})
        p = world.player
        if p.get("location") in rids and not world.flags.get("player_traveling"):
            world.heard_news.append({"id": nid, "distorted": False, "date": world.date})
            world.witnessed.append({"text": text.format(p="이 고을과 그 언저리")})
        world.log_event("harvest", [], [text.format(p=pname)], region=origin, visibility="private")
        if q <= 0.5:
            for rid in rids:
                _shock(world, rid, "grain", 1.25)  # 소문만으로도 값이 뛴다


def _harvest_prices(world, y):
    e = ensure(world)
    yr = e["year"].get(str(y), {})
    for rid, r in REGIONS.items():
        k, q = yr.get(r["province"], ["평년", 1.0])
        q = q * e["damage"].get(rid, 1.0)
        _shock(world, rid, "grain", clamp(1 / max(q, 0.25) ** 0.9, 0.75, 3.5))
        if q < 0.6:
            e["famine"][rid] = calendar.to_ord(y + 1, 6, 30)


# ------------------------------------------------------------ 땅

def land_price(world, rid):
    r = REGIONS[rid]
    base = LAND_BASE + r.get("prosperity", 50) * 14
    base *= 0.75 + world.regions[rid]["security"] / 200
    if famine_at(world, rid):
        base *= 0.6  # 굶주린 이들이 땅을 헐값에 내놓는다
    return int(base)


def fert_text(f):
    return "기름진 땅" if f >= 1.12 else "제법 쓸 만한 땅" if f >= 0.95 else "메마른 땅"


def _plot(world, rid):
    p = world.player
    L = p["land"].get(rid)
    if not L:
        return None
    y = _ymd(world)[0]
    if L.get("year") != y:
        L.update({"year": y, "sown": 0, "weeds": 0, "last_weed": -999, "harvested": 0, "late": False,
                  "rent_paid": False, "yield_self": 0, "yield_rent": 0})
    return L


def add_land(world, rid, mu, fert):
    p = world.player
    ensure_player(p)
    L = p["land"].get(rid)
    if not L:
        p["land"][rid] = {"mu": mu, "lease": 0, "tenant": None, "fert": round(fert, 3), "fert_known": False, "year": None}
        _plot(world, rid)
    else:
        total = L["mu"] + mu
        L["fert"] = round((L["fert"] * L["mu"] + fert * mu) / total, 3)
        L["mu"] = total


def work_capacity(p):
    return 25 + (15 if p.get("goods", {}).get("ox", 0) >= 1 else 0) + 25 * p.get("hired", 0)


def work_rate(p):
    return 1.4 + (1.4 if p.get("goods", {}).get("ox", 0) >= 1 else 0) + 1.4 * p.get("hired", 0)


def farm_candidates(world):
    p = world.player
    ensure(world)
    rid = p.get("location")
    out = []
    y, m, d = _ymd(world)
    L = _plot(world, rid) if rid in p["land"] else None
    if L:
        own = L["mu"] - L["lease"]
        if 2 <= m <= 4 and own > L["sown"]:
            rem = own - L["sown"]
            days = min(30, math.ceil(rem / work_rate(p)))
            out.append({"id": "farm_sow", "label": f"봄갈이를 하고 밭 {rem}무에 씨를 뿌린다",
                        "hint": f"{days}일 남짓. 씨앗이 든다. 때를 놓치면 그해 농사는 없다"})
        if 5 <= m <= 7 and L["sown"] > 0 and L["weeds"] < 3 and world.date - L["last_weed"] >= 15:
            out.append({"id": "farm_weed", "label": "밭에 나가 김을 맨다", "hint": "열흘. 김을 매야 이삭이 실해진다"})
        if 8 <= m <= 10 and L["sown"] > L["harvested"]:
            rem = L["sown"] - L["harvested"]
            days = min(30, math.ceil(rem / (work_rate(p) * 1.3)))
            out.append({"id": "farm_harvest", "label": "낫을 들고 가을걷이를 한다", "hint": f"{days}일 남짓. 거둔 곡식은 곳간으로"})
        if 1 <= m <= 6 and own > work_capacity(p) and p["wealth"] >= HIRE_SEASON:
            out.append({"id": "farm_hire", "label": f"품꾼 한 사람을 올 한 철 들인다 ({_fmt(HIRE_SEASON)}전)",
                        "hint": "혼자 감당 못 하는 밭을 맡긴다"})
        if (m <= 3 or m >= 11) and own > work_capacity(p) and not L.get("tenant"):
            t = _tenant_candidate(world, rid)
            if t:
                n = own - work_capacity(p)
                out.append({"id": f"farm_lease:{t['id']}:{n}",
                            "label": f"밭 {n}무를 {world.display_name(t['id'])}에게 소작으로 내준다",
                            "hint": "소출의 절반을 받는다"})
        if L.get("tenant", 0) and L["tenant"] > 0 and (m <= 1 or m >= 11):
            out.append({"id": "farm_unlease", "label": "소작을 거둬들여 직접 짓기로 한다", "hint": "소작인이 서운해할 수 있다"})
    if rid in REGIONS:
        if p["wealth"] >= 1500:
            out.append({"id": "land_seek", "label": "중개인을 통해 내놓은 땅이 있는지 알아본다", "hint": "반나절. 땅을 살 기회"})
        if L and L["mu"] > 0 and p["wealth"] < 200:
            out.append({"id": "land_sell", "label": "급한 대로 땅 일부를 고을 부호에게 넘긴다", "hint": "제값을 받기는 어렵다"})
        grain_here = granary(p, rid) + p.get("goods", {}).get("grain", 0)
        if famine_at(world, rid) and grain_here >= 20:
            out.append({"id": "relief", "label": "곳간을 열어 굶주린 이웃에게 곡식을 나눠 준다", "hint": "곡식의 절반을 내놓는다"})
    return out


def _tenant_candidate(world, rid):
    best = None
    for c in world.present_npcs(rid):
        if c.get("historical") or c.get("office") or c.get("army") or c.get("family_type") not in ("농민", "고아"):
            continue
        if world.age_of(c["id"]) < 16 or "가족" in world.rel(world.player_id, c["id"])["types"]:
            continue
        if any((L.get("tenant") == c["id"]) for L in world.player["land"].values()):
            continue
        score = world.rel(c["id"], world.player_id)["affection"] + c.get("poor_days", 0)
        if best is None or score > best[0]:
            best = (score, c)
    return best[1] if best else None


def _buy_seed(world, rid, need):
    """씨앗을 곳간에서 꺼내고 모자라면 산다. 실제로 마련한 양을 돌려준다."""
    p = world.player
    got = min(need, granary(p, rid))
    add_granary(p, rid, -got)
    rest = need - got
    if rest > 0:
        pr = buy_price(world, rid, "grain")
        can = min(rest, p["wealth"] / pr)
        p["wealth"] -= int(math.ceil(can * pr))
        got += can
    return got


def farm_action(world, aid):
    from engine.simulation import pass_days
    rng = world.rng
    p = world.player
    rid = p["location"]
    facts = []
    if aid in ("land_seek", "land_sell", "relief"):
        return _land_or_relief(world, aid)
    if aid.startswith("farm_lease:"):
        _, tid, n = aid.split(":")
        t = world.characters[int(tid)]
        L = _plot(world, rid)
        L["lease"] = min(L["mu"], int(n))
        L["tenant"] = t["id"]
        world.adjust(t["id"], p["id"], affection=8, trust=5)
        world.rel(p["id"], t["id"])["types"].append("소작인")
        world.advance_parts(1)
        facts.append(f"{josa(world.display_name(t['id']), '이/가')} 몇 번이고 허리를 굽히며 밭 {L['lease']}무를 맡았다. 가을에 소출의 절반을 바치기로 했다.")
        ledger(world, f"{REGIONS[rid]['name']}의 밭 {L['lease']}무를 {t['name']}에게 소작으로 줌")
        return {"scene_type": "routine", "facts": facts, "focus_npc": t["id"]}
    L = _plot(world, rid)
    if aid == "farm_unlease":
        t = world.characters.get(L.get("tenant"))
        if t:
            world.adjust(t["id"], p["id"], affection=-15, resentment=10)
            facts.append(f"소작을 거둬들이겠다고 하자 {josa(world.display_name(t['id']), '은/는')} 땅바닥만 내려다보았다. 이 집 식구들은 이제 무엇을 먹고 사나.")
        L["lease"], L["tenant"] = 0, None
        world.advance_parts(1)
        return {"scene_type": "routine", "facts": facts, "focus_npc": t["id"] if t else None}
    if aid == "farm_hire":
        p["wealth"] -= HIRE_SEASON
        p["hired"] = p.get("hired", 0) + 1
        world.advance_parts(1)
        facts.append("품을 팔러 나온 장정 하나를 골라 가을걷이 때까지 일하기로 하고 삯을 치렀다.")
        return {"scene_type": "routine", "facts": facts}
    own = L["mu"] - L["lease"]
    if aid == "farm_sow":
        rem = own - L["sown"]
        rate = work_rate(p)
        days = min(30, math.ceil(rem / rate))
        seed = _buy_seed(world, rid, min(rem, days * rate) * SEED_PER_MU)
        can = int(seed / SEED_PER_MU + 0.01)
        passed = pass_days(world, days)
        done = min(rem, int(passed * rate), can)
        L["sown"] += done
        _, m, d = _ymd(world)
        if m == 4 and d > 10:
            L["late"] = True
        p["exp"]["노동"] = p["exp"].get("노동", 0) + passed
        p["health"] = clamp(p["health"] - passed // 6, 30, 100)
        facts.append(f"{calendar.days_words(passed)} 동안 쟁기를 끌고 흙을 뒤집어, 밭 {done}무에 씨를 뿌렸다.")
        if p.get("goods", {}).get("ox"):
            facts.append("소가 앞에서 묵묵히 쟁기를 끌어 주었다.")
        if can < rem and done == can:
            facts.append("씨앗 살 돈이 모자라 나머지 밭은 묵히게 되었다.")
        if L.get("late"):
            facts.append("씨 뿌릴 때가 조금 늦었다. 늙은 농부들이 혀를 찼다.")
        return {"scene_type": "time_skip", "facts": facts}
    if aid == "farm_weed":
        passed = pass_days(world, 10)
        L["weeds"] += 1
        L["last_weed"] = world.date
        p["health"] = clamp(p["health"] - 2, 30, 100)
        facts.append(f"{calendar.days_words(passed)} 동안 땡볕 아래 허리를 굽혀 김을 맸다. 잡초를 뽑아낸 이랑마다 싹이 고르게 섰다.")
        k, q = harvest_of(world, REGIONS[rid]["province"], _ymd(world)[0])
        if q < 0.6:
            facts.append({"가뭄": "그러나 하늘이 비를 내리지 않는다. 잎 끝이 누렇게 말라 간다.",
                          "메뚜기 떼": "그러나 밭둑마다 메뚜기가 들끓는다. 쫓아도 쫓아도 끝이 없다.",
                          "큰물": "그러나 장맛비에 낮은 밭은 물에 잠겼다."}.get(k, "올해 작황은 어쩐지 시원찮다."))
        elif q > 1.1:
            facts.append("비와 볕이 알맞아 이삭이 묵직하게 여물어 간다.")
        return {"scene_type": "time_skip", "facts": facts}
    if aid == "farm_harvest":
        rem = L["sown"] - L["harvested"]
        rate = work_rate(p) * 1.3
        days = min(30, math.ceil(rem / rate))
        passed = pass_days(world, days)
        done = min(rem, int(math.ceil(passed * rate)))
        grain = round(done * plot_yield(world, rid, L), 1)
        L["harvested"] += done
        L["yield_self"] = round(L.get("yield_self", 0) + grain, 1)
        add_granary(p, rid, grain)
        L["fert_known"] = True
        p["exp"]["노동"] = p["exp"].get("노동", 0) + passed
        facts.append(f"{calendar.days_words(passed)} 동안 낫질을 하고 이삭을 털어, 곡식 {grain}곡을 거두어 곳간에 들였다.")
        per = grain / max(done, 1)
        if per >= 3.2:
            facts.append("이삭마다 낟알이 꽉 찼다. 마당에 쌓인 볏단을 보며 절로 웃음이 났다.")
        elif per < 1.6:
            facts.append("한 해 땀 흘린 값이라기엔 초라한 소출이다. 쭉정이가 반이다.")
        if L["harvested"] >= L["sown"]:
            ledger(world, f"{REGIONS[rid]['name']}에서 곡식 {L['yield_self']}곡을 거둠")
        return {"scene_type": "time_skip", "facts": facts}
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


def plot_yield(world, rid, L, tenant=False):
    """한 무에서 거두는 곡식(곡)."""
    _, q = harvest_of(world, REGIONS[rid]["province"], L["year"])
    dmg = ensure(world)["damage"].get(rid, 1.0)
    if tenant:
        care = 0.85
        cap = 1.0
    else:
        care = [0.6, 0.8, 0.93, 1.0][min(L.get("weeds", 0), 3)]
        own = max(1, L["mu"] - L["lease"])
        cap = min(1.0, work_capacity(world.player) / own) ** 0.7
    late = 0.85 if L.get("late") and not tenant else 1.0
    return YIELD_PER_MU * L["fert"] * q * dmg * care * cap * late


def _rents(world, y):
    p = world.player
    rng = world.rng
    for rid, L in p.get("land", {}).items():
        _plot(world, rid)
        if not L.get("lease") or not L.get("tenant") or L.get("rent_paid"):
            continue
        L["rent_paid"] = True
        if L["tenant"] == -1:
            due = L["lease"] * plot_yield(world, rid, L, tenant=True) * 0.5
            paid = round(due * rng.uniform(0.85, 0.97) * (0.6 if famine_at(world, rid) else 1.0), 1)
            add_granary(p, rid, paid)
            L["yield_rent"] = paid
            ledger(world, f"{REGIONS[rid]['name']}의 집사가 여러 소작인에게서 소작료 {paid}곡을 걷어 곳간에 들임")
            continue
        t = world.characters.get(L["tenant"])
        if not t or not t["alive"] or t.get("location") != rid:
            ledger(world, f"{REGIONS[rid]['name']}의 소작인이 사라져 소작료를 받지 못함")
            L["tenant"], L["lease"] = None, 0
            continue
        due = round(L["lease"] * plot_yield(world, rid, L, tenant=True) * 0.5, 1)
        paid = due
        if t["personality"]["도덕"] < 40 and rng.random() < 0.55:
            paid = round(due * rng.uniform(0.65, 0.85), 1)
            world.log_event("rent_cheat", [t["id"], p["id"]], [f"{{p:{t['id']}|이/가}} 소작료를 속여 {round(due - paid, 1)}곡을 빼돌렸다"],
                            visibility="secret", region=rid)
        if famine_at(world, rid) and t.get("poor_days", 0) > 10 and rng.random() < 0.5:
            paid = round(paid * 0.5, 1)
            world.log_event("rent_short", [t["id"]], [f"{{p:{t['id']}|은/는}} 굶주린 식구 때문에 소작료를 반밖에 못 냈다"],
                            visibility="private", region=rid)
        add_granary(p, rid, paid)
        L["yield_rent"] = paid
        ledger(world, f"{REGIONS[rid]['name']}의 소작인 {t['name']}에게서 소작료 {paid}곡을 받음")
        if p.get("location") == rid and not world.flags.get("player_traveling"):
            world.witnessed.append({"text": f"소작인 {josa(world.display_name(t['id']), '이/가')} 소작료로 곡식 {paid}곡을 지고 와 곳간에 부렸다."})


def _farm_helpers(world, rid):
    p = world.player
    return [c for c in world.characters.values() if c["alive"] and c.get("location") == rid and c["id"] != p["id"]
            and (c.get("family", {}).get("of_player") or c["id"] == p.get("spouse")) and world.age_of(c["id"]) >= 13
            and not c.get("illness") and not c.get("army")]


def _kin_farm(world, m):
    """플레이어가 손을 놓고 있어도 집에 남은 식구들이 할 수 있는 만큼은 농사를 짓는다 (플레이어가 직접 하는 것보다는 못하다)."""
    p = world.player
    for rid, L in p.get("land", {}).items():
        _plot(world, rid)
        helpers = _farm_helpers(world, rid)
        if not helpers:
            continue
        own = L["mu"] - L["lease"]
        if m == 3 and own > L["sown"]:
            rem = own - L["sown"]
            done = min(rem, 22 * len(helpers))
            seed = min(done * SEED_PER_MU, granary(p, rid))
            add_granary(p, rid, -seed)
            L["sown"] += done
            ledger(world, f"{REGIONS[rid]['name']}의 밭 {done}무는 집에 있는 식구들이 대신 갈고 씨를 뿌렸다")
        elif m == 6 and L["sown"] > 0 and L["weeds"] == 0:
            L["weeds"] = 1
        elif m == 9 and L["sown"] > L["harvested"]:
            rem = L["sown"] - L["harvested"]
            done = min(rem, 30 * len(helpers))
            grain = round(done * plot_yield(world, rid, L) * 0.9, 1)
            L["harvested"] += done
            L["yield_self"] = round(L.get("yield_self", 0) + grain, 1)
            add_granary(p, rid, grain)
            ledger(world, f"{REGIONS[rid]['name']}의 밭에서 식구들이 곡식 {grain}곡을 거두어 곳간에 들였다")


def _unharvested(world, y):
    p = world.player
    for rid, L in p.get("land", {}).items():
        _plot(world, rid)
        rem = L["sown"] - L["harvested"]
        if rem <= 0:
            continue
        kin = [c for c in world.characters.values() if c["alive"] and c.get("location") == rid
               and (c.get("family", {}).get("of_player") or c["id"] == p.get("spouse"))]
        rate = 0.6 if kin else 0.15
        grain = round(rem * plot_yield(world, rid, L) * rate, 1)
        L["harvested"] = L["sown"]
        add_granary(p, rid, grain)
        L["yield_self"] = round(L.get("yield_self", 0) + grain, 1)
        if kin:
            ledger(world, f"{REGIONS[rid]['name']}의 밭은 식구들이 대신 거두었다 ({grain}곡, 상당수는 이미 썩거나 떨어짐)")
        else:
            ledger(world, f"{REGIONS[rid]['name']}의 밭은 거둘 사람이 없어 이삭이 대부분 썩었다 ({grain}곡만 건짐)")


def _land_market(world):
    """가난에 쫓긴 NPC가 땅을 넘긴다. 플레이어가 그 고을에 있으면 찾아와 사 달라고 할 수도 있다."""
    rng = world.rng
    from engine.simulation import world_event
    p = world.player
    for ch in list(world.characters.values()):
        if not ch["alive"] or ch["id"] == p["id"] or ch.get("historical") or ch.get("office") or ch.get("location") not in REGIONS \
                or ch.get("family", {}).get("of_player"):  # 한집 누이가 '해진 옷소매를 비비며 찾아와' 밭을 사 달라던 것
            continue
        ensure_npc_land(world, ch)
        if ch.get("land_mu", 0) < 5 or ch.get("poor_days", 0) < 25 or rng.random() > 0.25:
            continue
        rid = ch["location"]
        mu = max(3, min(ch["land_mu"], rng.randrange(3, 20)))
        per = int(land_price(world, rid) * rng.uniform(0.55, 0.8))
        if (p.get("location") == rid and world.phase == "world" and not world.visit and p["wealth"] >= per * mu * 0.5
                and not world.flags.get("player_traveling") and world.rel(ch["id"], p["id"])["met"] and rng.random() < 0.5):
            world.visit = {"type": "land_sale", "npc": ch["id"], "mu": mu, "per": per, "region": rid,
                           "fert": round(rng.uniform(0.75, 1.2), 3), "asked": False, "day": world.date}
            ch["last_visit"] = world.date
            continue
        buyer = next((c for c in world.characters.values() if c["alive"] and c.get("location") == rid
                      and c.get("family_type") == "호족" and c["id"] not in (ch["id"], p["id"]) and c.get("wealth", 0) > per * mu
                      and not c.get("historical")), None)  # 재산을 풀어 가난한 이를 돕던 노숙이 빚진 이웃의 밭을 헐값에 사들이던 것
        if buyer:
            ensure_npc_land(world, buyer)
            buyer["wealth"] -= per * mu
            buyer["land_mu"] = buyer.get("land_mu", 0) + mu
            ch["wealth"] += per * mu
            ch["land_mu"] -= mu
            ch["poor_days"] = 0
            world.adjust(ch["id"], buyer["id"], resentment=4)
            world_event(world, "land_sold", [ch["id"], buyer["id"]],
                        f"{{p:{ch['id']}|이/가}} 빚에 몰려 대대로 부치던 밭 {mu}무를 {{p:{buyer['id']}}}에게 헐값에 넘겼다.", rid)


def _land_or_relief(world, aid):
    rng = world.rng
    p = world.player
    rid = p["location"]
    facts = []
    if aid == "land_seek":
        world.advance_parts(1)
        poor = [c for c in world.present_npcs(rid) if not c.get("historical") and c.get("poor_days", 0) > 10
                and not c.get("family", {}).get("of_player")]
        for c in poor:
            ensure_npc_land(world, c)
        poor = [c for c in poor if c.get("land_mu", 0) >= 3]
        if poor:
            ch = max(poor, key=lambda c: c["poor_days"])
            mu = max(3, min(ch["land_mu"], rng.randrange(3, 20)))
            per = int(land_price(world, rid) * rng.uniform(0.6, 0.85))
        else:
            sellers = [c for c in world.present_npcs(rid) if not c.get("historical") and c.get("family_type") in ("호족", "농민", "상인")
                       and world.age_of(c["id"]) >= 20 and not c.get("family", {}).get("of_player")]
            if not sellers or rng.random() < 0.3:
                facts.append("주막 주인과 아전 몇에게 물어보았지만, 요즘 이 고을에 내놓은 땅은 없다고 했다.")
                return {"scene_type": "routine", "facts": facts}
            ch = rng.choice(sellers)
            ensure_npc_land(world, ch)
            ch["land_mu"] = max(ch.get("land_mu", 0), 10)
            mu = rng.randrange(5, 25) if ch["family_type"] != "호족" else rng.randrange(10, 60)
            mu = min(mu, ch["land_mu"])
            per = int(land_price(world, rid) * rng.uniform(0.95, 1.25))
        world.visit = {"type": "land_sale", "npc": ch["id"], "mu": mu, "per": per, "region": rid,
                       "fert": round(rng.uniform(0.75, 1.25), 3), "asked": False, "day": world.date,
                       "distress": bool(poor)}
        world.rel(p["id"], ch["id"])["met"] = True
        world.rel(ch["id"], p["id"])["met"] = True
        facts.append("중개를 서는 이가 땅을 내놓은 사람을 데려왔다.")
        world.phase = "visit"
        world.visit["intro_done"] = True  # 첫머리가 두 번 붙지 않게
        return {"scene_type": "visit", "facts": facts + intro(world), "focus_npc": ch["id"]}
    if aid == "land_sell":
        L = _plot(world, rid)
        mu = max(1, L["mu"] // 4)
        per = int(land_price(world, rid) * 0.7)
        L["mu"] -= mu
        L["lease"] = min(L["lease"], L["mu"])
        if L["mu"] <= 0:
            del p["land"][rid]
        p["wealth"] += per * mu
        world.advance_parts(1)
        facts.append(f"고을 부호의 집사가 밭 {mu}무를 {_fmt(per * mu)}전에 사 갔다. 제값의 칠 할도 못 받았다.")
        ledger(world, f"{REGIONS[rid]['name']}의 밭 {mu}무를 {_fmt(per * mu)}전에 팖")
        world.add_chronicle(f"살림이 쪼들려 밭 {mu}무를 팔았다.")
        return {"scene_type": "routine", "facts": facts}
    if aid == "relief":
        g_here = granary(p, rid)
        give = round(g_here / 2, 1) if g_here >= 20 else round(p["goods"].get("grain", 0) / 2, 1)
        if g_here >= 20:
            add_granary(p, rid, -give)
        else:
            add_goods(p, "grain", -give)
        fed = 0
        for c in world.present_npcs(rid):
            world.adjust(c["id"], p["id"], affection=6, trust=3, respect=4)
            if c.get("poor_days", 0) > 0:
                c["poor_days"] = 0
                fed += 1
        world.flags.setdefault("fame", {}).setdefault(rid, 0)
        world.flags["fame"][rid] += 8
        world.advance_parts(2)
        facts.append(f"곳간 문을 열고 곡식 {give}곡을 풀었다. 소문을 듣고 몰려든 굶주린 이들이 바가지를 내밀었다.")
        facts.append("죽 한 그릇을 받아 든 노파가 땅에 이마를 대고 절했다. 아이를 업은 아낙이 소리 없이 울었다.")
        world.add_chronicle(f"기근이 들자 곳간을 열어 곡식 {give}곡을 굶주린 이웃에게 나누었다.")
        world.log_event("relief", [p["id"]], [f"플레이어가 기근에 곡식 {give}곡을 풀었다"], region=rid)
        return {"scene_type": "routine", "facts": facts}
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


# ------------------------------------------------------------ 장터

def market_enter(world):
    p = world.player
    rid = p["location"]
    world.talking_to = None
    world.phase = "market"
    see_prices(world, rid, "봄")
    world.advance_parts(1)
    facts = [f"{REGIONS[rid]['seat']}의 장터로 나갔다."]
    facts += _market_look(world, rid)
    return {"scene_type": "market", "facts": facts}


def _market_look(world, rid):
    gp = price(world, rid, "grain")
    out = [f"곡식 한 곡에 {gp}전을 부른다."]
    if famine_at(world, rid):
        out.append("곡식 전 앞에는 바가지를 든 사람들이 길게 늘어섰고, 값을 들은 이들의 얼굴이 하얗게 질렸다. 길가에는 쓰러진 사람도 있다.")
    elif gp >= 160:
        out.append("곡식 값이 너무 올라 장꾼들 사이에 한숨이 오간다.")
    elif gp <= 80:
        out.append("햇곡식이 넘쳐 곡식 장수들이 값을 깎아 주겠다며 소매를 끈다.")
    cheap = min(TRADE_GOODS, key=lambda g: price(world, rid, g) / GOODS[g]["base"])
    if price(world, rid, cheap) / GOODS[cheap]["base"] < 0.8:
        out.append(f"이 고을은 {josa(GOODS[cheap]['name'], '이/가')} 흔해 값이 싸다.")
    return out


def market_candidates(world):
    p = world.player
    rid = p["location"]
    out = []
    gd = p.get("goods", {})
    left = capacity(p) - load_of(p)
    # 지고 온 물건 팔기 (값이 가장 좋은 것부터)
    carried = [g for g in gd if g not in ("ox",) and gd[g] > 0]
    carried.sort(key=lambda g: -sell_price(world, rid, g) / GOODS[g]["base"])
    for g in carried[:2]:
        q = gd[g]
        out.append({"id": f"m_sell:{g}", "label": f"지고 온 {GOODS[g]['name']} {q}{josa(GOODS[g]['unit'], '을/를')} 판다 (모두 {_fmt(sell_price(world, rid, g) * q)}전)",
                    "hint": "짐을 판다"})
    gr = granary(p, rid)
    gp = price(world, rid, "grain")
    if gr >= 2:
        n = round(gr / 2, 1)
        out.append({"id": "m_sellgrain", "label": f"곳간의 곡식 {n}곡을 내다 판다 (곡당 {sell_price(world, rid, 'grain')}전)",
                    "hint": "곡식 값이 비쌀 때 팔면 남는다"})
    adults, kids, _ = household(world)
    month_need = round(GRAIN_PER_DAY * (adults + kids * 0.5) * 30, 1)
    n_buy = max(month_need, 5)
    cost = int(math.ceil(n_buy * buy_price(world, rid, "grain")))
    if p["wealth"] >= cost:
        out.append({"id": "m_buygrain", "label": f"곡식 {n_buy}곡을 사서 곳간에 들인다 ({_fmt(cost)}전)", "hint": "한 달 남짓 먹을 양"})
    # 이 고을에서 싼 물건 사기
    cheap = sorted(TRADE_GOODS, key=lambda g: price(world, rid, g) / GOODS[g]["base"])
    for g in cheap[:2]:
        bp = buy_price(world, rid, g)
        qty = int(min(left / GOODS[g]["weight"], p["wealth"] * 0.6 / bp))
        if qty >= 1:
            out.append({"id": f"m_buy:{g}:{qty}", "label": f"{GOODS[g]['name']} {qty}{josa(GOODS[g]['unit'], '을/를')} 사서 짐에 싣는다 ({_fmt(bp * qty)}전)",
                        "hint": "다른 고을에 비싸게 팔 수 있다"})
    if gr >= 5 and left >= 5:
        n = int(min(gr, left))
        out.append({"id": f"m_load:{n}", "label": f"곳간 곡식 {n}곡을 짐으로 꾸린다", "hint": "다른 고을에 팔러 갈 수 있다"})
    if not gd.get("ox") and p["wealth"] >= buy_price(world, rid, "ox") * 1.1:
        out.append({"id": "m_buy:ox:1", "label": f"수레를 끌 소 한 마리를 산다 ({_fmt(buy_price(world, rid, 'ox'))}전)",
                    "hint": "밭갈이가 빨라지고 짐을 많이 실을 수 있다"})
    elif not gd.get("horse") and p["wealth"] >= buy_price(world, rid, "horse") * 1.2:
        out.append({"id": "m_buy:horse:1", "label": f"말 한 필을 산다 ({_fmt(buy_price(world, rid, 'horse'))}전)", "hint": "짐을 조금 더 싣고 다닐 수 있다"})
    from engine import arms
    cur = p.get("arms") or {}
    for key, (name, kind, grade, price_) in arms.SHOP.items():
        if p["wealth"] >= price_ and (not cur or grade > cur.get("grade", -1) or (kind != cur.get("kind") and grade >= cur.get("grade", 0))):
            out.append({"id": f"m_arms:{key}", "label": f"대장간에서 {josa(name, '을/를')} 산다 ({_fmt(price_)}전)", "hint": "손에 들 무기"})
            break  # 한 번에 하나만 띄운다
    if world.flags.get("market_surveyed") != (world.date, rid):
        out.append({"id": "m_survey", "label": "물건값을 두루 물으며 장터를 한 바퀴 돈다", "hint": "값을 알아 둔다. 다른 고을 소식도 듣는다"})
    out.append({"id": "m_leave", "label": "장터를 떠난다", "hint": "장보기를 마친다"})
    return out


def market_resolve(world, aid):
    rng = world.rng
    p = world.player
    rid = p["location"]
    facts = []
    if aid == "m_leave":
        world.phase = "world"
        return {"scene_type": "routine", "facts": ["장터를 빠져나왔다."]}
    if aid == "m_survey":
        world.flags["market_surveyed"] = (world.date, rid)
        world.advance_parts(1)
        see_prices(world, rid, "봄")
        lines = []
        for g in TRADE_GOODS:
            lines.append(f"{GOODS[g]['name']} {price(world, rid, g)}전")
        facts.append("가게마다 들러 값을 물었다: " + ", ".join(lines) + ".")
        heard = hear_price_rumor(world, rid)
        if heard:
            facts.append(f"짐을 부리던 장사꾼이 한 말: {heard}")
        return {"scene_type": "market", "facts": facts}
    if aid.startswith("m_sell:"):
        g = aid.split(":")[1]
        q = p["goods"].get(g, 0)
        sp = sell_price(world, rid, g)
        total = int(sp * q)
        add_goods(p, g, -q)
        p["wealth"] += total
        facts.append(f"{GOODS[g]['name']} {q}{josa(GOODS[g]['unit'], '을/를')} 넘기고 {_fmt(total)}전을 받았다.")
        if g != "grain":
            _shock(world, rid, g, max(0.85, 1 - q * GOODS[g]["weight"] / 200))
        facts += _profit_line(world, g, sp)
        if g == "grain":
            facts += _grain_sale_shame(world, rid, q)
        return {"scene_type": "market", "facts": facts}
    if aid == "m_sellgrain":
        q = round(granary(p, rid) / 2, 1)
        sp = sell_price(world, rid, "grain")
        add_granary(p, rid, -q)
        total = int(sp * q)
        head = home_head(world) if rid == p.get("home") else None
        if head:  # 고향 집 곳간은 집안 살림이다
            head["wealth"] = head.get("wealth", 0) + total
            facts.append(f"{head['family']['of_player']}의 말을 받아 곳간의 곡식 {q}곡을 수레에 실어 내다 팔고 {_fmt(total)}전을 받았다. "
                         "판 돈은 고스란히 집안 살림으로 들어갔다.")
        else:
            p["wealth"] += total
            facts.append(f"곳간의 곡식 {q}곡을 수레에 실어 내다 팔고 {_fmt(total)}전을 받았다.")
        facts += _grain_sale_shame(world, rid, q)
        return {"scene_type": "market", "facts": facts}
    if aid == "m_buygrain":
        adults, kids, _ = household(world)
        n = max(round(GRAIN_PER_DAY * (adults + kids * 0.5) * 30, 1), 5)
        cost = int(math.ceil(n * buy_price(world, rid, "grain")))
        p["wealth"] -= cost
        add_granary(p, rid, n)
        facts.append(f"곡식 {n}곡을 {_fmt(cost)}전에 사서 곳간에 들였다.")
        return {"scene_type": "market", "facts": facts}
    if aid.startswith("m_load:"):
        n = int(aid.split(":")[1])
        n = min(n, int(granary(p, rid)))
        add_granary(p, rid, -n)
        add_goods(p, "grain", n)
        facts.append(f"곳간의 곡식 {n}곡을 자루에 담아 짐으로 꾸렸다." + (" 소달구지에 차곡차곡 실었다." if p["goods"].get("ox") else ""))
        return {"scene_type": "market", "facts": facts}
    if aid.startswith("m_arms:"):
        from engine import arms
        name, kind, grade, price_ = arms.SHOP[aid.split(":")[1]]
        if p["wealth"] < price_:
            return {"scene_type": "market", "facts": ["가진 돈이 모자랐다."]}
        p["wealth"] -= price_
        line_ = arms.give(world, name, kind, grade, why="대장간에서 삼") or ""
        return {"scene_type": "market", "facts": [f"대장간에 들러 {josa(name, '을/를')} 골랐다. 대장장이가 날을 손톱에 대어 보이며 {_fmt(price_)}전을 받았다. " + line_]}
    if aid.startswith("m_buy:"):
        _, g, qty = aid.split(":")
        qty = int(qty)
        bp = buy_price(world, rid, g)
        qty = min(qty, p["wealth"] // bp)
        if qty <= 0:
            return {"scene_type": "market", "facts": ["가진 돈으로는 살 수 없었다."]}
        p["wealth"] -= bp * qty
        add_goods(p, g, qty)
        if g == "ox":
            facts.append("뿔이 단단하고 눈이 순한 황소 한 마리를 샀다. 낡은 달구지 하나도 덤으로 얻었다.")
        elif g == "horse":
            facts.append("갈기가 거친 말 한 필을 샀다. 말 장수는 대완의 피가 섞였다고 떠들었지만 믿을 말은 못 된다.")
        else:
            facts.append(f"{GOODS[g]['name']} {qty}{josa(GOODS[g]['unit'], '을/를')} {_fmt(bp * qty)}전에 사서 짐에 실었다.")
            p.setdefault("bought_at", {})[g] = bp
            _shock(world, rid, g, min(1.15, 1 + qty * GOODS[g]["weight"] / 250))
        return {"scene_type": "market", "facts": facts}
    return {"scene_type": "market", "facts": ["흥정만 하다 말았다."]}


def _profit_line(world, g, sp):
    p = world.player
    bought = p.get("bought_at", {}).pop(g, None)
    if not bought:
        return []
    if sp >= bought * 1.4:
        return ["산 값의 곱절 가까이 남겼다. 먼 길을 짐을 지고 온 보람이 있다."]
    if sp >= bought * 1.05:
        return ["길에서 쓴 노잣돈을 빼면 그리 많이 남지는 않았다."]
    return ["산 값보다도 싸게 넘겼다. 밑지는 장사였다."]


def _grain_sale_shame(world, rid, q):
    """굶주린 이웃 앞에서 곡식을 비싸게 파는 일."""
    if not famine_at(world, rid) or q < 5:
        return []
    p = world.player
    for c in world.present_npcs(rid):
        if c.get("poor_days", 0) > 5:
            world.adjust(c["id"], p["id"], affection=-6, resentment=4)
    world.flags.setdefault("infamy", {}).setdefault(rid, 0)
    world.flags["infamy"][rid] += 2
    return ["돌아서는 등 뒤로 수군거리는 소리가 들렸다. 사람이 굶어 죽는데 곡식으로 돈을 번다고."]


# ------------------------------------------------------------ 세금 (가을 10월)

def _tax_amount(world, y):
    p = world.player
    adults, kids, _ = household(world)
    grain_tax = 0.0
    for rid, L in p.get("land", {}).items():
        if L.get("year") == y:
            grain_tax += (L.get("yield_self", 0) + L.get("yield_rent", 0)) / 30.0
    money = ADULT_POLL_TAX * adults + CHILD_POLL_TAX * kids
    corvee = CORVEE_FEE if p["gender"] == "male" and not p.get("office") else 0
    return round(grain_tax, 1), money, corvee


def _tax_start(world, y):
    p = world.player
    if not p["alive"] or p.get("office") or world.age_of(p["id"]) < 15:
        return
    from engine import military as M
    if M.army_of(world, p["id"]):
        return  # 군적에 있는 동안은 따로 걷지 않는다
    home = p.get("home")
    if home not in REGIONS:
        return
    grain_tax, money, corvee = _tax_amount(world, y)
    gov = _governor(world, home)
    extra = 0.0
    if gov and ("탐욕" in gov.get("traits", []) or gov["personality"]["도덕"] < 35):
        extra = 0.5
    elif world.rng.random() < 0.4:
        extra = round(world.rng.uniform(0.1, 0.3), 2)  # 아전들이 붙이는 웃돈
    arrears = p.get("tax_arrears", 0)
    ensure(world)["tax"] = {"year": y, "region": home, "grain": grain_tax, "money": int(money * (1 + extra)) + arrears,
                            "corvee": corvee, "extra": extra, "arrears": arrears, "asked": False}


def _governor(world, rid):
    for c in world.characters.values():
        if c["alive"] and (c.get("office") or {}).get("where") == rid and (c.get("office") or {}).get("pos") in ("taesu", "guksang", "hanamyun", "sambo"):
            return c
    return None


def _clerk(world, rid):
    from engine.creation import make_npc
    for c in world.characters.values():
        if c["alive"] and c.get("location") == rid and c.get("role") == "현리":
            return c
    c = make_npc(world, gender="male", age=world.rng.randrange(28, 55), family_type="명문", role="현리", location=rid, importance=2)
    return c


def _tax_tick(world, y, m, d):
    e = ensure(world)
    t = e["tax"]
    p = world.player
    if t["year"] != y and m >= 2:
        _tax_auto(world)
        return
    here = p.get("location") == t["region"] and not world.flags.get("player_traveling")
    if here and world.phase == "world" and not world.visit and not world.talking_to:
        clerk = _clerk(world, t["region"])
        world.visit = {"type": "tax", "npc": clerk["id"], "asked": False, "day": world.date}
        world.rel(p["id"], clerk["id"])["met"] = True
        return
    if (m, d) == (11, 30) and not here:
        _tax_auto(world)


def _tax_auto(world):
    """플레이어가 없는 사이 집안에서 대신 낸다. 모자라면 밀린 세금이 된다."""
    e = ensure(world)
    t = e["tax"]
    if not t:
        return
    p = world.player
    e["tax"] = None
    grain_paid = min(t["grain"], granary(p, t["region"]))
    add_granary(p, t["region"], -grain_paid)
    short_grain = t["grain"] - grain_paid
    total = t["money"] + t["corvee"] + int(short_grain * price(world, t["region"], "grain"))
    paid = min(p["wealth"], total)
    p["wealth"] -= paid
    p["tax_arrears"] = total - paid
    ledger(world, f"고향 관아에서 세금을 걷어 감 (돈 {_fmt(paid)}전, 곡식 {grain_paid}곡)"
           + (f". {_fmt(total - paid)}전이 밀렸다" if total > paid else ""))
    world.log_event("tax", [p["id"]], [f"세금: 돈 {paid}전, 곡식 {grain_paid}곡, 밀린 것 {total - paid}전"], visibility="private")


def tax_intro(world):
    t = ensure(world)["tax"]
    v = world.visit
    name = world.display_name(v["npc"])
    who = name if "아전" in name else f"관아의 아전 {name}"  # 이름을 모르면 display_name이 이미 '관아의 아전'이다
    lines = [f"{josa(who, '이/가')} 장부를 끼고 찾아왔다. 가을 세금을 걷으러 왔다고 한다."]
    parts = []
    if t["grain"] >= 0.1:
        parts.append(f"밭에서 거둔 것의 서른에 하나인 전조(田租) 곡식 {t['grain']}곡")
    parts.append(f"식구 머릿수대로 매기는 산부(算賦) {_fmt(t['money'] - t['arrears'])}전")
    if t["corvee"]:
        parts.append(f"요역에 나가지 않을 거면 경부(更賦) {t['corvee']}전")
    if t["arrears"]:
        parts.append(f"지난해 밀린 {_fmt(t['arrears'])}전")
    lines.append("내라는 것은 " + ", ".join(parts) + "이다.")
    if t["extra"] >= 0.3:
        lines.append("셈이 어딘가 부풀려진 듯하다. 아전은 태수 어른의 분부라며 눈을 내리깔았다.")
    elif t["extra"] > 0:
        lines.append("머릿수 셈에 슬쩍 웃돈이 얹혀 있는 것 같다.")
    return lines


def tax_candidates(world):
    t = ensure(world)["tax"]
    out = [("v_tax_pay", "군말 없이 셈한 대로 낸다")]
    if t["corvee"]:
        out.append(("v_tax_corvee", "경부 대신 요역에 직접 나가 한 달 동안 일한다"))
    out.append(("v_tax_bribe", "아전의 소매에 몇 푼을 찔러 주고 셈을 줄여 달라 한다"))
    out.append(("v_tax_beg", "형편이 어렵다며 얼마만이라도 미뤄 달라고 사정한다"))
    out.append(("v_tax_refuse", "부풀린 셈은 낼 수 없다며 버틴다"))
    return [{"id": i, "label": l, "hint": "세금"} for i, l in out]


def tax_resolve(world, aid):
    e = ensure(world)
    t = e["tax"]
    rng = world.rng
    p = world.player
    clerk = world.characters[world.visit["npc"]]
    name = world.display_name(clerk["id"])
    facts = []
    money = t["money"]
    corvee = t["corvee"]
    grain = t["grain"]
    if aid == "v_tax_corvee":
        corvee = 0
    elif aid == "v_tax_bribe":
        bribe = 100 if t["extra"] < 0.3 else 200
        if "청렴" in clerk.get("traits", []) or "강직" in clerk.get("traits", []):
            facts.append(f"{josa(name, '은/는')} 소매를 뿌리치며 관아를 욕보이느냐고 호통을 쳤다. 셈은 한 푼도 줄지 않았다.")
            world.adjust(clerk["id"], p["id"], affection=-10, trust=-10)
        elif p["wealth"] >= bribe:
            p["wealth"] -= bribe
            clerk["wealth"] += bribe
            cut = int((money - t["arrears"]) * (0.25 + t["extra"] / 2))
            money -= cut
            facts.append(f"{bribe}전을 소매에 찔러 주자 아전의 붓끝이 장부 위에서 잠시 머뭇거리더니, 머릿수 하나를 슬쩍 지웠다.")
            world.log_event("bribe", [p["id"], clerk["id"]], [f"플레이어가 아전 {{p:{clerk['id']}}}에게 {bribe}전을 주고 세금 {cut}전을 줄임"],
                            visibility="secret")
    elif aid == "v_tax_beg":
        poor = p["wealth"] < money + corvee
        if poor and rng.random() < 0.35 + (p["attributes"]["매력"] - 50) / 200:
            defer = (money + corvee) // 2
            money -= defer
            facts.append(f"{josa(name, '은/는')} 혀를 차더니, 절반은 내년으로 미뤄 주겠다고 했다. 대신 내년에는 어림없다고 못을 박았다.")
            e["tax"] = None
            _pay(world, t, money, corvee, grain, facts, carry=defer)
            _end_visit(world)
            return {"scene_type": "visit", "facts": facts, "focus_npc": clerk["id"]}
        facts.append(f"{josa(name, '은/는')} 다들 어렵다며 들은 척도 하지 않았다.")
    elif aid == "v_tax_refuse":
        world.adjust(clerk["id"], p["id"], affection=-15, resentment=10)
        if t["extra"] >= 0.3 and p["attributes"]["매력"] + p["attributes"]["정치"] > 130 and rng.random() < 0.4:
            money = int((money - t["arrears"]) / (1 + t["extra"])) + t["arrears"]
            facts.append("법에 정한 셈을 하나하나 짚어 따지자, 아전의 낯빛이 변했다. 웃돈은 빼고 셈대로만 받아 갔다. 대신 그 눈빛에 앙심이 서렸다.")
        else:
            from data import appearance as A
            dmg = rng.randrange(15, 30)
            p["health"] = clamp(p["health"] - dmg, 1, 100)
            p["injuries"].append("곤장 자국")
            A.change_current(p["appearance"], "injuries", list(p["injuries"]), "세금을 버티다 곤장을 맞음", world.date_text(False))
            facts.append("아전이 데려온 포졸들이 당신을 관아 마당에 꿇리고 곤장을 쳤다. 그러고도 세금은 곳간을 뒤져 기어이 받아 갔다.")
            world.add_chronicle("세금을 버티다 관아에서 곤장을 맞았다.")
            add_granary(p, t["region"], -min(granary(p, t["region"]), grain * 2))
    e["tax"] = None
    _pay(world, t, money, corvee, grain, facts)
    if aid == "v_tax_corvee":
        from engine.simulation import pass_days
        _end_visit(world)
        passed = pass_days(world, 30)
        p["health"] = clamp(p["health"] - 6, 20, 100)
        from engine.actions import _span_text
        if passed >= 30:
            facts.append("한 달 동안 다른 장정들과 함께 성벽을 고치고 둑에 흙을 져 날랐다. 손바닥이 갈라지고 어깨가 벗겨졌다.")
        else:
            facts.append(f"요역에 나가 다른 장정들과 함께 성벽을 고치고 둑에 흙을 져 날랐다. "
                         f"{_span_text(passed) + '째' if passed > 1 else '첫날'}, 아직 요역이 끝나지도 않았는데 "
                         + ("더는 흙짐을 질 수 없게 되었다." if world.flags.get("fell_ill") else "일이 생겼다."))
        return {"scene_type": "time_skip", "facts": facts}
    _end_visit(world)
    return {"scene_type": "visit", "facts": facts, "focus_npc": clerk["id"]}


def _pay(world, t, money, corvee, grain, facts, carry=0):
    """money에는 지난해 밀린 세금이 이미 들어 있다. carry는 내년으로 미룬 몫."""
    p = world.player
    g_paid = min(grain, granary(p, t["region"]))
    add_granary(p, t["region"], -g_paid)
    total = money + corvee + int((grain - g_paid) * price(world, t["region"], "grain"))
    paid = min(p["wealth"], total)
    p["wealth"] -= paid
    p["tax_arrears"] = carry + (total - paid)
    if total > paid:
        facts.append(f"가진 돈을 다 털어도 {_fmt(total - paid)}전이 모자랐다. 아전은 장부에 밀린 세금으로 적어 넣었다.")
    else:
        facts.append(f"세금으로 돈 {_fmt(paid)}전" + (f"과 곡식 {g_paid}곡" if g_paid else "") + "을 냈다.")
    ledger(world, f"가을 세금을 냄 (돈 {_fmt(paid)}전" + (f", 곡식 {g_paid}곡" if g_paid else "") + ")")
    world.log_event("tax", [p["id"]], [f"세금: 돈 {paid}전, 곡식 {g_paid}곡"], visibility="private")


def _end_visit(world):
    world.visit = None
    world.phase = "world"


# ------------------------------------------------------------ 땅을 파는 사람이 찾아옴

def land_intro(world):
    v = world.visit
    name = world.display_name(v["npc"])
    ch = world.characters[v["npc"]]
    total = v["mu"] * v["per"]
    if v.get("distress", True) and ch.get("poor_days", 0) > 10:
        return [f"{josa(name, '이/가')} 해진 옷소매를 비비며 찾아왔다. 대대로 부치던 밭 {v['mu']}무를 사 달라고 한다.",
                f"한 무에 {v['per']}전씩, 모두 {_fmt(total)}전이면 넘기겠다고 했다. 말끝이 떨렸다."]
    return [f"{josa(name, '이/가')} 밭 {v['mu']}무를 내놓았다고 한다. 한 무에 {v['per']}전씩, 모두 {_fmt(total)}전을 부른다."]


def land_candidates(world):
    v = world.visit
    total = v["mu"] * v["per"]
    out = []
    if world.player["wealth"] >= total:
        out.append(("v_land_buy", f"부르는 값 {_fmt(total)}전에 밭 {v['mu']}무를 산다"))
    half = v["mu"] // 2
    if half >= 1 and world.player["wealth"] >= half * v["per"]:
        out.append(("v_land_half", f"절반인 {half}무만 산다"))
    if not v.get("haggled"):
        out.append(("v_land_haggle", "땅값을 깎자고 흥정한다"))
    if not v.get("asked"):
        out.append(("v_land_see", "먼저 밭에 나가 흙을 만져 보고 이웃에게 물어본다"))
    elif not v.get("why_asked"):
        out.append(("v_land_why", "왜 땅을 내놓는지 묻는다"))
    out.append(("v_land_no", "지금은 살 생각이 없다고 돌려보낸다"))
    return [{"id": i, "label": l, "hint": "땅 흥정"} for i, l in out]


def land_resolve(world, aid):
    v = world.visit
    rng = world.rng
    p = world.player
    ch = world.characters[v["npc"]]
    name = world.display_name(ch["id"])
    facts = []
    if aid == "v_land_see":
        v["asked"] = True
        world.advance_parts(1)
        f = v["fert"]
        sharp = p["attributes"]["지력"] + p["exp"].get("노동", 0) // 10 + rng.randrange(-15, 16)
        if sharp >= 55:
            facts.append(f"흙을 한 줌 쥐어 보았다. {fert_text(f)}이다." + (" 물길도 가깝다." if f >= 1.1 else " 돌이 많고 물길이 멀다." if f < 0.95 else ""))
        else:
            facts.append("흙을 쥐어 보고 이랑을 걸어 보았지만, 땅이 좋은지 나쁜지 딱히 가늠이 서지 않았다.")
        if v.get("distress", True) and ch.get("poor_days", 0) > 10:
            facts.append("이웃 노인은 저 집이 빚에 몰려 땅을 내놓는 거라고 귀띔했다.")
        return {"scene_type": "visit", "facts": facts, "focus_npc": ch["id"]}
    if aid == "v_land_why":
        v["why_asked"] = True
        if ch.get("poor_days", 0) > 10:
            facts.append(f"{josa(name, '은/는')} 한참을 망설이다, 빚 독촉에 식구들이 굶고 있다고 털어놓았다.")
        else:
            facts.append(f"{josa(name, '은/는')} 다른 데 쓸 돈이 필요하다고만 했다.")
        return {"scene_type": "visit", "facts": facts, "focus_npc": ch["id"]}
    if aid == "v_land_haggle":
        v["haggled"] = True  # 흥정은 한 번뿐. 더 조르면 판이 깨진다
        desperate = ch.get("poor_days", 0) > 10
        if desperate or rng.random() < 0.4 + (p["attributes"]["매력"] - 50) / 150:
            v["per"] = int(v["per"] * rng.uniform(0.8, 0.9))
            facts.append(f"{josa(name, '은/는')} 입술을 깨물더니 한 무에 {v['per']}전까지 내려 주겠다고 했다.")
            if desperate:
                world.adjust(ch["id"], p["id"], resentment=6, affection=-4)
        else:
            facts.append(f"{josa(name, '은/는')} 그 값에는 못 판다며 고개를 저었다.")
        return {"scene_type": "visit", "facts": facts, "focus_npc": ch["id"]}
    if aid in ("v_land_buy", "v_land_half"):
        mu = v["mu"] if aid == "v_land_buy" else v["mu"] // 2
        total = mu * v["per"]
        p["wealth"] -= total
        ch["wealth"] += total
        ensure_npc_land(world, ch)
        ch["land_mu"] = max(0, ch.get("land_mu", 0) - mu)
        ch["poor_days"] = 0
        add_land(world, v["region"], mu, v["fert"])
        world.adjust(ch["id"], p["id"], affection=4)
        facts.append(f"땅문서에 이름을 바꿔 적고 {_fmt(total)}전을 건넸다. 이제 {REGIONS[v['region']]['name']}의 밭 {mu}무가 당신 것이다.")
        if ch.get("family_type") == "농민":
            facts.append(f"{josa(name, '은/는')} 돈 꾸러미를 받아 들고도 한동안 밭 쪽을 돌아보았다.")
        world.add_chronicle(f"{REGIONS[v['region']]['name']}에서 밭 {mu}무를 샀다.")
        ledger(world, f"{REGIONS[v['region']]['name']}의 밭 {mu}무를 {_fmt(total)}전에 삼 ({ch['name']}에게서)")
        world.log_event("land_buy", [p["id"], ch["id"]], [f"플레이어가 {{p:{ch['id']}}}에게서 밭 {mu}무를 {total}전에 삼"],
                        cause=f"땅의 실제 상태: {fert_text(v['fert'])}", visibility="private")
        _end_visit(world)
        return {"scene_type": "visit", "facts": facts, "focus_npc": ch["id"]}
    facts.append(f"{josa(name, '은/는')} 고개를 숙이고 돌아갔다.")
    _end_visit(world)
    return {"scene_type": "visit", "facts": facts, "focus_npc": ch["id"]}


# ------------------------------------------------------------ 찾아온 사람 (visits.py에서 부름)

def intro(world):
    t = world.visit["type"]
    return tax_intro(world) if t == "tax" else land_intro(world)


def visit_candidates(world):
    t = world.visit["type"]
    return tax_candidates(world) if t == "tax" else land_candidates(world)


def visit_resolve(world, aid):
    t = world.visit["type"]
    return tax_resolve(world, aid) if t == "tax" else land_resolve(world, aid)


# ------------------------------------------------------------ 집안 장부 (화면용)

def household_view(world):
    p = world.player
    ensure(world)
    land = []
    for rid, L in p.get("land", {}).items():
        _plot(world, rid)
        row = {"region": REGIONS[rid]["name"], "mu": L["mu"], "lease": L["lease"],
               "tenant": "여러 소작인 (집사가 맡음)" if L.get("tenant") == -1 else
               world.display_name(L["tenant"]) if L.get("tenant") in world.characters else "",
               "quality": fert_text(L["fert"]) if L.get("fert_known") else "아직 한 해를 지어 보지 않았다"}
        y, m, _ = _ymd(world)
        own = L["mu"] - L["lease"]
        if own > 0:
            if L["sown"] == 0:
                row["state"] = "갈아엎을 때를 기다림" if m <= 4 else "올해는 묵힘"
            elif L["harvested"] >= L["sown"]:
                row["state"] = "가을걷이를 마침"
            else:
                row["state"] = f"{L['sown']}무에 곡식이 자람" + ("" if L["weeds"] else ", 김을 매지 않음")
        land.append(row)
    goods = [{"name": GOODS[g]["name"], "qty": q, "unit": GOODS[g]["unit"]} for g, q in p.get("goods", {}).items()]
    gran = [{"region": REGIONS[r]["name"], "qty": q} for r, q in p.get("granary", {}).items() if q >= 0.1]
    prices = []
    here = p.get("location")
    for rid, rec in sorted(p.get("price_seen", {}).items(), key=lambda x: (x[0] != here, -x[1]["date"])):
        when = "오늘" if rec["date"] == world.date and rec["how"] == "봄" else (
            calendar.format_date(rec["date"], False).split(" (")[0] + (" 들음" if rec["how"] == "들음" else ""))
        prices.append({"region": REGIONS[rid]["name"], "when": when,
                       "grain": rec["prices"].get("grain"),
                       "others": {GOODS[g]["name"]: v for g, v in rec["prices"].items() if g != "grain"}})
    debts = []
    for d in world.debts:
        if d["lender"] == p["id"] and d["borrower"] in world.characters:
            debts.append(f"{world.display_name(d['borrower'])}에게 빌려준 {_fmt(d['amount'])}전")
        elif d["borrower"] == p["id"]:
            who = world.display_name(d["lender"]) if d["lender"] in world.characters else "빚쟁이"
            debts.append(f"{who}에게 진 빚 {_fmt(d['amount'])}전")
    if p.get("tax_arrears"):
        debts.append(f"관아에 밀린 세금 {_fmt(p['tax_arrears'])}전")
    return {"wealth": p["wealth"], "land": land, "goods": goods, "granary": gran, "prices": prices[:8],
            "debts": debts, "ledger": list(reversed(p.get("ledger", [])))[:12],
            "load": round(load_of(p), 1), "capacity": capacity(p)}


def summary_line(world):
    p = world.player
    ensure(world)
    bits = []
    mu = sum(L["mu"] for L in p.get("land", {}).values())
    if mu:
        bits.append(f"논밭 {mu}무")
    g = round(sum(p.get("granary", {}).values()) + p.get("goods", {}).get("grain", 0), 1)
    if g >= 0.1:
        bits.append(f"곡식 {g}곡")
    if p.get("goods", {}).get("ox"):
        bits.append(f"소 {p['goods']['ox']}")
    if p.get("goods", {}).get("horse"):
        bits.append(f"말 {p['goods']['horse']}")
    return " · ".join(bits)
