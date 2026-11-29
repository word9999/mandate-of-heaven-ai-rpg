"""역사 인물과의 인연 — 한 번 엮인 이름난 사람은 당신을 기억한다.

- 적는 때: 그의 군에서 함께 싸워 이겼다 / 그에게 장수로 써 달라 청했다(받아들여졌든 돌려보내졌든) /
  신분을 넘어 말을 붙였는데 받아 주었다 / 돈을 보탰다 / 겨루기에서 맞섰다.
- 다시 만나면(반년 넘게 지나서): 그가 먼저 알아본다. 말을 붙이기 쉬워지고(종자가 막지 않는다),
  장수로 청할 때 좋은 인연이면 보탬이, 나쁜 인연이면 걸림이 된다.
- 인물 수첩에도 그 인연이 적힌다.
"""

from engine import calendar
from engine.world import josa


def add(world, cid, kind, text, good=True):
    c = world.characters.get(cid)
    if not c or not c.get("historical") or cid == world.player_id:
        return
    r = world.rel(world.player_id, cid)
    bs = r.setdefault("bonds", [])
    if bs and bs[-1]["kind"] == kind and world.date - bs[-1]["date"] < 60:
        return  # 같은 일을 겹쳐 적지 않는다
    y, m, _ = calendar.from_ord(world.date)
    bs.append({"date": world.date, "kind": kind, "good": good, "text": f"{y}년 {m}월, {text}"})
    if good:
        world.adjust(cid, world.player_id, respect=4, trust=3)


def has(world, cid, good=None):
    bs = world.rel(world.player_id, cid).get("bonds") or []
    return any(good is None or b["good"] == good for b in bs)


def recall(world, cid):
    """다시 만났을 때 그가 알아보는 한 줄 (반년 넘게 지났고, 이번에 처음 알아볼 때만)."""
    r = world.rel(world.player_id, cid)
    bs = r.get("bonds") or []
    if not bs:
        return None
    last = bs[-1]
    if world.date - last["date"] < 180 or r.get("recalled_on", -10 ** 6) >= last["date"]:
        return None
    r["recalled_on"] = world.date
    name = world.display_name(cid)
    said = {
        "fought": "'그대는 그때 함께 싸웠던 그 사람 아닌가. 얼굴을 기억하네.'",
        "served": "'오랜만이군. 내 휘하에 있던 그대를 잊지 않았네.'",
        "petition_no": "'전에 나를 찾아왔던 그 사람이로군.' 그 눈빛에 어색함이 스쳤다.",
        "petition_yes": "'오랜만이군. 내 휘하에 있던 그대를 잊지 않았네.'",
        "talked": "'전에 길에서 말을 붙였던 그 젊은이로군.'",
        "gift": "'그때 그 일은 잊지 않고 있네.'",
        "spar": "'그때 마당에서 창을 맞대던 그 사람이군. 솜씨는 늘었는가?'",
    }.get(last["kind"], "'어디서 본 얼굴인데…' 하더니 이내 알아보았다.")
    return f"{josa(name, '이/가')} 당신을 알아보았다. {said}"
