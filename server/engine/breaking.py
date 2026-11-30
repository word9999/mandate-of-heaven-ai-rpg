"""큰 소식이 닿으면 하던 일을 멈춘다.

무예를 석 달 닦든, 한 해를 조용히 살든, 천하를 흔드는 일의 소식이 내 고을에 닿는 날에는 시간을 멈추고 그 소식을 보여 준다.
소식이 닿는 날은 사건이 일어난 곳과의 거리만큼 늦다(3단계 소문 규칙과 같음). 멀수록 부풀려져 들리기도 한다.

멈추는 소식
- 천하를 흔드는 큰 사건 (MAJOR)
- 그 밖에 걸어서 엿새 안의 가까운 곳에서 일어난 역사 사건·흉년·역병 (내 삶에 바로 닿는 일)
"""

from data.regions import travel_days

MAJOR = {
    "uprising", "zhangjue_death", "zhongping", "plague_185", "zhoumu", "lingdi_death", "hejin_death", "dongzhuo_luoyang",
    "deposition", "caocao_flee", "coalition", "changan_move", "hulao", "sunjian_luoyang", "sunjian_death", "lianhuan",
    "dongzhuo_slain", "lijue_changan", "caocao_yanzhou",
    # 193~200 (engine/history3.py)
    "caosong_death", "xuzhou_massacre", "liuyu_death", "lvbu_yanzhou", "taoqian_death", "juye", "sunce_jiangdong",
    "emperor_flee", "lvbu_xiapi", "emperor_luoyang", "fengtianzi", "fengtianzi_alt", "wancheng", "yuanshu_emperor",
    "baimenlou", "yijing", "liubei_chezhou", "yuanshu_death", "dongcheng_plot", "caocao_east", "liubei_flees", "baima",
    "sunce_death", "guanyu_return", "guandu", "wuchao", "guandu_retreat", "guandu_alt",
    # 201~208 (engine/history4.py)
    "liubei_jingzhou", "yuanshao_death", "ye_fall", "nanpi", "bailang", "sangu", "chengxiang", "liubiao_death",
    "jingzhou_surrender", "changban", "sunliu_alliance", "chibi", "chibi_alt",
    # 209~220 (engine/history5.py)
    "jingnan", "zhouyu_death", "jingzhou_loan", "tongguan", "liubei_into_shu", "xunyu_death", "weigong", "pangtong_death",
    "chengdu", "hanzhong_zhanglu", "hefei", "weiwang", "dingjunshan", "hanzhong_king", "fancheng", "jingzhou_lost",
    "caocao_death", "han_end",
}
NEAR_DAYS = 3
SEVERE_HARVEST = ("가뭄", "메뚜기 떼", "큰물")


def _is_major(world, n, d, loc):
    nid = n["id"]
    if nid in MAJOR or (nid.startswith("ai_") and n.get("major")):  # 연출가가 만든 큰일(싸움·주 차지·귀순·계승)
        return True
    if nid.startswith("harvest_"):
        # 흉년 소식은 내가 사는 주에 큰 재해가 들었을 때만
        from data.regions import REGIONS
        prov = nid.split("_", 2)[2]
        year = nid.split("_")[1]
        kind = world.economy.get("year", {}).get(year, {}).get(prov, ["평년"])[0]
        return REGIONS.get(loc, {}).get("province") == prov and kind in SEVERE_HARVEST
    return d is not None and d <= NEAR_DAYS


def _arrival(n, loc):
    d = travel_days(n["origin"], loc)
    return n["date"] + (d if d is not None else 15) + 1, d


def daily(world):
    p = world.player
    if not world.player_id or not p["alive"] or world.phase in ("childhood", "none", "dead"):
        return
    if world.flags.get("player_traveling"):
        return  # 길 위에서는 소식을 못 듣는다. 고을에 닿으면 주막에서 듣게 된다
    loc = p.get("location")
    if not loc:
        return
    done = world.flags.setdefault("breaking_done", [])
    if not world.flags.get("breaking_init"):
        # 이 기능이 생기기 전(예전 저장 파일)에 이미 지난 소식은 한꺼번에 쏟아내지 않는다
        world.flags["breaking_init"] = True
        done += [n["id"] for n in world.news if world.date - n["date"] > 30]
    heard = {h["id"] for h in world.heard_news}
    for n in world.news:
        if n["id"] in done:
            continue
        arrive, d = _arrival(n, loc)
        if not _is_major(world, n, d, loc):
            continue
        if world.date < arrive:
            continue
        done.append(n["id"])
        if n["id"] in heard:
            continue  # 그 자리에서 이미 보았다
        distorted = d is not None and d > 10 and world.rng.random() < 0.3
        world.heard_news.append({"id": n["id"], "distorted": distorted, "date": world.date})
        world.flags.setdefault("breaking", []).append({"id": n["id"], "distorted": distorted, "far": d})
        world.add_chronicle(f"소식을 들었다: {n['distorted'] if distorted else n['text']}")


def take(world):
    """멈춘 장면에서 보여 줄 소식 글(들)을 꺼낸다."""
    items = world.flags.pop("breaking", None) or []
    out = []
    news = {n["id"]: n for n in world.news}
    seen_ids = set()
    for it in items[:3]:
        n = news.get(it["id"])
        if not n or it["id"] in seen_ids:
            continue
        seen_ids.add(it["id"])
        text = n["distorted"] if it["distorted"] else n["text"]
        far = it.get("far")
        if it["distorted"]:
            out.append(f"먼 곳의 큰일이 소문이 되어 저잣거리를 휩쓸었다. 누가 처음 한 말인지는 아무도 모른다: {text}")
            continue
        who = ("말을 달려온 역참의 파발이 관아 앞에서 외쳤다" if far is not None and far >= 8 else
               "이웃 고을에서 온 장꾼들이 숨을 몰아쉬며 전했다" if far else "온 고을이 들끓었다")
        # 둘째 소식부터는 '큰 소식이 들려왔다'를 되풀이하지 않는다
        out.append(f"{'큰 소식이 들려왔다' if not out else '잇달아 또 다른 소식이 닿았다'}. {who}: {text}")
    if len(items) > 3:
        out.append("그 밖에도 어수선한 소식이 잇달았다.")
    return out
