"""가슴에 품은 비밀 — 식구나 벗과 마주 앉았을 때 먼저 떠오르는 것.

막 두건을 받아 온 밤에 동생을 깨워 놓고 '요즘 무슨 걱정이 있느냐', '고을에 떠도는 소문이 뭐냐'를 묻던 것.
비밀이 있으면 그 이야기를 꺼낼지, 입단속만 시킬지, 끝내 말하지 못할지가 먼저 나온다.
- 황건: 태평도 모임에 들어 두건을 받은 지 얼마 안 됨
- 죄: 남몰래 저지른 일이 아직 드러나지 않음
- 탈영: 군을 버리고 달아난 지 얼마 안 됨
"""

from engine.world import josa

FRESH = 90  # 이만큼 지난 일은 '막 생긴 비밀'이 아니다


def _p(world):
    return world.player


def current(world):
    """가장 무거운 비밀 하나: (종류, 한 줄 설명) 또는 None."""
    p = _p(world)
    if p.get("faction") == "황건" and world.date - (p.get("faction_since") or -10 ** 6) <= FRESH:
        return "yellow", "태평도 모임에 들어 누런 두건을 받은 일"
    try:
        from engine import crime
        for cs in reversed(crime.ensure(world)["cases"]):
            if cs.get("perp") == p["id"] and not cs.get("exposed") and world.date - cs.get("date", -10 ** 6) <= FRESH:
                return "crime", "남몰래 저지른 일"
    except Exception:
        pass
    d = p.get("deserted_from")
    if d and world.date - d.get("date", -10 ** 6) <= FRESH:
        return "desert", "군을 버리고 달아난 일"
    return None


def close(world, npc):
    """털어놓을 만한 사이: 식구, 벗."""
    if npc.get("family", {}).get("of_player"):
        return True
    from engine import looks
    return looks.is_friend(world, npc)


def role(world, npc):
    """상대가 주인공에게 어떤 자리인가: 'elder'(부모·한참 윗사람), 'young'(어린아이), 'peer'(또래·형제·벗)."""
    kin = npc.get("family", {}).get("of_player", "")
    if kin in ("아버지", "어머니", "할아버지", "할머니") or world.age_of(npc["id"]) - world.age_of(world.player_id) >= 15:
        return "elder"
    if world.age_of(npc["id"]) < 13:
        return "young"
    return "peer"


def candidates(world, npc):
    s = current(world)
    if not s or not close(world, npc):
        return []
    kind, _ = s
    r = world.rel(world.player_id, npc["id"])
    told = npc["id"] in (r.get("secret_told") or [])
    # 이미 한 일은 다시 띄우지 않는다 (항연 판: 입단속을 부탁해 '알았다'는 답을 듣고도 같은 선택지가 또 나왔다)
    done = {k for k, d in (r.get("sec_done") or {}).items() if world.date - d <= FRESH}
    who = role(world, npc)
    out = []
    if not told:
        what = {"yellow": "오늘 밤 뒷산 모임에서 있었던 일을 털어놓는다", "crime": "숨겨 온 일을 털어놓는다",
                "desert": "군을 버리고 달아나 왔다고 털어놓는다"}[kind]
        out.append({"id": "c_sec_tell", "label": what, "hint": "비밀을 나눈다. 그 뒤는 상대에게 달렸다"})
    if kind == "yellow" and who == "peer" and npc.get("faction") != "황건" and "invite" not in done:
        out.append({"id": "c_sec_invite", "label": "너도 함께 두건을 쓰자고 넌지시 권한다", "hint": "끌어들인다"})
    if "hush" not in done:
        out.append({"id": "c_sec_hush", "label": {"elder": "누가 무얼 묻거든 모르는 일로 해 달라고 조용히 부탁드린다",
                                                 "young": "오늘 본 것은 아무한테도 말하지 말라고 새끼손가락을 건다",
                                                 "peer": "누가 무얼 묻거든 아무것도 모른다고 하라고 이른다"}[who], "hint": "입단속"})
    if not told and "keep" not in done and "hush" not in done:
        out.append({"id": "c_sec_keep", "label": "끝내 말을 꺼내지 못하고 " + ("이불을 덮어 준다" if who == "young" else "다른 이야기로 돌린다"),
                    "hint": "비밀은 혼자 안고 간다"})
    return out


def resolve(world, aid, npc):
    p = _p(world)
    rng = world.rng
    s = current(world) or ("yellow", "")
    kind = s[0]
    name = world.display_name(npc["id"])
    pe = npc["personality"]
    r_np = world.rel(npc["id"], p["id"])
    r_pn = world.rel(p["id"], npc["id"])
    young = world.age_of(npc["id"]) < 13
    key = {"c_sec_keep": "keep", "c_sec_hush": "hush", "c_sec_tell": "tell", "c_sec_invite": "invite"}.get(aid)
    if key:
        r_pn.setdefault("sec_done", {})[key] = world.date
    if aid == "c_sec_keep":
        world.talking_to = None
        return [f"입술까지 차오른 말을 끝내 삼켰다. {josa(name, '은/는')} 아무것도 모른 채 " + ("다시 잠이 들었다." if young else "다른 이야기를 이었다.")
                + " 비밀은 오늘 밤도 당신 혼자의 것이었다."]
    who = role(world, npc)
    if aid == "c_sec_hush":
        world.adjust(npc["id"], p["id"], trust=2)
        if young:
            return [f"{josa(name, '은/는')} 눈을 끔벅이며 고개만 끄덕였다. 무엇을 모른다고 해야 하는지는 모르는 얼굴이었다."]
        if who == "elder":
            return [f"{josa(name, '은/는')} 한참 당신을 바라보다가 낮게 말했다. '…알았다. 내 입에서는 아무 말도 안 나갈 게다. 너나 몸조심하거라.'"]
        return [f"{josa(name, '은/는')} 한참 당신을 보더니 고개를 끄덕였다. '…알았어. 아무것도 못 본 거다.' 그러나 그 눈은 무언가 짐작한 눈이었다."]
    if aid == "c_sec_tell":
        r_pn.setdefault("secret_told", []).append(npc["id"])
        upright = pe["도덕"] >= 65
        bold = pe["대담"] >= 60
        if young:
            world.adjust(npc["id"], p["id"], affection=4)
            elder = ("형" if npc["gender"] == "male" else "오빠") if p["gender"] == "male" else ("누나" if npc["gender"] == "male" else "언니")
            return [f"{josa(name, '은/는')} 졸린 눈을 비비며 들었다. 다 알아듣지는 못한 얼굴로, '{elder}가 하는 거면 나도 할래' 하고 웃었다. "
                    "그 말이 오히려 가슴을 서늘하게 했다."]
        if kind == "yellow" and who == "elder":
            if upright:
                world.adjust(npc["id"], p["id"], affection=-3, trust=-2)
                return [f"{name}의 손이 떨렸다. '이 일을 어쩌면 좋으냐…. 관아에 알려지면 너 하나로 끝나지 않는다. 당장 그 두건을 아궁이에 넣어라.' "
                        "목소리는 낮았지만 눈에는 눈물이 고였다."]
            world.adjust(npc["id"], p["id"], trust=3)
            return [f"{josa(name, '은/는')} 오래 말이 없었다. '…세상이 이 모양이니 누굴 탓하겠느냐. 다만 목숨만은 아껴라. 그것 하나만 약조하거라.'"]
        if kind == "yellow":
            if upright and not bold:
                world.adjust(npc["id"], p["id"], affection=-4, trust=-3)
                p.setdefault("secret_leak", []).append({"by": npc["id"], "date": world.date})
                return [f"{name}의 얼굴이 하얗게 질렸다. '미쳤어? 관아에 알려지면 집안이 끝장이야.' 목소리가 떨렸다. "
                        "이 일이 그의 입에서 새어 나가지 않으리라고 장담할 수 없었다."]
            if bold:
                world.adjust(npc["id"], p["id"], affection=6, trust=6)
                return [f"{josa(name, '은/는')} 한동안 말이 없더니 낮게 웃었다. '언젠가 무슨 일이 날 줄 알았어. 세상이 이 꼴인데.' 그 눈이 이상하게 번들거렸다."]
            world.adjust(npc["id"], p["id"], trust=3)
            return [f"{josa(name, '은/는')} 오래 천장만 보았다. '…조심해. 그것밖에 할 말이 없다.'"]
        if kind == "crime":
            world.adjust(npc["id"], p["id"], affection=-8 if upright else 0, trust=-5 if upright else 4)
            return [f"{josa(name, '은/는')} 말없이 듣고만 있었다. " + ("얼굴에서 핏기가 가셨다. 당신을 보는 눈이 달라졌다." if upright
                                                              else "'다 지난 일이다. 다시는 입에 올리지 마라.' 그는 그렇게만 말했다.")]
        world.adjust(npc["id"], p["id"], trust=3)
        return [f"{josa(name, '은/는')} 한숨을 쉬었다. " + ("'살아 돌아왔으면 됐다. 다만 관아 사람 눈에 띄지 말거라.'" if who == "elder"
                                                       else "'살아 돌아왔으면 됐어. 관아 사람 눈에만 띄지 마.'")]
    if aid == "c_sec_invite":
        poor = npc.get("wealth", 0) < 300
        if pe["대담"] + (20 if poor else 0) + world.rel(npc["id"], p["id"])["affection"] / 2 + rng.randrange(-15, 16) >= 75:
            from engine import opening
            opening._yellow(world, npc["id"])
            world.adjust(npc["id"], p["id"], affection=8, trust=8)
            return [f"{josa(name, '은/는')} 한참 망설이다 손을 내밀었다. 당신이 품에서 꺼낸 누런 천 한 자락을 그는 오래 쥐고 있었다."]
        world.adjust(npc["id"], p["id"], affection=-5)
        return [f"{josa(name, '은/는')} 고개를 저었다. '나는 못 해. 너도 늦기 전에 그만둬.' 말끝이 단호했다."]
    return []
