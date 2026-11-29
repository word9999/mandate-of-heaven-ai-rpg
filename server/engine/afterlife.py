"""8단계: 사후 진실 공개와 인물 열전.

주인공이 죽은 뒤에만 연다. 살아 있는 동안 숨겨져 있던 것(비밀 기록, 숨은 수치)을 모두 드러낸다.
- 열전: 엔진이 남긴 사실(관직, 군 경력, 혼인, 범죄, 죽음)만으로 엮는다. 없는 공을 지어내지 않는다.
- 진실: engine/death.truth_of가 실제 기록에서만 배후를 찾는다. 기록이 없으면 '숨은 손은 없었다'.
"""

from data.regions import REGIONS, region_label
from engine import calendar
from engine import death as D
from engine.world import josa

SECRET_TYPES = {"rumor_leak", "fake_obedience", "pregnancy_secret", "secret", "frame_truth", "discord", "birth_secret",
                "mutiny_reported", "accusation", "fake_surrender", "betrayal"}


def _year(day):
    return calendar.from_ord(day)[0] if day is not None else None


def _dt(day):
    return calendar.format_date(day, False) if day is not None else ""


def reveal(world):
    """사후 진실 공개 화면에 쓸 모든 것. 살아 있으면 열지 않는다."""
    p = world.player
    if p["alive"]:
        return {"locked": True}
    D.sweep(world)
    name = D.real_name(world)
    my = D.truth_of(world, p["id"], name)
    out = {
        "name": p["name"],
        "bio": biography(world),
        "death": _fmt_truth(my),
        "unknown": unknown_things(world, name),
        "deeds": deeds(world, name),
        "close": close_deaths(world, name),
        "figures": figures(world, name),
        "world": world_history(world),
        "legacy": next((e["facts"] for e in reversed(world.events) if e["type"] == "epilogue"), []),
        "feelings": feelings(world, name),
    }
    return out


def _fmt_truth(t):
    return {"public": t["public"], "truth": t["truth"], "plot": t["plot"],
            "chain": [{"date": _dt(d), "text": x} for d, x in t["chain"] if x]}


# ------------------------------------------------------------ 열전

def biography(world, cid=None):
    """사서(史書)의 열전 꼴. 사실만 엮는다."""
    p = world.characters[cid or world.player_id]
    pid = p["id"]
    by = _year(p["birth"])
    home = REGIONS.get(p.get("home") or p.get("origin"), {})
    paras = []
    first = f"{josa(p['name'], '은/는')} " + (f"자가 {p['courtesy']}이고, " if p.get("courtesy") else "") + \
        f"{home.get('province', '')} {home.get('name', '')} 사람이다."
    fam = {"농민": "집안은 대대로 땅을 부쳐 먹고 살았다.", "호족": "고을에서 손꼽히는 호족 집안에서 났다.",
           "군인": "대대로 군문에 몸담은 집안에서 났다.", "상인": "장사로 먹고사는 집안에서 났다.",
           "명문": "글 읽는 집안에서 났다.", "고아": "어려서 부모를 잃고 홀로 자랐다."}.get(p.get("family_type"), "")
    paras.append(f"{first} {fam} {by}년에 태어났다.")
    # 관직
    offs = [a for a in world.appointments if a.get("cid") == pid]
    if offs:
        from engine.offices import office_title
        bits = [f"{_year(a['since'])}년 {office_title(a)}" for a in offs[:6]]
        paras.append("벼슬은 " + ", ".join(bits) + "에 이르렀다.")
    # 군
    enl = [e for e in world.events if e["type"] == "enlist" and pid in e["participants"]]
    if enl:
        from engine import military as M
        armies = []
        for e in enl:
            t = D.render_true(world, e["facts"][0])
            nm = t.split(" ", 1)[1].split("에 병졸로")[0] if "에 병졸로" in t else ""
            if nm and nm not in armies:
                armies.append(nm)
        wins = sum(1 for c in world.chronicle if "싸워 이겼다" in c["text"])
        losses = sum(1 for c in world.chronicle if "에게 졌다" in c["text"])
        kills = sum(1 for c in world.chronicle if "일기토에서" in c["text"] and "베었다" in c["text"])
        s = f"{_year(enl[0]['date'])}년 " + "·".join(armies[:4]) + "에 몸담아 창을 들었다."
        if wins or losses:
            s += f" 싸움터에 나가 {wins}번 이기고 {losses}번 졌다."
        if kills:
            s += f" 일기토로 적장 {kills}명을 베었다."
        merit = M.merit_total(world, pid)
        if merit >= 25:
            s += " 공이 적지 않았다."
        paras.append(s)
    # 혼인과 자녀
    sp = world.characters.get(p.get("spouse")) or next((world.characters[e["participants"][1]] for e in world.events
                                                          if e["type"] == "marriage" and e["participants"][:1] == [pid]
                                                          and len(e["participants"]) > 1 and e["participants"][1] in world.characters), None)
    kids = [world.characters[k] for k in p.get("children", []) if k in world.characters]
    if sp or kids:
        s = (f"{josa(sp['name'], '을/를')} 아내로 맞았다. " if sp and p["gender"] == "male" else f"{sp['name']}에게 시집갔다. " if sp else "")
        if kids:
            sons = sum(1 for k in kids if k["gender"] == "male")
            s += f"자식은 아들 {sons}, 딸 {len(kids) - sons}을 두었다."
        paras.append(s.strip())
    # 어두운 일 (세상이 몰랐어도 열전에는 적는다)
    murders = [cs for cs in D._cases(world) if cs["perp"] == pid and cs["type"] == "murder" and not cs.get("attempt")]
    if murders:
        caught = [cs for cs in murders if cs.get("accused") == pid]
        s = f"남모르게 사람을 해친 것이 {len(murders)}번이었다."
        s += " 그 가운데 드러난 것도 있었다." if caught else " 살아서는 아무도 그 일을 알지 못했다."
        paras.append(s)
    inf = sum((world.flags.get("infamy") or {}).values())
    if inf >= 30:
        paras.append("고을 사람들은 그 이름을 들으면 침을 뱉었다.")
    # 죽음
    d = p.get("death") or D.record(world, p)
    where = region_label(d["region"]) if d.get("region") in REGIONS else ""
    paras.append(f"{_year(d['date'])}년" + (f" {where}에서" if where else "") + f" {p.get('death_cause') or '세상을 떠났다'}. "
                 + (f"나이 {d['age'] + 1}세였다." if d.get("age") is not None else ""))
    paras.append("평하여 말한다. " + _verdict(world, p, murders))
    return [x for x in paras if x and x.strip()]


def _verdict(world, p, murders):
    from engine import military as M
    merit = M.merit_total(world, p["id"])
    kids = len(p.get("children", []))
    bits = []
    if merit >= 25:
        bits.append("난세의 싸움터에서 제 몫의 공을 세웠다")
    elif merit >= 5:
        bits.append("창을 들고 싸움터를 밟았으나 이름을 크게 떨치지는 못했다")
    if p.get("office"):
        bits.append("벼슬길에 올라 고을의 일을 맡았다")
    if kids:
        bits.append("뒤를 이을 자식을 남겼다")
    text = ", ".join(bits) + "." if bits else "천하가 뒤집히는 세월을 이름 없이 살다 갔다. 그 시대를 산 수많은 사람이 그러했다."
    if murders:
        text += " 그러나 그 손에는 남이 모르는 피가 묻어 있었다."
    return text


# ------------------------------------------------------------ 몰랐던 일

def unknown_things(world, name):
    pid = world.player_id
    kin = {c["id"] for c in world.characters.values() if c.get("family", {}).get("of_player")}
    out = []
    for e in world.events:
        if e.get("visibility") != "secret":
            continue
        ps = e["participants"]
        if not (pid in ps or kin & set(ps)):
            continue
        if e["type"] not in SECRET_TYPES and not any("[진실]" in f for f in e["facts"]):
            continue
        if ps[:1] == [pid] and e["type"] in ("accusation", "crime_truth", "frame_truth", "discord", "mutiny_reported"):
            continue  # 내가 한 일은 내가 안다. '내 손이 닿은 일'에서 본다
        text = D.render_true(world, e["facts"][0], name)
        text = text.replace("플레이어", "당신")
        out.append({"date": e["date_text"], "text": text, "_d": e["date"]})
    # 내가 저지른 일을 본 사람들
    for cs in D._cases(world):
        if cs["perp"] != pid:
            continue
        for w_ in cs.get("witnesses", []):
            if w_["id"] in (pid, cs["victim"]) or w_["id"] not in world.characters:
                continue
            if w_.get("noticed"):
                continue  # 그 시선은 당신도 알아챘다
            told = [name(t) for t in w_.get("told", []) if t in world.characters]
            out.append({"date": _dt(cs["date"]), "_d": cs["date"],
                        "text": f"{josa(name(cs['victim']), '을/를')} 해친 그날, {josa(name(w_['id']), '이/가')} 숨어서 보고 있었다."
                        + (f" 그는 {', '.join(told)}에게 그 일을 말했다." if told else " 그는 끝내 아무에게도 말하지 않았다.")})
    out.sort(key=lambda x: x.pop("_d"))
    return out[:60]


def feelings(world, name):
    """살아서는 끝내 몰랐던 속마음: 당신을 가장 미워한 사람, 가장 아낀 사람."""
    pid = world.player_id
    rows = []
    for c in world.characters.values():
        if c["id"] == pid:
            continue
        r = world.relationships.get(f"{c['id']}>{pid}")
        if not r or not (r.get("met") or r.get("resentment", 0) >= 30):
            continue
        rows.append((c, r))
    out = []
    hate = sorted([x for x in rows if x[1]["resentment"] >= 30], key=lambda x: -x[1]["resentment"])[:3]
    for c, r in hate:
        out.append(f"{josa(name(c['id']), '은/는')} 당신을 깊이 원망하고 있었다." + ("" if c["alive"] else " 그 원망을 품은 채 먼저 세상을 떠났다."))
    love = sorted([x for x in rows if x[1]["affection"] >= 50], key=lambda x: -x[1]["affection"])[:3]
    for c, r in love:
        out.append(f"{josa(name(c['id']), '은/는')} 겉으로 드러낸 것보다 훨씬 당신을 아꼈다.")
    fear = sorted([x for x in rows if x[1].get("fear", 0) >= 40], key=lambda x: -x[1]["fear"])[:2]
    for c, r in fear:
        out.append(f"{josa(name(c['id']), '은/는')} 당신을 두려워했다.")
    return out


# ------------------------------------------------------------ 내 손이 닿은 일, 가까운 이들의 죽음

def deeds(world, name):
    pid = world.player_id
    out = []
    for c in world.characters.values():
        if c["alive"] or c["id"] == pid:
            continue
        t = D.truth_of(world, c["id"], name)
        if t.get("killer") == pid or t["behind"] == pid:
            out.append({"name": name(c["id"]), "date": _dt(t["date"]), **_fmt_truth(t)})
    for e in world.events:
        if e["type"] == "accusation" and e["participants"][:1] == [pid] and len(e["participants"]) > 1:
            tgt = e["participants"][1]
            if tgt in world.characters and world.characters[tgt]["alive"]:
                out.append({"name": name(tgt), "date": e["date_text"], "public": "고발당함",
                            "truth": [D.render_true(world, e["facts"][0], name).replace("플레이어", "당신")], "chain": [], "plot": True})
    return out


def close_deaths(world, name):
    pid = world.player_id
    out = []
    for c in world.characters.values():
        if c["alive"] or c["id"] == pid:
            continue
        r = world.rel(pid, c["id"])
        kin = c.get("family", {}).get("of_player")
        close = kin or c["id"] == world.player.get("spouse") or any(t in r["types"] for t in ("부부", "벗", "의형제", "연인")) \
            or (r["met"] and (r["affection"] >= 30 or r["resentment"] >= 40))
        if not close:
            continue
        t = D.truth_of(world, c["id"], name)
        if t.get("killer") == pid or t["behind"] == pid:
            continue
        out.append({"name": name(c["id"]), "rel": "" if kin else ("벗" if "벗" in r["types"] else "아는 사람"), "_d": t["date"] or 0,
                    "date": _dt(t["date"]), "age": (t["age"] + 1) if t.get("age") is not None else None, **_fmt_truth(t)})
    out.sort(key=lambda x: (not x["plot"], x.pop("_d")))
    return out


# ------------------------------------------------------------ 인물 열전, 천하

KEY_FIGURES = ("caocao", "liubei", "guanyu", "zhangfei", "sunquan", "yuanshao", "lvbu", "dongzhuo", "sunjian", "sunce",
               "zhugeliang", "zhaoyun", "liuxie")


def figures(world, name):
    pid = world.player_id
    out = []
    for c in sorted(world.characters.values(), key=lambda c: c["birth"]):
        if not c.get("historical"):
            continue
        met = world.rel(pid, c["id"])["met"]
        if not met and c.get("key") not in KEY_FIGURES:
            continue
        entry = {"name": c["name"] + (f"(자 {c['courtesy']})" if c.get("courtesy") else ""), "met": met,
                 "born": _year(c["birth"]), "bio": c.get("bio", "")}
        if c["alive"]:
            from engine.offices import office_title
            entry["end"] = "당신이 죽을 때 살아 있었다." + (f" {office_title(c['office'])}." if c.get("office") else "")
            entry["truth"] = []
        else:
            t = D.truth_of(world, c["id"], name)
            entry["end"] = f"{_year(t['date'])}년, {t['public']}." + (f" 나이 {t['age'] + 1}세." if t.get("age") is not None else "")
            entry["truth"] = [x for x in t["truth"] if not x.startswith("숨은 손은 없었다")]
        out.append(entry)
    out.sort(key=lambda e: (not e["met"],))
    return out[:40]


def world_history(world):
    out = []
    start = world.player.get("birth") or 0
    for e in world.events:
        if e["type"] == "history" and e["date"] >= start:
            out.append({"date": e["date_text"], "text": e["facts"][0]})
    return out
