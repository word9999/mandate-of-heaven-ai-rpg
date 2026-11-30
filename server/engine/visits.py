"""NPC가 먼저 플레이어를 찾아오는 장면.

종류: loan(돈을 빌려 달라), invite(함께 가자), grudge(원한), help(도와 달라), repay(빚을 갚으러).
찾아온 사람의 진짜 속사정(true_reason)은 기록에만 남고, 플레이어는 겉으로 들은 말만 안다.
"""

from data import appearance as A
from engine import calendar
from engine.world import clamp, josa

FACTION_DESC = {
    "탁현 의용군": "황건을 치려고 모인 탁현의 의용군",
    "황건": "누런 두건을 두른 태평도의 무리",
}


def _ext(world):
    """5단계에서 늘어난 찾아옴(세금, 땅, 혼담, 의원 등)을 맡는 모듈."""
    from engine import economy, life, crime
    t = world.visit["type"]
    if t in economy.VISIT_TYPES:
        return economy
    if t in crime.VISIT_TYPES:
        return crime
    if t in life.VISIT_TYPES:
        return life
    from engine import life_b
    if t in life_b.VISIT_TYPES:
        return life_b
    from engine import forced
    if t in forced.VISIT_TYPES:
        return forced  # 190년 낙양 천도
    return None


def intro(world):
    """찾아온 장면의 첫머리. 이야기에 처음 나오는 고향 사람이면 누군지부터 밝힌다."""
    npc = world.visit.get("npc")
    who = world.introduce(npc) if npc in world.characters else None
    body = _ext(world).intro(world) if _ext(world) else _intro_body(world)
    return ([who] if who else []) + list(body)


def _intro_body(world):
    v = world.visit
    ch = world.characters[v["npc"]]
    name = world.display_name(ch["id"])
    t = v["type"]
    if t == "loan":
        return [f"{josa(name, '이/가')} 굳은 얼굴로 찾아와 머뭇거리다 입을 열었다.",
                f"{v['amount']}전만 빌려 달라고 한다. 사정을 물으니 '{v['reason']}'고 했다."]
    if t == "invite":
        desc = FACTION_DESC.get(v["faction"], v["faction"])
        lines = [f"{josa(name, '이/가')} 상기된 얼굴로 찾아왔다. {desc}에 들어갔다며 함께 하자고 한다."]
        if v["faction"] == "황건":
            lines.append("머리에 누런 두건을 두르고 있었다. 목소리를 낮추어 '창천은 이미 죽었다'고 속삭였다.")
        return lines
    if t == "grudge":
        if ch.get("family", {}).get("of_player"):  # 한집 식구가 길을 '가로막을' 일은 없다
            return [f"{josa(name, '이/가')} 굳은 얼굴로 당신을 불러 앉혔다. 지난번에 시비 걸던 일을 그냥 넘길 수 없다는 기세다."]
        return [f"{josa(name, '이/가')} 씩씩거리며 앞을 가로막았다. 지난번 일을 그냥 넘길 수 없다는 기세다."]
    if t == "help":
        if v["pay"]:
            return [f"{josa(name, '이/가')} 찾아와 며칠 일손을 빌려 달라고 한다. 삯으로 {v['pay']}전을 쳐 주겠다고 했다."]
        return [f"{josa(name, '이/가')} 집안에 손이 모자란다며 며칠 거들어 달라고 한다."]
    if t == "repay":
        return [f"{josa(name, '이/가')} 찾아와 전에 빌린 {v['amount']}전을 내밀었다."]
    if t == "promotion":
        from engine import military as M
        why = "그간 올린 계책과 일을 들어" if v["rank"] in M.STAFF else "지난 싸움의 공을 들어"
        return [f"{josa(name, '이/가')} 당신을 불렀다. {why} {v['rank']} 자리를 맡기겠다고 한다."]
    if t == "mutiny":
        return [f"한밤중에 {josa(name, '이/가')} 소리 없이 찾아왔다. 굶주리고 지친 군사들의 불만이 하늘을 찌른다며,",
                "장수를 베고 이 군을 우리 손에 넣자고 속삭였다. 눈빛이 번들거렸다."]
    if t == "office_fee":
        return [f"조정에서 사자가 내려왔다. 당신을 {v['title']}에 임명한다는 문서를 가지고 왔다.",
                f"그런데 사자는 목소리를 낮추어, 부임하려면 먼저 궁궐 수리비 명목의 수궁전(修宮錢) {v['fee']}전을 바쳐야 한다고 했다."]
    return [f"{josa(name, '이/가')} 찾아왔다."]


def candidates(world):
    if _ext(world):
        return _ext(world).visit_candidates(world)
    v = world.visit
    t = v["type"]
    asked = v.get("asked")
    if t == "loan":
        out = [("v_lend", f"부탁한 {v['amount']}전을 빌려준다"),
               ("v_lend_half", f"절반인 {v['amount'] // 2}전만 빌려준다"),
               ("v_refuse", "형편이 어렵다며 정중히 거절한다"),
               ("v_refuse_cold", "남의 돈을 쉽게 보느냐며 매몰차게 돌려보낸다")]
        out.insert(2, ("v_doubt", "정말 그 일에 쓸 돈인지 눈을 들여다보며 캐묻는다") if not asked
                   else ("v_lend_collateral", "담보로 쓸 물건을 맡기면 빌려주겠다고 한다"))
    elif t == "invite":
        out = [("v_join", "함께 하겠다고 나선다"),
               ("v_ask", "무엇을 하는 무리인지, 누가 이끄는지 자세히 묻는다") if not asked
               else ("v_wait", "며칠만 생각할 말미를 달라고 한다"),
               ("v_dissuade", "목숨이 걸린 일이라며 말린다"),
               ("v_decline", "나는 갈 생각이 없다며 돌려보낸다")]
        if v["faction"] == "황건":
            out.append(("v_threaten", "관아에 알리겠다며 당장 떠나라고 을러댄다"))
        else:
            out.append(("v_gift", "노자에 보태라며 돈을 조금 쥐여 보낸다"))
    elif t == "grudge":
        out = [("v_apologize", "고개를 숙이고 지난 일을 사과한다"),
               ("v_pay", "돈을 건네며 화를 풀라고 달랜다"),
               ("v_fight", "맞서서 주먹을 쥔다"),
               ("v_threaten", "다시 얼씬거리면 가만두지 않겠다고 을러댄다"),
               ("v_ignore", "못 들은 척 등을 돌린다")]
    elif t == "help":
        out = [("v_help", "기꺼이 돕겠다고 한다"),
               ("v_help_more", "삯을 더 쳐 주면 돕겠다고 한다") if v["pay"] else ("v_help_ask", "무슨 일인지 먼저 자세히 묻는다"),
               ("v_help_half", "하루만 돕겠다고 한다"),
               ("v_decline", "지금은 바쁘다며 거절한다"),
               ("v_send_money", "일손 대신 돈을 조금 보태 준다")]
    elif t == "promotion":
        out = [("v_accept", "고개를 숙이고 감사히 받는다"),
               ("v_more", "그만한 공이면 더 큰 자리가 마땅하다고 청한다"),
               ("v_gift_accept", "받고 나서 따로 예물을 바쳐 은혜를 갚는다"),
               ("v_yield", "더 공 많은 이에게 돌리라며 사양한다"),
               ("v_ask", "맡게 될 군사가 어떤 이들인지 묻는다") if not asked else ("v_wait", "생각할 말미를 달라고 한다")]
    elif t == "mutiny":
        out = [("v_mut_join", "손을 잡고 함께 일을 벌이기로 한다"),
               ("v_mut_report", "장수에게 달려가 이 음모를 알린다"),
               ("v_mut_kill", "그 자리에서 칼을 뽑아 그를 벤다"),
               ("v_mut_refuse", "못 들은 것으로 하겠다며 돌려보낸다"),
               ("v_mut_flee", "이 군도 끝이라 여기고 몰래 떠난다")]
    elif t == "office_fee":
        out = [("v_pay", f"{v['fee']}전을 바치고 부임한다"),
               ("v_haggle", "형편이 어렵다며 깎아 달라고 사정한다"),
               ("v_borrow", "빚을 내서라도 바친다"),
               ("v_refuse_fee", "벼슬을 돈으로 살 수는 없다며 버틴다"),
               ("v_decline_post", "부임을 미루고 문서를 돌려보낸다")]
    else:  # repay
        out = [("v_take", "돈을 받는다"),
               ("v_forgive", "어려울 텐데 넣어 두라며 돌려준다"),
               ("v_take_half", "반만 받고 나머지는 잊으라고 한다"),
               ("v_interest", "이자까지 쳐서 달라고 한다")]
        if not (world.visit or {}).get("asked"):
            out.append(("v_ask_life", "요즘 형편은 어떤지 묻는다"))  # 한 번 물었으면 다시 안 띄움
    return [{"id": i, "label": l, "hint": "찾아온 사람에게 하는 대답"} for i, l in out]


def _end(world):
    world.visit = None
    world.phase = "world"


def _log(world, ch, text, cause=""):
    world.log_event("visit", [world.player_id, ch["id"]], [text], cause=cause, visibility="private")


def resolve(world, aid):
    if _ext(world):
        return _ext(world).visit_resolve(world, aid)
    v = world.visit
    p = world.player
    ch = world.characters[v["npc"]]
    nid = ch["id"]
    name = world.display_name(nid)
    rng = world.rng
    facts = []
    t = v["type"]

    def adj(**k):
        world.adjust(nid, p["id"], **k)

    if t == "loan":
        if aid in ("v_lend", "v_lend_half", "v_lend_collateral"):
            amt = v["amount"] if aid != "v_lend_half" else v["amount"] // 2
            amt = min(amt, p["wealth"])
            p["wealth"] -= amt
            ch["wealth"] += amt
            world.debts.append({"lender": p["id"], "borrower": nid, "amount": amt, "since": world.date,
                                "due": world.date + 90, "reason_said": v["reason"], "true_reason": v["true_reason"]})
            if aid == "v_lend_collateral":
                if ch["wealth"] < 200 and rng.random() < 0.5:
                    facts.append(f"{josa(name, '은/는')} 맡길 만한 물건이 없다며 낯빛이 어두워졌다. 결국 빈손으로 돈만 받아 갔다.")
                    adj(affection=1, trust=2)
                else:
                    facts.append(f"{josa(name, '이/가')} 집안에서 아끼던 물건을 맡기고 {amt}전을 받아 갔다.")
                    adj(affection=2, trust=4)
            else:
                adj(affection=10 if aid == "v_lend" else 4, trust=6)
                facts.append(f"{amt}전을 빌려주었다. {josa(name, '은/는')} 석 달 안에 꼭 갚겠다며 몇 번이고 고개를 숙였다.")
            _log(world, ch, f"플레이어가 {{p:{nid}}}에게 {amt}전을 빌려줌", cause=f"겉으로 댄 사정: {v['reason']} / 진짜 사정: {v['true_reason']}")
            world.add_chronicle(f"{name}에게 {amt}전을 빌려주었다.")
            _end(world)
        elif aid == "v_doubt":
            v["asked"] = True
            lying = v["reason"] != v["true_reason"]
            sharp = p["attributes"]["지력"] + rng.randrange(-20, 21)
            if lying and sharp >= 60:
                facts.append(f"{josa(name, '은/는')} 눈을 피하며 말끝을 흐렸다. 무언가 감추는 기색이 역력하다.")
            elif lying:
                facts.append(f"{josa(name, '은/는')} 더 애절한 얼굴로 같은 말을 되풀이했다.")
            else:
                facts.append(f"{josa(name, '은/는')} 억울하다는 듯 사정을 조목조목 털어놓았다. 거짓말 같지는 않다.")
            adj(trust=-2)
            return {"scene_type": "visit", "facts": facts, "focus_npc": nid}
        elif aid == "v_refuse":
            adj(affection=-3)
            ch["loan_refused"] = world.date  # 거절당한 부탁은 오래 다시 꺼내지 않는다
            facts.append(f"{josa(name, '은/는')} 억지로 웃으며 알겠다고 했지만, 돌아서는 어깨가 무거워 보였다.")
            _end(world)
        else:
            adj(affection=-12, resentment=8)
            ch["loan_refused_cold"] = world.date  # 매몰차게 내쳤으면 다시는 손을 벌리지 않는다
            facts.append(f"{josa(name, '은/는')} 얼굴이 붉어져 한마디도 못 하고 돌아갔다. 다시는 이 집 문을 두드리지 않으리라는 얼굴이었다.")
            _end(world)

    elif t == "invite":
        fac = v["faction"]
        if aid == "v_join":
            p["faction"] = fac
            adj(affection=12, trust=8)
            world.rel(p["id"], nid)["types"].append("동지")
            if fac == "황건":
                A.change_current(p["appearance"], "clothing", p["appearance"]["current"]["clothing"] + ", 품속에 감춘 누런 두건",
                                 "황건에 가담", world.date_text(False))
                facts.append(f"{josa(name, '이/가')} 품에서 누런 두건 하나를 꺼내 쥐여 주었다. 이제 돌이킬 수 없는 길이다.")
                world.add_chronicle("황건의 무리에 들어갔다.")
                # 두건만 받고 아무 일도 없으면 선택이 허공에 뜬다: 이 고을에 무리가 진을 치고 있으면 그리로 데려간다
                from engine import military as M
                camp = sorted(M.armies_at(world, p["location"], "황건"), key=lambda a: -a["troops"])
                if camp and not p.get("army"):
                    a = camp[0]
                    M.join(world, p["id"], a["id"], appointer=name)
                    cmd = world.characters.get(a.get("commander"))
                    facts.append(f"그날 밤 {josa(name, '을/를')} 따라 고을 밖 {(world.display_name(cmd['id']) + '의 ') if cmd else ''}무리가 "
                                 "진을 친 곳으로 갔다. 창 대신 끝을 깎은 죽창 한 자루를 받았다. 이제 황건의 무리다.")
                else:
                    facts.append("다만 무리가 모인다던 곳은 아직 멀어, 당분간은 두건을 품속 깊이 감추고 때를 기다리기로 했다.")
            else:
                facts.append(f"{josa(name, '이/가')} 손을 맞잡으며 크게 기뻐했다. 의용군의 명단에 이름이 올랐다.")
                world.add_chronicle("탁현 의용군에 이름을 올렸다.")
            world.log_event("join", [p["id"], nid], [f"플레이어가 {fac}에 들어감"], visibility="public")
            _end(world)
        elif aid == "v_ask":
            v["asked"] = True
            if fac == "황건":
                facts.append(f"{josa(name, '은/는')} 대현량사 장각이 하늘의 뜻을 받았으며, 갑자년에 천하가 크게 길해진다고 열을 올렸다. 관아를 치고 곳간을 연다고 했다.")
            else:
                lb_known = any(world.rel(p["id"], c["id"])["knows_name"] for c in world.characters.values() if c.get("key") == "liubei")
                leader = "유현덕이라는 분" if lb_known else "귀가 유난히 큰 종친 어른"
                facts.append(f"{josa(name, '은/는')} {leader}이 장비라는 장사와 함께 의병을 모으고 있다며, 곧 황건을 치러 떠난다고 했다.")
            return {"scene_type": "visit", "facts": facts, "focus_npc": nid}
        elif aid == "v_wait":
            facts.append(f"{josa(name, '은/는')} 오래는 못 기다린다며 돌아갔다.")
            _end(world)
        elif aid == "v_dissuade":
            if rng.random() < 0.25 + p["attributes"]["매력"] / 300 and ch["personality"]["대담"] < 75:
                ch["faction"] = None
                if fac == "황건":
                    A.change_current(ch["appearance"], "clothing", ch["appearance"]["current"]["clothing"].replace(", 머리에 누런 두건", ""),
                                     "황건에서 손을 뗌", world.date_text(False))
                facts.append(f"{josa(name, '은/는')} 한참을 말없이 서 있다가, 결국 마음을 접겠다고 했다.")
                adj(trust=5)
            else:
                facts.append(f"{josa(name, '은/는')} 이미 마음을 정했다며 고개를 저었다.")
                adj(affection=-2)
            _end(world)
        elif aid == "v_threaten":
            adj(affection=-15, fear=15, resentment=10)
            facts.append(f"{josa(name, '이/가')} 새파랗게 질려 뒷걸음질 치다가, 이를 악물고 사라졌다.")
            world.log_event("threat", [p["id"], nid], ["플레이어가 황건에 든 이를 관아에 알리겠다고 위협함"], visibility="private")
            _end(world)
        elif aid == "v_gift":
            amt = min(p["wealth"], 100)
            p["wealth"] -= amt
            ch["wealth"] += amt
            adj(affection=8, trust=4)
            facts.append(f"{amt}전을 쥐여 주자 {josa(name, '은/는')} 이 은혜를 잊지 않겠다고 했다.")
            _end(world)
        else:
            adj(affection=-3)
            facts.append(f"{josa(name, '은/는')} 서운한 얼굴로 돌아갔다.")
            _end(world)

    elif t == "grudge":
        if aid == "v_apologize":
            if rng.random() < 0.5 + p["attributes"]["매력"] / 300:
                world.adjust(nid, p["id"], resentment=-20, affection=5)
                facts.append(f"{josa(name, '은/는')} 한동안 노려보다가, 이번 한 번은 넘어가 주겠다며 돌아섰다.")
            else:
                world.adjust(nid, p["id"], resentment=-5)
                facts.append(f"{josa(name, '은/는')} 말로 때울 일이 아니라며 침을 뱉고 돌아갔다.")
        elif aid == "v_pay":
            amt = min(p["wealth"], 100)
            p["wealth"] -= amt
            ch["wealth"] += amt
            world.adjust(nid, p["id"], resentment=-15 if "탐욕" in ch["traits"] else -8)
            facts.append(f"{amt}전을 건네자 {josa(name, '은/는')} 돈을 낚아채듯 받아 들었다.")
        elif aid == "v_fight":
            mine = p["attributes"]["무력"] + rng.randrange(-15, 16)
            theirs = ch["attributes"]["무력"] + rng.randrange(-15, 16)
            if mine >= theirs:
                world.adjust(nid, p["id"], fear=15, resentment=10)
                ch["health"] = clamp(ch["health"] - 20, 1, 100)
                A.change_current(ch["appearance"], "injuries", ch["appearance"]["current"]["injuries"] + ["찢어진 입술"], "주먹다짐", world.date_text(False))
                facts.append(f"주먹이 오갔다. 끝내 {josa(name, '이/가')} 흙바닥에 나뒹굴었다.")
                from engine import growth
                growth.combat(world, foe_mu=ch["attributes"]["무력"], won=True, weight=0.4)
            else:
                p["health"] = clamp(p["health"] - 20, 0, 100)
                p["injuries"].append("멍든 눈두덩")
                A.change_current(p["appearance"], "injuries", list(p["injuries"]), "주먹다짐", world.date_text(False))
                world.adjust(nid, p["id"], resentment=-10)
                facts.append(f"주먹이 오갔다. {name}의 주먹이 눈두덩에 꽂히며 눈앞이 번쩍했다.")
            world.log_event("brawl", [p["id"], nid], facts, cause="원한")
        elif aid == "v_threaten":
            if p["attributes"]["무력"] + p["attributes"]["통솔"] // 2 > ch["attributes"]["무력"] + 20:
                world.adjust(nid, p["id"], fear=20)
                facts.append(f"{josa(name, '은/는')} 움찔하더니 물러났다. 하지만 눈빛에는 독기가 서려 있었다.")
            else:
                world.adjust(nid, p["id"], resentment=10)
                facts.append(f"{josa(name, '은/는')} 코웃음을 치며 두고 보자는 말을 남겼다.")
        else:
            world.adjust(nid, p["id"], resentment=5)
            facts.append(f"등 뒤에서 {name}의 욕설이 한참 이어졌다.")
        _end(world)

    elif t == "help":
        pay = v["pay"]
        if aid in ("v_help", "v_help_more", "v_help_half"):
            days = 1 if aid == "v_help_half" else rng.randrange(2, 4)
            from engine.simulation import pass_days
            world.visit = None
            passed = pass_days(world, days)
            earned = 0
            if pay:
                earned = pay if aid != "v_help_half" else pay // 3
                if aid == "v_help_more":
                    if rng.random() < 0.6:
                        earned = int(pay * 1.4)
                        adj(affection=-1)
                    else:
                        adj(affection=-5)
                        facts.append(f"{josa(name, '은/는')} 그렇게는 못 준다며 다른 사람을 알아보겠다고 했다.")
                        world.phase = "world"
                        return {"scene_type": "routine", "facts": facts, "focus_npc": nid}
                p["wealth"] += earned
            adj(affection=8 if not pay else 5, trust=6)
            p["exp"]["노동"] = p["exp"].get("노동", 0) + passed
            facts.append(f"{calendar.days_words(passed)} 동안 {name}의 일을 거들었다." + (f" 삯으로 {earned}전을 받았다." if earned else " 고맙다는 인사를 몇 번이고 들었다."))
            world.phase = "world"
            if world.visit:  # 일하는 사이 또 누가 찾아옴
                world.phase = "visit"
            return {"scene_type": "time_skip", "facts": facts, "focus_npc": nid}
        if aid == "v_help_ask":
            v["asked"] = True
            why = {"봄": "봄갈이를 하고 씨를 뿌려야", "여름": "김을 매고 논에 물을 대야", "가을": "곡식을 거둬들이고 타작을 해야",
                   "겨울": "지붕을 새로 이고 땔나무를 해 둬야"}.get(calendar.season(world.date), "집안일을 해야")
            facts.append(f"{josa(name, '은/는')} {why} 하는데 손이 모자란다고 했다.")
            return {"scene_type": "visit", "facts": facts, "focus_npc": nid}
        if aid == "v_send_money":
            amt = min(p["wealth"], 50)
            p["wealth"] -= amt
            ch["wealth"] += amt
            adj(affection=3)
            facts.append(f"{amt}전을 쥐여 보냈다.")
        else:
            adj(affection=-4)
            facts.append(f"{josa(name, '은/는')} 서운한 기색을 감추지 못했다.")
        _end(world)

    elif t == "promotion":
        from engine import military as M
        if aid == "v_ask":
            v["asked"] = True
            a = M.army(world, v["army"])
            n = M.RANK_TROOPS.get(v["rank"], 0)
            facts.append(f"{josa(name, '은/는')} {a['name'] if a else ''}에서 {n}명을 맡게 될 것이라며, 대부분 고향을 떠나온 농사꾼들이라 했다.")
            return {"scene_type": "visit", "facts": facts, "focus_npc": nid}
        if aid in ("v_accept", "v_gift_accept", "v_more"):
            if aid == "v_more" and rng.random() < 0.7:
                adj(affection=-8, trust=-5)
                facts.append(f"{josa(name, '이/가')} 얼굴을 굳혔다. 주제넘다며 이번 일은 없던 것으로 하자고 했다.")
                _end(world)
                return {"scene_type": "routine", "facts": facts, "focus_npc": nid}
            M.set_rank(world, v["army"], p["id"], v["rank"], appointer=f"{ch['name']}")
            if v["rank"] in M.STAFF:
                facts.append(f"{v['rank']}이 되었다. 군사를 맡는 자리는 아니다. 막부 안에서 한 자리 더 장수 곁으로 다가앉게 되었다.")
            else:
                facts.append(f"{v['rank']}이 되었다. 이제 {M.RANK_TROOPS[v['rank']]}명을 맡는다. 관직이 아니라 군 안의 자리일 뿐이지만, 사람을 부리는 자리다.")
            world.add_chronicle(f"{name}에게서 {v['rank']} 자리를 받았다.")
            if aid == "v_gift_accept":
                amt = min(p["wealth"], 300)
                p["wealth"] -= amt
                ch["wealth"] += amt
                adj(affection=10, trust=4)
                facts.append(f"따로 {amt}전어치 예물을 바쳤다.")
            else:
                adj(trust=4)
        elif aid == "v_yield":
            adj(respect=15, trust=8)
            facts.append(f"{josa(name, '은/는')} 한동안 당신을 바라보더니 고개를 끄덕였다. 그 겸손을 기억해 두겠다고 했다.")
        else:
            facts.append(f"{josa(name, '은/는')} 오래는 못 기다린다고 했다.")
        _end(world)
    elif t == "mutiny":
        from engine import military as M
        a = M.army(world, v["army"])
        cmd = world.characters.get(a["commander"]) if a else None
        if aid == "v_mut_join":
            ok = rng.random() < 0.55 + p["attributes"]["통솔"] / 400
            if ok and cmd:
                cmd["alive"] = False
                cmd["death_cause"] = f"병변으로 {ch['name']}에게 죽음"
                cmd["location"] = None
                a["commander"] = ch["id"]
                a["faction"] = "반란군"
                a["name"] = f"{ch['name']}의 반란군"
                p["faction"] = "반란군"
                M.set_rank(world, a["id"], p["id"], "군사마", appointer=ch["name"])
                facts.append(f"새벽, 장수의 막사에 불이 붙었다. {josa(name, '이/가')} 장수의 머리를 들고 나왔다. 이 군은 이제 반란군이다.")
                world.add_chronicle(f"{josa(name, '과/와')} 함께 병변을 일으켜 장수를 죽였다.")
            else:
                facts.append("일은 새어 나갔다. 새벽에 들이닥친 친위병들에게 둘 다 붙잡혔다.")
                ch["alive"] = False
                ch["death_cause"] = "병변을 꾀하다 처형됨"
                world.captive = {"by": a["id"], "since": world.date, "treatment": 10, "fake": False, "rebel": True}
                world.visit = None
                world.phase = "captive"
                world.log_event("mutiny_failed", [p["id"], ch["id"]], ["병변이 실패함"], source="반란")
                return {"scene_type": "captive", "facts": facts}
            world.log_event("mutiny", [p["id"], ch["id"]] + ([cmd["id"]] if cmd else []), ["병변이 일어남"], source="반란")
        elif aid == "v_mut_report":
            if cmd:
                ch["alive"] = False
                ch["death_cause"] = "병변을 꾀하다 고발당해 처형됨"
                world.adjust(cmd["id"], p["id"], trust=30, affection=15)
                M.add_merit(world, p["id"], 3, "병변 음모를 알림")
                facts.append(f"장수는 즉시 {josa(name, '을/를')} 잡아들여 목을 베었다. 그리고 당신의 어깨를 두드렸다.")
                world.log_event("mutiny_reported", [p["id"], ch["id"], cmd["id"]], ["플레이어가 병변 음모를 고발함"], visibility="secret", source="모략")
        elif aid == "v_mut_kill":
            if rng.random() < 0.5 + (p["attributes"]["무력"] - ch["attributes"]["무력"]) / 100:
                ch["alive"] = False
                ch["death_cause"] = "병변을 꾀하다 플레이어의 칼에 죽음"
                from engine import death
                death.record(world, ch, kind="살해", killer=p["id"], note="병변을 꾀하던 것은 사실이었다.")
                facts.append(f"칼을 뽑아 단번에 {josa(name, '을/를')} 베었다. 막사 안에 피 냄새가 퍼졌다.")
                if cmd:
                    world.adjust(cmd["id"], p["id"], trust=15)
            else:
                from engine.battle import _injure
                _injure(world, p, 15, 30, "칼에 베인 팔")
                facts.append(f"칼을 뽑았지만 {josa(name, '이/가')} 먼저 몸을 날려 어둠 속으로 사라졌다. 팔에서 피가 흘렀다.")
                world.adjust(ch["id"], p["id"], resentment=50)
        elif aid == "v_mut_flee":
            M.leave(world, p["id"], "병변을 앞두고 달아남")
            p["location"] = p.get("location") or (a["location"] if a else p.get("home"))
            facts.append("그날 밤 짐을 꾸려 군영을 빠져나왔다.")
        else:
            world.adjust(ch["id"], p["id"], trust=-10)
            facts.append(f"{josa(name, '은/는')} 한참을 노려보다가 입단속이나 잘하라며 사라졌다.")
        _end(world)
    elif t == "office_fee":
        from engine import offices as OF
        fee = v["fee"]
        if aid == "v_haggle" and rng.random() < 0.4:
            v["fee"] = fee = fee // 2
            facts.append(f"사자는 한숨을 쉬더니 {fee}전까지는 봐주겠다고 했다.")
            return {"scene_type": "visit", "facts": facts}
        if aid in ("v_pay", "v_borrow", "v_haggle"):
            if p["wealth"] >= fee or aid == "v_borrow":
                if p["wealth"] < fee:
                    world.debts.append({"lender": None, "borrower": p["id"], "amount": fee - p["wealth"], "since": world.date,
                                        "due": world.date + 180, "reason_said": "수궁전", "true_reason": "수궁전"})
                    facts.append(f"모자란 {fee - p['wealth']}전은 고을 부자에게 빚을 냈다.")
                    p["wealth"] = 0
                else:
                    p["wealth"] -= fee
                OF.appoint(world, p["id"], v["pos"], v["where"], appointer=v["appointer"])
                facts.append(f"돈을 바치고 {v['title']}에 부임하게 되었다.")
                world.add_chronicle(f"수궁전 {fee}전을 바치고 {v['title']}에 부임했다.")
            else:
                facts.append("바칠 돈이 모자랐다. 사자는 문서를 도로 말아 넣었다.")
        elif aid == "v_refuse_fee":
            if rng.random() < 0.2:
                OF.appoint(world, p["id"], v["pos"], v["where"], appointer=v["appointer"])
                facts.append(f"사자는 어이없어하면서도, 이런 사람도 있어야지 하며 그냥 돌아갔다. {v['title']}에 부임했다.")
            else:
                facts.append("사자는 코웃음을 치며 돌아갔다. 임명은 없던 일이 되었다.")
                world.add_chronicle(f"수궁전을 바치지 않아 {v['title']} 임명이 취소되었다.")
        else:
            facts.append("문서를 돌려보냈다. 임명은 없던 일이 되었다.")
        world.visit = None
        world.phase = "world"
        return {"scene_type": "routine", "facts": facts}
    else:  # repay
        debt = next((d for d in world.debts if d["borrower"] == nid and d["lender"] == p["id"]), None)
        amt = debt["amount"] if debt else v["amount"]
        if aid == "v_ask_life":
            v["asked"] = True
            facts.append(f"{josa(name, '은/는')} 요즘은 그럭저럭 살 만하다며 지난번 도움이 아니었으면 큰일 날 뻔했다고 했다.")
            return {"scene_type": "visit", "facts": facts, "focus_npc": nid}
        if aid == "v_take":
            p["wealth"] += amt
            ch["wealth"] -= amt
            adj(trust=5)
            facts.append(f"{amt}전을 돌려받았다.")
        elif aid == "v_forgive":
            adj(affection=20, trust=15, respect=10)
            facts.append(f"{josa(name, '은/는')} 한동안 말을 잇지 못하다가, 이 은혜는 평생 잊지 않겠다고 했다.")
            world.add_chronicle(f"{name}의 빚 {amt}전을 탕감해 주었다.")
        elif aid == "v_take_half":
            half = amt // 2
            p["wealth"] += half
            ch["wealth"] -= half
            adj(affection=10, trust=8)
            facts.append(f"{half}전만 받고 나머지는 잊으라고 했다. {josa(name, '은/는')} 고개를 깊이 숙였다.")
        else:
            extra = int(amt * 1.2)
            pay_ = min(ch["wealth"], extra)
            p["wealth"] += pay_
            ch["wealth"] -= pay_
            adj(affection=-8, resentment=5)
            facts.append(f"이자까지 쳐서 {pay_}전을 받아 냈다. {josa(name, '은/는')} 입술을 깨물었다.")
        if debt:
            world.debts.remove(debt)
        _log(world, ch, f"{{p:{nid}}}의 빚 정리 ({aid})")
        _end(world)

    return {"scene_type": "routine", "facts": facts, "focus_npc": nid}
