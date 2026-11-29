"""초반을 '내 이야기'로: 어린 시절의 벗과 맞수, 고른 일의 결과, 184년 봄의 첫 사건.

- 벗(friend)과 맞수(rival): 고향의 또래 둘을 어린 시절부터 이야기에 세운다. 어린 시절 장면마다 얼굴을 비치고,
  184년 첫 사건에 다시 나온다 (처음 보는 이름이 갑자기 튀어나오지 않게).
- 어린 시절 결과: 고른 일 바로 뒤에 '그날 어떻게 되었는지'를 한두 줄. 몇 해가 그냥 건너뛰지 않게.
- 첫 사건: 184년 2월 첫 장면에서 집안에 따라 나를 끌어들이는 일이 벌어진다. 고르는 대로 황건·관군·의병·피난의 길이 갈린다.
  (봉기는 2월 5일. 그 며칠 전, 태평도가 이미 사람을 모으고 관아가 낌새를 채던 때다.)
"""

from engine.world import clamp, josa

PHASE = "opening"


# ------------------------------------------------------------ 벗과 맞수

def ensure_pals(world):
    """고향 또래 가운데 벗 하나, 맞수 하나를 정한다 (한 번만). 없으면 만든다."""
    p = world.player
    if p.get("pals"):
        return p["pals"]
    from engine.creation import make_npc
    rng = world.rng
    home = p.get("home")
    age = world.age_of(p["id"])
    peers = [c for c in world.characters.values()
             if c["alive"] and c.get("location") == home and not c.get("historical") and c["id"] != p["id"]
             and not c.get("family", {}).get("of_player") and abs(world.age_of(c["id"]) - age) <= 3]
    same = [c for c in peers if c["gender"] == p["gender"]]
    friend = next((c for c in same if "친구" in (world.rel(p["id"], c["id"]).get("types") or [])), None) or (same[0] if same else None)
    if not friend:
        friend = make_npc(world, gender=p["gender"], age=max(1, age + rng.randrange(-1, 2)), family_type=p["family_type"],
                          role="친구", location=home, importance=2)
    rival = next((c for c in same if c["id"] != friend["id"]), None)
    if not rival:
        rival = make_npc(world, gender=p["gender"], age=max(1, age + rng.randrange(-1, 2)),
                         family_type=rng.choice(["농민", "군인", "호족", "상인"]), role="친구", location=home, importance=2)
    for c, kind in ((friend, "벗"), (rival, "맞수")):
        c["birth"] = p["birth"] + rng.randrange(-300, 300)  # 같은 또래 (위아래 한 해 안팎)
        c["importance"] = min(c.get("importance", 3), 2)
        for a, b in ((p["id"], c["id"]), (c["id"], p["id"])):
            r = world.rel(a, b)
            r.update({"met": True, "knows_name": True})
            if kind not in r["types"]:
                r["types"].append(kind)
        if kind == "벗":
            world.adjust(p["id"], c["id"], affection=35, trust=30)
            world.adjust(c["id"], p["id"], affection=35, trust=30)
        else:
            world.adjust(p["id"], c["id"], respect=10, affection=-5)
            world.adjust(c["id"], p["id"], respect=10, affection=-5)
    p["pals"] = {"friend": friend["id"], "rival": rival["id"]}
    return p["pals"]


def pal(world, kind):
    cid = (world.player.get("pals") or {}).get(kind)
    c = world.characters.get(cid) if cid else None
    return c if c and c["alive"] else None


def _names(world):
    f, r = pal(world, "friend"), pal(world, "rival")
    return (f["name"] if f else "벗"), (r["name"] if r else "또래 녀석")


def first_stop_line(world):
    """어린 시절 첫 장면에 벗과 맞수를 세운다."""
    f, r = pal(world, "friend"), pal(world, "rival")
    if not f:
        return None
    line = f"이웃에 사는 동갑내기 {josa(f['name'], '은/는')} 걸음마 때부터 붙어 다닌 단짝이었다."
    if r:
        line += f" 아랫마을 {josa(r['name'], '은/는')} 무슨 일에든 당신과 겨루려 드는 맞수였다."
    return line


def stop_npcs(world):
    return [c["id"] for c in (pal(world, "friend"), pal(world, "rival")) if c]


# ------------------------------------------------------------ 어린 시절: 고른 일의 결과

OUTCOME = {
    "c6_letters": "글자를 하나 익힐 때마다 어른이 머리를 쓰다듬어 주었다. {f}는 그 옆에서 하품만 했다.",
    "c6_leader": "어느새 동네 아이들이 당신 뒤를 따라다녔다. {r}만은 끝까지 따로 패를 지어 맞섰다.",
    "c6_stick": "막대기 칼싸움으로 해가 지는 줄 몰랐다. {r}의 막대기에 이마가 찢어진 날도 울지 않았다.",
    "c6_watch": "어른들의 손이 어떻게 움직이는지 오래 보았다. 남들보다 일머리가 일찍 트였다는 말을 들었다.",
    "c6_wander": "산과 들을 쏘다니다 길을 잃은 날, {f}가 횃불을 들고 찾으러 왔다.",
    "c6b_dive": "물에 뛰어들어 아이를 끌어냈다. 아이 어미가 울며 당신을 끌어안았다. 덩치 큰 아이는 그날부터 당신을 피했다.",
    "c6b_fight": "돌을 쥐고 덤볐다가 코피가 터졌다. 그래도 덩치 큰 아이는 다시는 작은 아이를 건드리지 않았다.",
    "c6b_call": "어른들이 달려와 아이를 건졌다. 덩치 큰 아이는 제 아비에게 종아리를 맞았다.",
    "c6b_watch": "같이 웃었다. 그날 밤 어머니에게 그 일을 들켜 호되게 꾸지람을 들었다.",
    "c6b_trick": "짚신이 떠내려간 줄도 모르고 맨발로 집에 가던 녀석을 보며 {f}와 배를 잡고 웃었다.",
    "c6c_mimic": "광대 흉내를 내다 지붕에서 떨어져 팔이 삐었다. 그래도 공중제비 하나는 몸에 남았다.",
    "c6c_story": "광대는 낙양의 큰 궁궐과 서쪽 오랑캐 이야기를 해 주었다. 그날부터 고을 밖 세상이 궁금해졌다.",
    "c6c_drum": "광대가 웃으며 북채를 쥐여 주었다. 며칠 뒤 광대패는 떠났지만, 손끝에 장단이 남았다.",
    "c6c_steal": "보따리에서 작은 칼 하나를 훔쳤다. 들키지는 않았지만, 칼을 볼 때마다 가슴이 뛰었다.",
    "c6c_follow": "이웃 마을까지 따라갔다가 해가 져서 길을 잃었다. 밤늦게 아버지 손에 끌려 돌아왔다.",
    "c10a_share": "배를 곯으면서도 어린 식구들 몫을 챙겼다. 집안 어른들이 말없이 당신을 오래 바라보았다.",
    "c10a_steal": "곳간 담을 넘다 개에게 쫓겼다. 손에 쥔 것은 보리 한 줌이었지만, 그 밤의 두근거림은 오래갔다.",
    "c10a_labor": "먼 장터까지 짐을 지고 다녔다. 어깨에 굳은살이 앉았고, 셈 빠른 장사꾼들을 처음 보았다.",
    "c10a_forage": "덫에 걸린 토끼 한 마리로 식구들이 며칠을 버텼다. {f}와 둘이 산을 손바닥처럼 알게 되었다.",
    "c10a_learn": "배고픔을 잊으려 글자를 붙들었다. 글 아는 어른이 '이 아이는 머리가 있다'고 했다.",
    "c10b_hide": "볏단 속에서 숨도 쉬지 못하고 밤을 새웠다. 어린 식구는 끝내 울지 않았고, 둘 다 살았다.",
    "c10b_fight": "몽둥이를 휘두르다 도적의 발길에 나뒹굴었다. 그래도 그 밤 어른들은 당신을 아이로만 보지 않게 되었다.",
    "c10b_run": "어둠 속을 내달려 관아 문을 두드렸다. 관병이 왔을 때는 도적이 떠난 뒤였지만, 현위가 당신 이름을 물었다.",
    "c10b_watch": "도적 우두머리의 얼굴과 말씨를 잊지 않았다. 몇 해 뒤 그 얼굴을 장터에서 다시 보게 될 줄은 몰랐다.",
    "c10b_follow": "도적들이 산채로 드는 길을 보아 두었다. 돌아와 말했지만 어른들은 아이 말이라며 귀담아듣지 않았다.",
    "c14_teacher": "스승의 문 앞에서 사흘을 기다린 끝에 제자가 되었다. 경서 한 권을 다 외던 날 스승이 처음 웃었다.",
    "c14_martial": "번번이 문전박대를 당하다 늙은 군관 하나가 받아 주었다. 첫날부터 물동이를 지고 산을 오르내렸다.",
    "c14_trade": "남의 집 일까지 거들며 살림과 셈을 배웠다. 셈이 빠르다는 소문에 장사꾼들이 심부름을 맡기기 시작했다.",
    "c14_gang": "동네 젊은이들을 모아 패를 만들었다. {r}의 패와 장터 뒷골목에서 한바탕 붙은 뒤로, 고을에서 당신 이름을 모르는 또래가 없었다.",
    "c14_office": "관아 심부름을 하며 아전들이 일하는 법과 뒷돈 오가는 법을 함께 보았다.",
    "c14b_shoot": "어른들 틈에서 쏜 화살 하나가 과녁 한가운데 꽂혔다. 판돈을 걸었던 어른이 당신 어깨를 두드렸다.",
    "c14b_arrows": "화살을 주워 나르며 어른들의 자세를 눈에 담았다. 밤마다 몰래 빈 활을 당겨 보았다.",
    "c14b_money": "판돈 셈을 한 번도 틀리지 않았다. 어른들이 셈은 저 아이에게 맡기라고 했다.",
    "c14b_stir": "놀림에 넘어간 장정들이 주먹다짐을 벌였다. 들키는 바람에 아버지에게 호되게 맞았다.",
    "c14b_friend": "관아 서리의 아들과 어울리며 글 몇 자와 관아의 말투를 배웠다. {f}는 그 녀석을 못마땅해했다.",
    "c14c_front": "몽둥이를 들고 맨 앞에 섰다. 이마가 터졌지만 끝까지 물러서지 않았다. 그날 뒤로 저쪽 마을의 {r}도 당신을 함부로 대하지 못했다.",
    "c14c_talk": "양쪽을 오가며 말을 전한 끝에 물을 반씩 나누기로 했다. 두 마을 어른들이 당신을 기특하게 여겼다.",
    "c14c_night": "밤에 둑을 텄다. 우리 마을 논에 물이 들었지만, 저쪽 마을은 누가 했는지 끝내 알아내지 못했다.",
    "c14c_office": "현 관아는 판가름을 미루기만 했다. 관아가 백성의 일에 얼마나 굼뜬지 처음 알았다.",
    "c14c_rival": "상대 마을의 또래와 몰래 벗이 되었다. 두 마을이 으르렁거려도, 둘은 강가에서 만나 웃었다.",
    "c18_travel": "고향을 떠나 이 고을 저 고을을 떠돌았다. 길 위에서 만난 사람들이 세상이 어떻게 굴러가는지 가르쳐 주었다.",
    "c18_house": "집안 살림을 도맡았다. 빚을 갚고 곳간을 채우는 동안, 어른들이 집안 일을 당신에게 묻기 시작했다.",
    "c18_youxia": "협객들과 어울리며 의리와 주먹으로 이름을 냈다. 관아에서도 당신 이름을 기억하게 되었다.",
    "c18_study": "이름난 선비들과 글을 나누며 교유했다. 몇몇은 당신 이름을 기억해 두겠다고 했다.",
    "c18_money": "푼돈을 모아 밑천을 만들었다. 셈과 흥정에 밝다는 소리를 들었다.",
    "c18b_go": "창을 메고 변방 수자리로 나갔다. 한 해 동안 칼바람 속에서 보초를 서며 군영의 법을 몸으로 익히고 돌아왔다.",
    "c18b_bribe": "아전에게 뒷돈을 쥐여 명부에서 이름을 뺐다. 대신 끌려간 이웃 집 아들의 어미가 당신 집 쪽을 오래 노려보았다.",
    "c18b_proxy": "돈을 모아 대신 갈 사람을 샀다. 그 사내는 이듬해 돌아오지 못했다.",
    "c18b_hide": "산으로 숨어 몇 달을 버텼다. 내려왔을 때는 징발이 끝나 있었지만, 관아 명부에 도망자라는 붉은 점이 찍혔다.",
    "c18b_clerk": "아전 밑에서 명부 일을 거들었다. 누가 빠지고 누가 끌려가는지, 그 뒤에 무엇이 오가는지 다 보았다.",
    "ca_martial": "새벽마다 창을 닦고 이름난 무인을 찾아 겨루었다. 진 날이 이긴 날보다 많았지만, 질 때마다 무엇이 모자란지 알았다.",
    "ca_study": "경서와 병서를 붙들고 지냈다. 글방 어른들 사이에서 '그 젊은이'로 통하게 되었다.",
    "ca_trade": "장사판에서 흥정을 익히며 재물을 조금씩 모았다.",
    "ca_office": "현의 아전 노릇을 하며 관아 일을 몸으로 익혔다.",
    "ca_youxia": "협객 무리와 어울려 의리와 주먹으로 이름을 냈다.",
    "ca_lead": "마을 장정들을 모아 도적을 막았다. 장정들이 당신 말을 따르게 되었다.",
    "ca_idle": "별다른 뜻 없이 하루하루를 보냈다. 세월은 그렇게도 흘렀다.",
}


def childhood_outcome(world, opt_id):
    text = OUTCOME.get(opt_id)
    if not text:
        return None
    f, r = _names(world)
    if world.player.get("family_type") == "고아":
        text = (text.replace("어린 식구들 몫을 챙겼다. 집안 어른들이 말없이 당신을 오래 바라보았다",
                             "함께 떠도는 어린 것들 몫을 챙겼다. 그 아이들이 당신을 형처럼 따랐다")
                .replace("어린 식구", "함께 떠도는 어린 것").replace("식구들이", "떠돌이 아이들이")
                .replace("아버지 손에 끌려", "혼자 더듬어").replace("아버지에게 호되게 맞았다", "어른들에게 호되게 맞았다")
                .replace("집안 어른들", "어른들").replace("어머니에게", "어른들에게"))
    for tail, pair in (("는", "은/는"), ("가", "이/가"), ("와", "과/와")):
        text = text.replace("{f}" + tail, josa(f, pair))
    return text.replace("{f}", f).replace("{r}", r)


# ------------------------------------------------------------ 184년 봄의 첫 사건

SCENES = ("농민", "군인", "호족", "상인", "명문", "고아")
YELLOW_HOME = ("georok", "hagan", "anpyeong", "cheongha", "jungsan", "sangsan", "joguk", "wigun",
               "yeongcheon", "yeonam", "namyang", "jinguk")  # 태평도가 깊이 뿌리내린 고을 (history.YELLOW_REGIONS)


def before_uprising_line(world):
    """봉기(184년 2월 5일) 전의 고을 공기. 아직 아무도 두건을 드러내 놓고 쓰지 않았다."""
    if world.player.get("home") in YELLOW_HOME:
        return ("이 고을에는 태평도가 깊이 뿌리내렸다. 도인들이 집집마다 드나들며 부적 물을 나누고, "
                "관아는 무언가 낌새를 챈 듯 성문 단속을 부쩍 엄하게 했다.")
    return "갑자년에 무슨 일이 난다더라 하는 수군거림이 우물가를 돈다. 아직은 다들 평소처럼 밭을 갈고 장을 본다."


def start(world):
    """184년 2월 첫 장면에 붙는 '내 사건'. 돌려주는 값: (덧붙일 사실들, 초점 인물) 또는 None."""
    p = world.player
    kind = p["family_type"] if p["family_type"] in SCENES else "농민"
    fam = p.get("family") or {}
    father = world.characters.get(fam.get("father")) if fam.get("father") else None
    if kind == "군인" and not (father and father["alive"]):
        kind = "농민"
    f = pal(world, "friend")
    if kind == "농민" and not f:
        kind = "고아"
    world.flags["opening"] = {"kind": kind}
    world.phase = PHASE
    fn = f["name"] if f else ""
    if kind == "농민":
        world.rel(p["id"], f["id"])["seen"] = True
        return ([f"새벽에 사립문을 두드린 것은 어릴 적 벗 {josa(fn, '이었다/였다')}. 품속에서 누런 두건 한 자락을 꺼내 보이며 목소리를 낮추었다.",
                 f"'오늘 밤 거록에서 오신 큰스승께서 뒷산에 사람을 모으신다. 너도 가자. 세금도 빚도 없는 세상이 온대. "
                 f"갑자년이 오면 하늘이 바뀐다고.' {fn}의 눈이 이상하게 번들거렸다. "
                 "어깨 너머로, 마을 장정 몇이 어둑한 산길로 들어가는 것이 보였다."], f["id"])
    if kind == "군인":
        return ([f"아침 일찍 현 관아의 아전이 군호 집들을 돌며 명부를 읽었다. 태평도 무리가 수상하다는 말이 돌아, 현에서 순라 장정을 더 뽑는다는 것이다.",
                 f"명부에 오른 이름은 아버지 {josa(father['name'], '이었다/였다')}. 아버지는 말없이 낡은 창을 꺼내 날을 살폈다. "
                 "예전 같지 않은 허리가 눈에 밟혔다."], father["id"])
    if kind == "호족":
        return (["저물녘, 늙은 집사가 낯빛이 하얗게 질려 사랑방 문을 열었다.",
                 "'소작인 몇이 밤마다 태평도 도인을 몰래 만난답니다. 갑자일이 오면 장원 곳간부터 연다고들 수군거린다 합니다.' "
                 "곳간에는 지난가을 거둔 곡식이 가득했고, 담 너머 소작인들의 오두막에서는 저녁연기조차 오르지 않았다."], None)
    from engine import economy
    head = economy.home_head(world)
    elder = head["family"]["of_player"] if head else "집안 사람들"
    if kind == "상인":
        return (["해 질 녘, 기주 쪽으로 짐을 싣고 갔던 짐꾼 하나가 이마에 피를 흘리며 돌아왔다.",
                 "'거록 들머리에서 태평도 무리가 길목을 막고 \'하늘에 바치는 몫\'이라며 통행세를 뜯습니다. 관병은 코빼기도 안 보입니다. "
                 "수레 세 대가 묶였고, 나머지 일꾼들은 그 자리에 잡혀 있습니다.' "
                 f"집안 밑천의 절반이 그 수레에 실려 있었다. {elder}이(가) 당신을 바라보았다.".replace(f"{elder}이(가)", josa(elder, "이/가"))], None)
    if kind == "명문":
        return (["글을 배운 스승에게서 편지가 왔다. 군의 태수가 글 읽는 젊은이를 군리(郡吏)로 쓰려 하니 천거하겠다는 것이었다.",
                 "'세상이 어지러워질 조짐이 있다. 이런 때일수록 관아에 몸을 두고 일을 배워 두는 것이 좋다.' "
                 "편지 끝에는 답을 사흘 안에 달라고 적혀 있었다."], None)
    # 고아
    return (["사흘째 아무것도 먹지 못했다. 저잣거리 끝 공터에 커다란 솥이 걸리고, 누런 옷을 입은 태평도 도인들이 죽을 퍼 주고 있었다.",
             "줄 선 사람들은 죽 한 그릇과 함께 부적 태운 물을 받아 마시고, 품에 누런 천 한 자락씩을 받아 감추었다. "
             "도인 하나가 당신을 보더니 손짓했다. '굶는 형제여, 이리 오라. 하늘이 곧 바뀐다.'"], None)


def _elder(world):
    """의논할 집안 어른: 살아 있는 아버지, 없으면 어머니, 그도 없으면 '집안 어른'
    (아버지를 일찍 여읜 집에서 '아버지와 의논한다'가 뜨고 아버지가 말을 하던 것)."""
    fam = world.player.get("family") or {}
    for key, word in (("father", "아버지"), ("mother", "어머니")):
        c = world.characters.get(fam.get(key)) if fam.get(key) else None
        if c and c["alive"]:
            return word
    return "집안 어른"


def candidates(world):
    o = world.flags.get("opening") or {}
    k = o.get("kind")
    f = pal(world, "friend")
    fn = f["name"] if f else "벗"
    elder = _elder(world)
    opts = {
        "농민": [("op_follow", f"{josa(fn, '을/를')} 따라 뒷산 모임에 간다"),
                ("op_stop", f"{fn}의 소매를 붙잡고 가지 말라고 말린다"),
                ("op_report", "날이 밝는 대로 관아에 알린다"),
                ("op_father", f"못 들은 척 문을 닫고 {josa(elder, '과/와')} 의논한다")],
        "군인": [("op_proxy", "아버지 대신 내가 나가겠다고 나선다"),
                ("op_together", "아버지와 함께 창을 메고 나간다"),
                ("op_let", "아버지가 나가시게 두고 집을 지킨다"),
                ("op_bribe", "아전의 소매에 돈을 넣어 명부에서 빼 달라고 한다")],
        "호족": [("op_open", "곳간을 조금 열어 굶주린 소작인들에게 곡식을 나누어 준다"),
                ("op_guard", "장원의 장정들을 모아 곳간을 지킨다"),
                ("op_report", "관아에 알려 앞장선 소작인들을 잡아가게 한다"),
                ("op_talk", "앞장선 소작인을 따로 불러 속을 떠본다")],
        "상인": [("op_go", "직접 가서 통행세를 치르고 수레와 일꾼을 찾아온다"),
                ("op_people", "짐은 버리더라도 일꾼들만이라도 데려오게 한다"),
                ("op_report", "관아에 고해 관병을 보내 달라고 한다"),
                ("op_deal", "그 무리와 거래를 터서 곡식을 팔아 보자고 한다")],
        "명문": [("op_accept", "천거를 받아들여 군의 관아로 나간다"),
                ("op_decline", "아직 배움이 모자라다며 정중히 사양한다"),
                ("op_ask", "스승을 찾아가 세상이 어떻게 될지 여쭌다"),
                ("op_wait", "답을 미루고 형세를 지켜본다")],
        "고아": [("op_take", "죽 한 그릇과 두건을 받는다"),
                ("op_eat", "죽만 받아먹고 두건은 받지 않은 채 슬그머니 빠진다"),
                ("op_steal", "솥 뒤에 쌓인 쌀자루 하나를 노린다"),
                ("op_work", "굶더라도 장터에서 짐을 져 줄 일을 찾는다")],
    }.get(k, [])
    return [{"id": i, "label": l, "hint": "첫 갈림길"} for i, l in opts]


def _end(world):
    world.flags.pop("opening", None)
    world.phase = "world"


def _yellow(world, cid=None, place_hint=True):
    """주인공(또는 cid)이 황건에 든다 (두건을 품는다). 봉기 뒤에는 기존 흐름이 이어받는다."""
    from data import appearance as A
    p = world.player if cid is None else world.characters[cid]
    p["faction"] = "황건"
    p["faction_since"] = world.date
    cur = p["appearance"].get("current") or {}
    if "누런 두건" not in (cur.get("clothing") or ""):
        A.change_current(p["appearance"], "clothing", (cur.get("clothing") or "") + ", 품속에 감춘 누런 두건", "황건에 가담",
                         world.date_text(False))


def resolve(world, aid):
    o = world.flags.get("opening") or {}
    k = o.get("kind")
    p = world.player
    rng = world.rng
    at = p["attributes"]
    f = pal(world, "friend")
    fam = p.get("family") or {}
    father = world.characters.get(fam.get("father")) if fam.get("father") else None
    from engine import economy
    head = economy.home_head(world)
    facts = []
    focus = None
    world.advance_parts(2)

    if k == "농민":
        fn = f["name"]
        focus = f["id"]
        if aid == "op_follow":
            _yellow(world)
            _yellow(world, f["id"])
            world.rel(p["id"], f["id"])["types"].append("동지")
            world.adjust(f["id"], p["id"], affection=10, trust=10)
            facts += [f"그날 밤 {josa(fn, '을/를')} 따라 뒷산에 올랐다. 횃불 몇 개 아래 백여 명이 모여 있었다. 거록에서 왔다는 도인이 부적 태운 물을 돌리며 말했다.",
                      "'갑자일에 서른여섯 방이 한꺼번에 일어난다. 그날 관아를 치고 곳간을 열어라.' 사람들은 물을 마시고 땅에 이마를 찧었다.",
                      f"당신도 그 물을 마셨다. {josa(fn, '이/가')} 당신 손에 두건을 쥐여 주며 웃었다. 이제 돌이킬 수 없는 길이다."]
            world.add_chronicle(f"{josa(fn, '과/와')} 함께 태평도의 밤 모임에 들어 두건을 받았다.")
        elif aid == "op_stop":
            ok = rng.random() < 0.25 + at["매력"] / 250 + world.rel(f["id"], p["id"])["affection"] / 200
            if ok:
                world.adjust(f["id"], p["id"], affection=8, trust=10)
                facts += [f"{fn}의 소매를 붙잡고 오래 이야기했다. 관아가 이미 낌새를 챘다는 말, 늙은 어미를 두고 어쩌려느냐는 말.",
                          f"{josa(fn, '은/는')} 한참 말이 없더니, 두건을 아궁이에 던져 넣었다. '…네 말이 맞다. 나는 안 가마.' 불길이 누런 천을 삼켰다."]
            else:
                _yellow(world, f["id"])
                world.adjust(f["id"], p["id"], affection=-8, trust=-5)
                facts += [f"소매를 붙잡았지만 {josa(fn, '은/는')} 거칠게 뿌리쳤다. '평생 남의 땅이나 부쳐 먹다 죽으란 말이냐. 넌 겁쟁이다.'",
                          f"{josa(fn, '은/는')} 돌아보지도 않고 산길로 사라졌다. 그날 밤 뒷산 쪽에서 희미한 횃불이 오래 흔들렸다."]
        elif aid == "op_report":
            _yellow(world, f["id"])
            f["location"] = None
            f["away"] = {"why": "관아에 끌려감", "since": world.date}
            world.adjust(f["id"], p["id"], affection=-60, trust=-60, resentment=60)
            f.setdefault("feud_with", []).append(p["id"])
            world.flags.setdefault("infamy", {}).setdefault(p.get("location") or "", 0)
            world.flags["infamy"][p.get("location") or ""] += 2
            facts += ["날이 밝자 관아로 가 뒷산 모임을 알렸다. 아전은 눈을 크게 뜨더니 현위에게 달려갔다.",
                      f"그날 오후 관병이 마을에 들이닥쳤다. 밧줄에 묶여 끌려가던 {josa(fn, '이/가')} 길가에 선 당신을 보았다. 아무 말도 하지 않았다. 그 눈빛이 모든 말을 대신했다.",
                      "마을 사람들은 그날 뒤로 당신 앞에서 말을 아꼈다."]
            world.add_chronicle(f"태평도의 밤 모임을 관아에 알렸다. 벗 {josa(fn, '이/가')} 끌려갔다.")
        else:
            _yellow(world, f["id"])
            elder = _elder(world)
            facts += [f"문을 닫고 들어와 {elder}에게 털어놓았다.",
                      f"'모르는 척해라. 갑자년이니 뭐니 하는 일에 끼면 집안이 쑥대밭이 된다. 그 아이 일은 그 아이 팔자다.' {josa(elder, '은/는')} 그렇게만 말하고 등잔불을 껐다.",
                      f"그날 밤 {josa(fn, '은/는')} 혼자 산으로 갔다."]

    elif k == "군인":
        focus = father["id"]
        from engine import jobs
        if aid in ("op_proxy", "op_together"):
            p["occupation"] = jobs.SOLDIER
            world.flags["job_try"] = world.date
            if aid == "op_proxy":
                world.adjust(father["id"], p["id"], affection=12, respect=10)
                from engine import arms
                arms.give(world, "아버지의 창", "창", 1, why="아버지에게서 물려받음")
                facts += ["'제가 가겠습니다.' 아버지는 한참 당신을 바라보다가, 손에 들고 있던 창을 건넸다. '날은 내가 세워 두었다.'",
                          "관아 마당에서 아전이 명부의 이름을 고쳐 적었다. 그날로 현의 병졸이 되어 순라에 나섰다."]
            else:
                father["occupation"] = jobs.SOLDIER
                world.adjust(father["id"], p["id"], affection=8, respect=6)
                facts += ["아버지와 나란히 창을 메고 관아로 갔다. 아전이 부자를 번갈아 보더니 피식 웃으며 두 이름을 함께 적었다.",
                          "그날 밤 순라를 돌며, 아버지는 젊은 시절 변방에서 겪은 이야기를 처음으로 들려주었다."]
            world.add_chronicle("현에서 순라 장정을 뽑을 때 현의 병졸이 되었다.")
        elif aid == "op_let":
            father["occupation"] = jobs.SOLDIER
            world.adjust(father["id"], p["id"], affection=-4)
            facts += ["아버지는 아무 말 없이 창을 메고 나갔다. 굽은 등이 골목 끝으로 사라질 때까지 문간에 서 있었다.",
                      "그날부터 집안의 밭일과 살림이 당신 어깨에 얹혔다."]
        else:
            payer = head if head and head.get("wealth", 0) >= 300 else (p if p["wealth"] >= 300 else None)
            if payer:
                payer["wealth"] -= 300
                facts += ["아전의 소매에 300전을 밀어 넣었다. 아전은 소매를 털더니 붓으로 아버지 이름에 줄을 그었다.",
                          "아버지는 그 일을 알고 한동안 당신과 말을 섞지 않았다. '군호 집안이 돈으로 빠지다니.'"]
                world.adjust(father["id"], p["id"], affection=-6, respect=-8)
            else:
                facts += ["소매에 넣을 돈이 없었다. 아전은 빈손을 보더니 코웃음을 쳤다.",
                          "결국 아버지가 창을 메고 나갔다."]
                father["occupation"] = jobs.SOLDIER

    elif k == "호족":
        if aid == "op_open":
            cost = min(int((head or p).get("wealth", 0) * 0.15), 3000)
            (head or p)["wealth"] -= cost
            world.flags.setdefault("fame", {}).setdefault(p["home"], 0)
            world.flags["fame"][p["home"]] += 4
            for c in world.present_npcs()[:8]:
                if not c.get("family", {}).get("of_player"):
                    world.adjust(c["id"], p["id"], affection=6, respect=4)
            facts += ["곳간 문을 열고 소작인 집마다 곡식을 한 말씩 나누어 주었다. 집사는 아깝다며 혀를 찼다.",
                      "곡식 자루를 받아 든 늙은 소작인 하나가 땅에 엎드렸다. '도련님 댁 곳간에는 손대지 말자고, 제가 젊은 것들에게 말하겠습니다.'"]
            world.flags["opening_estate"] = "fed"
        elif aid == "op_guard":
            p["exp"]["무예"] = p["exp"].get("무예", 0) + 20
            facts += ["장원의 장정 스무 명을 불러 몽둥이와 낡은 창을 나누어 주고, 밤마다 곳간 앞에 횃불을 밝혔다.",
                      "담 너머 오두막들에서 원망 섞인 눈길이 건너왔다. 그러나 곳간은 무사했다."]
            world.flags["opening_estate"] = "guarded"
        elif aid == "op_report":
            facts += ["관아에 알리자 관병이 와서 앞장선 소작인 셋을 끌고 갔다. 그 집 아낙들의 곡소리가 장원 담을 넘어왔다.",
                      "남은 소작인들은 고개를 숙이고 일했지만, 아무도 당신과 눈을 마주치지 않았다."]
            world.flags["opening_estate"] = "reported"
            world.flags.setdefault("infamy", {}).setdefault(p["home"], 0)
            world.flags["infamy"][p["home"]] += 2
        else:
            ok = rng.random() < 0.3 + at["매력"] / 200 + at["지력"] / 400
            if ok:
                facts += ["앞장선 소작인을 사랑방에 불러 술을 따라 주었다. 처음엔 입을 다물던 사내가 이윽고 털어놓았다.",
                          "'갑자년 삼월 닷새에 일어나기로 했었는데, 낙양에서 일이 틀어져 날을 당긴답니다. 곧입니다. 도련님, 그날은 곳간 문을 잠그고 숨어 계십시오.'"]
                world.flags["opening_estate"] = "warned"
            else:
                facts += ["앞장선 소작인을 불렀지만, 사내는 끝내 아무것도 모른다며 고개를 저었다. 나가는 뒷모습에서 이를 가는 소리가 들린 듯했다."]
                world.flags["opening_estate"] = "suspicious"

    elif k == "상인":
        purse = head if head else p
        if aid == "op_go":
            toll = min(purse.get("wealth", 0), 600)
            purse["wealth"] -= toll
            from engine.simulation import pass_days
            world.phase = "world"
            pass_days(world, 4)
            world.phase = PHASE
            if rng.random() < 0.35 + at["매력"] / 200:
                purse["wealth"] += 1500
                facts += [f"며칠 길을 달려 거록 들머리에 닿았다. 무리의 우두머리에게 {toll}전을 세어 주고 머리를 숙였다.",
                          "우두머리는 돈을 세어 보더니 수레를 풀어 주었다. '갑자일 전에 기주를 떠나라. 그 뒤로는 우리도 장담 못 한다.' 짐을 고스란히 찾아 돌아왔다."]
            else:
                facts += [f"며칠 길을 달려가 {toll}전을 내밀었지만, 무리는 돈만 받고 수레 하나는 돌려주지 않았다.",
                          "일꾼들과 수레 두 대를 끌고 돌아오는 내내, 등 뒤에서 비웃음이 들리는 것 같았다."]
                purse["wealth"] += 700
        elif aid == "op_people":
            facts += ["짐은 버리기로 했다. 남은 돈으로 일꾼들의 몸값을 치르고 데려오게 했다.",
                      "집안 밑천의 절반이 그 길목에서 사라졌다. 아버지는 그날 밤 한숨도 자지 못했다."]
            purse["wealth"] = int(purse.get("wealth", 0) * 0.7)
        elif aid == "op_report":
            facts += ["관아에 고했다. 아전은 붓도 들지 않고 말했다. '요즘 그런 일이 한둘이 아니오. 관병은 성 밖으로 못 나가오.'",
                      "결국 수레는 돌아오지 않았다."]
            purse["wealth"] = int(purse.get("wealth", 0) * 0.6)
        else:
            facts += ["그 무리에게 곡식을 팔자는 말을 전하게 했다. 사흘 뒤 태평도의 사내가 몰래 찾아와 값을 후하게 쳐 주겠다고 했다.",
                      "수레는 돌아왔고 곡식은 비싸게 팔렸다. 다만 그 사내는 떠나면서 웃었다. '이제 형제나 다름없소. 갑자일에 잊지 마시오.'"]
            purse["wealth"] = int(purse.get("wealth", 0) * 1.15)
            world.flags["yellow_contact"] = True

    elif k == "명문":
        from engine import offices as OF
        if aid == "op_accept":
            try:
                OF.appoint(world, p["id"], "gunri", p["home"], appointer="태수의 벽소 (스승의 천거)", quiet=True)
                facts += ["스승에게 고맙다는 답을 보내고 군의 관아로 나갔다. 군리(郡吏)의 자리였다. 장부를 정리하고 공문을 베끼는 일부터 시작했다.",
                          "관아에서는 연일 태평도 무리를 잡아들이라는 공문이 오갔다. 세상이 뒤숭숭하다는 것이 공문 글자에서부터 느껴졌다."]
                world.add_chronicle("스승의 천거로 군의 군리(郡吏)가 되었다.")
            except Exception:  # noqa: BLE001
                facts += ["군의 관아로 나갔지만 자리는 이미 다른 사람에게 돌아가 있었다. 스승은 미안해하며 다음을 기약했다."]
        elif aid == "op_decline":
            p["exp"]["학문"] = p["exp"].get("학문", 0) + 30
            facts += ["아직 배움이 모자라다고 정중히 사양하는 답을 보냈다. 스승은 '겸손도 지나치면 때를 놓친다'고 답장했다.",
                      "그 봄에도 당신은 경서를 붙들었다."]
        elif aid == "op_ask":
            p["exp"]["학문"] = p["exp"].get("학문", 0) + 10
            facts += ["스승을 찾아가 세상이 어찌 될지 여쭈었다. 스승은 붓을 놓고 오래 창밖을 보았다.",
                      "'환관이 조정을 쥐고 백성은 굶는다. 그 틈으로 태평도가 퍼졌다. 머지않아 큰 난리가 날 게다. 그때 어디에 서 있을지, 지금 정해 두어라.'"]
        else:
            facts += ["답을 미루었다. 사흘이 지나자 스승에게서 짧은 편지가 왔다. '자리는 다른 이에게 돌아갔다. 때를 보는 눈도 공부다.'"]

    else:  # 고아
        if aid == "op_take":
            _yellow(world)
            p["hunger"] = 0
            facts += ["죽 한 그릇을 받아 단숨에 비웠다. 뜨거운 죽이 빈 속을 데웠다. 도인이 부적 태운 물을 건네고, 품에 두건 한 자락을 넣어 주었다.",
                      "'갑자일이 오면 이 두건을 두르고 관아 앞으로 모여라. 그날부터는 아무도 굶지 않는다.'"]
            world.add_chronicle("태평도 도인에게서 죽 한 그릇과 두건을 받았다.")
        elif aid == "op_eat":
            p["hunger"] = 0
            facts += ["죽을 받아 마시고, 도인이 두건을 꺼내는 틈에 사람들 사이로 빠져나왔다. 등 뒤에서 누가 혀를 차는 소리가 들렸다.",
                      "배는 불렀지만, 그 솥 앞에 줄 선 사람들의 얼굴이 오래 눈에 밟혔다."]
        elif aid == "op_steal":
            if rng.random() < 0.3 + (at["무력"] + at["지력"]) / 400:
                from engine import economy as E
                E.add_goods(p, "grain", 0.5)
                facts += ["해 질 녘, 솥 뒤에 쌓인 쌀자루 하나를 들쳐 메고 골목으로 내달렸다. 아무도 따라오지 않았다.",
                          "그 쌀로 보름을 버텼다. 다만 도인들 가운데 하나가 당신 얼굴을 본 것 같았다."]
            else:
                p["health"] = clamp(p["health"] - 12, 1, 100)
                facts += ["쌀자루에 손을 대는 순간 덩치 큰 사내가 덮쳤다. 몽둥이찜질을 당하고 개천가에 내던져졌다.",
                          "'하늘의 곡식에 손대는 놈은 하늘이 벌한다.' 사내의 목소리가 오래 귀에 남았다."]
        else:
            p["wealth"] += 15
            facts += ["죽 솥을 등지고 장터로 갔다. 해가 질 때까지 짐을 져 주고 15전을 받았다. 다리가 후들거렸다.",
                      "그 돈으로 거친 떡 한 덩이를 사서 반은 먹고 반은 품에 넣었다."]
    _end(world)
    world.log_event("opening", [p["id"]], [f"첫 사건({k}): {aid}"], visibility="private")
    return {"scene_type": "routine", "facts": facts, "focus_npc": focus}
