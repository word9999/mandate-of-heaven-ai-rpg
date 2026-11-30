"""싸움터의 이름 — 공을 세우면 소문이 퍼진다.

- 작은 싸움: 곁에서 본 사람들(같은 군, 그 고을)만 "저 사람 지린다" 하고 입에 올린다. 멀리 가지 않는다.
- 큰 싸움에서 압도적으로 이기거나, 이름난 장수를 베면: 소문이 날마다 조금씩 고을에서 고을로 퍼진다.
  아주 큰 공(등급 3)은 천하에 퍼지고, 적의 땅에서는 "그 이름만 들어도 우는 아이가 울음을 그친다"는 말까지 돈다.
- 소문을 들은 사람의 마음은 갈린다: 우리 편·구경꾼은 존경하고 동경하며(젊은이는 본보기로 삼는다),
  적 편과 죽은 이의 식구는 미워하고 두려워하며 앙갚음을 벼른다.
- 먼 곳일수록 소문은 부풀려진다. 숫자는 엔진이 정하고, AI는 그 소문을 사람들 입으로 그릴 뿐이다.
"""

from data.regions import REGIONS, travel_days
from engine.world import clamp, josa

SPEED = 1.5               # 소문이 하루에 퍼지는 거리 (걸어서 며칠 거리)
REACH = {1: 0, 2: 12, 3: 60}  # 등급별로 닿는 끝 (걸어서 며칠 거리). 1은 그 고을뿐


def _deeds(world):
    return world.flags.setdefault("renown_deeds", [])


def add(world, tier, text, enemy_faction=None, region=None, haters=()):
    """공 하나를 소문으로 남긴다. tier 1~3. text는 '…했다는' 꼴로 사람들이 입에 올릴 말."""
    if tier <= 0:
        return None
    p = world.player
    d = {"id": len(_deeds(world)) + 1, "tier": tier, "text": text, "date": world.date,
         "origin": region or p.get("location"), "enemy": enemy_faction, "side": p.get("faction")}
    _deeds(world).append(d)
    loc = d["origin"] or ""
    world.flags.setdefault("fame", {})[loc] = world.flags.setdefault("fame", {}).get(loc, 0) + tier * 4
    for h in haters:  # 죽은 이의 식구, 패한 장수 — 평생 잊지 않는다
        c = world.characters.get(h)
        if c and c["alive"]:
            world.adjust(h, p["id"], resentment=35 + 15 * tier, fear=5 * tier)
            c.setdefault("feud_with", [])
            if p["id"] not in c["feud_with"]:
                c["feud_with"].append(p["id"])
    world.log_event("renown", [p["id"]], [f"[소문 {tier}등급] {text}"], visibility="private", source="소문", region=loc)
    return d


def known_here(world, region):
    """그 고을에 지금 닿아 있는 소문들 (가장 큰 것부터)."""
    out = []
    for d in _deeds(world):
        if d["origin"] == region:
            out.append(d)
            continue
        if d["tier"] < 2 or not region or not d["origin"]:
            continue
        dist = travel_days(d["origin"], region)
        if dist is None:
            continue
        if dist <= REACH[d["tier"]] and dist <= (world.date - d["date"]) * SPEED:
            out.append(d)
    out.sort(key=lambda d: (-d["tier"], -d["date"]))
    return out


def told_as(world, d, region):
    """그 고을에서 사람들이 하는 말 (멀수록 부풀린다)."""
    far = (travel_days(d["origin"], region) or 0) if region != d["origin"] else 0
    name = world.player["name"]
    text = d["text"].replace("{name}이라는", josa(name, "이라는/라는")).replace("{name}이 ", josa(name, "이/가") + " ").replace("{name}", name)
    if far >= 8:
        text += " 듣자 하니 키가 구 척에 눈에서 불이 난다더라."
    elif far >= 3:
        text += " 사람이 아니라 귀신 같다더라."
    lord = (world.flags.get("territory") or {}).get(region)
    from engine import military as M
    enemy_here = lord == d.get("enemy") or any(x["faction"] == d.get("enemy") for x in M.armies_at(world, region))
    if d["tier"] >= 3 and d.get("enemy") and enemy_here:
        text += f" 이 고을에서는 우는 아이도 {josa(name, '이/가')} 온다고 하면 울음을 그친다고 한다."
    return text


def is_enemy(world, c, d):
    """소문 속 공의 상대 편이거나, 그 일로 식구를 잃은 사람."""
    if world.player_id in (c.get("feud_with") or []):
        return True
    return bool(d.get("enemy")) and c.get("faction") == d["enemy"]


def hear(world, c):
    """이 사람이 그 고을에 닿은 소문을 처음 듣는다 → 마음이 갈린다 (한 번만). 돌려주는 값: AI에게 줄 한 줄 또는 None."""
    if c["id"] == world.player_id or c.get("family", {}).get("of_player"):
        return None
    ds = known_here(world, c.get("location"))
    if not ds:
        return None
    d = ds[0]
    heard = c.setdefault("heard_deeds", [])
    first = d["id"] not in heard
    if first:
        heard.append(d["id"])
    pid = world.player_id
    tr = c.get("traits") or []
    if is_enemy(world, c, d):
        # 적이라도 무인의 눈으로는 대단하다고 인정할 수 있다 (곧은 무장·이름난 장수일수록)
        warrior = c.get("army") or c.get("historical") or any(t in tr for t in ("충직", "강직", "의협심", "용맹", "전투광"))
        grudging = warrior and world.player_id not in (c.get("feud_with") or []) and world.rng.random() < 0.6
        if first:
            world.adjust(c["id"], pid, resentment=(5 if grudging else 10) + 10 * d["tier"], fear=8 * d["tier"],
                         respect=(10 * d["tier"] if grudging else 0))
        mood = ("적이니 미워하고 경계하지만, 무인으로서는 대단한 장수라고 속으로 인정한다. 그 미움과 경외가 함께 눈빛에 서린다."
                if grudging else "그래서 당신을 미워하고 두려워한다. 겉으로는 감추려 해도 눈빛에 적의가 서린다.")
    else:
        young = 15 <= world.age_of(c["id"]) <= 28 and c["personality"]["대담"] >= 50
        if first:
            world.adjust(c["id"], pid, respect=8 * d["tier"], affection=(6 if young else 3) * d["tier"])
        mood = ("그래서 당신을 우러러본다. 당신처럼 되고 싶어 하는 마음이 몸짓에 드러난다." if young
                else "그래서 당신을 존경하면서도 조금은 어려워한다.") if "질투심" not in tr else \
               "겉으로는 치켜세우지만 속으로는 배가 아프다."
    return f"이 사람은 당신에 대한 소문을 들었다: '{told_as(world, d, c.get('location'))}' {mood}"


# ------------------------------------------------------------ 싸움에서 공의 크기 재기

def from_battle(world, bt, a, b, win, collapsed):
    """전투가 끝났을 때: 판의 크기, 내가 벤 적, 열세를 뒤집었는지로 등급을 정한다."""
    p = world.player
    kills = bt.get("kills", 0)
    size = sum(bt.get("start_troops") or [0, 0])
    mine, theirs = (bt.get("start_troops") or [1, 1])
    from engine import military as M
    leads = M.rank_of(world, p["id"]) not in (None, "병졸", "오장", "십장", "대솔")
    if bt.get("shirked") and kills < 3:
        return None  # 뒤로 빠져 있던 병졸이 '그 싸움의 주인공'으로 소문나 처녀가 절하러 오던 것
    if not leads and kills < 2:
        return None  # 큰 싸움에 끼었다는 것만으로는 이름이 나지 않는다 (병졸은 제 손으로 한 일이 있어야)
    score = kills / 8 + (size / 3000 if leads or kills >= 5 else size / 12000)
    if win:
        score += 1
        if theirs >= mine * 1.6:
            score += 2.5  # 몇 배의 적을 깨뜨렸다
        if collapsed:
            score += 1
    else:
        score *= 0.4
    tier = 3 if score >= 7 else 2 if score >= 3.5 else 1 if (kills >= 3 or (win and score >= 1.5)) else 0
    place = REGIONS[a["location"]]["name"] if a.get("location") in REGIONS else "싸움터"
    if not tier:
        return None
    if tier == 1:
        text = f"{place} 싸움에서 {{name}}이라는 사람이 혼자 적 {kills}명을 베는 걸 봤는데, 정말 대단하더라" if kills else \
               f"{place} 싸움에서 {{name}}이라는 사람이 맨 앞에서 싸우더라"
    elif win:
        text = (f"{place}에서 {{name}}이 {b['name']} {theirs:,}을 무너뜨렸는데, 혼자 벤 적만 {kills}명이었다더라"
                if theirs >= mine * 1.6 else f"{place} 싸움에서 {{name}}이 적 {kills}명을 베어 {josa(b['name'], '을/를')} 깨뜨렸다더라")
    else:
        text = f"{place} 싸움에서 졌지만 {{name}}이라는 자 하나가 끝까지 버티며 적 {kills}명을 베었다더라"
    d = add(world, tier, text, enemy_faction=b.get("faction"), region=a.get("location"))
    # 같은 군에서 본 사람들
    for c in world.characters.values():
        if c["alive"] and c.get("army") == a["id"] and c["id"] != p["id"]:
            world.adjust(c["id"], p["id"], respect=4 * tier, affection=2 * tier)
    return d


def from_duel(world, foe, killed):
    """일기토에서 장수를 베거나 사로잡음. 이름난 장수일수록 소문이 크다."""
    famous = foe.get("historical") and foe.get("importance", 3) <= 1
    tier = 3 if famous else 2 if foe.get("historical") else 1
    verb = "단칼에 베었다" if killed else "사로잡았다"
    text = f"{{name}}이 일기토에서 {josa(foe['name'], '을/를')} {verb}더라"
    kin = [c["id"] for c in world.characters.values() if c["alive"] and c["id"] != foe["id"]
           and ("가족" in world.rel(foe["id"], c["id"]).get("types", []) or c.get("spouse") == foe["id"])] if killed else []
    return add(world, tier, text, enemy_faction=foe.get("faction"), region=world.player.get("location"), haters=kin + ([foe["id"]] if not killed else []))


def daily(world, day):
    """이름이 난 곳에서는 사람들이 먼저 다가오거나(동경), 멀찍이서 노려본다(원한)."""
    p = world.player
    if world.phase != "world" or not p.get("location") or not _deeds(world):
        return
    ds = [d for d in known_here(world, p["location"]) if d["tier"] >= 2]
    if not ds:
        return
    rng = world.rng
    last = world.flags.setdefault("renown_last", {})
    people = [c for c in world.present_npcs() if c["alive"] and not c.get("family", {}).get("of_player")]
    deserter = day - world.flags.get("deserted_at", -10 ** 6) < 720  # 군영에서 달아난 사람에게 '싸움 영웅'이라며 절하러 오지 않는다
    if day - last.get("fan", -999) >= 25 and rng.random() < 0.04 * ds[0]["tier"] and not deserter:
        fanned = world.flags.setdefault("renown_fans", [])
        fans = [c for c in people if 15 <= world.age_of(c["id"]) <= 28 and not is_enemy(world, c, ds[0])
                and not c.get("office") and "관아" not in (c.get("title") or "") and not c.get("historical")
                and c["id"] not in fanned]  # 같은 사람이 '정말 그 일을 하신 분이 맞습니까?'를 몇 번씩 묻지 않게
        if fans:
            f = rng.choice(fans)
            fanned.append(f["id"])
            last["fan"] = day
            hear(world, f)
            world.adjust(f["id"], p["id"], affection=10, respect=10)
            world.rel(p["id"], f["id"])["met"] = True
            place = REGIONS.get(ds[0]["origin"], {}).get("name", "그")
            # 점검: 며칠 새 둘이 찾아오면 같은 말이 한 장면에 두 번 나왔다 — 말을 여럿 두고 돌려 쓴다
            fn = josa(world.display_name(f["id"]), "이/가")
            world.witnessed.append({"text": rng.choice([
                f"{fn} 쭈뼛거리며 다가오더니 넙죽 절을 했다. '{place} 싸움 이야기를 들었습니다. 정말 그 일을 하신 분이 맞습니까?' "
                "대답을 기다리는 눈이 반짝이고 있었다. 당신의 걸음걸이며 손을 몰래 흉내 내는 것 같았다.",
                f"{fn} 한참 먼발치에서 서성이다가 용기를 낸 듯 다가왔다. '{place}에서 적을 베셨다는 분이 맞지요? 저도 언젠가 그렇게…' "
                "말끝을 흐리며 얼굴이 붉어졌다.",
                f"{fn} 길을 막아서더니 두 손을 모았다. '{place} 싸움 이야기가 이 고을까지 들렸습니다. 한 수만 가르쳐 주십시오.' "
                "눈빛이 지나치게 진지해서 웃어넘기기도 어려웠다."])})
    foes = [c for c in people if is_enemy(world, c, ds[0])]
    if foes and day - last.get("foe", -999) >= 30 and rng.random() < 0.05:
        f = rng.choice(foes)
        last["foe"] = day
        world.witnessed.append({"text": f"{josa(world.display_name(f['id']), '이/가')} 멀찍이서 당신을 노려보고 있었다. "
                                        "눈이 마주치자 침을 뱉고 돌아섰다. 그 눈빛에는 원한이 서려 있었다."})


def rumor_line(world, region):
    """주막에서 들리는 내 이야기 (내가 그 사람인 줄 모르고)."""
    ds = known_here(world, region)
    if not ds or world.rng.random() > 0.7:
        return None
    return f"옆자리 사내들이 당신 이야기를 하고 있었다. '{told_as(world, ds[0], region)}' 당신이 바로 그 사람이라는 것은 모르는 눈치다."


def look_bonus(world, region):
    """눈대중에 더해지는 이름값 (소문이 닿은 곳에서만)."""
    return min(3.0, sum(d["tier"] for d in known_here(world, region)) * 0.6)
