"""세계 상태. 게임 속 '사실'은 전부 여기에 있다.

AI는 이 상태를 읽어서 글로 쓸 뿐, 직접 바꾸지 못한다.
"""

import copy
import random

from data.regions import REGIONS
from engine import calendar

ATTRS = ["통솔", "무력", "지력", "정치", "매력"]


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def josa(word, pair):
    """한국어 조사 고르기. pair 예: '이/가', '은/는', '을/를', '와/과', '으로/로', '이라고/라고'."""
    if pair == "와/과":  # 받침 있으면 '과'
        pair = "과/와"
    a, b = pair.split("/")
    if not word:
        return b
    base = word
    if base.endswith(")") and "(" in base:
        base = base[:base.rfind("(")].rstrip() or base  # '상한(傷寒)', '아묘(阿苗)'는 한글 쪽으로 본다
    last = base.rstrip(")）」』'\" ")[-1:] or base[-1]
    code = ord(last) - 0xAC00
    if not 0 <= code <= 11171:
        return word + a
    jong = code % 28
    if pair == "으로/로":
        return word + (b if jong in (0, 8) else a)
    return word + (a if jong else b)


class World:
    def __init__(self, seed=None):
        self.seed = seed if seed is not None else random.randrange(1, 10 ** 9)
        self.rng = random.Random(self.seed)
        self.date = calendar.to_ord(184, 2, 1)
        self.part = 0  # 0 아침, 1 낮, 2 저녁, 3 밤
        self.immortal = False
        self.characters = {}
        self.relationships = {}
        self.regions = copy.deepcopy(REGIONS)
        self.events = []
        self.chronicle = []
        self.story = []
        self.player_id = None
        self.next_id = 1
        self.next_event_id = 1
        self.phase = "none"  # childhood / world / encounter
        self.talking_to = None
        self.encounter = None
        self.travel = None
        self.childhood = None
        self.heard_news = []
        self.flags = {}
        self.used_signatures = set()
        self.generated_regions = []
        # 2단계
        self.last_sim = self.date      # 마지막으로 시뮬레이션한 날
        self.debts = []                # {"lender","borrower","amount","since","due"}
        self.visit = None              # NPC가 플레이어를 찾아온 상황
        self.witnessed = []            # 플레이어가 직접 보거나 겪은 일 (다음 장면에 보여줌)
        self.gossip = {}               # 지역별로 떠도는 사람 사는 이야기 (사건 id 목록)
        self.heard_gossip = []
        # 3단계
        self.appointments = []         # 임명 기록 (누가, 무슨 자리, 누가 임명, 정식인지, 언제부터 언제까지)
        self.news = []                 # 큰 소식 (생긴 날과 곳이 있어 거리만큼 늦게 퍼짐)
        self.history = {"fired": [], "failed": []}
        # 4단계
        self.armies = []
        self.merits = []
        self.battle = None            # 진행 중인 전투
        self.duel = None              # 진행 중인 일기토
        self.captive = None           # 플레이어가 사로잡힌 상태
        self.prisoner = None          # 플레이어가 사로잡은 사람을 어떻게 할지
        self.pending_battle = None    # 곧 벌어질 싸움 (시간이 흐르다 멈추는 이유)
        # 4단계-B
        self.sieges = []
        self.pending_siege = None
        self.siege_scene = None
        self.pending_sack = None
        self.sack = None
        self.truces = []              # 서로 치지 않기로 한 부대 짝
        # 5단계
        self.economy = {}             # 물가 흔들림, 그해 농사, 기근, 세금 (engine/economy.py)
        self.life = {}                # 혼담, 역병, 의원 (engine/life.py)
        # 6단계
        self.crime = {}               # 사건, 목격자, 수사, 옥 (engine/crime.py)

    # ---------- 시간 ----------
    def date_text(self, with_day=True):
        return calendar.format_date(self.date, with_day)

    def part_text(self):
        return calendar.PARTS_OF_DAY[self.part]

    def advance_parts(self, n):
        """하루 안에서 때를 흘린다 (아침→낮→저녁→밤). 밤을 넘기지는 않는다:
        잠을 자거나(쉬기) 날을 보내는 일(pass_days)이 있어야 다음 날 아침이 온다.
        (AI 판: 저녁 저잣거리에서 몇 마디 나누었을 뿐인데 다음 장면이 '아침 햇살'이 되던 것)"""
        self.part = min(3, self.part + n)

    def advance_days(self, n):
        self.date += n
        self.part = 0

    # ---------- 인물 ----------
    @property
    def player(self):
        return self.characters[self.player_id]

    def add_character(self, ch):
        ch["id"] = self.next_id
        self.next_id += 1
        self.characters[ch["id"]] = ch
        return ch

    def age_of(self, cid):
        ch = self.characters[cid]
        return calendar.years_between(ch["birth"], self.date)

    def present_npcs(self, region=None):
        region = region or self.player["location"]
        if not region:
            return []
        out = []
        for ch in self.characters.values():
            if ch["id"] == self.player_id or not ch["alive"]:
                continue
            if ch["location"] != region or not ch.get("accessible", True):
                continue
            if ch.get("hidden_until") and self.date < ch["hidden_until"]:
                continue
            out.append(ch)
        out.sort(key=lambda c: (c.get("importance", 3), c["id"]))
        return out

    # ---------- 관계 (양방향 따로) ----------
    def rel(self, a, b):
        key = f"{a}>{b}"
        if key not in self.relationships:
            self.relationships[key] = {
                "met": False, "knows_name": False,
                "trust": 0, "affection": 0, "fear": 0, "resentment": 0, "respect": 0,
                "types": [], "history": [],
            }
        return self.relationships[key]

    def adjust(self, a, b, **changes):
        r = self.rel(a, b)
        for k, v in changes.items():
            r[k] = clamp(r[k] + v, -100, 100)
        return r

    def display_name(self, cid):
        """플레이어가 아는 만큼만 이름을 보여준다."""
        ch = self.characters[cid]
        if cid == self.player_id:
            return ch["name"]
        r = self.rel(self.player_id, cid)
        kin = ch.get("family", {}).get("of_player")
        if kin:
            return kin
        if r["knows_name"]:
            return ch["name"]
        pf = self.player.get("faction")
        if ch.get("historical") and pf and ch.get("faction") == pf and ch.get("importance", 3) <= 1:
            # 유비군 병졸이 서주목 유비를 '귀가 유난히 큰 젊은이'라 부르던 것: 제 편 이름난 장수의 이름은 군영 누구나 안다
            r["knows_name"] = True
            return ch["name"]
        title = ch.get("title")
        if title == "갓난아이" and ch.get("birth") is not None:
            # 태어날 때 붙은 '갓난아이'가 자라서 장사꾼이 된 뒤에도 그대로 불리던 것
            age = self.age_of(cid)
            if age >= 2:
                f = ch.get("gender") == "female"
                title = ("어린 계집아이" if f else "어린 사내아이") if age < 8 else ("소녀" if f else "소년") if age < 15 \
                    else ("젊은 아낙" if ch.get("spouse") else "처녀") if f and age < 30 else "젊은이" if age < 30 else ("아낙" if f else "사내")
        if title and ch.get("historical") and ch.get("birth") is not None and self.age_of(cid) < 15:
            # 점검: 184년에 아홉 살인 위연을 '기골이 센 젊은이'라 부르던 것 (인물 자료의 호칭은 자란 뒤 모습이다)
            f = ch.get("gender") == "female"
            kid = ("소녀" if f else "소년") if self.age_of(cid) >= 10 else ("어린 계집아이" if f else "어린 사내아이")
            if "젊은이" in title:
                title = title.replace("젊은이", kid)
            elif any(k in title for k in ("장수", "무인", "선비", "모사", "사내", "장사꾼", "아낙", "부인", "관리", "호족")):
                title = ("눈매가 야무진 " if self.age_of(cid) >= 10 else "") + kid
        return title or "낯선 사람"

    def list_name(self, cid):
        """상태창용: 가족은 '아버지 진도'처럼."""
        ch = self.characters[cid]
        kin = ch.get("family", {}).get("of_player")
        if kin:
            return f"{kin} {ch['name']}"
        w = self.who(cid)
        return f"{self.display_name(cid)} ({w})" if w else self.display_name(cid)

    def who(self, cid):
        """어릴 적부터 알던 고향 사람이 플레이어에게 누구인가 ('이웃집 딸', '어릴 적 벗'). 아니면 ''."""
        ch = self.characters[cid]
        if cid == self.player_id or ch.get("family", {}).get("of_player"):
            return ""
        types = self.rel(self.player_id, cid).get("types") or []
        age = self.age_of(cid)
        f = ch["gender"] == "female"
        if "맞수" in types:
            return "어릴 적 맞수"
        if "친구" in types or "벗" in types:
            return "어릴 적 벗"
        if "이웃" in types:
            if age >= 55:
                return "이웃 할멈" if f else "이웃 노인"
            if ch.get("spouse") or age >= 30:
                return "이웃집 아낙" if f else "이웃집 사내"
            return "이웃집 딸" if f else "이웃집 아들"
        return ""

    def introduce(self, cid):
        """이야기에 아직 한 번도 나온 적 없는 '아는 사람'이면, 누군지 밝히는 한 줄. 아니면 None.
        엔진 속 주인공은 알아도 화면 앞의 사람은 처음 보는 이름이니, 처음 나올 때 꼭 밝힌다."""
        r = self.rel(self.player_id, cid)
        if r.get("seen") or not r.get("knows_name"):
            return None
        w = self.who(cid)
        if not w:
            return None
        ch = self.characters[cid]
        if w == "어릴 적 벗":
            return f"{josa(ch['name'], '은/는')} 같은 마을에서 함께 뛰놀며 자란 벗이다."
        return f"{josa(ch['name'], '은/는')} 어릴 적부터 얼굴을 알고 지낸 고향 {josa(w, '이다/다')}."

    # ---------- 기록 ----------
    def log_event(self, event_type, participants, facts, cause="", visibility="public", consequences=None,
                  source="게임", region=None):
        participants = [x for x in participants if x is not None]
        ev = {
            "source": source,
            "id": self.next_event_id,
            "date": self.date,
            "date_text": self.date_text(),
            "type": event_type,
            "participants": participants,
            "location": region or (self.player["location"] if self.player_id else None),
            "cause": cause,
            "facts": facts,
            "consequences": consequences or [],
            "visibility": visibility,
        }
        self.next_event_id += 1
        self.events.append(ev)
        for pid in participants:
            if pid in self.characters:
                self.characters[pid].setdefault("memory", []).append(ev["id"])
        return ev

    def add_chronicle(self, text):
        self.chronicle.append({"date": self.date, "date_text": self.date_text(False), "text": text})

    # ---------- 저장용 ----------
    def scalars(self):
        state = self.rng.getstate()
        return {
            "seed": self.seed,
            "rng_state": [state[0], list(state[1]), state[2]],
            "date": self.date, "part": self.part, "immortal": self.immortal,
            "player_id": self.player_id, "next_id": self.next_id,
            "next_event_id": self.next_event_id, "phase": self.phase,
            "talking_to": self.talking_to, "encounter": self.encounter,
            "travel": self.travel, "childhood": self.childhood,
            "heard_news": self.heard_news, "flags": self.flags,
            "used_signatures": sorted(list(s) for s in self.used_signatures),
            "generated_regions": self.generated_regions,
            "story": self.story,
            "last_sim": self.last_sim, "debts": self.debts, "visit": self.visit,
            "witnessed": self.witnessed, "gossip": self.gossip, "heard_gossip": self.heard_gossip,
            "appointments": self.appointments, "news": self.news, "history": self.history,
            "armies": self.armies, "merits": self.merits, "battle": self.battle, "duel": self.duel,
            "captive": self.captive, "prisoner": self.prisoner, "pending_battle": self.pending_battle,
            "sieges": self.sieges, "pending_siege": self.pending_siege, "siege_scene": self.siege_scene,
            "pending_sack": self.pending_sack, "sack": self.sack, "truces": self.truces,
            "economy": self.economy, "life": self.life, "crime": self.crime,
        }

    def load_scalars(self, s):
        self.seed = s["seed"]
        st = s["rng_state"]
        self.rng.setstate((st[0], tuple(st[1]), st[2]))
        for key in ["date", "part", "immortal", "player_id", "next_id", "next_event_id", "phase",
                    "talking_to", "encounter", "travel", "childhood", "heard_news", "flags",
                    "generated_regions", "story"]:
            setattr(self, key, s[key])
        self.used_signatures = set(tuple(x) for x in s["used_signatures"])
        self.last_sim = s.get("last_sim", self.date)
        self.debts = s.get("debts", [])
        self.visit = s.get("visit")
        self.witnessed = s.get("witnessed", [])
        self.gossip = s.get("gossip", {})
        self.heard_gossip = s.get("heard_gossip", [])
        self.appointments = s.get("appointments", [])
        self.news = s.get("news", [])
        self.history = s.get("history", {"fired": [], "failed": []})
        for key in ("armies", "merits", "sieges", "truces"):
            setattr(self, key, s.get(key, []))
        for key in ("battle", "duel", "captive", "prisoner", "pending_battle", "pending_siege", "siege_scene",
                    "pending_sack", "sack"):
            setattr(self, key, s.get(key))
        self.economy = s.get("economy") or {}
        self.life = s.get("life") or {}
        self.crime = s.get("crime") or {}

    # ---------- 이름 자리표시 ----------
    def render(self, text):
        """'{p:12|이/가}' 같은 자리표시를 플레이어가 아는 이름으로 바꾼다."""
        import re

        def rep(m):
            cid = int(m.group(1))
            name = self.display_name(cid) if cid in self.characters else "누군가"
            return josa(name, m.group(2)) if m.group(2) else name
        return re.sub(r"\{p:(\d+)(?:\|([^}]+))?\}", rep, text)


def new_character(**kw):
    """인물 기본 틀. 빠진 값은 기본값으로 채운다."""
    ch = {
        "id": None, "name": "", "courtesy": "", "gender": "male",
        "birth": calendar.to_ord(160), "origin": None, "home": None, "location": None,
        "family_type": "농민", "status": "평민", "occupation": "", "title": "",
        "faction": None, "role": "",
        "attributes": {a: 40 for a in ATTRS},
        "exp": {"무예": 0, "학문": 0, "노동": 0, "말재주": 0},
        "personality": {"도덕": 50, "야망": 50, "충성": 50, "사교": 50, "대담": 50},
        "traits": [], "emotions": {"기쁨": 0, "분노": 0, "두려움": 0, "슬픔": 0},
        "health": 90, "injuries": [], "wealth": 0, "goals": [], "speech": "", "bio": "",
        "alive": True, "death_cause": None, "historical": False, "source": "창작",
        "accessible": True, "importance": 3, "family": {}, "memory": [],
        "appearance": {},
    }
    ch.update(kw)
    return ch
