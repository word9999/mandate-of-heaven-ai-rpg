"""선택지 점검기: AI 없이 여러 길을 돌리며 선택지·기본 문장의 이상한 점을 한꺼번에 찾는다.

실행:  python -X utf8 삼국지게임/server/tests/choice_audit.py          (판마다 140장면, 몇 분)
       AUDIT_TURNS=60 python -X utf8 ...                              (빨리)

도는 길: 여섯 집안(어린 시절부터), 재능이 뛰어난 판, 황건, 190년 백성·병졸·둔장·군사마·모사(종사·참군)·문관, 201·209년 후반
보는 것: 오류로 멈춤, 글 깨짐(조사·자리표시), 숫자 날수, 같은 선택지 두 번, 같은 호칭의 두 사람, 죽은/다른 고을 사람에게 말 걸기,
        끝난 사건의 선택지, 군에 있는데 입대, 한밤의 낮일, 한 장면에 같은 문장 두 번, 같은 묶음 맴돎, 방금 한 일 반복
안전: integration.py처럼 저장(saves/)과 설정(config/)을 임시 폴더로 돌린다. AI는 부르지 않는다(돈이 들지 않음).
끝나면 '반드시 고칠 것'이 하나라도 있으면 실패(종료 코드 1).
"""
import copy
import os
import random
import re
import sys
import traceback
from collections import Counter, defaultdict

sys.argv = [sys.argv[0]] + (["--long"] if "--long" in sys.argv else [])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import integration as T  # noqa: E402
from engine import military as M, offices as OF, calendar  # noqa: E402

ISS = defaultdict(list)
PHASES = defaultdict(Counter)  # 판마다 지나간 단계 (드문 장면이 실제로 나왔는지 보려고)
SEEN = defaultdict(set)
ERRS = Counter()
ERR_EX = {}

ART = re.compile(r"[가-힣]\((가|이|을|를|은|는|와|과|으로|로|이가|과와)\)|\{[^}]*\}|\bNone\b|\bnan\b|\[\]|  +[.,]")
REPEATABLE = ("talk:", "look", "rumor", "market", "m_", "wait", "rest", "work", "train", "farm_", "mil_", "d_", "ch_",
              "keep:", "travel:", "route:", "bt_", "duty_", "cv_docs", "cv_tour", "h_", "c_bye", "sg_", "sk_", "jail_",
              "cap_", "pr_", "lp_", "c_news", "life_", "relief", "cr_", "inc:", "sit_", "go_home", "ctx:")
NIGHT_BAD = ("farm_", "work1", "work10", "market", "m_", "land_", "enlist:", "lord:", "job:")


def add(kind, tag, text, key=None):
    k = key or text
    if k in SEEN[kind]:
        return
    SEEN[kind].add(k)
    ISS[kind].append(f"[{tag}] {text}"[:260])


DUMP = defaultdict(lambda: defaultdict(set))  # 신분 → 선택지 id 머리 → 글 (AUDIT_DUMP=파일 이면 신분별 선택지를 모두 적는다)


def status_of(w):
    """플레이어의 신분·직위를 한 줄로 (신분별로 선택지를 모아 보려고)."""
    p = w.player
    try:
        rank = M.rank_of(w, p["id"]) if p.get("army") else None
    except Exception:  # noqa: BLE001
        rank = None
    offs = [(p.get("office") or {}).get("pos")] if p.get("office") else []
    bits = [p.get("family_type") or "?", p.get("occupation") or "-", f"군:{rank}" if rank else "", f"관:{','.join(map(str, offs))}" if offs else "",
            f"세력:{p.get('faction')}" if p.get("faction") else ""]
    return " ".join(b for b in bits if b)


def check(g, tag, prev_ids, prev_pick, hist):
    w = g.world
    cur = g.current
    ch = cur.get("choices") or []
    ids = [c["id"] for c in ch]
    texts = [c["text"] for c in ch]
    p = w.player
    if os.environ.get("AUDIT_DUMP") and w.phase == "world":
        st = status_of(w) + (" [대화]" if w.talking_to else "")
        for c in ch:
            DUMP[st][re.sub(r"[:\d].*$", "", c["id"])].add(c["text"])
    where = f"{tag} {calendar.format_date(w.date, False).split('(')[-1].rstrip(')')} {w.phase}"
    if w.phase not in ("dead", "quiz") and not (1 <= len(ch) <= 5):
        add("선택지 개수 1~5 밖", where, f"{len(ch)}개: {texts}", key=f"{w.phase}{len(ch)}")
    if len(ids) != len(set(ids)):
        add("같은 선택지 두 번", where, str(ids), key=str(sorted(ids)))
    if len(texts) != len(set(texts)):
        add("같은 글 선택지 두 번", where, " / ".join(texts), key=str(sorted(texts)))
    # 같은 호칭 두 사람에게 말 걸기 (누가 누군지 모름)
    tn = Counter()
    for c in ch:
        if c["id"].startswith("talk:"):
            try:
                tn[w.display_name(int(c["id"][5:]))] += 1
            except Exception:
                pass
    for nm, n in tn.items():
        if n >= 2:
            add("같은 호칭의 두 사람(누가 누군지 모름)", where, f"{nm} ×{n}: " + " / ".join(texts), key=nm)
    for c in ch:
        if ART.search(c["text"]):
            add("선택지 글 깨짐", where, c["text"], key=c["text"])
        if re.search(r"(?<![0-9])[12]일(?! 남짓)", c["text"]):
            add("선택지에 '1일·2일' 숫자 날수", where, c["text"], key=c["text"])
        if c["id"].startswith("talk:"):
            try:
                t = w.characters[int(c["id"][5:])]
                if not t["alive"]:
                    add("죽은 사람에게 말 걸기", where, c["text"])
                elif t.get("location") != p.get("location") and w.phase == "world":
                    add("이 고을에 없는 사람에게 말 걸기", where, f"{c['text']} (그 사람 {t.get('location')}, 나 {p.get('location')})", key=c["text"])
            except (ValueError, KeyError):
                pass
        if c["id"].startswith("urge:street") and not w.flags.get("street"):
            add("끝난 저잣거리 소동 선택지", where, c["text"], key=c["id"])
        if c["id"].startswith("inc:") and not w.flags.get("incident"):
            add("끝난 사건(inc) 선택지", where, c["text"], key=c["id"])
        if p.get("army") and c["id"].startswith(("enlist:", "job:soldier")):
            add("군에 있는데 입대 선택지", where, c["text"], key=c["id"][:6])
        if w.part == 3 and w.phase == "world" and c["id"].startswith(NIGHT_BAD):
            add("한밤에 낮일·장보기·입대", where, c["text"], key=c["id"].split(":")[0])
    # 신분에 맞지 않는 선택지 (점검: 현 병졸이 제 맘대로 자경단을 짜던 것, 관원이 품을 팔던 것, 태수가 '태수에게 건의'하던 것)
    if w.phase == "world":
        from engine import standing
        role = standing.role(w)
        pos = (p.get("office") or {}).get("pos")
        rank = M.rank_of(w, p["id"]) if p.get("army") else None
        for c in ch:
            t, i = c["text"], c["id"]
            bad = None
            if role == "soldier" and ("자경단" in t or t.startswith("관아에 나가 ")):
                bad = "병졸이 위의 허락 없이"
            elif role in ("head", "staff", "police") and (i.startswith(("work1", "work10")) or "관원 나리" in t):
                bad = "관원이 품팔이·관원 부르기"
            elif role in ("head", "staff", "police") and i == "c_work" and not (w.characters.get(w.talking_to) or {}).get("family", {}).get("of_player"):
                bad = "관원이 남에게 일거리를 청함"
            elif pos in ("taesu", "guksang") and t.startswith("태수에게"):
                bad = "태수가 태수에게"
            elif role == "rebel" and ("관아에" in t or "관원 나리" in t or i.startswith("job:")):
                bad = "황건 무리가 관아에"
            elif rank in ("병졸", "오장", "십장") and i == "tal_supply":
                bad = "병졸이 군량 장부를"
            elif role in ("head", "police") and i.startswith("accuse:"):
                bad = "장관·현위가 관아에 고발"
            if bad:
                add("신분에 안 맞는 선택지", where, f"{bad}: {t} ({standing.role(w)} {pos or ''} {rank or ''})", key=bad + i.split(":")[0])
    narr = cur.get("narration") or ""
    m = ART.search(narr)
    if m:
        add("기본 문장 글 깨짐", where, narr[max(0, m.start() - 50):m.start() + 50], key=m.group(0) + narr[max(0, m.start() - 15):m.start()])
    for d in re.findall(r"(?<![0-9])\d+일 동안|\d+일째", narr):
        add("기본 문장 숫자 날수", where, d + " … " + narr[max(0, narr.find(d) - 30):narr.find(d) + 30], key=d)
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", narr) if len(s.strip()) > 10]
    for s, n in Counter(sents).items():
        if n > 1:
            add("한 장면에 같은 문장 두 번", where, s, key=s[:40])
    # 방금 고른 것(한 번이면 될 일)이 또 나옴
    if prev_pick and prev_pick in ids and not prev_pick.startswith(REPEATABLE):
        add("방금 한 일이 또 선택지로", where, f"{prev_pick} :: " + " / ".join(texts), key=prev_pick.split(":")[0])
    # 같은 묶음이 세 장면 연달아 (맴돎)
    if w.phase == "world" and len(hist) >= 2 and ids and all(set(h) == set(ids) for h in hist[-2:]):
        add("같은 선택지 묶음 세 번 연달아(맴돎)", where, " / ".join(texts), key=str(sorted(ids)))


def play(tag, g, turns, seed, prefer=()):
    r = random.Random(seed)
    prev_ids, prev_pick, hist = None, None, []
    for i in range(turns):
        w = g.world
        if w.phase == "dead":
            break
        if w.phase == "quiz":
            qs = w.flags["quiz"]["questions"]
            g.answer_quiz([("1" if q["kind"] in ("output", "code") else ["x"] * q.get("blanks", 1)) for q in qs])
            continue
        PHASES[re.sub(r"\d+$", "", tag)][w.phase] += 1
        check(g, tag, prev_ids, prev_pick, hist)
        ch = g.current["choices"]
        if not ch:
            break
        ids = [c["id"] for c in ch]
        hist.append(ids)
        k = None
        for pre in prefer:
            cand = [j for j, x in enumerate(ids) if x.startswith(pre)]
            if cand and r.random() < 0.6:
                k = r.choice(cand)
                break
        if k is None:
            # 사람처럼: 한 해 넘기기는 드물게
            pool = [j for j, x in enumerate(ids) if not x.startswith(("wait365", "trainM180", "trainS180"))] or list(range(len(ids)))
            k = r.choice(pool)
        prev_ids, prev_pick = ids, ids[k]
        try:
            if g.current.get("timer") and r.random() < 0.2:
                g.choose(-1)
            else:
                g.choose(k)
        except Exception:  # noqa: BLE001
            tb = traceback.format_exc().strip().split("\n")
            key = tb[-1][:120] + " @ " + next((l.strip() for l in reversed(tb) if "File" in l), "")[:120]
            ERRS[key] += 1
            ERR_EX.setdefault(key, f"{tag} 고른 것 {ids[k]} :: " + " | ".join(tb[-6:]))
            break


def new_game(region, fam, seed, atts=None):
    g = T.G.Game()
    sp = T.spec(region, family=fam, immortal=False, seed_name="점검")
    sp.pop("dev_start_age", None)
    if atts:
        sp["attributes"] = atts
    random.seed(seed)
    g.new_game(sp)
    return g


def start_world(w, msg="시험을 시작한다."):
    from engine import actions
    g = T.G.Game()
    g.world = w
    w.phase = "world"
    g._present({"scene_type": "routine", "facts": [msg]}, actions.candidates(w), None)
    return g


TURNS = int(os.environ.get("AUDIT_TURNS", "140"))
FAMS = [("takgun", "농민"), ("jinryu", "호족"), ("yeongcheon", "명문"), ("namyang", "고아"), ("ogun", "상인"), ("anmun", "군인")]
for s in range(2):
    for region, fam in FAMS:
        play(f"{fam}{s}", new_game(region, fam, s), TURNS, s)
# 능력치가 뛰어난 판 (재능 선택지)
for s, at in enumerate([{"통솔": 50, "무력": 85, "지력": 40, "정치": 35, "매력": 45}, {"통솔": 45, "무력": 35, "지력": 85, "정치": 60, "매력": 55},
                        {"통솔": 75, "무력": 60, "지력": 50, "정치": 40, "매력": 80}]):
    play(f"재능{s}", new_game("takgun", "농민", 10 + s, at), TURNS, 10 + s, prefer=("tal_", "c_read", "c_charm"))
# 황건 길
for s in range(2):
    g = new_game("georok", "농민", 20 + s)
    play(f"황건{s}", g, TURNS, 20 + s, prefer=("op_follow", "op_m_task", "c_sec_", "band_join"))
# 190년 세계: 백성 / 병졸 / 장교 / 모사 / 문관
base = T.world190()
for s in range(2):
    w = copy.deepcopy(base)
    w.player["alive"], w.player["health"] = True, 90
    play(f"190백성{s}", start_world(w), TURNS, 30 + s)
for s, rank in enumerate(["병졸", "둔장", "군사마", "종사", "참군"]):
    w = copy.deepcopy(base)
    p = w.player
    p["alive"], p["health"] = True, 90
    p["attributes"].update({"통솔": 60, "무력": 55, "지력": 80 if rank in ("종사", "참군") else 50, "정치": 55, "매력": 50})
    ours = next(a for a in w.armies if a["alive"] and a["faction"] == "관동군" and a.get("location"))
    p["location"] = ours["location"]
    M.join(w, p["id"], ours["id"])
    if rank != "병졸":
        M.set_rank(w, ours["id"], p["id"], rank, "시험")
    if s % 2 == 0:
        foe = M.new_army(w, "시험 서량군", "동탁군", None, ours["location"], 15000, training=60, morale=60)
        w.pending_battle = {"a": ours["id"], "b": foe["id"], "hook": None}
    play(f"군{rank}", start_world(w), TURNS, 40 + s, prefer=("mil_", "cn_", "sf_", "bt_", "tal_"))
for s in range(2):
    w = copy.deepcopy(base)
    p = w.player
    p["alive"], p["health"] = True, 90
    p["attributes"].update({"정치": 80, "지력": 70})
    p["location"] = p["home"]
    try:
        OF.appoint(w, p["id"], "gunri", p["home"], appointer="시험", quiet=True)
    except Exception as e:  # noqa: BLE001
        print("문관 임명 실패", e)
    play(f"문관{s}", start_world(w), TURNS, 50 + s, prefer=("cv_",))

# 후반: 200년 관도 뒤·208년 적벽 무렵
for s, yr in enumerate([201, 209]):
    w = copy.deepcopy(base)
    T.run_until(w, T.D(yr, 3, 1))
    w.witnessed = []
    p = w.player
    p["alive"], p["health"] = True, 85
    play(f"후반{yr}년", start_world(w), TURNS, 80 + s)

# 드문 장면을 일부러 만들어 돈다: 악행·옥, 공성·약탈, 수배, 현령(조서), 적과 마주한 장교(모략 편지)
from engine import siege, wanted  # noqa: E402
for s in range(2):
    w = copy.deepcopy(base)
    p = w.player
    p["alive"], p["health"] = True, 90
    p["personality"]["도덕"] = 20
    play(f"악행{s}", start_world(w), TURNS, 90 + s, prefer=("crime_", "accuse:", "urge:", "c_provoke", "cr_", "jail_", "ar_"))
for s in range(2):
    w = copy.deepcopy(base)
    p = w.player
    p["alive"], p["health"] = True, 90
    ours = next(a for a in w.armies if a["alive"] and a["faction"] == "관동군" and a.get("location"))
    p["location"] = ours["location"]
    M.join(w, p["id"], ours["id"])
    M.set_rank(w, ours["id"], p["id"], "군사마", "시험")
    siege.start(w, ours["id"], ours["location"], walls=50, food=40, garrison=800, holder="동탁군")
    play(f"공성{s}", start_world(w), TURNS, 100 + s, prefer=("sg_", "sk_", "bt_", "mil_"))
for s in range(2):
    w = copy.deepcopy(base)
    p = w.player
    p["alive"], p["health"] = True, 90
    wanted.post(w, "murder", p.get("home") or p["location"], reach=3)
    play(f"수배{s}", start_world(w), TURNS, 110 + s, prefer=("travel:", "route:", "sit_", "look", "rumor"))
for s in range(2):
    w = copy.deepcopy(base)
    p = w.player
    p["alive"], p["health"] = True, 90
    p["location"] = p["home"]
    try:
        OF.appoint(w, p["id"], "hyeonryeong", p["home"], appointer="시험", quiet=True)
    except Exception:  # noqa: BLE001
        OF.appoint(w, p["id"], "gunri", p["home"], appointer="시험", quiet=True)
    w.flags.setdefault("merit_points", 0)
    play(f"현령{s}", start_world(w), TURNS, 120 + s, prefer=("cv_", "ed_", "wait30"))
for s in range(2):
    w = copy.deepcopy(base)
    p = w.player
    p["alive"], p["health"] = True, 90
    p["attributes"].update({"지력": 75})
    ours = next(a for a in w.armies if a["alive"] and a["faction"] == "관동군" and a.get("location"))
    p["location"] = ours["location"]
    M.join(w, p["id"], ours["id"])
    M.set_rank(w, ours["id"], p["id"], "둔장", "시험")
    M.new_army(w, "시험 서량군", "동탁군", None, ours["location"], 12000, training=60, morale=60)
    play(f"모략{s}", start_world(w), TURNS, 130 + s, prefer=("st_", "mil_wait", "wait"))

# 악행을 꾸미는 장면, 옥에 갇힌 장면을 일부러 연다 (무작위로는 거의 안 나왔다)
from engine import crime  # noqa: E402
for s in range(2):
    w = copy.deepcopy(base)
    p = w.player
    p["alive"], p["health"] = True, 90
    p["personality"]["도덕"] = 15
    g = start_world(w)
    sc = crime.start_plan(w)
    g._present(sc, crime.candidates(w), "남모르게 은밀한 일을 꾸민다")
    play(f"꾸밈{s}", g, TURNS // 2, 140 + s, prefer=("cr_",))
for s in range(3):
    w = copy.deepcopy(base)
    p = w.player
    p["alive"], p["health"] = True, 90
    victim = next(c for c in w.characters.values() if c["alive"] and c["id"] != p["id"] and not c.get("historical")
                  and c.get("location") == p.get("location"))
    cs = crime.new_case(w, ["theft", "assault", "murder"][s], p["id"], victim["id"], p["location"], night=True, place="골목",
                        method="몽둥이", evidence=["핏자국"], witnesses=[])
    crime._jail_player(w, cs)
    g = start_world(w)
    w.phase = "jail"
    g._present({"scene_type": "jail", "facts": crime.jail_intro(w) if isinstance(crime.jail_intro(w), list) else ["옥에 갇혔다."]},
               crime.jail_candidates(w), None)
    play(f"옥{s}", g, TURNS // 2, 150 + s, prefer=("jail_", "j_"))

# 신분·직위별로 선택지를 모아 볼 때만 더 도는 판 (AUDIT_DUMP): 모든 집안 × 모든 능력이 뛰어난 몸, 여러 관직
if os.environ.get("AUDIT_DUMP"):
    TOP = {"통솔": 70, "무력": 70, "지력": 70, "정치": 70, "매력": 70}  # 합계 상한 350
    for k, (region, fam) in enumerate(FAMS):
        play(f"만능{fam}", new_game(region, fam, 200 + k, dict(TOP)), TURNS, 200 + k, prefer=("tal_", "duty_", "job:", "enlist:"))
    for k, pos in enumerate(["hyeonwi", "hyeonjang", "gongjo", "jubu", "dogu", "taesu", "jongsa", "gunri"]):
        w = copy.deepcopy(base)
        p = w.player
        p["alive"], p["health"] = True, 90
        p["attributes"].update(TOP)
        p["location"] = p["home"]
        OF.appoint(w, p["id"], pos, p["home"], appointer="시험", quiet=True)
        play(f"관직{pos}", start_world(w), TURNS, 300 + k, prefer=("cv_", "ed_", "tal_"))
    for k, rank in enumerate(["병졸", "둔장", "군사마", "교위"]):
        w = copy.deepcopy(base)
        p = w.player
        p["alive"], p["health"] = True, 90
        p["attributes"].update(TOP)
        ours = next(a for a in w.armies if a["alive"] and a["faction"] == "관동군" and a.get("location"))
        p["location"] = ours["location"]
        M.join(w, p["id"], ours["id"])
        if rank != "병졸":
            M.set_rank(w, ours["id"], p["id"], rank, "시험")
        play(f"만능군{rank}", start_world(w), TURNS, 320 + k, prefer=("tal_", "mil_"))

# 일부러 둔 되풀이 (매파가 새 혼처를 내놓았을 때의 '다른 혼처', 이튿날 다시 청하는 일거리, 수련 같은 병서 공부)
SOFT = {"방금 한 일이 또 선택지로"}
INTENDED = ("v_match_other", "c_work", "sf_study")
if "방금 한 일이 또 선택지로" in ISS:
    ISS["방금 한 일이 또 선택지로"] = [x for x in ISS["방금 한 일이 또 선택지로"] if not any(f"] {k} ::" in x for k in INTENDED)]
    if not ISS["방금 한 일이 또 선택지로"]:
        del ISS["방금 한 일이 또 선택지로"]
hard = {k: v for k, v in ISS.items() if k not in SOFT}
print("\n=================== 선택지 점검 결과")
print("오류로 멈춤:", sum(ERRS.values()), "번,", len(ERRS), "가지")
for k, n in ERRS.most_common():
    print(f"  !! ×{n} {k}\n     {ERR_EX[k][:600]}")
for k, v in sorted(ISS.items(), key=lambda kv: -len(kv[1])):
    print(f"\n### {'[반드시 고칠 것] ' if k in hard else '[살펴볼 것] '}{k}: {len(v)}가지")
    for x in v[:10]:
        print("  -", x)
print("\n### 판마다 지나간 단계 (드문 장면이 실제로 나왔는지)")
for t, c in PHASES.items():
    print(f"  {t}: " + ", ".join(f"{k} {n}" for k, n in c.most_common()))
if os.environ.get("AUDIT_DUMP"):
    with open(os.environ["AUDIT_DUMP"], "w", encoding="utf-8") as f:
        for st in sorted(DUMP):
            f.write(f"\n######## {st}\n")
            for k in sorted(DUMP[st]):
                f.write(f"  [{k}] " + " / ".join(sorted(DUMP[st][k])[:4]) + "\n")
ok = not ERRS and not hard
print("\n결과:", "통과" if ok else f"실패 (멈춤 {len(ERRS)}가지, 고칠 것 {sum(len(v) for v in hard.values())}가지)")
sys.exit(0 if ok else 1)
