"""10단계: 세계 무결성 검사.

저장 파일이나 오래 돌린 세계에 앞뒤가 안 맞는 데가 없는지 본다.
반환: [(등급, 분류, 설명)]  등급: "오류"(고쳐야 함) / "주의"(살펴볼 것)
"""

from data.offices import OFFICES
from data.regions import REGIONS
from engine import calendar
from engine.world import josa

UNIQUE_REGION = ("taesu", "guksang", "hanamyun")   # 한 군·국에 한 사람
UNIQUE_PROVINCE = ("jumok", "jasa")                # 한 주에 한 사람 (목과 자사가 겹치는 것은 '주의')
UNIQUE_REALM = ("emperor", "sangguk", "taesa", "daejanggun", "taewi", "sado", "sagong", "seungsang")


def check_world(w, limit=60):
    out = []

    def bad(kind, text, level="오류"):
        if len(out) < limit * 4:
            out.append((level, kind, text))

    chars = w.characters
    pid = w.player_id
    age = lambda c: calendar.years_between(c["birth"], w.date)  # noqa: E731

    # ---------- 인물
    for cid, c in chars.items():
        if c["id"] != cid:
            bad("인물", f"{c['name']}: 번호가 어긋남 ({c['id']} ≠ {cid})")
        if c["birth"] > w.date:
            bad("인물", f"{c['name']}: 아직 태어나지 않았는데 세상에 있음")
        if not c["alive"]:
            if not c.get("death_cause"):
                bad("죽음", f"{c['name']}: 죽었는데 사인이 없음")
            if c.get("location") and cid != pid:  # 주인공은 숨진 곳을 화면에 보여 주려고 남겨 둔다
                bad("죽음", f"{c['name']}: 죽었는데 어딘가에 서 있음 ({c['location']})")
            if cid != pid and c.get("office"):
                bad("관직", f"{c['name']}: 죽었는데 관직({c['office']['pos']})을 쥐고 있음")
            if not c.get("death") and w.date - (c.get("birth") or 0) > 0 and w.phase != "childhood":
                bad("죽음", f"{c['name']}: 죽음 기록(8단계)이 없음", "주의")
            continue
        # 살아 있는 사람은 어딘가에 있어야 한다 (길 위, 군 행군, 먼 곳, 갇힘)
        if not (c.get("location") or c.get("traveling") or c.get("army") or c.get("away") or c.get("captured_by")
                or c.get("held_by") or c.get("kidnapped") or c.get("location") is None and cid == pid):
            if c.get("location") is None and not c.get("hidden_until") and not c.get("historical"):  # 역사 인물은 등장 전일 수 있음
                bad("위치", f"{c['name']}: 살아 있는데 있는 곳이 없음", "주의")
        if c.get("location") and c["location"] not in REGIONS:
            bad("위치", f"{c['name']}: 없는 고을 '{c['location']}'")
        sp = c.get("spouse")
        if sp is not None:
            s = chars.get(sp)
            if not s:
                bad("혼인", f"{c['name']}: 짝이 세상에 없음")
            elif not s["alive"] and sp != pid:  # 죽은 주인공의 짝은 끝맺음을 위해 남겨 둔다
                bad("혼인", f"{c['name']}: 죽은 사람이 아직 짝으로 남아 있음")
            elif s.get("spouse") != cid:
                bad("혼인", f"{josa(c['name'], '과/와')} {s['name']}: 한쪽만 짝으로 여김")
            elif s["gender"] == c["gender"]:
                bad("혼인", f"{c['name']}: 같은 성별끼리 혼인으로 기록됨")
            if age(c) < 16:
                bad("미성년", f"{c['name']}: 만 16세 미만인데 혼인함")
        if c.get("pregnant") and age(c) < 16:
            bad("미성년", f"{c['name']}: 만 16세 미만인데 아이를 가졌다고 기록됨")
        for k in ("wealth",):
            if (c.get(k) or 0) < 0:
                bad("재산", f"{c['name']}: {k}가 음수 ({c[k]})")
        h = c.get("health")
        if h is not None and not (0 <= h <= 100):
            bad("몸", f"{c['name']}: 건강 값이 범위를 벗어남 ({h})")
        if c.get("army") and not _army(w, c["army"]):
            bad("군", f"{c['name']}: 없는 부대({c['army']})에 속해 있음")
        for kid in c.get("children", []) or []:
            if kid not in chars:
                bad("가족", f"{c['name']}: 자식 기록이 세상에 없음")

    # 미성년 성범죄 기록이 하나라도 있으면 큰 오류 (엔진이 막아야 함)
    for e in w.events:
        if e["type"] in ("violation", "violation_truth", "sexual_violence"):
            for v in e["participants"][1:2]:
                vc = chars.get(v)
                if vc and calendar.years_between(vc["birth"], e["date"]) < 18:
                    bad("미성년", f"사건 {e['id']}: 만 18세 미만이 성범죄의 대상으로 기록됨")

    # ---------- 관직
    seen = {}
    for cid, c in chars.items():
        o = c.get("office")
        if not c["alive"] or not o:
            continue
        if o["pos"] not in OFFICES:
            bad("관직", f"{c['name']}: 없는 관직 '{o['pos']}'")
            continue
        key = None
        if o["pos"] in UNIQUE_REGION:
            key = (o["pos"], o["where"])
            r = REGIONS.get(o["where"])
            if r and not o.get("title"):
                if o["pos"] == "taesu" and r["kind"] == "국":
                    bad("관직", f"{c['name']}: 왕국({r['name']})인데 태수로 기록됨 (국에는 상)", "주의")
                if o["pos"] == "guksang" and r["kind"] == "군":
                    bad("관직", f"{c['name']}: 군({r['name']})인데 국상으로 기록됨", "주의")
        elif o["pos"] in UNIQUE_PROVINCE:
            key = ("주", o["where"])
        elif o["pos"] in UNIQUE_REALM and o["pos"] != "emperor":
            key = (o["pos"], "천하")
        elif o["pos"] == "emperor" and o["where"] == "천하":
            key = ("emperor", "천하")
        if key:
            if key in seen:
                lvl = "주의" if key[0] == "주" else "오류"
                bad("관직", f"{key[1]}의 {OFFICES.get(key[0], {}).get('name', '주목·자사')} 자리에 두 사람: {seen[key]}, {c['name']}", lvl)
            else:
                seen[key] = c["name"]
    if w.date >= calendar.to_ord(190, 1, 1):
        emp = [c for c in chars.values() if c["alive"] and (c.get("office") or {}).get("pos") == "emperor" and c["office"]["where"] == "천하"]
        if len(emp) > 1:
            bad("관직", f"천자가 둘: {[c['name'] for c in emp]}")

    # ---------- 군대
    for a in w.armies:
        if not a["alive"]:
            continue
        if a["troops"] < 0:
            bad("군", f"{a['name']}: 병력이 음수")
        if not a.get("location") and not a.get("marching"):
            bad("군", f"{a['name']}: 있는 곳도 행군도 없음")
        cmd = chars.get(a["commander"]) if a.get("commander") else None
        if a.get("commander") and not cmd:
            bad("군", f"{a['name']}: 장수가 세상에 없음")
        elif cmd and not cmd["alive"]:
            bad("군", f"{a['name']}: 죽은 {josa(cmd['name'], '이/가')} 아직 장수", "주의")
        for k in ("morale", "training"):
            if not (0 <= a.get(k, 50) <= 100):
                bad("군", f"{a['name']}: {k} 값이 범위를 벗어남")

    # ---------- 역사
    h = w.history
    both = set(h.get("fired", [])) & set(h.get("failed", []))
    if both:
        bad("역사", f"일어나기도 하고 불발되기도 한 사건: {sorted(both)}")
    if len(h.get("fired", [])) != len(set(h.get("fired", []))):
        bad("역사", "같은 역사 사건이 두 번 일어남")
    for c in chars.values():
        if c.get("historical") and not c["alive"]:
            d = c.get("death_cause") or ""
            if d in ("늙고 병들어 세상을 떠났다", "갑작스러운 병으로 세상을 떠났다", "병을 이기지 못하고 세상을 떠났다"):
                bad("역사", f"역사 인물 {josa(c['name'], '이/가')} 아무 까닭 없는 병으로 죽음")

    # ---------- 사건 기록
    ids = [e["id"] for e in w.events]
    if len(ids) != len(set(ids)):
        bad("기록", "사건 번호가 겹침")
    if ids and max(ids) >= w.next_event_id:
        bad("기록", "다음 사건 번호가 이미 쓰인 번호보다 작음")
    if chars and max(chars) >= w.next_id:
        bad("기록", "다음 인물 번호가 이미 쓰인 번호보다 작음")

    # ---------- 경제
    for rid, r in w.regions.items():
        for k in ("security", "prosperity"):
            if k in r and not (0 <= r[k] <= 100):
                bad("고을", f"{rid}: {k} 값이 범위를 벗어남 ({r[k]})")
    for rid, gp in ((w.economy or {}).get("prices") or {}).items():
        for g, v in (gp or {}).items():
            if isinstance(v, (int, float)) and v <= 0:
                bad("경제", f"{rid}의 {g} 값이 0 이하")
    return out


def _army(w, aid):
    return next((a for a in w.armies if a["id"] == aid), None)


def summary(problems):
    from collections import Counter
    return Counter((lvl, kind) for lvl, kind, _ in problems)
