"""캐릭터 생성, 가족 생성, 지역 NPC 생성."""

from data import appearance as A
from data.historical import HISTORICAL_FIGURES
from data.names import SURNAMES, GIVEN_MALE, GIVEN_FEMALE, ROLE_TITLES
from data.regions import REGIONS
from engine import calendar
from engine.world import World, new_character, ATTRS, clamp, josa

FAMILY_TYPES = {
    "농민": {"status": "농민", "wealth": 600, "desc": "땅을 일구며 사는 평범한 농가"},
    "호족": {"status": "호족의 자제", "wealth": 30000, "desc": "땅과 사병을 거느린 지방 호족 집안"},
    "군인": {"status": "군호(軍戶)", "wealth": 2500, "desc": "대대로 병사와 하급 장교를 낸 집안"},
    "상인": {"status": "상인", "wealth": 9000, "desc": "물건을 사고팔아 재물을 모은 집안"},
    "명문": {"status": "몰락한 사족", "wealth": 1800, "desc": "벼슬을 지냈으나 지금은 몰락한 명문가"},
    "고아": {"status": "유랑민", "wealth": 40, "desc": "부모 없이 떠도는 신세"},
}

FAMILY_JOB = {"농민": "농사꾼", "호족": "장원의 주인", "군인": "현의 병졸", "상인": "장사꾼",
              "명문": "벼슬길이 막힌 선비", "고아": "떠돌이"}

CHILDHOOD_EXP = {
    "글공부": {"지력": 3, "정치": 2},
    "무예": {"무력": 4, "통솔": 1},
    "들일과 장사": {"정치": 2, "통솔": 1, "무력": 1},
    "거리 생활": {"매력": 2, "지력": 1, "무력": 2},
    "병치레": {"지력": 3, "매력": 1},
}

TRAITS = [
    "무예의 천재", "책략가", "전투광", "잔혹", "오만", "야심가", "충직", "냉정", "겁쟁이",
    "질투심", "의심병", "호색한", "관대", "복수심", "근면", "게으름", "겸손", "호탕",
    # 그 시절에 있었을 법한 기질 (나쁜 쪽)
    "피에 굶주림", "가학", "주정뱅이", "노름꾼", "탐욕",
    # (좋은 쪽)
    "의협심", "효심", "인정 많음", "청렴", "강직", "신중",
]
CONTRADICTIONS = [
    ("관대", "잔혹"), ("겁쟁이", "전투광"), ("오만", "겸손"), ("근면", "게으름"),
    ("관대", "복수심"), ("호탕", "의심병"),
    ("겁쟁이", "피에 굶주림"), ("인정 많음", "가학"), ("인정 많음", "잔혹"), ("청렴", "탐욕"),
    ("의협심", "가학"), ("신중", "노름꾼"), ("겁쟁이", "의협심"),
]
NPC_TRAITS = TRAITS + ["수다스러움", "과묵", "소심"]

PERSONALITY_AXES = ["도덕", "야망", "충성", "사교", "대담"]
STAT_TOTAL_MAX = 350


def options():
    """캐릭터 생성 화면에 보낼 선택지."""
    return {
        "regions": [{"id": rid, "label": f"{r['province']} {r['name']}", "desc": r["desc"]}
                    for rid, r in REGIONS.items()],
        "family_types": [{"id": k, "desc": v["desc"]} for k, v in FAMILY_TYPES.items()],
        "childhood": list(CHILDHOOD_EXP.keys()),
        "traits": TRAITS,
        "contradictions": CONTRADICTIONS,
        "personality_axes": PERSONALITY_AXES,
        "appearance": A.PLAYER_FIELDS,
        "stat_total_max": STAT_TOTAL_MAX,
        "attrs": ATTRS,
    }


class CreationError(ValueError):
    pass


START_AGE = 18  # 누구나 태어날 때(0세)부터 시작하고, 184년 2월에 막 어른(18세)이 된다. 나이는 고르지 않는다.


def start_age(spec):
    """184년의 나이. 플레이어는 고를 수 없다 (시험용 dev_start_age만 예외)."""
    return int(spec.get("dev_start_age") or START_AGE)


def validate(spec):
    surname = (spec.get("surname") or "").strip()
    given = (spec.get("given") or "").strip()
    if not surname or not given:
        raise CreationError("성과 이름을 모두 적어주세요.")
    if len(surname) > 2 or len(given) > 2:
        raise CreationError("성은 두 글자, 이름은 두 글자까지 쓸 수 있어요.")
    # 주인공은 남자만 (2026-11-30 사용자 결정: 여자 주인공 길은 준비되지 않아 뺀다). 무엇이 오든 남자로 만든다
    spec["gender"] = "male"
    if spec.get("region") not in REGIONS:
        raise CreationError("출생 지역을 골라주세요.")
    if spec.get("family_type") not in FAMILY_TYPES:
        raise CreationError("출신 가문을 골라주세요.")
    stats = spec.get("attributes", {})
    total = 0
    for a in ATTRS:
        v = int(stats.get(a, -1))
        if not 0 <= v <= 100:
            raise CreationError(f"{josa(a, '은/는')} 0에서 100 사이여야 해요.")
        total += v
    if total > STAT_TOTAL_MAX:
        raise CreationError(f"능력치 합계가 {total}이에요. {STAT_TOTAL_MAX} 이하로 맞춰주세요.")
    traits = spec.get("traits", [])
    for t in traits:
        if t not in TRAITS:
            raise CreationError(f"알 수 없는 특성: {t}")
    for a, b in CONTRADICTIONS:
        if a in traits and b in traits:
            raise CreationError(f"'{a}'·'{b}'는 함께 고를 수 없어요.")
    for axis in PERSONALITY_AXES:
        v = int(spec.get("personality", {}).get(axis, 50))
        if not 0 <= v <= 100:
            raise CreationError("성격 값은 0에서 100 사이여야 해요.")


def _random_name(rng, gender, surname=None):
    s = surname or rng.choice(SURNAMES)
    g = rng.choice(GIVEN_FEMALE if gender == "female" else GIVEN_MALE)
    return s + g


def _random_attrs(rng, base=35, spread=25):
    return {a: clamp(int(rng.gauss(base, spread / 2)), 5, 95) for a in ATTRS}


def _random_personality(rng):
    return {axis: clamp(int(rng.gauss(50, 18)), 0, 100) for axis in PERSONALITY_AXES}


def _random_traits(rng, n):
    picked = []
    pool = NPC_TRAITS[:]
    rng.shuffle(pool)
    for t in pool:
        if len(picked) >= n:
            break
        if any((t == a and b in picked) or (t == b and a in picked) for a, b in CONTRADICTIONS):
            continue
        picked.append(t)
    return picked


def make_npc(world, *, gender, age, family_type, role, location, home=None, surname=None,
             importance=3, occupation="", status=None):
    rng = world.rng
    birth = world.date - age * calendar.DAYS_PER_YEAR - rng.randrange(0, 360)
    titles = ROLE_TITLES.get(role, ("사내", "여인"))
    app = A.generate(rng, gender, family_type, age, world.used_signatures)
    ch = new_character(
        name=_random_name(rng, gender, surname), gender=gender, birth=birth,
        origin=home or location, home=home or location, location=location,
        family_type=family_type, status=status or FAMILY_TYPES.get(family_type, {}).get("status", "평민"),
        occupation=occupation or role, role=role,
        title=titles[1] if gender == "female" else titles[0],
        attributes=_random_attrs(rng), personality=_random_personality(rng),
        traits=_random_traits(rng, rng.choice([1, 2, 2, 3])),
        wealth=int(FAMILY_TYPES.get(family_type, {"wealth": 300})["wealth"] * rng.uniform(0.3, 1.5)),
        importance=importance, appearance=app,
        speech="",
    )
    return world.add_character(ch)


def _make_player(world, spec):
    rng = world.rng
    gender = spec["gender"]
    age = start_age(spec)
    # 184년 2월 1일에 꼭 그 나이가 되도록 (그 전 한 해 안의 어느 날 태어남)
    birth = calendar.to_ord(184 - age, 2, 1) - rng.randrange(1, 355)
    # 정한 수치는 '타고난 재능'이다. 실제 능력은 자라면서 무엇을 했느냐로 정해진다 (engine/growth.py).
    talent = {a: int(spec["attributes"][a]) for a in ATTRS}
    effort = {a: 0.0 for a in ATTRS}
    for a, v in CHILDHOOD_EXP.get(spec.get("childhood"), {}).items():
        effort[a] += v * 0.8  # 젖 떼고 열 살까지 가장 많이 한 것
    from engine import growth
    attrs = growth.develop(talent, effort, 0, list(spec.get("traits", [])))

    ap = spec.get("appearance", {})
    pick = lambda key, pool: ap.get(key) if ap.get(key) in pool else pool[0]
    f = A.PLAYER_FIELDS
    app = {
        "face_shape": pick("face_shape", f["face_shape"]),
        "forehead": pick("forehead", f["forehead"]),
        "cheekbones": pick("cheekbones", f["cheekbones"]),
        "jawline": pick("jawline", f["jawline"]),
        "eyes": pick("eyes", f["eyes"]),
        "gaze": pick("gaze", f["gaze"]),
        "eyebrows": pick("eyebrows", f["eyebrows"]),
        "nose": pick("nose", f["nose"]),
        "lips": pick("lips", f["lips"]),
        "lip_habit": pick("lip_habit", f["lip_habit"]),
        "skin": pick("skin", f["skin"]),
        "marks": [] if ap.get("mark") in (None, "", "없음") else [pick("mark", f["mark"])],
        "hair_color": pick("hair_color", f["hair_color"]),
        "hair_style": pick("hair_style", f["hair_style_female"] if gender == "female" else f["hair_style_male"]),
        "beard": "" if gender == "female" else pick("beard", f["beard"]),
        "height": pick("height", f["height_female"] if gender == "female" else f["height_male"]),
        "physique": pick("physique", f["physique"]),
        "voice": pick("voice", f["voice"]),
        "distinctive": [d.strip() for d in (ap.get("distinctive") or "").split(",") if d.strip()][:3],
    }
    app["impression"] = A.impression_of(app)
    app["current"] = A.new_current(A.clothing_for(spec["family_type"], gender))
    app["history"] = []

    fam = FAMILY_TYPES[spec["family_type"]]
    ch = new_character(
        name=spec["surname"].strip() + spec["given"].strip(),
        courtesy=(spec.get("courtesy") or "").strip(),
        gender=gender, birth=birth, origin=spec["region"], home=spec["region"],
        location=spec["region"], family_type=spec["family_type"], status=fam["status"],
        occupation="", attributes=attrs,
        personality={axis: int(spec.get("personality", {}).get(axis, 50)) for axis in PERSONALITY_AXES},
        traits=list(spec.get("traits", [])), wealth=fam["wealth"], importance=0,
        appearance=app, title="", childhood_exp=spec.get("childhood"),
    )
    ch["talent"] = talent
    ch["effort"] = effort
    world.add_character(ch)
    world.player_id = ch["id"]
    return ch


def _make_family(world, player, spec):
    rng = world.rng
    surname = spec["surname"].strip()
    parents = spec.get("parents", "둘 다")
    if spec["family_type"] == "고아":
        parents = "없음"
    p_age_at_birth = lambda: rng.randrange(20, 34)
    player_age = start_age(spec)
    fam = {"father": None, "mother": None, "siblings": []}
    home = player["home"]
    ft = spec["family_type"]
    if parents in ("둘 다", "아버지만"):
        f = make_npc(world, gender="male", age=player_age + p_age_at_birth(), family_type=ft,
                     role="아버지", location=home, surname=surname, importance=1)
        f["title"] = "아버지"
        fam["father"] = f["id"]
    if parents in ("둘 다", "어머니만"):
        m = make_npc(world, gender="female", age=player_age + p_age_at_birth() - 3, family_type=ft,
                     role="어머니", location=home, importance=1)
        m["title"] = "어머니"
        fam["mother"] = m["id"]
    n_sib = int(spec.get("siblings", 0)) if ft != "고아" else 0
    for i in range(clamp(n_sib, 0, 3)):
        g = rng.choice(["male", "female"])
        offset = rng.choice([-6, -4, -3, -2, 2, 3, 4, 5])
        sage = max(1, player_age + offset)
        s = make_npc(world, gender=g, age=sage, family_type=ft, role="형제", location=home,
                     surname=surname, importance=1)
        older = offset > 0
        if g == "male":
            s["title"] = "형" if older and player["gender"] == "male" else ("오라버니" if older else "남동생")
        else:
            s["title"] = "누이" if older and player["gender"] == "male" else ("언니" if older else "여동생")
        if not older:
            s["birth"] = player["birth"] + abs(offset) * calendar.DAYS_PER_YEAR
        fam["siblings"].append(s["id"])

    members = [x for x in [fam["father"], fam["mother"]] + fam["siblings"] if x]
    job = FAMILY_JOB.get(ft, "")
    for mid in members:
        member = world.characters[mid]
        member["family"] = {"of_player": member["title"]}
        if mid == fam["mother"]:
            member["occupation"] = "집안 살림을 꾸리는 아낙" if ft != "상인" else "가게 일을 거드는 안주인"
        elif mid == fam["father"]:
            member["occupation"] = job
        else:
            member["occupation"] = f"{ft} 집안의 자식"
        r1 = world.rel(player["id"], mid)
        r2 = world.rel(mid, player["id"])
        for r in (r1, r2):
            r.update({"met": True, "knows_name": True, "types": ["가족"]})
            r["trust"] = 40
            r["affection"] = 45
    player["family"] = fam


def _ensure_governor(world, region):
    """그 고을의 장관(태수·국상·윤)이 없으면 만든다. 역사 기록에 이름이 없는 장관은 게임이 지은 인물이다."""
    from engine import offices as OF
    kind = REGIONS[region]["kind"]
    pos = "guksang" if kind == "국" else "hanamyun" if region == "hanam" else "sambo" if region in ("gyeongjo", "jwapung", "upung") else "taesu"
    if OF.holder(world, pos, region):
        return
    if pos == "taesu" and any((c.get("office") or {}).get("where") == region and c["alive"] for c in world.characters.values()
                              if (c.get("office") or {}).get("pos") == "taesu"):
        return
    npc = make_npc(world, gender="male", age=world.rng.randrange(40, 62), family_type="명문", role="태수",
                   location=region, importance=2, status="고을의 장관")
    npc["accessible"] = False
    npc["source"] = "창작"
    npc["title"] = "장관"
    OF.appoint(world, npc["id"], pos, region, appointer="조정", quiet=True)
    npc["title"] = OF.title_of(npc)
    npc["occupation"] = npc["title"]


def generate_locals(world, region, home=False):
    """처음 가 보는 지역의 동네 사람들."""
    if region in world.generated_regions:
        return
    world.generated_regions.append(region)
    rng = world.rng
    ft_pool = ["농민", "농민", "상인", "군인", "호족"]
    roles = [("주막 주인", "상인"), ("상인", "상인"), ("현리", "명문")]
    if home:
        roles += [("이웃", "농민"), ("이웃", "농민"), ("친구", rng.choice(ft_pool)), ("친구", rng.choice(ft_pool)),
                  ("대장장이", "군인"), ("약초꾼", "농민")]
    _ensure_governor(world, region)
    for role, ft in roles:
        g = rng.choice(["male", "female"]) if role != "현리" else "male"
        age = rng.randrange(16, 55)
        if role == "친구":
            age = max(12, world.age_of(world.player_id) + rng.randrange(-2, 3))
        npc = make_npc(world, gender=g, age=age, family_type=ft, role=role, location=region,
                       importance=2)
        if home and role in ("이웃", "친구"):
            r1 = world.rel(world.player_id, npc["id"])
            r2 = world.rel(npc["id"], world.player_id)
            for r in (r1, r2):
                r.update({"met": True, "knows_name": True, "types": [role]})
                r["affection"] = rng.randrange(5, 30)
                r["trust"] = rng.randrange(5, 25)


def spawn_historical(world, figures=None):
    from engine import offices as office_engine
    for h in (figures if figures is not None else HISTORICAL_FIGURES):
        over = dict(h["appearance"])
        recorded = [k for k in over if k not in ("clothing",)]  # 기록에 있는 특징은 고치지 않는다
        age_184 = 184 - h["birth_year"]
        if "face_shape" not in over or "eyes" not in over:
            # 기록에 있는 특징만 덮어쓰고, 나머지는 게임이 정해 고정한다
            base = A.generate(world.rng, h["gender"], h["family_type"], age_184, world.used_signatures)
            base.pop("current", None)
            base.pop("history", None)
            base.update(over)
            if "impression" not in over:
                base["impression"] = A.impression_of(base)
            if age_184 < 15:
                base["beard"] = ""
            over = base
        app = over
        app["locked"] = recorded
        if age_184 >= 15:
            app.pop("child_set", None)
        else:
            A.enrich(app, world.rng, h["gender"], h["family_type"], age_184)  # 아이 모습만 맞춘다
        for k in ("gait", "hands", "laugh", "scent", "accessory"):
            if k not in recorded:
                app.pop(k, None)  # 역사 인물에게 무작위 세부를 붙이지 않는다 (기록과 어긋날 수 있음)
        clothing = app.pop("clothing", None) or A.clothing_for(h["family_type"], h["gender"])
        app["current"] = A.new_current(clothing)
        app["history"] = []
        ch = new_character(
            name=h["name"], courtesy=h["courtesy"], gender=h["gender"],
            birth=calendar.to_ord(h["birth_year"], 6, 1), origin=h["home"], home=h["home"],
            location=h["location"], family_type=h["family_type"], status=h["status"],
            occupation=h["occupation"], title=h["title"], attributes=dict(h["attributes"]),
            personality=dict(h["personality"]), traits=list(h["traits"]), speech=h["speech"],
            goals=list(h["goals"]), bio=h["bio"], historical=True, source=h["source"],
            accessible=h.get("accessible", True), importance=h.get("importance", 1), appearance=app,
            key=h["key"], birth_source=h["birth_source"], note=h.get("note", ""),
        )
        # 유비·관우·장비는 의병 모집 방이 붙은 뒤에야 저잣거리에서 마주칠 수 있다(연의 도원결의 전후).
        if h["key"] in ("liubei", "guanyu", "zhangfei"):
            ch["hidden_until"] = calendar.to_ord(184, 3, 5)
        world.add_character(ch)
        if h.get("office"):
            o = h["office"]
            office_engine.appoint(world, ch["id"], o["pos"], o["where"], appointer=o["appointer"],
                                  legal=o["legal"], note=o.get("note", ""), quiet=True)


def create_world(spec):
    validate(spec)
    world = World()
    world.immortal = bool(spec.get("immortal"))
    player = _make_player(world, spec)
    # 어린 시절은 태어난 해부터 시작한다. 가족은 184년 기준 나이로 만든 뒤 그대로 둔다.
    _make_family(world, player, spec)
    spawn_historical(world)
    generate_locals(world, player["home"], home=True)
    from data.historical import NEWS
    world.news = [dict(n) for n in NEWS if n["id"] == "mayuan"]
    world.add_chronicle(f"{REGIONS[player['home']]['province']} {REGIONS[player['home']]['name']}에서 태어났다.")
    from engine import looks
    looks.ensure_world(world)
    return world
