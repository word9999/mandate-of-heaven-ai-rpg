"""8단계: 죽음의 기록과 진실.

- 누가 죽으면 그날 '죽음 기록'을 남긴다 (날짜, 나이, 곳, 세상에 알려진 사인).
- 진실은 따로 맞춘다. 배후는 오직 엔진에 실제로 남은 기록(범죄 사건, 고발, 병변, 역사 사건, 손수 처형)에서만 찾는다.
  기록이 없으면 "숨은 손은 없었다"고 말한다. 배후 없는 죽음에 음모를 지어내지 않는다.
- 진실은 주인공이 죽은 뒤(사후 진실 공개)에만 보여 준다.
"""

import re

from engine.world import josa

KIND_RULES = [
    ("처형", ("처형", "목이 베였", "목이 잘", "목이 졸려", "삼족")),
    ("살해", ("살해", "독", "피를 토하고 쓰러", "식객", "칼에 죽", "손에 죽", "에게 죽", "병변")),
    ("전사", ("전사", "싸움", "일기토", "베임", "베였", "화살", "싸우다", "불을 질러")),
    ("굶주림", ("굶주",)),
    ("병사", ("병", "늙고", "역병", "등창", "숨을 거", "아이를 낳다", "꿀물")),
    ("실종", ("사라짐", "소식이 끊")),
]
METHOD = {"ambush": "어둠 속에서 덮쳐", "lure": "외진 곳으로 꾀어내어", "poison": "술에 독을 타서", "hire": "칼잡이를 사서"}


def kind_of(cause):
    cause = cause or ""
    for kind, words in KIND_RULES:
        if any(w in cause for w in words):
            return kind
    return "알 수 없음"


def record(world, ch, kind=None, killer=None, behind=None, via=None, note=None):
    """죽음 기록을 남기거나, 이미 있으면 더 자세히 채운다. 배후(behind)는 실제로 꾀한 사람만 넣는다."""
    if not ch:
        return None
    d = ch.get("death")
    if not d:
        # 예전 저장 파일처럼 기록 없이 죽은 사람은 죽음 사건의 날짜를 쓴다
        day = next((e["date"] for e in reversed(world.events) if e["type"] == "death" and ch["id"] in e["participants"][:1]),
                   world.date)
        d = {"date": day, "region": ch.get("location") or (ch.get("traveling") or {}).get("dest"),
             "age": _age(world, ch, day), "cause": ch.get("death_cause") or "", "kind": None,
             "killer": None, "behind": None, "via": [], "notes": []}
        ch["death"] = d
        # 어떤 길로 죽었든 남은 짝은 홀로 된다 (역사 사건·싸움터의 죽음도 같음)
        if ch.get("office") and ch["id"] != world.player_id:
            # 병·싸움·범죄 어느 길로 죽었든 관직은 비운다 (예전에는 병사한 태수가 죽은 뒤에도 자리를 쥐고 있었음)
            from engine import offices as OF
            OF.dismiss(world, ch["id"], "죽음", quiet=True)
        sp = world.characters.get(ch.get("spouse"))
        if ch["id"] != world.player_id:  # 주인공의 짝은 끝맺음(남긴 것)에서 쓰므로 그대로 둔다
            if sp and sp.get("spouse") == ch["id"]:
                sp["spouse"] = None
                sp["widowed"] = ch["id"]
            ch["spouse"] = None
    d["cause"] = ch.get("death_cause") or d["cause"]
    d["kind"] = kind or d.get("kind") or kind_of(d["cause"])
    if killer is not None:
        d["killer"] = killer
    if behind is not None:
        d["behind"] = behind
    for v in via or []:
        if v not in d["via"]:
            d["via"].append(v)
    if note and note not in d["notes"]:
        d["notes"].append(note)
    return d


def _age(world, ch, day):
    from engine import calendar
    try:
        return calendar.years_between(ch["birth"], day)
    except Exception:  # noqa: BLE001
        return None


def sweep(world):
    """그날 죽었는데 기록이 없는 사람에게 기록을 남긴다 (모든 죽음 경로를 한곳에서 받는다)."""
    for ch in world.characters.values():
        if ch["alive"]:
            continue
        if not ch.get("death") and ch.get("death_cause"):
            record(world, ch)
        elif ch.get("office") and ch["id"] != world.player_id:  # 예전 저장 파일: 죽은 사람이 쥔 자리를 비운다
            from engine import offices as OF
            OF.dismiss(world, ch["id"], "죽음", quiet=True)


# ------------------------------------------------------------ 진실 맞추기

def real_name(world):
    """사후 공개에서는 모든 이름을 드러낸다. 식구는 '아버지 진도'처럼."""
    def f(cid):
        ch = world.characters.get(cid)
        if not ch:
            return "누군가"
        if cid == world.player_id:
            return "당신"
        kin = ch.get("family", {}).get("of_player")
        return f"{kin} {ch['name']}" if kin else ch["name"]
    return f


def render_true(world, text, name=None):
    name = name or real_name(world)

    def rep(m):
        n = name(int(m.group(1)))
        return josa(n, m.group(2)) if m.group(2) else n
    text = text.replace("[진실] ", "").replace("플레이어가", "당신이").replace("플레이어를", "당신을").replace("플레이어", "당신")
    return re.sub(r"\{p:(\d+)(?:\|([^}]+))?\}", rep, text)


def _cases(world):
    return (world.crime or {}).get("cases", [])


def _events_of(world, types, cid=None):
    return [e for e in world.events if e["type"] in types and (cid is None or cid in e["participants"])]


def truth_of(world, cid, name=None):
    """그 죽음의 진실.
    반환: {"public", "truth": [문장], "behind": id|None, "chain": [(날짜, 문장)], "plot": 모략·범죄가 얽혔는가}"""
    ch = world.characters[cid]
    name = name or real_name(world)

    def J(i, j):
        return josa(name(i), j)

    d = ch.get("death") or record(world, ch) or {}
    public = ch.get("death_cause") or "알 수 없음"
    truth, chain = [], []
    behind = d.get("behind")
    plot = False

    # 1) 범죄 사건: 이 사람이 살해당함
    for cs in _cases(world):
        if cs["victim"] != cid or cs["type"] != "murder" or cs.get("attempt"):
            continue
        plot = True
        perp = cs["perp"]
        truth.append(f"실제로는 {J(perp, '이/가')} {METHOD.get(cs['method'], '')} 죽였다.".replace("  ", " "))
        if cs.get("accomplice"):
            truth.append(f"{J(cs['accomplice'], '이/가')} 그 일을 거들었다.")
        seen = [w for w in cs.get("witnesses", []) if w["id"] in world.characters and w["id"] not in (perp, cid)]
        if seen:
            told = [w for w in seen if w.get("told")]
            truth.append(f"그 일을 본 사람이 {len(seen)}명 있었다." +
                         (f" 그 가운데 {len(told)}명은 남에게 그 말을 흘렸다." if told else " 모두 입을 다물었다."))
        acc = cs.get("accused")
        if acc and acc != perp:
            truth.append(f"그러나 벌은 엉뚱하게 {J(acc, '이/가')} 받았다." +
                         (f" {J(perp, '이/가')} 죄를 뒤집어씌운 것이었다." if cs.get("framed") == acc else ""))
        elif acc == perp:
            truth.append(f"{J(perp, '은/는')} 끝내 붙잡혀 벌을 받았다.")
        elif cs["status"] == "cold":
            truth.append("범인은 끝내 밝혀지지 않았고, 사건은 그대로 묻혔다.")
        else:
            truth.append("범인은 아직 붙잡히지 않았다.")
        chain += _case_chain(world, cs, name)
        behind = behind or perp

    # 2) 범죄 사건: 이 사람이 붙잡혀 처형됨
    for cs in _cases(world):
        if cs.get("accused") != cid or cs["type"] != "murder" or "처형" not in public:
            continue
        if cs["perp"] == cid:
            truth.append(f"{J(cs['victim'], '을/를')} 죽인 것은 사실이었다.")
        else:
            plot = True
            truth.append(f"누명이었다. {J(cs['victim'], '을/를')} 죽인 진범은 {J(cs['perp'], '이었다/였다')}.")
            if cs.get("framed") == cid:
                truth.append(f"{J(cs['perp'], '이/가')} 거짓 증거와 증언으로 이 사람에게 죄를 씌웠다.")
                behind = behind or cs["perp"]
        chain += _case_chain(world, cs, name)

    # 3) 고발·모함 (intrigue.accuse)
    for e in _events_of(world, ("accusation",), cid):
        f0 = e["facts"][0]
        if len(e["participants"]) >= 2 and e["participants"][1] == cid and ", 믿음" in f0 and "처형" in public:
            plot = True
            accuser = e["participants"][0]
            judge = e["participants"][2] if len(e["participants"]) > 2 else None
            false = "거짓 고발" in f0
            truth.append(f"{J(accuser, '이/가')} {name(judge) if judge else '관아'}에게 고발한 일 때문이었다." +
                         (" 고발은 거짓이었다." if false else " 고발 내용은 사실이었다."))
            if false:
                behind = behind or accuser
            chain.append((e["date"], f"{J(accuser, '이/가')} 고발함" + (" (거짓)" if false else "")))

    # 4) 병변
    for e in _events_of(world, ("mutiny", "mutiny_reported", "mutiny_failed"), cid):
        ps = e["participants"]
        if e["type"] == "mutiny" and len(ps) > 2 and ps[2] == cid:
            plot = True
            truth.append(f"부하 {J(ps[1], '이/가')} 병변을 일으켜 죽였다. {J(ps[0], '도')} 그 일에 가담했다.".replace("당신도", "당신도"))
            behind = behind or ps[1]
            chain.append((e["date"], "병변이 일어남"))
        elif e["type"] == "mutiny_reported" and len(ps) > 2 and ps[1] == cid:
            plot = True
            truth.append(f"병변을 꾀했으나 {J(ps[0], '이/가')} 장수 {name(ps[2])}에게 알려 처형되었다.")
            chain.append((e["date"], f"{J(ps[0], '이/가')} 병변 음모를 고발함"))
        elif e["type"] == "mutiny_failed" and len(ps) > 1 and ps[1] == cid:
            truth.append(f"{J(ps[0], '과/와')} 함께 병변을 꾀했다가 일이 새어 처형되었다.")
            chain.append((e["date"], "병변 음모가 새어 나감"))

    # 5) 손수 남긴 기록 (역사 사건의 암살·처형, 포로 처형 등)
    k = d.get("killer")
    if k and not any(name(k) in t for t in truth):
        truth.append(f"직접 손을 쓴 것은 {J(k, '이었다/였다')}.")
    notes = [n for n in d.get("notes", []) if n not in truth]
    if behind and behind != k and not any(name(behind) in t for t in truth + notes):
        truth.append(f"그 뒤에는 {J(behind, '이/가')} 있었다.")
    if behind:
        plot = True
    truth += notes
    if not truth:
        truth.append("숨은 손은 없었다. 알려진 그대로였다.")
    chain.sort(key=lambda x: x[0])
    chain.append((d.get("date") or world.date, f"죽음 — {public}"))
    return {"public": public, "truth": truth, "behind": behind, "chain": chain, "plot": plot,
            "date": d.get("date"), "age": d.get("age"), "kind": d.get("kind"), "killer": k}


def _case_chain(world, cs, name):
    out = [(cs["date"], f"{josa(name(cs['perp']), '이/가')} {josa(name(cs['victim']), '을/를')} 해침"
            + (f" ({cs['place']})" if cs.get("place") else ""))]
    tag = f"사건 {cs['id']}"
    for e in world.events:
        if e["type"] in ("arrest", "frame_truth", "case_cold") and any(tag in f for f in e["facts"]):
            out.append((e["date"], render_true(world, e["facts"][0], name)))
    return out


def _date_text(day):
    if day is None:
        return ""
    from engine import calendar
    return calendar.format_date(day, False)
