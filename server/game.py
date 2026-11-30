"""게임 진행: 엔진 판정 → AI 서술 → 화면 상태."""

import settings
from data import appearance as A
from data.regions import REGIONS, region_label
from engine import actions, battle, childhood, calendar, crime, economy, life, looks, military, siege, simulation, visits
from engine.creation import create_world
from engine.goals import line as goals_line
from engine.world import josa
from data.offices import office_title
from narrator import claude
from narrator.prompts import LENGTH_GUIDE

DEFAULT_ORDER = ["life_urgent", "crime_hideout_urgent", "sit_", "duty_beg", "duty_take", "duty_refuse", "duty_patrol", "duty_gate", "duty_spare", "farm_", "relief", "crime_probe", "h_feed", "h_care", "h_talk",
                 "h_bind", "h_loosen", "talk:", "notice", "crime_urge", "life_", "c_collect", "c_court", "c_propose",
                 "c_greet", "c_news", "c_self", "c_work", "c_flatter", "c_gift",
                 "m_sell", "m_buy", "m_load", "m_survey",
                 "look", "market", "rumor", "wait30", "work1", "trainM10", "trainS10", "travel:", "rest", "work10",
                 "land_", "trainM90", "trainS90", "crime_plan", "c_provoke", "c_bye", "m_leave", "cr_stop", "cr_back"]
MUST_KEEP = ("c_bye", "m_leave", "cr_stop", "cr_back", "h_leave")  # 대화·장보기를 끝내는 선택지는 늘 보이게
# 놓치면 안 되는 기회(모병·방문(榜文)·군에 합류)는 AI가 고르지 않아도 선택지에 남긴다
# 시간 넘기기(한 달 지낸다·군영에서 명령을 기다린다)도 늘 하나는 남긴다 (사용자가 시간을 흘릴 길이 없어지지 않게)
MUST_PREFIX = ("go_home", "st_x:", "st_j_go:", "sit_", "duty_beg", "duty_take", "duty_refuse", "letter_pay", "letter_meet", "letter_wary", "letter_ask", "letter_check", "lord:", "job:", "keep:", "urge:", "inc:","enlist:", "notice", "band_join:", "route:", "wait30", "mil_wait",
               "bt_insight", "bt_raid", "d_gamble",
               "tal_", "b_cow", "b_trick", "c_read", "c_charm", "cv_", "cn_", "bt_call", "sf_", "c_sec_", "op_m_")  # 뛰어난 능력이 여는 길 (engine/talents.py): 묻히면 능력치가 선택지에 안 보인다  # 희박한 선택지(9단계 Java 문제의 입구)도 빠지지 않게


# 처음 생겼을 때 한두 번만 꼭 보여 주면 되는 기회 (매 장면 끼어들면 흐름이 깨진다:
# 한밤중에 동생을 깨웠는데 '현 관아를 찾아가 병졸로 들기를 청한다'·'한 달 동안 별일 없이 지낸다'가 붙어 나오던 것)
NAG_PREFIX = ("lord:", "job:", "enlist:", "notice", "band_join:", "route:", "tal_", "cv_", "cn_", "sf_", "bt_call",
              "c_read", "c_charm", "wait30", "mil_wait", "keep:", "d_gamble", "bt_insight", "bt_raid")


# AI가 지어낸 선택지에 들어가면 '앞일을 아는 사람'처럼 들리는 말
HINDSIGHT = ("갑자년의 일", "갑자일의 일", "정말 그날", "그날 벌어지는지", "황건의 난", "황건적의 난", "역사", "연의", "삼국",
             "난이 일어날", "봉기 날짜", "앞으로 일어날")


def _keep_must(out, cands, hist=()):
    """꼭 보여야 할 것이 빠졌으면 넣는다. 다만 이미 직전 장면들에서 보여 준 기회는 AI가 고르지 않으면 억지로 넣지 않는다."""
    have = {c["id"] for c in out}
    recent = set().union(*[set(h) for h in list(hist)[-6:]]) if hist else set()  # 한 번 보여 준 기회는 여섯 장면 동안 억지로 다시 넣지 않는다
    musts = [c for c in cands if c["id"].startswith(MUST_PREFIX) and c["id"] not in have
             and not (c["id"].startswith(NAG_PREFIX) and c["id"] in recent)][:2]
    if any(c["id"].startswith(("wait30", "mil_wait")) for c in out):
        musts = [m for m in musts if not m["id"].startswith(("wait30", "mil_wait"))]  # 시간 넘기기는 하나면 된다
    for m in musts:
        if len(out) < 5:
            out.append({"id": m["id"], "text": m["label"]})
            continue
        for i in range(len(out) - 1, -1, -1):
            if not out[i]["id"].startswith(MUST_PREFIX) and out[i]["id"] not in MUST_KEEP:
                out[i] = {"id": m["id"], "text": m["label"]}
                break
    return out


def _fix_address(text):
    """부르는 말 '이보시오'를 이름처럼 쓴 글('이보시오가 먼저 이름을 올리도록')을 '그쪽이'로 고친다 (AI가 가끔 그런다)."""
    if not text or "이보시오" not in text:
        return text
    import re
    tail = {"가": "이", "를": "을", "는": "은", "도": "도", "에게": "에게", "의": "의", "께서": "이"}
    return re.sub(r"이보시오(께서|에게|가|를|는|도|의)(?=[\s,.!?'\"”’…]|$)",
                  lambda m: "그쪽" + tail[m.group(1)], text)


META_WORDS = ("엔진", "[사실]", "사실 그대로", "서술자", "플레이어", "선택지", "직전 이야기", "장면은 직전", "분량 지시")


def _unquoted(text):
    import re
    return re.sub(r"[\"“][^\"”]*[\"”]|['‘][^'’]*['’]", " ", text)


def _meta_issue(text):
    """본문에 서술 규칙·게임 말이 새어 나왔거나 1인칭으로 썼으면 그 까닭(글), 아니면 ''."""
    import re
    bare = _unquoted(text)
    hit = [m for m in META_WORDS if m in bare]
    if hit:
        return f"이야기 밖의 말({', '.join(hit)})이 들어갔다"
    if re.search(r"(^|[\s,.])(내가|나는|나를|내 말|내 눈|내 손|내 마음)\s?", bare):
        return "주인공을 '내가/나는'으로 썼다"
    return ""


def _strip_meta(text):
    """고쳐 쓰기도 실패하면 규칙이 새어 나온 문장만 들어낸다."""
    import re
    out = []
    for para in text.split("\n"):
        sents = re.split(r"(?<=[.!?。])\s+", para)
        out.append(" ".join(s for s in sents if not any(m in _unquoted(s) for m in META_WORDS)))
    return "\n".join(out).strip()


_JOSA_TAIL = r"(?:은|는|이|가|의|을|를|에게|께서|도|와|과)"


def _kin_wrong(world, text):
    """'아버지 서무는…'처럼 식구 호칭 뒤에 엉뚱한 이름을 붙였으면 [(틀린 글, 바른 호칭)], 아니면 [].
    (항연 판: 아버지는 항원인데 AI가 앞 장면의 벗 '서무'를 아버지 이름으로 썼다)"""
    import re
    if not text or world is None:
        return []
    names = {}
    for c in world.characters.values():
        if c.get("alive", True) and c.get("name"):
            names[c["name"]] = c
            if len(c["name"]) >= 2:
                names.setdefault(c["name"][1:], c)  # 성 없이 이름만 쓴 경우
    bad = []
    for c in world.characters.values():
        kin = (c.get("family") or {}).get("of_player")
        if not kin:
            continue
        for m in re.finditer(re.escape(kin) + r"\s([가-힣]{2,3}?)" + _JOSA_TAIL + r"(?=[\s,.!?'\"”’…])", text):
            nm = m.group(1)
            if nm in names and names[nm]["id"] != c["id"] and nm not in (c["name"], c["name"][1:]):
                tail = m.group(0)[len(kin) + 1 + len(nm):]
                pair = {"은": "은/는", "는": "은/는", "이": "이/가", "가": "이/가", "을": "을/를", "를": "을/를",
                        "와": "와/과", "과": "와/과"}.get(tail)
                bad.append((m.group(0), josa(kin, pair) if pair else kin + tail))
    return bad


_IMAGE_KEYS = ("입술", "입가", "입꼬리", "점이", "점을", "눈이", "눈빛", "숨을", "냄새", "내가 났", "맛", "쑥내", "소리가", "소리를",
               "손끝", "손가락", "어깨", "번들", "웃음", "이마를", "횃불")


def _sentences(text):
    import re
    return [s.strip() for s in re.split(r"(?<=[.!?。])\s+|\n+", _unquoted(text or "")) if s.strip()]


def _used_images(texts, limit=8):
    """최근 장면들에서 쓴 버릇·감각 묘사 문장(짧게 자름). AI에게 '또 쓰지 말 것'으로 넘긴다."""
    out = []
    for t in texts:
        for s in _sentences(t):
            if any(k in s for k in _IMAGE_KEYS) and 8 <= len(s) <= 90 and s not in out:
                out.append(s[:60])
    return out[-limit:]


def _repeats(text, recent_texts, n=8):
    """새 글이 최근 장면과 같은 구절(띄어쓰기 빼고 n자 이상)을 되풀이하면 그 구절들."""
    import re
    if not text or not recent_texts:
        return []
    old = re.sub(r"\s", "", _unquoted(" ".join(recent_texts)))
    new = re.sub(r"\s", "", _unquoted(text))
    hits = []
    i = 0
    while i + n <= len(new):
        chunk = new[i:i + n]
        if not re.search(r"[.,!?…'\"“”‘’]", chunk) and chunk in old:
            hits.append(chunk)
            i += n
        else:
            i += 1
    return hits


def _dedupe_facts(facts):
    """여러 곳에서 모인 [사실]에 같은 문장이 두 번 들어가면 뒤의 것을 뺀다
    (점검: '인편에 고향에서 편지가 왔다'·'식구들이 굶주린 얼굴로…'·병 증세 문장이 한 장면에 두 번).
    둘째 편지는 '편지가 한 통 더 와 있었다'로."""
    import re
    seen, out = set(), []
    letters = 0
    for f in facts:
        if not isinstance(f, str):
            out.append(f)
            continue
        if f.startswith("인편에 고향에서 편지가 왔다. "):
            letters += 1
            if letters > 1:
                # 둘째 편지: '서툰 글씨는 ○○의 것이었다'도 되풀이하지 않는다
                m = re.match(r"인편에 고향에서 편지가 왔다\. 서툰 글씨는 (.+?)의 것이었다\. ", f)
                f = (f"{m.group(1)}에게서 편지가 한 통 더 와 있었다. " + f[m.end():]) if m else                     "편지가 한 통 더 와 있었다. " + f[len("인편에 고향에서 편지가 왔다. "):]
        parts = re.split(r"(?<=[.!?])\s+(?=[^'\"“‘])", f)
        keep = []
        for s in parts:
            key = s.strip()
            if len(key) > 8 and key in seen:
                continue
            seen.add(key)
            keep.append(s)
        if keep:
            out.append(" ".join(keep))
    # 같은 사람의 '서툰 글씨는 ○○의 것이었다'는 한 장면에 한 번만
    hand = set()
    for k, f in enumerate(out):
        if not isinstance(f, str):
            continue
        for m in list(re.finditer(r"서툰 글씨는 (.+?)의 것이었다\. ", f)):
            if m.group(1) in hand:
                out[k] = out[k].replace(m.group(0), "", 1)
            hand.add(m.group(1))
    return out


def _absent_kin(world, text, npc_ids, facts):
    """장면에 없는 식구가 본문에서 움직이면 그 호칭들 (장터에서 곡식을 파는데 '어머니가 자루 입구를 풀어 보였다')."""
    import re
    if not text or world is None:
        return []
    bare = _unquoted(text)
    ftxt = " ".join(facts or [])
    out = []
    for c in world.characters.values():
        kin = (c.get("family") or {}).get("of_player")
        if not kin or c["id"] in (npc_ids or []) or kin in ftxt or kin in out:
            continue
        # 호칭 + 주격 조사 + 동작 (생각 속에 떠올리는 '어머니 얼굴이 떠올랐다' 같은 것은 두려고 '이/가/는/께서' 뒤 6자 안에 움직임이 있을 때만)
        if re.search(re.escape(kin) + r"(?:가|이|는|께서)\s[^.!?]{0,14}(?:풀어|건넸|쥐|쥔|서 계|서 있|앉아|들고|내밀|웃|말했|말없이|끄덕|보였)", bare):
            out.append(kin)
    return out


def _wrong_numbers(text, facts, world=None):
    """본문에 나온 '○○전' 값 가운데 [사실]·가진 돈에 없는 것 (AI가 곡식 값 114전을 '148전'으로 바꿔 쓰던 것)."""
    import re
    if not text:
        return []
    known = set(re.findall(r"\d[\d,]*(?:\.\d+)?", " ".join(facts or [])))  # '1.3곡'처럼 소수도
    known = {k.replace(",", "") for k in known}
    if world is not None and world.player:
        known.add(str(world.player.get("wealth", "")))
    # 사실의 값끼리 더하거나 곱한 값(값 × 수량, 두 값의 합)은 AI가 셈한 것이니 지어낸 값으로 보지 않는다
    nums = []
    for k in known:
        try:
            nums.append(float(k))
        except ValueError:
            pass
    nums = nums[:40]
    derived = set()
    for i, x in enumerate(nums):
        for y in nums[i:]:
            for v in (x * y, x + y, abs(x - y)):
                derived.add(int(round(v)))
    out = []
    for m in re.finditer(r"(\d[\d,]*)\s?전", _unquoted(text) + " " + " ".join(re.findall(r"[\"“'‘]([^\"”'’]*)[\"”'’]", text))):
        n = m.group(1).replace(",", "")
        if n in known or (n.isdigit() and (int(n) <= 10 or int(n) in derived)) or m.group(0) in out:
            continue
        out.append(m.group(0))
    return out


def _fix_kin(world, text):
    for wrong, right in _kin_wrong(world, text):
        text = text.replace(wrong, right)
    return text


class GameError(Exception):
    pass


def health_text(h):
    if h >= 85:
        return "건강함"
    if h >= 65:
        return "조금 지침"
    if h >= 45:
        return "몸이 무거움"
    if h >= 25:
        return "많이 아픔"
    return "위독함"


def _rel_text(r):
    out = []
    a = r["affection"]
    out.append("깊은 정" if a >= 40 else "호의" if a >= 15 else "덤덤함" if a > -15 else "불쾌함" if a > -40 else "적의")
    if r["trust"] >= 30:
        out.append("믿음")
    if r["fear"] >= 20:
        out.append("두려움")
    if r["resentment"] >= 20:
        out.append("원한")
    if r["respect"] >= 20:
        out.append("존중")
    return ", ".join(out)


def _personality_text(ch):
    p = ch["personality"]
    bits = []
    if p["도덕"] >= 70: bits.append("도리를 중히 여김")
    if p["도덕"] <= 30: bits.append("양심에 거리낌이 적음")
    if p["야망"] >= 70: bits.append("야망이 큼")
    if p["충성"] >= 75: bits.append("한번 섬기면 변치 않음")
    if p["사교"] >= 70: bits.append("사람 사귀기를 좋아함")
    if p["사교"] <= 30: bits.append("남과 잘 어울리지 않음")
    if p["대담"] >= 70: bits.append("대담함")
    if p["대담"] <= 30: bits.append("겁이 많고 신중함")
    return ", ".join(bits + ch["traits"]) or "평범함"


class Game:
    def __init__(self):
        self.world = None
        self.current = None  # {"narration", "choices":[{"id","text"}], "scene_type"}
        self.notice = ""
        self._after_quiz = False

    # ------------------------------------------------ 시작
    def new_game(self, spec):
        self.world = create_world(spec)
        scene = childhood.start(self.world)
        self._present(scene, childhood.candidates(self.world), chosen_text=None)
        return self.view()

    def _world_entry(self, before):
        """어린 시절을 마치고 184년 2월로 들어오는 첫 장면."""
        from engine import opening
        w = self.world
        passed = childhood.finish(w)
        home = REGIONS[w.player["home"]]
        scene = {
            "scene_type": "world_entry",
            "facts": before + passed + [
                f"세월이 흘러 {calendar.format_date(w.date, False)}이 되었다.",
                f"이곳은 {home['province']} {home['name']}. "
                + (home['desc'].split('. ', 1)[-1] if home['desc'].startswith(home['province']) else home['desc']),
                "천하에는 '창천은 이미 죽었으니 황천이 마땅히 서리라'는 노래가 떠돌고 있다.",
                opening.before_uprising_line(w) if w.date < calendar.to_ord(184, 2, 5) else home["situation_184"],
            ],
            "family_present": [],  # 첫 장면에 부모를 끌어들이지 않는다 (사용자 요청)
        }
        hook = opening.start(w)  # 184년 봄, 나를 끌어들이는 첫 사건
        if hook:
            scene["facts"] += hook[0]
            if hook[1]:
                scene["focus_npc"] = hook[1]
            return scene, opening.candidates(w)
        return scene, actions.candidates(w)

    # ------------------------------------------------ 한 턴
    # 고른 일이 주인공을 어디에 데려다 놓는가 (AI가 저녁 저잣거리 장면을 두 장면 뒤 '등잔도 없는 헛간 방'으로 바꾸던 것)
    SPOT_OF = (("look", "저잣거리"), ("rumor", "주막 안"), ("market", "장터"), ("m_", "장터"), ("rest", "집"),
               ("farm_", "집 밭"), ("work", "일터(남의 논밭이나 가게)"), ("trainM", "수련하는 빈터"), ("trainS", "글 읽는 방"),
               ("mil_", "군영"), ("duty_patrol", "골목과 저잣거리 순라 길"), ("duty_gate", "성문 곁"))
    SPOT_RESET = ("wait", "keep:", "travel:", "route:", "trainM90", "trainS90", "trainM180", "trainS180", "work10", "enlist:", "lord:")

    def _mark_spot(self, w, aid, text):
        if w is None:
            return
        if aid.startswith(self.SPOT_RESET):
            w.flags.pop("spot", None)
            return
        if aid == "m_leave":
            w.flags["spot"] = {"name": "장터를 막 나선 길", "date": w.date}
            return
        for pre, spot in self.SPOT_OF:
            if aid.startswith(pre):
                w.flags["spot"] = {"name": spot, "date": w.date}
                return
        # 말 걸기·대화·작은 행동은 자리를 옮기지 않는다 (있던 자리 그대로)

    def _spot_line(self, w):
        sp = w.flags.get("spot")
        if not sp or w.date - sp.get("date", -99) > 1 or w.phase not in ("world", "market"):
            return ""
        return (f"[지금 있는 자리] {sp['name']} (앞 장면에서 이어진 자리다. [사실]에 자리를 옮긴다는 말이 없으면 "
                "이 자리를 그대로 지킬 것. 방·헛간·집 안 같은 다른 곳으로 슬쩍 바꾸지 말 것)")

    def choose(self, index, force=False):
        w = self.world
        if w is None or self.current is None:
            raise GameError("진행 중인 게임이 없어요.")
        if w.phase == "dead":
            raise GameError("이 삶은 이미 끝났어요. 저장 파일을 불러오세요.")
        if w.phase == "quiz":
            raise GameError("먼저 문제를 풀어야 해요.")
        timed_out = index == -1 and self.current.get("timer")
        if not timed_out and not 0 <= index < len(self.current["choices"]):
            raise GameError("잘못된 선택이에요.")
        st = settings.public_settings()
        if st["has_key"] and settings.usage_status()["blocked"] and not force:
            return {"limit_reached": True, "usage": settings.usage_status()}

        if timed_out:
            # 시간 안에 고르지 못하면 성격대로 몸이 먼저 움직인다
            aid = battle.default_choice(w) or self.current["choices"][0]["id"]
            choice = {"id": aid, "text": "(머뭇거리는 사이 몸이 먼저 움직였다) " +
                      next((c["text"] for c in self.current["choices"] if c["id"] == aid), "")}
        else:
            choice = self.current["choices"][index]
        aid = choice["id"]
        self._mark_spot(w, aid, choice.get("text", ""))
        # 9단계: 희박한 선택지라면 Java 문제가 먼저 나온다 (풀고 나면 answer_quiz가 이 선택을 이어서 처리)
        if not self._after_quiz and not timed_out and w.phase in ("battle", "duel", "captive", "siege", "world"):
            from engine import javaquiz
            sc = javaquiz.intercept(w, aid, choice["text"], settings.load_settings())
            if sc:
                self.current = {"narration": " ".join(sc["facts"]), "choices": [], "scene_type": "quiz", "title": "", "timer": None}
                w.story.append({"date": calendar.format_date(w.date, False), "choice": choice["text"], "text": self.current["narration"]})
                return self.view()
        if w.phase == "childhood":
            res = childhood.resolve(w, aid)
            nxt = childhood.next_stop(w)
            if nxt:
                scene = dict(nxt)
                scene["facts"] = res["facts"] + nxt["facts"]
                cands = childhood.candidates(w)
            else:
                scene, cands = self._world_entry(res["facts"])
        else:
            if w.phase == "visit":
                scene = visits.resolve(w, aid)
            elif w.phase == "battle":
                scene = battle.resolve(w, aid)
            elif w.phase == "duel":
                scene = battle.duel(w, aid)
            elif w.phase == "challenge":
                scene = battle.challenge(w, aid)
            elif w.phase == "council":
                from engine import council
                scene = council.resolve(w, aid)
            elif w.phase == "prisoner":
                scene = battle.prisoner(w, aid)
            elif w.phase == "captive":
                scene = battle.captive(w, aid)
            elif w.phase == "siege":
                scene = siege.resolve(w, aid)
            elif w.phase == "sack":
                scene = siege.sack(w, aid)
            elif w.phase == "market":
                scene = economy.market_resolve(w, aid)
            elif w.phase == "crime":
                scene = crime.resolve(w, aid)
            elif w.phase == "jail":
                scene = crime.jail_resolve(w, aid)
            elif w.phase == "arrest":
                scene = crime.arrest_resolve(w, aid)
            elif w.phase == "edict":
                from engine import edicts
                scene = edicts.resolve(w, aid)
            elif w.phase == "strat":
                from engine import stratagem
                scene = stratagem.resolve(w, aid)
            elif w.phase == "fork":
                from engine import crossroads
                scene = crossroads.resolve(w, aid)
            elif w.phase == "aftercrime":
                from engine import crime_b
                scene = crime_b.after_resolve(w, aid)
            elif w.phase == "hideout":
                from engine import crime_b
                scene = crime_b.hideout_resolve(w, aid)
            elif w.phase == "opening":
                from engine import opening
                scene = opening.resolve(w, aid)
            elif w.phase == "petition":
                from engine import lords
                scene = lords.resolve(w, aid)
            else:
                talk_with = w.talking_to
                scene = actions.resolve(w, aid)
                if talk_with and aid.startswith("c_") and scene and scene.get("facts"):
                    # 오늘 이 사람과 나눈 일을 적어 둔다: 뒤 장면에서 AI가 앞서 한 말과 어긋나게 쓰지 않게
                    # (AI 판: 방금 태평도를 꾸짖은 어머니가 몇 장면 뒤 '부적 물을 떠다 놓으니 마음이 놓인다')
                    rr = w.rel(w.player_id, talk_with)
                    log = [x for x in (rr.get("talk_today") or []) if x.get("date") == w.date]
                    log.append({"date": w.date, "text": " ".join(scene["facts"])[:160]})
                    rr["talk_today"] = log[-5:]
            from engine import crime_b, lords
            if w.phase in ("battle", "duel", "prisoner", "captive", "siege", "sack", "market", "crime", "jail", "hideout", "petition",
                           "arrest", "aftercrime", "edict", "strat", "fork", "civil", "council", "challenge", "opening"):
                if w.phase in ("jail", "strat", "edict", "fork"):
                    # 기다리는 사이에 일이 벌어져 이 장면으로 넘어왔으면, 그 일(봉서를 든 사자 등)을 [사실]에 넣는다
                    # (넣지 않으면 서술은 '열흘이 흘렀다'뿐인데 선택지만 '봉서를 뜯는다'가 되던 것)
                    scene = dict(scene)
                    scene["facts"] = list(scene.get("facts", [])) + self._drain_witnessed()
                    if w.phase != "jail" and scene.get("scene_type") in ("routine", "time_skip", None):
                        kind = (w.flags.get("strat_scene") or {}).get("kind")
                        scene["scene_type"] = "news" if w.phase == "edict" or (
                            w.phase == "strat" and kind not in ("accused", "surrender", "stolen", "mijo_caught")) else "danger"
                cands = {"battle": battle.candidates, "duel": battle.duel_candidates,
                         "prisoner": battle.prisoner_candidates, "captive": battle.captive_candidates,
                         "siege": siege.candidates, "sack": siege.sack_candidates,
                         "market": economy.market_candidates, "crime": crime.candidates,
                         "jail": crime.jail_candidates, "hideout": crime_b.hideout_candidates,
                         "petition": lords.phase_candidates, "arrest": crime.arrest_candidates,
                         "aftercrime": crime_b.after_candidates, "edict": __import__("engine.edicts", fromlist=["x"]).candidates,
                         "strat": __import__("engine.stratagem", fromlist=["x"]).candidates,
                         "fork": __import__("engine.crossroads", fromlist=["x"]).candidates,
                         "civil": __import__("engine.civil", fromlist=["x"]).case_candidates,
                         "council": __import__("engine.council", fromlist=["x"]).phase_candidates,
                         "challenge": battle.challenge_candidates,
                         "opening": __import__("engine.opening", fromlist=["x"]).candidates}[w.phase](w)
                self._present(scene, cands, chosen_text=choice["text"])
                return self.view()
            if w.phase != "dead":
                simulation.catch_up(w)
            scene = dict(scene)
            scene["facts"] = list(scene.get("facts", [])) + self._drain_witnessed()
            from engine import goals
            g_line = goals.check_progress(w)
            if g_line:
                scene["facts"].append(g_line)
            from engine import breaking
            brk = breaking.take(w)
            if brk:
                # 큰 소식이 닿아 하던 일을 멈춘 장면
                if w.phase == "dead":
                    # 죽은 뒤에 '큰 소식이 들려왔다'가 오지 않게, 주인공의 마지막 문장 앞에 넣는다
                    i = next((k for k in range(len(scene["facts"]) - 1, -1, -1) if "숨을 거두었다" in scene["facts"][k]), len(scene["facts"]))
                    scene["facts"] = scene["facts"][:i] + brk + scene["facts"][i:]
                else:
                    scene["facts"] += brk
                if scene.get("scene_type") in ("routine", "time_skip", None):
                    scene["scene_type"] = "news"
            if w.phase == "dead" and not w.flags.get("epilogue_done"):
                # 주인공이 죽으면 끝. 남긴 것들이 어찌 되었는지만 이야기로 덧붙인다.
                w.flags["epilogue_done"] = True
                scene["facts"] += ["그 뒤의 일: " + t for t in life.epilogue(w)]
                scene["scene_type"] = "death"
            if w.phase == "dead":
                cands = [{"id": "end", "label": "끝", "hint": ""}]
            elif w.phase == "visit" and w.visit:
                if not w.visit.get("intro_done"):
                    w.visit["intro_done"] = True
                    scene["facts"] += visits.intro(w)
                    scene["focus_npc"] = w.visit["npc"]
                scene["scene_type"] = "visit"
                cands = visits.candidates(w)
            else:
                scene, cands = self._maybe_visit(scene)
        self._present(scene, cands, chosen_text=choice["text"])
        return self.view()

    def _maybe_visit(self, scene):
        w = self.world
        if w.phase == "captive":
            return scene, battle.captive_candidates(w)
        if w.phase == "arrest":
            scene["scene_type"] = "danger"
            return scene, crime.arrest_candidates(w)
        if w.phase == "edict":
            from engine import edicts
            scene["scene_type"] = "news"
            return scene, edicts.candidates(w)
        if w.phase == "fork":
            from engine import crossroads
            scene["scene_type"] = "danger"
            return scene, crossroads.candidates(w)
        if w.phase == "strat":
            from engine import stratagem
            scene["scene_type"] = "danger" if (w.flags.get("strat_scene") or {}).get("kind") in ("accused", "surrender", "stolen", "mijo_caught") else "news"
            return scene, stratagem.candidates(w)
        if w.phase == "aftercrime":
            from engine import crime_b
            scene["scene_type"] = "crime"
            return scene, crime_b.after_candidates(w)
        if w.phase == "jail":
            scene["facts"] = scene["facts"] + crime.jail_intro(w)
            scene["scene_type"] = "jail"
            return scene, crime.jail_candidates(w)
        if w.pending_sack and w.phase == "world":
            s = siege.sack_scene(w)
            scene["facts"] = scene["facts"] + s["facts"]
            scene["scene_type"] = "sack"
            return scene, siege.sack_candidates(w)
        if w.pending_siege and w.phase == "world" and not w.encounter:
            w.talking_to = None
            s = siege.scene(w)
            scene["facts"] = scene["facts"] + s["facts"]
            scene["scene_type"] = "siege"
            return scene, siege.candidates(w)
        if w.pending_battle and w.phase == "world" and not w.encounter:
            pb, w.pending_battle = w.pending_battle, None
            w.talking_to = None
            w.visit = None
            start = battle.start(w, pb["a"], pb["b"], hook=pb.get("hook"))
            scene["facts"] = scene["facts"] + start["facts"]
            scene["scene_type"] = start.get("scene_type", "battle")
            scene["timer"] = start.get("timer")
            if start.get("focus_npc"):
                scene["focus_npc"] = start["focus_npc"]
            if w.phase == "challenge":  # 싸움 머리에 적장이 도발했다: 어떻게 받을지부터
                return scene, battle.challenge_candidates(w)
            return scene, battle.candidates(w)
        if w.visit and w.phase == "world" and not w.talking_to and not w.encounter:
            w.phase = "visit"
            npc = w.visit["npc"]
            w.rel(w.player_id, npc)["met"] = True
            w.visit["intro_done"] = True
            scene["facts"] = scene["facts"] + visits.intro(w)
            scene["scene_type"] = "visit"
            scene["focus_npc"] = npc
            return scene, visits.candidates(w)
        return scene, actions.candidates(w)

    def _matters(self, ev):
        """그 일이 주인공에게 의미가 있나: 아는 사이(식구·벗·맞수·전우·정든 사람)나 이름난 사람의 일, 큰일."""
        w = self.world
        if ev["type"] in ("history", "join", "battle_end", "capture", "army_rank", "renown"):
            return True
        for cid in ev.get("participants", []):
            c = w.characters.get(cid)
            if not c or cid == w.player_id:
                continue
            r = w.rel(w.player_id, cid)
            if set(r.get("types") or []) & {"가족", "벗", "맞수", "전우", "동지", "부부", "친구"}:
                return True
            if r.get("seen") and (w.rel(cid, w.player_id).get("affection", 0) >= 15 or r.get("affection", 0) >= 15):
                return True
            if c.get("historical") and c.get("importance", 3) <= 1 and ev["type"] in ("death", "marriage"):
                return True
        return False

    def _drain_witnessed(self):
        """그사이 플레이어가 보고 들은 일."""
        w = self.world
        items, w.witnessed = w.witnessed, []
        if not items:
            return []
        evmap = {e["id"]: e for e in w.events[-1000:]}
        texts, own, here, plain, kin, minor = [], [], [], [], [], []
        kin_labels = {c["family"]["of_player"] for c in w.characters.values()
                      if c.get("alive") and c.get("family", {}).get("of_player")}
        for it in items:
            if isinstance(it, dict) and not it.get("here") and not it.get("raw") and not it.get("plain") \
                    and any(it.get("text", "").startswith(k + s) for k in kin_labels for s in ("이 ", "가 ", "은 ", "는 ", "의 ")):
                kin.append(it["text"])  # '딸이 앓아누웠다' '아버지가 어느새 머리가 세었다': 식구 일은 소문 줄에 끼우지 않는다
                continue
            if isinstance(it, dict):
                if it.get("here"):
                    here.append(it["text"])  # 그 자리에서 직접 본 역사 사건
                elif it.get("plain"):
                    plain.append(it["text"])  # 주인공 제 몸에 일어난 일 (앓음·나음·죽음): 남의 소문처럼 붙이지 않는다
                else:
                    (own if it.get("raw") else texts).append(it["text"])  # raw: 주인공이 겪은 일을 흐름째로 (소문처럼 붙이지 않는다)
                continue
            ev = evmap.get(it)
            if not ev:
                continue
            text = w.render(ev["facts"][0])
            if ev["type"] in ("death", "illness") and any((w.characters.get(c) or {}).get("family", {}).get("of_player") for c in ev.get("participants", [])):
                kin.append(text)
                w.add_chronicle(text)
                continue  # 식구의 죽음은 남의 소문들 사이에 날짜를 달아 끼워 넣지 않는다
            if ev["type"] in ("death", "marriage", "birth", "join", "history"):
                w.add_chronicle(text)
            if not self._matters(ev):
                minor.append(text)  # 나와 상관없는 사람의 자잘한 일: 한 줄로 묶는다
                continue
            _, m, d = calendar.from_ord(ev["date"])
            texts.append(f"({m}월 {d}일) {text}")
        # '아무개가 난리를 피해 ○○ 쪽으로 길을 떠났다'가 대여섯 줄 쌓이면 한 줄로 묶는다
        import re
        flee_re = re.compile(r"^\(\d+월 \d+일\) (.+?)(?:이|가) 난리를 피해 (.+?) 쪽으로 길을 떠났다\.$")
        flee = {}
        for t in texts:
            m = flee_re.match(t)
            if m:
                flee.setdefault(m.group(2), []).append(m.group(1))
        if any(len(v) >= 3 for v in flee.values()):
            keep = []
            done = set()
            for t in texts:
                m = flee_re.match(t)
                if m and len(flee[m.group(2)]) >= 3:
                    dest = m.group(2)
                    if dest not in done:
                        done.add(dest)
                        names = list(dict.fromkeys(flee[dest]))
                        who = ", ".join(names[:3]) + (" 말고도 여러 사람" if len(names) > 3 else "")
                        keep.append(f"난리를 피해 {dest} 쪽으로 짐을 싸 떠나는 사람이 줄을 이었다. "
                                    f"{josa(who, '이/가')} 고을을 떠났다.")
                    continue
                keep.append(t)
            texts = keep
        # 같은 문장(이름 없는 '갓난아이가 굶주려 숨을 거두었다' 등)이 날짜만 달리해 되풀이되면 한 줄로 묶는다
        seen_body, merged = {}, []
        for t in texts:
            body = t.split(") ", 1)[-1] if t.startswith("(") else t
            if body in seen_body:
                seen_body[body] += 1
                continue
            seen_body[body] = 1
            merged.append(t)
        texts = [t + (f" 이런 일이 {seen_body[t.split(') ', 1)[-1] if t.startswith('(') else t]}곳에서 있었다."
                      if seen_body[t.split(') ', 1)[-1] if t.startswith('(') else t] > 1 else "") for t in merged]
        out = [f"그사이 있었던 일: {t}" for t in texts[-4:]]
        rest = len(texts) - 4 + len(minor) if len(texts) > 4 else len(minor)
        if rest >= 3:  # 한두 가지 자잘한 일은 굳이 말하지 않는다
            out.append("그 밖에도 고을에서는 자잘한 일들이 있었다. 누가 떠났다느니 앓는다느니 하는 이야기였다.")
        # 주인공의 죽음은 맨 끝에 (그사이 있었던 남의 일 뒤에 묻히지 않게)
        last = [t for t in plain if "숨을 거두었다" in t]
        plain = [t for t in plain if t not in last]
        return here + plain + [("그러던 어느 날의 일이다. " if k == 0 else "그 뒤에도 일이 있었다. ") + t for k, t in enumerate(own[-2:])] + out + kin + last

    # ------------------------------------------------ 서술
    def _scene_npcs(self, scene):
        w = self.world
        ids = []
        for key in ("focus_npc",):
            if scene.get(key):
                ids.append(scene[key])
        ids += scene.get("also_npc", []) or []
        if w.duel:
            ids.append(w.duel["foe"])
        if w.prisoner:
            ids.append(w.prisoner["cid"])
        ids += scene.get("family_present", []) or []
        if w.talking_to:
            ids.append(w.talking_to)
        if w.visit:
            ids.append(w.visit["npc"])
        seen = []
        for i in ids:
            if i and i not in seen and i in w.characters:
                seen.append(i)
        return seen[:5]

    def _build_scene_text(self, scene, cands, chosen_text):
        w = self.world
        p = w.player
        loc = p["location"]
        marching = None
        if not loc:
            # 행군 중에는 자리가 비어 있다 (AI 서술에서 REGIONS[None]으로 멈추던 것): 가는 곳을 기준으로 쓴다
            a = military.army_of(w, p["id"])
            dest = ((a or {}).get("marching") or {}).get("dest")
            loc = dest if dest in REGIONS else p.get("home")
            marching = f"행군하는 길 위 ({REGIONS[loc]['province']} {REGIONS[loc]['name']} 쪽으로 가는 중)" if dest in REGIONS else "길 위"
        region = REGIONS[loc]
        if marching and not scene.get("place"):
            scene = dict(scene, place=marching)
        stype = scene.get("scene_type", "routine")
        guide = LENGTH_GUIDE.get(stype, LENGTH_GUIDE['routine'])
        focus = w.characters.get(scene.get("focus_npc")) if scene.get("focus_npc") else None
        if stype == "first_meeting" and focus and (focus.get("historical") or focus.get("importance", 3) <= 1):
            guide = "중요한 인물과의 첫 만남이다. 가장 인상적인 특징 몇 가지를 골라 얼굴, 차림, 몸짓, 그 자리의 공기를 6~9문장으로 그린다. 기록된 특징을 모두 나열하지 말 것. 인물의 첫마디는 그 인물다운 말투로."
        elif stype in ("routine", "time_skip") and not scene.get("focus_npc"):
            guide += " 같은 말을 되풀이하지 말고, 철과 시간의 감각을 한 줄 담을 것."
        lines = [
            f"[장면 종류] {stype}",
        ]
        if scene.get("title"):
            lines.append(f"[장면 제목] {scene['title']} — 본문은 반드시 이 장면을 그릴 것")
        lines += [
            f"[분량 지시] {guide}",
            f"[때] {calendar.format_date(w.date, False)}, {calendar.season(w.date)}, {w.part_text()}",
            *(["[세상 형편] 아직 황건의 난(184년 봄) 전이다. 장각의 태평도가 백성 사이에 조용히 퍼지고 있을 뿐, 황건 무리나 난리는 아직 없다. "
               "'무리가 일어났다'는 소문도 아직 쓰지 말 것 (봉기는 2월 초에 일어난다. 지금은 태평도 도인이 드나든다는 낮은 수군거림 정도. "
               "'갑자년에 무슨 일이 난다더라'는 말은 이미 여러 번 나왔으니 쓰지 말 것). "
               "영제의 조정은 환관이 쥐고 벼슬을 돈으로 판다."] if w.date < calendar.to_ord(184, 2, 5) else []),
            f"[곳] {scene.get('place') or (region['province'] + ' ' + region['name'] + ' ' + region['seat'])}",
            *([self._spot_line(w)] if self._spot_line(w) and not scene.get("place") else []),
            *(["[어린 시절 장면] 부모를 장면마다 끌어들이지 말 것. [등장 인물]에 없는 식구는 쓰지 말고, "
               "아이 자신과 또래·마을·그 해의 일에 집중할 것."] if stype == "childhood" else []),
            # 어린 시절 장면 제목은 '열네 살, …'처럼 나이를 박아 둔다. 세는나이(+1)를 주면 '어느새 열다섯이 되어'가 나오던 것
            *([f"[나이] 지금 {w.age_of(p['id'])}살 (장면 제목의 나이와 똑같이 쓸 것). 아직 아이(소년·소녀)다. 어른 대접을 한다고 쓰지 말 것."]
              if stype == "childhood" and w.age_of(p["id"]) < 15 else
              [f"[나이] 지금 {w.age_of(p['id'])}살 (장면 제목의 나이와 똑같이 쓸 것). 한나라에서는 열다섯부터 나라가 어른과 같이 산부(인두세)를 매기고, "
               "일과 혼인도 어른 몫으로 친다. 그러니 마을 어른들이 이제 아이로 보지 않는 것이 자연스럽다. "
               "(사족 집안의 정식 관례는 스무 살 무렵이지만, 그것은 예법일 뿐 평민의 삶에서는 이미 어른이다.)"]
              if stype == "childhood" else []),
            "",
            "[플레이어]",
            f"- 이름: {p['name']}" + (f" (자: {p['courtesy']})" if p.get("courtesy") else ""),
            f"- 성별: {'여성' if p['gender'] == 'female' else '남성'}",
        ]
        if not w.immortal and stype != "childhood":  # 어린 시절은 위 [나이] 줄 하나로 (두 나이가 엇갈리지 않게)
            lines.append(f"- 나이: {w.age_of(p['id']) + 1}세(세는나이)")
        lines += [
            f"- 신분: {p['status']}" + (f", 하는 일: {p['occupation']}" if p.get("occupation") else ""),
            f"- 소속: {p.get('faction') or '없음'}",
            f"- 관직: {office_title(p.get('office')) or '없음'}",
            f"- 군에서의 자리(지휘권): {military.command_text(w, p['id'])}",
            *([f"- 군에서의 대접: {military.rank_of(w, p['id'])}은 군사를 거느리는 장교다. 조련에서는 창을 배우는 쪽이 아니라 군사를 세워 호령하는 쪽이고, "
               "십장·병졸은 그에게 몸을 굽히고 '나리'라 부른다. 신병처럼(창이 손에 설다, 십장에게 꾸중을 듣는다, 흙을 져 나른다) 그리지 말 것"]
              if military.rank_of(w, p["id"]) in ("둔장", "군후", "군사마", "교위", "중랑장", "편장군") else []),
            f"- 몸 상태: {health_text(p['health'])}",
            self._player_looks_line(scene, stype),
            f"- 현재 상태: {', '.join(A.describe_current(p['appearance']))}",
            f"- 가진 돈: {p['wealth']}전",
        ]
        from engine import urges
        from engine import goals, arms
        if w.phase != "childhood":
            lines.append(f"- 품은 뜻: {goals.line(w)} (말로만 비칠 것. 단계 이름을 그대로 읊지 말 것)")
            lines.append(f"- 손에 든 무기·말: {arms.line(w)} (싸움·수련 장면에서 이 무기로 그릴 것)")
        from engine import duty, situation
        dline = duty.context_line(w) if w.phase != "childhood" else ""
        if dline:
            lines.append(f"- 처지: {dline}")
        if w.phase != "childhood":
            from engine import edicts
            lines.append(f"- {edicts.context_line(w)}")
            from engine import stratagem
            sline = stratagem.context_line(w)
            if sline:
                lines.append(f"- {sline}")
            from engine import crossroads
            xline = crossroads.context_line(w)
            if xline:
                lines.append(f"- {xline}")
            from engine import civil, council
            for extra in (civil.context_line(w), council.context_line(w)):
                if extra:
                    lines.append(f"- {extra}")
            # 요즘 들은 큰 소식: 고을 사람들도 다 안다 (황건 봉기가 막 알려진 날 주모가 '오늘은 아무 소식 없소', '황건이 마을을 훑고 간 뒤로'라 하던 것)
            news = {n["id"]: n for n in w.news}
            fresh = [(h, news[h["id"]]) for h in w.heard_news[-6:] if h["id"] in news and w.date - h.get("date", -10 ** 6) <= 30]
            for h, n in fresh[-1:]:
                ago = w.date - h["date"]
                when = "오늘" if ago <= 0 else f"{ago}일 전"
                # 장면마다 '누런 두건 이야기가 낮게 오갔다'가 붙던 것: 알고만 있고, 그 이야기가 나올 자리에서만 쓴다
                lines.append(f"- (참고) 요즘 고을 사람들이 아는 소식({when}에 들음): {(n['distorted'] if h.get('distorted') else n['text'])[:100]} "
                             "— 누가 소식을 물을 때나 이 장면과 닿을 때만 쓰고, 장면마다 배경 소리로 되풀이하지 말 것. 그보다 오래된 일처럼 쓰지 말 것")
        st_words = {"released": "막 옥에서 풀려나 매 맞은 몸이다 (몸을 사리고, 사람들 눈치를 본다)",
                    "hurt": "몸이 많이 상해 있다", "suspect": "관아가 그를 의심하고 이웃을 돌며 묻고 다닌다 (속으로 쫓기는 기분)",
                    "wanted": "방이 붙은 쫓기는 몸이다"}
        st = [st_words[k] for k in ("released", "hurt", "suspect", "wanted") if k in situation.tags(w)] if w.phase != "childhood" else []
        if st:
            lines.append("- 지금 처지: " + "; ".join(st))
        mind = urges.mind_line(w) if w.phase != "childhood" else ""
        if mind:
            lines.append(f"- 속마음: {mind}")
        if chosen_text:
            lines += ["", f"[이번에 플레이어가 고른 행동] {chosen_text}"]
            if stype == "childhood":
                lines.append("  (몇 해 전 그 장면에서 고른 일이고, 그 뒤 지금까지 몇 해 동안 꾸준히 해 온 일이다. 엔진은 그 세월만큼 몸과 머리에 쌓인 것으로 친다. "
                             "그러니 첫머리 한두 문장으로 그 길에 들어선 일과 그 세월 동안 몸에 붙은 것을 그릴 것. 그 길이 막히거나 실패한 것으로 그리지 말 것. "
                             "다치거나 죽는 큰일도 지어내지 말 것)")
            if stype == "world_entry":
                lines.append("  (어른이 되던 무렵 고른 길이고, 그 뒤 지금까지 그렇게 살아왔다. 첫머리 한두 문장으로 그 세월을 맺고 184년의 지금으로 넘어올 것)")
        elif stype == "childhood":
            lines += ["", "[첫 장면] 이야기의 맨 처음이다. 앞 장면이 없으니 '지난 일'을 지어내지 말고, [사실]의 첫 줄(태어난 해와 곳)로 시작해 "
                      "젖먹이 시절을 한두 문장으로 훌쩍 넘긴 뒤 지금 이 순간을 그릴 것."]
        lines += ["", "[사실] (엔진이 정한 것. 그대로 따를 것)"] + [f"- {f}" for f in scene.get("facts", [])]
        from engine import towns
        inc = towns.active(w) if w.phase == "world" and not w.talking_to else None
        if inc and any(c["id"].startswith("inc:") for c in cands):
            # 벗이 관아에 끌려가는 일이 났는데 서술은 수련 이야기뿐이고 선택지만 '옥 담을 넘는다'가 되던 것
            lines.append(f"- [지금 눈앞의 일] {inc['text']} (선택지가 이 일을 두고 고르는 것이다. 본문 끝부분에 반드시 그릴 것)")
        for x in scene.get("must_show") or []:
            # 뒷산 모임: AI가 도인이 일을 맡기는 말·이틀 동안 한 일을 빼먹고 선택지만 '장정 패에 이름을 올린다'가 되던 것
            lines.append(f"- [반드시 그릴 것] {x} (빼먹지 말 것. 대사는 뜻을 살려 그대로)")
        if w.phase != "childhood" and p.get("location") and p.get("home") and p["location"] != p["home"]:
            lines.append(f"- [객지] 주인공은 고향({REGIONS[p['home']]['name']})을 떠나 이곳에 머무는 나그네다. "
                         "'집으로 돌아간다', '집 마당'처럼 고향 집에 있는 듯 쓰지 말 것 (묵는 곳은 주막·객사·남의 헛간)")

        npc_ids = self._scene_npcs(scene)
        if not npc_ids and stype != "childhood":
            # 장터에서 곡식을 파는데 '아버지가 고삐를 쥔 채 서 계셨다'를 지어내던 것
            lines += ["", "[등장 인물] 곁에 아는 사람은 없다. 식구·벗·아는 사람을 지어 넣지 말 것 ([사실]에 나온 사람만 예외)"]
        if npc_ids:
            lines += ["", "[등장 인물] (이 자리에 있는 아는 사람은 아래뿐. 여기 없는 식구·벗을 새로 끌어들이지 말 것. [사실]에 나온 사람은 예외)"]
            for nid in npc_ids:
                ch = w.characters[nid]
                r = w.rel(p["id"], nid)
                r_back = w.rel(nid, p["id"])
                first = not r.get("seen")
                lines.append(f"* 호칭: {w.display_name(nid)}" + ("" if r["knows_name"] else " (플레이어는 아직 이름을 모름. 이름을 쓰지 말 것)"))
                if ch.get("family", {}).get("of_player"):
                    kin = ch["family"]["of_player"]
                    # 이름을 안 주면 AI가 앞 장면의 다른 사람 이름을 갖다 붙인다 ('아버지 서무')
                    lines.append(f"  - 플레이어의 {kin}. 이름은 {ch['name']}. 서술에서는 '{kin}'라고만 부르고, "
                                 f"다른 등장인물의 이름을 {kin}에게 붙이지 말 것")
                    if ch["family"]["of_player"] in ("아버지", "어머니", "할아버지", "할머니"):
                        # 어머니가 자식에게 '자네도 입을 조심하게' 하던 것
                        lines.append("  - [말씨] 부모는 자식에게 해라체로만 ('얘야', '~하거라', '~느냐', '~구나'). '자네', '~하게', '~하오'는 쓰지 말 것")
                    if p.get("army") and not ch.get("army"):
                        # 군영 막사 뒤에서 아버지가 나뭇가지를 줍던 것: 식구는 군영에 없다
                        lines.append("  - 주인공은 군에 매인 몸이다. 군이 고향 가까이 진을 친 틈에 잠깐 짬을 내 집에 들른 참이다 "
                                     "(이 식구는 군영 안에 있지 않다. 만나는 곳은 고향 집이다)")
                elif w.who(nid):
                    lines.append(f"  - 플레이어의 {w.who(nid)} (고향 사람)")
                    if first and r["knows_name"]:
                        lines.append("  - [처음 등장] 플레이어는 어릴 적부터 아는 사이지만 이야기에는 처음 나온다. "
                                     f"이름만 툭 던지지 말고 '{w.who(nid)} {ch['name']}'처럼 누군지 한 마디로 밝힐 것")
                lines.append(f"  - 성별/나이: {'여성' if ch['gender'] == 'female' else '남성'}, {w.age_of(nid) + 1}세 무렵")
                if first:
                    lines.append("  - [첫 만남] 얼굴과 분위기를 자세히 묘사할 것:")
                    lines += [f"    {d}" for d in A.describe_full(ch["appearance"])]
                else:
                    lines.append(f"  - [대표 특징] {', '.join(A.describe_signature(ch['appearance']))}")
                lines.append(f"  - [현재 상태] {', '.join(A.describe_current(ch['appearance']))} "
                             "(낱말을 그대로 옮겨 적지 말고 몸짓·말끝으로 보일 것. 같은 표정 문구를 두 번 쓰지 말 것)")
                hw = A.headwear(ch)
                if hw:
                    lines.append(f"  - [머리쓰개·관복] {hw}")
                expr = looks.expression_line(w, ch)
                if expr:
                    lines.append(f"  - [지금의 표정·몸짓] {expr}")
                lines.append(f"  - [성격] {_personality_text(ch)}")
                if ch.get("speech"):
                    lines.append(f"  - [말투] {ch['speech']}")
                if not ch.get("historical"):
                    lines.append(f"  - [플레이어를 부르는 말] {looks.address_to_player(w, ch)} "
                                 "(부를 때 말머리에 붙이는 말이다. 이름이 아니니 '~가', '~를'처럼 문장 속 주어·목적어로 쓰지 말 것. "
                                 "가리킬 때는 '그쪽', '댁', '자네' 등 그 사이에 맞는 말로)")
                if ch.get("location") == p.get("home") and loc == p.get("home") and \
                        (ch.get("home") == p.get("home") or ch.get("historical")):
                    lines.append("  - 플레이어는 이 고을 토박이다 ('먼 길 오셨소'처럼 타지 손님으로 대하지 말 것)")
                if w.age_of(nid) < 15:
                    lines.append("  - 아이다. 아이답게만 묘사할 것 (어른의 꾸밈이나 성숙함을 암시하는 표현 금지)")
                if w.age_of(nid) < 18 and w.age_of(p["id"]) < 16:
                    # 열 살짜리 벗이 '자네, 들었나'·'이보시오, 해가 바뀌면…' 하던 것
                    lines.append("  - [말씨] 주인공도 이 아이도 아직 아이다. 또래끼리 쓰는 아이 말투로만: 이름을 부르고 반말 "
                                 "('항연아, 너 들었어?', '~래', '~하자', '~했냐'). '자네', '이보시오', '그대', '~하오', '~하게', '~소' 는 쓰지 말 것")
                elif w.age_of(p["id"]) < 16 and w.age_of(nid) >= 18 and not ch.get("family", {}).get("of_player"):
                    lines.append("  - [말씨] 주인공은 아직 아이다. 어른은 아이에게 하듯 해라체('얘야', '~하거라', '~느냐')로 말한다. 주인공을 어른처럼 높이지 말 것")
                if ch.get("office"):
                    lines.append(f"  - 관직(세상에 알려진 것): {office_title(ch['office'])}")
                elif ch.get("occupation"):
                    lines.append(f"  - 하는 일(겉으로 보이는 것): {ch['occupation']}")
                lines.append(f"  - 플레이어를 대하는 마음(겉으로 드러나는 정도만 표현): {_rel_text(r_back)}")
                today = [x["text"] for x in (r.get("talk_today") or []) if x.get("date") == w.date]
                if today:
                    lines.append("  - [오늘 이 사람과 이미 있었던 일] " + " / ".join(today[-4:])
                                 + " (이 사람이 앞서 한 말·보인 마음과 어긋나게 쓰지 말 것. 꾸짖었으면 아직 그 마음이 남아 있다)")
                lt = r.get("last_talk")
                if lt and w.date - lt["date"] <= 360:
                    lines.append(f"  - [지난번 나눈 이야기] {calendar.format_date(lt['date'], False)}: {lt['text']} (이어지는 사이로 그릴 것)")
                from engine import renown
                heard = renown.hear(w, ch)  # 싸움터의 소문을 들은 사람: 존경·동경 또는 미움·두려움
                if heard:
                    lines.append(f"  - [소문] {heard}")
                if (ch.get("shaken") or {}).get("by") == p["id"]:
                    lines.append("  - [지금 상태] 얼마 전 플레이어에게 몹쓸 일을 당했다. 플레이어를 보면 몸이 굳고 눈을 피하며 손이 떨리고 말을 잇지 못한다. "
                                 "가까이 오면 뒷걸음질 친다. 아무 일 없었던 것처럼 평온하게 그리지 말 것.")
                elif r_back.get("fear", 0) >= 40:
                    lines.append("  - [지금 상태] 플레이어를 몹시 두려워한다. 눈을 마주치지 못하고 말끝이 떨린다.")
                if ch.get("historical"):
                    lines.append(f"  - 역사 인물({ch['source']}). 연의를 아는 사람이 보아도 그 인물답게.")
                if not first and (w.display_name(nid) in "".join(s["text"] for s in w.story[-2:])
                                  or w.date - r.get("eyed", -10 ** 6) <= 1):
                    # 이름 없이 '한 사내'로 그렸던 사람도 어제오늘 본 사람이면 (AI 판: 장사꾼 생김새를 두 장면 내리 길게, 서로 다르게 그렸다)
                    # 항연 판: 서무의 '입술이 안으로 말려 들어갔다'가 세 장면 내리 나왔다
                    lines.append("  - 이 사람의 생김새·버릇은 바로 앞 장면들에서 이미 그렸다. 이번에는 버릇(입술·눈·점 따위)과 "
                                 "생김새를 다시 그리지 말고, 말과 행동으로만 보여 줄 것")
        recent = [s["text"] for s in w.story[-1:]]
        if recent and stype == "childhood":
            # 어린 시절은 장면 사이에 몇 해가 흐른다. 앞 장면 글을 베끼지 않게 짧게만 알려 준다
            lines += ["", "[앞 장면] (몇 해 전의 일이다. 그 문장·묘사·배경을 다시 쓰지 말고, [사실]의 새 상황을 처음부터 그릴 것)"] + \
                     [f"…{t[-120:]}" for t in recent]
        elif recent:
            lines += ["", "[직전 이야기] (이어지게 쓸 것, 반복하지 말 것)"] + [f"…{t[-300:]}" for t in recent]
        used = _used_images([s["text"] for s in w.story[-3:]])
        if used:
            lines += ["", "[최근 세 장면에서 이미 쓴 묘사] (같은 버릇·냄새·맛·소리·빛을 또 쓰지 말 것. 필요하면 다른 감각으로)"] + \
                     [f"- {u}" for u in used]
        prev = (w.flags.get("shown_hist") or [[]])[-1]
        lines += ["", "[행동 후보] (이 중 지금 장면에 정말 어울리는 것만 3~5개 고를 것. 맞는 것이 셋뿐이면 셋만. 억지로 채우지 말 것. 직전 장면에서 보여 준 것("
                  + (", ".join(prev) or "없음") + ")과 되도록 겹치지 않게, 지금 장면에서 이어지는 것을 먼저. "
                  "식구(부모)에게 말 걸기는 꼭 필요할 때만)"]
        lines += [f"- {c['id']}: {c['label']} ({c['hint']})" for c in self._trim_cands(cands)]
        lines.append("※ 고르는 법: 방금 쓴 장면과 지금 처지(어디에 있고, 몸이 어떻고, 무슨 일이 막 있었는지)에 맞는 것만 고를 것. "
                     "앞뒤가 안 맞는 후보(붙잡혀 있는데 수련, 막 풀려났는데 남을 괴롭힘, 장면에 나온 적 없는 사람을 겨누는 일)는 고르지 말 것. "
                     "선택지 글을 고쳐 쓸 때도 후보의 뜻(무엇을 하는지)은 바꾸지 말 것.")
        if self._free_ok():
            lines.append("※ 후보 가운데 지금 흐름에 꼭 맞는 것이 모자라면, id를 free1·free2로 하고 이 장면에서 바로 이어지는 작은 행동을 직접 지어 넣어도 된다 "
                         "(누구에게 말을 건넨다, 무엇을 묻는다, 살핀다, 생각에 잠긴다, 자리를 옮긴다 같은 것). "
                         "싸움·죽이기·큰돈·혼인·관직처럼 큰일이 되는 행동은 지어내지 말 것. "
                         "그 시대 그 자리의 사람이 아는 것만으로 쓸 것: 앞으로 일어날 일(봉기 날짜, 누가 이기고 죽는지)을 아는 듯 "
                         "따지거나 되묻는 행동은 쓰지 말 것 (예: '갑자년의 일이 정말 그날 벌어지는지 되묻는다' 금지). "
                         "이미 후보에 있는 '○○에게 말을 건다'와 같은 사람에게 말 거는 행동은 지어 넣지 말 것.")
        if w.talking_to:
            lines.append("※ 지금은 대화 중이다. c_bye(작별)를 반드시 넣을 것.")
        return "\n".join(lines)

    def _player_looks_line(self, scene, stype):
        """주인공의 생김새는 장면마다 넘기지 않는다 (같은 특징을 약방의 감초처럼 되풀이하게 된다).
        어른이 된 첫 장면에서만 넘기고, 흉터·점은 까닭이 [사실]에 있을 때만 쓰게 한다."""
        p = self.world.player
        app = p["appearance"]
        if stype == "world_entry":
            return (f"- 외모 대표 특징: {', '.join(A.describe_signature(app))} "
                    "(이 장면에서 한두 가지만 자연스럽게. 흉터·점·자국은 [사실]에 생긴 까닭이 없으면 쓰지 말 것)")
        facts = " ".join(f for f in scene.get("facts", []) if isinstance(f, str))
        marks = [m for m in app.get("marks") or [] if any(k in facts for k in (m, "흉터", "자국", "다쳐", "상처"))]
        base = [s for s in A.describe_signature(app) if s not in (app.get("marks") or [])]
        return (f"- 외모(참고만): {', '.join(base + marks)} — 주인공의 생김새는 [사실]에 계기(거울·남의 눈·다침)가 있을 때만 한 마디. "
                "장면마다 같은 특징(흉터·점·눈매 등)을 되풀이해 쓰지 말 것")

    def _default_pick(self, cands):
        ranked = self._rank(cands)
        pick, talks, travels = [], 0, 0
        for c in ranked:
            if c["id"].startswith("talk:"):
                talks += 1
                if talks > 1:
                    continue
            if c["id"].startswith("travel:"):
                travels += 1
                if travels > 1:
                    continue
            pick.append(c)
        from engine import duty
        tied = duty.is_soldier(self.world) and not duty.on_leave(self.world)  # 매인 몸: 떠나는 길을 앞세우지 않는다
        if not self.world.talking_to and self.world.phase == "world" and not tied:
            # 이동 선택지가 늘 하나는 보이게
            trav = next((c for c in ranked if c["id"].startswith("travel:")), None)
            if trav and trav not in pick[:5]:
                pick = pick[:4] + [trav]
        pick = pick[:5]
        for keep in MUST_KEEP:
            if any(c["id"] == keep for c in cands) and not any(c["id"] == keep for c in pick):
                pick[-1] = next(c for c in cands if c["id"] == keep)
        return _keep_must([{"id": c["id"], "text": c["label"]} for c in pick], cands)

    def _free_ok(self):
        """AI가 장면을 읽고 작은 행동을 지어 넣어도 되는 때 (평소 고을 생활)."""
        w = self.world
        return bool(w) and w.phase == "world" and not w.talking_to

    def _validate_choices(self, ai_choices, cands):
        valid = {c["id"]: c for c in cands}
        out, used = [], set()
        from engine import situation
        free = 0
        for c in ai_choices or []:
            cid, text = c.get("id"), (c.get("text") or "").strip()
            if cid in ("free1", "free2") and text and self._free_ok() and free < 2:
                if any(k in text for k in HINDSIGHT):
                    continue  # 앞일을 아는 듯한 행동 (항연 판: '갑자년의 일이 정말 그날 벌어지는지 되묻는다')
                free += 1
                out.append({"id": situation.remember_free(self.world, text), "text": text[:80]})
                continue
            if cid in valid and cid not in used and text:
                if cid.startswith("talk:") and not self._talk_text_ok(cid, text):
                    text = valid[cid]["label"]  # '마평의 어깨를 두드린다'인데 다른 사람에게 말을 걸던 것: 그 사람을 가리키는 원래 글로
                out.append({"id": cid, "text": text[:80]})
                used.add(cid)
            if len(out) == 5:
                break
        # AI가 고른 것이 셋 이상이면 그대로 둔다 (다섯을 채우려 흐름과 동떨어진 것을 끼워 넣던 것). 셋이 안 되면 셋까지만 채운다
        for c in self._default_pick(cands) + [{"id": c["id"], "text": c["label"]} for c in cands]:
            if len(out) >= 3:
                break
            if c["id"] not in used:
                out.append(c)
                used.add(c["id"])
        out = out[:5]
        # 장면에서 막 마주친 사람에게 말을 거는 길은 꼭 남긴다 (길손을 자세히 그려 놓고 다른 사람에게 말을 거는 선택지만 나오던 것)
        foc = (self._scene_now or {}).get("focus_npc") if hasattr(self, "_scene_now") else None
        fk = f"talk:{foc}" if foc else None
        w = self.world
        # AI가 지어낸 '서무에게 낮은 목소리로 되묻는다'가 이미 있으면 '서무에게 말을 건다'는 겹친다 (항연 판 1·2번 선택지)
        free_txt = " ".join(c["text"] for c in out if c["id"].startswith("ctx:"))
        if free_txt and w:
            def _same(cid):
                try:
                    return cid.startswith("talk:") and w.display_name(int(cid[5:])) in free_txt
                except (ValueError, KeyError):
                    return False
            dup = {c["id"] for c in out if _same(c["id"])}
            if dup and len(out) - len(dup) >= 2:
                out = [c for c in out if c["id"] not in dup]
            if fk and _same(fk):
                used.add(fk)  # 아래에서 다시 끼워 넣지 않게
        if fk and fk not in used and w and w.phase == "world" and not w.talking_to and foc in w.characters \
                and w.characters[foc]["alive"] and w.characters[foc].get("location") == w.player.get("location") \
                and any(c["id"].startswith(("talk:", "look", "rumor", "market", "work")) for c in cands):
            label = valid[fk]["label"] if fk in valid else actions.talk_choice(w, w.characters[foc])["label"]
            if len(out) >= 5:
                out[-1] = {"id": fk, "text": label}
            else:
                out.insert(0, {"id": fk, "text": label})
            used.add(fk)
        for keep in MUST_KEEP:
            if keep in valid and not any(c["id"] == keep for c in out):
                if len(out) < 5:
                    out.append({"id": keep, "text": valid[keep]["label"]})
                else:
                    out[-1] = {"id": keep, "text": valid[keep]["label"]}
        return _keep_must(out, cands, (self.world.flags.get("shown_hist") or []) if self.world else [])

    def _talk_text_ok(self, cid, text):
        """'누구에게 말을 건다'를 AI가 고쳐 쓸 때, 그 사람이 맞는지 (이름, 또는 '사내'·'여인' 같은 가리킴말이 들어 있어야 한다)."""
        w = self.world
        try:
            nid = int(cid.split(":")[1])
        except ValueError:
            return True
        ch = w.characters.get(nid)
        if not ch:
            return True
        if w.rel(w.player_id, nid).get("knows_name"):
            keys = [ch["name"]] + ([ch["family"]["of_player"]] if ch.get("family", {}).get("of_player") else [])
        else:
            dn = w.display_name(nid)
            keys = [dn.split()[-1]] if dn else []
        if not any(k and k in text for k in keys):
            return False
        wrong = ("여인", "아낙", "처녀", "그녀") if ch["gender"] == "male" else ("사내", "장정")
        return not any(x in text for x in wrong)

    def _template_narration(self, scene):
        """API 키가 없을 때의 기본 문장. 엔진의 사실 + 철과 때의 공기 + 인물의 얼굴·표정·말투."""
        w = self.world
        stype = scene.get("scene_type", "routine")
        paras = []
        if stype in ("routine", "time_skip", "arrival", "world_entry") and w.phase not in ("battle", "duel", "siege", "jail"):
            air = looks.air_line(w)
            # 철과 때의 공기는 가끔만: 앞의 세 장면 가운데 하나라도 공기 문장으로 열었으면 건너뛴다
            # (키 없이 하면 '새벽안개가…'가 거의 매 장면 첫 줄에 붙어 맥이 빠지던 것)
            recent = "".join(s["text"][:120] for s in w.story[-3:])
            if air and not any(a in recent for a in looks.AIR.values()):
                paras.append(air)
        paras.append(" ".join(f for f in scene.get("facts", []) if not f.startswith(("(선택)", "[여기서"))))  # AI에게만 주는 지시는 빼고
        paras += looks.battle_color(w, stype)
        for nid in self._scene_npcs(scene):
            ch = w.characters[nid]
            r = w.rel(w.player_id, nid)
            app = ch["appearance"]
            name = w.display_name(nid)
            if not r.get("seen") and w.date < ch.get("birth", 0):
                continue  # 그 장면 시점에는 아직 태어나지 않았다
            if not r.get("seen"):
                hw = A.headwear(ch) if w.age_of(nid) >= 15 else ""
                yellow = ch.get("faction") == "황건"
                armed = ch.get("army") and not app.get("locked") and (app.get("accessory") or "").endswith(("낫", "허리띠", "짚신", "주머니", "전대"))
                desc = A.describe_prose(app, ch["gender"], name, w.age_of(nid),
                                        hair_override="상투 위에 누런 두건을 질끈 동여맸다" if yellow and ch["gender"] == "male" else None,
                                        accessory_override="허리에 찬 환두대도" if armed else None)
                if nid != scene.get("focus_npc") and stype != "first_meeting":
                    # 곁에 스치는 사람은 첫 줄(얼굴과 눈)만. 사람마다 얼굴·머리·버릇·걸음을 다 늘어놓으면
                    # 한 장면에 '성큼성큼 큰 걸음으로 걷는다'가 두세 번 나오고 이야기가 묻힌다.
                    paras.append(desc.split(". ")[0].rstrip(".") + ".")
                    continue
                if hw and not yellow:
                    desc += f" {josa(hw, '이/가')} 그 신분을 말해 주었다."
                if app.get("gait"):
                    desc += f" {app['gait']}."
                paras.append(desc)
            else:
                expr = looks.expression_line(w, ch)
                if w.visit and w.visit.get("type") in ("funeral", "obituary"):
                    expr = None  # 초상집에서 '반갑게 고개를 끄덕여 보였다'가 나오던 것
                facts_txt0 = " ".join(scene.get("facts", []))
                if stype in ("conversation", "fight") or "작별을 고하고 물러났다" in facts_txt0 or \
                        any(k in facts_txt0 for k in ("꾸짖", "코웃음", "얼굴이 굳", "시비를", "돌아섰다", "자리를 떴다", "끌려가",
                                                       "사라질 때까지", "메고 나갔다", "숨을 거두", "세상을 떠났다")):
                    # 점검: 꾸짖은 바로 뒤에 '어머니는 반갑게 고개를 끄덕여 보였다', 이야기 도중 '걸음을 재촉해 다가왔다',
                    # 작별한 뒤 '반갑게 고개를 끄덕여 보였다', 관아에 끌려간 벗이 '차가운 눈으로 대꾸' — [사실]이 반응을 이미 말한다
                    expr = None
                if ch.get("location") != w.player.get("location"):
                    expr = None  # 그 자리에 없는 사람(끌려간 벗 등)의 표정은 그리지 않는다
                if expr and r.get("last_expr") != expr:  # 같은 표정 묘사를 대화마다 되풀이하지 않는다
                    paras.append(expr)
                r["last_expr"] = expr
            if stype in ("conversation", "first_meeting") and nid == scene.get("focus_npc") and ch["alive"] and w.talking_to == nid:
                kind = "greet"
                facts_txt = " ".join(scene.get("facts", []))
                if any(k in facts_txt for k in ("고개를 저었다", "거절", "어렵", "없다고")):
                    kind = "refuse"
                elif any(k in facts_txt for k in ("고맙", "받아 품에", "기뻐")):
                    kind = "thanks"
                line = looks.sample_line(w, ch, kind) if (kind != "greet" or stype != "conversation" or not r.get("greeted_on") == w.date) else None
                if kind == "greet":
                    r["greeted_on"] = w.date
                if line and r.get("seen"):
                    paras.append(f"{josa(name, '이/가')} 말했다. {line}")
        # 점검: 두 사람의 생김새를 그리다 '머리는 상투를 틀고 책(幘)을 썼다.'가 한 장면에 두 번 — 같은 문장은 한 번만
        paras = _dedupe_facts([p for p in paras if p])
        return "\n\n".join(p for p in paras if p)

    IMPORTANT_TYPES = ("battle", "battle_end", "duel", "spar", "siege", "sack", "death", "world_entry", "jail", "crime", "hideout", "news")
    IMPORTANT_VISITS = ("wedding", "birth", "funeral", "obituary", "mutiny", "promotion", "office_fee", "child_match", "concubine")

    def _is_simple(self, scene):
        """섞어 쓰기: 중요한 장면만 주 모델(Sonnet)로, 나머지는 싼 모델(Haiku)로.
        중요한 장면: 역사 인물이 나오는 장면, 전투·일기토·공성·약탈, 혼례·해산·장례·부고, 역사 사건, 범죄와 옥, 죽음, 184년의 첫 장면."""
        w = self.world
        if scene.get("scene_type") in self.IMPORTANT_TYPES:
            return False
        if w.visit and w.visit.get("type") in self.IMPORTANT_VISITS:
            return False
        if any(w.characters[n].get("historical") for n in self._scene_npcs(scene)):
            return False
        facts = " ".join(f for f in scene.get("facts", []) if isinstance(f, str))
        if any(k in facts for k in ("역사", "숨을 거두", "세상을 떠났", "목이 베", "처형")):
            return False
        if w.phase == "dead":
            return False
        return True

    def _rank(self, cands):
        """선택지 순위: 기본 순서 + 직전 두 장면에 보여 준 것은 뒤로 (같은 다섯 개가 되풀이되지 않게) + 약간의 흔들림.
        세계의 난수(world.rng)는 건드리지 않는다."""
        import random
        w = self.world
        hist = (w.flags.get("shown_hist") or []) if w else []
        jitter = random.Random((w.date if w else 0) * 7 + len(w.story if w else []))
        family = {c["id"] for c in w.characters.values() if c.get("family", {}).get("of_player")} if w else set()

        def score(c):
            base = next((i for i, k in enumerate(DEFAULT_ORDER) if c["id"].startswith(k)), 40)
            seen = sum(c["id"] in h for h in hist[-2:])
            if c["id"].startswith("talk:") and c["id"].split(":")[1].isdigit() and int(c["id"].split(":")[1]) in family:
                base += 25  # 식구에게 말 걸기는 가끔만 (부모 이야기만 되풀이되지 않게)
            if c["id"].startswith("keep:"):
                base = -5  # 하던 일 계속하기는 맨 앞
            from engine import goals
            if goals.prefer(w, c["id"]):
                base -= 8  # 품은 뜻에 맞는 일은 앞쪽에
            return base + 14 * seen + jitter.random() * 6
        return sorted(cands, key=score)

    def _remember_shown(self, choices):
        w = self.world
        if not w or not choices:
            return
        hist = w.flags.setdefault("shown_hist", [])
        hist.append([c["id"] for c in choices])
        del hist[:-8]

    def _trim_cands(self, cands, n=10):
        """AI에게 보내는 행동 후보를 상황에 맞는 것 위주로 n개까지만 (요금 절약). 꼭 보여야 할 것은 남긴다."""
        if len(cands) <= n:
            return cands
        ranked = self._rank(cands)
        keep = [c for c in cands if c["id"] in MUST_KEEP]
        out = keep + [c for c in ranked if c not in keep]
        trav = [c for c in ranked if c["id"].startswith("travel:")][:1]
        out = out[:n - len(trav)] + [c for c in trav if c not in out[:n - len(trav)]]
        return out[:n]

    # 밤 모임·막 벌어진 일 한가운데서는 시간을 훌쩍 넘기거나 딴 일을 벌이지 않는다
    # (항연 판: 산마루 밤 모임 바로 뒤에 '한 달 동안 별일 없이 지낸다'·'봄갈이를 한다'가 나왔다)
    TIME_PASS = ("wait", "mil_wait","work1", "work10", "trainM", "trainS", "farm_", "keep:", "land_", "travel:",
                 "enlist:", "job:", "lord:", "market", "m_", "c_court", "c_propose", "life_match", "accuse:", "band_")

    def _hold_time(self, cands):
        w = self.world
        hold = w.flags.get("hold_time") or 0
        if hold <= 0 or w.phase != "world":
            return cands
        w.flags["hold_time"] = hold - 1
        out = [c for c in cands if not c["id"].startswith(self.TIME_PASS)]
        for c in out:
            if c["id"] == "rest":
                c["label"] = "집으로 돌아가 잠자리에 든다"
        out.sort(key=lambda c: c["id"] != "rest")  # 밤이 깊었다: 잠자리에 드는 길을 앞에
        return out

    # 한밤에는 밭일·품팔이·장보기·입대·군주 찾아가기 같은 낮일을 띄우지 않는다 (점검: 밤에 '밭에 나가 김을 맨다')
    NIGHT_OFF = ("farm_", "work1", "work10", "market", "m_", "land_", "enlist:", "lord:", "job:", "look", "cv_", "duty_gate")

    def _distinct_talk(self, cands):
        """같은 호칭의 두 사람에게 말 거는 선택지가 함께 나오면 누군지 가를 말을 붙인다
        (AI 판: '저잣거리 장사꾼에게 말을 건다'가 두 개 — 다른 두 사람인데 플레이어는 가릴 수 없었다)."""
        w = self.world
        groups = {}
        for c in cands:
            if c["id"].startswith("talk:"):
                try:
                    nid = int(c["id"][5:])
                except ValueError:
                    continue
                groups.setdefault(w.display_name(nid), []).append((c, nid))
        for nm, lst in groups.items():
            if len(lst) < 2:
                continue
            used = set()
            for c, nid in lst:
                ch = w.characters[nid]
                age = w.age_of(nid)
                f = ch.get("gender") == "female"
                tag = (("젊은 " if age < 30 else "늙수그레한 " if age >= 50 else "중년의 ") + ("여인" if f else "사내"))
                if tag in used:
                    face = ((ch.get("appearance") or {}).get("face") or "").split(" ")[0]
                    tag = (face + " 얼굴의 " + ("여인" if f else "사내")) if face else tag + " 하나"
                used.add(tag)
                c["label"] = c["label"].replace(nm, f"{nm}({tag})", 1)
        return cands

    def _night_ok_talk(self, cid):
        """한밤에 말을 걸 수 있는 사람: 한집 식구, 그리고 주막에 앉아 있을 때 주막 사람.
        (점검: 한 밤에 장사꾼·아전·약초 캐는 아낙 등 마을 사람 열 명과 차례로 이야기하고,
        그날 밤 산 모임에 간 벗과도 이야기가 되던 것)"""
        w = self.world
        try:
            ch = w.characters[int(cid[5:])]
        except (ValueError, KeyError):
            return False
        if (ch.get("family") or {}).get("of_player") or ch["id"] == w.player.get("spouse"):
            return True
        spot = (w.flags.get("spot") or {})
        return spot.get("name") == "주막 안" and w.date - spot.get("date", -99) <= 1 and "주막" in (ch.get("title") or "")

    def _night_cands(self, cands):
        out = [c for c in cands if not c["id"].startswith(self.NIGHT_OFF)
               and not (c["id"].startswith("talk:") and not self._night_ok_talk(c["id"]))]
        if len(out) < 2:
            return cands
        for c in out:
            if c["id"] == "rest":
                c["label"] = "잠자리에 들어 날이 밝기를 기다린다"
        return out

    def _present(self, scene, cands, chosen_text):
        w = self.world
        self._scene_now = scene
        self.notice = ""
        if w is not None:
            cands = self._distinct_talk(cands)
            cands = self._hold_time(cands)
            if w.phase == "world" and w.part == 3:
                cands = self._night_cands(cands)
        if scene.get("facts"):
            facts = scene["facts"]
            if w is not None:
                # 자리표시('{p:126}')가 풀리지 않은 채 찍히던 것을 막는 그물: 장면에 내보내기 전에 이름으로 바꾼다
                facts = [w.render(f) if isinstance(f, str) and "{p:" in f else f for f in facts]
            import re as _re
            # 점검: '손에 쥔 돈은 0전 남짓이다' → '한 푼도 없다'
            facts = [_re.sub(r"(?<![0-9,])0전 남짓이다", "한 푼도 없다", f) if isinstance(f, str) else f for f in facts]
            # 점검: '하던 일을 멈추었다. 바깥이 소란했다. 그러던 어느 날이었다. (눈앞의 일)… 큰 소식이…' — 소란은 소식 앞으로
            facts = [f.replace("바깥이 소란했다. 그러던 어느 날이었다. ", "그러던 어느 날이었다. ") if isinstance(f, str) else f for f in facts]
            # 점검: '열여드레째 되던 날, 누군가 찾아왔다. 어머니가 앓아누웠다. 황경은…' — 그사이 식구가 앓은 일은
            # 찾아온 사람 이야기 사이에 끼지 않고 그 앞에 둔다
            lead = next((k for k, f in enumerate(facts) if isinstance(f, str) and _re.search(r"(되던 날|이튿날), (누군가 찾아왔다|일이 생겼다)\.$", f)), None)
            if lead is not None:
                sick = [f for f in facts[lead + 1:] if isinstance(f, str) and ("앓아누웠다" in f or "병을 털고 일어났다" in f)]
                if sick:
                    rest = [f for f in facts if f not in sick]
                    facts = rest[:lead] + sick + rest[lead:]
            scene = dict(scene, facts=_dedupe_facts(facts))
        narration, choices = None, None
        if settings.public_settings()["has_key"] and settings.usage_status()["blocked"]:
            self.notice = "오늘 AI 사용 한도를 넘어서 이번 장면은 기본 문장으로 보여드려요."
        elif settings.public_settings()["has_key"]:
            try:
                text = self._build_scene_text(scene, cands, chosen_text)
                simple = self._is_simple(scene)
                ids = [c["id"] for c in self._trim_cands(cands)] + (["free1", "free2"] if self._free_ok() else [])
                narration, ai_choices, _ = claude.narrate(text, ids, simple=simple)
                # 외모 일관성 검사: 기록과 어긋나면 한 번만 고쳐 쓰게 한다
                # 서술자 규칙이 본문에 새어 나오거나('엔진 사실에 따라…') '내가'로 쓰면 한 번 고쳐 쓰게 한다
                bad = _meta_issue(narration or "")
                kin_bad = _kin_wrong(w, narration or "")
                if kin_bad and not bad:
                    bad = "식구에게 엉뚱한 이름을 붙였다(" + ", ".join(x for x, _ in kin_bad) + "). 식구는 호칭('아버지' 등)으로만 부를 것"
                # 집에 있을 때는 식구가 곁에 있는 것이 자연스럽다 ('번 돈을 아버지 앞에 내려놓았다'를 잘못 잡던 것).
                # 장터·저잣거리·주막·군영·객지처럼 식구가 없을 자리에서만 본다
                away = (p_ := w.player).get("army") or (p_.get("location") and p_.get("location") != p_.get("home")) or                     ((w.flags.get("spot") or {}).get("name", "") not in ("", "집", "집 밭") and w.date - (w.flags.get("spot") or {}).get("date", -99) <= 1)
                if not bad and away:
                    ghost = _absent_kin(w, narration or "", self._scene_npcs(scene), scene.get("facts", []))
                    if ghost:
                        bad = "이 자리에 없는 식구(" + ", ".join(ghost) + ")를 장면에 등장시켰다. [등장 인물]과 [사실]에 있는 사람만 쓸 것"
                if not bad:
                    wrong_n = _wrong_numbers(narration or "", list(scene.get("facts", [])) + [c["label"] for c in cands]
                                             + [s["text"] for s in w.story[-2:]], w)
                    if wrong_n:
                        bad = "[사실]에 없는 값을 지어냈다(" + ", ".join(wrong_n[:3]) + "). 돈·값·날수는 [사실]에 적힌 것만 그대로 쓸 것"
                if not bad and w.story:
                    import re as _re
                    facts_flat = _re.sub(r"\s", "", " ".join(scene.get("facts", [])))
                    reps = [h for h in _repeats(narration or "", [s["text"] for s in w.story[-3:]]) if h not in facts_flat]
                    if len(reps) >= 2:
                        bad = "앞 장면들과 같은 구절을 되풀이했다(" + ", ".join(reps[:4]) + "). 같은 묘사 대신 새 행동·새 감각으로"
                if bad:
                    fix = text + f"\n\n[고칠 점] 앞서 쓴 글에 {bad}. 이야기 속 문장만, 2인칭 '당신'으로 다시 쓸 것."
                    n2, c2, _ = claude.narrate(fix, ids, simple=simple)
                    if n2 and not _meta_issue(n2) and not _kin_wrong(w, n2):
                        narration, ai_choices = n2, c2
                    else:
                        narration = _fix_kin(w, _strip_meta(narration or ""))
                    w.log_event("narration_check", [], ["서술 규칙 새어 나옴: " + bad], visibility="secret", source="서술")
                issues = looks.check_text(w, narration or "", self._scene_npcs(scene))
                if issues:
                    fix = text + "\n\n[고칠 점] 앞서 쓴 글이 인물의 외모 기록과 어긋났다. 기록대로 다시 쓸 것:\n" + "\n".join(f"- {x}" for x in issues)
                    narration2, ai_choices2, _ = claude.narrate(fix, ids, simple=simple)
                    if narration2 and not looks.check_text(w, narration2, self._scene_npcs(scene)):
                        narration, ai_choices = narration2, ai_choices2
                    w.log_event("narration_check", [], ["외모 어긋남: " + "; ".join(issues)], visibility="secret", source="서술")
                choices = self._validate_choices(ai_choices, cands)
            except claude.NarratorError as e:
                self.notice = f"{e} 이번 장면은 기본 문장으로 보여드려요."
                narration = None
        else:
            self.notice = "API 키가 없어서 기본 문장으로 보여드리고 있어요. 설정에서 키를 넣으면 소설처럼 서술돼요."
        if not narration:
            narration = self._template_narration(scene)
            choices = self._default_pick(cands)
        narration = _fix_address(narration)
        # 지켜보기만 하는 선택지는 AI가 '창을 곧추세우고 맞붙는다'처럼 고쳐 쓰지 못하게 (싸우는 건 주인공이고 플레이어는 본다)
        for c in choices or []:
            if c["id"] in ("d_watch", "ch_watch"):
                c["text"] = "이어서 본다"
        for nid in self._scene_npcs(scene):
            w.rel(w.player_id, nid)["seen"] = True
            w.rel(w.player_id, nid)["eyed"] = w.date  # 실제로 눈앞에서 본 날 (말로만 들은 사람과 구분)
        if w.phase == "dead":
            choices = []
        self._remember_shown(choices)
        self.current = {"narration": narration, "choices": choices, "scene_type": scene.get("scene_type"),
                        "title": scene.get("title", ""), "timer": scene.get("timer")}
        w.story.append({"date": calendar.format_date(w.date, False), "choice": chosen_text or "", "text": narration})
        if len(w.story) > 300:
            w.story = w.story[-300:]

    # ------------------------------------------------ 화면 상태
    def view(self):
        w = self.world
        usage = settings.usage_status()
        warn80 = False
        if usage["ratio"] >= 0.8 and not usage["warned80"] and not usage["blocked"]:
            warn80 = True
            settings.mark_warned80()
        if w is None:
            return {"phase": "none", "usage": usage}
        p = w.player
        status = {
            "name": p["name"] + (f" (자: {p['courtesy']})" if p.get("courtesy") else ""),
            "date": calendar.format_date(w.date, True),
            "time": f"{calendar.season(w.date)}, {w.part_text()}",
            "location": region_label(p["location"]) if p.get("location") in REGIONS else "",
            "seat": REGIONS[p["location"]]["seat"] if p.get("location") in REGIONS else "",
            "social": p["status"],
            "occupation": p.get("occupation") or "",
            "faction": p.get("faction") or "없음",
            "office": office_title(p.get("office")) or "없음",
            "command": military.command_text(w, p["id"]),
            "health": health_text(p["health"]),
            "injuries": life.body_lines(w) if w.phase != "childhood" else list(p["injuries"]),
            "wealth": None if w.phase == "childhood" else p["wealth"],
            "estate": "" if w.phase == "childhood" else economy.summary_line(w),
            "family": "" if w.phase == "childhood" else life.summary_line(w),
            "goal": "" if w.phase == "childhood" else goals_line(w),
            "age": None if w.immortal else w.age_of(p["id"]) + 1,
            "immortal": w.immortal,
            "nearby": [w.list_name(c["id"]) for c in w.present_npcs()][:8] if w.phase != "childhood" else [],
            "talking_to": w.display_name(w.talking_to) if w.talking_to else "",
        }
        return {
            "phase": w.phase,
            "status": status,
            "scene": self.current,
            "story": w.story[-40:],
            "usage": usage,
            "warn80": warn80,
            "notice": self.notice,
            "dead": w.phase == "dead",
            "quiz": self._public_quiz(),
        }

    def _public_quiz(self):
        from engine import javaquiz
        return javaquiz.public_quiz(self.world) if self.world and self.world.phase == "quiz" else None

    def map_data(self):
        from data.geo import RIVERS, COAST, PROVINCE_LABEL
        from data.regions import travel_days
        w = self.world
        here = w.player.get("location") if w else None
        visited = set(w.generated_regions) if w else set()
        regs = []
        for rid, r in REGIONS.items():
            regs.append({
                "id": rid, "name": r["name"], "province": r["province"], "kind": r["kind"], "seat": r["seat"],
                "lon": r["lon"], "lat": r["lat"], "visited": rid in visited, "here": rid == here,
                "days": travel_days(here, rid) if here else None,
                "desc": r["desc"] if rid in visited else "",
            })
        roads = sorted({tuple(sorted((a, b))) for a, r in REGIONS.items() for b in r["neighbors"]})
        return {"regions": regs, "roads": roads, "rivers": RIVERS, "coast": COAST,
                "provinces": [{"name": k, "lon": v[0], "lat": v[1]} for k, v in PROVINCE_LABEL.items()],
                "here": here}

    def household(self):
        w = self.world
        if not w or w.phase in ("childhood", "none"):
            return {"empty": True}
        data = economy.household_view(w)
        from engine import arms
        data.setdefault("body", []).insert(0, f"손에 든 것: {arms.line(w)}")
        data.update(life.household_view(w))
        data["date"] = calendar.format_date(w.date, False)
        data["location"] = region_label(w.player["location"]) if w.player.get("location") in REGIONS else ""
        return data

    def chronicle(self):
        if not self.world:
            return []
        return self.world.chronicle

    def people(self):
        """인물 수첩."""
        w = self.world
        if not w or w.phase in ("none",):
            return {"empty": True}
        from engine import people
        return {"date": calendar.format_date(w.date, False), "groups": people.notebook(w)}

    def travel_to(self, dest):
        """지도에서 고른 고을로 떠난다. 멀면 가장 짧은 길의 다음 고을로 먼저 가고, 목적지를 기억해 둔다."""
        from engine import actions
        from engine import military as M
        w = self.world
        if not w or w.phase != "world" or w.talking_to or w.visit:
            raise GameError("지금은 길을 떠날 수 없어요. 하던 일을 먼저 마치세요.")
        if M.army_of(w, w.player_id):
            raise GameError("군에 몸담은 동안에는 마음대로 떠날 수 없어요(떠나면 탈영이에요).")
        here = w.player.get("location")
        if dest not in REGIONS or dest == here:
            raise GameError("이미 그 고을에 있어요.")
        hop = actions.next_hop(here, dest)
        if not hop:
            raise GameError("그 고을로 가는 길을 찾지 못했어요.")
        from engine.world import josa
        label = (f"{josa(REGIONS[dest]['name'], '을/를')} 향해 길을 떠난다" + (f" ({josa(REGIONS[hop]['name'], '을/를')} 거쳐)" if hop != dest else ""))
        # 떠나지 못하면(AI 하루 한도 등) 보던 장면과 선택지를 그대로 돌려놓는다
        # (GPT 점검: 한도에 걸린 채 지도로 고을을 고르면 선택지 5개가 '이동' 1개로 바뀐 채 남던 것)
        saved_current, saved_route = self.current, w.flags.get("route_to")
        w.flags["route_to"] = dest
        self.current = {"narration": "", "choices": [{"id": f"route:{hop}", "text": label}], "scene_type": "routine", "title": "", "timer": None}
        try:
            view = self.choose(0)
        except Exception:
            self.current = saved_current
            w.flags["route_to"] = saved_route
            raise
        if view.get("limit_reached"):
            self.current = saved_current
            if saved_route is None:
                w.flags.pop("route_to", None)
            else:
                w.flags["route_to"] = saved_route
        return view

    def answer_quiz(self, answers):
        """9단계: Java 문제의 답을 받아 채점하고, 그 결과대로 골랐던 행동을 이어서 처리한다."""
        from engine import javaquiz
        w = self.world
        if not w or w.phase != "quiz" or not w.flags.get("quiz"):
            raise GameError("지금 풀 문제가 없어요.")
        aid, text, report = javaquiz.answer(w, list(answers or []))
        self.current = {"narration": "", "choices": [{"id": aid, "text": text}], "scene_type": "routine", "title": "", "timer": None}
        self._after_quiz = True
        try:
            view = self.choose(0, force=True)
        finally:
            self._after_quiz = False
        view["quiz_result"] = report
        return view

    def afterlife(self):
        """8단계: 사후 진실 공개. 주인공이 살아 있으면 열리지 않는다."""
        from engine import afterlife
        if not self.world or self.world.player["alive"]:
            return {"locked": True}
        return afterlife.reveal(self.world)
