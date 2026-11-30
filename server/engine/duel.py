"""일기토 — 두 진영이 지켜보는 신성한 일대일.

플레이어가 정하는 것은 '나설지'까지다 (도발에 응한다/적장을 불러낸다/장수의 명을 기다린다/말린다).
일기토가 서면 싸우는 것은 주인공이다. 플레이어는 '이어서 본다'로 그 싸움을 지켜본다.
고비(적장이 떨어짐, 내가 몰림, 해 저묾)에서 무엇을 할지도 주인공이 스스로 정한다:
  타고난 성품(대담·도리·야망·잔혹·오만) + 싸우며 생긴 마음(상대가 버티면 마음에 들고, 비겁하면 업신여김)
  + 전부터의 사이(원한·옛 벗) + 처지(장수가 사로잡으라 했나, 공 욕심, 상처). 같은 사람도 상대와 판에 따라 다르게 한다.
변수: 양군의 북과 함성, 비겁하거나 너무 충직한 장수의 몰래 쏘는 화살, 장수의 징, 해 저묾.
글의 재료: 이름난 무기·말(분위기로), 땅·날씨·때, 솜씨 차이, 지침과 상처. 같은 문장을 두 번 쓰지 않는다.
"""

from data.regions import REGIONS
from engine import calendar, military as M
from engine.world import clamp, josa

ORD = calendar.to_ord
# 이름난 장수의 무기·말·풍모 (연의). 말은 그 시기에만
FAMOUS = {
    "guanyu": {"weapon": "청룡언월도", "kind": "언월도", "look": "대추빛 붉은 얼굴에 가슴까지 드리운 긴 수염, 녹색 전포",
               "aura": "봉황의 눈이 가늘게 떠지자 앞줄의 병사들이 저도 모르게 숨을 죽였다", "horse": [("적토마", ORD(200, 4, 1), ORD(219, 12, 30))]},
    "zhangfei": {"weapon": "장팔사모", "kind": "사모", "look": "고리눈에 범 수염이 사방으로 뻗친 검은 얼굴",
                 "aura": "그가 한 번 고함을 지르자 말들이 귀를 젖히고 뒷걸음질 쳤다"},
    "lvbu": {"weapon": "방천화극", "kind": "극", "look": "머리를 묶은 자금관에 꿩 깃 두 가닥, 붉은 비단 전포",
             "aura": "그가 화극을 비껴들자 맞은편 진의 깃발들이 바람도 없이 흔들렸다", "horse": [("적토마", ORD(189, 9, 1), ORD(198, 12, 30))]},
    "zhaoyun": {"weapon": "창", "kind": "창", "look": "흰 말에 은빛 갑옷, 맑은 얼굴의 장수",
                "aura": "흰 말이 달려 나오자 적진 한가운데에 길이 열리는 듯했다"},
    "machao": {"weapon": "창", "kind": "창", "look": "사자 머리 투구에 흰 전포, 옥 같은 얼굴",
               "aura": "서량의 기병들이 그의 이름을 부르며 창대로 방패를 두드렸다"},
    "huangzhong": {"weapon": "큰 칼과 활", "kind": "칼", "look": "흰 수염이 바람에 날리는 늙은 장수",
                   "aura": "늙었다고 얕보던 적병들이 그가 활시위를 당기는 소리에 고개를 숙였다"},
    "xuchu": {"weapon": "큰 칼", "kind": "칼", "look": "허리둘레가 열 아름은 될 듯한 거구",
              "aura": "그가 웃통을 벗어부치자 근육이 바윗덩이처럼 꿈틀거렸다"},
    "dianwei": {"weapon": "쌍철극", "kind": "극", "look": "검붉은 얼굴에 두 손에 하나씩 쇠극을 든 사내",
                "aura": "쇠극 두 자루가 맞부딪는 소리에 말들이 놀라 울었다"},
    "xiahoudun": {"weapon": "창", "kind": "창", "look": "칼자국 깊은 얼굴의 맹장",
                  "aura": "그는 한마디 말도 없이 창끝을 겨누었다. 그것이 더 무서웠다"},
    "zhangliao": {"weapon": "칼", "kind": "칼", "look": "날카로운 눈매의 장수",
                  "aura": "그의 이름이 들리자 적진의 아이 울음도 그친다는 말이 생각났다"},
    "huaxiong": {"weapon": "큰 칼", "kind": "칼", "look": "아홉 척 거구에 범의 몸, 이리의 허리를 한 서량의 장수",
                 "aura": "벌써 여러 장수를 베었다는 칼날에 피 냄새가 배어 있었다"},
    "yanliang": {"weapon": "큰 칼", "kind": "칼", "look": "하북 제일이라는 맹장", "aura": "하북 군사들이 그의 이름을 연호했다"},
    "wenchou": {"weapon": "창", "kind": "창", "look": "해치처럼 사나운 얼굴의 하북 장수", "aura": "하북 군사들의 함성이 땅을 울렸다"},
    "sunce": {"weapon": "창", "kind": "창", "look": "젊고 잘생긴 얼굴에 웃음을 띤 강동의 장수",
              "aura": "강동 군사들이 '소패왕!' 하고 외치며 창을 높이 들었다"},
    "taishici": {"weapon": "창과 짧은 극", "kind": "창", "look": "등에 짧은 극 두 자루를 꽂은 활 잘 쏘는 장수",
                 "aura": "그가 말 위에서 몸을 낮추자 그대로 화살 한 대가 되어 날아올 것 같았다"},
    "ganning": {"weapon": "칼", "kind": "칼", "look": "허리에 방울을 단 강적 출신의 장수",
                "aura": "말이 움직일 때마다 허리의 방울이 짤랑거렸다. 그 소리에 적병들이 움찔했다"},
    "weiyan": {"weapon": "큰 칼", "kind": "칼", "look": "붉은 얼굴에 거친 눈빛의 장수", "aura": "그는 대답 대신 칼등으로 제 투구를 두드렸다"},
    "pangde": {"weapon": "칼", "kind": "칼", "look": "서량에서 온 굳센 장수", "aura": "물러서지 않겠다는 얼굴이었다"},
    "sunjian": {"weapon": "고정도", "kind": "칼", "look": "붉은 두건을 쓴 강동의 호랑이", "aura": "붉은 두건이 바람에 펄럭이자 강동 군사들이 함성을 질렀다"},
    "liubei": {"weapon": "쌍고검", "kind": "칼", "look": "귀가 크고 팔이 긴 장수", "aura": "그는 칼을 뽑기 전에 먼저 상대의 얼굴을 오래 보았다"},
    "zhanghe": {"weapon": "창", "kind": "창", "look": "변화를 아는 하북의 장수", "aura": "그는 서두르지 않고 말을 천천히 몰았다"},
    "gongsunzan": {"weapon": "창", "kind": "창", "look": "흰 말을 탄 북방의 장수", "aura": "뒤에 늘어선 흰 말의 기병들이 일제히 창을 세웠다"},
    "zhoutai": {"weapon": "칼", "kind": "칼", "look": "온몸에 칼자국이 가득한 장수", "aura": "그 흉터 하나하나가 주인을 지켜 얻은 것이라 했다"},
    "huanggai": {"weapon": "쇠채찍", "kind": "채찍", "look": "늙었으나 굳센 강동의 장수", "aura": "쇠채찍이 허공을 가르는 소리가 낮게 울렸다"},
    "chengpu": {"weapon": "철척사모", "kind": "사모", "look": "강동의 늙은 장수", "aura": "손견 때부터 싸워 온 장수라는 말이 돌았다"},
}
HORSES_OTHER = {"liubei": [("적로", ORD(201, 1, 1), ORD(214, 12, 30))], "caocao": [("절영", ORD(184, 1, 1), ORD(197, 3, 1))]}

ORIGIN_WEAPON = {"서량": ("큰 칼", "칼"), "강동": ("창", "창"), "하북": ("창", "창"), "황건": ("쇠스랑 같은 창", "창")}

TAUNT_THEMES = [
    "겁쟁이라 비웃으며 아군 장수 가운데 나설 자가 없느냐고 외친다",
    "아군 주군의 이름을 들먹이며 욕보인다",
    "아군이 먹는 군량이 바닥났다고 비웃는다",
    "제 이름을 크게 밝히며 목을 내놓을 자를 부른다",
    "아군 장수들을 여인네에 빗대어 조롱한다",
    "지난 싸움에서 아군이 달아난 일을 들추어 웃는다",
    "아군의 출신(촌뜨기·도적 무리 등)을 깎아내린다",
    "창끝으로 아군 진영을 가리키며 하나씩 이름을 대어 부른다",
    "말 위에서 하품을 하며 상대할 만한 자가 없다고 빈정댄다",
    "아군 깃발을 가리키며 저 깃발을 오늘 꺾겠다고 큰소리친다",
]


def _p(world):
    return world.player


def weapon_of(world, ch):
    """(무기 이름, 종류). 글 속에서 부르기 좋은 짧은 이름으로 ('군에서 내준 낡은 창' → '낡은 창')."""
    if ch["id"] == world.player_id:
        from engine import arms
        a = arms.get(world)
        if not a:
            return ("창", "창")
        name = a["name"]
        if " " in name:
            words = name.split()
            name = " ".join(words[-2:]) if len(words) >= 2 and words[-2] in ("낡은", "허술한", "쓸", "잘", "이름난", "벼린") else words[-1]
            if "쓰던" in a["name"]:
                name = a["name"].split("쓰던")[-1].strip()
        return (name, a["kind"])
    f = FAMOUS.get(ch.get("key") or "")
    if f:
        return f["weapon"], f["kind"]
    for k, v in ORIGIN_WEAPON.items():
        if k in (ch.get("faction") or "") or k in (ch.get("title") or ""):
            return v
    return ("큰 칼", "칼") if ch["attributes"]["무력"] >= 75 and world.rng.random() < 0.5 else ("창", "창")


def horse_of(world, ch):
    for name, a, b in (FAMOUS.get(ch.get("key") or "", {}).get("horse") or []) + HORSES_OTHER.get(ch.get("key") or "", []):
        if a <= world.date <= b:
            return name
    return None


# ------------------------------------------------------------ 상황의 재료

def _place(world):
    p = _p(world)
    loc = (world.battle or {}).get("region") or p.get("location")
    desc = REGIONS.get(loc, {}).get("desc", "")
    season = calendar.season(world.date)
    if "강" in desc or "물" in desc or "나루" in desc:
        ground = "강가의 모래톱"
    elif any(k in desc for k in ("산", "고개", "험", "골짜기")):
        ground = "자갈 깔린 산비탈 아래 빈터"
    else:
        ground = "두 진 사이의 넓은 들판"
    sky = {"봄": "흙먼지 섞인 봄바람이 불었다", "여름": "후텁지근한 바람에 투구 속이 금세 땀으로 젖었다", "가을": "마른 풀이 바람에 누웠다",
           "겨울": "언 땅에 입김이 하얗게 흩어졌다"}.get(season, "바람이 불었다")
    if season == "여름" and world.rng.random() < 0.3:
        sky, ground = "간밤 비에 땅이 질척였다", ground.replace("넓은 들판", "질척이는 들판") + " 진창"
    if season == "겨울" and world.rng.random() < 0.3:
        sky = "눈발이 흩날렸다"
    when = ["아침 안개가 채 걷히지 않은 때", "해가 중천에 걸린 때", "해가 서쪽으로 기울 무렵", "해가 저물 무렵"][min(3, world.part)]
    return ground, sky, when


def _pick(world, key, pool):
    """같은 문장을 두 번 쓰지 않는다 (다 쓰면 그 갈래는 건너뛴다)."""
    D = world.duel
    used = D.setdefault("used", [])
    opts = [i for i in range(len(pool)) if f"{key}{i}" not in used]
    if not opts:
        return ""
    i = world.rng.choice(opts)
    used.append(f"{key}{i}")
    return pool[i]


# ------------------------------------------------------------ 도발과 일기토의 성립 (전투 중)

# 몸소 일기토에 나서지 않는 군주·모사 (연의에서 진 앞에 나와 칼을 맞대는 일이 없는 사람)
NO_DUEL = {"dongzhuo", "yuanshao", "yuanshu", "caocao", "liubiao", "liuzhang", "liubei", "sunquan", "hejin", "zhangjiao",
           "wangyun", "liuyan", "taoqian", "kongrong", "zhugeliang", "simayi", "zhouyu", "lusu", "xunyu", "guojia"}


def _champion(world, b):
    """적진에서 나설 장수: 무력이 가장 높은 장수 (없으면 None)."""
    cs = [c for c in world.characters.values() if c["alive"] and c.get("army") == b["id"] and world.age_of(c["id"]) >= 16]
    cmd = world.characters.get(b.get("commander"))
    if cmd and cmd["alive"] and cmd not in cs:
        cs.append(cmd)
    cs = [c for c in cs if c["attributes"]["무력"] >= 60 and c.get("key") not in NO_DUEL]
    return max(cs, key=lambda c: c["attributes"]["무력"]) if cs else None


def can_fight(world):
    rk = M.rank_of(world, world.player_id) or "병졸"
    return rk not in M.STAFF and (rk in M.OFFICER_RANKS or rk == "장수" or _p(world)["attributes"]["무력"] >= 70)


def maybe_enemy_challenge(world, a, b, facts):
    """싸움 머리에 적장이 진 앞에 나와 도발한다 (이름난 맹장·오만한 장수일수록)."""
    bt = world.battle
    if not bt or bt.get("challenge_done"):
        return False
    ch = _champion(world, b)
    if not ch:
        return False
    tr = ch["traits"]
    chance = 0.15 + (0.25 if any(t in tr for t in ("오만", "용맹", "전투광", "충동")) else 0) + (ch["attributes"]["무력"] - 70) / 100
    if world.rng.random() > clamp(chance, 0.05, 0.6):
        return False
    bt["challenge_done"] = True
    theme = world.rng.choice(TAUNT_THEMES)
    world.battle["challenge"] = {"by": "foe", "foe": ch["id"], "theme": theme}
    world.phase = "challenge"
    name = world.display_name(ch["id"])
    wpn, _ = weapon_of(world, ch)
    f = FAMOUS.get(ch.get("key") or "")
    facts.append(f"북소리가 그쳤다. 적진에서 장수 하나가 홀로 말을 몰아 두 진 사이로 나왔다. {name}, 손에 {josa(wpn, '을/를')} 비껴든 채였다."
                 + (f" {f['look']}. {f['aura']}." if f else ""))
    facts.append(f"[도발] {josa(name, '이/가')} 아군 진영을 향해 도발한다 — {theme}. "
                 f"(그 장수의 성품: {', '.join(tr) or '평범'}. 도발하는 말을 그 사람의 말투로 새로 지어 큰따옴표로 쓸 것. 늘 다르게)")
    facts.append("아군 진영이 술렁였다. 장수들이 서로 얼굴을 보았다.")
    return True


def challenge_option(world):
    """전투 중 주인공이 적장을 불러낼 수 있으면 그 선택지."""
    bt = world.battle
    if not bt or bt.get("challenge_done") or not can_fight(world):
        return None
    b = M.army(world, bt["b"])
    ch = _champion(world, b) if b else None
    if not ch or ch["id"] in bt.get("dueled", []):
        return None
    return ("bt_call", "진 앞으로 말을 몰고 나가 적장을 불러낸다")


def challenge_candidates(world):
    C = (world.battle or {}).get("challenge") or {}
    out = []
    if C.get("by") == "foe":
        if can_fight(world):
            out.append({"id": "ch_accept", "label": "말을 몰아 나가 도전에 응한다", "hint": "일기토. 목숨을 건다"})
        out.append({"id": "ch_shout", "label": "진 앞에서 맞받아 꾸짖는다", "hint": "말로 맞선다"})
        from engine import talents
        if M.rank_of(world, world.player_id) in M.STAFF or talents.gifted(world, "지력"):
            out.append({"id": "ch_advise", "label": "도발에 넘어가지 마시라 장수에게 아뢴다", "hint": "꾀. 기세는 꺾일 수 있다"})
        out.append({"id": "ch_wait", "label": "장수의 명을 기다린다", "hint": "누가 나갈지는 장수가 정한다"})
    else:
        out.append({"id": "ch_watch", "label": "이어서 본다", "hint": ""})
    return out


def challenge(world, aid):
    """도발에 어떻게 하느냐 (플레이어가 고름) → 일기토가 서거나, 말싸움으로 그치거나."""
    rng = world.rng
    bt = world.battle
    C = bt.get("challenge") or {}
    foe = world.characters.get(C.get("foe"))
    a, b = M.army(world, bt["a"]), M.army(world, bt["b"])
    cmd = world.characters.get(a.get("commander")) if a else None
    cn = world.display_name(cmd["id"]) if cmd and cmd["id"] != world.player_id else None
    fn = world.display_name(foe["id"]) if foe else "적장"
    facts = []
    world.phase = "battle"
    bt.pop("challenge", None)
    if not foe or not foe["alive"]:
        return {"scene_type": "battle", "facts": ["적장은 어느새 진 안으로 돌아가 있었다."], "timer": 15}
    if aid == "ch_call":  # 주인공이 불러냄 → 적장이 응할지
        return _call(world, foe, facts)
    if aid == "ch_accept":
        if cn and cmd and rng.random() < 0.25 and not any(t in cmd["traits"] for t in ("오만", "충동")):
            world.adjust(cmd["id"], world.player_id, trust=-6)
            facts.append(f"{josa(cn, '이/가')} 말렸으나 듣지 않았다. 군령을 어기고 진을 나섰다.")
        facts.append(f"당신이 말을 몰아 나가자 아군 진영에서 함성이 터졌다.")
        return start(world, foe, facts)
    if aid == "ch_shout":
        facts.append(f"[맞받는 말] 주인공이 진 앞에서 {fn}의 도발을 맞받아 꾸짖는다 "
                     f"(주인공의 성품: {', '.join(_p(world)['traits']) or '평범'}. 그 말을 새로 지어 큰따옴표로 쓸 것)")
        if any(t in foe["traits"] for t in ("오만", "충동", "용맹")) and can_fight(world) and rng.random() < 0.6:
            facts.append(f"{josa(fn, '이/가')} 얼굴이 시뻘개져 창끝을 곧장 당신에게 겨누었다. 물러설 수 없게 되었다.")
            return start(world, foe, facts)
        a["morale"] = clamp(a["morale"] + 4, 0, 100)
        facts.append("아군 병사들이 와아 하고 웃음 섞인 함성을 질렀다. 적장은 침을 뱉고 말머리를 돌렸다.")
        return {"scene_type": "battle", "facts": facts, "timer": 15}
    if aid == "ch_advise":
        ok = rng.random() < 0.4 + _p(world)["attributes"]["지력"] / 200
        if ok:
            a["morale"] = clamp(a["morale"] - 3, 0, 100)
            b["fatigue"] = b.get("fatigue", 0) + 10
            facts.append(f"'저것은 우리를 진 밖으로 끌어내려는 수작입니다.' {josa(cn or '장수', '은/는')} 고개를 끄덕이고 진을 굳게 지키게 했다. "
                         "적장은 한나절을 욕하다 지쳐 돌아갔다. 병사들은 분해했지만, 적의 기세도 한풀 꺾였다.")
            return {"scene_type": "battle", "facts": facts, "timer": 15}
        facts.append(f"말렸으나 {josa(cn or '장수', '은/는')} 듣지 않았다. '저런 놈에게 등을 보이란 말이냐!'")
        aid = "ch_wait"
    # 장수의 명을 기다림: 장수가 누군가를 내보낸다 (주인공이 가장 셀 수도 있다)
    ours = [c for c in world.characters.values() if c["alive"] and c.get("army") == a["id"] and c["id"] not in (world.player_id, a.get("commander"))
            and c["attributes"]["무력"] >= 65 and not M.is_staff(world, c["id"]) and c.get("key") not in NO_DUEL]
    best = max(ours, key=lambda c: c["attributes"]["무력"]) if ours else None
    me = _p(world)["attributes"]["무력"]
    if can_fight(world) and (not best or me >= best["attributes"]["무력"]) and rng.random() < 0.7:
        facts.append(f"{josa(cn or '장수', '이/가')} 좌우를 둘러보다 당신을 가리켰다. '네가 나가 저놈의 입을 다물게 하라.'")
        return start(world, foe, facts)
    if best:
        return _npc_duel(world, best, foe, a, b, facts)
    facts.append("아무도 나서지 않았다. 적장은 한참을 웃다 돌아갔고, 아군의 기세가 꺾였다.")
    a["morale"] = clamp(a["morale"] - 8, 0, 100)
    return {"scene_type": "battle", "facts": facts, "timer": 15}


def _call(world, foe, facts):
    """주인공이 적장을 불러낸다: 적장의 성품에 따라 응하거나, 진을 굳게 닫는다."""
    rng = world.rng
    fn = world.display_name(foe["id"])
    theme = rng.choice(TAUNT_THEMES)
    facts.append(f"당신은 홀로 진 앞으로 말을 몰고 나갔다. [도발] 주인공이 적진을 향해 {josa(fn, '을/를')} 불러낸다 — "
                 f"{theme.replace('아군', '적군')}. (주인공의 성품: {', '.join(_p(world)['traits']) or '평범'}. 그 말을 새로 지어 큰따옴표로 쓸 것. 늘 다르게)")
    tr = foe["traits"]
    from engine import renown
    my_name = max([d["tier"] for d in renown._deeds(world)] or [0])
    accept = 0.35 + (0.35 if any(t in tr for t in ("오만", "충동", "전투광", "용맹")) else 0) - (0.3 if "신중" in tr else 0) \
        + (foe["attributes"]["무력"] - _p(world)["attributes"]["무력"]) / 100 + my_name * 0.05
    world.battle["challenge_done"] = True
    if rng.random() < clamp(accept, 0.05, 0.9):
        facts.append(f"적진의 문이 열리고 {josa(fn, '이/가')} 말을 박차고 나왔다. 두 진에서 동시에 북소리가 일었다.")
        return start(world, foe, facts)
    a = M.army(world, world.battle["a"])
    a["morale"] = clamp(a["morale"] + 5, 0, 100)
    facts.append(f"{josa(fn, '은/는')} 끝내 나오지 않았다. 적진 위에서 욕설만 몇 마디 날아왔다. 아군 병사들이 적을 겁쟁이라 부르며 웃었다.")
    return {"scene_type": "battle", "facts": facts, "timer": 15}


def _npc_duel(world, ours, foe, a, b, facts):
    """아군의 다른 장수가 나가 싸운다 (주인공은 지켜본다)."""
    rng = world.rng
    on, fn = world.display_name(ours["id"]), world.display_name(foe["id"])
    gap = ours["attributes"]["무력"] - foe["attributes"]["무력"] + rng.randrange(-15, 16)
    facts.append(f"{josa(on, '이/가')} 말을 박차고 나갔다. 두 진의 북소리가 한꺼번에 울렸다.")
    if gap > 8:
        b["morale"] = clamp(b["morale"] - 15, 0, 100)
        a["morale"] = clamp(a["morale"] + 8, 0, 100)
        facts.append(f"열 합도 못 되어 {josa(fn, '이/가')} 말에서 떨어졌다. 아군 진영에서 땅이 울리는 함성이 일었다.")
        if not foe.get("historical") and rng.random() < 0.6:
            foe["alive"] = False
            foe["death_cause"] = f"일기토에서 {ours['name']}에게 죽음"
            foe["location"] = None
    elif gap < -8:
        a["morale"] = clamp(a["morale"] - 15, 0, 100)
        b["morale"] = clamp(b["morale"] + 8, 0, 100)
        facts.append(f"몇 합 만에 {josa(on, '이/가')} 밀려 피를 흘리며 돌아왔다. 적진에서 비웃음 섞인 함성이 터졌다.")
    else:
        facts.append("수십 합을 겨루었으나 승부가 나지 않았다. 해가 기울자 양쪽에서 징을 울려 두 장수를 불러들였다.")
    return {"scene_type": "battle", "facts": facts, "timer": 15}


# ------------------------------------------------------------ 일기토 (주인공이 싸우고, 플레이어는 지켜본다)

def start(world, foe, facts):
    if world.battle:
        world.battle.setdefault("dueled", []).append(foe["id"])  # 한 싸움에서 같은 적장과 두 번 겨루지 않는다
    world.duel = {"foe": foe["id"], "round": 0, "me": 100, "him": 100, "resp": 0, "foe_resp": 0, "hap": 0,
                  "from_battle": bool(world.battle), "used": [], "new": True}
    world.phase = "duel"
    return {"scene_type": "duel", "facts": facts + _opening(world, foe), "focus_npc": foe["id"]}


def _opening(world, foe):
    p = _p(world)
    ground, sky, when = _place(world)
    world.duel["ground"] = ground
    world.rel(p["id"], foe["id"])["knows_name"] = True  # 일기토는 서로 이름을 대고 시작한다
    fn = world.display_name(foe["id"])
    mw, _ = weapon_of(world, p)
    fw, _ = weapon_of(world, foe)
    fh = horse_of(world, foe)
    from engine.battle import mounted
    on_horse = mounted(world)
    out = [f"{when}, {ground}. {sky}."]
    f = FAMOUS.get(foe.get("key") or "")
    if f:
        out.append(f"{f['look']}. {josa(fn, '이/가')} {josa(fw, '을/를')} 비껴들고" + (f" {josa(fh, '을/를')} 몰아" if fh else "") + f" 나섰다. {f['aura']}.")
    else:
        out.append(f"{josa(fn, '은/는')} {josa(fw, '을/를')} 고쳐 쥐었다." + (f" 그가 탄 말은 {fh}였다." if fh else ""))
    out.append(f"당신은 {josa(mw, '을/를')} 쥐고 " + ("말 위에서" if on_horse else "땅을 딛고") + " 마주 섰다.")
    out.append("[통성명] 두 장수가 서로 이름을 대고 맞선다 (짧게, 각자의 말투로)")
    out.append(_pick(world, "drum", ["두 진의 북소리가 하나로 엉겨 들판을 덮었다. 병사들이 창대로 방패를 두드렸다.",
                                     "양쪽 군사들이 숨을 죽였다. 깃발 펄럭이는 소리만 들렸다.",
                                     "아군 진에서 누군가 당신의 이름을 외치자, 그 소리가 물결처럼 번졌다."]))
    known = world.rel(p["id"], foe["id"])
    if known.get("resentment", 0) >= 30:
        out.append(f"[마음] {josa(fn, '을/를')} 보자 오래 묵은 원한이 끓어올랐다.")
    return out


def candidates(world):
    return [{"id": "d_watch", "label": "이어서 본다", "hint": "일기토"}]


def _style(world, who):
    """싸우는 결: 거칠게 파고드는가, 막으며 틈을 보는가."""
    tr = who["traits"]
    bold = who["personality"]["대담"] + (20 if any(t in tr for t in ("용맹", "전투광", "오만", "충동")) else 0) - (20 if "신중" in tr else 0)
    return "rush" if bold >= 60 else "guard" if bold <= 40 else "even"


def watch(world):
    """한 대목(여러 합)이 지나간다. 고비에 이르면 주인공이 스스로 정한다."""
    rng = world.rng
    D = world.duel
    p = _p(world)
    foe = world.characters[D["foe"]]
    fn = world.display_name(foe["id"])
    from engine import arms
    from engine.battle import mounted
    facts = []
    D["round"] += 1
    n = rng.randrange(5, 12)
    D["hap"] += n
    ms, fs = _style(world, p), _style(world, foe)
    mine = p["attributes"]["무력"] + arms.bonus(world, mounted(world)) + rng.randrange(-10, 11) - (100 - D["me"]) / 8
    his = foe["attributes"]["무력"] + rng.randrange(-10, 11) - (100 - D["him"]) / 8
    if ms == "rush":
        mine += 3
    if fs == "rush":
        his += 3
    gap = mine - his
    hurt = 1.4 if "rush" in (ms, fs) else 1.0
    if gap >= 0:
        D["him"] -= int((8 + gap * 0.9) * hurt)
        D["me"] -= int(max(2, 6 - gap * 0.2) * hurt)
    else:
        D["me"] -= int((8 - gap * 0.9) * hurt)
        D["him"] -= int(max(2, 6 + gap * 0.2) * hurt)
    mw, mk = weapon_of(world, p)
    fw, fk = weapon_of(world, foe)
    ground = D.get("ground", "")
    band = "up" if gap > 12 else "down" if gap < -12 else "even"
    facts.append(f"어느덧 {D['hap']}합." if D["hap"] >= 10 else f"첫 {n}합.")
    if D["round"] == 1:
        facts.append({"rush": "당신은 늘 그렇듯 먼저 파고들었다. 막을 생각보다 칠 생각이 앞섰다.",
                      "guard": "당신은 서두르지 않았다. 받아 내고, 흘리고, 상대의 숨이 흐트러지기를 기다렸다.",
                      "even": "당신은 상대의 손을 재어 보듯 몇 합을 가볍게 주고받았다."}[ms])
    fwo, mwo = josa(fw, "을/를"), josa(mw, "을/를")
    UP = [f"당신의 {josa(mw, '이/가')} {fn}의 {fwo} 연거푸 쳐냈다. {fn}의 손목이 눈에 띄게 무거워졌다.",
          f"{fn}의 {josa(fw, '이/가')} 허공을 가를 때마다 당신은 반 걸음 먼저 비켜 있었다. 맞받아친 날이 {fn}의 어깨 갑옷을 스쳤다.",
          f"말머리를 바짝 붙이자 {fn}의 {josa(fw, '이/가')} 제 길이를 쓰지 못했다. {josa(fn, '이/가')} 처음으로 뒤로 물렸다.",
          f"내지른 {josa(mw, '이/가')} {fn}의 투구 장식을 날려 버렸다. 붉은 술이 흙바닥에 떨어졌다.",
          f"{josa(fn, '이/가')} 크게 휘두른 틈에 당신은 몸을 낮추어 옆구리를 노렸다. 갑옷 끈 몇 가닥이 끊어져 나갔다.",
          f"당신이 밀어붙일 때마다 {fn}의 말이 한 걸음씩 물러났다. 적진 앞줄이 술렁이는 것이 보였다."]
    DOWN = [f"{fn}의 {josa(fw, '은/는')} 무거웠다. 받아 낼 때마다 손아귀가 찢어질 듯 울렸다.",
            f"{josa(fn, '이/가')} 내리치는 {fwo} 간신히 흘렸지만, 다음 합은 막을 틈도 없이 들어왔다. 투구 끈이 끊어졌다.",
            f"당신은 밀렸다. 말이 저도 모르게 한 걸음씩 뒷걸음질 쳤다. {fn}의 눈이 웃고 있었다.",
            f"{fn}의 {josa(fw, '이/가')} 당신의 {mwo} 내리눌렀다. 자루가 삐걱이는 소리가 났다.",
            f"피할 곳을 찾을 틈도 없이 {fn}의 공세가 이어졌다. 어깨 갑옷 한 귀퉁이가 떨어져 나갔다.",
            f"당신의 일격은 번번이 {fn}의 {fw}에 막혔다. 한 수 위의 상대라는 것이 손끝으로 느껴졌다."]
    EVEN = [f"{josa(mw, '과/와')} {josa(fw, '이/가')} 맞부딪칠 때마다 불꽃이 튀었다. 누구도 한 걸음 물러서지 않았다.",
            "두 말이 서로 엇갈리며 원을 그렸다. 합이 오갈 때마다 흙먼지가 일어 둘의 모습을 가렸다가 다시 드러냈다.",
            f"{josa(fn, '은/는')} 쉽게 무너지는 상대가 아니었다. 당신도 그랬다. 땀이 눈으로 흘러 들어갔다.",
            f"서로의 무기가 엉겨 붙은 채 한참을 밀고 당겼다. 두 말이 콧김을 뿜으며 제자리를 맴돌았다.",
            f"{josa(fn, '이/가')} 내지르면 당신이 흘렸고, 당신이 치면 {josa(fn, '이/가')} 받아 냈다. 구경하던 병사들이 숨을 죽였다.",
            f"말을 물렸다가 다시 달려 맞부딪기를 몇 번. 그때마다 쇳소리가 들판 끝까지 울렸다."]
    if "진창" in ground:
        UP.append(f"진창에 {fn}의 말굽이 미끄러졌다. 그 한 박자를 당신은 놓치지 않았다.")
        DOWN.append("진흙이 말굽을 붙잡았다. 몸을 돌리는 것이 한 박자씩 늦었다.")
    if "강가" in ground:
        EVEN.append("말굽이 모래를 차 올릴 때마다 물보라가 함께 튀었다.")
    pool = {"up": UP, "down": DOWN, "even": EVEN}[band]
    line = _pick(world, band, pool) or _pick(world, "even", EVEN) or _pick(world, "up" if band != "up" else "down", UP if band != "up" else DOWN)
    if line:
        facts.append(line)
    if D["me"] <= 60 and not D.get("tired"):
        D["tired"] = True
        facts.append(_pick(world, "tired", ["숨이 턱에 닿았다. 팔이 제 것이 아닌 듯 무거웠다.", "등줄기로 식은땀이 흘렀다. 어깨의 상처에서 피가 배어 나왔다."]))
    if D["him"] <= 60 and not D.get("ftired"):
        D["ftired"] = True
        facts.append(_pick(world, "ftired", [f"{fn}의 숨소리가 거칠어졌다. 말도 지쳐 입에 거품을 물었다.", f"{fn}의 갑옷 이음매에서 피가 배어 나왔다."]))
    crowd = _pick(world, "crowd", ["아군 진영의 북소리가 빨라졌다.", f"적진에서 {fn}의 이름을 연호하는 소리가 들렸다.",
                                   "양쪽 병사들이 저도 모르게 한 걸음씩 다가서며 목을 뺐다.", "누군가 쥐고 있던 창을 떨어뜨리는 소리가 났다.",
                                   "아군 진에서 누군가 '한 번만 더!' 하고 소리쳤다.", "적진의 깃발들이 앞으로 기울었다가 다시 섰다.",
                                   "북 치는 군사의 팔이 멈추었다. 모두가 숨을 죽이고 있었다."])
    if crowd:
        facts.append(crowd)
    # 싸우며 생기는 마음
    if band == "even" or (D["him"] < 60 and band != "up"):
        D["resp"] += rng.randrange(6, 14)  # 버티는 상대가 마음에 든다
    if any(t in foe["traits"] for t in ("겁쟁이", "비겁")):
        D["resp"] -= 8
    if band == "even":
        D["foe_resp"] += rng.randrange(6, 14)
    # 변수
    ev = _variable(world, foe, facts)
    if ev:
        return ev
    if D["him"] <= 30:
        return _turn(world, "foe_down", facts)
    if D["me"] <= 30:
        return _turn(world, "me_down", facts)
    if D["hap"] >= 50 or (world.part >= 3 and D["hap"] >= 25):
        return _turn(world, "dusk", facts)
    return {"scene_type": "duel", "facts": facts, "focus_npc": foe["id"]}


def _variable(world, foe, facts):
    """몰래 쏘는 화살, 징."""
    rng = world.rng
    D = world.duel
    bt = world.battle
    if not bt or D.get("arrow_done"):
        return None
    a, b = M.army(world, bt["a"]), M.army(world, bt["b"])
    in_danger = "foe" if D["him"] <= 45 else "me" if D["me"] <= 45 else None
    if not in_danger or rng.random() > 0.18:
        return None
    side = b if in_danger == "foe" else a
    shooters = [c for c in world.characters.values() if c["alive"] and c.get("army") == side["id"] and c["id"] not in (world.player_id, foe["id"])
                and (any(t in c["traits"] for t in ("비겁", "간교", "겁쟁이")) or c["personality"]["충성"] >= 85)]
    if not shooters:
        return None
    s = rng.choice(shooters)
    D["arrow_done"] = True
    sn = world.display_name(s["id"])
    fn = world.display_name(foe["id"])  # 아군이 몰래 쏠 때 적장 이름 (없어서 NameError로 멈추던 것)
    loyal = s["personality"]["충성"] >= 85 and not any(t in s["traits"] for t in ("비겁", "간교"))
    why = "제 장수가 쓰러지는 것을 차마 보지 못한" if loyal else "공을 가로채려는"
    if in_danger == "foe":
        hit = rng.random() < 0.5
        facts.append(f"그때 적진에서 화살 한 대가 날아왔다. {why} {josa(sn, '이/가')} 몰래 시위를 당긴 것이었다. "
                     + ("화살이 당신의 팔뚝에 박혔다." if hit else "화살은 당신의 투구를 스치고 지나갔다."))
        if hit:
            D["me"] -= 20
        a["morale"] = clamp(a["morale"] + 6, 0, 100)
        facts.append("아군 진영에서 분노의 고함이 터졌다. '일대일에 활을 쏘다니!' 적진 쪽에서도 웅성거림이 일었다.")
        D["resp"] -= 5
        world.adjust(world.player_id, s["id"], resentment=25)
    else:
        facts.append(f"아군 진에서 화살 한 대가 날아가 {fn}의 말 엉덩이에 박혔다. {why} {josa(sn, '이/가')} 쏜 것이었다. "
                     f"말이 날뛰며 {josa(fn, '이/가')} 크게 휘청였다.")
        D["him"] -= 15
        b["morale"] = clamp(b["morale"] + 6, 0, 100)
        facts.append("적진에서 '비겁한 놈들!' 하는 고함이 쏟아졌다. 당신의 얼굴이 화끈 달아올랐다.")
        D["resp"] += 6
    return None


def _decide(world, situ):
    """고비에서 주인공이 스스로 정한다. (행동, 마음을 비치는 한 줄)"""
    rng = world.rng
    D = world.duel
    p = _p(world)
    foe = world.characters[D["foe"]]
    pe, tr = p["personality"], p["traits"]
    resp = D["resp"]
    grudge = world.rel(p["id"], foe["id"]).get("resentment", 0) >= 30
    cruel = any(t in tr for t in ("잔혹", "피에 굶주림"))
    proud = "오만" in tr
    a = M.army(world, (world.battle or {}).get("a")) if world.battle else None
    chief = world.characters.get(a.get("commander")) if a and a.get("commander") and a["commander"] != p["id"] else None
    wants_alive = bool(chief and any(t in chief["traits"] for t in ("인재애", "인덕", "명철")) and foe.get("historical"))
    if situ == "foe_down":
        w = {"kill": 1.0 + pe["대담"] / 60 + pe["야망"] / 70 + (1.5 if cruel else 0) + (2.5 if grudge else 0) - resp / 35 - pe["도덕"] / 90,
             "capture": 0.8 + (1.2 if wants_alive else 0) + (0.6 if foe.get("historical") else 0) + resp / 70 + pe["도덕"] / 160,
             "spare": (0.2 + resp / 28 + pe["도덕"] / 150 - pe["야망"] / 160) if resp >= 25 and not grudge else 0,
             "rise": (0.1 + resp / 45 + (0.8 if proud else 0)) if resp >= 15 and not grudge and not D.get("rose") else 0}
    elif situ == "me_down":
        w = {"fight": 0.6 + pe["대담"] / 50 + (1.0 if proud else 0) + (1.0 if grudge else 0),
             "flee": 0.5 + (100 - pe["대담"]) / 60 + (0.8 if "신중" in tr else 0)}
    else:  # dusk
        w = {"part_name": 0.3 + resp / 25 + D["foe_resp"] / 40, "part": 1.0}
    keys = [k for k, v in w.items() if v > 0]
    tot = sum(w[k] for k in keys)
    r = rng.random() * tot
    for k in keys:
        r -= w[k]
        if r <= 0:
            break
    why = {"kill": "망설일 까닭이 없었다." if not grudge else "이날을 얼마나 기다렸던가.",
           "capture": "죽이기에는 아까운 사람이라는 생각이 스쳤다." if not wants_alive else "장수가 이런 사람을 아낀다는 것을 알고 있었다.",
           "spare": "이렇게 버티는 사내는 오랜만이었다. 이상하게 창끝을 내리지 못했다.",
           "rise": "쓰러진 사람을 찌르는 것은 장수가 할 일이 아니었다.",
           "fight": "여기서 물러나면 다시는 고개를 들 수 없을 것이었다.",
           "flee": "살아야 다음이 있었다.",
           "part_name": "이런 상대를 만난 것이 반가웠다.",
           "part": "날이 저물어 더는 겨룰 수 없었다."}[k]
    return k, why


def _turn(world, situ, facts):
    D = world.duel
    p = _p(world)
    foe = world.characters[D["foe"]]
    fn = world.display_name(foe["id"])
    from engine import battle as B
    k, why = _decide(world, situ)
    if situ == "foe_down":
        facts.append(f"{josa(fn, '이/가')} 말에서 떨어져 흙바닥을 굴렀다. 무기를 더듬어 쥐며 무릎을 세우려 했다.")
        facts.append(f"[마음] {why}")
        if k == "kill":
            facts.append(f"당신은 일어설 틈을 주지 않았다.")
            return B._duel_win(world, facts)
        if k == "capture":
            facts.append(f"창끝을 {fn}의 목에 대고, 달려온 군사들에게 묶으라 일렀다.")
            return B._duel_win(world, facts, capture=True)
        if k == "rise":
            facts.append(f"당신은 말 위에서 기다렸다. {josa(fn, '이/가')} 무기를 주워 들고 다시 말에 오를 때까지. 두 진에서 낮은 탄성이 흘렀다.")
            D["him"] = 45
            D["rose"] = True  # 한 번은 기다려 준다. 두 번은 없다
            D["resp"] += 10
            D["foe_resp"] += 25
            return {"scene_type": "duel", "facts": facts, "focus_npc": foe["id"]}
        return _part(world, facts, named=True, spared=True)
    if situ == "me_down" and D["me"] <= 0:
        # 끝내 무너졌다: 적장이 목을 거두느냐, 살려 보내느냐는 그 사람의 몫이다
        facts.append(f"{fn}의 {weapon_of(world, foe)[0]}이 당신의 가슴팍을 갈랐다. 당신은 땅에 떨어졌다.")
        if D["foe_resp"] < 30 and foe["personality"]["도덕"] < 60 and world.rng.random() < 0.6:
            p["alive"] = False
            p["death_cause"] = f"{josa(foe['name'], '과/와')}의 일기토에서 전사"
            world.phase = "dead"
            world.duel = None
            world.battle = None
            world.log_event("death", [p["id"], foe["id"]], [f"플레이어가 {{p:{foe['id']}|과/와}}의 일기토에서 죽었다"], cause="일기토")
            return {"scene_type": "death", "facts": facts + [f"마지막으로 본 것은 내려오는 {weapon_of(world, foe)[0]}의 날이었다."]}
        facts.append(f"{josa(fn, '은/는')} 내리치지 않았다. 아군 병사들이 달려 나와 당신을 끌어 갔다.")
        return B._duel_back(world, facts)
    if situ == "me_down":
        facts.append("말이 앞발을 꺾었다. 당신은 안장에서 미끄러지며 겨우 몸을 가누었다. 피가 눈으로 흘러들었다.")
        facts.append(f"[마음] {why}")
        if k == "fight":
            gong = _gong(world, facts)
            if gong:
                return gong
            if D["me"] > 10 and not D.get("grit"):
                D["grit"] = True
                D["me"] += 15  # 이를 악문 버팀 (한 번뿐)
                facts.append("당신은 이를 악물고 다시 무기를 들었다.")
                return {"scene_type": "duel", "facts": facts, "focus_npc": foe["id"]}
            facts.append("다시 무기를 들려 했으나 팔이 올라가지 않았다. 마음보다 몸이 먼저 무너지고 있었다.")
        if D["foe_resp"] >= 30 and foe["personality"]["도덕"] >= 55:
            facts.append(f"{josa(fn, '은/는')} 내리치려던 무기를 거두었다. '오늘은 여기까지 하자. 그 목은 다음에 받으마.'")
            return _part(world, facts, named=True)
        return B._duel_back(world, facts + ["당신은 말머리를 돌렸다. 아군 병사들이 달려 나와 당신을 둘러쌌다."])
    # dusk
    facts.append("해가 산마루에 걸렸다. 두 진에서 징이 울렸다.")
    facts.append(f"[마음] {why}")
    return _part(world, facts, named=(k == "part_name"))


def _gong(world, facts):
    """장수가 제 장수(주인공)가 위태로우면 징을 쳐 불러들인다."""
    bt = world.battle
    if not bt:
        return None
    a = M.army(world, bt["a"])
    chief = world.characters.get(a.get("commander")) if a else None
    if chief and chief["id"] != world.player_id and world.rng.random() < 0.4:
        facts.append(f"그때 아군 진에서 징이 울렸다. {josa(world.display_name(chief['id']), '이/가')} 당신을 불러들이는 소리였다.")
        from engine import battle as B
        return B._duel_back(world, facts)
    return None


def _part(world, facts, named=False, spared=False):
    """승부 없이 갈라짐. 서로 이름을 물었다면 맞수가 된다."""
    from engine import battle as B, bonds
    D = world.duel
    foe = world.characters[D["foe"]]
    fn = world.display_name(foe["id"])
    if named:
        world.rel(world.player_id, foe["id"])["knows_name"] = True
        r = world.rel(world.player_id, foe["id"])
        if "맞수" not in r["types"]:
            r["types"].append("맞수")
        world.adjust(foe["id"], world.player_id, respect=20 + (15 if spared else 0), affection=5 + (10 if spared else 0))
        bonds.add(world, foe["id"], "rival", f"일기토에서 {D['hap']}합을 겨루고 서로 이름을 물었다", good=True)
        facts.append(f"[통성명] {josa(fn, '이/가')} 말머리를 돌리기 전에 당신의 이름을 다시 물었다. 다음을 기약하는 말이 오갔다 (짧게)."
                     + (" 살려 보낸 것을 그는 잊지 않을 얼굴이었다." if spared else ""))
        world.add_chronicle(f"일기토에서 {josa(foe['name'], '과/와')} {D['hap']}합을 겨루고 서로 이름을 물었다.")
    return B._duel_back(world, facts)
