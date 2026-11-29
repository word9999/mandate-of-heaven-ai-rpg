"""고향과의 끈 — 편지와 인편, 그리고 돌아가는 날.

- 고향을 떠나 있으면 한두 달에 한 번쯤 인편에 고향 소식이 온다 (집안 어른이나 벗의 글).
  그사이 고향에서 생긴 일(식구·벗의 죽음, 혼인, 해산, 앓음, 난리, 살림 형편)을 그 사람의 말투로 전한다.
  부모가 위중하면 '고향으로 길을 서두른다'를 고를 수 있다.
- 이쪽에서도 편지를 띄울 수 있다 (몇 푼 들고, 답장이 빨리 온다).
- 한 해 가까이 떠나 있다가 고향에 돌아오면, 달라진 고향을 한 장면으로 보여 준다.
"""

from data.regions import REGIONS
from engine import calendar
from engine import forgery
from engine.world import josa

GAP = 40          # 편지 사이 (날)
HOME_AWAY = 300   # 이만큼 떠나 있다 돌아오면 귀향 장면


def _home_people(world):
    """고향의 식구·벗 (살았든 죽었든)."""
    p = world.player
    fam = p.get("family") or {}
    ids = [fam.get("father"), fam.get("mother")] + list(fam.get("siblings") or []) + list((p.get("pals") or {}).values())
    if p.get("spouse"):
        ids.append(p["spouse"])
    ids += list(p.get("children") or [])
    return [world.characters[c] for c in dict.fromkeys(ids) if c and c in world.characters]


def _label(world, c):
    return c.get("family", {}).get("of_player") or (world.who(c["id"]) or "") + " " + c["name"]


def _news_since(world, since):
    """그사이 고향 사람들에게 생긴 일 (말로 몇 줄)."""
    out = []
    people = {c["id"]: c for c in _home_people(world)}
    for e in world.events:
        if e["date"] <= since or e.get("visibility") == "secret":
            continue
        who = [people[x] for x in e.get("participants", []) if x in people]
        if not who:
            continue
        c = who[0]
        lab = _label(world, c).strip()
        if e["type"] == "death":
            out.append(f"{josa(lab, '이/가')} 세상을 떠났다")
        elif e["type"] == "marriage":
            out.append(f"{josa(lab, '이/가')} 혼례를 올렸다")
        elif e["type"] == "birth":
            out.append(f"{lab}에게 아이가 생겼다")
        elif e["type"] == "join":
            out.append(f"{josa(lab, '이/가')} 어느 무리에 들어갔다더라")
    for c in people.values():
        if c["alive"] and c.get("illness") and c.get("family", {}).get("of_player"):
            out.append(f"{josa(c['family']['of_player'], '이/가')} 앓아누웠다")
    return list(dict.fromkeys(out))[:4]


def _writer(world):
    p = world.player
    fam = p.get("family") or {}
    for cid in (fam.get("father"), fam.get("mother")):
        c = world.characters.get(cid) if cid else None
        if c and c["alive"] and c.get("location") == p.get("home"):
            return c
    if p.get("spouse") and (world.characters.get(p["spouse"]) or {}).get("alive"):
        return world.characters[p["spouse"]]
    f = (p.get("pals") or {}).get("friend")
    c = world.characters.get(f) if f else None
    return c if c and c["alive"] and c.get("location") == p.get("home") else None


def daily(world, day):
    p = world.player
    if world.phase in ("childhood", "none", "dead") or not p.get("alive"):
        return
    home = p.get("home")
    loc = p.get("location")
    away = loc != home
    # 떠나 있던 날을 센다 / 돌아오면 귀향 장면
    if away:
        p.setdefault("away_since", day)
    elif p.get("away_since") is not None:
        since = p.pop("away_since")
        if day - since >= HOME_AWAY and world.phase == "world":
            world.witnessed.append({"text": homecoming(world, since), "raw": True, "stop": True})
        fake = forgery.on_arrive_home(world)  # 거짓 편지를 믿고 달려온 길이었다면
        if fake:
            world.witnessed.append({"text": fake, "raw": True, "stop": True})
        world.flags.pop("home_call", None)
        return
    if world.flags.get("player_traveling"):
        return
    forgery.daily(world, day, _writer(world) if away else None, away)  # 급한 편지 (참일 수도, 꾸민 것일 수도)
    if not away:
        return
    L = world.flags.setdefault("letters", {"last": day})
    reply = forgery.reply_due(world, day)
    if reply:
        world.witnessed.append({"text": reply, "raw": True, "stop": True})
        L["last"] = day
        return
    if day - L.get("last", day) < L.get("gap", GAP) or world.rng.random() > 0.08:
        return
    if world.flags.get("urgent_letter") or day - forgery.ensure(world).get("last", -10 ** 6) < 25:
        return  # 급한 편지('빚에 몰려 관아에 끌려갈 판')와 '집안은 무고하다'가 한 장면에 같이 오던 것
    w = _writer(world)
    if not w:
        return
    L["last"] = day
    L["gap"] = GAP + world.rng.randrange(0, 30)
    news = _news_since(world, L.get("news_since", p.get("away_since", day)))
    L["news_since"] = day
    lab = w.get("family", {}).get("of_player") or w["name"]
    if news:
        body = ", ".join(news) + "."
    else:
        # 철에 맞는 집안 소식 (정월 편지에 '올해 보리는 여물었다'가 오던 것), 지난 편지와 같은 말은 피한다
        from engine import calendar
        season = calendar.season(world.date)
        pool = {"봄": ["올봄 씨는 제때 뿌렸다", "보리가 이삭을 패기 시작했다"],
                "여름": ["올해 보리는 그럭저럭 여물었다", "날이 가물어 다들 하늘만 쳐다본다"],
                "가을": ["가을걷이를 그럭저럭 마쳤다", "올해 조 농사는 반타작이다"],
                "겨울": ["겨울 땔감은 넉넉히 해 두었다", "날이 매섭게 춥다. 식구들이 한방에 모여 지낸다"]}.get(season, [])
        pool = pool + ["집안은 무고하다. 끼니는 거르지 않으니 걱정 말아라", "고을은 아직 별일 없다. 다만 난리 소문에 다들 뒤숭숭하다"]
        pool = [b for b in pool if b != L.get("last_body")] or pool
        body = world.rng.choice(pool)
        L["last_body"] = body
        body += "."
    kin = w.get("family", {}).get("of_player")
    if kin in ("아버지", "어머니"):
        me = "어미" if kin == "어머니" else "아비"
        tails = ["몸조심하여라. 끼니 거르지 말고.", "부디 몸 성히 있거라.", f"{me} 걱정은 말고 네 몸이나 돌보아라."]
    else:
        tails = ["언제 한번 들러라.", "틈이 나면 한번 다녀가게.", "몸 성히 지내라."]
    tails = [t for t in tails if t != L.get("last_tail")] or tails
    tail = world.rng.choice(tails)
    L["last_tail"] = tail
    tail = " " + tail
    text = f"인편에 고향에서 편지가 왔다. 서툰 글씨는 {lab}의 것이었다. '{body}{tail}'"
    if not news:
        L["last_fine"] = day  # 무고하다는 편지 (뒤에 오는 급한 편지를 가늠할 거리)
    sick_parent = any("앓아누웠다" in n and ("아버지" in n or "어머니" in n) for n in news)
    if sick_parent and not p.get("army"):
        world.flags["home_call"] = day
        text += " 편지를 쥔 손이 떨렸다."
    world.witnessed.append({"text": text, "raw": True})
    world.add_chronicle(f"고향의 {lab}에게서 편지를 받았다.")


def candidates(world):
    p = world.player
    if world.phase != "world" or world.talking_to or p.get("army"):
        return []
    out = forgery.candidates(world)
    if p.get("location") != p.get("home") and _home_people(world):
        L = world.flags.get("letters") or {}
        if world.date - L.get("sent", -10 ** 6) >= 60 and p["wealth"] >= 20:
            out.append({"id": "letter_send", "label": "고향 식구에게 인편으로 편지를 띄운다", "hint": "20전. 답장이 올 것이다"})
        if world.flags.get("home_call") and world.date - world.flags["home_call"] <= 60:
            out.insert(0, {"id": "go_home", "label": "편지를 받고 고향으로 길을 서두른다", "hint": "식구가 위중하다"})
    return out


def resolve(world, aid):
    p = world.player
    if aid == "letter_send":
        p["wealth"] -= 20
        L = world.flags.setdefault("letters", {})
        L["sent"] = world.date
        L["last"] = world.date - L.get("gap", GAP) + world.rng.randrange(12, 25)  # 답장은 보름 남짓 뒤에
        for c in _home_people(world):
            if c["alive"]:
                world.adjust(c["id"], p["id"], affection=4)
        world.advance_parts(1)
        place = REGIONS[p["location"]]["name"]
        return {"scene_type": "routine", "facts": [f"고향 쪽으로 간다는 장사꾼에게 20전을 쥐여 주고 편지를 맡겼다. "
                                                   f"{place}에서 무사히 지낸다고, 걱정 말라고 적었다. 붓을 놓고 나니 고향 집 마당이 눈앞에 선했다."]}
    if aid.startswith("letter_") and aid != "letter_send":
        return forgery.resolve(world, aid)
    if aid == "go_home":
        world.flags.pop("home_call", None)
        trap = forgery.on_go_home(world)  # 거짓 편지였다면 길목에서 일이 난다
        if trap:
            from engine import actions
            hop = actions.next_hop(p["location"], p["home"])
            world.flags["route_to"] = p["home"]
            lead = ["짐을 꾸려 그날로 길을 나섰다. 고향 쪽 하늘만 보며 걸음을 재촉했다."] + trap
            if hop and p.get("alive") and p["health"] > 15:
                return {"scene_type": "routine", "facts": lead + list(actions.start_travel(world, hop).get("facts", []))}
            world.flags["route_to"] = None
            return {"scene_type": "routine", "facts": lead + ["몸을 추슬러야 했다. 고향 길은 다음으로 미뤘다."]}
        world.flags["route_to"] = p["home"]
        from engine import actions
        hop = actions.next_hop(p["location"], p["home"])
        lead = ["짐을 꾸려 그날로 길을 나섰다. 고향 쪽 하늘만 보며 걸음을 재촉했다."]
        if hop:
            return {"scene_type": "routine", "facts": lead + list(actions.start_travel(world, hop).get("facts", []))}
        return {"scene_type": "routine", "facts": lead}
    return {"scene_type": "routine", "facts": ["아무 일도 없었다."]}


def homecoming(world, since):
    """오래 떠나 있다 돌아온 고향: 달라진 것들."""
    p = world.player
    years = (world.date - since) // 360
    span = f"{years}년" if years >= 1 else "한 해 가까이"
    span = {"1년": "한 해", "2년": "두 해", "3년": "세 해", "4년": "네 해", "5년": "다섯 해"}.get(span, span)
    lines = [f"{span} 만에 고향 마을 어귀에 들어섰다. 느티나무는 그대로였지만, 마을은 어딘가 낯설었다."]
    news = _news_since(world, since)
    gone = [n for n in news if "세상을 떠났다" in n]
    other = [n for n in news if n not in gone]
    if gone:
        lines.append("그사이 " + ", ".join(gone) + ". 빈자리가 눈에 밟혔다.")
    if other:
        lines.append("그 밖에도 " + ", ".join(other) + ".")
    head = _writer(world)
    if head and head.get("family", {}).get("of_player") in ("어머니", "아버지"):
        older = "머리가 부쩍 세어" if years >= 2 else "얼굴이 조금 야위어"
        lines.append(f"{josa(head['family']['of_player'], '이/가')} 버선발로 뛰어나왔다. {older} 있었다. 말없이 당신 손을 오래 쥐고 있었다.")
    elif not head:
        lines.append("집은 비어 있었다. 마당에 풀이 무릎까지 자라 있었다.")
    if (world.flags.get("fame") or {}).get(p["home"], 0) >= 8:
        lines.append("동네 아이들이 쭈뼛거리며 따라붙었다. 소문으로만 듣던 사람이 돌아왔다는 것이다.")
    world.add_chronicle(f"{span} 만에 고향으로 돌아왔다.")
    return " ".join(lines)
