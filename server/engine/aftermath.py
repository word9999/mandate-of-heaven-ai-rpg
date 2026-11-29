"""큰 죄 뒤의 세상 — '아무 일도 없었던 것처럼' 끝나지 않게.

몹쓸 짓(성폭행·폭행)을 당한 사람은 그 일을 기억한다.
- 가해자(플레이어)를 보면 몸이 굳고 피한다. 말을 걸면 달아난다. 제 발로 찾아오지 않는다.
- 동네가 알아챈다: 사람이 달라졌다는 수군거림, 식구의 의심과 분노.
- 시간이 지나면 끝이 난다: 겁에 질려 입을 다문 채 고을을 떠나거나, 끝내 관아에 고하거나.
- 같은 고을에 있으면 플레이어는 그 모습을 눈으로 보게 된다 (witnessed → 장면의 [사실]).
엔진이 사실을 정하고, AI는 그 모습을 그릴 뿐이다.
"""

from data import appearance as A
from data.regions import REGIONS
from engine.world import clamp, josa

# ------------------------------------------------------------ 몸에 남는 자국 (날마다 조금씩 아문다)
# (부위, [막 생긴 모습, 며칠 지난 모습, 거의 아문 모습], 아무는 데 걸리는 날, 흉으로 남을 확률)
MARK = {
    "뺨": ("뺨", ["뺨에 시뻘겋게 부어오른 손자국", "뺨에 검붉게 남은 손자국", "뺨에 희미하게 남은 손자국 자리"], 7, 0.0),
    "입술": ("입술", ["피딱지가 앉은 터진 입술", "아물어 가는 입술의 상처", "입술에 남은 옅은 딱지"], 7, 0.0),
    "손목": ("손목", ["손목에 시퍼렇게 든 멍", "손목의 검푸른 멍", "손목에 누렇게 바래 가는 멍"], 14, 0.0),
    "팔뚝": ("팔뚝", ["팔뚝에 손가락 모양으로 든 시퍼런 멍", "팔뚝의 검푸른 멍", "팔뚝에 누렇게 바래 가는 멍"], 13, 0.0),
    "눈두덩": ("눈두덩", ["시퍼렇게 부어 반쯤 감긴 눈두덩", "검푸른 멍이 든 눈두덩", "눈가에 누렇게 바래 가는 멍"], 16, 0.0),
    "광대": ("광대", ["퉁퉁 부어오른 광대", "푸르스름한 광대의 멍", "광대에 남은 옅은 멍"], 11, 0.0),
    "이마": ("이마", ["찢어져 피가 엉긴 이마", "딱지가 앉은 이마의 상처", "이마에 남은 붉은 새살"], 16, 0.35),
    "목": ("목", ["목에 손가락 자국처럼 남은 시퍼런 멍", "목의 검푸른 멍", "목에 누렇게 바래 가는 멍"], 14, 0.0),
    "무릎": ("무릎", ["피가 배어난 까진 무릎", "딱지 앉은 무릎", "거의 아문 무릎"], 5, 0.0),
}
WHAT = {  # 무슨 일을 당했느냐에 따라 남는 자국
    "violate": (["뺨", "손목", "팔뚝", "입술", "목"], 3),
    "violence": (["눈두덩", "광대", "이마", "입술"], 2),
    "bully": (["무릎", "팔뚝", "뺨"], 1),
    "brawl": (["눈두덩", "입술", "광대"], 1),
}


def bruise(world, ch, what, resisted=False):
    """몸에 자국을 남긴다. 저항했으면 더 많이 맞았다. 돌려주는 값: 남은 자국(막 생긴 모습) 목록."""
    if not ch or not ch["alive"]:
        return []
    rng = world.rng
    ch["hurt_by_player"] = world.date  # 맞은 사람은 한동안 아무렇지 않게 찾아오지 않는다 (simulation._approach_player)
    pool, n = WHAT[what]
    n = min(len(pool), n + (1 if resisted else 0))
    parts = rng.sample(pool, n)
    marks = ch.setdefault("marks_heal", [])
    for part in parts:
        _, looks, days, _ = MARK[part]
        days = days + rng.randrange(-1, 3) + (2 if ch.get("health", 100) < 50 else 0)
        marks = [m for m in marks if m["part"] != part]  # 같은 자리를 또 맞으면 새로 시작
        marks.append({"part": part, "from": world.date, "until": world.date + days})
    ch["marks_heal"] = marks
    ids = world.flags.setdefault("marked_ids", [])
    if ch["id"] not in ids:
        ids.append(ch["id"])
    _show_marks(world, ch, f"{what}의 자국")
    return [MARK[p_][1][0] for p_ in parts]


def mark_texts(world, ch):
    """지금 몸에 보이는 자국 (아문 정도에 따라 모습이 다르다)."""
    out = []
    for m in ch.get("marks_heal") or []:
        _, looks, _, _ = MARK[m["part"]]
        span = max(1, m["until"] - m["from"])
        left = (m["until"] - world.date) / span
        out.append(looks[0] if left > 0.6 else looks[1] if left > 0.25 else looks[2])
    return out


def _show_marks(world, ch, cause):
    """외모의 '현재 상태'에 반영 → AI가 그 사람을 그릴 때 보인다."""
    app = ch.get("appearance")
    if not app or "current" not in app:
        return
    base = [x for x in (ch.get("injuries") or [])]
    A.change_current(app, "injuries", base + mark_texts(world, ch), cause, world.date_text(False))


def heal_tick(world):
    ids = world.flags.get("marked_ids")
    if not ids:
        return
    keep = []
    for cid in ids:
        ch = world.characters.get(cid)
        if not ch:
            continue
        before = mark_texts(world, ch)
        left = []
        for m in ch.get("marks_heal") or []:
            if world.date >= m["until"]:
                if world.rng.random() < MARK[m["part"]][3]:
                    ch.setdefault("appearance", {}).setdefault("marks", []).append(f"{m['part']}의 흉터")  # 평생 남는 흉
                continue
            left.append(m)
        ch["marks_heal"] = left
        if mark_texts(world, ch) != before:
            _show_marks(world, ch, "자국이 아묾")
        if left:
            keep.append(cid)
    world.flags["marked_ids"] = keep


def mark(world, victim, kind, cs=None, fresh=True):
    """죄를 당한 직후에 부른다."""
    if not victim or not victim["alive"] or victim["id"] == world.player_id:
        return []
    harmed = victim.setdefault("harmed_by", [])
    if world.player_id not in harmed:
        harmed.append(world.player_id)  # 평생 잊지 않는다
    victim["shaken"] = {"by": world.player_id, "since": world.date, "kind": kind, "stage": 0,
                        "next": world.date + world.rng.randrange(2, 6), "case": (cs or {}).get("id")}
    ids = world.flags.setdefault("shaken_ids", [])
    if victim["id"] not in ids:
        ids.append(victim["id"])
    world.adjust(victim["id"], world.player_id, fear=30 if kind == "violate" else 20, affection=-40, trust=-40)
    # 몸에 남는 자국: 저항했으면 더 맞았고, 가해자에게도 자국이 남는다
    if not fresh:
        return []
    rng = world.rng
    p = world.player
    resisted = victim["personality"]["대담"] + rng.randrange(0, 50) >= 70 or victim["attributes"]["무력"] >= 40
    marks = bruise(world, victim, kind, resisted)
    victim["health"] = clamp(victim["health"] - (12 if resisted else 6), 1, 100)
    facts = []
    if marks:
        facts.append(f"{world.display_name(victim['id'])}의 몸에는 {josa(', '.join(marks), '이/가')} 남았다.")
    if resisted:
        facts.insert(0, f"{josa(world.display_name(victim['id']), '은/는')} 죽기 살기로 버둥거리며 손톱을 세워 할퀴었다.")
        scratch = rng.choice(["얼굴의 손톱자국", "목덜미의 손톱자국", "손등의 이빨 자국"])
        p.setdefault("injuries", []).append(scratch)
        A.change_current(p["appearance"], "injuries", list(p["injuries"]), "할퀸 자국", world.date_text(False))
        facts.append(f"당신의 {scratch.replace('의 ', '에 난 ')}이 화끈거렸다. 며칠은 남을 자국이었다.")
        if cs is not None:
            cs.setdefault("evidence", []).append("범인 " + scratch.replace("의 ", "에 난 "))
            cs["scratch"] = scratch
    return facts


def shaken_by_player(world, c):
    return (c.get("shaken") or {}).get("by") == world.player_id


def avoids_player(world, c):
    """플레이어에게 몹쓸 일을 당한 적이 있는 사람 — 피해 다니므로 시비·괴롭힘·치근덕의 대상이 되지 않는다."""
    return shaken_by_player(world, c) or world.player_id in (c.get("harmed_by") or [])


def _kin(world, victim):
    """피해자의 식구 (관계에 '가족'이 있거나 배우자)."""
    out = []
    for c in world.characters.values():
        if not c["alive"] or c["id"] in (victim["id"], world.player_id):
            continue
        if c.get("spouse") == victim["id"] or victim.get("spouse") == c["id"] or "가족" in world.rel(victim["id"], c["id"]).get("types", []):
            out.append(c)
    return out


def _case(world, sh):
    from engine import crime
    return crime.case(world, sh.get("case")) if sh.get("case") else None


def _backfill(world):
    """이 기능이 생기기 전에 저장된 게임: 플레이어가 저지른 큰 죄의 피해자에게도 '기억'을 붙인다 (한 번만)."""
    world.flags["aftermath_v1"] = True
    from engine import crime
    for cs in crime.ensure(world)["cases"]:
        if cs.get("perp") != world.player_id or cs.get("status") != "open":
            continue
        v = world.characters.get(cs.get("victim"))
        if v and v["alive"] and not v.get("shaken") and world.date - cs.get("date", world.date) <= 120:
            violate = str(cs.get("method") or "").startswith("vi")
            if violate or cs.get("method") in ("ambush", "beat", "assault"):
                mark(world, v, "violate" if violate else "violence", cs, fresh=world.date - cs.get("date", world.date) <= 10)


def _scratch_noticed(world):
    """가해자 몸의 할퀸 자국을 사람들이 본다 — 사건이 있는 고을이면 의심이 쌓인다."""
    from engine import crime
    p = world.player
    scratches = [x for x in p.get("injuries") or [] if "손톱자국" in x or "이빨 자국" in x]
    if not scratches or world.phase != "world" or world.rng.random() > 0.15:
        return
    for cs in crime.ensure(world)["cases"]:
        if cs.get("status") == "open" and cs.get("scratch") in scratches and cs.get("region") == p.get("location"):
            cs.setdefault("susp", {})
            cs["susp"][str(p["id"])] = cs["susp"].get(str(p["id"]), 0) + 12
            world.witnessed.append({"text": f"사람들이 당신 {scratches[0].replace('의 ', '에 난 ')}을 힐끔거렸다. "
                                            "누군가 '어디서 그렇게 긁혔소?' 하고 묻고는, 대답을 듣기도 전에 눈길을 돌렸다."})
            return


def daily(world, day):
    if not world.flags.get("aftermath_v1") and world.player_id:
        _backfill(world)
    heal_tick(world)
    _scratch_noticed(world)
    ids = world.flags.get("shaken_ids")
    if not ids:
        return
    p = world.player
    rng = world.rng
    keep = []
    for vid in ids:
        v = world.characters.get(vid)
        sh = (v or {}).get("shaken")
        if not v or not v["alive"] or not sh:
            continue
        keep.append(vid)
        if day < sh["next"]:
            continue
        sh["next"] = day + rng.randrange(6, 14)
        here = p.get("location") and v.get("location") == p.get("location") and world.phase == "world"
        name = world.display_name(v["id"])
        st = sh["stage"]
        sh["stage"] += 1
        marks = mark_texts(world, v)
        seen_mark = f" {josa(marks[0], '이/가')} 아직 그대로였다." if marks else ""
        if st == 0:
            if here:
                world.witnessed.append({"text": rng.choice([
                    f"우물가에서 {josa(name, '과/와')} 마주쳤다. {josa(name, '은/는')} 당신을 보자 얼굴이 하얗게 질려 물동이를 떨어뜨리고, 그대로 뒷걸음질 쳐 달아났다.",
                    f"골목에서 {josa(name, '이/가')} 당신을 보더니 걸음을 멈추고 벽에 등을 붙였다. 손이 덜덜 떨리고 있었다. 당신이 지나갈 때까지 숨도 쉬지 못하는 듯했다.",
                ]) + seen_mark})
        elif st == 1:
            text = (f"동네 아낙들이 수군거린다. {josa(name, '이/가')} 요즘 바깥출입을 않고, 밤마다 문을 걸어 잠그고, 누가 문만 두드려도 소스라친다고. "
                    + (f"어쩌다 나와도 {josa(marks[0], '을/를')} 소매로 가리고 다닌다고. 누가 그랬느냐고 물어도 고개만 젓는다고." if marks
                       else "무슨 일이 있었는지는 아무도 모른다."))
            if here:
                world.witnessed.append({"text": text})
            ev = world.log_event("gossip_shaken", [v["id"]], [text], source="뒷일", region=v.get("location"))
            world.gossip.setdefault(v.get("location") or "", []).append(ev["id"])
        elif st == 2:
            kin = _kin(world, v)
            cs = _case(world, sh)
            silent = cs and any(w_["id"] == v["id"] and w_.get("stance") == "침묵" for w_ in cs.get("witnesses", []))
            if kin and (not silent or rng.random() < (0.7 if marks else 0.4)):  # 몸에 자국이 남아 있으면 식구가 모를 수 없다
                k = rng.choice(kin)
                world.adjust(k["id"], p["id"], resentment=45, trust=-30, affection=-30)
                world.rel(k["id"], p["id"])["met"] = True
                if here:
                    world.witnessed.append({"text": f"{josa(world.display_name(k['id']), '이/가')} 길에서 당신을 한참 노려보았다. "
                                                    f"{name}에게 무슨 일이 있었는지 알아챈 눈치였다. 주먹을 쥔 손등에 핏줄이 섰다."})
                world.log_event("kin_knows", [k["id"], v["id"], p["id"]], [f"[진실] {{p:{k['id']}}}이(가) {{p:{v['id']}}}가 당한 일을 알아챔"],
                                visibility="secret", source="뒷일")
        else:
            _resolve(world, v, sh, here)
            v.pop("shaken", None)
            keep.pop()
    world.flags["shaken_ids"] = keep


def _resolve(world, v, sh, here):
    """끝: 떠나거나, 고하거나."""
    rng = world.rng
    p = world.player
    name = world.display_name(v["id"])
    r = world.rel(v["id"], p["id"])
    cs = _case(world, sh)
    bold = v["personality"]["대담"] + r["resentment"] - r["fear"] + (25 if "복수심" in v.get("traits", []) else 0)
    if cs and cs["status"] == "open" and bold >= 30 and rng.random() < 0.7:
        for w_ in cs.get("witnesses", []):
            if w_["id"] == v["id"]:
                w_["stance"] = "고발"
                w_["reported"] = False
        cs.setdefault("evidence", []).append(f"{v['name']}의 진술")
        world.log_event("victim_reports", [v["id"], p["id"]], [f"{{p:{v['id']}}}이(가) 끝내 관아에 그 일을 고함"], visibility="secret", source="뒷일")
        if here:
            world.witnessed.append({"text": f"아침에 {josa(name, '이/가')} 관아 쪽으로 걸어가는 것을 보았다. 얼굴은 핏기가 없었지만 걸음은 흔들리지 않았다."})
        return
    # 겁에 질려 고을을 떠난다
    home = v.get("location")
    nbs = list(REGIONS.get(home, {}).get("neighbors", {}).keys())
    if nbs and rng.random() < 0.6:
        dest = rng.choice(nbs)
        v["location"] = dest
        v["home"] = dest
        text = f"{josa(name, '이/가')} 짐 보따리 하나를 이고 새벽에 고을을 떠났다고 한다. 어디로 갔는지는 아무도 모른다."
        ev = world.log_event("victim_leaves", [v["id"]], [text], source="뒷일", region=home)
        world.gossip.setdefault(home or "", []).append(ev["id"])
        if here:
            world.witnessed.append({"text": text})
        return
    v["health"] = clamp(v["health"] - 10, 1, 100)
    if here:
        world.witnessed.append({"text": f"{josa(name, '은/는')} 여전히 이 고을에 있지만, 예전 얼굴은 어디에도 없다. 누구와도 눈을 맞추지 않는다."})
