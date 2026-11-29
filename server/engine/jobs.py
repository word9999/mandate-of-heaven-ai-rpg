"""자리를 얻는 과정 — '어느새 현의 병졸이 되어 있었다'가 아니라, 찾아가 청하고 시험을 보고 받아들여진다.

- 현의 병졸: 관아를 찾아가 청한다 → 아전이 이름·집안을 묻는다 → 힘 시험(돌절구 들기·활쏘기) → 붙으면 병졸.
  군호(軍戶) 집안이면 아버지 이름으로 말이 통해 조금 쉽다. 떨어지면 두어 달 뒤에 다시.
- 숨은 수치(무력)로 엔진이 정하고, AI는 그 과정을 그린다.
"""

from engine.world import clamp, josa

SOLDIER = "현의 병졸"
RETRY = 60


def _p(world):
    return world.player


def candidates(world):
    p = _p(world)
    if world.phase != "world" or world.talking_to or p.get("army") or p.get("office"):
        return []
    if p.get("occupation") == SOLDIER or world.age_of(p["id"]) < 16 or p["gender"] != "male":
        return []
    if p.get("faction") == "황건":
        return []  # 막 두건을 받아 온 밤에 '현 관아를 찾아가 병졸로 들기를 청한다'가 뜨던 것
    if p["family_type"] in ("호족", "명문"):
        return []  # 장원의 도련님·글 읽는 집 자제가 현의 병졸 자리를 청하지는 않는다 (가려면 의병·군주를 찾는다)
    if p.get("location") != p.get("home"):
        return []
    if world.date - world.flags.get("job_try", -10 ** 6) < RETRY:
        return []
    hint = "집안 연줄이 있다" if p["family_type"] == "군인" else "시험을 볼 것이다"
    return [{"id": "job:soldier", "label": "현 관아를 찾아가 병졸로 들기를 청한다", "hint": hint}]


def resolve(world, aid):
    from engine import economy
    p = _p(world)
    rng = world.rng
    world.flags["job_try"] = world.date
    world.advance_parts(2)
    clerk = economy._clerk(world, p["location"])
    world.rel(p["id"], clerk["id"])["met"] = True
    cname = world.display_name(clerk["id"])
    facts = [f"현 관아 마당에 들어서자 {josa(cname, '이/가')} 장부를 펴고 이름과 나이, 집안을 물었다."]
    bonus = 0
    fam = p.get("family") or {}
    father = world.characters.get(fam.get("father")) if fam.get("father") else None
    if p["family_type"] == "군인" and father and father["alive"]:
        bonus = 10
        facts.append(f"아버지 {father['name']}의 이름을 대자 {josa(cname, '이/가')} 고개를 끄덕였다. '그 집 아들이구먼.'")
    elif p["family_type"] in ("호족", "명문"):
        bonus = 5
        facts.append("집안 이름을 듣더니 아전의 말씨가 조금 누그러졌다.")
    mu = p["attributes"]["무력"]
    score = mu + bonus + rng.randrange(-12, 13)
    lift = "돌절구를 번쩍 들어 어깨 위까지 올렸다" if score >= 70 else ("돌절구를 겨우 무릎께까지 들어 올렸다" if score >= 50 else "돌절구가 꿈쩍도 하지 않았다")
    bow = "다섯 발 가운데 네 발이 과녁에 박혔다" if score >= 70 else ("다섯 발 가운데 두 발이 과녁에 걸렸다" if score >= 50 else "화살이 과녁 근처에도 가지 않았다")
    facts.append(f"이어 힘을 보자며 마당 구석의 돌절구를 들어 보라 했다. {lift}. 활도 쏘아 보라 했다. {bow}.")
    if score >= 55:
        p["occupation"] = SOLDIER
        p["status"] = p.get("status") or "군호(軍戶)"
        world.adjust(clerk["id"], p["id"], respect=5 + (10 if score >= 75 else 0))
        facts.append("아전이 장부에 이름을 적어 넣었다. '내일부터 순라에 나오게. 창과 전포는 관아에서 내준다.' 이로써 현의 병졸이 되었다.")
        if score >= 80:
            facts.append("구경하던 병졸들 사이에서 '저놈 물건이다' 하는 소리가 들렸다.")
        world.add_chronicle("현 관아에 들어가 병졸이 되었다.")
        world.log_event("job", [p["id"], clerk["id"]], ["플레이어가 현의 병졸이 됨"], visibility="private")
    else:
        facts.append("아전은 혀를 찼다. '몸을 더 만들어 오게. 두어 달 뒤에 다시 보지.'")
    return {"scene_type": "routine", "facts": facts, "focus_npc": clerk["id"]}
