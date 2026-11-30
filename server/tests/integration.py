"""10단계: 통합 시험 (기획서의 필수 시험 12개 + 무작위 플레이).

실행:  python -X utf8 삼국지게임/server/tests/integration.py          (빠른 판, 몇 분)
       python -X utf8 삼국지게임/server/tests/integration.py --long   (200년 관도까지 역사 전체)

안전: 저장(saves/)과 설정(config/)을 임시 폴더로 돌려서 돌린다. 사용자의 자동 저장과 API 키를 건드리지 않고,
AI도 부르지 않는다(키가 없는 것처럼 돌림).
"""

import os
import random
import shutil
import sys
import tempfile
import time
import traceback

SERVER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SERVER)
os.chdir(SERVER)

import settings  # noqa: E402

SANDBOX = tempfile.mkdtemp(prefix="samguk_test_")
_real_load = settings.load_settings


def _load():
    s = dict(_real_load())
    s["api_key"] = ""
    return s


settings.load_settings = _load
settings.CONFIG_DIR = os.path.join(SANDBOX, "config")
settings.USAGE_PATH = os.path.join(SANDBOX, "config", "usage.json")
settings.SETTINGS_PATH = os.path.join(SANDBOX, "config", "settings.json")
import save  # noqa: E402

save.SAVE_DIR = os.path.join(SANDBOX, "saves")
os.makedirs(save.SAVE_DIR, exist_ok=True)

import game as G  # noqa: E402
from engine import afterlife, battle, calendar, childhood, crime, death, integrity, intrigue, javaquiz, life  # noqa: E402
from engine import military as M  # noqa: E402
from engine import simulation  # noqa: E402
from engine.creation import create_world  # noqa: E402
from engine.history import K  # noqa: E402

D = calendar.to_ord
RESULTS = []
LONG = "--long" in sys.argv


def spec(region="takgun", family="농민", age=20, immortal=True, seed_name="시험"):
    return {"surname": "왕", "given": seed_name[:2], "gender": "male", "region": region, "family_type": family,
            "dev_start_age": age,"attributes": {"통솔": 50, "무력": 60, "지력": 50, "정치": 40, "매력": 50},
            "traits": [], "personality": {}, "immortal": immortal}


def new_world(region="takgun", **kw):
    w = create_world(spec(region, **kw))
    childhood.start(w)
    childhood.finish(w)
    return w


def run_until(w, target, revive=True):
    """시간을 흘린다. 멈추는 일(소식·방문·싸움)은 넘기고, 시험을 이어 가려고 주인공이 죽으면 되살린다."""
    while w.date < target:
        simulation.pass_days(w, min(30, target - w.date))
        w.flags.pop("breaking", None)
        w.visit = None
        w.pending_battle = w.pending_siege = w.pending_sack = None
        if w.phase not in ("world", "dead"):
            w.captive = None
            w.phase = "world"
        if revive and (w.phase == "dead" or not w.player["alive"]):
            p = w.player
            p["alive"], p["death_cause"], p["health"], w.phase = True, None, 80, "world"
            p.pop("death", None)
            p["location"] = p.get("location") or p.get("home")


def test(name):
    def deco(f):
        def run():
            t0 = time.time()
            try:
                detail = f() or ""
                RESULTS.append((name, True, detail, time.time() - t0))
            except AssertionError as e:
                RESULTS.append((name, False, f"확인 실패: {e}", time.time() - t0))
            except Exception:  # noqa: BLE001
                RESULTS.append((name, False, "오류: " + traceback.format_exc(limit=4), time.time() - t0))
        run.__name__ = f.__name__
        return run
    return deco


# 여러 시험이 같이 쓰는 세계 (190년까지)
SHARED = {}


def world190():
    if "w190" not in SHARED:
        w = new_world("hanam")
        run_until(w, D(190, 6, 1))
        # 장면을 보이지 않고 여섯 해를 흘렸으니, 그동안 쌓인 '본 일'은 지난 일이다 (첫 장면에 184년 소식이 쏟아지던 것)
        w.witnessed = []
        SHARED["w190"] = w
    return SHARED["w190"]


# ------------------------------------------------------------ 1. 관직
@test("1. 관직")
def t_office():
    w = world190()
    errs = [x for x in integrity.check_world(w) if x[1] == "관직" and x[0] == "오류"]
    assert not errs, errs[:3]
    emp = [c for c in w.characters.values() if c["alive"] and (c.get("office") or {}).get("pos") == "emperor"]
    assert [c.get("key") for c in emp] == ["liuxie"], [c["name"] for c in emp]
    dz = K(w, "dongzhuo")
    assert dz["office"]["pos"] in ("sangguk", "taesa"), dz.get("office")
    assert K(w, "yuanshao")["office"]["where"] in ("balhae", "천하"), K(w, "yuanshao")["office"]
    return f"190년: 천자 {emp[0]['name']}, 동탁 {dz['office']['pos']}, 겹치는 자리 없음"


# ------------------------------------------------------------ 2. 역사 사건
@test("2. 역사 사건")
def t_history():
    w = world190()
    f = w.history["fired"]
    need = ["uprising", "taoyuan", "lingdi_death", "hejin_death", "dongzhuo_luoyang", "deposition", "coalition", "changan_move"]
    miss = [e for e in need if e not in f]
    assert not miss, miss
    order = [f.index(e) for e in need]
    assert order == sorted(order), "차례가 뒤바뀜"
    detail = f"190년까지 {len(f)}개"
    if LONG:
        w2 = new_world("hanam")
        run_until(w2, D(221, 1, 1))
        for e in ("lianhuan", "warlords", "fengtianzi", "baimenlou", "guandu", "wuchao", "yuanshao_death", "ye_fall", "sangu",
                  "changban", "chibi", "chengdu", "hefei", "dingjunshan", "jingzhou_lost", "caocao_death", "han_end"):
            assert e in w2.history["fired"], e
        assert not [n for n in w2.news if n["id"].startswith("ai_") and n["date"] < D(221, 1, 1)], "역사대로 가는데 221년 전에 연출가가 끼어듦"
        emp = [c["name"] for c in w2.characters.values() if c["alive"] and (c.get("office") or {}).get("pos") == "emperor"]
        assert emp == ["조비"], emp
        detail += f", 220년까지 {len(w2.history['fired'])}개 (관도·적벽·정군산·한의 끝까지, 그 사이 연출가는 끼어들지 않음, 천자는 조비)"
        SHARED["w201"] = w2
    return detail


# ------------------------------------------------------------ 3. 불사 모드
@test("3. 불사 모드")
def t_immortal():
    out = []
    for imm in (True, False):
        w = new_world("takgun", immortal=imm)
        # 운에 따라 가끔 '아무도 늙어 죽지 않음'으로 실패하던 것: 난수를 고정해 늘 같은 결과가 나오게 한다
        w.rng = random.Random(20261130)
        for c in w.characters.values():
            if not c.get("historical") and c["id"] != w.player_id and c["alive"]:
                c["birth"] = min(c["birth"], D(115, 1, 1))  # 모두 일흔 살로 만든다
        run_until(w, D(191, 1, 1))  # 일곱 해 (다섯 해로는 노인이 적은 판에서 가끔 0명이 나왔다)
        old = [c for c in w.characters.values() if not c["alive"] and "늙고" in (c.get("death_cause") or "")]
        natural = [c for c in w.characters.values() if not c["alive"] and not c.get("historical")
                   and any(k in (c.get("death_cause") or "") for k in ("늙고", "병", "세상을 떠났다"))]
        out.append((len(old), len(natural)))
        if imm:
            assert not old, f"불사 모드인데 늙어 죽은 사람 {len(old)}명"
    assert out[1][1] > 0, "불사 모드가 아닌데 일흔 노인이 일곱 해 동안 아무도 늙거나 병들어 죽지 않음"
    return f"일흔 노인들을 일곱 해 돌림: 불사 모드 늙어 죽음 0명 / 보통 늙어 죽음 {out[1][0]}명·병까지 {out[1][1]}명"


# ------------------------------------------------------------ 4. 정보 비대칭
@test("4. 정보 비대칭")
def t_asym():
    w = world190()
    g = G.Game()
    g.world = w
    g.current = {"narration": "", "choices": [], "scene_type": "routine"}
    import json
    blob = json.dumps(g.view(), ensure_ascii=False) + json.dumps(g.household(), ensure_ascii=False) + json.dumps(g.chronicle(), ensure_ascii=False)
    assert "[진실]" not in blob, "화면 자료에 비밀 기록이 샘"
    secret = [e for e in w.events if e.get("visibility") == "secret"]
    leaked = [e for e in secret if len(e["facts"][0]) > 25 and e["facts"][0] in blob]
    assert not leaked, leaked[:2]
    assert g.afterlife() == {"locked": True}, "살아 있는데 사후 진실이 열림"
    strangers = [c for c in w.characters.values() if c["alive"] and c["id"] != w.player_id and not w.rel(w.player_id, c["id"])["knows_name"]
                 and not c.get("family", {}).get("of_player")]
    hidden = sum(1 for c in strangers if w.display_name(c["id"]) != c["name"])
    assert hidden == len(strangers), "모르는 사람의 이름이 드러남"
    for k in ("attributes", "personality"):
        assert f'"{k}"' not in json.dumps(g.view(), ensure_ascii=False), f"숨은 수치({k})가 화면 자료에 있음"
    return f"비밀 기록 {len(secret)}개 새지 않음, 모르는 사람 {len(strangers)}명 이름 숨김, 숨은 수치 비공개, 사후 진실 잠김"


# ------------------------------------------------------------ 5. 사후 진실
@test("5. 사후 진실")
def t_truth():
    w = new_world("jinryu", age=25, immortal=False)
    run_until(w, D(184, 3, 1))
    p = w.player
    p["attributes"]["무력"] = 100
    npcs = [c for c in w.present_npcs() if not c.get("family", {}).get("of_player") and not c.get("historical")
            and w.age_of(c["id"]) >= 18 and not c.get("office")]
    assert len(npcs) >= 3, "주변 사람이 모자람"
    A, C = npcs[0], npcs[1]
    for c in (A, C):
        c["attributes"]["무력"] = 10
    crime._do_violence(w, A, "ambush", kill=True)
    seq = iter([0.01, 0.99])
    orig = w.rng.random
    w.rng.random = lambda: next(seq, orig())
    intrigue.accuse(w, C["id"], True)
    w.rng.random = orig
    # 식구가 어린 시절에 모두 세상을 떠났을 수도 있다 (그때는 이웃 하나로 대신)
    kin = next((c for c in w.characters.values() if c.get("family", {}).get("of_player") and c["alive"]), None) or npcs[2]
    simulation._die(w, kin, "늙고 병들어 세상을 떠났다")
    run_until(w, w.date + 3)
    life.player_dies(w, "병을 이기지 못하고 세상을 떠났다")
    r = afterlife.reveal(w)
    a = death.truth_of(w, A["id"])
    assert a["plot"] and any("당신" in t for t in a["truth"]), a
    ct = death.truth_of(w, C["id"])
    assert C["alive"] or any("거짓" in t for t in ct["truth"]), ct
    kt = death.truth_of(w, kin["id"])
    assert kt["truth"] == ["숨은 손은 없었다. 알려진 그대로였다."], kt
    assert r["bio"] and r["death"], "열전·죽음이 비어 있음"
    return "살해의 진범·거짓 고발이 드러나고, 병사한 식구에게는 음모를 지어내지 않음"


# ------------------------------------------------------------ 6·7. 외모 일관성·다양성
@test("6. 외모 일관성")
def t_looks_same():
    w = new_world("takgun")
    run_until(w, D(184, 3, 1))
    core = ("face_shape", "eyes", "eyebrows", "nose", "lips", "hair_color", "height", "marks")
    snap = {cid: {k: str(c["appearance"].get(k)) for k in core} for cid, c in w.characters.items() if c["alive"] and c.get("appearance")}
    run_until(w, D(185, 3, 1))
    changed = [w.characters[cid]["name"] for cid, s in snap.items() if w.characters[cid]["alive"]
               and {k: str(w.characters[cid]["appearance"].get(k)) for k in core} != s]
    # 흉터·흰머리처럼 세월이 바꾸는 것은 있을 수 있다. 얼굴의 뼈대(얼굴형·눈·코)는 바뀌면 안 된다
    bone = [cid for cid, s in snap.items() if w.characters[cid]["alive"] and any(
        str(w.characters[cid]["appearance"].get(k)) != s[k] for k in ("face_shape", "eyes", "nose"))]
    assert not bone, [w.characters[c]["name"] for c in bone[:5]]
    from engine import looks
    zr = K(w, "zhangrang")  # 환관 장양: 수염이 없다
    issues = looks.check_text(w, f"{w.display_name(zr['id'])}가 긴 수염을 쓰다듬으며 웃었다.", [zr["id"]])
    assert issues, "수염 없는 환관에게 '수염을 쓰다듬'을 써도 잡아내지 못함"
    return f"한 해 동안 {len(snap)}명의 얼굴 뼈대 그대로 (세월로 바뀐 세부 {len(changed)}명), 어긋난 서술 잡아냄"


@test("7. 외모 다양성")
def t_looks_diverse():
    w = world190()
    women = [c for c in w.characters.values() if c["gender"] == "female" and c.get("appearance", {}).get("eyes")]
    sigs = {(c["appearance"].get("face_shape"), c["appearance"].get("eyes"), c["appearance"].get("nose"), c["appearance"].get("lips"))
            for c in women}
    ratio = len(sigs) / max(1, len(women))
    assert len(women) >= 10 and ratio >= 0.9, f"여성 {len(women)}명 중 다른 얼굴 {len(sigs)}"
    hist = [c for c in w.characters.values() if c.get("historical") and c["gender"] == "female"]
    return f"여성 {len(women)}명 중 얼굴이 다른 사람 {len(sigs)}명 ({ratio:.0%}), 여성 역사 인물 {len(hist)}명"


# ------------------------------------------------------------ 8. 자율 NPC
@test("8. 자율 NPC")
def t_npc():
    w = new_world("yeongcheon")
    run_until(w, D(184, 3, 1))
    locs = {cid: c.get("location") for cid, c in w.characters.items()}
    n0 = len(w.events)
    run_until(w, D(185, 3, 1))
    kinds = {}
    for e in w.events[n0:]:
        kinds[e["type"]] = kinds.get(e["type"], 0) + 1
    moved = sum(1 for cid, l in locs.items() if w.characters[cid]["alive"] and w.characters[cid].get("location") not in (l, None))
    for k in ("friendship", "travel"):
        assert kinds.get(k), f"한 해 동안 '{k}' 일이 하나도 없음"
    assert moved > 0, "아무도 움직이지 않음"
    dead_actors = [e for e in w.events[n0:] if e["type"] in ("friendship", "travel", "theft")
                   and any(not w.characters[x]["alive"] and (w.characters[x].get("death") or {}).get("date", 10 ** 9) < e["date"]
                           for x in e["participants"] if x in w.characters)]
    assert not dead_actors, f"죽은 사람이 움직임: {dead_actors[:2]}"
    top = sorted(kinds.items(), key=lambda x: -x[1])[:6]
    return f"한 해에 NPC 사건 {sum(kinds.values())}개 ({top}), 자리를 옮긴 사람 {moved}명, 죽은 사람은 움직이지 않음"


# ------------------------------------------------------------ 9. 저장
@test("9. 저장")
def t_save():
    w = world190()
    g = G.Game()
    g.world = w
    g.current = {"narration": "시험", "choices": [{"id": "rest", "text": "쉰다"}], "scene_type": "routine"}
    save.save_game(g, "1")
    g2 = G.Game()
    save.load_game(g2, "1")
    w2 = g2.world
    import json
    for k in ("characters", "relationships", "armies", "history", "flags", "appointments"):
        a = json.dumps(getattr(w, k), sort_keys=True, ensure_ascii=False, default=str)
        b = json.dumps(getattr(w2, k), sort_keys=True, ensure_ascii=False, default=str)
        assert a == b, f"{k}가 저장·불러오기 뒤에 달라짐"
    # 같은 세계에서 같은 날수를 흘리면 똑같이 흘러가야 한다 (난수 상태까지 저장)
    save.save_game(g, "2")
    g3 = G.Game()
    save.load_game(g3, "2")
    simulation.pass_days(g2.world, 20)
    simulation.pass_days(g3.world, 20)
    assert len(g2.world.events) == len(g3.world.events), "불러온 두 세계가 다르게 흘러감"
    probs = [x for x in integrity.check_world(w2) if x[0] == "오류"]
    assert not probs, probs[:3]
    size = os.path.getsize(os.path.join(save.SAVE_DIR, "1.db"))
    return f"모든 자료가 같고, 불러온 뒤 똑같이 흘러감, 무결성 오류 0, 파일 {size // 1024}KB"


# ------------------------------------------------------------ 10·11. 선택지, 긴급 선택 (+ 무작위 플레이)
def random_play(seed, region, family, turns, world=None):
    """화면에서 아무거나 고르듯 Game을 돌린다. 반환: (선택지 수 위반, 본 장면 종류, 가장 적었던 돈, Game)"""
    r = random.Random(seed)
    g = G.Game()
    if world is not None:
        from engine import actions
        g.world = world
        world.phase = "world"
        g._present({"scene_type": "routine", "facts": ["시험을 시작한다."]}, actions.candidates(world), None)
    else:
        g.new_game(spec(region, family=family, immortal=False, seed_name="무작"))
    bad, kinds, minw = [], set(), 0
    for i in range(turns):
        w = g.world
        if w.phase == "dead":
            break
        if w.phase == "quiz":
            kinds.add("quiz")
            qs = w.flags["quiz"]["questions"]
            g.answer_quiz([("1" if q["kind"] in ("output", "code") else ["x"] * q.get("blanks", 1)) for q in qs])
            continue
        ch = g.current["choices"]
        if not (1 <= len(ch) <= 5):
            bad.append((w.phase, len(ch)))
        kinds.add(g.current.get("scene_type"))
        if g.current.get("timer") and r.random() < 0.3:
            g.choose(-1)  # 시간이 다 됨
        else:
            g.choose(r.randrange(len(ch)))
        minw = min(minw, w.player.get("wealth", 0))
    return bad, kinds, minw, g


@test("10. 선택지 (무작위 플레이)")
def t_choices():
    total, seen, ends = 0, set(), []
    for seed, (region, fam) in enumerate([("takgun", "농민"), ("jinryu", "호족"), ("yeongcheon", "명문"), ("namyang", "고아"),
                                          ("ogun", "상인"), ("anmun", "군인")]):
        bad, kinds, minw, g = random_play(seed, region, fam, 120 if not LONG else 300)
        assert not bad, f"선택지 수가 1~5를 벗어남: {bad[:3]}"
        total += 1
        seen |= kinds
        ends.append(f"{fam}:{calendar.format_date(g.world.date, False).split('(')[-1].rstrip(')')}{'†' if g.world.phase == 'dead' else ''}")
        probs = [x for x in integrity.check_world(g.world) if x[0] == "오류"]
        assert not probs, f"{fam} 무작위 플레이 뒤 무결성 오류: {probs[:3]}"
    # 난세 한가운데(190년, 연합군과 동탁의 싸움)에서도
    import copy
    for seed in range(3):
        w = copy.deepcopy(world190())
        w.player["alive"], w.player["health"] = True, 90
        bad, kinds, minw, g = random_play(100 + seed, None, None, 150 if not LONG else 400, world=w)
        assert not bad, f"190년 세계에서 선택지 수가 1~5를 벗어남: {bad[:3]}"
        seen |= kinds
        probs = [x for x in integrity.check_world(g.world) if x[0] == "오류"]
        assert not probs, f"190년 무작위 플레이 뒤 무결성 오류: {probs[:3]}"
        ends.append(f"190년판{seed}:{calendar.format_date(g.world.date, False).split('(')[-1].rstrip(')')}{'†' if g.world.phase == 'dead' else ''}")
    # 군에 들어가 싸움이 걸린 채로 (전투·일기토·포로·Java 문제까지 지나가게)
    for seed in range(6 if not LONG else 15):
        w = copy.deepcopy(world190())
        p = w.player
        p["alive"], p["health"] = True, 90
        p["attributes"]["무력"] = 40 + seed * 10
        ours = next(a for a in w.armies if a["alive"] and a["faction"] == "관동군" and a.get("location"))
        p["location"] = ours["location"]
        M.join(w, p["id"], ours["id"])
        if seed % 2:
            M.set_rank(w, ours["id"], p["id"], "군사마", "시험")
        foe = M.new_army(w, "시험 서량군", "동탁군", None, ours["location"], 20000, training=70, morale=70)
        w.pending_battle = {"a": ours["id"], "b": foe["id"], "hook": None}
        bad, kinds, minw, g = random_play(200 + seed, None, None, 80, world=w)
        assert not bad, f"싸움판에서 선택지 수가 1~5를 벗어남: {bad[:3]}"
        seen |= kinds
        probs = [x for x in integrity.check_world(g.world) if x[0] == "오류"]
        assert not probs, f"싸움판 무작위 플레이 뒤 무결성 오류: {probs[:3]}"
    return f"여섯 출신 + 190년 세계 3판 + 싸움판 × 무작위 선택, 오류 없이 끝남 ({', '.join(ends)}), 본 장면 {len(seen)}가지: {sorted(x for x in seen if x)}"


@test("11. 긴급 선택")
def t_timer():
    w = world190()
    import copy
    w = copy.deepcopy(w)
    p = w.player
    p["alive"], w.phase = True, "world"
    a = M.new_army(w, "시험 아군", "관동군", None, p["location"] or "hanam", 3000)
    M.join(w, p["id"], a["id"])
    b = M.new_army(w, "시험 적군", "동탁군", None, a["location"], 3000)
    g = G.Game()
    g.world = w
    sc = battle.start(w, a["id"], b["id"])
    assert sc.get("timer") and 3 <= sc["timer"] <= 30, sc.get("timer")
    cands = battle.candidates(w)
    g.current = {"narration": "", "choices": [{"id": c["id"], "text": c["label"]} for c in cands], "scene_type": "battle", "timer": sc["timer"]}
    v = g.choose(-1)
    assert v["phase"] in ("battle", "world", "duel", "captive", "dead"), v["phase"]
    p["personality"]["대담"] = 90
    w.phase = "battle"
    assert battle.default_choice(w) == "bt_charge"
    return f"전투 제한 시간 {sc['timer']}초, 시간이 다 되면 성격대로(대담 → 돌격) 움직임"


# ------------------------------------------------------------ 12. 자원 일관성
@test("12. 자원 일관성")
def t_resources():
    w = world190()
    probs = integrity.check_world(w)
    errs = [x for x in probs if x[0] == "오류" and x[1] in ("재산", "군", "고을", "경제", "몸")]
    assert not errs, errs[:3]
    neg = [c["name"] for c in w.characters.values() if (c.get("wealth") or 0) < 0]
    assert not neg, neg[:3]
    for a in w.armies:
        assert a["troops"] >= 0, a["name"]
    _, _, minw, g = random_play(42, "takgun", "고아", 120)
    assert minw >= 0, f"무작위 플레이 중 돈이 음수 ({minw})"
    return f"재산·병력·고을 값 모두 범위 안, 무작위 플레이 중 돈이 음수로 떨어진 적 없음"


# ------------------------------------------------------------ 덧붙임: Java 학습, 무결성
@test("덧. Java 문제 채점")
def t_java():
    r = random.Random(7)
    for _ in range(50):
        for t in javaquiz.TEMPLATES:
            q = t(r)
            right = "\n".join(q["answers"]) if q["kind"] == "output" else [a[0] for a in q["answers"]]
            assert javaquiz.grade_one(q, right)[0] == 1.0, t.__name__
    return f"틀 {len(javaquiz.TEMPLATES)}개 × 50번, 정답은 모두 만점"


@test("덧. AI 역사 연출가")
def t_director():
    import copy
    from engine import director
    from engine.history import kill
    w = copy.deepcopy(world190())
    assert not [n for n in w.news if n["id"].startswith("ai_")], "역사가 갈라지지 않았는데 연출가가 움직임"
    kill(w, "caocao", "시험: 일찍 죽었다")
    run_until(w, D(196, 1, 1))
    ns = [n for n in w.news if n["id"].startswith("ai_")]
    assert w.flags.get("diverged") == "caocao" and ns, "조조가 죽었는데 연출가가 움직이지 않음"
    L = director.lords(w)
    for fac, f in L.items():
        assert f["troops"] <= director.capacity(w, fac) + 20000, f"{fac}의 군사가 땅이 먹일 수 있는 만큼을 크게 넘음"
    errs = [x for x in integrity.check_world(w) if x[0] == "오류"]
    assert not errs, errs[:3]
    # AI가 후보에 없는 것을 골라도 반영되지 않는다
    from narrator import claude
    orig_has, orig_ask = settings.public_settings, claude.ask_json
    settings.public_settings = lambda: {"has_key": True}
    claude.ask_json = lambda s, u, sc: ({"moves": [{"option": "o9999", "news": "없는 일", "rumor": "", "why": "시험"}]}, 0)
    before = len(w.news)
    w.flags["director_last"] = 0
    director.tick(w, w.date)
    settings.public_settings, claude.ask_json = orig_has, orig_ask
    assert not any("없는 일" in n["text"] for n in w.news[before:]), "후보에 없는 AI의 선택이 반영됨"
    return f"190년 세계에서 조조를 죽이자 196년까지 연출가 소식 {len(ns)}개, 군웅 {len(L)}, 땅에 맞는 군사, 엉뚱한 AI 답은 무시"


@test("덧. 무결성 (190년 세계)")
def t_integrity():
    pr = integrity.check_world(world190())
    errs = [x for x in pr if x[0] == "오류"]
    assert not errs, errs[:5]
    return f"오류 0, 주의 {len(pr)}"


def main():
    t0 = time.time()
    tests = [t_office, t_history, t_immortal, t_asym, t_truth, t_looks_same, t_looks_diverse, t_npc, t_save, t_choices, t_timer,
             t_resources, t_java, t_director, t_integrity]
    for f in tests:
        print(f"… {f.__name__}", flush=True)
        f()
        name, ok, detail, sec = RESULTS[-1]
        print(f"{'통과' if ok else '실패'}  {name} ({sec:.0f}초) — {detail}", flush=True)
    n_ok = sum(1 for r in RESULTS if r[1])
    print(f"\n결과: {n_ok}/{len(RESULTS)} 통과, {time.time() - t0:.0f}초")
    shutil.rmtree(SANDBOX, ignore_errors=True)
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
